"""Local brokerage simulator orchestration service backed by Rust maxfolio_native and PostgreSQL (M06a)."""

from __future__ import annotations

import json
import uuid
from datetime import UTC, datetime
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    SimBrokerAccountRecord,
    SimCancelRequestRecord,
    SimEventRecord,
    SimFillRecord,
    SimOrderRecord,
)

SimEnvironment = Literal["simulated"]
SimOrderSide = Literal["buy", "sell"]
SimOrderType = Literal["market", "limit"]
SimTimeInForce = Literal["day", "gtc"]
SimFaultMode = Literal[
    "none",
    "drop_submit_response",
    "crash_after_accept",
    "delay_fill",
    "duplicate_fill",
    "drop_cancel_response",
]

_DEFAULT_COST_MODEL: dict[str, object] = {
    "model_version": "cost_v1",
    "half_spread_bps": 2,
    "impact_bps_per_pct_adv": 10,
    "fixed_fee": "0.50",
}


class SimulatorError(ValueError):
    """Base error for local brokerage simulator operations."""


class SimulatorConflictError(SimulatorError):
    """Raised on duplicate client_order_id, blind retry, or invalid state transitions."""


class SimulatorNotFoundError(SimulatorError):
    """Raised when a simulated account or order does not exist."""


def _parse_utc(raw: str) -> datetime:
    normalized = raw.strip()
    if normalized.endswith("Z"):
        normalized = normalized[:-1] + "+00:00"
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise SimulatorError(f"timestamp must include timezone: {raw}")
    return dt.astimezone(UTC)


def _format_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _utc_now_str() -> str:
    return _format_utc(datetime.now(UTC))


def _ensure_simulated_env(env: str) -> None:
    if env != "simulated":
        raise SimulatorError(
            f"local brokerage simulator only permits environment='simulated', got {env!r}"
        )


def _native_error(exc: ValueError) -> SimulatorError:
    msg = str(exc)
    if msg.startswith("[NOT_FOUND] "):
        return SimulatorNotFoundError(msg.removeprefix("[NOT_FOUND] "))
    if msg.startswith("[CONFLICT] "):
        return SimulatorConflictError(msg.removeprefix("[CONFLICT] "))
    if msg.startswith("[ENV_DENIED] "):
        return SimulatorError(msg.removeprefix("[ENV_DENIED] "))
    if msg.startswith("[INVALID] "):
        return SimulatorError(msg.removeprefix("[INVALID] "))
    return SimulatorError(msg)


def _parse_native_dict(
    raw: str, *, required_keys: tuple[str, ...] = ()
) -> dict[str, object]:
    try:
        parsed = cast(object, json.loads(raw))
    except ValueError as exc:
        raise SimulatorError(f"malformed simulator JSON response: {exc}") from exc
    if not isinstance(parsed, dict):
        raise SimulatorError("malformed simulator response: expected JSON object")
    data = cast(dict[str, object], parsed)
    for key in required_keys:
        if key not in data:
            raise SimulatorError(f"malformed simulator response: missing {key!r}")
    return data


def _safe_seq(checkpoint: dict[str, object], fallback: int) -> int:
    raw = checkpoint.get("sequence", fallback)
    if isinstance(raw, int) and not isinstance(raw, bool):
        return raw
    return fallback


def _lock_account(session: Session, account_id: str) -> SimBrokerAccountRecord:
    row = session.scalars(
        select(SimBrokerAccountRecord)
        .where(
            SimBrokerAccountRecord.environment == "simulated",
            SimBrokerAccountRecord.account_id == account_id,
        )
        .with_for_update()
    ).first()
    if row is None:
        raise SimulatorNotFoundError(f"simulated account not found: {account_id}")
    return row


def _fault_profile_json(fault_mode: SimFaultMode) -> str | None:
    if fault_mode == "none":
        return None
    if fault_mode in ("drop_submit_response", "crash_after_accept"):
        return json.dumps({"next_submit_fault": fault_mode})
    if fault_mode in ("delay_fill", "duplicate_fill"):
        return json.dumps({"next_fill_fault": fault_mode})
    if fault_mode == "drop_cancel_response":
        return json.dumps({"next_cancel_fault": fault_mode})
    return None


class SimAccountCreateDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    account_id: str = Field(min_length=1, max_length=128)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    initial_cash: str = Field(default="100000.00", min_length=1, max_length=64)
    seed: int = Field(default=42, ge=0)
    reset: bool = False


class SimAccountDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: SimEnvironment
    account_id: str
    currency: str
    cash_balance: str
    positions: dict[str, str]
    seed: int
    sequence_no: int
    updated_at: str


class SimOrderSubmitDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    account_id: str = Field(min_length=1, max_length=128)
    sleeve_id: str = Field(default="sleeve-default", min_length=1, max_length=128)
    decision_id: str = Field(default="dec-sim-manual", min_length=1, max_length=128)
    client_order_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    symbol: str = Field(min_length=1, max_length=32)
    side: SimOrderSide
    order_type: SimOrderType
    time_in_force: SimTimeInForce = "day"
    quantity: str = Field(min_length=1, max_length=64)
    limit_price: str | None = None
    expected_price: str = Field(min_length=1, max_length=64)
    quote_price: str | None = None
    adv_quantity: str = Field(default="100000", min_length=1, max_length=64)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    max_slippage_bps: int = Field(default=50, ge=0, le=10000)
    provider_template_id: str = Field(
        default="local_sim_v1", min_length=1, max_length=64
    )
    depends_on: list[str] = Field(default_factory=list)
    fault_mode: SimFaultMode = "none"
    submitted_at: str | None = None
    environment: str = "simulated"


class SimOrderDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    order_id: str
    environment: SimEnvironment
    account_id: str
    sleeve_id: str
    decision_id: str
    client_order_id: str
    instrument_id: str
    symbol: str
    side: SimOrderSide
    order_type: SimOrderType
    time_in_force: SimTimeInForce
    ordered_qty: str
    filled_qty: str
    remaining_qty: str
    limit_price: str | None
    status: str
    provider_template_id: str
    predicted_cost: dict[str, object]
    realized_cost: dict[str, object] | None
    depends_on: list[str]
    submission_unknown: bool
    updated_at: str


class SimFillInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    quantity: str = Field(min_length=1, max_length=64)
    price: str = Field(min_length=1, max_length=64)
    fee: str = Field(default="0.00", min_length=1, max_length=64)
    fill_id: str | None = None
    executed_at: str | None = None


class SimFillDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    fill_id: str
    order_id: str
    sequence_no: int
    quantity: str
    price: str
    fee: str
    currency: str
    executed_at: str
    idempotency_key: str
    applied: bool


class SimCancelInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    cancel_id: str | None = None
    canceled_at: str | None = None


class SimCancelDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    cancel_id: str
    order_id: str
    status: str
    confirmed_filled_qty: str
    canceled_remainder_qty: str
    resolved_at: str


class SimReconcileInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    account_id: str = Field(min_length=1, max_length=128)
    as_of: str | None = None


class SimReconcileResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    account_id: str
    environment: SimEnvironment
    reconciled_order_ids: list[str]
    cash_balance: str
    positions: dict[str, str]
    trade_count: int
    as_of: str


class SimEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str
    environment: SimEnvironment
    account_id: str
    order_id: str | None
    event_type: str
    sequence_no: int
    detail: dict[str, object]
    recorded_at: str


class SimDstRunRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    seed: int = Field(default=42, ge=0, le=2**53 - 1)
    order_count: int = Field(default=6, ge=1, le=50)
    max_fills_per_order: int = Field(default=3, ge=1, le=10)
    initial_cash: str = Field(default="100000.00", min_length=1, max_length=64)
    drop_submit_bps: int = Field(default=3500, ge=0, le=10000)
    drop_cancel_bps: int = Field(default=3000, ge=0, le=10000)
    duplicate_fill_bps: int = Field(default=4000, ge=0, le=10000)
    delay_fill_bps: int = Field(default=4000, ge=0, le=10000)
    crash_restart_bps: int = Field(default=3500, ge=0, le=10000)
    reorder_fills: bool = True
    include_approval_checks: bool = True


class SimDstStepDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    step: int
    at: str
    kind: str
    order_id: str | None
    detail: str


class SimDstReportDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    seed: int
    passed: bool
    orders_submitted: int
    fills_attempted: int
    fills_applied: int
    fills_deduplicated: int
    delayed_flushed: int
    submit_responses_dropped: int
    cancel_responses_dropped: int
    restarts_performed: int
    blind_retries_blocked: int
    approval_rejections: int
    baseline_cash: str
    faulty_cash: str
    baseline_positions: dict[str, str]
    faulty_positions: dict[str, str]
    baseline_filled_qty: dict[str, str]
    faulty_filled_qty: dict[str, str]
    baseline_trade_count: int
    faulty_trade_count: int
    fault_event_count: int
    steps: list[SimDstStepDTO]
    failure_reason: str | None


def _account_to_dto(row: SimBrokerAccountRecord) -> SimAccountDTO:
    raw_positions = row.checkpoint_json.get("positions", {})
    positions: dict[str, str] = {}
    if isinstance(raw_positions, dict):
        for k, v in cast(dict[str, object], raw_positions).items():
            positions[k] = str(v)
    return SimAccountDTO(
        environment="simulated",
        account_id=row.account_id,
        currency=row.currency,
        cash_balance=row.cash_balance,
        positions=positions,
        seed=int(row.seed),
        sequence_no=int(row.sequence_no),
        updated_at=_format_utc(row.updated_at),
    )


def _order_to_dto(row: SimOrderRecord) -> SimOrderDTO:
    return SimOrderDTO(
        order_id=row.order_id,
        environment="simulated",
        account_id=row.account_id,
        sleeve_id=row.sleeve_id,
        decision_id=row.decision_id,
        client_order_id=row.client_order_id,
        instrument_id=row.instrument_id,
        symbol=row.symbol,
        side=cast(SimOrderSide, row.side),
        order_type=cast(SimOrderType, row.order_type),
        time_in_force=cast(SimTimeInForce, row.time_in_force),
        ordered_qty=row.ordered_qty,
        filled_qty=row.filled_qty,
        remaining_qty=row.remaining_qty,
        limit_price=row.limit_price,
        status=row.status,
        provider_template_id=row.provider_template_id,
        predicted_cost=dict(row.predicted_cost_json),
        realized_cost=dict(row.realized_cost_json)
        if row.realized_cost_json is not None
        else None,
        depends_on=list(row.depends_on_json),
        submission_unknown=bool(row.submission_unknown),
        updated_at=_format_utc(row.updated_at),
    )


def _append_sim_event(
    session: Session,
    *,
    account_id: str,
    order_id: str | None,
    event_type: str,
    sequence_no: int,
    detail: dict[str, object],
    recorded_at: datetime,
) -> None:
    session.add(
        SimEventRecord(
            event_id=f"sim-ev-{uuid.uuid4().hex[:16]}",
            environment="simulated",
            account_id=account_id,
            order_id=order_id,
            event_type=event_type,
            sequence_no=sequence_no,
            detail_json=detail,
            recorded_at=recorded_at,
        )
    )


def list_provider_templates() -> list[dict[str, object]]:
    try:
        import maxfolio_native

        raw = maxfolio_native.sim_list_provider_templates_json()
        parsed = cast(object, json.loads(raw))
    except (ImportError, ValueError, RuntimeError) as exc:
        raise SimulatorError(f"failed to list provider templates: {exc}") from exc
    if not isinstance(parsed, list):
        raise SimulatorError("malformed provider templates response")
    return cast(list[dict[str, object]], parsed)


def ensure_sim_account(session: Session, dto: SimAccountCreateDTO) -> SimAccountDTO:
    try:
        import maxfolio_native
    except ImportError as exc:
        raise SimulatorError(f"simulator native extension unavailable: {exc}") from exc

    existing = session.get(SimBrokerAccountRecord, ("simulated", dto.account_id))
    if existing is not None and not dto.reset:
        return _account_to_dto(existing)
    if existing is not None and dto.reset:
        has_order = session.scalars(
            select(SimOrderRecord.order_id).where(
                SimOrderRecord.environment == "simulated",
                SimOrderRecord.account_id == dto.account_id,
            )
        ).first()
        if has_order is not None:
            raise SimulatorConflictError(
                f"cannot reset simulated account {dto.account_id!r} with existing order history; "
                "initialize a new account_id instead"
            )

    cfg = {
        "source_id": f"local-sim:{dto.account_id}",
        "account_id": dto.account_id,
        "environment": "simulated",
        "currency": dto.currency.upper(),
        "initial_cash": dto.initial_cash,
        "initial_positions": {},
        "seed": dto.seed,
        "cost_model": _DEFAULT_COST_MODEL,
        "fault_profile": {},
    }
    try:
        checkpoint_raw = maxfolio_native.sim_create_broker_json(json.dumps(cfg))
    except ValueError as exc:
        raise SimulatorError(str(exc)) from exc
    checkpoint = _parse_native_dict(checkpoint_raw)
    now = datetime.now(UTC)

    if existing is None:
        row = SimBrokerAccountRecord(
            environment="simulated",
            account_id=dto.account_id,
            currency=dto.currency.upper(),
            cash_balance=str(checkpoint.get("cash_balance", dto.initial_cash)),
            seed=dto.seed,
            checkpoint_json=checkpoint,
            sequence_no=0,
            updated_at=now,
        )
        try:
            with session.begin_nested():
                session.add(row)
                session.flush()
        except IntegrityError as exc:
            raced = session.get(SimBrokerAccountRecord, ("simulated", dto.account_id))
            if raced is not None and not dto.reset:
                return _account_to_dto(raced)
            raise SimulatorConflictError(
                f"simulated account conflict: {dto.account_id}"
            ) from exc
    else:
        existing.currency = dto.currency.upper()
        existing.cash_balance = str(checkpoint.get("cash_balance", dto.initial_cash))
        existing.seed = dto.seed
        existing.checkpoint_json = checkpoint
        existing.sequence_no = 0
        existing.updated_at = now
        row = existing

    _append_sim_event(
        session,
        account_id=dto.account_id,
        order_id=None,
        event_type="account_initialized",
        sequence_no=0,
        detail={"initial_cash": dto.initial_cash, "seed": dto.seed},
        recorded_at=now,
    )
    session.flush()
    return _account_to_dto(row)


def get_sim_account(session: Session, account_id: str) -> SimAccountDTO:
    row = session.get(SimBrokerAccountRecord, ("simulated", account_id))
    if row is None:
        raise SimulatorNotFoundError(f"simulated account not found: {account_id}")
    return _account_to_dto(row)


def submit_sim_order(session: Session, dto: SimOrderSubmitDTO) -> SimOrderDTO:
    try:
        import maxfolio_native
    except ImportError as exc:
        raise SimulatorError(f"simulator native extension unavailable: {exc}") from exc

    _ensure_simulated_env(dto.environment)
    account = _lock_account(session, dto.account_id)

    submitted_at = dto.submitted_at or _utc_now_str()
    quote_price = dto.quote_price if dto.quote_price is not None else dto.expected_price
    order_payload: dict[str, object] = {
        "client_order_id": dto.client_order_id,
        "environment": "simulated",
        "account_id": dto.account_id,
        "sleeve_id": dto.sleeve_id,
        "decision_id": dto.decision_id,
        "instrument_id": dto.instrument_id,
        "symbol": dto.symbol.upper(),
        "instrument_class": "etf",
        "side": dto.side,
        "order_type": dto.order_type,
        "quantity": dto.quantity,
        "limit_price": dto.limit_price,
        "currency": dto.currency.upper(),
        "time_in_force": dto.time_in_force,
        "expected_price": dto.expected_price,
        "max_slippage_bps": dto.max_slippage_bps,
        "depends_on": dto.depends_on,
        "submitted_at": submitted_at,
    }

    try:
        elig_raw = maxfolio_native.sim_check_order_eligibility_json(
            json.dumps(order_payload),
            dto.provider_template_id,
            "local_simulation",
            None,
        )
        elig = _parse_native_dict(elig_raw)
        if not elig.get("eligible", False):
            raise SimulatorError(f"order ineligible: {elig.get('reasons')}")

        res_raw = maxfolio_native.sim_submit_order_json(
            json.dumps(account.checkpoint_json),
            json.dumps(order_payload),
            quote_price,
            dto.adv_quantity,
            json.dumps(_DEFAULT_COST_MODEL),
            _fault_profile_json(dto.fault_mode),
        )
    except ValueError as exc:
        raise _native_error(exc) from exc

    res = _parse_native_dict(res_raw, required_keys=("checkpoint", "order"))
    checkpoint = cast(dict[str, object], res["checkpoint"])
    order_snap = cast(dict[str, object], res["order"])
    predicted_cost = cast(dict[str, object], res.get("predicted_cost") or {})
    fault_event = res.get("fault_event")

    now = _parse_utc(submitted_at)
    account.checkpoint_json = checkpoint
    account.cash_balance = str(checkpoint.get("cash_balance", account.cash_balance))
    # Guarantee a strictly monotonic fencing_token per simulated account even when
    # the native checkpoint sequence does not advance on order submission.
    next_seq = max(account.sequence_no + 1, _safe_seq(checkpoint, account.sequence_no))
    account.sequence_no = next_seq
    account.updated_at = now

    row = SimOrderRecord(
        order_id=str(order_snap["order_id"]),
        environment="simulated",
        account_id=dto.account_id,
        sleeve_id=dto.sleeve_id,
        decision_id=dto.decision_id,
        client_order_id=dto.client_order_id,
        instrument_id=dto.instrument_id,
        symbol=dto.symbol.upper(),
        side=dto.side,
        order_type=dto.order_type,
        time_in_force=dto.time_in_force,
        ordered_qty=str(order_snap["ordered_qty"]),
        filled_qty=str(order_snap["filled_qty"]),
        remaining_qty=str(order_snap["remaining_qty"]),
        limit_price=dto.limit_price,
        status=str(order_snap["status"]),
        provider_template_id=dto.provider_template_id,
        predicted_cost_json=predicted_cost,
        realized_cost_json=None,
        depends_on_json=list(dto.depends_on),
        lease_scope_key=f"sim:{dto.account_id}:{dto.client_order_id}",
        fencing_token=next_seq,
        submission_unknown=bool(order_snap.get("submission_unknown", False)),
        created_at=now,
        updated_at=now,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        raise SimulatorConflictError(
            f"duplicate client_order_id {dto.client_order_id!r} in environment 'simulated'"
        ) from exc
    _append_sim_event(
        session,
        account_id=dto.account_id,
        order_id=row.order_id,
        event_type="order_submitted",
        sequence_no=account.sequence_no,
        detail={
            "status": row.status,
            "client_order_id": row.client_order_id,
            "fault_injected": fault_event is not None,
        },
        recorded_at=now,
    )
    session.flush()
    return _order_to_dto(row)


def apply_sim_fill(session: Session, order_id: str, dto: SimFillInputDTO) -> SimFillDTO:
    try:
        import maxfolio_native
    except ImportError as exc:
        raise SimulatorError(f"simulator native extension unavailable: {exc}") from exc

    order = session.get(SimOrderRecord, order_id)
    if order is None:
        raise SimulatorNotFoundError(f"simulated order not found: {order_id}")
    account = _lock_account(session, order.account_id)

    executed_at = dto.executed_at or _utc_now_str()
    try:
        res_raw = maxfolio_native.sim_fill_order_json(
            json.dumps(account.checkpoint_json),
            order_id,
            dto.quantity,
            dto.price,
            dto.fee,
            executed_at,
            dto.fill_id,
        )
    except ValueError as exc:
        raise _native_error(exc) from exc

    res = _parse_native_dict(
        res_raw, required_keys=("checkpoint", "order", "fill", "applied")
    )
    checkpoint = cast(dict[str, object], res["checkpoint"])
    order_snap = cast(dict[str, object], res["order"])
    fill = cast(dict[str, object], res["fill"])
    applied = bool(res["applied"])
    realized_cost = res.get("realized_cost")
    now = _parse_utc(executed_at)

    account.checkpoint_json = checkpoint
    account.cash_balance = str(checkpoint.get("cash_balance", account.cash_balance))
    account.sequence_no = _safe_seq(checkpoint, account.sequence_no)
    account.updated_at = now

    order.filled_qty = str(order_snap["filled_qty"])
    order.remaining_qty = str(order_snap["remaining_qty"])
    order.status = str(order_snap["status"])
    order.submission_unknown = bool(order_snap.get("submission_unknown", False))
    if isinstance(realized_cost, dict):
        order.realized_cost_json = realized_cost
    order.updated_at = now

    raw_fill_seq = fill.get("sequence")
    if not isinstance(raw_fill_seq, int) or isinstance(raw_fill_seq, bool):
        raise SimulatorError(
            "malformed simulator response: fill.sequence must be an integer"
        )
    fill_seq = raw_fill_seq
    fill_id = str(fill["fill_id"])
    if applied and session.get(SimFillRecord, fill_id) is None:
        try:
            with session.begin_nested():
                session.add(
                    SimFillRecord(
                        fill_id=fill_id,
                        order_id=order_id,
                        environment="simulated",
                        sequence_no=fill_seq,
                        quantity=str(fill["quantity"]),
                        price=str(fill["price"]),
                        fee=str(fill["fee"]),
                        currency=str(fill["currency"]),
                        executed_at=now,
                        idempotency_key=str(fill["idempotency_key"]),
                        recorded_at=now,
                    )
                )
                session.flush()
        except IntegrityError as exc:
            raise SimulatorConflictError(
                f"conflicting fill_id or idempotency_key: {fill_id}"
            ) from exc
    _append_sim_event(
        session,
        account_id=order.account_id,
        order_id=order_id,
        event_type="fill_applied" if applied else "fill_deduplicated",
        sequence_no=fill_seq,
        detail={
            "fill_id": fill_id,
            "quantity": str(fill["quantity"]),
            "applied": applied,
        },
        recorded_at=now,
    )
    session.flush()
    return SimFillDTO(
        fill_id=fill_id,
        order_id=order_id,
        sequence_no=fill_seq,
        quantity=str(fill["quantity"]),
        price=str(fill["price"]),
        fee=str(fill["fee"]),
        currency=str(fill["currency"]),
        executed_at=_format_utc(now),
        idempotency_key=str(fill["idempotency_key"]),
        applied=applied,
    )


def cancel_sim_order_remainder(
    session: Session, order_id: str, dto: SimCancelInputDTO
) -> SimCancelDTO:
    try:
        import maxfolio_native
    except ImportError as exc:
        raise SimulatorError(f"simulator native extension unavailable: {exc}") from exc

    order = session.get(SimOrderRecord, order_id)
    if order is None:
        raise SimulatorNotFoundError(f"simulated order not found: {order_id}")
    account = _lock_account(session, order.account_id)

    cancel_id = dto.cancel_id or f"cxl-{uuid.uuid4().hex[:12]}"
    existing_cancel = session.get(SimCancelRequestRecord, cancel_id)
    if existing_cancel is not None:
        if existing_cancel.order_id != order_id:
            raise SimulatorConflictError(
                f"cancel_id {cancel_id!r} already used for order {existing_cancel.order_id!r}"
            )
        resolved = existing_cancel.resolved_at or existing_cancel.requested_at
        return SimCancelDTO(
            cancel_id=existing_cancel.cancel_id,
            order_id=existing_cancel.order_id,
            status=str(existing_cancel.detail_json.get("status", "canceled")),
            confirmed_filled_qty=existing_cancel.confirmed_filled_qty,
            canceled_remainder_qty=existing_cancel.canceled_remainder_qty,
            resolved_at=_format_utc(resolved),
        )

    canceled_at = dto.canceled_at or _utc_now_str()
    try:
        res_raw = maxfolio_native.sim_cancel_order_json(
            json.dumps(account.checkpoint_json),
            order_id,
            cancel_id,
            canceled_at,
        )
    except ValueError as exc:
        raise _native_error(exc) from exc

    res = _parse_native_dict(res_raw, required_keys=("checkpoint", "outcome", "order"))
    checkpoint = cast(dict[str, object], res["checkpoint"])
    outcome = cast(dict[str, object], res["outcome"])
    order_snap = cast(dict[str, object], res["order"])
    now = _parse_utc(canceled_at)

    account.checkpoint_json = checkpoint
    account.sequence_no = _safe_seq(checkpoint, account.sequence_no)
    account.updated_at = now

    order.status = str(order_snap["status"])
    order.filled_qty = str(order_snap["filled_qty"])
    order.remaining_qty = str(order_snap["remaining_qty"])
    order.updated_at = now

    try:
        with session.begin_nested():
            session.add(
                SimCancelRequestRecord(
                    cancel_id=cancel_id,
                    order_id=order_id,
                    environment="simulated",
                    status="confirmed",
                    confirmed_filled_qty=str(outcome["confirmed_filled_qty"]),
                    canceled_remainder_qty=str(outcome["canceled_remainder_qty"]),
                    detail_json=outcome,
                    requested_at=now,
                    resolved_at=now,
                )
            )
            session.flush()
    except IntegrityError as exc:
        raise SimulatorConflictError(f"cancel_id conflict: {cancel_id}") from exc
    _append_sim_event(
        session,
        account_id=order.account_id,
        order_id=order_id,
        event_type="order_canceled",
        sequence_no=account.sequence_no,
        detail={
            "cancel_id": cancel_id,
            "confirmed_filled_qty": str(outcome["confirmed_filled_qty"]),
            "canceled_remainder_qty": str(outcome["canceled_remainder_qty"]),
        },
        recorded_at=now,
    )
    session.flush()
    return SimCancelDTO(
        cancel_id=cancel_id,
        order_id=order_id,
        status=str(outcome["status"]),
        confirmed_filled_qty=str(outcome["confirmed_filled_qty"]),
        canceled_remainder_qty=str(outcome["canceled_remainder_qty"]),
        resolved_at=_format_utc(now),
    )


def reconcile_sim_after_interruption(
    session: Session, dto: SimReconcileInputDTO
) -> SimReconcileResultDTO:
    try:
        import maxfolio_native
    except ImportError as exc:
        raise SimulatorError(f"simulator native extension unavailable: {exc}") from exc

    account = _lock_account(session, dto.account_id)

    as_of = dto.as_of or _utc_now_str()
    try:
        res_raw = maxfolio_native.sim_reconcile_snapshot_json(
            json.dumps(account.checkpoint_json),
            as_of,
        )
    except ValueError as exc:
        raise _native_error(exc) from exc

    res = _parse_native_dict(res_raw, required_keys=("checkpoint", "snapshot"))
    checkpoint = cast(dict[str, object], res["checkpoint"])
    reconciled_ids = [
        str(x) for x in cast(list[object], res.get("reconciled_order_ids", []))
    ]
    snap = cast(dict[str, object], res["snapshot"])
    now = _parse_utc(as_of)

    account.checkpoint_json = checkpoint
    account.cash_balance = str(checkpoint.get("cash_balance", account.cash_balance))
    account.sequence_no = _safe_seq(checkpoint, account.sequence_no)
    account.updated_at = now

    for oid in reconciled_ids:
        order_row = session.get(SimOrderRecord, oid)
        if order_row is not None and order_row.account_id == dto.account_id:
            order_row.submission_unknown = False
            orders_map = checkpoint.get("orders", {})
            if isinstance(orders_map, dict) and oid in orders_map:
                ord_data = cast(dict[str, object], orders_map[oid])
                order_row.status = str(ord_data.get("status", order_row.status))
            order_row.updated_at = now

    raw_positions = checkpoint.get("positions", {})
    positions: dict[str, str] = {}
    if isinstance(raw_positions, dict):
        for k, v in cast(dict[str, object], raw_positions).items():
            positions[k] = str(v)

    trades = snap.get("trades", [])
    trade_count = len(cast(list[object], trades)) if isinstance(trades, list) else 0

    _append_sim_event(
        session,
        account_id=dto.account_id,
        order_id=None,
        event_type="reconciled_after_interruption",
        sequence_no=account.sequence_no,
        detail={
            "reconciled_order_ids": reconciled_ids,
            "cash_balance": account.cash_balance,
            "trade_count": trade_count,
        },
        recorded_at=now,
    )
    session.flush()
    return SimReconcileResultDTO(
        account_id=dto.account_id,
        environment="simulated",
        reconciled_order_ids=reconciled_ids,
        cash_balance=account.cash_balance,
        positions=positions,
        trade_count=trade_count,
        as_of=as_of,
    )


def list_sim_orders(
    session: Session, account_id: str | None = None
) -> list[SimOrderDTO]:
    stmt = select(SimOrderRecord).where(SimOrderRecord.environment == "simulated")
    if account_id is not None:
        stmt = stmt.where(SimOrderRecord.account_id == account_id)
    stmt = stmt.order_by(
        SimOrderRecord.created_at.desc(), SimOrderRecord.order_id.desc()
    )
    return [_order_to_dto(row) for row in session.scalars(stmt).all()]


def list_sim_events(
    session: Session, account_id: str | None = None, limit: int = 50
) -> list[SimEventDTO]:
    stmt = select(SimEventRecord).where(SimEventRecord.environment == "simulated")
    if account_id is not None:
        stmt = stmt.where(SimEventRecord.account_id == account_id)
    stmt = stmt.order_by(
        SimEventRecord.recorded_at.desc(),
        SimEventRecord.sequence_no.desc(),
        SimEventRecord.event_id.desc(),
    ).limit(max(1, min(limit, 500)))
    return [
        SimEventDTO(
            event_id=row.event_id,
            environment="simulated",
            account_id=row.account_id,
            order_id=row.order_id,
            event_type=row.event_type,
            sequence_no=int(row.sequence_no),
            detail=dict(row.detail_json),
            recorded_at=_format_utc(row.recorded_at),
        )
        for row in session.scalars(stmt).all()
    ]


def flush_sim_pending_fills(
    session: Session,
    account_id: str,
    *,
    reorder: bool = False,
    flushed_at: str | None = None,
) -> dict[str, object]:
    try:
        import maxfolio_native
    except ImportError as exc:
        raise SimulatorError(f"simulator native extension unavailable: {exc}") from exc

    account = _lock_account(session, account_id)
    try:
        res_raw = maxfolio_native.sim_flush_pending_fills_json(
            json.dumps(account.checkpoint_json),
            reorder,
        )
    except ValueError as exc:
        raise _native_error(exc) from exc

    res = _parse_native_dict(res_raw, required_keys=("checkpoint", "applied_count"))
    raw_checkpoint = res["checkpoint"]
    if not isinstance(raw_checkpoint, dict):
        raise SimulatorError(
            "malformed simulator response: checkpoint must be an object"
        )
    checkpoint = cast(dict[str, object], raw_checkpoint)
    applied_count = res["applied_count"]
    if not isinstance(applied_count, int) or isinstance(applied_count, bool):
        raise SimulatorError(
            "malformed simulator response: applied_count must be an integer"
        )
    now = _parse_utc(flushed_at or _utc_now_str())
    account.checkpoint_json = checkpoint
    raw_cash = checkpoint.get("cash_balance", account.cash_balance)
    if not isinstance(raw_cash, str):
        raise SimulatorError(
            "malformed simulator response: cash_balance must be a string"
        )
    account.cash_balance = raw_cash
    account.sequence_no = _safe_seq(checkpoint, account.sequence_no)
    account.updated_at = now

    orders_map = checkpoint.get("orders", {})
    if isinstance(orders_map, dict):
        for oid, raw_ord in cast(dict[str, object], orders_map).items():
            if not isinstance(raw_ord, dict):
                continue
            ord_data = cast(dict[str, object], raw_ord)
            order_row = session.get(SimOrderRecord, oid)
            if order_row is not None and order_row.account_id == account_id:
                order_row.filled_qty = str(
                    ord_data.get("filled_qty", order_row.filled_qty)
                )
                order_row.remaining_qty = str(
                    ord_data.get("remaining_qty", order_row.remaining_qty)
                )
                order_row.status = str(ord_data.get("status", order_row.status))
                order_row.submission_unknown = bool(
                    ord_data.get("submission_unknown", order_row.submission_unknown)
                )
                order_row.updated_at = now

    seen_fills = checkpoint.get("seen_fill_ids", {})
    if isinstance(seen_fills, dict):
        for fid, raw_fill in cast(dict[str, object], seen_fills).items():
            if not isinstance(raw_fill, dict):
                continue
            if session.get(SimFillRecord, fid) is not None:
                continue
            fill_data = cast(dict[str, object], raw_fill)
            raw_fill_order_id = fill_data.get("order_id")
            if not isinstance(raw_fill_order_id, str) or not raw_fill_order_id:
                raise SimulatorError(
                    "malformed simulator checkpoint: fill.order_id must be a non-empty string"
                )
            fill_order_id = raw_fill_order_id
            order_row = session.get(SimOrderRecord, fill_order_id)
            if order_row is None or order_row.account_id != account_id:
                continue
            raw_seq = fill_data.get("sequence")
            if not isinstance(raw_seq, int) or isinstance(raw_seq, bool):
                raise SimulatorError(
                    "malformed simulator checkpoint: fill.sequence must be an integer"
                )
            required_fill_fields: dict[str, str] = {}
            for key in ("quantity", "price", "fee", "currency", "idempotency_key"):
                val = fill_data.get(key)
                if not isinstance(val, str) or not val:
                    raise SimulatorError(
                        f"malformed simulator checkpoint: fill.{key} must be a non-empty string"
                    )
                required_fill_fields[key] = val
            executed_at = _parse_utc(
                str(fill_data.get("executed_at", _format_utc(now)))
            )
            try:
                with session.begin_nested():
                    session.add(
                        SimFillRecord(
                            fill_id=fid,
                            order_id=fill_order_id,
                            environment="simulated",
                            sequence_no=raw_seq,
                            quantity=required_fill_fields["quantity"],
                            price=required_fill_fields["price"],
                            fee=required_fill_fields["fee"],
                            currency=required_fill_fields["currency"],
                            executed_at=executed_at,
                            idempotency_key=required_fill_fields["idempotency_key"],
                            recorded_at=now,
                        )
                    )
                    session.flush()
            except IntegrityError as exc:
                raise SimulatorConflictError(
                    f"conflicting fill_id or idempotency_key: {fid}"
                ) from exc

    _append_sim_event(
        session,
        account_id=account_id,
        order_id=None,
        event_type="pending_fills_flushed",
        sequence_no=account.sequence_no,
        detail={"applied_count": applied_count, "reorder": reorder},
        recorded_at=now,
    )
    session.flush()
    return {
        "account_id": account_id,
        "applied_count": applied_count,
        "cash_balance": account.cash_balance,
    }


def run_sim_dst_scenario(dto: SimDstRunRequestDTO) -> SimDstReportDTO:
    try:
        import maxfolio_native
    except ImportError as exc:
        raise SimulatorError(f"simulator native extension unavailable: {exc}") from exc

    try:
        raw = maxfolio_native.sim_run_dst_json(json.dumps(dto.model_dump()))
    except ValueError as exc:
        raise _native_error(exc) from exc

    payload = _parse_native_dict(raw, required_keys=("seed", "passed", "steps"))
    try:
        return SimDstReportDTO.model_validate(payload)
    except ValidationError as exc:
        raise SimulatorError(f"malformed simulator DST report: {exc}") from exc
