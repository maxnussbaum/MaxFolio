"""Integration & Temporal replay tests for durable order graphs (M10b, Q155-Q161, Q673)."""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from types import SimpleNamespace
from typing import cast

import pytest
from maxfolio.db import (
    Base,
    CashBalanceProjectionRecord,
    JournalEntryRecord,
    JournalLineRecord,
    OrderGraphRecord,
    PlanAuthorizationEvaluationRecord,
    VirtualSleeveCashRecord,
)
from maxfolio.order_graphs import (
    OrderGraphCancelRequestDTO,
    OrderGraphConflictError,
    OrderGraphCreateRequestDTO,
    OrderGraphDstRequestDTO,
    OrderGraphFillRequestDTO,
    OrderGraphReconcileRequestDTO,
    OrderGraphReplanRequestDTO,
    OrderGraphSubmitAckRequestDTO,
    OrderGraphSubmitAttemptRequestDTO,
    OrderGraphUnauthorizedError,
    apply_fill,
    confirm_cancel,
    create_order_graph,
    lock_account_cash_balances,
    order_graph_fill_external_event_id,
    propose_replan,
    reconcile_unknown,
    record_submit_ack,
    record_submit_attempt,
    request_cancel,
    run_order_graph_dst,
)
from sqlalchemy import create_engine
from sqlalchemy.dialects import postgresql
from sqlalchemy.orm import Session
from sqlalchemy.sql import Select


def _sqlite_session() -> Session:
    eng = create_engine("sqlite+pysqlite:///:memory:")
    Base.metadata.create_all(eng)
    return Session(eng)


def _seed_auth(session: Session, auth_id: str, *, authorized: bool = True) -> None:
    now = datetime(2026, 1, 15, 15, 0, tzinfo=UTC)
    session.add(
        PlanAuthorizationEvaluationRecord(
            authorization_id=auth_id,
            consolidation_id="cons-1",
            plan_hash="plan-hash-m10b",
            approval_id="appr-1" if authorized else None,
            policy_version="v1",
            policy_hash="pol-hash-1",
            environment="simulated",
            account_id="acct-sim-1",
            authorized=authorized,
            refusal_codes=[] if authorized else ["missing_approval"],
            request_payload={},
            verdict_payload={},
            export_manifest=None,
            created_at=now,
        )
    )
    session.add(
        CashBalanceProjectionRecord(
            environment="simulated",
            ledger_account_id="acct-sim-1",
            currency="USD",
            debit_total_str="10000.00",
            credit_total_str="0.00",
            net_balance_str="10000.00",
            scale=2,
            last_entry_id="cash-seed-entry",
            updated_at=now,
        )
    )
    session.commit()


def test_account_cash_lock_uses_ordered_for_update_projection_rows() -> None:
    class LockedRows:
        def all(self) -> list[object]:
            return [SimpleNamespace(currency="USD", net_balance_str="100.00")]

    class LockSession:
        statements: list[object]

        def __init__(self) -> None:
            self.statements = []

        def scalars(self, statement: object) -> LockedRows:
            self.statements.append(statement)
            return LockedRows()

    session = LockSession()
    balances = lock_account_cash_balances(
        cast(Session, session),
        environment="simulated",
        account_id="acct-sim-1",
        currencies={"USD"},
    )

    assert balances == {"USD": Decimal("100.00")}
    sql = str(
        cast(Select[tuple[CashBalanceProjectionRecord]], session.statements[0]).compile(
            dialect=postgresql.dialect()
        )
    )
    assert "FOR UPDATE" in sql
    assert "ORDER BY cash_balances.currency" in sql
    virtual_cash_sql = str(
        cast(Select[tuple[VirtualSleeveCashRecord]], session.statements[1]).compile(
            dialect=postgresql.dialect()
        )
    )
    assert "FOR UPDATE" in virtual_cash_sql
    assert "ORDER BY virtual_sleeve_cash.sleeve_id" in virtual_cash_sql


def _order(
    client_order_id: str,
    instrument_id: str,
    symbol: str,
    qty: str,
    price: str,
    depends_on: list[str] | None = None,
) -> dict[str, object]:
    return {
        "client_order_id": client_order_id,
        "environment": "simulated",
        "account_id": "acct-sim-1",
        "sleeve_id": "sleeve-core",
        "decision_id": "dec-1",
        "instrument_id": instrument_id,
        "symbol": symbol,
        "instrument_class": "etf",
        "side": "buy",
        "order_type": "limit",
        "quantity": qty,
        "limit_price": price,
        "currency": "USD",
        "time_in_force": "day",
        "expected_price": price,
        "max_slippage_bps": 50,
        "depends_on": depends_on or [],
        "submitted_at": "2026-01-15T15:00:00Z",
    }


def _has_order_graph_native() -> bool:
    try:
        import maxfolio_native

        return hasattr(maxfolio_native, "order_graph_create_json")
    except ImportError:
        return False


requires_native = pytest.mark.skipif(
    not _has_order_graph_native(),
    reason="maxfolio_native extension not built with order_graph bindings in this env",
)


@requires_native
def test_order_graph_requires_authorized_m10a_plan() -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-denied", authorized=False)
    with pytest.raises(OrderGraphUnauthorizedError):
        create_order_graph(
            session,
            OrderGraphCreateRequestDTO(
                graph_id="g-denied",
                plan_authorization_id="auth-denied",
                plan_version=1,
                fencing_token=1,
                requests=[_order("ord-a", "inst-vti", "VTI", "10", "100")],
                available_cash={"USD": "5000"},
                created_at="2026-01-15T15:00:00Z",
            ),
        )


@requires_native
def test_second_graph_cannot_reuse_cash_reserved_by_an_open_graph() -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-ok", authorized=True)
    create_order_graph(
        session,
        OrderGraphCreateRequestDTO(
            graph_id="g-first-cash-reservation",
            plan_authorization_id="auth-ok",
            plan_version=1,
            fencing_token=1,
            requests=[_order("ord-first", "inst-vti", "VTI", "70", "100")],
            available_cash={"USD": "10000"},
            created_at="2026-01-15T15:00:00Z",
        ),
    )

    with pytest.raises(
        OrderGraphConflictError, match="fresh account cash after reservations"
    ):
        create_order_graph(
            session,
            OrderGraphCreateRequestDTO(
                graph_id="g-second-cash-reservation",
                plan_authorization_id="auth-ok",
                plan_version=1,
                fencing_token=2,
                requests=[_order("ord-second", "inst-bnd", "BND", "40", "100")],
                available_cash={"USD": "5000"},
                created_at="2026-01-15T15:00:00Z",
            ),
        )


@requires_native
def test_order_graph_can_join_and_rollback_with_the_callers_transaction() -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-ok", authorized=True)

    create_order_graph(
        session,
        OrderGraphCreateRequestDTO(
            graph_id="g-caller-transaction",
            plan_authorization_id="auth-ok",
            plan_version=1,
            fencing_token=1,
            requests=[_order("ord-caller", "inst-vti", "VTI", "1", "100")],
            available_cash={"USD": "500"},
            created_at="2026-01-15T15:00:00Z",
        ),
        commit=False,
    )

    assert session.in_transaction()
    assert session.get(OrderGraphRecord, "g-caller-transaction") is not None
    session.rollback()
    assert session.get(OrderGraphRecord, "g-caller-transaction") is None


@pytest.mark.parametrize("terminal_status", ["completed", "reconciled"])
@requires_native
def test_terminal_unreflected_fills_survive_unlinked_projection_changes(
    terminal_status: str,
) -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-ok", authorized=True)
    cash = session.get(CashBalanceProjectionRecord, ("simulated", "acct-sim-1", "USD"))
    assert cash is not None
    cash.debit_total_str = "100.00"
    cash.net_balance_str = "100.00"
    session.commit()

    create_order_graph(
        session,
        OrderGraphCreateRequestDTO(
            graph_id=f"g-terminal-fill-reservation-{terminal_status}",
            plan_authorization_id="auth-ok",
            plan_version=1,
            fencing_token=1,
            requests=[_order("ord-partial", "inst-vti", "VTI", "0.8", "100")],
            available_cash={"USD": "100"},
            created_at="2026-01-15T15:00:00Z",
        ),
    )
    record_submit_attempt(
        session,
        f"g-terminal-fill-reservation-{terminal_status}",
        OrderGraphSubmitAttemptRequestDTO(
            client_order_id="ord-partial",
            idempotency_key="submit-partial-reservation",
            fence_token=1,
            at="2026-01-15T15:00:01Z",
        ),
    )
    record_submit_ack(
        session,
        f"g-terminal-fill-reservation-{terminal_status}",
        OrderGraphSubmitAckRequestDTO(
            ack={
                "order_id": "broker-partial",
                "client_order_id": "ord-partial",
                "status": "accepted",
                "accepted_at": "2026-01-15T15:00:02Z",
                "response_dropped": False,
            },
            fence_token=1,
        ),
    )
    apply_fill(
        session,
        f"g-terminal-fill-reservation-{terminal_status}",
        OrderGraphFillRequestDTO(
            fill={
                "fill_id": "fill-partial-30",
                "order_id": "broker-partial",
                "client_order_id": "ord-partial",
                "sequence": 1,
                "quantity": "0.8",
                "price": "100",
                "fee": "0",
                "currency": "USD",
                "executed_at": "2026-01-15T15:00:03Z",
                "idempotency_key": "fill-partial-30",
            },
            fence_token=1,
        ),
    )
    cash.net_balance_str = "20.00"
    session.commit()

    graph = session.get(
        OrderGraphRecord, f"g-terminal-fill-reservation-{terminal_status}"
    )
    assert graph is not None
    if terminal_status == "reconciled":
        graph.status = "reconciled"
        session.commit()
    else:
        assert graph.status == "completed"

    with pytest.raises(
        OrderGraphConflictError, match="fresh account cash after reservations"
    ):
        create_order_graph(
            session,
            OrderGraphCreateRequestDTO(
                graph_id=f"g-overcommitted-after-fill-{terminal_status}",
                plan_authorization_id="auth-ok",
                plan_version=1,
                fencing_token=2,
                requests=[_order("ord-second", "inst-bnd", "BND", "0.2", "100")],
                available_cash={"USD": "20"},
                created_at="2026-01-15T15:00:04Z",
            ),
        )


@pytest.mark.parametrize("offsetting_cash_debit", ["0", "80"])
@requires_native
def test_reflected_terminal_fill_requires_exact_net_cash_debit(
    offsetting_cash_debit: str,
) -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-ok", authorized=True)
    cash = session.get(CashBalanceProjectionRecord, ("simulated", "acct-sim-1", "USD"))
    assert cash is not None
    cash.debit_total_str = "100.00"
    cash.net_balance_str = "100.00"
    session.commit()

    graph_id = "g-reflected-fill-reservation"
    fill_id = "fill-reflected-80"
    create_order_graph(
        session,
        OrderGraphCreateRequestDTO(
            graph_id=graph_id,
            plan_authorization_id="auth-ok",
            plan_version=1,
            fencing_token=1,
            requests=[_order("ord-reflected", "inst-vti", "VTI", "0.8", "100")],
            available_cash={"USD": "100"},
            created_at="2026-01-15T15:00:00Z",
        ),
    )
    record_submit_attempt(
        session,
        graph_id,
        OrderGraphSubmitAttemptRequestDTO(
            client_order_id="ord-reflected",
            idempotency_key="submit-reflected-fill",
            fence_token=1,
            at="2026-01-15T15:00:01Z",
        ),
    )
    record_submit_ack(
        session,
        graph_id,
        OrderGraphSubmitAckRequestDTO(
            ack={
                "order_id": "broker-reflected",
                "client_order_id": "ord-reflected",
                "status": "accepted",
                "accepted_at": "2026-01-15T15:00:02Z",
                "response_dropped": False,
            },
            fence_token=1,
        ),
    )
    apply_fill(
        session,
        graph_id,
        OrderGraphFillRequestDTO(
            fill={
                "fill_id": fill_id,
                "order_id": "broker-reflected",
                "client_order_id": "ord-reflected",
                "sequence": 1,
                "quantity": "0.8",
                "price": "100",
                "fee": "0",
                "currency": "USD",
                "executed_at": "2026-01-15T15:00:03Z",
                "idempotency_key": "fill-reflected-80",
            },
            fence_token=1,
        ),
    )

    session.add(
        JournalEntryRecord(
            environment="simulated",
            entry_id="journal-reflected-fill",
            idempotency_key="journal-reflected-fill",
            external_event_id=order_graph_fill_external_event_id(
                graph_id, "ord-reflected", fill_id
            ),
            effective_at=datetime(2026, 1, 15, 15, 0, 4, tzinfo=UTC),
            recorded_at=datetime(2026, 1, 15, 15, 0, 4, tzinfo=UTC),
            reverses_entry_id=None,
            description="simulated order fill cash settlement",
            content_hash="a" * 64,
            entry_json={},
        )
    )
    session.add(
        JournalLineRecord(
            environment="simulated",
            entry_id="journal-reflected-fill",
            line_index=0,
            ledger_account_id="acct-sim-1",
            side="credit",
            currency="USD",
            amount_str="80.00",
            scale=2,
            memo=None,
        )
    )
    if offsetting_cash_debit != "0":
        session.add(
            JournalLineRecord(
                environment="simulated",
                entry_id="journal-reflected-fill",
                line_index=1,
                ledger_account_id="acct-sim-1",
                side="debit",
                currency="USD",
                amount_str=offsetting_cash_debit,
                scale=2,
                memo=None,
            )
        )
    cash.net_balance_str = "20.00" if offsetting_cash_debit == "0" else "100.00"
    session.commit()

    request = OrderGraphCreateRequestDTO(
        graph_id="g-after-reflected-fill",
        plan_authorization_id="auth-ok",
        plan_version=1,
        fencing_token=2,
        requests=[
            _order(
                "ord-after-reflection",
                "inst-bnd",
                "BND",
                "0.2" if offsetting_cash_debit == "0" else "0.21",
                "100",
            )
        ],
        available_cash={"USD": "20" if offsetting_cash_debit == "0" else "100"},
        created_at="2026-01-15T15:00:05Z",
    )
    if offsetting_cash_debit == "0":
        assert create_order_graph(session, request).status == "pending"
    else:
        with pytest.raises(
            OrderGraphConflictError,
            match="net cash debit does not match its fill",
        ):
            create_order_graph(session, request)


def test_fill_cash_source_identity_includes_order_scope() -> None:
    first = order_graph_fill_external_event_id("graph-1", "order-a", "shared-fill")
    second = order_graph_fill_external_event_id("graph-1", "order-b", "shared-fill")

    assert first != second


@requires_native
def test_order_graph_end_to_end_unknown_reconcile_cancel_replan() -> None:
    session = _sqlite_session()
    _seed_auth(session, "auth-ok", authorized=True)

    ord_a = _order("ord-a", "inst-vti", "VTI", "10", "100")
    ord_b = _order("ord-b", "inst-bnd", "BND", "4", "50", depends_on=["ord-a"])
    ord_c = _order("ord-c", "inst-vxus", "VXUS", "10", "60")

    graph = create_order_graph(
        session,
        OrderGraphCreateRequestDTO(
            graph_id="g-1",
            plan_authorization_id="auth-ok",
            plan_version=1,
            fencing_token=1,
            requests=[ord_a, ord_b, ord_c],
            available_cash={"USD": "5000"},
            created_at="2026-01-15T15:00:00Z",
        ),
    )
    assert graph.ready_order_ids == ["ord-a", "ord-c"]

    # Submit A with dropped ack -> submitted_unknown.
    record_submit_attempt(
        session,
        "g-1",
        OrderGraphSubmitAttemptRequestDTO(
            client_order_id="ord-a",
            idempotency_key="sub-a-1",
            fence_token=1,
            at="2026-01-15T15:00:01Z",
        ),
    )
    res = record_submit_ack(
        session,
        "g-1",
        OrderGraphSubmitAckRequestDTO(
            ack={
                "order_id": "brk-a",
                "client_order_id": "ord-a",
                "status": "accepted",
                "accepted_at": "2026-01-15T15:00:02Z",
                "response_dropped": True,
            },
            fence_token=1,
        ),
    )
    assert res.graph.status == "blocked_unknown"
    assert res.graph.ready_order_ids == ["ord-c"]

    # Blind retry is blocked.
    with pytest.raises(OrderGraphConflictError):
        record_submit_attempt(
            session,
            "g-1",
            OrderGraphSubmitAttemptRequestDTO(
                client_order_id="ord-a",
                idempotency_key="sub-a-retry",
                fence_token=1,
                at="2026-01-15T15:00:03Z",
            ),
        )

    # Independent branch C submits and fills completely.
    record_submit_attempt(
        session,
        "g-1",
        OrderGraphSubmitAttemptRequestDTO(
            client_order_id="ord-c",
            idempotency_key="sub-c-1",
            fence_token=1,
            at="2026-01-15T15:00:04Z",
        ),
    )
    record_submit_ack(
        session,
        "g-1",
        OrderGraphSubmitAckRequestDTO(
            ack={
                "order_id": "brk-c",
                "client_order_id": "ord-c",
                "status": "accepted",
                "accepted_at": "2026-01-15T15:00:05Z",
                "response_dropped": False,
            },
            fence_token=1,
        ),
    )
    apply_fill(
        session,
        "g-1",
        OrderGraphFillRequestDTO(
            fill={
                "fill_id": "f-c-1",
                "order_id": "brk-c",
                "client_order_id": "ord-c",
                "sequence": 1,
                "quantity": "10",
                "price": "60",
                "fee": "0",
                "currency": "USD",
                "executed_at": "2026-01-15T15:00:06Z",
                "idempotency_key": "fill-c-1",
            },
            fence_token=1,
        ),
    )

    # Reconcile A with partial fill (4/10), cancel remainder, then propose replan.
    reconcile_unknown(
        session,
        "g-1",
        OrderGraphReconcileRequestDTO(
            broker_snapshot={
                "order_id": "brk-a",
                "client_order_id": "ord-a",
                "request": ord_a,
                "status": "partially_filled",
                "ordered_qty": "10",
                "filled_qty": "4",
                "remaining_qty": "6",
                "fills": [
                    {
                        "fill_id": "f-a-1",
                        "order_id": "brk-a",
                        "client_order_id": "ord-a",
                        "sequence": 1,
                        "quantity": "4",
                        "price": "100",
                        "fee": "0",
                        "currency": "USD",
                        "executed_at": "2026-01-15T15:00:07Z",
                        "idempotency_key": "fill-a-1",
                    }
                ],
                "cancel_request_id": None,
                "submission_unknown": False,
                "rejection_reason": None,
                "updated_at": "2026-01-15T15:00:07Z",
            },
            idempotency_key="rec-a-1",
            fence_token=2,
            at="2026-01-15T15:00:08Z",
        ),
    )
    request_cancel(
        session,
        "g-1",
        OrderGraphCancelRequestDTO(
            client_order_id="ord-a",
            cancel_id="cxl-a-1",
            idempotency_key="cxl-req-a-1",
            fence_token=2,
            at="2026-01-15T15:00:09Z",
        ),
    )
    confirm_cancel(
        session,
        "g-1",
        OrderGraphCancelRequestDTO(
            client_order_id="ord-a",
            cancel_id="cxl-a-1",
            idempotency_key="cxl-cfm-a-1",
            fence_token=2,
            at="2026-01-15T15:00:10Z",
        ),
    )
    replanned = propose_replan(
        session,
        "g-1",
        OrderGraphReplanRequestDTO(fence_token=2, next_version=2),
    )
    assert replanned.status == "reconciled"
    assert replanned.replan_proposal is not None
    from typing import cast

    orders = replanned.replan_proposal["orders"]
    assert isinstance(orders, list)
    first_order = cast(list[object], orders)[0]
    assert isinstance(first_order, dict)
    assert first_order["quantity"] == "6"

    dst_report = run_order_graph_dst(OrderGraphDstRequestDTO(seed=42))
    assert dst_report["passed"] is True


@pytest.mark.asyncio
async def test_replay_order_graph_workflow_history() -> None:
    from pathlib import Path

    from maxfolio.workflow import OrderGraphExecutionWorkflow
    from temporalio.client import WorkflowHistory
    from temporalio.contrib.pydantic import pydantic_data_converter
    from temporalio.worker import Replayer

    fixture = Path("tests/fixtures/order_graph_workflow_history.json")
    assert fixture.exists(), f"Missing fixture: {fixture}"
    history = WorkflowHistory.from_json(
        "wf-order-graph-fixture",
        fixture.read_text(encoding="utf-8"),
    )
    assert len(history.events) > 0
    assert history.events[-1].HasField("workflow_execution_completed_event_attributes")
    replayer = Replayer(
        workflows=[OrderGraphExecutionWorkflow],
        data_converter=pydantic_data_converter,
    )
    await replayer.replay_workflow(history)
