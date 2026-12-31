"""Append-only virtual ownership event service and rebuildable sleeve projections (M03c)."""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    CashBalanceProjectionRecord,
    PositionProjectionRecord,
    VirtualOwnershipEventRecord,
    VirtualReservationRecord,
    VirtualRoundingResidualRecord,
    VirtualSleeveCashRecord,
    VirtualSleevePositionRecord,
    engine,
)
from .ledger import LedgerEnvironment, RoundingMode
from .projections import LotSelectionMethod
from .sql_transactions import ensure_outer_transaction

ResidualDistributionMode = Literal[
    "largest_remainder", "last_sleeve", "residual_bucket"
]


class VirtualOwnershipConflictError(ValueError):
    """Raised when an immutable virtual ownership event or idempotency key conflicts."""


class VirtualOwnershipNotFoundError(ValueError):
    """Raised when a referenced virtual ownership record does not exist."""


class VirtualAllocationPolicyDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    policy_version: str = Field(default="1", min_length=1, max_length=64)
    rounding_mode: RoundingMode = "half_even"
    money_scale: int = Field(default=2, ge=0, le=12)
    quantity_scale: int = Field(default=6, ge=0, le=12)
    residual_mode: ResidualDistributionMode = "largest_remainder"
    default_lot_method: LotSelectionMethod = "fifo"


class AppendVirtualOwnershipEventRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str = Field(min_length=1, max_length=128)
    environment: LedgerEnvironment
    idempotency_key: str = Field(min_length=1, max_length=128)
    sequence_no: int = Field(ge=0)
    effective_at: str
    recorded_at: str
    linked_journal_entry_id: str | None = Field(default=None, max_length=128)
    account_id: str = Field(min_length=1, max_length=128)
    currency: str = Field(min_length=3, max_length=3)
    payload: dict[str, object]
    policy: VirtualAllocationPolicyDTO = Field(
        default_factory=VirtualAllocationPolicyDTO
    )

    @field_validator("currency")
    @classmethod
    def _normalize_currency(cls, value: str) -> str:
        normalized = value.upper()
        if not normalized.isascii() or not normalized.isalpha():
            raise ValueError("currency must be 3 ASCII letters")
        return normalized


class VirtualOwnershipEventResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str
    environment: LedgerEnvironment
    idempotency_key: str
    sequence_no: int
    event_kind: str
    account_id: str
    currency: str
    effective_at: str
    recorded_at: str
    linked_journal_entry_id: str | None
    content_hash: str
    replay_hash: str


class VirtualSleeveCashResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    account_id: str
    sleeve_id: str
    currency: str
    balance: str
    reserved: str
    borrowed: str
    money_scale: int
    residual_mode: ResidualDistributionMode
    replay_hash: str
    policy_version: str


class VirtualSleevePositionResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    account_id: str
    sleeve_id: str
    instrument_id: str
    currency: str
    quantity: str
    quantity_scale: int
    cost_basis: str
    money_scale: int
    replay_hash: str
    policy_version: str


class VirtualReservationResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    reservation_id: str
    account_id: str
    sleeve_id: str
    currency: str
    amount: str
    money_scale: int
    is_active: bool
    replay_hash: str


class VirtualRoundingResidualResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    account_id: str
    currency: str
    amount: str
    money_scale: int
    replay_hash: str
    policy_version: str


class RebuildVirtualOwnershipRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    policy: VirtualAllocationPolicyDTO = Field(
        default_factory=VirtualAllocationPolicyDTO
    )


class RebuildVirtualOwnershipResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    policy_version: str
    residual_mode: ResidualDistributionMode
    event_count: int
    sleeve_cash_count: int
    sleeve_position_count: int
    reservation_count: int
    rounding_residual_count: int
    replay_hash: str


class ReconcileVirtualOwnershipResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: LedgerEnvironment
    reconciled: bool
    replay_hash: str
    checked_cash_accounts: int
    checked_positions: int


class _NativeVirtualModule(Protocol):
    def hash_virtual_event_json(self, event_json: str) -> str: ...
    def allocate_virtual_json(
        self,
        total_amount: str,
        currency: str,
        scale: int,
        weights_json: str,
        policy_json: str,
    ) -> str: ...
    def replay_virtual_ownership_json(
        self, events_json: str, policy_json: str
    ) -> str: ...
    def verify_virtual_reconciliation_json(
        self,
        replay_json: str,
        physical_cash_json: str,
        physical_positions_json: str,
        policy_json: str,
    ) -> bool: ...


def _native() -> _NativeVirtualModule:
    import maxfolio_native  # type: ignore[import-not-found]

    return cast(_NativeVirtualModule, maxfolio_native)


def _parse_rfc3339(raw: str) -> datetime:
    normalized = raw[:-1] + "+00:00" if raw.endswith("Z") else raw
    parsed = datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise ValueError("timestamp must include an explicit timezone offset")
    return parsed.astimezone(UTC)


def _empty_hash(
    environment: LedgerEnvironment, policy: VirtualAllocationPolicyDTO
) -> str:
    payload = json.dumps(
        {
            "environment": environment,
            "policy_version": policy.policy_version,
            "residual_mode": policy.residual_mode,
            "event_count": 0,
        },
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _event_dict_from_req(req: AppendVirtualOwnershipEventRequest) -> dict[str, object]:
    return {
        "event_id": req.event_id,
        "environment": req.environment,
        "sequence_no": req.sequence_no,
        "effective_at": req.effective_at,
        "recorded_at": req.recorded_at,
        "linked_journal_entry_id": req.linked_journal_entry_id,
        "account_id": req.account_id,
        "currency": req.currency.upper(),
        "payload": req.payload,
    }


def _policy_json(policy: VirtualAllocationPolicyDTO) -> str:
    return json.dumps(policy.model_dump(mode="json"))


def _replay_and_replace_projections(
    session: Session,
    environment: LedgerEnvironment,
    policy: VirtualAllocationPolicyDTO,
) -> RebuildVirtualOwnershipResponse:
    rows = (
        session.execute(
            select(VirtualOwnershipEventRecord)
            .where(VirtualOwnershipEventRecord.environment == environment)
            .order_by(
                VirtualOwnershipEventRecord.effective_at,
                VirtualOwnershipEventRecord.recorded_at,
                VirtualOwnershipEventRecord.sequence_no,
                VirtualOwnershipEventRecord.event_id,
            )
        )
        .scalars()
        .all()
    )

    session.execute(
        delete(VirtualSleeveCashRecord).where(
            VirtualSleeveCashRecord.environment == environment
        )
    )
    session.execute(
        delete(VirtualSleevePositionRecord).where(
            VirtualSleevePositionRecord.environment == environment
        )
    )
    session.execute(
        delete(VirtualReservationRecord).where(
            VirtualReservationRecord.environment == environment
        )
    )
    session.execute(
        delete(VirtualRoundingResidualRecord).where(
            VirtualRoundingResidualRecord.environment == environment
        )
    )

    if not rows:
        return RebuildVirtualOwnershipResponse(
            environment=environment,
            policy_version=policy.policy_version,
            residual_mode=policy.residual_mode,
            event_count=0,
            sleeve_cash_count=0,
            sleeve_position_count=0,
            reservation_count=0,
            rounding_residual_count=0,
            replay_hash=_empty_hash(environment, policy),
        )

    events_json = json.dumps([row.event_json for row in rows])
    raw = cast(
        dict[str, object],
        json.loads(
            _native().replay_virtual_ownership_json(events_json, _policy_json(policy))
        ),
    )
    replay_hash = str(raw["content_hash"])

    cash_rows = cast(list[dict[str, object]], raw["sleeve_cash"])
    pos_rows = cast(list[dict[str, object]], raw["sleeve_positions"])
    res_rows = cast(list[dict[str, object]], raw["reservations"])
    residual_rows = cast(list[dict[str, object]], raw["rounding_residuals"])

    for item in cash_rows:
        session.add(
            VirtualSleeveCashRecord(
                environment=environment,
                ledger_account_id=str(item["account_id"]),
                sleeve_id=str(item["sleeve_id"]),
                currency=str(item["currency"]),
                balance_str=str(item["balance"]),
                reserved_str=str(item["reserved"]),
                borrowed_str=str(item["borrowed"]),
                money_scale=int(cast(int, item["money_scale"])),
                residual_mode=policy.residual_mode,
                replay_hash=replay_hash,
                policy_version=policy.policy_version,
            )
        )

    for item in pos_rows:
        session.add(
            VirtualSleevePositionRecord(
                environment=environment,
                ledger_account_id=str(item["account_id"]),
                sleeve_id=str(item["sleeve_id"]),
                instrument_id=str(item["instrument_id"]),
                currency=str(item["currency"]),
                quantity_str=str(item["quantity"]),
                quantity_scale=int(cast(int, item["quantity_scale"])),
                cost_basis_str=str(item["cost_basis"]),
                money_scale=int(cast(int, item["money_scale"])),
                replay_hash=replay_hash,
                policy_version=policy.policy_version,
            )
        )

    for item in res_rows:
        session.add(
            VirtualReservationRecord(
                environment=environment,
                reservation_id=str(item["reservation_id"]),
                ledger_account_id=str(item["account_id"]),
                sleeve_id=str(item["sleeve_id"]),
                currency=str(item["currency"]),
                amount_str=str(item["amount"]),
                money_scale=int(cast(int, item["money_scale"])),
                is_active=bool(item["is_active"]),
                replay_hash=replay_hash,
            )
        )

    for item in residual_rows:
        session.add(
            VirtualRoundingResidualRecord(
                environment=environment,
                ledger_account_id=str(item["account_id"]),
                currency=str(item["currency"]),
                amount_str=str(item["amount"]),
                money_scale=int(cast(int, item["money_scale"])),
                replay_hash=replay_hash,
                policy_version=policy.policy_version,
            )
        )

    return RebuildVirtualOwnershipResponse(
        environment=environment,
        policy_version=policy.policy_version,
        residual_mode=policy.residual_mode,
        event_count=int(cast(int, raw["event_count"])),
        sleeve_cash_count=len(cash_rows),
        sleeve_position_count=len(pos_rows),
        reservation_count=len(res_rows),
        rounding_residual_count=len(residual_rows),
        replay_hash=replay_hash,
    )


_VIRTUAL_EVENT_KINDS: frozenset[str] = frozenset(
    {
        "external_cash_flow",
        "capital_transfer",
        "position_transfer",
        "netted_fill_allocation",
        "fee_allocation",
        "distribution_attribution",
        "interest_margin_attribution",
        "corporate_action_attribution",
        "reserve_funds",
        "release_reservation",
    }
)


def append_virtual_ownership_event(
    req: AppendVirtualOwnershipEventRequest,
    *,
    session: Session | None = None,
) -> VirtualOwnershipEventResponse:
    event_dict = _event_dict_from_req(req)
    event_kind = str(req.payload.get("kind", ""))
    if event_kind not in _VIRTUAL_EVENT_KINDS:
        raise ValueError(f"invalid payload.kind: {event_kind!r}")

    content_hash = _native().hash_virtual_event_json(json.dumps(event_dict))
    effective_dt = _parse_rfc3339(req.effective_at)
    recorded_dt = _parse_rfc3339(req.recorded_at)

    def _queue_if_enabled(db: Session, row: VirtualOwnershipEventRecord) -> None:
        # Deposit batching is part of the same transaction as the immutable source event.
        from .deposit_investments import enqueue_recorded_deposit

        enqueue_recorded_deposit(db, row)

    def _run(db: Session) -> VirtualOwnershipEventResponse:
        existing_by_id = db.get(
            VirtualOwnershipEventRecord, (req.environment, req.event_id)
        )
        if existing_by_id is not None:
            if (
                existing_by_id.content_hash != content_hash
                or existing_by_id.idempotency_key != req.idempotency_key
            ):
                raise VirtualOwnershipConflictError(
                    f"virtual ownership event {req.event_id} already exists with different content or idempotency_key"
                )
            rebuilt = _replay_and_replace_projections(db, req.environment, req.policy)
            _queue_if_enabled(db, existing_by_id)
            return VirtualOwnershipEventResponse(
                event_id=existing_by_id.event_id,
                environment=req.environment,
                idempotency_key=existing_by_id.idempotency_key,
                sequence_no=existing_by_id.sequence_no,
                event_kind=existing_by_id.event_kind,
                account_id=existing_by_id.ledger_account_id,
                currency=existing_by_id.currency,
                effective_at=req.effective_at,
                recorded_at=req.recorded_at,
                linked_journal_entry_id=existing_by_id.linked_journal_entry_id,
                content_hash=existing_by_id.content_hash,
                replay_hash=rebuilt.replay_hash,
            )

        existing_by_key = (
            db.execute(
                select(VirtualOwnershipEventRecord).where(
                    VirtualOwnershipEventRecord.environment == req.environment,
                    VirtualOwnershipEventRecord.idempotency_key == req.idempotency_key,
                )
            )
            .scalars()
            .first()
        )
        if existing_by_key is not None:
            if existing_by_key.content_hash != content_hash:
                raise VirtualOwnershipConflictError(
                    f"idempotency_key {req.idempotency_key} already used with different content"
                )
            rebuilt = _replay_and_replace_projections(db, req.environment, req.policy)
            _queue_if_enabled(db, existing_by_key)
            return VirtualOwnershipEventResponse(
                event_id=existing_by_key.event_id,
                environment=req.environment,
                idempotency_key=existing_by_key.idempotency_key,
                sequence_no=existing_by_key.sequence_no,
                event_kind=existing_by_key.event_kind,
                account_id=existing_by_key.ledger_account_id,
                currency=existing_by_key.currency,
                effective_at=req.effective_at,
                recorded_at=req.recorded_at,
                linked_journal_entry_id=existing_by_key.linked_journal_entry_id,
                content_hash=existing_by_key.content_hash,
                replay_hash=rebuilt.replay_hash,
            )

        record = VirtualOwnershipEventRecord(
            environment=req.environment,
            event_id=req.event_id,
            idempotency_key=req.idempotency_key,
            sequence_no=req.sequence_no,
            event_kind=event_kind,
            ledger_account_id=req.account_id,
            currency=req.currency.upper(),
            effective_at=effective_dt,
            recorded_at=recorded_dt,
            linked_journal_entry_id=req.linked_journal_entry_id,
            content_hash=content_hash,
            event_json=event_dict,
        )
        try:
            ensure_outer_transaction(db)
            with db.begin_nested():
                db.add(record)
                db.flush()
        except IntegrityError as exc:
            existing = db.get(
                VirtualOwnershipEventRecord, (req.environment, req.event_id)
            )
            if existing is None:
                existing = (
                    db.execute(
                        select(VirtualOwnershipEventRecord).where(
                            VirtualOwnershipEventRecord.environment == req.environment,
                            VirtualOwnershipEventRecord.idempotency_key
                            == req.idempotency_key,
                        )
                    )
                    .scalars()
                    .first()
                )
            if (
                existing is not None
                and existing.content_hash == content_hash
                and existing.idempotency_key == req.idempotency_key
            ):
                rebuilt = _replay_and_replace_projections(
                    db, req.environment, req.policy
                )
                _queue_if_enabled(db, existing)
                return VirtualOwnershipEventResponse(
                    event_id=existing.event_id,
                    environment=req.environment,
                    idempotency_key=existing.idempotency_key,
                    sequence_no=existing.sequence_no,
                    event_kind=existing.event_kind,
                    account_id=existing.ledger_account_id,
                    currency=existing.currency,
                    effective_at=req.effective_at,
                    recorded_at=req.recorded_at,
                    linked_journal_entry_id=existing.linked_journal_entry_id,
                    content_hash=existing.content_hash,
                    replay_hash=rebuilt.replay_hash,
                )
            raise VirtualOwnershipConflictError(
                f"virtual ownership event conflict for {req.event_id}"
            ) from exc

        rebuilt = _replay_and_replace_projections(db, req.environment, req.policy)
        _queue_if_enabled(db, record)
        return VirtualOwnershipEventResponse(
            event_id=record.event_id,
            environment=req.environment,
            idempotency_key=record.idempotency_key,
            sequence_no=record.sequence_no,
            event_kind=record.event_kind,
            account_id=record.ledger_account_id,
            currency=record.currency,
            effective_at=req.effective_at,
            recorded_at=req.recorded_at,
            linked_journal_entry_id=record.linked_journal_entry_id,
            content_hash=record.content_hash,
            replay_hash=rebuilt.replay_hash,
        )

    if session is not None:
        return _run(session)
    with Session(engine()) as db:
        with db.begin():
            return _run(db)


def rebuild_virtual_ownership_projections(
    environment: LedgerEnvironment,
    req: RebuildVirtualOwnershipRequest | None = None,
    *,
    session: Session | None = None,
) -> RebuildVirtualOwnershipResponse:
    policy = req.policy if req is not None else VirtualAllocationPolicyDTO()
    if session is not None:
        return _replay_and_replace_projections(session, environment, policy)
    with Session(engine()) as db:
        with db.begin():
            return _replay_and_replace_projections(db, environment, policy)


def list_virtual_sleeve_cash(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
    sleeve_id: str | None = None,
) -> list[VirtualSleeveCashResponse]:
    stmt = select(VirtualSleeveCashRecord).where(
        VirtualSleeveCashRecord.environment == environment
    )
    if ledger_account_id is not None:
        stmt = stmt.where(
            VirtualSleeveCashRecord.ledger_account_id == ledger_account_id
        )
    if sleeve_id is not None:
        stmt = stmt.where(VirtualSleeveCashRecord.sleeve_id == sleeve_id)
    stmt = stmt.order_by(
        VirtualSleeveCashRecord.ledger_account_id,
        VirtualSleeveCashRecord.sleeve_id,
        VirtualSleeveCashRecord.currency,
    )
    with Session(engine()) as db:
        rows = db.execute(stmt).scalars().all()
        return [
            VirtualSleeveCashResponse(
                environment=environment,
                account_id=r.ledger_account_id,
                sleeve_id=r.sleeve_id,
                currency=r.currency,
                balance=r.balance_str,
                reserved=r.reserved_str,
                borrowed=r.borrowed_str,
                money_scale=r.money_scale,
                residual_mode=cast(ResidualDistributionMode, r.residual_mode),
                replay_hash=r.replay_hash,
                policy_version=r.policy_version,
            )
            for r in rows
        ]


def list_virtual_sleeve_positions(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
    sleeve_id: str | None = None,
    instrument_id: str | None = None,
) -> list[VirtualSleevePositionResponse]:
    stmt = select(VirtualSleevePositionRecord).where(
        VirtualSleevePositionRecord.environment == environment
    )
    if ledger_account_id is not None:
        stmt = stmt.where(
            VirtualSleevePositionRecord.ledger_account_id == ledger_account_id
        )
    if sleeve_id is not None:
        stmt = stmt.where(VirtualSleevePositionRecord.sleeve_id == sleeve_id)
    if instrument_id is not None:
        stmt = stmt.where(VirtualSleevePositionRecord.instrument_id == instrument_id)
    stmt = stmt.order_by(
        VirtualSleevePositionRecord.ledger_account_id,
        VirtualSleevePositionRecord.sleeve_id,
        VirtualSleevePositionRecord.instrument_id,
    )
    with Session(engine()) as db:
        rows = db.execute(stmt).scalars().all()
        return [
            VirtualSleevePositionResponse(
                environment=environment,
                account_id=r.ledger_account_id,
                sleeve_id=r.sleeve_id,
                instrument_id=r.instrument_id,
                currency=r.currency,
                quantity=r.quantity_str,
                quantity_scale=r.quantity_scale,
                cost_basis=r.cost_basis_str,
                money_scale=r.money_scale,
                replay_hash=r.replay_hash,
                policy_version=r.policy_version,
            )
            for r in rows
        ]


def list_virtual_reservations(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
    sleeve_id: str | None = None,
) -> list[VirtualReservationResponse]:
    stmt = select(VirtualReservationRecord).where(
        VirtualReservationRecord.environment == environment
    )
    if ledger_account_id is not None:
        stmt = stmt.where(
            VirtualReservationRecord.ledger_account_id == ledger_account_id
        )
    if sleeve_id is not None:
        stmt = stmt.where(VirtualReservationRecord.sleeve_id == sleeve_id)
    stmt = stmt.order_by(VirtualReservationRecord.reservation_id)
    with Session(engine()) as db:
        rows = db.execute(stmt).scalars().all()
        return [
            VirtualReservationResponse(
                environment=environment,
                reservation_id=r.reservation_id,
                account_id=r.ledger_account_id,
                sleeve_id=r.sleeve_id,
                currency=r.currency,
                amount=r.amount_str,
                money_scale=r.money_scale,
                is_active=r.is_active,
                replay_hash=r.replay_hash,
            )
            for r in rows
        ]


def list_virtual_rounding_residuals(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
) -> list[VirtualRoundingResidualResponse]:
    stmt = select(VirtualRoundingResidualRecord).where(
        VirtualRoundingResidualRecord.environment == environment
    )
    if ledger_account_id is not None:
        stmt = stmt.where(
            VirtualRoundingResidualRecord.ledger_account_id == ledger_account_id
        )
    stmt = stmt.order_by(
        VirtualRoundingResidualRecord.ledger_account_id,
        VirtualRoundingResidualRecord.currency,
    )
    with Session(engine()) as db:
        rows = db.execute(stmt).scalars().all()
        return [
            VirtualRoundingResidualResponse(
                environment=environment,
                account_id=r.ledger_account_id,
                currency=r.currency,
                amount=r.amount_str,
                money_scale=r.money_scale,
                replay_hash=r.replay_hash,
                policy_version=r.policy_version,
            )
            for r in rows
        ]


def reconcile_virtual_ownership(
    environment: LedgerEnvironment,
    *,
    ledger_account_id: str | None = None,
    policy: VirtualAllocationPolicyDTO | None = None,
    session: Session | None = None,
) -> ReconcileVirtualOwnershipResponse:
    active_policy = policy if policy is not None else VirtualAllocationPolicyDTO()

    def _run(db: Session) -> ReconcileVirtualOwnershipResponse:
        events_stmt = (
            select(VirtualOwnershipEventRecord)
            .where(VirtualOwnershipEventRecord.environment == environment)
            .order_by(
                VirtualOwnershipEventRecord.effective_at,
                VirtualOwnershipEventRecord.recorded_at,
                VirtualOwnershipEventRecord.sequence_no,
                VirtualOwnershipEventRecord.event_id,
            )
        )
        if ledger_account_id is not None:
            events_stmt = events_stmt.where(
                VirtualOwnershipEventRecord.ledger_account_id == ledger_account_id
            )
        events_rows = db.execute(events_stmt).scalars().all()

        cash_stmt = select(CashBalanceProjectionRecord).where(
            CashBalanceProjectionRecord.environment == environment
        )
        pos_stmt = select(PositionProjectionRecord).where(
            PositionProjectionRecord.environment == environment
        )
        if ledger_account_id is not None:
            cash_stmt = cash_stmt.where(
                CashBalanceProjectionRecord.ledger_account_id == ledger_account_id
            )
            pos_stmt = pos_stmt.where(
                PositionProjectionRecord.ledger_account_id == ledger_account_id
            )

        phys_cash_rows = db.execute(cash_stmt).scalars().all()
        phys_pos_rows = db.execute(pos_stmt).scalars().all()

        phys_cash = [
            {
                "account_id": r.ledger_account_id,
                "currency": r.currency,
                "balance": r.net_balance_str,
                "money_scale": r.scale,
            }
            for r in phys_cash_rows
        ]
        phys_pos = [
            {
                "account_id": r.ledger_account_id,
                "instrument_id": r.instrument_id,
                "currency": r.currency,
                "quantity": r.quantity_str,
                "quantity_scale": r.quantity_scale,
                "cost_basis": r.cost_basis_str,
                "money_scale": r.money_scale,
            }
            for r in phys_pos_rows
        ]

        pol_json = _policy_json(active_policy)
        if not events_rows:
            empty_replay: dict[str, object] = {
                "environment": environment,
                "policy_version": active_policy.policy_version,
                "residual_mode": active_policy.residual_mode,
                "sleeve_cash": [],
                "sleeve_positions": [],
                "reservations": [],
                "rounding_residuals": [],
                "audit_trail": [],
                "event_count": 0,
                "content_hash": _empty_hash(environment, active_policy),
            }
            _native().verify_virtual_reconciliation_json(
                json.dumps(empty_replay),
                json.dumps(phys_cash),
                json.dumps(phys_pos),
                pol_json,
            )
            return ReconcileVirtualOwnershipResponse(
                environment=environment,
                reconciled=True,
                replay_hash=str(empty_replay["content_hash"]),
                checked_cash_accounts=len(phys_cash),
                checked_positions=len(phys_pos),
            )

        events_json = json.dumps([r.event_json for r in events_rows])
        replay_json = _native().replay_virtual_ownership_json(events_json, pol_json)
        replay_data = cast(dict[str, object], json.loads(replay_json))

        _native().verify_virtual_reconciliation_json(
            replay_json,
            json.dumps(phys_cash),
            json.dumps(phys_pos),
            pol_json,
        )
        return ReconcileVirtualOwnershipResponse(
            environment=environment,
            reconciled=True,
            replay_hash=str(replay_data["content_hash"]),
            checked_cash_accounts=len(phys_cash),
            checked_positions=len(phys_pos),
        )

    if session is not None:
        return _run(session)
    with Session(engine()) as db:
        return _run(db)
