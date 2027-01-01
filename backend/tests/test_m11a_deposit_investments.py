"""Safety checks for M11a batch windows, idempotency, and cancellation cutoffs."""

from __future__ import annotations

import hashlib
import sqlite3
from collections.abc import Callable, Sequence
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from types import SimpleNamespace
from typing import cast

import pytest
from maxfolio.calendars import (
    CalendarError,
    CalendarKind,
    CalendarLayerDTO,
    ResolvedDayDTO,
    SessionKind,
)
from maxfolio.db import (
    Base,
    CashBalanceProjectionRecord,
    DepositInvestmentBatchDepositRecord,
    DepositInvestmentBatchEventRecord,
    DepositInvestmentBatchRecord,
    DepositInvestmentPolicyRecord,
    Instrument,
    IntentionConsolidationRunRecord,
    JournalEntryRecord,
    JournalLineRecord,
    LedgerAccountRecord,
    OrderGraphRecord,
    PlanAuthorizationEvaluationRecord,
    VirtualOwnershipEventRecord,
    VirtualSleeveCashRecord,
)
from maxfolio.deposit_investments import (
    DepositInvestmentConflictError,
    DepositInvestmentError,
    DepositInvestmentPolicyInputDTO,
    build_order_requests,
    cancel_batch,
    enqueue_recorded_deposit,
    next_eligible_session,
    process_due_batch,
)
from maxfolio.intent_consolidation import (
    CandidateEvaluationDTO,
    ConsolidationError,
    ConsolidationInputError,
    ConsolidationRequestDTO,
    ConsolidationResultDTO,
    NettedExternalOrderDTO,
    PredictedCostDTO,
    SleeveContributionDTO,
    run_intention_consolidation,
)
from maxfolio.order_graphs import (
    OrderGraphConflictError,
    OrderGraphCreateRequestDTO,
    OrderGraphDTO,
)
from maxfolio.plan_authorization import (
    AuthorizationPolicyDTO,
    AuthorizePlanRequestDTO,
    IssuePlanApprovalRequestDTO,
    PlanApprovalDTO,
    PlanAuthorizationVerdictDTO,
)
from maxfolio.virtual_ownership import (
    AppendVirtualOwnershipEventRequest,
    append_virtual_ownership_event,
)
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select


def _session() -> Session:
    database = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(database)
    return Session(database)


def _to_utc(value: datetime) -> datetime:
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def test_batch_event_append_retries_a_sequence_collision(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from contextlib import nullcontext

    import maxfolio.deposit_investments as service

    batch = cast(
        DepositInvestmentBatchRecord, SimpleNamespace(batch_id="dib-sequence-retry")
    )

    class ConflictingSession:
        def __init__(self) -> None:
            self.scalar_results: list[object] = [None, 0, None, 1]
            self.added: list[DepositInvestmentBatchEventRecord] = []
            self.flushes = 0

        def scalar(self, _statement: object) -> object:
            return self.scalar_results.pop(0)

        def add(self, row: DepositInvestmentBatchEventRecord) -> None:
            self.added.append(row)

        def begin_nested(self) -> object:
            return nullcontext()

        def flush(self) -> None:
            self.flushes += 1
            if self.flushes == 1:
                raise IntegrityError("insert", {}, RuntimeError("seq collision"))

    session = ConflictingSession()
    transaction_sessions: list[Session] = []

    def record_outer_transaction(session: Session) -> None:
        transaction_sessions.append(session)

    monkeypatch.setattr(service, "ensure_outer_transaction", record_outer_transaction)

    append_name = "_append_batch_event"
    append_batch_event = cast(Callable[..., None], getattr(service, append_name))
    append_batch_event(
        cast(Session, session),
        batch,
        kind="reassessed",
        idempotency_key="reassessed:window-a",
        payload={"scheduled_for": "2026-07-08T13:30:00Z"},
        at=datetime(2026, 7, 7, 13, 0, tzinfo=UTC),
    )

    assert [row.seq for row in session.added] == [1, 2]
    assert session.flushes == 2
    assert transaction_sessions == [cast(Session, session)]


def test_batch_event_append_stays_inside_outer_sqlite_transaction(
    tmp_path: Path,
) -> None:
    import maxfolio.deposit_investments as service

    database = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'batch-event-savepoint.sqlite'}",
        connect_args={"timeout": 0.1},
    )
    Base.metadata.create_all(database)
    at = datetime(2026, 7, 7, 13, 0, tzinfo=UTC)
    with Session(database) as seed_session:
        seed_session.add(
            DepositInvestmentBatchRecord(
                batch_id="dib-savepoint-test",
                environment="simulated",
                account_id="acct-sim-1",
                currency="USD",
                calendar_id="SYNTH_EXCHANGE",
                calendar_hash="a" * 64,
                policy_version=1,
                policy_snapshot={"cancellation_enabled": True},
                queued_amount_str="100.00",
                scheduled_for=at + timedelta(days=1),
                cancellation_cutoff=at,
                status="scheduled",
                order_graph_id=None,
                last_refusal_codes=[],
                created_at=at,
                updated_at=at,
            )
        )
        seed_session.commit()

    with Session(database) as session:
        batch = session.get(DepositInvestmentBatchRecord, "dib-savepoint-test")
        assert batch is not None
        driver_connection = cast(
            sqlite3.Connection,
            session.connection().connection.driver_connection,
        )
        assert not driver_connection.in_transaction

        append_name = "_append_batch_event"
        append_batch_event = cast(Callable[..., None], getattr(service, append_name))
        append_batch_event(
            session,
            batch,
            kind="cancelled",
            idempotency_key="cancel:dib-savepoint-test",
            payload={"cancelled_at": at.isoformat()},
            at=at,
        )
        assert driver_connection.in_transaction
        session.rollback()

    with Session(database) as verification_session:
        event_row = verification_session.scalar(
            select(DepositInvestmentBatchEventRecord).where(
                DepositInvestmentBatchEventRecord.batch_id == "dib-savepoint-test"
            )
        )
        assert event_row is None


def test_deposit_account_lock_uses_sqlite_immediate_transaction(
    tmp_path: Path,
) -> None:
    import maxfolio.deposit_investments as service

    database = create_engine(
        f"sqlite+pysqlite:///{tmp_path / 'deposit-lock.sqlite'}",
        connect_args={"timeout": 0.1},
    )
    first_session = Session(database)
    second_session = Session(database)
    acquire_name = "_acquire_deposit_account_lock"
    acquire_lock = cast(Callable[[Session, str], None], getattr(service, acquire_name))

    acquire_lock(first_session, "acct-sim-1")

    with pytest.raises(OperationalError, match="locked"):
        acquire_lock(second_session, "acct-sim-2")

    first_session.rollback()
    second_session.rollback()


@pytest.mark.parametrize("operation", ["cancel", "process"])
def test_batch_writer_requests_sqlite_lock_before_lookup(
    monkeypatch: pytest.MonkeyPatch, operation: str
) -> None:
    import maxfolio.deposit_investments as service

    calls: list[object] = []

    class SqliteSession:
        def get_bind(self) -> object:
            return SimpleNamespace(dialect=SimpleNamespace(name="sqlite"))

        def scalar(self, _statement: object) -> None:
            calls.append("lookup")
            return None

    def record_lock(_session: Session, *, immediate: bool = False) -> None:
        calls.append(("lock", immediate))

    monkeypatch.setattr(service, "ensure_outer_transaction", record_lock)
    session = cast(Session, SqliteSession())
    now = datetime(2026, 7, 7, 13, 31, tzinfo=UTC)

    if operation == "cancel":
        with pytest.raises(DepositInvestmentError):
            service.cancel_batch(session, "dib-missing", cancelled_at=now)
    else:
        assert service.process_due_batch(session, "dib-missing", evaluated_at=now) == {
            "status": "missing",
            "scheduled_for": None,
        }

    assert calls == [("lock", True), "lookup"]


def test_native_template_validation_is_classified_as_consolidation_input_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio_native

    def reject_template(_payload: str) -> str:
        raise ValueError("duplicate sleeve IDs")

    monkeypatch.setattr(maxfolio_native, "consolidate_intentions_json", reject_template)
    request = ConsolidationRequestDTO.model_validate(
        {
            "consolidation_id": "cons-invalid-template",
            "evaluation_day": 1,
            "persist": False,
            "quotes": [
                {
                    "instrument_id": "VTI_SYN",
                    "symbol": "VTI_SYN",
                    "currency": "USD",
                    "quote_price": "10",
                    "adv_quantity": "1000",
                }
            ],
            "sleeves": [
                {
                    "sleeve_id": "sleeve-core",
                    "account_id": "acct-sim-1",
                    "decision_id": "decision-a",
                },
                {
                    "sleeve_id": "sleeve-core",
                    "account_id": "acct-sim-1",
                    "decision_id": "decision-b",
                },
            ],
        }
    )

    with pytest.raises(ConsolidationInputError, match="duplicate sleeve IDs"):
        run_intention_consolidation(request, commit=False)


def test_get_policy_bounds_default_and_explicit_list_size() -> None:
    from maxfolio.deposit_investments import get_policy

    session = _session()
    updated_at = datetime(2026, 7, 6, 12, 0, tzinfo=UTC)
    for index in range(101):
        session.add(
            DepositInvestmentPolicyRecord(
                environment="simulated",
                account_id=f"acct-{index:03d}",
                consolidation_template_id="cons-template",
                authorization_template_id="auth-template",
                calendar_id="SYNTH_EXCHANGE",
                session_kind="regular",
                cancellation_lead_seconds=86_400,
                cancellation_enabled=True,
                enabled=True,
                policy_version=1,
                updated_at=updated_at,
            )
        )
    session.commit()

    default_page = get_policy(session)
    explicit_page = get_policy(session, limit=2)
    account_page = get_policy(session, account_id="acct-100", limit=2)

    assert len(default_page) == 100
    assert [policy.account_id for policy in explicit_page] == ["acct-000", "acct-001"]
    assert [policy.account_id for policy in account_page] == ["acct-100"]


def test_deposit_membership_model_includes_batch_lookup_index() -> None:
    table = Base.metadata.tables["deposit_investment_batch_deposits"]
    indexes = {
        str(index.name): tuple(column.name for column in index.columns)
        for index in table.indexes
    }

    assert indexes["ix_deposit_batch_deposits_batch"] == ("environment", "batch_id")
    assert indexes["ix_deposit_batch_deposits_journal"] == (
        "environment",
        "linked_journal_entry_id",
    )


def test_list_batches_loads_all_deposit_memberships_in_one_query() -> None:
    from maxfolio.deposit_investments import list_batches

    database = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(database)
    session = Session(database)
    at = datetime(2026, 7, 6, 12, 0, tzinfo=UTC)
    for index in range(3):
        batch_id = f"dib-list-{index}"
        session.add(
            DepositInvestmentBatchRecord(
                batch_id=batch_id,
                environment="simulated",
                account_id="acct-sim-1",
                currency="USD",
                calendar_id="SYNTH_EXCHANGE",
                calendar_hash="a" * 64,
                policy_version=1,
                policy_snapshot={"cancellation_enabled": True},
                queued_amount_str="100.00",
                scheduled_for=at + timedelta(days=1, seconds=index),
                cancellation_cutoff=at,
                status="scheduled",
                order_graph_id=None,
                last_refusal_codes=[],
                created_at=at + timedelta(seconds=index),
                updated_at=at,
            )
        )
        session.add(
            DepositInvestmentBatchDepositRecord(
                environment="simulated",
                source_event_id=f"event-{index}",
                batch_id=batch_id,
                linked_journal_entry_id=f"journal-{index}",
                sleeve_id="sleeve-default",
                amount_str="100.00",
                currency="USD",
                source_content_hash="b" * 64,
                created_at=at,
            )
        )
    session.commit()

    membership_queries: list[str] = []

    def record_membership_query(
        _connection: object,
        _cursor: object,
        statement: str,
        _parameters: object,
        _context: object,
        _executemany: bool,
    ) -> None:
        if "FROM deposit_investment_batch_deposits" in statement:
            membership_queries.append(statement)

    event.listen(database, "before_cursor_execute", record_membership_query)
    batches = list_batches(session, account_id="acct-sim-1", limit=3)

    assert len(batches) == 3
    assert [batch.deposit_event_ids for batch in batches] == [
        ["event-2"],
        ["event-1"],
        ["event-0"],
    ]
    assert len(membership_queries) == 1


def test_fresh_margin_debt_sums_current_simulated_sleeve_debt() -> None:
    import maxfolio.deposit_investments as service

    calculate = cast(
        Callable[[Session, str, str], Decimal],
        getattr(service, "_fresh_margin_debt", None),
    )
    assert callable(calculate)

    session = _session()
    for sleeve_id, borrowed in (("sleeve-a", "10.00"), ("sleeve-b", "15.25")):
        session.add(
            VirtualSleeveCashRecord(
                environment="simulated",
                ledger_account_id="acct-sim-1",
                sleeve_id=sleeve_id,
                currency="USD",
                balance_str="100.00",
                reserved_str="0",
                borrowed_str=borrowed,
                money_scale=2,
                residual_mode="largest_remainder",
                replay_hash="f" * 64,
                policy_version="v1",
                updated_at=datetime(2026, 7, 6, tzinfo=UTC),
            )
        )
    session.flush()

    assert calculate(session, "acct-sim-1", "USD") == Decimal("25.25")


def test_fresh_margin_debt_fails_closed_without_current_cash_projection() -> None:
    import maxfolio.deposit_investments as service

    calculate = cast(
        Callable[[Session, str, str], Decimal],
        getattr(service, "_fresh_margin_debt", None),
    )
    assert callable(calculate)

    with pytest.raises(
        DepositInvestmentError, match="fresh margin debt is unavailable"
    ):
        calculate(_session(), "acct-sim-1", "USD")


def test_fresh_margin_debt_fails_closed_without_cross_currency_conversion() -> None:
    import maxfolio.deposit_investments as service

    calculate = cast(
        Callable[[Session, str, str], Decimal],
        getattr(service, "_fresh_margin_debt", None),
    )
    assert callable(calculate)
    session = _session()
    session.add(
        VirtualSleeveCashRecord(
            environment="simulated",
            ledger_account_id="acct-sim-1",
            sleeve_id="sleeve-eur",
            currency="EUR",
            balance_str="0",
            reserved_str="0",
            borrowed_str="10.00",
            money_scale=2,
            residual_mode="largest_remainder",
            replay_hash="f" * 64,
            policy_version="v1",
            updated_at=datetime(2026, 7, 6, tzinfo=UTC),
        )
    )
    session.add(
        VirtualSleeveCashRecord(
            environment="simulated",
            ledger_account_id="acct-sim-1",
            sleeve_id="sleeve-usd",
            currency="USD",
            balance_str="0",
            reserved_str="0",
            borrowed_str="0",
            money_scale=2,
            residual_mode="largest_remainder",
            replay_hash="e" * 64,
            policy_version="v1",
            updated_at=datetime(2026, 7, 6, tzinfo=UTC),
        )
    )
    session.flush()

    with pytest.raises(DepositInvestmentError, match="currency is unsupported"):
        calculate(session, "acct-sim-1", "USD")


def test_authorization_balance_payload_preserves_fresh_margin_debt() -> None:
    import maxfolio.deposit_investments as service

    build_buckets = cast(
        Callable[..., dict[str, object]],
        getattr(service, "_fresh_authorization_balance_buckets", None),
    )
    assert callable(build_buckets)

    buckets = build_buckets(
        {"margin_debt": "0"},
        settled_cash=Decimal("120.00"),
        open_order_reserved=Decimal("5.00"),
        cash_reserve=Decimal("10.00"),
        margin_debt=Decimal("25.25"),
        currency="USD",
    )

    assert buckets["margin_debt"] == "25.25"


def test_scheduled_authorization_refreshes_capability_preclearance_and_risk_inputs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service
    from maxfolio.compliance import LoadedCompliancePolicy
    from maxfolio.sleeves import CapabilityCheckRequest, CapabilityCheckResponse

    seen_gate_requests: list[dict[str, object]] = []

    current_policy = LoadedCompliancePolicy(
        pack_id="policy-current",
        policy_version="compliance-current",
        policy_hash="c" * 64,
        blocked_symbols=[],
        blocked_instrument_classes=[],
        restricted_wrapper_traits=[],
        preclearance_required=True,
        attestation_max_age_s=300,
        require_verified_etf_wrappers=True,
        is_synthetic_template=False,
        effective_from="2026-01-01",
        effective_until=None,
    )

    def evaluate_gate(request: CapabilityCheckRequest) -> CapabilityCheckResponse:
        seen_gate_requests.append(
            cast(dict[str, object], request.model_dump(mode="json"))
        )
        return CapabilityCheckResponse(
            allowed=False,
            manifest_version="1.0.0",
            execution_mode=request.execution_mode,
            refusal_codes=["compliance_preclearance_unavailable"],
            reasons=[],
        )

    monkeypatch.setattr(
        service,
        "load_external_compliance_policy_from_env",
        lambda: current_policy,
    )
    monkeypatch.setattr(service, "check_capabilities_payload", evaluate_gate)

    template: dict[str, object] = {
        "evaluated_at": "2026-07-08T12:30:00Z",
        "preclearance_granted": True,
        "risk_engine_veto": False,
        "risk_engine_veto_reason": None,
        "capability_gate_request": {
            "required": {},
            "broker": {},
            "account_permissions": {},
            "user_config": {},
            "execution_mode": "broker_paper",
            "compliance_policy": {"policy_version": "stale"},
            "compliance_attestation": {"age_s": 60},
        },
    }
    result = cast(
        ConsolidationResultDTO,
        SimpleNamespace(
            selected=SimpleNamespace(
                risk=SimpleNamespace(breached_limits=["max_portfolio_volatility"])
            )
        ),
    )

    safety_inputs = service.fresh_authorization_safety_inputs(
        template, result, as_of=datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    )

    assert safety_inputs["preclearance_granted"] is False
    assert safety_inputs["risk_engine_veto"] is True
    assert safety_inputs["risk_engine_veto_reason"] == "max_portfolio_volatility"
    assert seen_gate_requests[0]["compliance_policy"] == {
        "policy_version": "compliance-current",
        "policy_hash": "c" * 64,
        "blocked_symbols": [],
        "blocked_instrument_classes": [],
        "restricted_wrapper_traits": [],
        "preclearance_required": True,
        "attestation_max_age_s": 300,
        "require_verified_etf_wrappers": True,
    }
    assert seen_gate_requests[0]["is_mutating"] is True
    assert (
        cast(dict[str, object], seen_gate_requests[0]["compliance_attestation"])[
            "age_s"
        ]
        == 3660
    )


def test_scheduled_authorization_fails_closed_without_current_compliance_policy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service
    from maxfolio.sleeves import CapabilityCheckRequest, CapabilityCheckResponse

    def allow_capability_gate(
        request: CapabilityCheckRequest,
    ) -> CapabilityCheckResponse:
        return CapabilityCheckResponse(
            allowed=True,
            manifest_version="1.0.0",
            execution_mode=request.execution_mode,
            refusal_codes=[],
            reasons=[],
        )

    monkeypatch.setattr(
        service, "load_external_compliance_policy_from_env", lambda: None
    )
    monkeypatch.setattr(
        service,
        "check_capabilities_payload",
        allow_capability_gate,
    )
    template: dict[str, object] = {
        "evaluated_at": "2026-07-08T13:30:00Z",
        "capability_gate_request": {
            "required": {},
            "broker": {},
            "account_permissions": {},
            "user_config": {},
            "execution_mode": "broker_paper",
        },
    }
    result = cast(
        ConsolidationResultDTO,
        SimpleNamespace(
            selected=SimpleNamespace(risk=SimpleNamespace(breached_limits=[]))
        ),
    )

    safety_inputs = service.fresh_authorization_safety_inputs(
        template, result, as_of=datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    )

    assert safety_inputs["preclearance_granted"] is False


def test_scheduled_authorization_recomputes_compliance_policy_expiry(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service
    from maxfolio.compliance import LoadedCompliancePolicy
    from maxfolio.sleeves import CapabilityCheckRequest, CapabilityCheckResponse

    policy = LoadedCompliancePolicy(
        pack_id="policy-expired",
        policy_version="compliance-current",
        policy_hash="c" * 64,
        blocked_symbols=[],
        blocked_instrument_classes=[],
        restricted_wrapper_traits=[],
        preclearance_required=True,
        attestation_max_age_s=300,
        require_verified_etf_wrappers=True,
        is_synthetic_template=False,
        effective_from="2026-01-01",
        effective_until="2026-07-08",
    )
    seen: list[dict[str, object]] = []

    def allow_gate(request: CapabilityCheckRequest) -> CapabilityCheckResponse:
        seen.append(cast(dict[str, object], request.model_dump(mode="json")))
        return CapabilityCheckResponse(
            allowed=True,
            manifest_version="1.0.0",
            execution_mode=request.execution_mode,
            refusal_codes=[],
            reasons=[],
        )

    monkeypatch.setattr(
        service, "load_external_compliance_policy_from_env", lambda: policy
    )
    monkeypatch.setattr(service, "check_capabilities_payload", allow_gate)
    template: dict[str, object] = {
        "evaluated_at": "2026-07-08T13:30:00Z",
        "preclearance_granted": True,
        "risk_engine_veto": False,
        "capability_gate_request": {
            "required": {},
            "broker": {},
            "account_permissions": {},
            "user_config": {},
            "execution_mode": "broker_paper",
            "compliance_attestation": {"age_s": 10, "effective_active": True},
        },
    }
    result = cast(
        ConsolidationResultDTO,
        SimpleNamespace(
            selected=SimpleNamespace(risk=SimpleNamespace(breached_limits=[]))
        ),
    )

    safety_inputs = service.fresh_authorization_safety_inputs(
        template, result, as_of=datetime(2026, 7, 9, 13, 30, tzinfo=UTC)
    )

    assert safety_inputs["preclearance_granted"] is False
    assert (
        cast(dict[str, object], seen[0]["compliance_attestation"])["effective_active"]
        is False
    )


def test_scheduled_authorization_rounds_elapsed_attestation_age_up(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service
    from maxfolio.compliance import LoadedCompliancePolicy
    from maxfolio.sleeves import CapabilityCheckRequest, CapabilityCheckResponse

    policy = LoadedCompliancePolicy(
        pack_id="policy-current",
        policy_version="compliance-current",
        policy_hash="c" * 64,
        blocked_symbols=[],
        blocked_instrument_classes=[],
        restricted_wrapper_traits=[],
        preclearance_required=True,
        attestation_max_age_s=300,
        require_verified_etf_wrappers=True,
        is_synthetic_template=False,
        effective_from="2026-01-01",
        effective_until=None,
    )
    seen: list[dict[str, object]] = []

    def allow_gate(request: CapabilityCheckRequest) -> CapabilityCheckResponse:
        seen.append(cast(dict[str, object], request.model_dump(mode="json")))
        return CapabilityCheckResponse(
            allowed=True,
            manifest_version="1.0.0",
            execution_mode=request.execution_mode,
            refusal_codes=[],
            reasons=[],
        )

    monkeypatch.setattr(
        service, "load_external_compliance_policy_from_env", lambda: policy
    )
    monkeypatch.setattr(service, "check_capabilities_payload", allow_gate)
    template: dict[str, object] = {
        "evaluated_at": "2026-07-08T12:30:00Z",
        "capability_gate_request": {
            "required": {},
            "broker": {},
            "account_permissions": {},
            "user_config": {},
            "execution_mode": "broker_paper",
            "compliance_attestation": {"age_s": 300, "effective_active": True},
        },
    }
    result = cast(
        ConsolidationResultDTO,
        SimpleNamespace(
            selected=SimpleNamespace(risk=SimpleNamespace(breached_limits=[]))
        ),
    )

    service.fresh_authorization_safety_inputs(
        template,
        result,
        as_of=datetime(2026, 7, 8, 12, 30, 0, 100_000, tzinfo=UTC),
    )

    assert cast(dict[str, object], seen[0]["compliance_attestation"])["age_s"] == 301


def test_replaying_reversed_deposit_returns_existing_membership_before_validation(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    batch = SimpleNamespace(batch_id="dib-existing", status="scheduled")
    prior = SimpleNamespace(batch_id="dib-existing")

    class ExistingMembershipSession:
        def get(self, model: object, _key: object) -> object:
            if model is DepositInvestmentBatchDepositRecord:
                return prior
            raise AssertionError(f"unexpected get model: {model!r}")

        def scalar(self, _statement: object) -> object:
            return batch

    def validation_must_not_run(*_args: object, **_kwargs: object) -> object:
        pytest.fail("replay validated a journal after membership already existed")

    monkeypatch.setattr(service, "_validate_settled_inflow", validation_must_not_run)
    event = SimpleNamespace(
        event_id="deposit-replayed",
        recorded_at=datetime(2026, 7, 8, tzinfo=UTC),
    )

    enqueue_name = "_enqueue_deposit"
    enqueue_deposit = cast(
        Callable[
            [
                Session,
                DepositInvestmentPolicyRecord,
                VirtualOwnershipEventRecord,
                dict[str, object],
            ],
            DepositInvestmentBatchRecord | None,
        ],
        getattr(service, enqueue_name),
    )
    result = enqueue_deposit(
        cast(Session, ExistingMembershipSession()),
        cast(DepositInvestmentPolicyRecord, SimpleNamespace()),
        cast(VirtualOwnershipEventRecord, event),
        {},
    )

    assert result is batch


def test_policy_backfill_skips_reversed_deposit_without_existing_membership(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    class ReversedDepositSession:
        def __init__(self) -> None:
            self.reversal_queries = 0

        def get(self, model: object, _key: object) -> object:
            if model is JournalEntryRecord:
                return SimpleNamespace(
                    entry_id="journal-deposit", reverses_entry_id=None
                )
            if model is DepositInvestmentBatchDepositRecord:
                return None
            raise AssertionError(f"unexpected get model: {model!r}")

        def scalars(self, _statement: object) -> object:
            self.reversal_queries += 1
            rows = (
                [
                    SimpleNamespace(
                        entry_id="journal-reversal",
                        reverses_entry_id="journal-deposit",
                    )
                ]
                if self.reversal_queries == 1
                else []
            )
            return SimpleNamespace(all=lambda: rows)

    def validation_must_not_run(*_args: object, **_kwargs: object) -> object:
        pytest.fail("policy backfill tried to queue a reversed deposit")

    monkeypatch.setattr(service, "_validate_settled_inflow", validation_must_not_run)
    event = SimpleNamespace(
        event_id="deposit-reversed",
        recorded_at=datetime(2026, 7, 8, tzinfo=UTC),
        linked_journal_entry_id="journal-deposit",
    )

    enqueue_name = "_enqueue_deposit"
    enqueue_deposit = cast(
        Callable[
            [
                Session,
                DepositInvestmentPolicyRecord,
                VirtualOwnershipEventRecord,
                dict[str, object],
            ],
            DepositInvestmentBatchRecord | None,
        ],
        getattr(service, enqueue_name),
    )
    result = enqueue_deposit(
        cast(Session, ReversedDepositSession()),
        cast(DepositInvestmentPolicyRecord, SimpleNamespace()),
        cast(VirtualOwnershipEventRecord, event),
        {},
    )

    assert result is None


def test_policy_backfill_schedules_new_historical_deposit_from_assessment_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    recorded_at = datetime(2026, 7, 6, 13, 0, tzinfo=UTC)
    assessed_at = datetime(2026, 7, 7, 13, 0, tzinfo=UTC)
    policy = DepositInvestmentPolicyRecord(
        environment="simulated",
        account_id="acct-sim-1",
        consolidation_template_id="cons-template",
        authorization_template_id="auth-template",
        calendar_id="SYNTH_EXCHANGE",
        session_kind="regular",
        cancellation_lead_seconds=86_400,
        cancellation_enabled=True,
        enabled=True,
        policy_version=1,
        updated_at=assessed_at,
    )
    event_row = SimpleNamespace(
        event_id="deposit-historical-backfill",
        recorded_at=recorded_at,
        linked_journal_entry_id="journal-historical-backfill",
        content_hash="b" * 64,
    )

    def no_reversal(_session: Session, _row: VirtualOwnershipEventRecord) -> None:
        return None

    def valid_inflow(
        _session: Session,
        _policy: DepositInvestmentPolicyRecord,
        _row: VirtualOwnershipEventRecord,
        _payload: dict[str, object],
    ) -> tuple[Decimal, str, str]:
        return Decimal("100.00"), "sleeve-default", "USD"

    def load_layers(
        _session: Session,
        *,
        calendar_ids: Sequence[str] | None = None,
        extra_layers: Sequence[CalendarLayerDTO] = (),
        include_repo_packs: bool = True,
    ) -> list[CalendarLayerDTO]:
        del calendar_ids, extra_layers, include_repo_packs
        return []

    monkeypatch.setattr(service, "_deposit_reversal_entry_id", no_reversal)
    monkeypatch.setattr(service, "_validate_settled_inflow", valid_inflow)
    monkeypatch.setattr(service, "load_calendar_layers", load_layers)
    scheduling_times: list[datetime] = []

    def next_session(
        _layers: object,
        *,
        recorded_at: datetime,
        **_kwargs: object,
    ) -> tuple[datetime, datetime, str]:
        scheduling_times.append(recorded_at)
        return (
            recorded_at + timedelta(days=1, minutes=30),
            recorded_at + timedelta(minutes=30),
            "a" * 64,
        )

    monkeypatch.setattr(service, "next_eligible_session", next_session)
    enqueue_name = "_enqueue_deposit"
    enqueue = cast(
        Callable[..., DepositInvestmentBatchRecord | None],
        getattr(service, enqueue_name),
    )
    batch = enqueue(
        session,
        policy,
        cast(VirtualOwnershipEventRecord, event_row),
        {},
        reassessment_at=assessed_at,
    )

    assert scheduling_times == [assessed_at]
    assert batch is not None
    assert batch.scheduled_for == assessed_at + timedelta(days=1, minutes=30)
    assert batch.cancellation_cutoff == assessed_at + timedelta(minutes=30)


def test_reversed_deposit_is_excluded_without_blocking_other_batch_deposits(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    long_source_event_id = "d" * 128
    long_journal_entry_id = "j" * 128
    long_reversal_entry_id = "r" * 128
    deposits = [
        SimpleNamespace(
            source_event_id="deposit-valid",
            linked_journal_entry_id="journal-valid",
        ),
        SimpleNamespace(
            source_event_id=long_source_event_id,
            linked_journal_entry_id=long_journal_entry_id,
        ),
    ]

    class DepositSession:
        def __init__(self) -> None:
            self.reversal_checks = 0

        def get(self, _model: object, key: tuple[str, str]) -> object:
            del _model, key
            raise AssertionError("due deposit journal lookups must be batched")

        def scalars(self, statement: object) -> object:
            if "journal_entries.reverses_entry_id IN" in str(statement):
                self.reversal_checks += 1
                rows = (
                    [
                        SimpleNamespace(
                            entry_id=long_reversal_entry_id,
                            reverses_entry_id=long_journal_entry_id,
                        )
                    ]
                    if self.reversal_checks == 1
                    else []
                )
            else:
                rows = [
                    SimpleNamespace(
                        entry_id="journal-valid",
                        reverses_entry_id=None,
                    ),
                    SimpleNamespace(
                        entry_id=long_journal_entry_id,
                        reverses_entry_id=None,
                    ),
                ]
            return SimpleNamespace(all=lambda: rows)

    emitted: list[tuple[str, str, dict[str, object]]] = []
    fake_session = DepositSession()

    def fake_batch_deposits(
        _session: Session, _batch: DepositInvestmentBatchRecord
    ) -> list[DepositInvestmentBatchDepositRecord]:
        return cast(list[DepositInvestmentBatchDepositRecord], deposits)

    def record_exclusion(
        _session: Session,
        _batch: DepositInvestmentBatchRecord,
        *,
        kind: str,
        idempotency_key: str,
        payload: dict[str, object],
        at: datetime,
    ) -> None:
        emitted.append((kind, idempotency_key, payload))

    monkeypatch.setattr(service, "_batch_deposits", fake_batch_deposits)
    monkeypatch.setattr(service, "_append_batch_event", record_exclusion)
    batch = cast(DepositInvestmentBatchRecord, SimpleNamespace(batch_id="dib-test"))

    eligible = service.eligible_batch_deposits(
        cast(Session, fake_session),
        batch,
        at=datetime(2026, 7, 8, 13, 30, tzinfo=UTC),
    )

    assert [item.source_event_id for item in eligible] == ["deposit-valid"]
    assert emitted == [
        (
            "deposit_excluded",
            emitted[0][1],
            {
                "source_event_id": long_source_event_id,
                "linked_journal_entry_id": long_journal_entry_id,
                "reversal_entry_id": long_reversal_entry_id,
                "reason": "journal_reversed",
            },
        )
    ]
    assert len(emitted[0][1]) <= 192


def test_due_batch_deposit_journal_lookups_are_batched(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    deposits = [
        SimpleNamespace(
            source_event_id=f"deposit-{index}",
            linked_journal_entry_id=f"journal-{index}",
        )
        for index in range(1001)
    ]
    journal_rows: list[object] = [
        SimpleNamespace(entry_id=f"journal-{index}", reverses_entry_id=None)
        for index in range(1001)
    ]

    class ScalarRows:
        def __init__(self, rows: list[object]) -> None:
            self.rows = rows

        def all(self) -> list[object]:
            return self.rows

    class DepositSession:
        def __init__(self) -> None:
            self.journal_queries = 0
            self.reversal_queries = 0

        def get(self, _model: object, key: tuple[str, str]) -> object:
            del _model, key
            raise AssertionError("due deposit journal lookups must be batched")

        def scalars(self, statement: object) -> object:
            if "journal_entries.reverses_entry_id IN" in str(statement):
                self.reversal_queries += 1
                return ScalarRows([])
            self.journal_queries += 1
            return ScalarRows(journal_rows)

    fake_session = DepositSession()

    def fake_batch_deposits(
        _session: Session, _batch: DepositInvestmentBatchRecord
    ) -> list[DepositInvestmentBatchDepositRecord]:
        return cast(list[DepositInvestmentBatchDepositRecord], deposits)

    monkeypatch.setattr(service, "_batch_deposits", fake_batch_deposits)
    batch = cast(DepositInvestmentBatchRecord, SimpleNamespace(batch_id="dib-large"))

    eligible = service.eligible_batch_deposits(
        cast(Session, fake_session),
        batch,
        at=datetime(2026, 7, 8, 13, 30, tzinfo=UTC),
    )

    assert len(eligible) == 1001
    assert fake_session.journal_queries == 3
    assert fake_session.reversal_queries == 3


def test_reversing_a_deposit_reversal_restores_deposit_eligibility() -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    scheduled = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=scheduled,
        cancellation_cutoff=scheduled - timedelta(hours=24),
    )
    journal_ids = (
        ("journal-deposit-double-reversal", None),
        ("journal-deposit-reversal", "journal-deposit-double-reversal"),
        ("journal-deposit-reversal-reversed", "journal-deposit-reversal"),
    )
    session.add_all(
        [
            JournalEntryRecord(
                environment="simulated",
                entry_id=entry_id,
                idempotency_key=entry_id,
                external_event_id=None,
                effective_at=scheduled,
                recorded_at=scheduled,
                reverses_entry_id=reverses_entry_id,
                description="Synthetic deposit reversal chain",
                content_hash=hashlib.sha256(entry_id.encode()).hexdigest(),
                entry_json={},
            )
            for entry_id, reverses_entry_id in journal_ids
        ]
    )
    session.add(
        VirtualOwnershipEventRecord(
            environment="simulated",
            event_id="deposit-double-reversal-event",
            idempotency_key="deposit-double-reversal-event",
            sequence_no=1,
            event_kind="external_cash_flow",
            ledger_account_id="acct-sim-1",
            currency="USD",
            effective_at=scheduled,
            recorded_at=scheduled,
            linked_journal_entry_id="journal-deposit-double-reversal",
            content_hash="d" * 64,
            event_json={"payload": {"kind": "external_cash_flow"}},
        )
    )
    deposit = DepositInvestmentBatchDepositRecord(
        environment="simulated",
        source_event_id="deposit-double-reversal-event",
        batch_id=batch.batch_id,
        linked_journal_entry_id="journal-deposit-double-reversal",
        sleeve_id="sleeve-core",
        amount_str="100.00",
        currency="USD",
        source_content_hash="d" * 64,
        created_at=scheduled,
    )
    session.add(deposit)
    session.commit()

    eligible = service.eligible_batch_deposits(session, batch, at=scheduled)

    assert [item.source_event_id for item in eligible] == [
        "deposit-double-reversal-event"
    ]
    assert session.query(DepositInvestmentBatchEventRecord).count() == 0


@pytest.mark.parametrize("reversal_count", [1, 2])
def test_deposit_inflow_validation_uses_reversal_chain_parity(
    reversal_count: int,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    at = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    original_id = "journal-inflow-parity-original"
    session.add(
        LedgerAccountRecord(
            environment="simulated",
            ledger_account_id="acct-sim-1",
            account_type="asset",
            currency="USD",
            code="1010",
        )
    )
    session.add(
        JournalEntryRecord(
            environment="simulated",
            entry_id=original_id,
            idempotency_key=original_id,
            external_event_id=None,
            effective_at=at,
            recorded_at=at,
            reverses_entry_id=None,
            description="Synthetic settled deposit",
            content_hash="e" * 64,
            entry_json={},
        )
    )
    session.add(
        JournalLineRecord(
            environment="simulated",
            entry_id=original_id,
            line_index=0,
            ledger_account_id="acct-sim-1",
            side="debit",
            currency="USD",
            amount_str="100.00",
            scale=2,
            memo=None,
        )
    )
    previous_id = original_id
    for index in range(reversal_count):
        reversal_id = f"journal-inflow-parity-reversal-{index + 1}"
        session.add(
            JournalEntryRecord(
                environment="simulated",
                entry_id=reversal_id,
                idempotency_key=reversal_id,
                external_event_id=None,
                effective_at=at,
                recorded_at=at,
                reverses_entry_id=previous_id,
                description="Synthetic deposit reversal",
                content_hash=hashlib.sha256(reversal_id.encode()).hexdigest(),
                entry_json={},
            )
        )
        previous_id = reversal_id
    session.commit()

    source = cast(
        VirtualOwnershipEventRecord,
        SimpleNamespace(
            linked_journal_entry_id=original_id,
            ledger_account_id="acct-sim-1",
            currency="USD",
        ),
    )
    reversal_name = "_deposit_reversal_entry_id"
    reversal_entry_id = cast(Callable[..., str | None], getattr(service, reversal_name))
    validation_name = "_validate_settled_inflow"
    validate_inflow = cast(
        Callable[..., tuple[Decimal, str, str]], getattr(service, validation_name)
    )
    effective_reversal_id = reversal_entry_id(session, source)

    if reversal_count % 2 == 1:
        assert effective_reversal_id == previous_id
        with pytest.raises(DepositInvestmentError, match="missing or reversed"):
            validate_inflow(
                session,
                cast(DepositInvestmentPolicyRecord, SimpleNamespace()),
                source,
                {"sleeve_id": "sleeve-core", "amount": "100.00"},
            )
    else:
        assert effective_reversal_id is None
        assert validate_inflow(
            session,
            cast(DepositInvestmentPolicyRecord, SimpleNamespace()),
            source,
            {"sleeve_id": "sleeve-core", "amount": "100.00"},
        ) == (Decimal("100.00"), "sleeve-core", "USD")


def test_due_batch_with_only_reversed_deposits_closes_as_no_op(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    scheduled = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=scheduled,
        cancellation_cutoff=scheduled - timedelta(hours=24),
    )
    deposit_journal = JournalEntryRecord(
        environment="simulated",
        entry_id="journal-reversed-deposit",
        idempotency_key="deposit-reversed-original",
        external_event_id=None,
        effective_at=scheduled,
        recorded_at=scheduled,
        reverses_entry_id=None,
        description="Synthetic deposit later reversed",
        content_hash="a" * 64,
        entry_json={},
    )
    reversal_journal = JournalEntryRecord(
        environment="simulated",
        entry_id="journal-reversal",
        idempotency_key="deposit-reversal",
        external_event_id=None,
        effective_at=scheduled,
        recorded_at=scheduled,
        reverses_entry_id="journal-reversed-deposit",
        description="Synthetic reversal",
        content_hash="b" * 64,
        entry_json={},
    )
    session.add_all(
        [
            deposit_journal,
            reversal_journal,
            CashBalanceProjectionRecord(
                environment="simulated",
                ledger_account_id="acct-sim-1",
                currency="USD",
                debit_total_str="100.00",
                credit_total_str="0.00",
                net_balance_str="100.00",
                scale=2,
                last_entry_id="journal-reversed-deposit",
                updated_at=scheduled,
            ),
            VirtualOwnershipEventRecord(
                environment="simulated",
                event_id="deposit-reversed-event",
                idempotency_key="deposit-reversed-event",
                sequence_no=1,
                event_kind="external_cash_flow",
                ledger_account_id="acct-sim-1",
                currency="USD",
                effective_at=scheduled,
                recorded_at=scheduled,
                linked_journal_entry_id="journal-reversed-deposit",
                content_hash="c" * 64,
                event_json={"payload": {"kind": "external_cash_flow"}},
            ),
            DepositInvestmentBatchDepositRecord(
                environment="simulated",
                source_event_id="deposit-reversed-event",
                batch_id=batch.batch_id,
                linked_journal_entry_id="journal-reversed-deposit",
                sleeve_id="sleeve-core",
                amount_str="100.00",
                currency="USD",
                source_content_hash="c" * 64,
                created_at=scheduled,
            ),
        ]
    )
    session.commit()

    def resolve_due_window(
        _session: Session,
        _batch_row: DepositInvestmentBatchRecord,
        _now: datetime,
    ) -> tuple[ResolvedDayDTO, CalendarLayerDTO]:
        return cast(
            ResolvedDayDTO,
            SimpleNamespace(date="2026-07-08", status="open", sessions=[], reason=None),
        ), cast(CalendarLayerDTO, SimpleNamespace())

    monkeypatch.setattr(service, "_session_for_batch", resolve_due_window)
    result = process_due_batch(
        session, batch.batch_id, evaluated_at=scheduled + timedelta(minutes=1)
    )

    assert result == {"status": "no_op", "scheduled_for": None}
    refreshed = session.get(DepositInvestmentBatchRecord, batch.batch_id)
    assert refreshed is not None
    assert refreshed.status == "no_op"
    events = session.query(DepositInvestmentBatchEventRecord).all()
    assert {event.event_kind for event in events} == {"deposit_excluded", "no_op"}


def _batch(
    session: Session,
    *,
    scheduled_for: datetime,
    cancellation_cutoff: datetime,
    status: str = "scheduled",
) -> DepositInvestmentBatchRecord:
    row = DepositInvestmentBatchRecord(
        batch_id="dib-cutoff-test",
        environment="simulated",
        account_id="acct-sim-1",
        currency="USD",
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_version=1,
        policy_snapshot={"cancellation_enabled": True},
        queued_amount_str="100.00",
        scheduled_for=scheduled_for,
        cancellation_cutoff=cancellation_cutoff,
        status=status,
        order_graph_id=None,
        last_refusal_codes=[],
        created_at=scheduled_for,
        updated_at=scheduled_for,
    )
    session.add(row)
    session.commit()
    return row


def test_policy_defaults_to_full_day_cancellation_lead() -> None:
    policy = DepositInvestmentPolicyInputDTO(
        account_id="acct-sim-1",
        consolidation_template_id="cons-template",
        authorization_template_id="auth-template",
        calendar_id="SYNTH_EXCHANGE",
    )

    assert policy.cancellation_enabled is True
    assert policy.cancellation_lead_seconds == 86_400


def test_next_session_preserves_lead_across_dst_weekend(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str] = []

    def fake_resolve_day(
        _layers: object, _calendar_id: str, _kind: str, trading_date: str
    ) -> object:
        seen.append(trading_date)
        sessions = (
            [
                SimpleNamespace(
                    kind="regular",
                    open_utc="2024-03-11T13:30:00Z",
                    close_utc="2024-03-11T20:00:00Z",
                )
            ]
            if trading_date == "2024-03-11"
            else []
        )
        return SimpleNamespace(sessions=sessions, winning_source_hash="b" * 64)

    monkeypatch.setattr("maxfolio.deposit_investments.resolve_day", fake_resolve_day)
    opened, cutoff, calendar_hash = next_eligible_session(
        [],
        calendar_id="SYNTH_EXCHANGE",
        session_kind="regular",
        recorded_at=datetime(2024, 3, 8, 14, 29, tzinfo=UTC),
        cancellation_lead_seconds=86_400,
    )

    assert opened == datetime(2024, 3, 11, 13, 30, tzinfo=UTC)
    assert cutoff == datetime(2024, 3, 10, 13, 30, tzinfo=UTC)
    assert opened - datetime(2024, 3, 8, 14, 29, tzinfo=UTC) >= timedelta(hours=24)
    assert calendar_hash == "b" * 64
    assert seen == ["2024-03-09", "2024-03-10", "2024-03-11"]


def test_disabling_cancellation_does_not_apply_a_cancellation_lead(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fake_resolve_day(
        _layers: object, _calendar_id: str, _kind: str, trading_date: str
    ) -> object:
        sessions = (
            [
                SimpleNamespace(
                    kind="regular",
                    open_utc="2024-03-08T14:30:00Z",
                    close_utc="2024-03-08T21:00:00Z",
                )
            ]
            if trading_date == "2024-03-08"
            else []
        )
        return SimpleNamespace(sessions=sessions, winning_source_hash="b" * 64)

    monkeypatch.setattr("maxfolio.deposit_investments.resolve_day", fake_resolve_day)

    opened, _cutoff, _calendar_hash = next_eligible_session(
        [],
        calendar_id="SYNTH_EXCHANGE",
        session_kind="regular",
        recorded_at=datetime(2024, 3, 8, 12, 0, tzinfo=UTC),
        cancellation_lead_seconds=86_400,
        cancellation_enabled=False,
    )

    assert opened == datetime(2024, 3, 8, 14, 30, tzinfo=UTC)


def test_cancel_is_idempotent_before_cutoff() -> None:
    session = _session()
    scheduled = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    cutoff = datetime(2026, 7, 6, 13, 30, tzinfo=UTC)
    _batch(session, scheduled_for=scheduled, cancellation_cutoff=cutoff)

    first = cancel_batch(
        session, "dib-cutoff-test", cancelled_at=cutoff.replace(hour=12)
    )
    session.commit()
    second = cancel_batch(
        session, "dib-cutoff-test", cancelled_at=cutoff.replace(hour=12)
    )

    assert first.cancelled is True
    assert first.batch.status == "cancelled"
    assert second.cancelled is False
    assert second.batch.status == "cancelled"


def test_cancel_fails_at_or_after_cutoff() -> None:
    session = _session()
    scheduled = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    cutoff = datetime(2026, 7, 6, 13, 30, tzinfo=UTC)
    _batch(session, scheduled_for=scheduled, cancellation_cutoff=cutoff)

    with pytest.raises(DepositInvestmentConflictError, match="cutoff has passed"):
        cancel_batch(session, "dib-cutoff-test", cancelled_at=cutoff)


def test_cancel_reports_when_cancellation_is_disabled() -> None:
    session = _session()
    now = datetime(2026, 7, 6, 12, 0, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=now + timedelta(days=1),
        cancellation_cutoff=now + timedelta(hours=12),
    )
    batch.policy_snapshot = {"cancellation_enabled": False}
    session.commit()

    with pytest.raises(
        DepositInvestmentConflictError, match="cancellation is not enabled"
    ):
        cancel_batch(session, batch.batch_id, cancelled_at=now)


def test_policy_route_does_not_classify_import_errors_as_persistence_outages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio import api as api_mod
    from sqlalchemy.engine import Engine
    from sqlalchemy.orm import Session as SQLAlchemySession

    class FakeSession:
        def __enter__(self) -> FakeSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def begin(self) -> FakeSession:
            return self

    engine = cast(Engine, object())
    monkeypatch.setattr(api_mod, "engine", lambda: engine)

    def make_session(_engine: Engine) -> SQLAlchemySession:
        return cast(SQLAlchemySession, FakeSession())

    monkeypatch.setattr(api_mod, "Session", make_session)

    def missing_dependency(*_args: object, **_kwargs: object) -> object:
        raise ImportError("simulated missing module")

    monkeypatch.setattr(api_mod, "upsert_deposit_investment_policy", missing_dependency)
    request = api_mod.DepositInvestmentPolicyInputDTO(
        account_id="acct-sim-1",
        consolidation_template_id="cons-1",
        authorization_template_id="auth-1",
        calendar_id="SYNTH_EXCHANGE",
    )

    with pytest.raises(ImportError, match="simulated missing module"):
        api_mod.put_deposit_investment_policy(request)


def test_policy_route_maps_calendar_resolver_errors_to_503(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from fastapi import HTTPException
    from maxfolio import api as api_mod
    from sqlalchemy.engine import Engine
    from sqlalchemy.orm import Session as SQLAlchemySession

    class FakeSession:
        def __enter__(self) -> FakeSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def begin(self) -> FakeSession:
            return self

    engine = cast(Engine, object())
    monkeypatch.setattr(api_mod, "engine", lambda: engine)

    def make_session(_engine: Engine) -> SQLAlchemySession:
        return cast(SQLAlchemySession, FakeSession())

    monkeypatch.setattr(api_mod, "Session", make_session)

    def fail_calendar(*_args: object, **_kwargs: object) -> object:
        raise api_mod.CalendarError("calendar layer is malformed")

    monkeypatch.setattr(api_mod, "upsert_deposit_investment_policy", fail_calendar)
    request = api_mod.DepositInvestmentPolicyInputDTO(
        account_id="acct-sim-1",
        consolidation_template_id="cons-1",
        authorization_template_id="auth-1",
        calendar_id="SYNTH_EXCHANGE",
    )

    with pytest.raises(HTTPException) as raised:
        api_mod.put_deposit_investment_policy(request)

    assert raised.value.status_code == 503


def test_cancel_route_maps_missing_batch_by_exception_type(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service
    from fastapi import HTTPException
    from maxfolio import api as api_mod
    from sqlalchemy.engine import Engine
    from sqlalchemy.orm import Session as SQLAlchemySession

    class FakeSession:
        def __enter__(self) -> FakeSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def begin(self) -> FakeSession:
            return self

    engine = cast(Engine, object())
    monkeypatch.setattr(api_mod, "engine", lambda: engine)

    def make_session(_engine: Engine) -> SQLAlchemySession:
        return cast(SQLAlchemySession, FakeSession())

    monkeypatch.setattr(api_mod, "Session", make_session)
    not_found_type = cast(
        type[DepositInvestmentError],
        getattr(service, "DepositInvestmentNotFoundError", DepositInvestmentError),
    )

    def missing_batch(
        _session: Session, _batch_id: str, *, cancelled_at: datetime
    ) -> object:
        del cancelled_at
        raise not_found_type("missing batch record")

    monkeypatch.setattr(api_mod, "cancel_batch", missing_batch)
    with pytest.raises(HTTPException) as raised:
        api_mod.cancel_deposit_investment_batch("missing-batch")

    assert raised.value.status_code == 404


def test_rejected_duplicate_journal_event_rolls_back_source_event() -> None:
    session = _session()
    now = datetime(2026, 7, 6, 13, 0, tzinfo=UTC)
    session.add(
        LedgerAccountRecord(
            environment="simulated",
            ledger_account_id="acct-sim-1",
            account_type="asset",
            currency="USD",
            code="1010",
        )
    )
    session.add(
        DepositInvestmentPolicyRecord(
            environment="simulated",
            account_id="acct-sim-1",
            consolidation_template_id="cons-template",
            authorization_template_id="auth-template",
            calendar_id="SYNTH_EXCHANGE",
            session_kind="regular",
            cancellation_lead_seconds=86_400,
            cancellation_enabled=True,
            enabled=True,
            policy_version=1,
            updated_at=now,
        )
    )
    session.add(
        JournalEntryRecord(
            environment="simulated",
            entry_id="deposit-journal-existing",
            idempotency_key="deposit-journal-existing",
            external_event_id=None,
            effective_at=now,
            recorded_at=now,
            reverses_entry_id=None,
            description="Synthetic settled deposit",
            content_hash="a" * 64,
            entry_json={},
        )
    )
    session.add(
        JournalLineRecord(
            environment="simulated",
            entry_id="deposit-journal-existing",
            line_index=0,
            ledger_account_id="acct-sim-1",
            side="debit",
            currency="USD",
            amount_str="100.00",
            scale=2,
            memo="deposit",
        )
    )
    session.add(
        VirtualOwnershipEventRecord(
            environment="simulated",
            event_id="deposit-event-existing",
            idempotency_key="idempotency-deposit-event-existing",
            sequence_no=1,
            event_kind="external_cash_flow",
            ledger_account_id="acct-sim-1",
            currency="USD",
            effective_at=now,
            recorded_at=now,
            linked_journal_entry_id="deposit-journal-existing",
            content_hash="b" * 64,
            event_json={
                "event_id": "deposit-event-existing",
                "environment": "simulated",
                "sequence_no": 1,
                "effective_at": "2026-07-06T13:00:00Z",
                "recorded_at": "2026-07-06T13:00:00Z",
                "linked_journal_entry_id": "deposit-journal-existing",
                "account_id": "acct-sim-1",
                "currency": "USD",
                "payload": {
                    "kind": "external_cash_flow",
                    "is_deposit": True,
                    "sleeve_id": "sleeve-core",
                    "amount": "100.00",
                    "money_scale": 2,
                    "borrowing_approval": None,
                },
            },
        )
    )
    session.add(
        DepositInvestmentBatchRecord(
            batch_id="dib-existing",
            environment="simulated",
            account_id="acct-sim-1",
            currency="USD",
            calendar_id="SYNTH_EXCHANGE",
            calendar_hash="c" * 64,
            policy_version=1,
            policy_snapshot={"cancellation_enabled": True},
            queued_amount_str="100.00",
            scheduled_for=now + timedelta(days=2),
            cancellation_cutoff=now + timedelta(days=1),
            status="scheduled",
            order_graph_id=None,
            last_refusal_codes=[],
            created_at=now,
            updated_at=now,
        )
    )
    session.add(
        DepositInvestmentBatchDepositRecord(
            environment="simulated",
            source_event_id="deposit-event-existing",
            batch_id="dib-existing",
            linked_journal_entry_id="deposit-journal-existing",
            sleeve_id="sleeve-core",
            amount_str="100.00",
            currency="USD",
            source_content_hash="b" * 64,
            created_at=now,
        )
    )
    session.commit()

    request = AppendVirtualOwnershipEventRequest(
        event_id="deposit-event-duplicate-journal",
        environment="simulated",
        idempotency_key="idempotency-deposit-event-duplicate-journal",
        sequence_no=2,
        effective_at="2026-07-06T13:00:00Z",
        recorded_at="2026-07-06T13:00:00Z",
        linked_journal_entry_id="deposit-journal-existing",
        account_id="acct-sim-1",
        currency="USD",
        payload={
            "kind": "external_cash_flow",
            "is_deposit": True,
            "sleeve_id": "sleeve-core",
            "amount": "100.00",
            "money_scale": 2,
            "borrowing_approval": None,
        },
    )

    with pytest.raises(
        DepositInvestmentConflictError, match="journal entry is already queued"
    ):
        with session.begin():
            append_virtual_ownership_event(request, session=session)

    assert (
        session.get(
            VirtualOwnershipEventRecord,
            ("simulated", "deposit-event-duplicate-journal"),
        )
        is None
    )


def test_failed_first_policy_backfill_rolls_back_the_policy_insert(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    now = datetime(2026, 7, 7, 13, 0, tzinfo=UTC)
    session.add(
        VirtualOwnershipEventRecord(
            environment="simulated",
            event_id="historical-deposit-event",
            idempotency_key="historical-deposit-idempotency",
            sequence_no=1,
            event_kind="external_cash_flow",
            ledger_account_id="acct-sim-1",
            currency="USD",
            effective_at=now,
            recorded_at=now,
            linked_journal_entry_id=None,
            content_hash="a" * 64,
            event_json={"payload": {}},
        )
    )
    session.commit()

    def fail_backfill(
        _session: Session,
        _row: VirtualOwnershipEventRecord,
        *,
        reassessment_at: datetime,
    ) -> None:
        assert reassessment_at == now
        raise DepositInvestmentError("historical deposit is invalid")

    def skip_template_validation(
        _session: Session, _payload: DepositInvestmentPolicyInputDTO
    ) -> None:
        return None

    def fake_load_layers(
        _session: Session,
        *,
        calendar_ids: Sequence[str] | None = None,
        extra_layers: Sequence[CalendarLayerDTO] = (),
        include_repo_packs: bool = True,
    ) -> list[CalendarLayerDTO]:
        del calendar_ids, extra_layers, include_repo_packs
        return cast(
            list[CalendarLayerDTO],
            [SimpleNamespace(calendar_id="SYNTH_EXCHANGE", calendar_kind="trading")],
        )

    monkeypatch.setattr(service, "_validate_templates", skip_template_validation)
    monkeypatch.setattr(
        service,
        "load_calendar_layers",
        fake_load_layers,
    )
    monkeypatch.setattr(service, "_event", fail_backfill)
    payload = DepositInvestmentPolicyInputDTO(
        account_id="acct-sim-1",
        consolidation_template_id="cons-template",
        authorization_template_id="auth-template",
        calendar_id="SYNTH_EXCHANGE",
    )

    with pytest.raises(DepositInvestmentError, match="historical deposit is invalid"):
        with session.begin():
            service.upsert_policy(session, payload, at=now)

    assert (
        session.get(DepositInvestmentPolicyRecord, ("simulated", "acct-sim-1")) is None
    )


def test_calendar_unavailable_batch_can_be_cancelled_without_a_cutoff() -> None:
    session = _session()
    now = datetime(2026, 7, 7, 13, 0, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=now + timedelta(days=1),
        cancellation_cutoff=now,
    )
    batch.status = "awaiting_reassessment"
    batch.scheduled_for = None
    batch.cancellation_cutoff = None
    session.commit()

    outcome = cancel_batch(session, batch.batch_id, cancelled_at=now)

    assert outcome.cancelled is True
    assert outcome.batch.status == "cancelled"
    assert outcome.batch.scheduled_for is None
    event = session.query(DepositInvestmentBatchEventRecord).one()
    assert event.event_kind == "cancelled"


def test_due_batch_recovers_existing_graph_without_creating_another() -> None:
    session = _session()
    scheduled = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    _batch(
        session,
        scheduled_for=scheduled,
        cancellation_cutoff=scheduled - timedelta(hours=24),
    )
    graph_id = f"dig-{hashlib.sha256(b'dib-cutoff-test').hexdigest()[:32]}"
    session.add(
        PlanAuthorizationEvaluationRecord(
            authorization_id="auth-recovered",
            consolidation_id="cons-recovered",
            plan_hash="plan-recovered",
            approval_id=None,
            policy_version="auth-v1",
            policy_hash="a" * 64,
            environment="simulated",
            account_id="acct-sim-1",
            authorized=True,
            refusal_codes=[],
            request_payload={},
            verdict_payload={},
            export_manifest=None,
            created_at=scheduled,
        )
    )
    session.add(
        OrderGraphRecord(
            graph_id=graph_id,
            parent_graph_id=None,
            plan_authorization_id="auth-recovered",
            plan_hash="plan-recovered",
            plan_version=1,
            environment="simulated",
            account_id="acct-sim-1",
            fencing_token=1,
            status="pending",
            state_payload={},
            replan_proposal=None,
            created_at=scheduled,
            updated_at=scheduled,
        )
    )
    session.flush()

    outcome = process_due_batch(
        session, "dib-cutoff-test", evaluated_at=scheduled + timedelta(minutes=1)
    )

    assert outcome["status"] == "graph_created"
    batch = session.get(DepositInvestmentBatchRecord, "dib-cutoff-test")
    assert batch is not None
    assert batch.order_graph_id == graph_id
    events = session.query(DepositInvestmentBatchEventRecord).all()
    assert [event.event_kind for event in events] == ["graph_created"]
    assert events[0].payload == {
        "order_graph_id": graph_id,
        "consolidation_id": "cons-recovered",
        "authorization_id": "auth-recovered",
    }


def test_due_batch_durably_holds_existing_graph_with_missing_authorization(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    session = _session()
    scheduled = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    _batch(
        session,
        scheduled_for=scheduled,
        cancellation_cutoff=scheduled - timedelta(hours=24),
    )
    graph_id = f"dig-{hashlib.sha256(b'dib-cutoff-test').hexdigest()[:32]}"
    session.add(
        PlanAuthorizationEvaluationRecord(
            authorization_id="auth-recovered",
            consolidation_id="cons-recovered",
            plan_hash="plan-recovered",
            approval_id=None,
            policy_version="auth-v1",
            policy_hash="a" * 64,
            environment="simulated",
            account_id="acct-sim-1",
            authorized=True,
            refusal_codes=[],
            request_payload={},
            verdict_payload={},
            export_manifest=None,
            created_at=scheduled,
        )
    )
    session.add(
        OrderGraphRecord(
            graph_id=graph_id,
            parent_graph_id=None,
            plan_authorization_id="auth-recovered",
            plan_hash="plan-recovered",
            plan_version=1,
            environment="simulated",
            account_id="acct-sim-1",
            fencing_token=1,
            status="pending",
            state_payload={},
            replan_proposal=None,
            created_at=scheduled,
            updated_at=scheduled,
        )
    )
    session.flush()
    original_get = session.get

    def hide_authorization(
        model: type[OrderGraphRecord] | type[PlanAuthorizationEvaluationRecord],
        key: object,
        *args: object,
        **kwargs: object,
    ) -> object:
        if model is PlanAuthorizationEvaluationRecord:
            return None
        return original_get(model, key, *args, **kwargs)

    monkeypatch.setattr(session, "get", hide_authorization)

    outcome = process_due_batch(
        session, "dib-cutoff-test", evaluated_at=scheduled + timedelta(minutes=1)
    )

    assert outcome == {"status": "awaiting_reassessment", "scheduled_for": None}
    batch = original_get(DepositInvestmentBatchRecord, "dib-cutoff-test")
    assert batch is not None
    assert batch.last_refusal_codes == ["existing_graph_authorization_unavailable"]
    assert batch.order_graph_id is None
    assert session.query(DepositInvestmentBatchEventRecord).one().event_kind == (
        "reassessment_required"
    )


@pytest.mark.parametrize(
    (
        "template_sleeve_id",
        "deposit_sleeve_id",
        "expected_status",
        "max_order_count",
        "graph_request_count",
        "expected_refusal",
        "template_account_id",
        "processing_error",
    ),
    [
        (
            "sleeve-core",
            "sleeve-core",
            "graph_created",
            1,
            1,
            None,
            "acct-sim-1",
            None,
        ),
        (
            "sleeve-core",
            "sleeve-core",
            "raises",
            1,
            1,
            None,
            "acct-sim-1",
            TypeError("unexpected programming error"),
        ),
        (
            "sleeve-core",
            "sleeve-core",
            "awaiting_reassessment",
            1,
            1,
            "consolidation_failed",
            "acct-sim-1",
            ConsolidationError("private engine diagnostic"),
        ),
        (
            "sleeve-template",
            "sleeve-deposit",
            "awaiting_reassessment",
            1,
            1,
            "deposit_sleeve_not_in_template",
            "acct-sim-1",
            None,
        ),
        (
            "sleeve-core",
            "sleeve-core",
            "awaiting_reassessment",
            1,
            2,
            "max_order_count_exceeded",
            "acct-sim-1",
            None,
        ),
        (
            "sleeve-core",
            "sleeve-core",
            "awaiting_reassessment",
            1,
            1,
            "pipeline_template_unavailable",
            "acct-sim-1",
            None,
        ),
        (
            "sleeve-core",
            "sleeve-core",
            "awaiting_reassessment",
            1,
            1,
            "pipeline_template_invalid",
            "acct-other",
            None,
        ),
        (
            "sleeve-core",
            "sleeve-core",
            "awaiting_reassessment",
            1,
            1,
            "pipeline_template_invalid",
            "acct-sim-1",
            ConsolidationInputError("duplicate consolidation template sleeves"),
        ),
        (
            "sleeve-core",
            "sleeve-core",
            "awaiting_reassessment",
            1,
            1,
            "order_graph_conflict",
            "acct-sim-1",
            OrderGraphConflictError("cash reservation conflict"),
        ),
    ],
)
def test_due_batch_routes_every_deposit_to_a_template_sleeve(
    monkeypatch: pytest.MonkeyPatch,
    template_sleeve_id: str,
    deposit_sleeve_id: str,
    expected_status: str,
    max_order_count: int,
    graph_request_count: int,
    expected_refusal: str | None,
    template_account_id: str,
    processing_error: Exception | None,
) -> None:
    from contextlib import nullcontext

    import maxfolio.deposit_investments as service

    now = datetime(2026, 7, 7, 13, 31, tzinfo=UTC)
    batch = DepositInvestmentBatchRecord(
        batch_id="dib-selected-deposit",
        status="scheduled",
        scheduled_for=now - timedelta(minutes=1),
        account_id="acct-sim-1",
        currency="USD",
        policy_version=1,
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_snapshot={
            "consolidation_template_id": "cons-template",
            "authorization_template_id": "auth-template",
            "session_kind": "regular",
        },
        updated_at=now - timedelta(days=1),
        last_refusal_codes=[],
        order_graph_id=None,
    )
    policy = SimpleNamespace(enabled=True)
    consolidation_template = SimpleNamespace(
        request_payload={
            "consolidation_id": "cons-template",
            "evaluation_day": 1,
            "limits": {"cash_only": False},
            "quotes": [
                {
                    "instrument_id": "VTI_SYN",
                    "symbol": "VTI_SYN",
                    "currency": "USD",
                    "quote_price": "10",
                    "adv_quantity": "1000000",
                    "cost_model": {"fixed_fee": "0.50"},
                }
            ],
            "sleeves": [
                {
                    "sleeve_id": template_sleeve_id,
                    "environment": "simulated",
                    "account_id": template_account_id,
                    "decision_id": "decision-core",
                    "currency": "USD",
                    "unreserved_cash": "0",
                    "reserved_cash": "0",
                    "positions": {},
                    "targets": [
                        {"instrument_id": "VTI_SYN", "target_weight_bps": 10_000}
                    ],
                }
            ],
        }
    )
    authorization_template = SimpleNamespace(
        request_payload={
            "policy": {
                "policy_version": "auth-v1",
                "cash_only_mode": True,
                "max_order_count": max_order_count,
            },
            "balance_buckets": {"cash_reserve": "0"},
        }
    )
    cash_row = SimpleNamespace(balance_str="1000", reserved_str="0", borrowed_str="0")
    settled_cash = SimpleNamespace(net_balance_str="1000")
    candidate = cast(
        CandidateEvaluationDTO,
        SimpleNamespace(
            candidate_kind="cash_only_deposit",
            gross_order_count=1,
            rejection_reasons=[],
            netted_orders=[
                NettedExternalOrderDTO(
                    environment="simulated",
                    account_id="acct-sim-1",
                    instrument_id="VTI_SYN",
                    symbol="VTI_SYN",
                    currency="USD",
                    side="buy",
                    quantity="10",
                    reference_price="10",
                    estimated_cost=PredictedCostDTO(
                        model_version="test",
                        side="buy",
                        expected_notional="100",
                        spread_cost="0",
                        impact_cost="0",
                        fee_cost="0",
                        total_cost="0",
                        expected_fill_price="10",
                    ),
                    contributing_sleeves=[
                        SleeveContributionDTO(
                            sleeve_id=template_sleeve_id,
                            decision_id="decision-core",
                            quantity="10",
                        )
                    ],
                )
            ],
        ),
    )
    consolidation_result = cast(
        ConsolidationResultDTO,
        SimpleNamespace(
            selected_candidate="cash_only_deposit",
            selected=candidate,
            rejected_candidates=[],
            consolidation_id="m11a-cons-test",
            plan_hash="b" * 64,
        ),
    )
    selected_inputs: list[ConsolidationRequestDTO] = []
    graph_requests: list[OrderGraphCreateRequestDTO] = []
    authorization_calls: list[AuthorizePlanRequestDTO] = []
    reschedule_calls: list[list[str]] = []

    class FakeSession:
        def __init__(self) -> None:
            self.scalar_count = 0
            self.added: list[object] = []

        def scalar(self, _statement: object) -> object:
            self.scalar_count += 1
            return batch if self.scalar_count == 1 else None

        def get(self, model: type[object], _identity: object) -> object:
            if model is OrderGraphRecord:
                return None
            if model is DepositInvestmentPolicyRecord:
                return policy
            if model is IntentionConsolidationRunRecord:
                if expected_refusal == "pipeline_template_unavailable":
                    return None
                return consolidation_template
            if model is PlanAuthorizationEvaluationRecord:
                return authorization_template
            if model is VirtualSleeveCashRecord:
                return cash_row
            if model is CashBalanceProjectionRecord:
                return settled_cash
            return None

        def scalars(self, _statement: object) -> object:
            class ScalarRows:
                def all(self) -> list[object]:
                    return []

            return ScalarRows()

        def add(self, _row: object) -> None:
            self.added.append(_row)

        def begin_nested(self) -> object:
            return nullcontext()

        def flush(self) -> None:
            return None

    fake_session = FakeSession()
    transaction_locks: list[bool] = []

    def record_transaction_lock(session: Session, *, immediate: bool = False) -> None:
        assert session is fake_session
        transaction_locks.append(immediate)

    monkeypatch.setattr(service, "ensure_outer_transaction", record_transaction_lock)

    def run_consolidation(
        request: ConsolidationRequestDTO,
        _session: Session,
        *,
        commit: bool,
        at: datetime,
    ) -> ConsolidationResultDTO:
        assert commit is False
        assert at == now
        if processing_error is not None and not isinstance(
            processing_error, OrderGraphConflictError
        ):
            raise processing_error
        selected_inputs.append(request)
        return consolidation_result

    def build_requests(
        result: ConsolidationResultDTO,
        *,
        session: Session,
        account_id: str,
        batch_id: str,
        sleeve_decisions: dict[str, str],
        at: datetime,
    ) -> list[dict[str, object]]:
        assert result.selected_candidate == "cash_only_deposit"
        assert session is fake_session
        assert account_id == "acct-sim-1"
        assert batch_id == "dib-selected-deposit"
        assert sleeve_decisions == {template_sleeve_id: "decision-core"}
        assert at == now
        return [
            {"instrument_id": "VTI_SYN", "currency": "USD", "side": "buy"}
            for _ in range(graph_request_count)
        ]

    def resolve_due_window(
        _session: Session,
        _batch: DepositInvestmentBatchRecord,
        _at: datetime,
    ) -> tuple[ResolvedDayDTO, CalendarLayerDTO]:
        return (
            cast(
                ResolvedDayDTO,
                SimpleNamespace(
                    date="2026-07-07", status="open", sessions=[], reason=None
                ),
            ),
            cast(CalendarLayerDTO, SimpleNamespace()),
        )

    def fake_lock_cash(
        _session: Session,
        *,
        environment: str,
        account_id: str,
        currencies: set[str],
    ) -> dict[str, Decimal]:
        assert (environment, account_id, currencies) == (
            "simulated",
            "acct-sim-1",
            {"USD"},
        )
        return {"USD": Decimal("1000")}

    def fake_eligible_deposits(
        _session: Session,
        _batch: DepositInvestmentBatchRecord,
        *,
        at: datetime,
    ) -> list[DepositInvestmentBatchDepositRecord]:
        assert at == now
        return [
            cast(
                DepositInvestmentBatchDepositRecord,
                SimpleNamespace(amount_str="100", sleeve_id=deposit_sleeve_id),
            )
        ]

    def fake_open_reservations(
        _session: Session, *, account_id: str, currency: str
    ) -> Decimal:
        assert (account_id, currency) == ("acct-sim-1", "USD")
        return Decimal("0")

    def fake_latest_quote(
        _session: Session, instrument_id: str, *, as_of: datetime
    ) -> tuple[str, datetime]:
        assert (instrument_id, as_of) == ("VTI_SYN", now)
        return "10", now

    def fake_margin_debt(_session: Session, account_id: str, currency: str) -> Decimal:
        assert (account_id, currency) == ("acct-sim-1", "USD")
        return Decimal("0")

    def fake_policy_hash(_policy: AuthorizationPolicyDTO) -> str:
        return "c" * 64

    def fake_issue_approval(
        _session: Session, _request: IssuePlanApprovalRequestDTO
    ) -> PlanApprovalDTO:
        return cast(PlanApprovalDTO, SimpleNamespace())

    def fake_authorize(
        _session: Session, request: AuthorizePlanRequestDTO
    ) -> PlanAuthorizationVerdictDTO:
        authorization_calls.append(request)
        authorized_orders = [
            NettedExternalOrderDTO.model_validate(order) for order in request.orders
        ]
        assert len(authorized_orders) == 1
        assert authorized_orders[0].contributing_sleeves == [
            SleeveContributionDTO(
                sleeve_id=template_sleeve_id,
                decision_id="decision-core",
                quantity="10",
            )
        ]
        return PlanAuthorizationVerdictDTO(
            authorized=True,
            authorization_id="auth-deposit-test",
            plan_hash=request.plan_hash,
            policy_version=request.policy.policy_version,
            policy_hash="c" * 64,
            environment="simulated",
            account_id="acct-sim-1",
            evaluated_at=request.evaluated_at,
            refusal_codes=[],
            refusals=[],
            total_buy_notional="100",
            total_turnover_notional="100",
        )

    def fake_safety_inputs(
        _payload: dict[str, object],
        _result: ConsolidationResultDTO,
        *,
        as_of: datetime,
    ) -> dict[str, object]:
        assert as_of == now
        return {
            "capability_gate_request": {},
            "preclearance_granted": True,
            "risk_engine_veto": False,
            "risk_engine_veto_reason": None,
        }

    def fake_create_order_graph(
        _session: Session,
        request: OrderGraphCreateRequestDTO,
        *,
        commit: bool,
    ) -> OrderGraphDTO:
        assert commit is False
        if isinstance(processing_error, OrderGraphConflictError):
            raise processing_error
        graph_requests.append(request)
        return cast(OrderGraphDTO, SimpleNamespace())

    monkeypatch.setattr(service, "_session_for_batch", resolve_due_window)
    monkeypatch.setattr(service, "lock_account_cash_balances", fake_lock_cash)
    monkeypatch.setattr(service, "eligible_batch_deposits", fake_eligible_deposits)
    monkeypatch.setattr(
        service, "_open_order_cash_reservations", fake_open_reservations
    )
    monkeypatch.setattr(service, "_latest_quote", fake_latest_quote)
    monkeypatch.setattr(service, "_fresh_margin_debt", fake_margin_debt)
    monkeypatch.setattr(service, "run_intention_consolidation", run_consolidation)
    monkeypatch.setattr(service, "build_order_requests", build_requests)
    monkeypatch.setattr(service, "compute_policy_hash", fake_policy_hash)
    monkeypatch.setattr(service, "issue_plan_approval", fake_issue_approval)
    monkeypatch.setattr(service, "authorize_plan", fake_authorize)
    monkeypatch.setattr(
        service, "fresh_authorization_safety_inputs", fake_safety_inputs
    )
    monkeypatch.setattr(service, "create_order_graph", fake_create_order_graph)
    if expected_refusal == "max_order_count_exceeded":

        def schedule_next_window(
            _session: Session,
            row: DepositInvestmentBatchRecord,
            *,
            at: datetime,
            refusal_codes: list[str],
        ) -> dict[str, object]:
            assert at == now
            reschedule_calls.append(refusal_codes)
            row.status = "scheduled"
            next_window = now + timedelta(days=1)
            row.scheduled_for = next_window
            return {
                "status": row.status,
                "scheduled_for": next_window.isoformat(),
            }

        monkeypatch.setattr(service, "_reschedule_batch", schedule_next_window)
    elif expected_refusal in {"consolidation_failed", "order_graph_conflict"}:

        def record_processing_refusal(
            _session: Session,
            row: DepositInvestmentBatchRecord,
            *,
            at: datetime,
            refusal_codes: list[str],
        ) -> dict[str, object]:
            assert at == now
            reschedule_calls.append(refusal_codes)
            row.status = "awaiting_reassessment"
            row.scheduled_for = None
            row.last_refusal_codes = refusal_codes
            return {"status": row.status, "scheduled_for": None}

        monkeypatch.setattr(service, "_reschedule_batch", record_processing_refusal)
    elif expected_refusal == "pipeline_template_unavailable":

        def retry_missing_template(
            _session: Session,
            row: DepositInvestmentBatchRecord,
            *,
            at: datetime,
            refusal_codes: list[str],
        ) -> dict[str, object]:
            assert at == now
            reschedule_calls.append(refusal_codes)
            row.status = "scheduled"
            next_window = now + timedelta(days=1)
            row.scheduled_for = next_window
            return {
                "status": row.status,
                "scheduled_for": next_window.isoformat(),
            }

        monkeypatch.setattr(service, "_reschedule_batch", retry_missing_template)
    elif expected_refusal == "pipeline_template_invalid":

        def invalid_template_must_not_be_rescheduled(
            *_args: object, **_kwargs: object
        ) -> dict[str, object]:
            pytest.fail("an invalid pinned template must wait for a policy update")

        monkeypatch.setattr(
            service, "_reschedule_batch", invalid_template_must_not_be_rescheduled
        )

    if expected_status == "raises":

        def unexpected_error_is_not_rescheduled(
            *_args: object, **_kwargs: object
        ) -> dict[str, object]:
            return {"status": "awaiting_reassessment", "scheduled_for": None}

        monkeypatch.setattr(
            service, "_reschedule_batch", unexpected_error_is_not_rescheduled
        )
        with pytest.raises(TypeError, match="unexpected programming error"):
            process_due_batch(
                cast(Session, fake_session), batch.batch_id, evaluated_at=now
            )
        return

    outcome = process_due_batch(
        cast(Session, fake_session), batch.batch_id, evaluated_at=now
    )
    assert transaction_locks
    assert transaction_locks[0] is True
    assert all(immediate is False for immediate in transaction_locks[1:])

    assert outcome["status"] == expected_status
    assert batch.status == expected_status
    if expected_status == "graph_created":
        assert len(selected_inputs) == 1
        assert selected_inputs[0].consolidation_id == (
            "m11a-"
            + hashlib.sha256(
                b"m11a-consolidation:dib-selected-deposit:2026-07-07T13:30:00+00:00:1"
            ).hexdigest()[:32]
        )
        assert selected_inputs[0].limits.cash_only is True
        assert selected_inputs[0].sleeves[0].deposit_budget == "100"
        assert graph_requests
        assert len(graph_requests[0].requests) == 1
        graph_event = next(
            row
            for row in fake_session.added
            if isinstance(row, DepositInvestmentBatchEventRecord)
        )
        assert graph_event.payload == {
            "order_graph_id": f"dig-{hashlib.sha256(batch.batch_id.encode()).hexdigest()[:32]}",
            "consolidation_id": "m11a-cons-test",
            "authorization_id": "auth-deposit-test",
        }
    else:
        assert batch.scheduled_for is None
        assert expected_refusal is not None
        assert expected_refusal in batch.last_refusal_codes
        assert graph_requests == []
        if expected_refusal in {
            "deposit_sleeve_not_in_template",
            "consolidation_failed",
            "pipeline_template_invalid",
            "pipeline_template_unavailable",
        }:
            assert selected_inputs == []
        else:
            assert len(selected_inputs) == 1
    if expected_refusal == "max_order_count_exceeded":
        assert authorization_calls == []
        assert reschedule_calls == []
    elif expected_refusal == "pipeline_template_unavailable":
        assert reschedule_calls == []
        events = [
            row
            for row in fake_session.added
            if isinstance(row, DepositInvestmentBatchEventRecord)
        ]
        assert len(events) == 1
        assert events[0].event_kind == "reassessment_required"
        assert events[0].payload["refusal_codes"] == ["pipeline_template_unavailable"]
    elif expected_status == "graph_created":
        assert len(authorization_calls) == 1


@pytest.mark.parametrize("terminal_status", ["completed", "reconciled"])
def test_open_graph_reservation_counts_unreflected_consumed_cash(
    terminal_status: str,
) -> None:
    import maxfolio.deposit_investments as service

    graph = cast(
        OrderGraphRecord,
        SimpleNamespace(
            status=terminal_status,
            state_payload={
                "nodes": {
                    "ord-partial": {
                        "request": {"currency": "USD"},
                        "reservations": [
                            {
                                "kind": "cash",
                                "asset_key": "USD",
                                "reserved_qty": "80",
                                "consumed_qty": "30",
                                "released_qty": "0",
                            }
                        ],
                    }
                }
            },
        ),
    )

    class ReservationSession:
        def scalars(self, statement: object) -> object:
            class ScalarRows:
                def all(self) -> list[OrderGraphRecord]:
                    sql = str(
                        cast(Select[tuple[OrderGraphRecord]], statement).compile(
                            compile_kwargs={"literal_binds": True}
                        )
                    )
                    return [graph] if f"'{terminal_status}'" in sql else []

            return ScalarRows()

    helper_name = "_open_order_cash_reservations"
    calculate = cast(Callable[..., Decimal], getattr(service, helper_name))
    assert calculate(
        cast(Session, ReservationSession()),
        account_id="acct-sim-1",
        currency="USD",
    ) == Decimal("80")


def test_reassessment_retry_uses_a_stable_lifecycle_idempotency_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    first_at = datetime(2026, 7, 6, 13, 0, tzinfo=UTC)
    opened = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    _batch(
        session,
        scheduled_for=opened,
        cancellation_cutoff=opened - timedelta(hours=24),
    )
    layers = [SimpleNamespace(content_hash="a" * 64)]

    def fake_load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        return cast(list[CalendarLayerDTO], layers)

    def fake_next_session(
        _layers: list[CalendarLayerDTO],
        *,
        calendar_id: str,
        session_kind: SessionKind,
        recorded_at: datetime,
        cancellation_lead_seconds: int,
        cancellation_enabled: bool = True,
    ) -> tuple[datetime, datetime, str]:
        return opened, opened - timedelta(hours=24), "a" * 64

    monkeypatch.setattr(service, "load_calendar_layers", fake_load_layers)
    monkeypatch.setattr(service, "next_eligible_session", fake_next_session)
    row = session.get(DepositInvestmentBatchRecord, "dib-cutoff-test")
    assert row is not None

    reschedule_name = "_reschedule_batch"
    reschedule = cast(
        Callable[..., dict[str, object]], getattr(service, reschedule_name)
    )
    reschedule(session, row, at=first_at, refusal_codes=["window_missed"])
    reschedule(
        session,
        row,
        at=first_at + timedelta(minutes=1),
        refusal_codes=["window_missed"],
    )

    events = session.query(DepositInvestmentBatchEventRecord).all()
    assert [event.event_kind for event in events] == ["reassessed"]


def test_reassessment_cycle_reuses_key_only_for_the_same_transition(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    first_at = datetime(2026, 7, 6, 13, 0, tzinfo=UTC)
    recovered_at = first_at + timedelta(days=2)
    retry_at = recovered_at + timedelta(minutes=1)
    opened = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    new_open = datetime(2026, 7, 9, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=opened,
        cancellation_cutoff=opened - timedelta(hours=24),
    )

    def load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        del calendar_ids
        return cast(list[CalendarLayerDTO], [SimpleNamespace(content_hash="a" * 64)])

    def next_session(
        _layers: list[CalendarLayerDTO],
        *,
        calendar_id: str,
        session_kind: SessionKind,
        recorded_at: datetime,
        cancellation_lead_seconds: int,
        cancellation_enabled: bool = True,
    ) -> tuple[datetime, datetime, str]:
        del calendar_id, session_kind, recorded_at, cancellation_lead_seconds
        del cancellation_enabled
        return new_open, new_open - timedelta(hours=24), "a" * 64

    monkeypatch.setattr(service, "load_calendar_layers", load_layers)
    monkeypatch.setattr(service, "next_eligible_session", next_session)
    await_name = "_await_batch_reassessment"
    await_reassessment = cast(
        Callable[..., dict[str, object]], getattr(service, await_name)
    )
    reschedule_name = "_reschedule_batch"
    reschedule = cast(
        Callable[..., dict[str, object]], getattr(service, reschedule_name)
    )

    await_reassessment(
        session,
        batch,
        at=first_at,
        refusal_codes=["max_order_count_exceeded"],
    )
    reschedule(session, batch, at=recovered_at, refusal_codes=[])
    await_reassessment(
        session,
        batch,
        at=recovered_at,
        refusal_codes=["max_order_count_exceeded"],
    )
    last_transition_at = batch.updated_at
    await_reassessment(
        session,
        batch,
        at=retry_at,
        refusal_codes=["max_order_count_exceeded"],
    )

    events = (
        session.query(DepositInvestmentBatchEventRecord)
        .filter_by(batch_id=batch.batch_id)
        .order_by(DepositInvestmentBatchEventRecord.seq)
        .all()
    )
    assert [event.event_kind for event in events] == [
        "reassessment_required",
        "reassessed",
        "reassessment_required",
    ]
    assert len({event.idempotency_key for event in events}) == 3
    assert batch.status == "awaiting_reassessment"
    assert batch.updated_at == last_transition_at


@pytest.mark.parametrize(
    ("failure_mode", "expected_refusals"),
    [
        ("calendar_coverage", ["calendar_coverage_unavailable"]),
        (
            "occupied_windows",
            ["no_unreserved_exchange_window", "window_already_reserved"],
        ),
    ],
)
def test_reschedule_to_awaiting_reassessment_appends_lifecycle_event(
    monkeypatch: pytest.MonkeyPatch,
    failure_mode: str,
    expected_refusals: list[str],
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    at = datetime(2026, 7, 6, 13, 0, tzinfo=UTC)
    opened = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=opened - timedelta(days=1),
        cancellation_cutoff=opened - timedelta(days=2),
    )
    if failure_mode == "occupied_windows":
        session.add(
            DepositInvestmentBatchRecord(
                batch_id="dib-window-reserved-test",
                environment="simulated",
                account_id=batch.account_id,
                currency=batch.currency,
                calendar_id=batch.calendar_id,
                calendar_hash=batch.calendar_hash,
                policy_version=batch.policy_version,
                policy_snapshot=batch.policy_snapshot,
                queued_amount_str="25.00",
                scheduled_for=opened,
                cancellation_cutoff=opened - timedelta(hours=24),
                status="scheduled",
                order_graph_id=None,
                last_refusal_codes=[],
                created_at=at,
                updated_at=at,
            )
        )
        session.flush()

    def load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        del calendar_ids
        return cast(list[CalendarLayerDTO], [SimpleNamespace(content_hash="a" * 64)])

    monkeypatch.setattr(service, "load_calendar_layers", load_layers)
    next_calls = 0

    def next_session(
        *_args: object, **_kwargs: object
    ) -> tuple[datetime, datetime, str]:
        nonlocal next_calls
        next_calls += 1
        if failure_mode == "calendar_coverage":
            raise CalendarError("calendar coverage is unavailable")
        return opened, opened - timedelta(hours=24), "a" * 64

    monkeypatch.setattr(service, "next_eligible_session", next_session)
    reschedule_name = "_reschedule_batch"
    reschedule = cast(
        Callable[..., dict[str, object]], getattr(service, reschedule_name)
    )

    outcome = reschedule(session, batch, at=at, refusal_codes=["window_missed"])

    assert outcome == {"status": "awaiting_reassessment", "scheduled_for": None}
    assert next_calls == (1 if failure_mode == "calendar_coverage" else 371)
    events = (
        session.query(DepositInvestmentBatchEventRecord)
        .filter_by(batch_id=batch.batch_id)
        .all()
    )
    assert [event.event_kind for event in events] == ["reassessment_required"]
    assert events[0].payload == {
        "refusal_codes": sorted(["window_missed", *expected_refusals])
    }


def test_session_lookup_matches_persisted_window_across_utc_date_rollover(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    observed_dates: list[str] = []

    def resolve_for_trading_date(
        _layers: Sequence[CalendarLayerDTO],
        _calendar_id: str,
        _kind: CalendarKind,
        trading_date: str,
    ) -> ResolvedDayDTO:
        observed_dates.append(trading_date)
        sessions = (
            [
                SimpleNamespace(
                    kind="regular",
                    open_utc="2024-03-10T23:30:00Z",
                    close_utc="2024-03-11T06:00:00Z",
                )
            ]
            if trading_date == "2024-03-11"
            else []
        )
        return cast(
            ResolvedDayDTO,
            SimpleNamespace(
                date=trading_date,
                sessions=sessions,
                winning_source_hash="a" * 64,
            ),
        )

    def fake_load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        return cast(list[CalendarLayerDTO], [SimpleNamespace(content_hash="a" * 64)])

    monkeypatch.setattr(service, "load_calendar_layers", fake_load_layers)
    monkeypatch.setattr(service, "resolve_day", resolve_for_trading_date)
    opened = datetime(2024, 3, 10, 23, 30, tzinfo=UTC)
    batch = SimpleNamespace(
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        scheduled_for=opened,
        policy_snapshot={"session_kind": "regular"},
    )

    session_for_batch_name = "_session_for_batch"
    session_for_batch = cast(
        Callable[..., tuple[ResolvedDayDTO, CalendarLayerDTO]],
        getattr(service, session_for_batch_name),
    )
    resolved, _layer = session_for_batch(
        _session(), cast(DepositInvestmentBatchRecord, batch), opened
    )

    assert resolved.date == "2024-03-11"
    assert observed_dates == ["2024-03-09", "2024-03-10", "2024-03-11"]


def test_session_lookup_rejects_changed_calendar_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    opened = datetime(2024, 3, 11, 13, 30, tzinfo=UTC)

    def fake_load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        return cast(list[CalendarLayerDTO], [SimpleNamespace(content_hash="b" * 64)])

    def fake_resolve(
        _layers: Sequence[CalendarLayerDTO],
        _calendar_id: str,
        _kind: CalendarKind,
        _trading_date: str,
    ) -> ResolvedDayDTO:
        return cast(
            ResolvedDayDTO,
            SimpleNamespace(
                date="2024-03-11",
                sessions=[
                    SimpleNamespace(
                        kind="regular",
                        open_utc="2024-03-11T13:30:00Z",
                        close_utc="2024-03-11T20:00:00Z",
                    )
                ],
                winning_source_hash="b" * 64,
            ),
        )

    monkeypatch.setattr(service, "load_calendar_layers", fake_load_layers)
    monkeypatch.setattr(service, "resolve_day", fake_resolve)
    batch = SimpleNamespace(
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        scheduled_for=opened,
        policy_snapshot={"session_kind": "regular"},
    )

    session_for_batch_name = "_session_for_batch"
    with pytest.raises(DepositInvestmentError, match="calendar version changed"):
        session_for_batch = cast(
            Callable[..., tuple[ResolvedDayDTO, CalendarLayerDTO]],
            getattr(service, session_for_batch_name),
        )
        session_for_batch(_session(), cast(DepositInvestmentBatchRecord, batch), opened)


def test_reassessment_collision_moves_batch_to_next_available_window(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    first_open = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    second_open = datetime(2026, 7, 9, 13, 30, tzinfo=UTC)
    _batch(
        session,
        scheduled_for=first_open,
        cancellation_cutoff=first_open - timedelta(hours=24),
    )
    awaiting = DepositInvestmentBatchRecord(
        batch_id="dib-awaiting-test",
        environment="simulated",
        account_id="acct-sim-1",
        currency="USD",
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_version=1,
        policy_snapshot={
            "session_kind": "regular",
            "cancellation_lead_seconds": 86_400,
            "cancellation_enabled": True,
        },
        queued_amount_str="100.00",
        scheduled_for=None,
        cancellation_cutoff=None,
        status="awaiting_reassessment",
        order_graph_id=None,
        last_refusal_codes=["calendar_coverage_unavailable"],
        created_at=datetime(2026, 7, 6, tzinfo=UTC),
        updated_at=datetime(2026, 7, 6, tzinfo=UTC),
    )
    session.add(awaiting)
    session.flush()

    def fake_load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        return cast(list[CalendarLayerDTO], [SimpleNamespace(content_hash="a" * 64)])

    monkeypatch.setattr(service, "load_calendar_layers", fake_load_layers)

    def next_session(
        _layers: object, *, recorded_at: datetime, **_kwargs: object
    ) -> tuple[datetime, datetime, str]:
        opened = second_open if recorded_at >= first_open else first_open
        return opened, opened - timedelta(hours=24), "a" * 64

    monkeypatch.setattr(service, "next_eligible_session", next_session)

    reschedule_name = "_reschedule_batch"
    reschedule = cast(
        Callable[..., dict[str, object]], getattr(service, reschedule_name)
    )
    outcome = reschedule(
        session,
        awaiting,
        at=datetime(2026, 7, 6, 12, 0, tzinfo=UTC),
        refusal_codes=["calendar_coverage_restored"],
    )

    assert outcome["scheduled_for"] == second_open.isoformat().replace("+00:00", "Z")
    assert awaiting.status == "scheduled"
    assert awaiting.scheduled_for == second_open
    assert awaiting.last_refusal_codes == [
        "calendar_coverage_restored",
        "window_already_reserved",
    ]
    occupied = session.get(DepositInvestmentBatchRecord, "dib-cutoff-test")
    assert occupied is not None
    assert occupied.scheduled_for is not None
    assert _to_utc(occupied.scheduled_for) == first_open


def test_due_awaiting_batch_reassesses_calendar_coverage(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    opened = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=opened,
        cancellation_cutoff=opened - timedelta(hours=24),
    )
    batch.status = "awaiting_reassessment"
    batch.scheduled_for = None
    batch.cancellation_cutoff = None
    batch.last_refusal_codes = ["calendar_coverage_unavailable"]
    session.commit()
    calls: list[tuple[str, datetime, list[str]]] = []

    def reassess(
        _session: Session,
        row: DepositInvestmentBatchRecord,
        *,
        at: datetime,
        refusal_codes: list[str],
    ) -> dict[str, object]:
        calls.append((row.batch_id, at, refusal_codes))
        return {"status": "scheduled", "scheduled_for": opened.isoformat()}

    monkeypatch.setattr(service, "_reschedule_batch", reassess)

    outcome = process_due_batch(
        session,
        "dib-cutoff-test",
        evaluated_at=datetime(2026, 7, 7, 13, 0, tzinfo=UTC),
    )

    assert outcome["status"] == "scheduled"
    assert calls == [
        (
            "dib-cutoff-test",
            datetime(2026, 7, 7, 13, 0, tzinfo=UTC),
            ["calendar_coverage_unavailable"],
        )
    ]


def test_due_batch_records_reassessment_when_calendar_resolution_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    opened = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=opened,
        cancellation_cutoff=opened - timedelta(hours=24),
    )

    def resolve_due_window(
        *_args: object, **_kwargs: object
    ) -> tuple[ResolvedDayDTO, CalendarLayerDTO]:
        raise CalendarError("pinned calendar layer is unavailable")

    def load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        del calendar_ids
        return cast(list[CalendarLayerDTO], [SimpleNamespace(content_hash="a" * 64)])

    def next_session(
        *_args: object, **_kwargs: object
    ) -> tuple[datetime, datetime, str]:
        raise CalendarError("next exchange window cannot be resolved")

    monkeypatch.setattr(service, "_session_for_batch", resolve_due_window)
    monkeypatch.setattr(service, "load_calendar_layers", load_layers)
    monkeypatch.setattr(service, "next_eligible_session", next_session)

    outcome = process_due_batch(
        session,
        batch.batch_id,
        evaluated_at=opened + timedelta(minutes=1),
    )

    assert outcome == {"status": "awaiting_reassessment", "scheduled_for": None}
    assert batch.status == "awaiting_reassessment"
    assert batch.last_refusal_codes == ["calendar_coverage_unavailable"]
    events = (
        session.query(DepositInvestmentBatchEventRecord)
        .filter_by(batch_id=batch.batch_id)
        .all()
    )
    assert [event.event_kind for event in events] == ["reassessment_required"]


def test_due_scheduled_batch_without_a_window_enters_reassessment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    opened = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=opened,
        cancellation_cutoff=opened - timedelta(hours=24),
    )
    batch.scheduled_for = None
    batch.cancellation_cutoff = None
    session.commit()
    calls: list[list[str]] = []

    def reassess(
        _session: Session,
        _row: DepositInvestmentBatchRecord,
        *,
        at: datetime,
        refusal_codes: list[str],
    ) -> dict[str, object]:
        assert at == datetime(2026, 7, 7, 13, 0, tzinfo=UTC)
        calls.append(refusal_codes)
        return {"status": "awaiting_reassessment", "scheduled_for": None}

    monkeypatch.setattr(service, "_reschedule_batch", reassess)
    result = process_due_batch(
        session, batch.batch_id, evaluated_at=datetime(2026, 7, 7, 13, 0, tzinfo=UTC)
    )

    assert result == {"status": "awaiting_reassessment", "scheduled_for": None}
    assert calls == [["scheduled_window_unavailable"]]


@pytest.mark.parametrize(
    "refusal_code",
    [
        "max_order_count_exceeded",
        "pipeline_template_unavailable",
        "pipeline_template_invalid",
        "policy_disabled",
    ],
)
def test_deterministic_policy_refusals_wait_for_a_policy_update(
    monkeypatch: pytest.MonkeyPatch,
    refusal_code: str,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    opened = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = _batch(
        session,
        scheduled_for=opened,
        cancellation_cutoff=opened - timedelta(hours=24),
        status="awaiting_reassessment",
    )
    batch.scheduled_for = None
    batch.cancellation_cutoff = None
    batch.last_refusal_codes = [refusal_code]
    session.commit()

    def must_wait_for_policy_change(*_args: object, **_kwargs: object) -> object:
        pytest.fail(
            "deterministic policy refusal was rescheduled under its old snapshot"
        )

    monkeypatch.setattr(service, "_reschedule_batch", must_wait_for_policy_change)
    result = process_due_batch(
        session,
        batch.batch_id,
        evaluated_at=datetime(2026, 7, 7, 13, 0, tzinfo=UTC),
    )

    assert result == {"status": "awaiting_reassessment", "scheduled_for": None}
    assert batch.last_refusal_codes == [refusal_code]


@pytest.mark.parametrize(
    "refusal_code", ["pipeline_template_unavailable", "pipeline_template_invalid"]
)
def test_policy_update_reassesses_windowless_batches_with_new_templates(
    monkeypatch: pytest.MonkeyPatch,
    refusal_code: str,
) -> None:
    import maxfolio.deposit_investments as service

    at = datetime(2026, 7, 7, 13, 0, tzinfo=UTC)
    batch = cast(
        DepositInvestmentBatchRecord,
        SimpleNamespace(
            batch_id="dib-order-limit",
            status="awaiting_reassessment",
            scheduled_for=None,
            policy_version=1,
            calendar_id="SYNTH_EXCHANGE_V1",
            policy_snapshot={"consolidation_template_id": "cons-old"},
            last_refusal_codes=[refusal_code],
        ),
    )
    membership = cast(
        DepositInvestmentBatchDepositRecord,
        SimpleNamespace(batch_id="dib-order-limit"),
    )
    policy = cast(
        DepositInvestmentPolicyRecord,
        SimpleNamespace(
            policy_version=2,
            calendar_id="SYNTH_EXCHANGE_V2",
            consolidation_template_id="cons-new",
            authorization_template_id="auth-new",
            session_kind="regular",
            cancellation_lead_seconds=86_400,
            cancellation_enabled=True,
        ),
    )
    deposit_at = at - timedelta(days=26)
    event = cast(
        VirtualOwnershipEventRecord,
        SimpleNamespace(event_id="deposit-event-1", recorded_at=deposit_at),
    )

    class ReassessmentSession:
        batch_query: object | None = None

        def get(self, model: type[object], _identity: object) -> object | None:
            if model is DepositInvestmentBatchDepositRecord:
                return membership
            return None

        def scalar(self, statement: object) -> DepositInvestmentBatchRecord:
            self.batch_query = statement
            return batch

    scheduled: list[tuple[str, datetime, list[str]]] = []

    def reschedule(
        _session: Session,
        row: DepositInvestmentBatchRecord,
        *,
        at: datetime,
        refusal_codes: list[str],
    ) -> dict[str, object]:
        scheduled.append((row.batch_id, at, refusal_codes))
        row.status = "scheduled"
        scheduled_for = at + timedelta(days=1)
        row.scheduled_for = scheduled_for
        return {"status": row.status, "scheduled_for": scheduled_for.isoformat()}

    monkeypatch.setattr(service, "_reschedule_batch", reschedule)

    enqueue_name = "_enqueue_deposit"
    enqueue = cast(
        Callable[..., DepositInvestmentBatchRecord | None],
        getattr(service, enqueue_name),
    )
    reassessment_session = ReassessmentSession()
    outcome = enqueue(
        cast(Session, reassessment_session),
        policy,
        event,
        {},
        reassessment_at=at,
    )

    assert outcome is batch
    assert batch.policy_version == 2
    assert batch.calendar_id == "SYNTH_EXCHANGE_V2"
    assert batch.policy_snapshot == {
        "consolidation_template_id": "cons-new",
        "authorization_template_id": "auth-new",
        "calendar_id": "SYNTH_EXCHANGE_V2",
        "session_kind": "regular",
        "cancellation_lead_seconds": 86_400,
        "cancellation_enabled": True,
    }
    assert scheduled == [("dib-order-limit", at, [])]
    assert reassessment_session.batch_query is not None
    batch_query = cast(
        Select[tuple[DepositInvestmentBatchRecord]], reassessment_session.batch_query
    )
    assert "FOR UPDATE" in str(batch_query.compile(dialect=postgresql.dialect()))


def test_policy_update_uses_row_lock_before_incrementing_version(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    policy_row = DepositInvestmentPolicyRecord(
        environment="simulated",
        account_id="acct-sim-1",
        consolidation_template_id="cons-template",
        authorization_template_id="auth-template",
        calendar_id="SYNTH_EXCHANGE",
        session_kind="regular",
        cancellation_lead_seconds=86_400,
        cancellation_enabled=True,
        enabled=False,
        policy_version=4,
        updated_at=datetime(2026, 7, 6, tzinfo=UTC),
    )

    class PolicySession:
        def __init__(self) -> None:
            self.statements: list[Select[tuple[DepositInvestmentPolicyRecord]]] = []

        def get(self, *_args: object) -> DepositInvestmentPolicyRecord:
            return policy_row

        def scalar(
            self, statement: Select[tuple[DepositInvestmentPolicyRecord]]
        ) -> DepositInvestmentPolicyRecord:
            self.statements.append(statement)
            return policy_row

        def add(self, _row: object) -> None:
            return None

        def flush(self) -> None:
            return None

    fake_session = PolicySession()
    account_locks: list[str] = []

    def record_account_lock(_session: Session, account_id: str) -> None:
        account_locks.append(account_id)

    monkeypatch.setattr(service, "_acquire_deposit_account_lock", record_account_lock)

    def fake_validate_templates(
        _session: Session, _payload: DepositInvestmentPolicyInputDTO
    ) -> None:
        return None

    def fake_load_layers(
        _session: Session, *, calendar_ids: Sequence[str] | None = None
    ) -> list[CalendarLayerDTO]:
        return cast(
            list[CalendarLayerDTO],
            [SimpleNamespace(calendar_id="SYNTH_EXCHANGE", calendar_kind="trading")],
        )

    monkeypatch.setattr(service, "_validate_templates", fake_validate_templates)
    monkeypatch.setattr(service, "load_calendar_layers", fake_load_layers)
    payload = DepositInvestmentPolicyInputDTO(
        account_id="acct-sim-1",
        consolidation_template_id="cons-template",
        authorization_template_id="auth-template",
        calendar_id="SYNTH_EXCHANGE",
        enabled=False,
    )

    service.upsert_policy(
        cast(Session, fake_session),
        payload,
        at=datetime(2026, 7, 7, tzinfo=UTC),
    )

    assert len(fake_session.statements) == 1
    assert "FOR UPDATE" in str(
        fake_session.statements[0].compile(dialect=postgresql.dialect())
    )
    assert policy_row.policy_version == 5
    assert policy_row.updated_at == datetime(2026, 7, 7, tzinfo=UTC)
    assert account_locks == ["acct-sim-1"]


def test_deposit_ingestion_takes_the_same_account_lock_as_policy_updates(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    account_locks: list[str] = []

    def record_account_lock(_session: Session, account_id: str) -> None:
        account_locks.append(account_id)

    monkeypatch.setattr(service, "_acquire_deposit_account_lock", record_account_lock)

    class ScalarRows:
        def all(self) -> list[DepositInvestmentPolicyRecord]:
            return []

    class EmptyPolicySession:
        def scalars(
            self, _statement: Select[tuple[DepositInvestmentPolicyRecord]]
        ) -> ScalarRows:
            return ScalarRows()

    event = SimpleNamespace(
        environment="simulated",
        ledger_account_id="acct-sim-1",
        event_json={
            "payload": {
                "kind": "external_cash_flow",
                "is_deposit": True,
                "amount": "100.00",
            }
        },
    )

    process_event_name = "_event"
    process_event = cast(
        Callable[[Session, VirtualOwnershipEventRecord], None],
        getattr(service, process_event_name),
    )
    process_event(
        cast(Session, EmptyPolicySession()), cast(VirtualOwnershipEventRecord, event)
    )

    assert account_locks == ["acct-sim-1"]


def test_deposits_group_by_account_currency_window_and_keep_event_identity(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.deposit_investments as service

    session = _session()
    now = datetime(2026, 7, 6, 13, 0, tzinfo=UTC)
    scheduled = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    cutoff = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    session.add(
        LedgerAccountRecord(
            environment="simulated",
            ledger_account_id="acct-sim-1",
            account_type="asset",
            currency="USD",
            code="1010",
        )
    )
    session.add(
        DepositInvestmentPolicyRecord(
            environment="simulated",
            account_id="acct-sim-1",
            consolidation_template_id="cons-template",
            authorization_template_id="auth-template",
            calendar_id="SYNTH_EXCHANGE",
            session_kind="regular",
            cancellation_lead_seconds=86_400,
            cancellation_enabled=True,
            enabled=True,
            policy_version=1,
            updated_at=now,
        )
    )

    def fake_load_layers(*_args: object, **_kwargs: object) -> list[CalendarLayerDTO]:
        return []

    def fake_next_session(
        *_args: object, **_kwargs: object
    ) -> tuple[datetime, datetime, str]:
        return scheduled, cutoff, "c" * 64

    monkeypatch.setattr(service, "load_calendar_layers", fake_load_layers)
    monkeypatch.setattr(
        service,
        "next_eligible_session",
        fake_next_session,
    )

    event_ids = ["deposit-event-1", "deposit-event-2", "deposit-event-3"]
    for index, event_id in enumerate(event_ids, start=1):
        journal_id = f"deposit-journal-{index}"
        session.add(
            JournalEntryRecord(
                environment="simulated",
                entry_id=journal_id,
                idempotency_key=journal_id,
                external_event_id=None,
                effective_at=now,
                recorded_at=now,
                reverses_entry_id=None,
                description="Synthetic settled deposit",
                content_hash=str(index) * 64,
                entry_json={},
            )
        )
        session.add(
            JournalLineRecord(
                environment="simulated",
                entry_id=journal_id,
                line_index=0,
                ledger_account_id="acct-sim-1",
                side="debit",
                currency="USD",
                amount_str="100.00",
                scale=2,
                memo="deposit",
            )
        )
        session.add(
            VirtualOwnershipEventRecord(
                environment="simulated",
                event_id=event_id,
                idempotency_key=f"idempotency-{event_id}",
                sequence_no=index,
                event_kind="external_cash_flow",
                ledger_account_id="acct-sim-1",
                currency="USD",
                effective_at=now,
                recorded_at=now,
                linked_journal_entry_id=journal_id,
                content_hash=str(index + 2) * 64,
                event_json={
                    "payload": {
                        "kind": "external_cash_flow",
                        "is_deposit": True,
                        "sleeve_id": "sleeve-core",
                        "amount": "100.00",
                    }
                },
            )
        )
    session.flush()

    source_rows = [
        row
        for event_id in event_ids
        if (row := session.get(VirtualOwnershipEventRecord, ("simulated", event_id)))
        is not None
    ]
    assert len(source_rows) == len(event_ids)
    for row in source_rows[:2]:
        enqueue_recorded_deposit(session, row)
    enqueue_recorded_deposit(session, source_rows[0])

    duplicate_journal_event = VirtualOwnershipEventRecord(
        environment="simulated",
        event_id="deposit-event-duplicate-journal",
        idempotency_key="idempotency-deposit-event-duplicate-journal",
        sequence_no=4,
        event_kind="external_cash_flow",
        ledger_account_id="acct-sim-1",
        currency="USD",
        effective_at=now,
        recorded_at=now,
        linked_journal_entry_id="deposit-journal-1",
        content_hash="d" * 64,
        event_json={
            "payload": {
                "kind": "external_cash_flow",
                "is_deposit": True,
                "sleeve_id": "sleeve-core",
                "amount": "100.00",
            }
        },
    )
    session.add(duplicate_journal_event)
    session.flush()
    with pytest.raises(
        DepositInvestmentConflictError, match="journal entry is already queued"
    ):
        enqueue_recorded_deposit(session, duplicate_journal_event)
    session.flush()

    batches = session.query(DepositInvestmentBatchRecord).all()
    memberships = session.query(DepositInvestmentBatchDepositRecord).all()
    assert len(batches) == 1
    assert batches[0].queued_amount_str == "200.00"
    assert _to_utc(batches[0].created_at) == now
    assert _to_utc(batches[0].updated_at) == now
    assert len(memberships) == 2
    assert {_to_utc(row.created_at) for row in memberships} == {now}
    assert {row.source_event_id for row in memberships} == set(event_ids[:2])

    cancel_batch(session, batches[0].batch_id, cancelled_at=now)
    enqueue_recorded_deposit(session, source_rows[2])
    session.flush()

    batches = session.query(DepositInvestmentBatchRecord).all()
    memberships = session.query(DepositInvestmentBatchDepositRecord).all()
    assert len(batches) == 2
    assert {row.status for row in batches} == {"cancelled", "scheduled"}
    assert len(memberships) == 3
    assert {row.source_event_id for row in memberships} == set(event_ids)


def test_netted_order_keeps_each_sleeve_contribution() -> None:
    session = _session()
    now = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    session.add(
        Instrument(
            instrument_id="ETF-1",
            instrument_class="etf",
            currency="USD",
            primary_venue_mic="XNYS",
            description="Synthetic broad market ETF",
            provenance_provider_id="fixture-provider",
            manifest_hash="d" * 64,
            effective_at=now,
            known_at=now,
            content_hash="e" * 64,
        )
    )
    order = NettedExternalOrderDTO(
        environment="simulated",
        account_id="acct-sim-1",
        instrument_id="ETF-1",
        symbol="SYN1",
        currency="USD",
        side="buy",
        quantity="1.00000000",
        reference_price="100.00",
        estimated_cost=PredictedCostDTO(
            model_version="test",
            side="buy",
            expected_notional="100.00",
            spread_cost="0",
            impact_cost="0",
            fee_cost="0",
            total_cost="0",
            expected_fill_price="100.00",
        ),
        contributing_sleeves=[
            SleeveContributionDTO(
                sleeve_id="sleeve-a", decision_id="decision-a", quantity="0.4"
            ),
            SleeveContributionDTO(
                sleeve_id="sleeve-b", decision_id="decision-b", quantity="0.6"
            ),
        ],
    )
    result = cast(
        ConsolidationResultDTO,
        SimpleNamespace(selected=SimpleNamespace(netted_orders=[order])),
    )

    requests = build_order_requests(
        result,
        session=session,
        account_id="acct-sim-1",
        batch_id="dib-multi-sleeve",
        sleeve_decisions={"sleeve-a": "decision-a", "sleeve-b": "decision-b"},
        at=now,
    )

    assert [
        (item["sleeve_id"], item["decision_id"], item["quantity"]) for item in requests
    ] == [
        ("sleeve-a", "decision-a", "0.4"),
        ("sleeve-b", "decision-b", "0.6"),
    ]


def test_two_batches_can_both_await_reassessment_without_unique_conflict() -> None:
    from maxfolio import deposit_investments as mod

    await_name = "_await_batch_reassessment"
    await_reassessment = cast(
        Callable[..., dict[str, object]],
        getattr(mod, await_name),
    )

    session = _session()
    now = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    first = DepositInvestmentBatchRecord(
        batch_id="dib-reassess-1",
        environment="simulated",
        account_id="acct-sim-1",
        currency="USD",
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_version=1,
        policy_snapshot={
            "consolidation_template_id": "cons-1",
            "authorization_template_id": "auth-1",
            "calendar_id": "SYNTH_EXCHANGE",
            "session_kind": "regular",
            "cancellation_lead_seconds": 3600,
            "cancellation_enabled": True,
        },
        queued_amount_str="100.00",
        scheduled_for=datetime(2026, 7, 8, 13, 30, tzinfo=UTC),
        cancellation_cutoff=datetime(2026, 7, 8, 12, 30, tzinfo=UTC),
        status="scheduled",
        order_graph_id=None,
        last_refusal_codes=[],
        created_at=now,
        updated_at=now,
    )
    second = DepositInvestmentBatchRecord(
        batch_id="dib-reassess-2",
        environment="simulated",
        account_id="acct-sim-1",
        currency="USD",
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_version=1,
        policy_snapshot=dict(first.policy_snapshot),
        queued_amount_str="150.00",
        scheduled_for=datetime(2026, 7, 9, 13, 30, tzinfo=UTC),
        cancellation_cutoff=datetime(2026, 7, 9, 12, 30, tzinfo=UTC),
        status="scheduled",
        order_graph_id=None,
        last_refusal_codes=[],
        created_at=now,
        updated_at=now,
    )
    session.add_all([first, second])
    session.flush()

    res1 = await_reassessment(session, first, at=now, refusal_codes=["policy_disabled"])
    res2 = await_reassessment(
        session, second, at=now, refusal_codes=["policy_disabled"]
    )

    assert res1 == {"status": "awaiting_reassessment", "scheduled_for": None}
    assert res2 == {"status": "awaiting_reassessment", "scheduled_for": None}
    assert first.scheduled_for is None
    assert second.scheduled_for is None


def test_reschedule_collision_loop_calendar_exhaustion_awaits_reassessment(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio import deposit_investments as mod
    from maxfolio.calendars import CalendarError

    reschedule_name = "_reschedule_batch"
    reschedule_batch = cast(
        Callable[..., dict[str, object]],
        getattr(mod, reschedule_name),
    )

    session = _session()
    now = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    occupied_open = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = DepositInvestmentBatchRecord(
        batch_id="dib-collision-1",
        environment="simulated",
        account_id="acct-sim-1",
        currency="USD",
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_version=1,
        policy_snapshot={
            "consolidation_template_id": "cons-1",
            "authorization_template_id": "auth-1",
            "calendar_id": "SYNTH_EXCHANGE",
            "session_kind": "regular",
            "cancellation_lead_seconds": 3600,
            "cancellation_enabled": True,
        },
        queued_amount_str="100.00",
        scheduled_for=occupied_open,
        cancellation_cutoff=occupied_open - timedelta(hours=1),
        status="scheduled",
        order_graph_id=None,
        last_refusal_codes=[],
        created_at=now,
        updated_at=now,
    )
    blocker = DepositInvestmentBatchRecord(
        batch_id="dib-collision-blocker",
        environment="simulated",
        account_id="acct-sim-1",
        currency="USD",
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_version=1,
        policy_snapshot=dict(batch.policy_snapshot),
        queued_amount_str="50.00",
        scheduled_for=occupied_open,
        cancellation_cutoff=occupied_open - timedelta(hours=1),
        status="scheduled",
        order_graph_id=None,
        last_refusal_codes=[],
        created_at=now,
        updated_at=now,
    )
    session.add(blocker)
    session.flush()
    # Attach batch with a different initial window so uq_deposit_investment_batch_account_window allows both rows.
    batch.scheduled_for = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    session.add(batch)
    session.flush()

    calls = 0

    def fake_load_calendar_layers(
        *args: object, **kwargs: object
    ) -> list[CalendarLayerDTO]:
        return []

    def fake_next_eligible_session(
        *args: object, **kwargs: object
    ) -> tuple[datetime, datetime, str]:
        nonlocal calls
        calls += 1
        if calls == 1:
            return occupied_open, occupied_open - timedelta(hours=1), "b" * 64
        raise CalendarError("calendar coverage exhausted")

    monkeypatch.setattr(mod, "load_calendar_layers", fake_load_calendar_layers)
    monkeypatch.setattr(mod, "next_eligible_session", fake_next_eligible_session)

    outcome = reschedule_batch(
        session, batch, at=now, refusal_codes=["order_graph_conflict"]
    )
    assert outcome == {"status": "awaiting_reassessment", "scheduled_for": None}
    assert "calendar_coverage_unavailable" in batch.last_refusal_codes
    assert "window_already_reserved" in batch.last_refusal_codes


def test_reassessed_event_idempotency_key_tracks_previous_event_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio import deposit_investments as mod

    reschedule_name = "_reschedule_batch"
    await_name = "_await_batch_reassessment"
    reschedule_batch = cast(
        Callable[..., dict[str, object]],
        getattr(mod, reschedule_name),
    )
    await_reassessment = cast(
        Callable[..., dict[str, object]],
        getattr(mod, await_name),
    )

    session = _session()
    now = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    next_open = datetime(2026, 7, 8, 13, 30, tzinfo=UTC)
    batch = DepositInvestmentBatchRecord(
        batch_id="dib-cycle-1",
        environment="simulated",
        account_id="acct-sim-1",
        currency="USD",
        calendar_id="SYNTH_EXCHANGE",
        calendar_hash="a" * 64,
        policy_version=1,
        policy_snapshot={
            "consolidation_template_id": "cons-1",
            "authorization_template_id": "auth-1",
            "calendar_id": "SYNTH_EXCHANGE",
            "session_kind": "regular",
            "cancellation_lead_seconds": 3600,
            "cancellation_enabled": True,
        },
        queued_amount_str="100.00",
        scheduled_for=next_open,
        cancellation_cutoff=next_open - timedelta(hours=1),
        status="scheduled",
        order_graph_id=None,
        last_refusal_codes=[],
        created_at=now,
        updated_at=now,
    )
    session.add(batch)
    session.flush()

    def fake_load_calendar_layers(
        *args: object, **kwargs: object
    ) -> list[CalendarLayerDTO]:
        return []

    def fake_next_eligible_session(
        *args: object, **kwargs: object
    ) -> tuple[datetime, datetime, str]:
        return next_open, next_open - timedelta(hours=1), "c" * 64

    monkeypatch.setattr(mod, "load_calendar_layers", fake_load_calendar_layers)
    monkeypatch.setattr(mod, "next_eligible_session", fake_next_eligible_session)

    reschedule_batch(session, batch, at=now, refusal_codes=["order_graph_conflict"])
    session.flush()
    session.expire(batch)
    # Reloaded SQLite datetimes are naive; retry must remain idempotent.
    reschedule_batch(
        session,
        batch,
        at=now + timedelta(seconds=30),
        refusal_codes=["order_graph_conflict"],
    )
    await_reassessment(
        session,
        batch,
        at=now + timedelta(minutes=1),
        refusal_codes=["policy_disabled"],
    )
    reschedule_batch(
        session,
        batch,
        at=now + timedelta(minutes=2),
        refusal_codes=["order_graph_conflict"],
    )

    reassessed_events = session.scalars(
        select(DepositInvestmentBatchEventRecord).where(
            DepositInvestmentBatchEventRecord.batch_id == batch.batch_id,
            DepositInvestmentBatchEventRecord.event_kind == "reassessed",
        )
    ).all()
    assert len(reassessed_events) == 2


def test_fresh_durable_reserves_sums_matching_currency_and_rejects_negative() -> None:
    from maxfolio import deposit_investments as mod

    helper_name = "_fresh_durable_reserves"
    fresh_durable_reserves = cast(
        Callable[[Session, str, str], Decimal],
        getattr(mod, helper_name),
    )

    session = _session()
    now = datetime(2026, 7, 7, 13, 30, tzinfo=UTC)
    session.add_all(
        [
            VirtualSleeveCashRecord(
                environment="simulated",
                ledger_account_id="acct-sim-1",
                sleeve_id="sleeve-a",
                currency="USD",
                balance_str="1000.00",
                reserved_str="125.50",
                borrowed_str="0",
                money_scale=2,
                residual_mode="largest_remainder",
                replay_hash="a" * 64,
                policy_version="v1",
                updated_at=now,
            ),
            VirtualSleeveCashRecord(
                environment="simulated",
                ledger_account_id="acct-sim-1",
                sleeve_id="sleeve-b",
                currency="USD",
                balance_str="500.00",
                reserved_str="74.50",
                borrowed_str="0",
                money_scale=2,
                residual_mode="largest_remainder",
                replay_hash="b" * 64,
                policy_version="v1",
                updated_at=now,
            ),
            VirtualSleeveCashRecord(
                environment="simulated",
                ledger_account_id="acct-sim-1",
                sleeve_id="sleeve-c",
                currency="EUR",
                balance_str="500.00",
                reserved_str="99.00",
                borrowed_str="0",
                money_scale=2,
                residual_mode="largest_remainder",
                replay_hash="c" * 64,
                policy_version="v1",
                updated_at=now,
            ),
        ]
    )
    session.flush()

    assert fresh_durable_reserves(session, "acct-sim-1", "USD") == Decimal("200.00")

    neg_session = _session()
    neg_session.add(
        VirtualSleeveCashRecord(
            environment="simulated",
            ledger_account_id="acct-sim-1",
            sleeve_id="sleeve-neg",
            currency="USD",
            balance_str="500.00",
            reserved_str="-10.00",
            borrowed_str="0",
            money_scale=2,
            residual_mode="largest_remainder",
            replay_hash="d" * 64,
            policy_version="v1",
            updated_at=now,
        )
    )
    neg_session.flush()

    with pytest.raises(DepositInvestmentError, match="future cash reserve is negative"):
        fresh_durable_reserves(neg_session, "acct-sim-1", "USD")
