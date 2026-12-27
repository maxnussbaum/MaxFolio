"""Append-only position event service and rebuildable position/lot/residual projections (M03b)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    PositionEventRecord,
    PositionProjectionRecord,
    ResidualCashBalanceRecord,
    TaxLotRecord,
    engine,
)
from .ledger import LedgerEnvironment, RoundingMode

LotSelectionMethod = Literal["fifo", "lifo", "hifo", "specific_id"]
LotStatus = Literal["open", "closed"]
LotHoldFlag = Literal["none", "unknown_basis", "discrepancy_hold"]
DistributionKind = Literal[
    "cash_dividend", "return_of_capital", "reinvested_distribution"
]


class ProjectionConflictError(ValueError):
    """Raised when an immutable position event or idempotency key conflicts."""


class ProjectionNotFoundError(ValueError):
    """Raised when a referenced position event or lot does not exist."""


class ReplayPolicyDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    policy_version: str = Field(default="1", min_length=1, max_length=64)
    rounding_mode: RoundingMode = "half_even"
    money_scale: int = Field(default=2, ge=0, le=12)
    quantity_scale: int = Field(default=6, ge=0, le=12)
    default_lot_method: LotSelectionMethod = "fifo"


class AppendPositionEventRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str = Field(min_length=1, max_length=128)
    environment: LedgerEnvironment
    idempotency_key: str = Field(min_length=1, max_length=128)
    sequence_no: int = Field(ge=0)
    effective_at: str
    settlement_at: str | None = None
    recorded_at: str
    linked_journal_entry_id: str | None = Field(default=None, max_length=128)
    account_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    currency: str = Field(min_length=3, max_length=3)
    payload: dict[str, object]
    policy: ReplayPolicyDTO = Field(default_factory=ReplayPolicyDTO)


class PositionEventResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str
    environment: LedgerEnvironment
    idempotency_key: str
    sequence_no: int
    event_kind: str
    account_id: str
    instrument_id: str
    currency: str
    effective_at: str
    settlement_at: str | None
    recorded_at: str
    linked_journal_entry_id: str | None
    content_hash: str
    replay_hash: str


class PositionProjectionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    account_id: str
    instrument_id: str
    currency: str
    quantity: str
    quantity_scale: int
    total_cost_basis: str
    money_scale: int
    has_unknown_basis: bool
    has_discrepancy_hold: bool
    open_lot_count: int
    closed_lot_count: int
    replay_hash: str
    policy_version: str


class TaxLotResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    lot_id: str
    account_id: str
    instrument_id: str
    currency: str
    source_event_id: str
    acquired_at: str
    quantity_open: str
    quantity_closed: str
    quantity_scale: int
    cost_basis_remaining: str
    cost_basis_closed: str
    money_scale: int
    status: LotStatus
    hold_flag: LotHoldFlag
    transferred_from_lot_id: str | None
    adjustment_chain: list[str]
    replay_hash: str


class ResidualCashResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    account_id: str
    currency: str
    balance: str
    money_scale: int
    replay_hash: str
    policy_version: str


class RebuildProjectionsRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    policy: ReplayPolicyDTO = Field(default_factory=ReplayPolicyDTO)


class RebuildProjectionsResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    policy_version: str
    event_count: int
    position_count: int
    lot_count: int
    residual_cash_count: int
    conservation_verified: bool
    replay_hash: str


class _NativePosition(BaseModel):
    model_config = ConfigDict(frozen=True)

    account_id: str
    instrument_id: str
    currency: str
    quantity: str
    quantity_scale: int
    total_cost_basis: str
    money_scale: int
    has_unknown_basis: bool
    has_discrepancy_hold: bool
    open_lot_count: int
    closed_lot_count: int


class _NativeLot(BaseModel):
    model_config = ConfigDict(frozen=True)

    lot_id: str
    account_id: str
    instrument_id: str
    currency: str
    source_event_id: str
    acquired_at: str
    quantity_open: str
    quantity_closed: str
    quantity_scale: int
    cost_basis_remaining: str
    cost_basis_closed: str
    money_scale: int
    status: str
    hold_flag: str
    transferred_from_lot_id: str | None = None
    adjustment_chain: list[str]


class _NativeResidualCash(BaseModel):
    model_config = ConfigDict(frozen=True)

    account_id: str
    currency: str
    balance: str
    money_scale: int


class _NativeReplayResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: str
    policy_version: str
    positions: list[_NativePosition]
    lots: list[_NativeLot]
    residual_cash: list[_NativeResidualCash]
    event_count: int
    content_hash: str


class _NativeProjectionsProtocol(Protocol):
    def hash_position_event_json(self, event_json: str) -> str: ...
    def replay_positions_json(self, events_json: str, policy_json: str) -> str: ...
    def verify_replay_conservation_json(self, result_json: str) -> bool: ...


def _parse_iso_utc(raw: str) -> datetime:
    normalized = raw.replace("Z", "+00:00") if raw.endswith("Z") else raw
    dt = datetime.fromisoformat(normalized)
    if dt.tzinfo is None:
        raise ValueError("timestamp must include an explicit timezone offset")
    return dt.astimezone(UTC)


def _format_iso_utc(dt: datetime) -> str:
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _acquire_env_lock(db: Session, environment: str, *, exclusive: bool) -> None:
    digest = hashlib.sha256(f"maxfolio:projections:{environment}".encode()).digest()
    lock_id = int.from_bytes(digest[:8], byteorder="big", signed=True)
    fn = "pg_advisory_xact_lock" if exclusive else "pg_advisory_xact_lock_shared"
    db.execute(text(f"SELECT {fn}(:lock_id)"), {"lock_id": lock_id})


def _native() -> _NativeProjectionsProtocol:
    import maxfolio_native

    return cast(_NativeProjectionsProtocol, maxfolio_native)


def _canonical_event_dict(req: AppendPositionEventRequest) -> dict[str, object]:
    return {
        "event_id": req.event_id,
        "environment": req.environment,
        "sequence_no": req.sequence_no,
        "effective_at": req.effective_at,
        "settlement_at": req.settlement_at,
        "recorded_at": req.recorded_at,
        "linked_journal_entry_id": req.linked_journal_entry_id,
        "account_id": req.account_id,
        "instrument_id": req.instrument_id,
        "currency": req.currency,
        "payload": req.payload,
    }


def _apply_replay_result(
    db: Session,
    environment: LedgerEnvironment,
    result: _NativeReplayResult,
) -> None:
    db.execute(
        delete(PositionProjectionRecord).where(
            PositionProjectionRecord.environment == environment
        )
    )
    db.execute(delete(TaxLotRecord).where(TaxLotRecord.environment == environment))
    db.execute(
        delete(ResidualCashBalanceRecord).where(
            ResidualCashBalanceRecord.environment == environment
        )
    )

    for p in result.positions:
        db.add(
            PositionProjectionRecord(
                environment=environment,
                ledger_account_id=p.account_id,
                instrument_id=p.instrument_id,
                currency=p.currency,
                quantity_str=p.quantity,
                quantity_scale=p.quantity_scale,
                cost_basis_str=p.total_cost_basis,
                money_scale=p.money_scale,
                has_unknown_basis=p.has_unknown_basis,
                has_discrepancy_hold=p.has_discrepancy_hold,
                open_lot_count=p.open_lot_count,
                closed_lot_count=p.closed_lot_count,
                replay_hash=result.content_hash,
                policy_version=result.policy_version,
            )
        )

    for lot in result.lots:
        db.add(
            TaxLotRecord(
                environment=environment,
                lot_id=lot.lot_id,
                ledger_account_id=lot.account_id,
                instrument_id=lot.instrument_id,
                currency=lot.currency,
                source_event_id=lot.source_event_id,
                acquired_at=_parse_iso_utc(lot.acquired_at),
                quantity_open_str=lot.quantity_open,
                quantity_closed_str=lot.quantity_closed,
                quantity_scale=lot.quantity_scale,
                cost_basis_remaining_str=lot.cost_basis_remaining,
                cost_basis_closed_str=lot.cost_basis_closed,
                money_scale=lot.money_scale,
                status=lot.status,
                hold_flag=lot.hold_flag,
                transferred_from_lot_id=lot.transferred_from_lot_id,
                adjustment_chain_json=list(lot.adjustment_chain),
                replay_hash=result.content_hash,
            )
        )

    for r in result.residual_cash:
        db.add(
            ResidualCashBalanceRecord(
                environment=environment,
                ledger_account_id=r.account_id,
                currency=r.currency,
                balance_str=r.balance,
                money_scale=r.money_scale,
                replay_hash=result.content_hash,
                policy_version=result.policy_version,
            )
        )


def _replay_from_db(
    db: Session,
    environment: LedgerEnvironment,
    policy: ReplayPolicyDTO,
) -> _NativeReplayResult:
    native = _native()
    rows = (
        db.execute(
            select(PositionEventRecord)
            .where(PositionEventRecord.environment == environment)
            .order_by(
                PositionEventRecord.effective_at,
                PositionEventRecord.recorded_at,
                PositionEventRecord.sequence_no,
                PositionEventRecord.event_id,
            )
        )
        .scalars()
        .all()
    )
    events_payload = [row.event_json for row in rows]
    result_json = native.replay_positions_json(
        json.dumps(events_payload),
        json.dumps(policy.model_dump()),
    )
    verified = native.verify_replay_conservation_json(result_json)
    if not verified:
        raise ValueError("projection conservation verification failed")
    return _NativeReplayResult.model_validate_json(result_json)


def _event_record_to_response(
    row: PositionEventRecord, replay_hash: str
) -> PositionEventResponse:
    return PositionEventResponse(
        event_id=row.event_id,
        environment=cast(LedgerEnvironment, row.environment),
        idempotency_key=row.idempotency_key,
        sequence_no=row.sequence_no,
        event_kind=row.event_kind,
        account_id=row.ledger_account_id,
        instrument_id=row.instrument_id,
        currency=row.currency,
        effective_at=_format_iso_utc(row.effective_at),
        settlement_at=(
            _format_iso_utc(row.settlement_at) if row.settlement_at else None
        ),
        recorded_at=_format_iso_utc(row.recorded_at),
        linked_journal_entry_id=row.linked_journal_entry_id,
        content_hash=row.content_hash,
        replay_hash=replay_hash,
    )


_ALLOWED_EVENT_KINDS: frozenset[str] = frozenset(
    {
        "buy_fill",
        "sell_fill",
        "split",
        "distribution",
        "transfer_out",
        "transfer_in",
        "set_lot_hold",
    }
)


def _current_replay_hash(
    db: Session,
    environment: LedgerEnvironment,
    policy: ReplayPolicyDTO,
) -> str:
    """Read the persisted replay_hash across up to three projection tables (constant-time).

    If populated tables disagree, falls back to a full replay to fail closed against drift.
    """
    hashes: set[str] = set()
    for model in (PositionProjectionRecord, TaxLotRecord, ResidualCashBalanceRecord):
        row = (
            db.execute(
                select(model.replay_hash)
                .where(model.environment == environment)
                .limit(1)
            )
            .scalars()
            .first()
        )
        if isinstance(row, str):
            hashes.add(row)
    if len(hashes) == 1:
        return next(iter(hashes))
    return _replay_from_db(db, environment, policy).content_hash


def append_position_event(
    req: AppendPositionEventRequest,
    *,
    session: Session | None = None,
) -> PositionEventResponse:
    """Append an immutable position event and rebuild projections for the environment.

    Uses full O(n) replay under an exclusive per-environment advisory lock so
    projections remain guaranteed identical to a cold rebuild (`Q200`). Incremental
    projection deltas can be introduced later behind the same contract.

    When `session` is supplied, the caller owns transaction commit/rollback.
    """
    native = _native()
    event_dict = _canonical_event_dict(req)
    raw_kind = req.payload.get("kind")
    if not isinstance(raw_kind, str) or not raw_kind.strip():
        raise ValueError("payload.kind is required")
    event_kind = raw_kind.strip()
    if event_kind not in _ALLOWED_EVENT_KINDS:
        raise ValueError(f"invalid event_kind: {event_kind!r}")

    content_hash = native.hash_position_event_json(json.dumps(event_dict))
    effective_dt = _parse_iso_utc(req.effective_at)
    settlement_dt = _parse_iso_utc(req.settlement_at) if req.settlement_at else None
    recorded_dt = _parse_iso_utc(req.recorded_at)

    def _run(db: Session) -> PositionEventResponse:
        _acquire_env_lock(db, req.environment, exclusive=True)
        existing_idem = (
            db.execute(
                select(PositionEventRecord).where(
                    PositionEventRecord.environment == req.environment,
                    PositionEventRecord.idempotency_key == req.idempotency_key,
                )
            )
            .scalars()
            .first()
        )
        if existing_idem is not None:
            if existing_idem.content_hash != content_hash:
                raise ProjectionConflictError(
                    "idempotency_key already exists with a different payload"
                )
            replay_hash = _current_replay_hash(db, req.environment, req.policy)
            return _event_record_to_response(existing_idem, replay_hash)

        record = PositionEventRecord(
            environment=req.environment,
            event_id=req.event_id,
            idempotency_key=req.idempotency_key,
            sequence_no=req.sequence_no,
            event_kind=event_kind,
            ledger_account_id=req.account_id,
            instrument_id=req.instrument_id,
            currency=req.currency,
            effective_at=effective_dt,
            settlement_at=settlement_dt,
            recorded_at=recorded_dt,
            linked_journal_entry_id=req.linked_journal_entry_id,
            content_hash=content_hash,
            event_json=event_dict,
        )
        try:
            with db.begin_nested():
                db.add(record)
                db.flush()
        except IntegrityError as exc:
            diag = getattr(getattr(exc, "orig", None), "diag", None)
            constraint = getattr(diag, "constraint_name", None)
            if constraint == "fk_position_events_journal_entry":
                raise ProjectionNotFoundError(
                    "referenced journal entry not found"
                ) from exc
            existing = (
                db.execute(
                    select(PositionEventRecord).where(
                        PositionEventRecord.environment == req.environment,
                        PositionEventRecord.idempotency_key == req.idempotency_key,
                    )
                )
                .scalars()
                .first()
            )
            if existing is not None and existing.content_hash == content_hash:
                replay_hash = _current_replay_hash(db, req.environment, req.policy)
                return _event_record_to_response(existing, replay_hash)
            raise ProjectionConflictError(
                "position event conflicts with an existing event_id or idempotency_key"
            ) from exc

        replay_result = _replay_from_db(db, req.environment, req.policy)
        _apply_replay_result(db, req.environment, replay_result)
        return _event_record_to_response(record, replay_result.content_hash)

    if session is not None:
        return _run(session)
    with Session(engine()) as db:
        response = _run(db)
        db.commit()
        return response


def rebuild_position_projections(
    environment: LedgerEnvironment,
    req: RebuildProjectionsRequest | None = None,
    *,
    session: Session | None = None,
) -> RebuildProjectionsResponse:
    """Rebuild all position, tax-lot, and residual-cash projections from `position_events`.

    When `session` is supplied, the caller owns transaction commit/rollback.
    """
    policy = req.policy if req is not None else ReplayPolicyDTO()

    def _run(db: Session) -> RebuildProjectionsResponse:
        _acquire_env_lock(db, environment, exclusive=True)
        result = _replay_from_db(db, environment, policy)
        _apply_replay_result(db, environment, result)
        return RebuildProjectionsResponse(
            environment=environment,
            policy_version=result.policy_version,
            event_count=result.event_count,
            position_count=len(result.positions),
            lot_count=len(result.lots),
            residual_cash_count=len(result.residual_cash),
            conservation_verified=True,
            replay_hash=result.content_hash,
        )

    if session is not None:
        return _run(session)
    with Session(engine()) as db:
        response = _run(db)
        db.commit()
        return response


def list_positions(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
    instrument_id: str | None = None,
    session: Session | None = None,
) -> list[PositionProjectionResponse]:
    def _run(db: Session) -> list[PositionProjectionResponse]:
        stmt = select(PositionProjectionRecord).where(
            PositionProjectionRecord.environment == environment
        )
        if ledger_account_id is not None:
            stmt = stmt.where(
                PositionProjectionRecord.ledger_account_id == ledger_account_id
            )
        if instrument_id is not None:
            stmt = stmt.where(PositionProjectionRecord.instrument_id == instrument_id)
        stmt = stmt.order_by(
            PositionProjectionRecord.ledger_account_id,
            PositionProjectionRecord.instrument_id,
        )
        rows = db.execute(stmt).scalars().all()
        return [
            PositionProjectionResponse(
                environment=cast(LedgerEnvironment, r.environment),
                account_id=r.ledger_account_id,
                instrument_id=r.instrument_id,
                currency=r.currency,
                quantity=r.quantity_str,
                quantity_scale=r.quantity_scale,
                total_cost_basis=r.cost_basis_str,
                money_scale=r.money_scale,
                has_unknown_basis=r.has_unknown_basis,
                has_discrepancy_hold=r.has_discrepancy_hold,
                open_lot_count=r.open_lot_count,
                closed_lot_count=r.closed_lot_count,
                replay_hash=r.replay_hash,
                policy_version=r.policy_version,
            )
            for r in rows
        ]

    if session is not None:
        return _run(session)
    with Session(engine()) as db:
        return _run(db)


def list_tax_lots(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
    instrument_id: str | None = None,
    status: LotStatus | None = None,
    session: Session | None = None,
) -> list[TaxLotResponse]:
    def _run(db: Session) -> list[TaxLotResponse]:
        stmt = select(TaxLotRecord).where(TaxLotRecord.environment == environment)
        if ledger_account_id is not None:
            stmt = stmt.where(TaxLotRecord.ledger_account_id == ledger_account_id)
        if instrument_id is not None:
            stmt = stmt.where(TaxLotRecord.instrument_id == instrument_id)
        if status is not None:
            stmt = stmt.where(TaxLotRecord.status == status)
        stmt = stmt.order_by(
            TaxLotRecord.ledger_account_id,
            TaxLotRecord.instrument_id,
            TaxLotRecord.acquired_at,
            TaxLotRecord.lot_id,
        )
        rows = db.execute(stmt).scalars().all()
        return [
            TaxLotResponse(
                environment=cast(LedgerEnvironment, r.environment),
                lot_id=r.lot_id,
                account_id=r.ledger_account_id,
                instrument_id=r.instrument_id,
                currency=r.currency,
                source_event_id=r.source_event_id,
                acquired_at=_format_iso_utc(r.acquired_at),
                quantity_open=r.quantity_open_str,
                quantity_closed=r.quantity_closed_str,
                quantity_scale=r.quantity_scale,
                cost_basis_remaining=r.cost_basis_remaining_str,
                cost_basis_closed=r.cost_basis_closed_str,
                money_scale=r.money_scale,
                status=cast(LotStatus, r.status),
                hold_flag=cast(LotHoldFlag, r.hold_flag),
                transferred_from_lot_id=r.transferred_from_lot_id,
                adjustment_chain=list(r.adjustment_chain_json),
                replay_hash=r.replay_hash,
            )
            for r in rows
        ]

    if session is not None:
        return _run(session)
    with Session(engine()) as db:
        return _run(db)


def list_residual_cash(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
    session: Session | None = None,
) -> list[ResidualCashResponse]:
    def _run(db: Session) -> list[ResidualCashResponse]:
        stmt = select(ResidualCashBalanceRecord).where(
            ResidualCashBalanceRecord.environment == environment
        )
        if ledger_account_id is not None:
            stmt = stmt.where(
                ResidualCashBalanceRecord.ledger_account_id == ledger_account_id
            )
        stmt = stmt.order_by(
            ResidualCashBalanceRecord.ledger_account_id,
            ResidualCashBalanceRecord.currency,
        )
        rows = db.execute(stmt).scalars().all()
        return [
            ResidualCashResponse(
                environment=cast(LedgerEnvironment, r.environment),
                account_id=r.ledger_account_id,
                currency=r.currency,
                balance=r.balance_str,
                money_scale=r.money_scale,
                replay_hash=r.replay_hash,
                policy_version=r.policy_version,
            )
            for r in rows
        ]

    if session is not None:
        return _run(session)
    with Session(engine()) as db:
        return _run(db)
