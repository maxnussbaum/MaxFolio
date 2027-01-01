"""Durable, simulated investment batches for settled irregular deposits (M11a)."""

from __future__ import annotations

import hashlib
import json
import math
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Literal, cast
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .calendars import (
    CalendarError,
    CalendarLayerDTO,
    ResolvedDayDTO,
    SessionKind,
    load_calendar_layers,
    resolve_day,
)
from .compliance import load_external_compliance_policy_from_env
from .db import (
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
    PriceBar,
    VirtualOwnershipEventRecord,
    VirtualSleeveCashRecord,
    VirtualSleevePositionRecord,
)
from .intent_consolidation import (
    ConsolidationError,
    ConsolidationInputError,
    ConsolidationRequestDTO,
    ConsolidationResultDTO,
    run_intention_consolidation,
)
from .journal_reversals import (
    REVERSAL_LOOKUP_BATCH_SIZE,
    JournalReversalChainError,
    effective_reversal_map,
)
from .order_graphs import (
    OrderGraphConflictError,
    OrderGraphCreateRequestDTO,
    create_order_graph,
    held_graph_cash_reservations,
    lock_account_cash_balances,
)
from .plan_authorization import (
    AuthorizationPolicyDTO,
    AuthorizePlanRequestDTO,
    IssuePlanApprovalRequestDTO,
    PlanAuthorizationError,
    PlanOrderQuoteFreshnessDTO,
    authorize_plan,
    compute_policy_hash,
    issue_plan_approval,
)
from .sleeves import CapabilityCheckRequest, check_capabilities_payload
from .sql_transactions import ensure_outer_transaction

BatchStatus = Literal[
    "scheduled", "cancelled", "awaiting_reassessment", "graph_created", "no_op"
]
_POLICY_REASSESSMENT_REFUSAL_CODES = frozenset(
    {
        "deposit_sleeve_not_in_template",
        "existing_graph_authorization_unavailable",
        "max_order_count_exceeded",
        "pipeline_template_invalid",
        "pipeline_template_unavailable",
        "policy_disabled",
    }
)


class DepositInvestmentError(ValueError):
    """Raised for invalid policy, source deposit, or lifecycle transitions."""


class DepositInvestmentTemplateError(DepositInvestmentError):
    """Raised when a pinned pipeline template cannot support the deposit run."""


class DepositInvestmentNotFoundError(DepositInvestmentError):
    """Raised when a requested deposit investment batch does not exist."""


class DepositInvestmentConflictError(DepositInvestmentError):
    """Raised when an idempotent batch operation conflicts with durable state."""


class _CalendarVersionChangedError(DepositInvestmentError):
    """Raised when a queued window no longer resolves under its pinned calendar."""


class DepositInvestmentPolicyInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Literal["simulated"] = "simulated"
    account_id: str = Field(min_length=1, max_length=128)
    consolidation_template_id: str = Field(min_length=1, max_length=128)
    authorization_template_id: str = Field(min_length=1, max_length=128)
    calendar_id: str = Field(min_length=1, max_length=64)
    session_kind: SessionKind = "regular"
    cancellation_lead_seconds: int = Field(default=86_400, ge=0, le=604_800)
    cancellation_enabled: bool = True
    enabled: bool = True


class DepositInvestmentPolicyDTO(DepositInvestmentPolicyInputDTO):
    policy_version: int
    updated_at: str


class DepositInvestmentBatchDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    batch_id: str
    environment: Literal["simulated"]
    account_id: str
    currency: str
    calendar_id: str
    calendar_hash: str
    policy_version: int
    queued_amount: str
    scheduled_for: str | None
    cancellation_cutoff: str | None
    cancellation_enabled: bool
    status: BatchStatus
    order_graph_id: str | None
    last_refusal_codes: list[str]
    deposit_event_ids: list[str]
    created_at: str
    updated_at: str


class DepositInvestmentBatchCancelDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    batch: DepositInvestmentBatchDTO
    cancelled: bool


def _utc(value: datetime) -> datetime:
    return value.astimezone(UTC) if value.tzinfo else value.replace(tzinfo=UTC)


def _iso(value: datetime | None) -> str | None:
    if value is None:
        return None
    return _utc(value).isoformat().replace("+00:00", "Z")


def _iso_required(value: datetime) -> str:
    return _utc(value).isoformat().replace("+00:00", "Z")


def _json_object(value: object, *, field: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise DepositInvestmentError(f"{field} must be an object")
    return cast(dict[str, object], value)


def _parse_amount(raw: object, *, field: str) -> Decimal:
    if not isinstance(raw, str):
        raise DepositInvestmentError(f"deposit {field} must be a decimal string")
    try:
        amount = Decimal(raw)
    except InvalidOperation as exc:
        raise DepositInvestmentError(f"deposit {field} is not a decimal") from exc
    if not amount.is_finite():
        raise DepositInvestmentError(f"deposit {field} must be finite")
    return amount


def _fresh_durable_reserves(
    session: Session, account_id: str, currency: str
) -> Decimal:
    rows = session.scalars(
        select(VirtualSleeveCashRecord).where(
            VirtualSleeveCashRecord.environment == "simulated",
            VirtualSleeveCashRecord.ledger_account_id == account_id,
            VirtualSleeveCashRecord.currency == currency,
        )
    ).all()
    durable_reserves = Decimal("0")
    for row in rows:
        sleeve_reserved = _parse_amount(row.reserved_str, field="future cash reserve")
        if sleeve_reserved < Decimal("0"):
            raise DepositInvestmentError("future cash reserve is negative")
        durable_reserves += sleeve_reserved
    return durable_reserves


def _fresh_margin_debt(session: Session, account_id: str, currency: str) -> Decimal:
    rows = session.scalars(
        select(VirtualSleeveCashRecord).where(
            VirtualSleeveCashRecord.environment == "simulated",
            VirtualSleeveCashRecord.ledger_account_id == account_id,
        )
    ).all()
    if not rows:
        raise DepositInvestmentError("fresh margin debt is unavailable")
    debt = Decimal("0")
    for row in rows:
        sleeve_debt = _parse_amount(row.borrowed_str, field="margin debt")
        if sleeve_debt < Decimal("0"):
            raise DepositInvestmentError("fresh margin debt is negative")
        if row.currency != currency and sleeve_debt > Decimal("0"):
            raise DepositInvestmentError(
                "fresh margin debt currency is unsupported without FX"
            )
        if row.currency != currency:
            continue
        debt += sleeve_debt
    return debt


def fresh_authorization_safety_inputs(
    authorization_payload: dict[str, object],
    result: ConsolidationResultDTO,
    *,
    as_of: datetime,
) -> dict[str, object]:
    raw_gate = authorization_payload.get("capability_gate_request")
    if not isinstance(raw_gate, dict):
        raise DepositInvestmentError("fresh capability gate request is unavailable")

    current_policy = load_external_compliance_policy_from_env()
    current_policy_active = False
    if current_policy is not None:
        try:
            effective_from = date.fromisoformat(current_policy.effective_from)
            effective_until = (
                date.fromisoformat(current_policy.effective_until)
                if current_policy.effective_until is not None
                else None
            )
        except ValueError as exc:
            raise DepositInvestmentError(
                "current compliance policy effective dates are malformed"
            ) from exc
        effective_date = _utc(as_of).date()
        current_policy_active = effective_date >= effective_from and (
            effective_until is None or effective_date < effective_until
        )
    gate_payload = dict(cast(dict[str, object], raw_gate))
    evaluated_at_raw = authorization_payload.get("evaluated_at")
    if not isinstance(evaluated_at_raw, str):
        raise DepositInvestmentError(
            "capability attestation reference time is unavailable"
        )
    try:
        evaluated_at = _utc(
            datetime.fromisoformat(evaluated_at_raw.replace("Z", "+00:00"))
        )
    except ValueError as exc:
        raise DepositInvestmentError(
            "capability attestation reference time is malformed"
        ) from exc
    elapsed_seconds = (_utc(as_of) - evaluated_at).total_seconds()
    if elapsed_seconds < 0:
        raise DepositInvestmentError(
            "capability attestation reference time is in the future"
        )
    attestation_value = gate_payload.get("compliance_attestation")
    if isinstance(attestation_value, dict):
        attestation = cast(dict[str, object], attestation_value)
        age_seconds = attestation.get("age_s")
        if isinstance(age_seconds, int) and not isinstance(age_seconds, bool):
            refreshed_attestation = dict(attestation)
            refreshed_attestation["age_s"] = age_seconds + math.ceil(elapsed_seconds)
            if current_policy is not None:
                refreshed_attestation["effective_active"] = current_policy_active
            gate_payload["compliance_attestation"] = refreshed_attestation
    gate_payload["compliance_policy"] = (
        {
            "policy_version": current_policy.policy_version,
            "policy_hash": current_policy.policy_hash,
            "blocked_symbols": current_policy.blocked_symbols,
            "blocked_instrument_classes": current_policy.blocked_instrument_classes,
            "restricted_wrapper_traits": current_policy.restricted_wrapper_traits,
            "preclearance_required": current_policy.preclearance_required,
            "attestation_max_age_s": current_policy.attestation_max_age_s,
            "require_verified_etf_wrappers": current_policy.require_verified_etf_wrappers,
        }
        if current_policy is not None
        else None
    )
    gate_payload["is_mutating"] = True
    gate_request = CapabilityCheckRequest.model_validate(gate_payload)
    gate_verdict = check_capabilities_payload(gate_request)
    breached_limits = result.selected.risk.breached_limits
    return {
        "capability_gate_request": gate_request.model_dump(mode="json"),
        "preclearance_granted": (
            gate_verdict.allowed
            and current_policy is not None
            and current_policy_active
        ),
        "risk_engine_veto": bool(breached_limits),
        "risk_engine_veto_reason": ";".join(breached_limits)
        if breached_limits
        else None,
    }


def _fresh_authorization_balance_buckets(
    raw_buckets: dict[str, object],
    *,
    settled_cash: Decimal,
    open_order_reserved: Decimal,
    cash_reserve: Decimal,
    margin_debt: Decimal,
    currency: str,
) -> dict[str, object]:
    return {
        **raw_buckets,
        "settled_cash": format(settled_cash, "f"),
        "open_order_reserved": format(open_order_reserved, "f"),
        "cash_reserve": format(cash_reserve, "f"),
        "margin_debt": format(margin_debt, "f"),
        "native_currency": currency,
        "base_currency": currency,
        "native_amount": format(settled_cash, "f"),
    }


def next_eligible_session(
    layers: list[CalendarLayerDTO],
    *,
    calendar_id: str,
    session_kind: SessionKind,
    recorded_at: datetime,
    cancellation_lead_seconds: int,
    cancellation_enabled: bool = True,
) -> tuple[datetime, datetime, str]:
    """Return the first session satisfying the configured cancellation lead."""
    recorded_utc = _utc(recorded_at)
    lead_seconds = cancellation_lead_seconds if cancellation_enabled else 0
    earliest_open = recorded_utc + timedelta(seconds=lead_seconds)
    current_day = earliest_open.date()
    for day_offset in range(0, 370):
        trading_date = (current_day + timedelta(days=day_offset)).isoformat()
        resolved = resolve_day(layers, calendar_id, "trading", trading_date)
        for window in resolved.sessions:
            if window.kind != session_kind:
                continue
            session_open = datetime.fromisoformat(
                window.open_utc.replace("Z", "+00:00")
            )
            session_close = datetime.fromisoformat(
                window.close_utc.replace("Z", "+00:00")
            )
            session_open = _utc(session_open)
            session_close = _utc(session_close)
            if session_close <= session_open:
                raise DepositInvestmentError("calendar session close must follow open")
            if session_open >= earliest_open:
                return (
                    session_open,
                    session_open - timedelta(seconds=lead_seconds),
                    resolved.winning_source_hash,
                )
    raise DepositInvestmentError(
        "calendar has no eligible session in the next 370 days"
    )


def _policy_to_dto(row: DepositInvestmentPolicyRecord) -> DepositInvestmentPolicyDTO:
    return DepositInvestmentPolicyDTO(
        environment=cast(Literal["simulated"], row.environment),
        account_id=row.account_id,
        consolidation_template_id=row.consolidation_template_id,
        authorization_template_id=row.authorization_template_id,
        calendar_id=row.calendar_id,
        session_kind=cast(SessionKind, row.session_kind),
        cancellation_lead_seconds=row.cancellation_lead_seconds,
        cancellation_enabled=row.cancellation_enabled,
        enabled=row.enabled,
        policy_version=row.policy_version,
        updated_at=_utc(row.updated_at).isoformat().replace("+00:00", "Z"),
    )


def _batch_to_dto(
    session: Session,
    row: DepositInvestmentBatchRecord,
    *,
    event_ids: list[str] | None = None,
) -> DepositInvestmentBatchDTO:
    if event_ids is None:
        event_ids = list(
            session.scalars(
                select(DepositInvestmentBatchDepositRecord.source_event_id)
                .where(
                    DepositInvestmentBatchDepositRecord.environment == row.environment,
                    DepositInvestmentBatchDepositRecord.batch_id == row.batch_id,
                )
                .order_by(DepositInvestmentBatchDepositRecord.source_event_id)
            ).all()
        )
    policy = row.policy_snapshot
    return DepositInvestmentBatchDTO(
        batch_id=row.batch_id,
        environment=cast(Literal["simulated"], row.environment),
        account_id=row.account_id,
        currency=row.currency,
        calendar_id=row.calendar_id,
        calendar_hash=row.calendar_hash,
        policy_version=row.policy_version,
        queued_amount=row.queued_amount_str,
        scheduled_for=_iso(row.scheduled_for),
        cancellation_cutoff=_iso(row.cancellation_cutoff),
        cancellation_enabled=bool(policy.get("cancellation_enabled", True)),
        status=cast(BatchStatus, row.status),
        order_graph_id=row.order_graph_id,
        last_refusal_codes=list(row.last_refusal_codes),
        deposit_event_ids=event_ids,
        created_at=_utc(row.created_at).isoformat().replace("+00:00", "Z"),
        updated_at=_utc(row.updated_at).isoformat().replace("+00:00", "Z"),
    )


def get_policy(
    session: Session, account_id: str | None = None, *, limit: int = 100
) -> list[DepositInvestmentPolicyDTO]:
    stmt = select(DepositInvestmentPolicyRecord).order_by(
        DepositInvestmentPolicyRecord.account_id
    )
    if account_id is not None:
        stmt = stmt.where(DepositInvestmentPolicyRecord.account_id == account_id)
    rows = session.scalars(stmt.limit(max(1, min(limit, 500)))).all()
    return [_policy_to_dto(row) for row in rows]


def _validate_templates(
    session: Session, payload: DepositInvestmentPolicyInputDTO
) -> None:
    consolidation = session.get(
        IntentionConsolidationRunRecord, payload.consolidation_template_id
    )
    if (
        consolidation is None
        or consolidation.environment != "simulated"
        or consolidation.account_id != payload.account_id
    ):
        raise DepositInvestmentError(
            "consolidation template must be a simulated run for this account"
        )
    authorization = session.get(
        PlanAuthorizationEvaluationRecord, payload.authorization_template_id
    )
    if (
        authorization is None
        or authorization.environment != "simulated"
        or authorization.account_id != payload.account_id
    ):
        raise DepositInvestmentError(
            "authorization template must be a simulated evaluation for this account"
        )
    try:
        template_request = authorization.request_payload
        policy = template_request["policy"]
        if (
            not isinstance(policy, dict)
            or "cash_only_mode" not in policy
            or policy["cash_only_mode"] is not True
        ):
            raise DepositInvestmentError(
                "authorization template must enforce cash-only mode"
            )
    except (KeyError, TypeError) as exc:
        raise DepositInvestmentError(
            "authorization template request is invalid"
        ) from exc


def _event(
    session: Session,
    row: VirtualOwnershipEventRecord,
    *,
    reassessment_at: datetime | None = None,
) -> None:
    payload = row.event_json.get("payload")
    if not isinstance(payload, dict):
        return
    payload = cast(dict[str, object], payload)
    if (
        payload.get("kind") != "external_cash_flow"
        or payload.get("is_deposit") is not True
    ):
        return
    if row.environment != "simulated":
        return
    _acquire_deposit_account_lock(session, row.ledger_account_id)
    policies = session.scalars(
        select(DepositInvestmentPolicyRecord)
        .where(
            DepositInvestmentPolicyRecord.environment == "simulated",
            DepositInvestmentPolicyRecord.account_id == row.ledger_account_id,
            DepositInvestmentPolicyRecord.enabled.is_(True),
        )
        .with_for_update()
    ).all()
    for policy in policies:
        _enqueue_deposit(session, policy, row, payload, reassessment_at=reassessment_at)


def _validate_settled_inflow(
    session: Session,
    policy: DepositInvestmentPolicyRecord,
    row: VirtualOwnershipEventRecord,
    payload: dict[str, object],
) -> tuple[Decimal, str, str]:
    if row.linked_journal_entry_id is None:
        raise DepositInvestmentError(
            "investment deposit must link to a posted cash journal entry"
        )
    journal = session.get(
        JournalEntryRecord, ("simulated", row.linked_journal_entry_id)
    )
    if journal is None or journal.reverses_entry_id is not None:
        raise DepositInvestmentError(
            "investment deposit journal entry is missing or reversed"
        )
    reversals = _deposit_effective_reversals(session, [journal.entry_id])
    if journal.entry_id in reversals:
        raise DepositInvestmentError(
            "investment deposit journal entry is missing or reversed"
        )
    sleeve_id = payload.get("sleeve_id")
    currency = row.currency
    if not isinstance(sleeve_id, str) or not sleeve_id:
        raise DepositInvestmentError("investment deposit requires a sleeve_id")
    amount = _parse_amount(payload.get("amount"), field="amount")
    if amount <= Decimal("0"):
        raise DepositInvestmentError("investment deposit amount must be positive")
    cash_account = session.get(
        LedgerAccountRecord, ("simulated", row.ledger_account_id)
    )
    if (
        cash_account is None
        or cash_account.account_type != "asset"
        or cash_account.currency != currency
    ):
        raise DepositInvestmentError(
            "deposit source account is not settled cash in its declared currency"
        )
    cash_delta = Decimal("0")
    lines = session.scalars(
        select(JournalLineRecord).where(
            JournalLineRecord.environment == "simulated",
            JournalLineRecord.entry_id == journal.entry_id,
            JournalLineRecord.ledger_account_id == row.ledger_account_id,
            JournalLineRecord.currency == currency,
        )
    ).all()
    for line in lines:
        line_amount = _parse_amount(line.amount_str, field="journal line amount")
        cash_delta += line_amount if line.side == "debit" else -line_amount
    if cash_delta != amount:
        raise DepositInvestmentError(
            "deposit amount does not match its posted cash inflow"
        )
    return amount, sleeve_id, currency


def _acquire_deposit_account_lock(session: Session, account_id: str) -> None:
    """Serialize deposit ingestion and policy enablement for one account."""
    dialect_name = session.get_bind().dialect.name
    if dialect_name == "sqlite":
        ensure_outer_transaction(session, immediate=True)
        return
    if dialect_name != "postgresql":
        return
    digest = hashlib.sha256(
        f"maxfolio:deposit-investments:account:{account_id}".encode()
    ).digest()
    lock_id = int.from_bytes(digest[:8], byteorder="big", signed=True)
    session.execute(
        text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": lock_id}
    )


def _append_batch_event(
    session: Session,
    batch: DepositInvestmentBatchRecord,
    *,
    kind: str,
    idempotency_key: str,
    payload: dict[str, object],
    at: datetime,
) -> None:
    ensure_outer_transaction(session)
    for attempt in range(3):
        existing = session.scalar(
            select(DepositInvestmentBatchEventRecord).where(
                DepositInvestmentBatchEventRecord.environment == "simulated",
                DepositInvestmentBatchEventRecord.batch_id == batch.batch_id,
                DepositInvestmentBatchEventRecord.idempotency_key == idempotency_key,
            )
        )
        if existing is not None:
            if existing.event_kind != kind or existing.payload != payload:
                raise DepositInvestmentConflictError(
                    "batch lifecycle idempotency key conflicts"
                )
            return
        seq = session.scalar(
            select(func.max(DepositInvestmentBatchEventRecord.seq)).where(
                DepositInvestmentBatchEventRecord.environment == "simulated",
                DepositInvestmentBatchEventRecord.batch_id == batch.batch_id,
            )
        )
        event_digest = hashlib.sha256(
            f"{batch.batch_id}:{kind}:{idempotency_key}".encode()
        ).hexdigest()[:32]
        row = DepositInvestmentBatchEventRecord(
            event_id=f"dbe-{event_digest}",
            environment="simulated",
            batch_id=batch.batch_id,
            seq=(seq or 0) + 1,
            idempotency_key=idempotency_key,
            event_kind=kind,
            payload=payload,
            created_at=_utc(at),
        )
        try:
            with session.begin_nested():
                session.add(row)
                session.flush()
            return
        except IntegrityError as exc:
            if attempt == 2:
                raise DepositInvestmentConflictError(
                    "batch lifecycle event sequence could not be allocated"
                ) from exc


def _enqueue_deposit(
    session: Session,
    policy: DepositInvestmentPolicyRecord,
    event_row: VirtualOwnershipEventRecord,
    payload: dict[str, object],
    *,
    reassessment_at: datetime | None = None,
) -> DepositInvestmentBatchRecord | None:
    recorded_at = _utc(event_row.recorded_at)
    schedule_from = (
        _utc(reassessment_at) if reassessment_at is not None else recorded_at
    )
    prior = session.get(
        DepositInvestmentBatchDepositRecord,
        ("simulated", event_row.event_id),
    )
    if prior is not None:
        prior_batch = session.scalar(
            select(DepositInvestmentBatchRecord)
            .where(
                DepositInvestmentBatchRecord.environment == "simulated",
                DepositInvestmentBatchRecord.batch_id == prior.batch_id,
            )
            .with_for_update()
        )
        if prior_batch is None:
            raise DepositInvestmentError(
                "deposit batch membership points to a missing batch"
            )
        if (
            prior_batch.status == "awaiting_reassessment"
            and prior_batch.scheduled_for is None
            and prior_batch.policy_version != policy.policy_version
        ):
            prior_batch.policy_version = policy.policy_version
            prior_batch.calendar_id = policy.calendar_id
            prior_batch.policy_snapshot = {
                "consolidation_template_id": policy.consolidation_template_id,
                "authorization_template_id": policy.authorization_template_id,
                "calendar_id": policy.calendar_id,
                "session_kind": policy.session_kind,
                "cancellation_lead_seconds": policy.cancellation_lead_seconds,
                "cancellation_enabled": policy.cancellation_enabled,
            }
            _reschedule_batch(
                session,
                prior_batch,
                at=_utc(reassessment_at)
                if reassessment_at is not None
                else recorded_at,
                refusal_codes=[],
            )
        return prior_batch

    reversal_id = _deposit_reversal_entry_id(session, event_row)
    if reversal_id is not None:
        return None
    if event_row.linked_journal_entry_id is None:
        raise DepositInvestmentError(
            "investment deposit must link to a posted cash journal entry"
        )
    amount, sleeve_id, currency = _validate_settled_inflow(
        session, policy, event_row, payload
    )
    existing_journal_membership = session.scalar(
        select(DepositInvestmentBatchDepositRecord.source_event_id)
        .join(
            DepositInvestmentBatchRecord,
            (
                DepositInvestmentBatchRecord.environment
                == DepositInvestmentBatchDepositRecord.environment
            )
            & (
                DepositInvestmentBatchRecord.batch_id
                == DepositInvestmentBatchDepositRecord.batch_id
            ),
        )
        .where(
            DepositInvestmentBatchDepositRecord.environment == "simulated",
            DepositInvestmentBatchDepositRecord.linked_journal_entry_id
            == event_row.linked_journal_entry_id,
            DepositInvestmentBatchRecord.account_id == policy.account_id,
        )
        .limit(1)
        .with_for_update()
    )
    if existing_journal_membership is not None:
        raise DepositInvestmentConflictError(
            "journal entry is already queued for this account"
        )

    policy_snapshot: dict[str, object] = {
        "consolidation_template_id": policy.consolidation_template_id,
        "authorization_template_id": policy.authorization_template_id,
        "calendar_id": policy.calendar_id,
        "session_kind": policy.session_kind,
        "cancellation_lead_seconds": policy.cancellation_lead_seconds,
        "cancellation_enabled": policy.cancellation_enabled,
    }
    scheduled_for: datetime | None = None
    cutoff: datetime | None = None
    calendar_hash = "0" * 64
    refusal_codes: list[str] = []
    try:
        layers = load_calendar_layers(session, calendar_ids=[policy.calendar_id])
        scheduled_for, cutoff, calendar_hash = next_eligible_session(
            layers,
            calendar_id=policy.calendar_id,
            session_kind=cast(SessionKind, policy.session_kind),
            recorded_at=schedule_from,
            cancellation_lead_seconds=policy.cancellation_lead_seconds,
            cancellation_enabled=policy.cancellation_enabled,
        )
    except (CalendarError, ValueError):
        refusal_codes = ["calendar_coverage_unavailable"]

    batch: DepositInvestmentBatchRecord | None = None
    if scheduled_for is not None:
        batch = session.scalar(
            select(DepositInvestmentBatchRecord)
            .where(
                DepositInvestmentBatchRecord.environment == "simulated",
                DepositInvestmentBatchRecord.account_id == policy.account_id,
                DepositInvestmentBatchRecord.currency == currency,
                DepositInvestmentBatchRecord.scheduled_for == scheduled_for,
                DepositInvestmentBatchRecord.status.in_(
                    ["scheduled", "awaiting_reassessment"]
                ),
            )
            .with_for_update()
        )
    else:
        batch = session.scalar(
            select(DepositInvestmentBatchRecord)
            .where(
                DepositInvestmentBatchRecord.environment == "simulated",
                DepositInvestmentBatchRecord.account_id == policy.account_id,
                DepositInvestmentBatchRecord.currency == currency,
                DepositInvestmentBatchRecord.scheduled_for.is_(None),
                DepositInvestmentBatchRecord.status == "awaiting_reassessment",
            )
            .order_by(
                DepositInvestmentBatchRecord.created_at,
                DepositInvestmentBatchRecord.batch_id,
            )
            .with_for_update()
        )
    if batch is None:
        identity = (
            f"{policy.account_id}:{currency}:"
            f"{scheduled_for.isoformat() if scheduled_for else 'pending'}:"
            f"{event_row.event_id}"
        )
        digest = hashlib.sha256(identity.encode()).hexdigest()[:32]
        batch = DepositInvestmentBatchRecord(
            batch_id=f"dib-{digest}",
            environment="simulated",
            account_id=policy.account_id,
            currency=currency,
            calendar_id=policy.calendar_id,
            calendar_hash=calendar_hash,
            policy_version=policy.policy_version,
            policy_snapshot=policy_snapshot,
            queued_amount_str="0",
            scheduled_for=scheduled_for,
            cancellation_cutoff=cutoff,
            status="scheduled"
            if scheduled_for is not None
            else "awaiting_reassessment",
            order_graph_id=None,
            last_refusal_codes=refusal_codes,
            created_at=recorded_at,
            updated_at=recorded_at,
        )
        try:
            with session.begin_nested():
                session.add(batch)
                session.flush()
        except IntegrityError:
            # A concurrent reassessment may have claimed this active account window.
            batch = session.scalar(
                select(DepositInvestmentBatchRecord)
                .where(
                    DepositInvestmentBatchRecord.environment == "simulated",
                    DepositInvestmentBatchRecord.account_id == policy.account_id,
                    DepositInvestmentBatchRecord.currency == currency,
                    DepositInvestmentBatchRecord.scheduled_for == scheduled_for,
                    DepositInvestmentBatchRecord.status.in_(
                        ["scheduled", "awaiting_reassessment"]
                    ),
                )
                .with_for_update()
            )
            if batch is None:
                raise
    total = _parse_amount(batch.queued_amount_str, field="queued amount") + amount
    batch.queued_amount_str = format(total, "f")
    batch.updated_at = max(_utc(batch.updated_at), recorded_at)
    session.add(
        DepositInvestmentBatchDepositRecord(
            environment="simulated",
            source_event_id=event_row.event_id,
            batch_id=batch.batch_id,
            linked_journal_entry_id=event_row.linked_journal_entry_id,
            sleeve_id=sleeve_id,
            amount_str=format(amount, "f"),
            currency=currency,
            source_content_hash=event_row.content_hash,
            created_at=recorded_at,
        )
    )
    _append_batch_event(
        session,
        batch,
        kind="deposit_queued",
        idempotency_key=f"deposit:{event_row.event_id}",
        payload={
            "source_event_id": event_row.event_id,
            "amount": format(amount, "f"),
            "currency": currency,
            "scheduled_for": _iso(scheduled_for),
        },
        at=recorded_at,
    )
    return batch


def _deposit_reversal_entry_id(
    session: Session, event_row: VirtualOwnershipEventRecord
) -> str | None:
    linked_entry_id = event_row.linked_journal_entry_id
    if linked_entry_id is None:
        return None
    journal = session.get(JournalEntryRecord, ("simulated", linked_entry_id))
    if journal is None:
        return None
    if journal.reverses_entry_id is not None:
        return str(journal.reverses_entry_id)
    return _deposit_effective_reversals(session, [linked_entry_id]).get(linked_entry_id)


def upsert_policy(
    session: Session,
    payload: DepositInvestmentPolicyInputDTO,
    *,
    at: datetime,
) -> DepositInvestmentPolicyDTO:
    updated_at = _utc(at)
    _acquire_deposit_account_lock(session, payload.account_id)
    _validate_templates(session, payload)
    matching = [
        layer
        for layer in load_calendar_layers(session, calendar_ids=[payload.calendar_id])
        if layer.calendar_id == payload.calendar_id and layer.calendar_kind == "trading"
    ]
    if not matching:
        raise DepositInvestmentError("configured trading calendar is unavailable")
    policy_stmt = (
        select(DepositInvestmentPolicyRecord)
        .where(
            DepositInvestmentPolicyRecord.environment == payload.environment,
            DepositInvestmentPolicyRecord.account_id == payload.account_id,
        )
        .with_for_update()
    )
    row = session.scalar(policy_stmt)
    version = row.policy_version + 1 if row is not None else 1
    if row is None:
        row = DepositInvestmentPolicyRecord(
            environment=payload.environment,
            account_id=payload.account_id,
            consolidation_template_id=payload.consolidation_template_id,
            authorization_template_id=payload.authorization_template_id,
            calendar_id=payload.calendar_id,
            session_kind=payload.session_kind,
            cancellation_lead_seconds=payload.cancellation_lead_seconds,
            cancellation_enabled=payload.cancellation_enabled,
            enabled=payload.enabled,
            policy_version=version,
            updated_at=updated_at,
        )
        try:
            ensure_outer_transaction(session)
            with session.begin_nested():
                session.add(row)
                session.flush()
        except IntegrityError:
            # Concurrent first writes race on the composite primary key. Reload the
            # winner under a row lock and advance from its committed version.
            row = session.scalar(policy_stmt)
            if row is None:
                raise
            version = row.policy_version + 1
            row.consolidation_template_id = payload.consolidation_template_id
            row.authorization_template_id = payload.authorization_template_id
            row.calendar_id = payload.calendar_id
            row.session_kind = payload.session_kind
            row.cancellation_lead_seconds = payload.cancellation_lead_seconds
            row.cancellation_enabled = payload.cancellation_enabled
            row.enabled = payload.enabled
            row.policy_version = version
            row.updated_at = updated_at
    else:
        row.consolidation_template_id = payload.consolidation_template_id
        row.authorization_template_id = payload.authorization_template_id
        row.calendar_id = payload.calendar_id
        row.session_kind = payload.session_kind
        row.cancellation_lead_seconds = payload.cancellation_lead_seconds
        row.cancellation_enabled = payload.cancellation_enabled
        row.enabled = payload.enabled
        row.policy_version = version
        row.updated_at = updated_at
    session.flush()
    if payload.enabled:
        # Policy activation and its full historical-deposit backfill share the
        # account lock/transaction so concurrent ledger ingestion cannot fall
        # between the scan and enabling the policy. Stream rows to bound memory;
        # a fixed row limit would silently leave eligible recorded deposits out.
        prior_events = session.scalars(
            select(VirtualOwnershipEventRecord)
            .where(
                VirtualOwnershipEventRecord.environment == "simulated",
                VirtualOwnershipEventRecord.ledger_account_id == payload.account_id,
            )
            .order_by(
                VirtualOwnershipEventRecord.recorded_at,
                VirtualOwnershipEventRecord.event_id,
            )
            .execution_options(yield_per=500)
        )
        for event_row in prior_events:
            _event(session, event_row, reassessment_at=updated_at)
    session.flush()
    return _policy_to_dto(row)


def list_batches(
    session: Session,
    *,
    account_id: str | None = None,
    limit: int = 100,
) -> list[DepositInvestmentBatchDTO]:
    stmt = select(DepositInvestmentBatchRecord).order_by(
        DepositInvestmentBatchRecord.created_at.desc(),
        DepositInvestmentBatchRecord.batch_id,
    )
    if account_id is not None:
        stmt = stmt.where(DepositInvestmentBatchRecord.account_id == account_id)
    rows = session.scalars(stmt.limit(max(1, min(limit, 500)))).all()
    if not rows:
        return []

    membership_rows = session.execute(
        select(
            DepositInvestmentBatchDepositRecord.batch_id,
            DepositInvestmentBatchDepositRecord.source_event_id,
        )
        .where(
            DepositInvestmentBatchDepositRecord.environment == rows[0].environment,
            DepositInvestmentBatchDepositRecord.batch_id.in_(
                [row.batch_id for row in rows]
            ),
        )
        .order_by(
            DepositInvestmentBatchDepositRecord.batch_id,
            DepositInvestmentBatchDepositRecord.source_event_id,
        )
    ).all()
    event_ids_by_batch: dict[str, list[str]] = {}
    for batch_id, source_event_id in membership_rows:
        event_ids_by_batch.setdefault(batch_id, []).append(source_event_id)
    return [
        _batch_to_dto(session, row, event_ids=event_ids_by_batch.get(row.batch_id, []))
        for row in rows
    ]


def cancel_batch(
    session: Session,
    batch_id: str,
    *,
    cancelled_at: datetime,
) -> DepositInvestmentBatchCancelDTO:
    ensure_outer_transaction(session, immediate=True)
    row = session.scalar(
        select(DepositInvestmentBatchRecord)
        .where(DepositInvestmentBatchRecord.batch_id == batch_id)
        .with_for_update()
    )
    if row is None:
        raise DepositInvestmentNotFoundError("deposit investment batch not found")
    if row.status == "cancelled":
        return DepositInvestmentBatchCancelDTO(
            batch=_batch_to_dto(session, row), cancelled=False
        )
    awaiting_window = (
        row.status == "awaiting_reassessment" and row.scheduled_for is None
    )
    if row.status != "scheduled" and not awaiting_window:
        raise DepositInvestmentConflictError("batch is no longer cancellable")
    now = _utc(cancelled_at)
    snapshot = row.policy_snapshot
    cutoff = row.cancellation_cutoff
    if snapshot.get("cancellation_enabled") is not True:
        raise DepositInvestmentConflictError("batch cancellation is not enabled")
    if not awaiting_window and (cutoff is None or now >= _utc(cutoff)):
        raise DepositInvestmentConflictError("batch cancellation cutoff has passed")
    row.status = "cancelled"
    row.updated_at = now
    _append_batch_event(
        session,
        row,
        kind="cancelled",
        idempotency_key=f"cancel:{batch_id}",
        payload={"cancelled_at": _iso(now)},
        at=now,
    )
    session.flush()
    return DepositInvestmentBatchCancelDTO(
        batch=_batch_to_dto(session, row), cancelled=True
    )


def enqueue_recorded_deposit(
    session: Session,
    event_row: VirtualOwnershipEventRecord,
) -> None:
    """Queue a newly committed explicit deposit event inside its ledger transaction."""
    _event(session, event_row)


def get_batch_schedule(session: Session, batch_id: str) -> dict[str, object]:
    row = session.get(DepositInvestmentBatchRecord, batch_id)
    if row is None:
        return {"status": "missing", "scheduled_for": None}
    return {"status": row.status, "scheduled_for": _iso(row.scheduled_for)}


def _batch_deposits(
    session: Session, batch: DepositInvestmentBatchRecord
) -> list[DepositInvestmentBatchDepositRecord]:
    return list(
        session.scalars(
            select(DepositInvestmentBatchDepositRecord)
            .where(
                DepositInvestmentBatchDepositRecord.environment == "simulated",
                DepositInvestmentBatchDepositRecord.batch_id == batch.batch_id,
            )
            .order_by(DepositInvestmentBatchDepositRecord.source_event_id)
        ).all()
    )


def _consolidation_id(
    batch_id: str, *, scheduled_for: datetime, policy_version: int
) -> str:
    input_scope = (
        f"m11a-consolidation:{batch_id}:"
        f"{_utc(scheduled_for).isoformat()}:{policy_version}"
    )
    digest = hashlib.sha256(input_scope.encode()).hexdigest()[:32]
    return f"m11a-{digest}"


def _deposit_effective_reversals(
    session: Session, entry_ids: list[str]
) -> dict[str, str]:
    try:
        return effective_reversal_map(
            session,
            environment="simulated",
            entry_ids=entry_ids,
        )
    except JournalReversalChainError as exc:
        raise DepositInvestmentError(
            "deposit journal reversal chain is invalid"
        ) from exc


def eligible_batch_deposits(
    session: Session, batch: DepositInvestmentBatchRecord, *, at: datetime
) -> list[DepositInvestmentBatchDepositRecord]:
    deposits = _batch_deposits(session, batch)
    journal_entry_ids = sorted(
        {deposit.linked_journal_entry_id for deposit in deposits}
    )
    journals_by_entry_id: dict[str, JournalEntryRecord] = {}
    for offset in range(0, len(journal_entry_ids), REVERSAL_LOOKUP_BATCH_SIZE):
        entry_id_batch = journal_entry_ids[offset : offset + REVERSAL_LOOKUP_BATCH_SIZE]
        journals = session.scalars(
            select(JournalEntryRecord).where(
                JournalEntryRecord.environment == "simulated",
                JournalEntryRecord.entry_id.in_(entry_id_batch),
            )
        ).all()
        journals_by_entry_id.update({journal.entry_id: journal for journal in journals})

    journals_by_event_id: dict[str, JournalEntryRecord] = {}
    for deposit in deposits:
        journal = journals_by_entry_id.get(deposit.linked_journal_entry_id)
        if journal is None or journal.reverses_entry_id is not None:
            raise DepositInvestmentError("queued deposit journal is unavailable")
        journals_by_event_id[deposit.source_event_id] = journal

    reversals_by_entry_id = _deposit_effective_reversals(
        session, [journal.entry_id for journal in journals_by_event_id.values()]
    )
    eligible: list[DepositInvestmentBatchDepositRecord] = []
    for deposit in deposits:
        reversal = reversals_by_entry_id.get(deposit.linked_journal_entry_id)
        if reversal is not None:
            reversal_key_hash = hashlib.sha256(
                json.dumps(
                    [deposit.source_event_id, reversal],
                    separators=(",", ":"),
                ).encode()
            ).hexdigest()
            _append_batch_event(
                session,
                batch,
                kind="deposit_excluded",
                idempotency_key=f"deposit-reversed:{reversal_key_hash}",
                payload={
                    "source_event_id": deposit.source_event_id,
                    "linked_journal_entry_id": deposit.linked_journal_entry_id,
                    "reversal_entry_id": str(reversal),
                    "reason": "journal_reversed",
                },
                at=at,
            )
            continue
        eligible.append(deposit)
    return eligible


def _open_order_cash_reservations(
    session: Session, *, account_id: str, currency: str
) -> Decimal:
    try:
        return held_graph_cash_reservations(
            session,
            environment="simulated",
            account_id=account_id,
            currency=currency,
        )
    except OrderGraphConflictError as exc:
        raise DepositInvestmentError(str(exc)) from exc


def _latest_quote(
    session: Session, instrument_id: str, *, as_of: datetime
) -> tuple[str, datetime] | None:
    row = session.scalar(
        select(PriceBar)
        .where(
            PriceBar.instrument_id == instrument_id,
            PriceBar.granularity.in_(["minute_1", "minute_5", "hour_1", "daily"]),
            PriceBar.bar_timestamp_utc <= as_of,
            PriceBar.effective_at <= as_of,
            PriceBar.known_at <= as_of,
            (PriceBar.published_at.is_(None) | (PriceBar.published_at <= as_of)),
        )
        .order_by(
            PriceBar.bar_timestamp_utc.desc(),
            PriceBar.known_at.desc(),
            PriceBar.bar_id.desc(),
        )
        .limit(1)
    )
    if row is None:
        return None
    return row.close_str, _utc(row.bar_timestamp_utc)


def _session_for_batch(
    session: Session, batch: DepositInvestmentBatchRecord, at: datetime
) -> tuple[ResolvedDayDTO, CalendarLayerDTO]:
    layers = load_calendar_layers(session, calendar_ids=[batch.calendar_id])
    if batch.scheduled_for is None:
        raise DepositInvestmentError("scheduled batch has no exchange window")
    scheduled_for = _utc(batch.scheduled_for)
    scheduled_date = scheduled_for.date()
    session_kind = batch.policy_snapshot["session_kind"]
    for offset in (-1, 0, 1):
        trading_date = (scheduled_date + timedelta(days=offset)).isoformat()
        resolved = resolve_day(layers, batch.calendar_id, "trading", trading_date)
        match = next(
            (
                window
                for window in resolved.sessions
                if window.kind == session_kind
                and _utc(datetime.fromisoformat(window.open_utc.replace("Z", "+00:00")))
                == scheduled_for
            ),
            None,
        )
        if match is None:
            continue
        if resolved.winning_source_hash != batch.calendar_hash:
            raise _CalendarVersionChangedError(
                "scheduled exchange calendar version changed"
            )
        opening = _utc(datetime.fromisoformat(match.open_utc.replace("Z", "+00:00")))
        closing = _utc(datetime.fromisoformat(match.close_utc.replace("Z", "+00:00")))
        if _utc(at) < opening or _utc(at) > closing:
            raise DepositInvestmentError("scheduled run missed its exchange session")
        layer = next(
            (
                item
                for item in layers
                if item.content_hash == resolved.winning_source_hash
            ),
            None,
        )
        if layer is None:
            raise DepositInvestmentError("resolved calendar provenance is unavailable")
        return resolved, layer
    raise DepositInvestmentError("scheduled exchange session is no longer available")


def _reschedule_batch(
    session: Session,
    batch: DepositInvestmentBatchRecord,
    *,
    at: datetime,
    refusal_codes: list[str],
) -> dict[str, object]:
    snapshot = batch.policy_snapshot
    raw_lead = snapshot.get("cancellation_lead_seconds", 86_400)
    if not isinstance(raw_lead, int) or isinstance(raw_lead, bool):
        raise DepositInvestmentError("batch cancellation lead is malformed")
    lead = raw_lead
    try:
        layers = load_calendar_layers(session, calendar_ids=[batch.calendar_id])
        next_open, next_cutoff, calendar_hash = next_eligible_session(
            layers,
            calendar_id=batch.calendar_id,
            session_kind=cast(SessionKind, snapshot.get("session_kind", "regular")),
            recorded_at=at,
            cancellation_lead_seconds=lead,
            cancellation_enabled=snapshot.get("cancellation_enabled") is True,
        )
    except (CalendarError, ValueError):
        return _await_batch_reassessment(
            session,
            batch,
            at=at,
            refusal_codes=refusal_codes + ["calendar_coverage_unavailable"],
        )

    refusal_codes = sorted(set(refusal_codes))
    for _ in range(370):
        occupied = session.scalar(
            select(DepositInvestmentBatchRecord)
            .where(
                DepositInvestmentBatchRecord.environment == batch.environment,
                DepositInvestmentBatchRecord.account_id == batch.account_id,
                DepositInvestmentBatchRecord.currency == batch.currency,
                DepositInvestmentBatchRecord.batch_id != batch.batch_id,
                DepositInvestmentBatchRecord.scheduled_for == next_open,
                DepositInvestmentBatchRecord.status.in_(
                    ["scheduled", "awaiting_reassessment"]
                ),
            )
            .with_for_update()
        )
        if occupied is None:
            break
        refusal_codes = sorted(set(refusal_codes + ["window_already_reserved"]))
        if occupied.scheduled_for is None:
            raise DepositInvestmentError("reserved exchange window is unavailable")
        occupied_open = _utc(occupied.scheduled_for)
        try:
            next_open, next_cutoff, calendar_hash = next_eligible_session(
                layers,
                calendar_id=batch.calendar_id,
                session_kind=cast(SessionKind, snapshot.get("session_kind", "regular")),
                recorded_at=occupied_open + timedelta(microseconds=1),
                cancellation_lead_seconds=lead,
                cancellation_enabled=snapshot.get("cancellation_enabled") is True,
            )
        except (CalendarError, ValueError):
            return _await_batch_reassessment(
                session,
                batch,
                at=at,
                refusal_codes=refusal_codes + ["calendar_coverage_unavailable"],
            )
    else:
        return _await_batch_reassessment(
            session,
            batch,
            at=at,
            refusal_codes=refusal_codes + ["no_unreserved_exchange_window"],
        )

    event_payload: dict[str, object] = {
        "scheduled_for": _iso(next_open),
        "refusal_codes": sorted(set(refusal_codes)),
    }
    latest_event = session.scalar(
        select(DepositInvestmentBatchEventRecord)
        .where(
            DepositInvestmentBatchEventRecord.environment == "simulated",
            DepositInvestmentBatchEventRecord.batch_id == batch.batch_id,
        )
        .order_by(DepositInvestmentBatchEventRecord.seq.desc())
        .limit(1)
    )
    if (
        batch.status == "scheduled"
        and _iso(batch.scheduled_for) == _iso(next_open)
        and _iso(batch.cancellation_cutoff) == _iso(next_cutoff)
        and batch.calendar_hash == calendar_hash
        and batch.last_refusal_codes == refusal_codes
        and latest_event is not None
        and latest_event.event_kind == "reassessed"
        and latest_event.payload == event_payload
    ):
        return {"status": batch.status, "scheduled_for": _iso(next_open)}
    batch.status = "scheduled"
    batch.scheduled_for = next_open
    batch.cancellation_cutoff = next_cutoff
    batch.calendar_hash = calendar_hash
    batch.last_refusal_codes = refusal_codes
    batch.updated_at = _utc(at)
    idempotency_material = json.dumps(
        {
            "calendar_hash": calendar_hash,
            "policy_version": batch.policy_version,
            "previous_event_id": latest_event.event_id if latest_event else None,
            "refusal_codes": refusal_codes,
            "scheduled_for": _iso(next_open),
        },
        sort_keys=True,
        separators=(",", ":"),
    )
    _append_batch_event(
        session,
        batch,
        kind="reassessed",
        idempotency_key=f"reassessed:{hashlib.sha256(idempotency_material.encode()).hexdigest()[:24]}",
        payload=event_payload,
        at=at,
    )
    session.flush()
    return {"status": batch.status, "scheduled_for": _iso(next_open)}


def _await_batch_reassessment(
    session: Session,
    batch: DepositInvestmentBatchRecord,
    *,
    at: datetime,
    refusal_codes: list[str],
    details: dict[str, object] | None = None,
) -> dict[str, object]:
    sorted_codes = sorted(set(refusal_codes))
    event_payload: dict[str, object] = {"refusal_codes": sorted_codes}
    if details is not None:
        event_payload.update(details)
    latest_event = session.scalar(
        select(DepositInvestmentBatchEventRecord)
        .where(
            DepositInvestmentBatchEventRecord.environment == "simulated",
            DepositInvestmentBatchEventRecord.batch_id == batch.batch_id,
        )
        .order_by(DepositInvestmentBatchEventRecord.seq.desc())
        .limit(1)
    )
    if (
        batch.status == "awaiting_reassessment"
        and batch.scheduled_for is None
        and batch.cancellation_cutoff is None
        and batch.last_refusal_codes == sorted_codes
        and latest_event is not None
        and latest_event.event_kind == "reassessment_required"
        and latest_event.payload == event_payload
    ):
        return {"status": batch.status, "scheduled_for": None}
    event_hash = hashlib.sha256(
        json.dumps(
            {
                "payload": event_payload,
                "previous_event_id": latest_event.event_id if latest_event else None,
            },
            sort_keys=True,
            separators=(",", ":"),
        ).encode()
    ).hexdigest()[:24]
    batch.status = "awaiting_reassessment"
    batch.scheduled_for = None
    batch.cancellation_cutoff = None
    batch.last_refusal_codes = sorted_codes
    batch.updated_at = _utc(at)
    _append_batch_event(
        session,
        batch,
        kind="reassessment_required",
        idempotency_key=f"reassessment-required:{event_hash}",
        payload=event_payload,
        at=at,
    )
    session.flush()
    return {"status": batch.status, "scheduled_for": None}


def _due_batch_refusal_code(exc: Exception) -> str:
    if isinstance(exc, OrderGraphConflictError):
        return "order_graph_conflict"
    if isinstance(exc, (ConsolidationInputError, DepositInvestmentTemplateError)):
        return "pipeline_template_invalid"
    if isinstance(exc, ConsolidationError):
        return "consolidation_failed"
    if isinstance(exc, PlanAuthorizationError):
        return "authorization_failed"
    if isinstance(exc, ValidationError):
        return "pipeline_template_invalid"
    return "deposit_investment_invalid"


def build_order_requests(
    result: ConsolidationResultDTO,
    *,
    session: Session,
    account_id: str,
    batch_id: str,
    sleeve_decisions: dict[str, str],
    at: datetime,
) -> list[dict[str, object]]:
    requests: list[dict[str, object]] = []
    for order in result.selected.netted_orders:
        if order.side != "buy":
            raise DepositInvestmentError(
                "cash-only deposit plan unexpectedly contains a sell"
            )
        instrument = session.get(Instrument, order.instrument_id)
        if instrument is None:
            raise DepositInvestmentError(
                f"instrument is unavailable: {order.instrument_id}"
            )
        if not order.contributing_sleeves:
            raise DepositInvestmentError(
                "order has no matching configured sleeve decision"
            )
        contribution_total = Decimal("0")
        for contribution in order.contributing_sleeves:
            quantity = _parse_amount(contribution.quantity, field="sleeve contribution")
            if quantity <= Decimal("0"):
                raise DepositInvestmentError(
                    "netted order has a non-positive sleeve contribution"
                )
            contribution_total += quantity
            sleeve_id = contribution.sleeve_id
            decision_id = sleeve_decisions.get(sleeve_id)
            if decision_id is None or decision_id != contribution.decision_id:
                raise DepositInvestmentError(
                    "order has no matching configured sleeve decision"
                )
            requests.append(
                {
                    "client_order_id": f"{batch_id}-ord-{len(requests) + 1}",
                    "environment": "simulated",
                    "account_id": account_id,
                    "sleeve_id": sleeve_id,
                    "decision_id": decision_id,
                    "instrument_id": order.instrument_id,
                    "symbol": order.symbol,
                    "instrument_class": instrument.instrument_class,
                    "side": order.side,
                    "order_type": "limit",
                    "quantity": contribution.quantity,
                    "limit_price": order.reference_price,
                    "currency": order.currency,
                    "time_in_force": "day",
                    "expected_price": order.reference_price,
                    "max_slippage_bps": 50,
                    "depends_on": [],
                    "submitted_at": _iso(at),
                }
            )
        if contribution_total != _parse_amount(
            order.quantity, field="netted order quantity"
        ):
            raise DepositInvestmentError(
                "netted order sleeve contributions do not match its total quantity"
            )
    return requests


def process_due_batch(
    session: Session,
    batch_id: str,
    *,
    evaluated_at: datetime,
) -> dict[str, object]:
    """Reassess and create at most one authorized simulated graph for a due batch."""
    now = _utc(evaluated_at)
    ensure_outer_transaction(session, immediate=True)
    batch = session.scalar(
        select(DepositInvestmentBatchRecord)
        .where(DepositInvestmentBatchRecord.batch_id == batch_id)
        .with_for_update()
    )
    if batch is None:
        return {"status": "missing", "scheduled_for": None}
    if batch.status in {"cancelled", "graph_created", "no_op"}:
        return {"status": batch.status, "scheduled_for": _iso(batch.scheduled_for)}
    if batch.scheduled_for is None:
        if batch.status not in {"scheduled", "awaiting_reassessment"}:
            return {"status": batch.status, "scheduled_for": None}
        if batch.status == "awaiting_reassessment" and (
            _POLICY_REASSESSMENT_REFUSAL_CODES.intersection(batch.last_refusal_codes)
        ):
            return {"status": batch.status, "scheduled_for": None}
        refusal_codes = list(batch.last_refusal_codes)
        if batch.status == "scheduled":
            refusal_codes.append("scheduled_window_unavailable")
        return _reschedule_batch(
            session,
            batch,
            at=now,
            refusal_codes=refusal_codes,
        )
    if now < _utc(batch.scheduled_for):
        return {"status": batch.status, "scheduled_for": _iso(batch.scheduled_for)}

    graph_id = f"dig-{hashlib.sha256(batch.batch_id.encode()).hexdigest()[:32]}"
    existing_graph = session.get(OrderGraphRecord, graph_id)
    if existing_graph is not None:
        if (
            existing_graph.environment != "simulated"
            or existing_graph.account_id != batch.account_id
        ):
            raise DepositInvestmentError(
                "existing deposit order graph has a mismatched account scope"
            )
        authorization = session.get(
            PlanAuthorizationEvaluationRecord,
            existing_graph.plan_authorization_id,
        )
        if authorization is None:
            return _await_batch_reassessment(
                session,
                batch,
                at=now,
                refusal_codes=["existing_graph_authorization_unavailable"],
            )
        batch.status = "graph_created"
        batch.order_graph_id = graph_id
        batch.updated_at = now
        _append_batch_event(
            session,
            batch,
            kind="graph_created",
            idempotency_key=f"graph:{graph_id}",
            payload={
                "order_graph_id": graph_id,
                "consolidation_id": authorization.consolidation_id,
                "authorization_id": authorization.authorization_id,
            },
            at=now,
        )
        session.flush()
        return {"status": batch.status, "scheduled_for": _iso(batch.scheduled_for)}

    try:
        resolved_day, _winning_layer = _session_for_batch(session, batch, now)
    except _CalendarVersionChangedError:
        return _reschedule_batch(
            session,
            batch,
            at=now,
            refusal_codes=["calendar_version_changed"],
        )
    except CalendarError:
        return _reschedule_batch(
            session,
            batch,
            at=now,
            refusal_codes=["calendar_coverage_unavailable"],
        )
    except DepositInvestmentError:
        return _reschedule_batch(
            session,
            batch,
            at=now,
            refusal_codes=["window_missed"],
        )

    try:
        lock_account_cash_balances(
            session,
            environment="simulated",
            account_id=batch.account_id,
            currencies={batch.currency},
        )
    except OrderGraphConflictError:
        return _reschedule_batch(
            session,
            batch,
            at=now,
            refusal_codes=["fresh_cash_projection_unavailable"],
        )

    deposits = eligible_batch_deposits(session, batch, at=now)
    if not deposits:
        batch.status = "no_op"
        batch.last_refusal_codes = ["no_eligible_deposit_events"]
        batch.updated_at = now
        _append_batch_event(
            session,
            batch,
            kind="no_op",
            idempotency_key=f"no-op:{batch.batch_id}:no-eligible-deposits",
            payload={"reason": "no_eligible_deposit_events"},
            at=now,
        )
        session.flush()
        return {"status": batch.status, "scheduled_for": None}
    deposit_by_sleeve: dict[str, Decimal] = {}
    for deposit in deposits:
        amount = _parse_amount(deposit.amount_str, field="queued deposit")
        deposit_by_sleeve[deposit.sleeve_id] = (
            deposit_by_sleeve.get(deposit.sleeve_id, Decimal("0")) + amount
        )

    policy = session.get(DepositInvestmentPolicyRecord, ("simulated", batch.account_id))
    if policy is None or not policy.enabled:
        return _await_batch_reassessment(
            session, batch, at=now, refusal_codes=["policy_disabled"]
        )
    consolidation_template = session.get(
        IntentionConsolidationRunRecord,
        str(batch.policy_snapshot["consolidation_template_id"]),
    )
    authorization_template = session.get(
        PlanAuthorizationEvaluationRecord,
        str(batch.policy_snapshot["authorization_template_id"]),
    )
    if consolidation_template is None or authorization_template is None:
        return _await_batch_reassessment(
            session,
            batch,
            at=now,
            refusal_codes=["pipeline_template_unavailable"],
        )

    try:
        try:
            request_data = _json_object(
                cast(
                    object,
                    json.loads(json.dumps(consolidation_template.request_payload)),
                ),
                field="consolidation template",
            )
            auth_template_payload = _json_object(
                cast(
                    object,
                    json.loads(json.dumps(authorization_template.request_payload)),
                ),
                field="authorization template",
            )
        except DepositInvestmentError as exc:
            raise DepositInvestmentTemplateError(str(exc)) from exc
        request_data["consolidation_id"] = _consolidation_id(
            batch.batch_id,
            scheduled_for=batch.scheduled_for,
            policy_version=batch.policy_version,
        )
        request_data["evaluation_day"] = now.date().toordinal()
        request_data["persist"] = True
        raw_limits = request_data.get("limits")
        if not isinstance(raw_limits, dict):
            raise DepositInvestmentTemplateError(
                "consolidation template limits are malformed"
            )
        limits = cast(dict[str, object], raw_limits)
        limits["cash_only"] = True
        raw_sleeves = request_data.get("sleeves")
        if not isinstance(raw_sleeves, list):
            raise DepositInvestmentTemplateError(
                "consolidation template sleeves are malformed"
            )
        sleeve_decisions: dict[str, str] = {}
        sleeve_cash: list[tuple[dict[str, object], Decimal, Decimal, Decimal]] = []
        for sleeve_value in cast(list[object], raw_sleeves):
            try:
                sleeve_obj = _json_object(
                    sleeve_value, field="consolidation template sleeve"
                )
            except DepositInvestmentError as exc:
                raise DepositInvestmentTemplateError(str(exc)) from exc
            raw_sleeve_id = sleeve_obj.get("sleeve_id")
            if not isinstance(raw_sleeve_id, str) or not raw_sleeve_id:
                raise DepositInvestmentTemplateError(
                    "consolidation template sleeve_id must be a non-empty string"
                )
            sleeve_id = raw_sleeve_id
            if sleeve_obj.get("account_id") != batch.account_id:
                raise DepositInvestmentTemplateError(
                    "consolidation template spans another account"
                )
            if sleeve_obj.get("currency") != batch.currency:
                sleeve_obj["deposit_budget"] = "0"
                continue
            raw_decision_id = sleeve_obj.get("decision_id")
            if not isinstance(raw_decision_id, str) or not raw_decision_id:
                raise DepositInvestmentTemplateError(
                    "consolidation template decision_id must be a non-empty string"
                )
            sleeve_decisions[sleeve_id] = raw_decision_id
            cash_row = session.get(
                VirtualSleeveCashRecord,
                ("simulated", batch.account_id, sleeve_id, batch.currency),
            )
            balance = (
                _parse_amount(cash_row.balance_str, field="virtual cash")
                if cash_row
                else Decimal("0")
            )
            future_reserved = (
                _parse_amount(cash_row.reserved_str, field="future cash reserve")
                if cash_row
                else Decimal("0")
            )
            borrowed = (
                _parse_amount(cash_row.borrowed_str, field="borrowed cash")
                if cash_row
                else Decimal("0")
            )
            try:
                sleeve_buffer = _parse_amount(
                    sleeve_obj.get("reserved_cash", "0"), field="sleeve cash buffer"
                )
            except DepositInvestmentError as exc:
                raise DepositInvestmentTemplateError(str(exc)) from exc
            available = max(
                Decimal("0"), balance - future_reserved - borrowed - sleeve_buffer
            )
            positions = session.scalars(
                select(VirtualSleevePositionRecord).where(
                    VirtualSleevePositionRecord.environment == "simulated",
                    VirtualSleevePositionRecord.ledger_account_id == batch.account_id,
                    VirtualSleevePositionRecord.sleeve_id == sleeve_id,
                )
            ).all()
            sleeve_obj["positions"] = {
                item.instrument_id: item.quantity_str for item in positions
            }
            sleeve_cash.append(
                (
                    sleeve_obj,
                    available,
                    deposit_by_sleeve.get(sleeve_id, Decimal("0")),
                    sleeve_buffer,
                )
            )

        unmatched_sleeves = sorted(set(deposit_by_sleeve) - set(sleeve_decisions))
        if unmatched_sleeves:
            return _await_batch_reassessment(
                session,
                batch,
                at=now,
                refusal_codes=["deposit_sleeve_not_in_template"],
                details={"unmatched_sleeve_ids": unmatched_sleeves},
            )
        if not sleeve_cash:
            raise DepositInvestmentTemplateError(
                "no configured sleeves for queued deposits"
            )
        open_reserved = _open_order_cash_reservations(
            session, account_id=batch.account_id, currency=batch.currency
        )
        total_cash = sum((item[1] for item in sleeve_cash), Decimal("0"))
        reserve_to_allocate = min(open_reserved, total_cash)
        remaining_open = reserve_to_allocate
        for index, (sleeve_obj, available, deposit_budget, _buffer) in enumerate(
            sleeve_cash
        ):
            if index == len(sleeve_cash) - 1:
                share = remaining_open
            elif total_cash > Decimal("0"):
                share = min(
                    remaining_open, reserve_to_allocate * available / total_cash
                )
            else:
                share = Decimal("0")
            remaining_open -= share
            sleeve_obj["unreserved_cash"] = format(
                max(Decimal("0"), available - share), "f"
            )
            sleeve_obj["deposit_budget"] = format(deposit_budget, "f")

        template_quotes = request_data.get("quotes")
        if not isinstance(template_quotes, list):
            raise DepositInvestmentTemplateError(
                "consolidation template quotes are malformed"
            )
        raw_auth_policy = auth_template_payload.get("policy")
        if not isinstance(raw_auth_policy, dict):
            raise DepositInvestmentTemplateError(
                "authorization template policy is malformed"
            )
        auth_policy = AuthorizationPolicyDTO.model_validate(raw_auth_policy)
        fresh_quotes: dict[str, tuple[str, datetime]] = {}
        for quote_value in cast(list[object], template_quotes):
            try:
                quote_obj = _json_object(
                    quote_value, field="consolidation template quote"
                )
            except DepositInvestmentError as exc:
                raise DepositInvestmentTemplateError(str(exc)) from exc
            raw_instrument_id = quote_obj.get("instrument_id")
            if not isinstance(raw_instrument_id, str) or not raw_instrument_id:
                raise DepositInvestmentTemplateError(
                    "consolidation template quote instrument is missing"
                )
            instrument_id = raw_instrument_id
            quote = _latest_quote(session, instrument_id, as_of=now)
            if (
                quote is None
                or (now - quote[1]).total_seconds() > auth_policy.max_price_age_s
            ):
                raise DepositInvestmentError(
                    f"fresh local quote unavailable for {instrument_id}"
                )
            quote_obj["quote_price"] = quote[0]
            fresh_quotes[instrument_id] = quote

        consolidation_request = ConsolidationRequestDTO.model_validate(request_data)
        result = run_intention_consolidation(
            consolidation_request, session, commit=False, at=now
        )
        candidates = [result.selected, *result.rejected_candidates]
        deposit_candidate = next(
            (
                candidate
                for candidate in candidates
                if candidate.candidate_kind == "cash_only_deposit"
            ),
            None,
        )
        if deposit_candidate is None:
            raise DepositInvestmentTemplateError(
                "consolidation result omitted the cash-only deposit candidate"
            )
        if (
            result.selected_candidate == "do_nothing"
            and deposit_candidate.gross_order_count
        ):
            refusal_codes = sorted(
                {reason.code for reason in deposit_candidate.rejection_reasons}
            ) or ["cash_only_deposit_not_selected"]
            return _reschedule_batch(
                session, batch, at=now, refusal_codes=refusal_codes
            )
        if result.selected_candidate not in {"do_nothing", "cash_only_deposit"}:
            return _reschedule_batch(
                session,
                batch,
                at=now,
                refusal_codes=["non_deposit_consolidation_candidate_selected"],
            )
        order_requests = build_order_requests(
            result,
            session=session,
            account_id=batch.account_id,
            batch_id=batch.batch_id,
            sleeve_decisions=sleeve_decisions,
            at=now,
        )
        if len(order_requests) > auth_policy.max_order_count:
            return _await_batch_reassessment(
                session,
                batch,
                at=now,
                refusal_codes=["max_order_count_exceeded"],
                details={
                    "expanded_order_count": len(order_requests),
                    "max_order_count": auth_policy.max_order_count,
                },
            )
        raw_buckets = _json_object(
            auth_template_payload.get("balance_buckets"),
            field="authorization template balance buckets",
        )
        cash_row = session.get(
            CashBalanceProjectionRecord, ("simulated", batch.account_id, batch.currency)
        )
        settled_cash = (
            _parse_amount(cash_row.net_balance_str, field="settled account cash")
            if cash_row
            else Decimal("0")
        )
        if settled_cash < Decimal("0"):
            raise DepositInvestmentError("settled account cash is negative")
        fresh_margin_debt = _fresh_margin_debt(
            session, batch.account_id, batch.currency
        )
        durable_reserves = _fresh_durable_reserves(
            session, batch.account_id, batch.currency
        )
        original_cash_reserve = _parse_amount(
            raw_buckets.get("cash_reserve", "0"), field="account cash buffer"
        )
        future_reserve = sum(
            (
                _parse_amount(
                    item[0].get("reserved_cash", "0"), field="sleeve cash buffer"
                )
                for item in sleeve_cash
            ),
            Decimal("0"),
        )
        available_graph_cash = max(
            Decimal("0"),
            settled_cash
            - open_reserved
            - original_cash_reserve
            - future_reserve
            - durable_reserves
            - fresh_margin_debt,
        )
        auth_orders = [
            order.model_dump(mode="json") for order in result.selected.netted_orders
        ]
        quote_freshness = [
            PlanOrderQuoteFreshnessDTO(
                instrument_id=order.instrument_id,
                quote_price=fresh_quotes[order.instrument_id][0],
                quote_as_of=_iso(fresh_quotes[order.instrument_id][1]),
            )
            for order in result.selected.netted_orders
        ]
        fresh_safety_inputs = fresh_authorization_safety_inputs(
            auth_template_payload, result, as_of=now
        )
        auth_request_payload = dict(auth_template_payload)
        auth_request_payload.update(
            {
                "authorization_id": f"auth-m11a-{uuid4().hex}",
                "consolidation_id": result.consolidation_id,
                "plan_hash": result.plan_hash,
                "environment": "simulated",
                "account_id": batch.account_id,
                "evaluated_at": _iso(now),
                "orders": auth_orders,
                "selected_candidate_is_do_nothing": result.selected_candidate
                == "do_nothing",
                "approval_id": None,
                "balance_buckets": _fresh_authorization_balance_buckets(
                    raw_buckets,
                    settled_cash=settled_cash,
                    open_order_reserved=open_reserved,
                    cash_reserve=original_cash_reserve
                    + future_reserve
                    + durable_reserves,
                    margin_debt=fresh_margin_debt,
                    currency=batch.currency,
                ),
                "quote_freshness": [
                    item.model_dump(mode="json") for item in quote_freshness
                ],
                "exchange_session": {
                    "trading_date": resolved_day.date,
                    "session_kind": batch.policy_snapshot["session_kind"],
                    "day_entry": {
                        "status": resolved_day.status,
                        "sessions": [
                            item.model_dump(mode="json")
                            for item in resolved_day.sessions
                        ],
                        "reason": resolved_day.reason,
                    },
                },
                **fresh_safety_inputs,
            }
        )
        auth_request = AuthorizePlanRequestDTO.model_validate(auth_request_payload)
        approval_policy_hash = compute_policy_hash(auth_request.policy)
        approval_id = f"apr-m11a-{uuid4().hex}"
        issue_plan_approval(
            session,
            IssuePlanApprovalRequestDTO(
                approval_id=approval_id,
                plan_hash=result.plan_hash,
                policy_version=auth_request.policy.policy_version,
                policy_hash=approval_policy_hash,
                environment="simulated",
                account_id=batch.account_id,
                approved_by="maxfolio-deposit-scheduler",
                approval_kind="paper_auto",
                approved_at=_iso_required(now),
                expires_at=_iso_required(now + timedelta(seconds=60)),
            ),
        )
        auth_request = auth_request.model_copy(update={"approval_id": approval_id})
        verdict = authorize_plan(session, auth_request)
        if not verdict.authorized:
            return _reschedule_batch(
                session,
                batch,
                at=now,
                refusal_codes=verdict.refusal_codes or ["authorization_denied"],
            )
        if not order_requests:
            batch.status = "no_op"
            batch.last_refusal_codes = []
            batch.updated_at = now
            _append_batch_event(
                session,
                batch,
                kind="no_op",
                idempotency_key=f"no-op:{result.plan_hash}",
                payload={
                    "plan_hash": result.plan_hash,
                    "authorization_id": verdict.authorization_id,
                },
                at=now,
            )
            session.flush()
            return {"status": batch.status, "scheduled_for": None}
        latest_fence = (
            session.scalar(
                select(func.max(OrderGraphRecord.fencing_token)).where(
                    OrderGraphRecord.environment == "simulated",
                    OrderGraphRecord.account_id == batch.account_id,
                )
            )
            or 0
        )
        create_order_graph(
            session,
            OrderGraphCreateRequestDTO(
                graph_id=graph_id,
                plan_authorization_id=verdict.authorization_id,
                plan_version=1,
                fencing_token=int(latest_fence) + 1,
                requests=order_requests,
                available_cash={batch.currency: format(available_graph_cash, "f")},
                created_at=_iso_required(now),
            ),
            commit=False,
        )
        batch.status = "graph_created"
        batch.order_graph_id = graph_id
        batch.last_refusal_codes = []
        batch.updated_at = now
        _append_batch_event(
            session,
            batch,
            kind="graph_created",
            idempotency_key=f"graph:{graph_id}",
            payload={
                "order_graph_id": graph_id,
                "consolidation_id": result.consolidation_id,
                "authorization_id": verdict.authorization_id,
            },
            at=now,
        )
        session.flush()
        return {"status": batch.status, "scheduled_for": None}
    except (
        ConsolidationError,
        OrderGraphConflictError,
        PlanAuthorizationError,
        DepositInvestmentError,
        ValidationError,
    ) as exc:
        refusal_code = _due_batch_refusal_code(exc)
        if refusal_code in _POLICY_REASSESSMENT_REFUSAL_CODES:
            return _await_batch_reassessment(
                session,
                batch,
                at=now,
                refusal_codes=[refusal_code],
            )
        return _reschedule_batch(
            session,
            batch,
            at=now,
            refusal_codes=[refusal_code],
        )
