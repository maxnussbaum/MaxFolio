"""Execution leases, recovery fencing, reservations, and versioned workflow DTOs (M04a)."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Final, Literal, Self

from maxfolio_native import Timestamp
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import (
    EffectFence,
    EffectReceipt,
    ExecutionLease,
    ExecutionLeaseEvent,
    ExecutionReservation,
)
from maxfolio.observations import canonical_fingerprint
from maxfolio.outcomes import (
    CommitEffectInputDTO,
    EffectAttemptDTO,
    EffectReceiptDTO,
    ExecutionEnvironment,
    FenceClaimDTO,
    IdempotencyConflictError,
    OutboxConflictError,
    OutboxEntryDTO,
    OutboxMessageDTO,
    StaleFenceError,
    acquire_fence,
    commit_effect_with_outbox,
    constraint_name,
    record_rejection_audit,
)

ExecutionState = Literal[
    "leased",
    "submitted_unknown",
    "reconciling",
    "completed",
    "released",
]
ReservationStatus = Literal["held", "consumed", "released"]
LeaseEventType = Literal[
    "lease_acquired",
    "lease_renewed",
    "lease_recovered",
    "submission_unknown",
    "lease_reconciled",
    "lease_completed",
    "lease_released",
    "write_rejected",
]


class LeaseError(ValueError):
    """Base error for execution lease ownership and reservation operations."""


class LeaseHeldError(LeaseError):
    """Raised when an active unexpired lease is held by another owner or plan."""


class LeaseExpiredError(LeaseError):
    """Raised when an operation requires an unexpired lease that has already expired."""


class StalePlanError(LeaseError):
    """Raised when a caller presents a superseded owner, plan_id, or fencing_token."""


class UnknownSubmissionBlockedError(LeaseError):
    """Raised when blind retry/takeover is attempted while state is submitted_unknown."""


class ReservationConflictError(LeaseError):
    """Raised on reservation uniqueness conflicts or invalid state transitions."""


LEASE_EXPIRED_ERROR_TYPE: Final[str] = LeaseExpiredError.__name__
UNKNOWN_SUBMISSION_ERROR_TYPE: Final[str] = UnknownSubmissionBlockedError.__name__


def _require_nonempty(value: str, field_name: str, *, max_len: int) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must be non-empty")
    if len(stripped) > max_len:
        raise ValueError(f"{field_name} exceeds max length {max_len}")
    return stripped


def _canonical_ts(raw: str) -> str:
    return Timestamp(raw).to_rfc3339()


def _parse_utc(raw: str) -> datetime:
    canonical = _canonical_ts(raw)
    return datetime.fromisoformat(canonical.replace("Z", "+00:00")).astimezone(UTC)


def _format_utc(value: datetime) -> str:
    utc = (
        value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
    )
    return Timestamp(utc.isoformat().replace("+00:00", "Z")).to_rfc3339()


def _validate_positive_decimal(raw: str) -> str:
    stripped = raw.strip()
    if not stripped or len(stripped) > 64:
        raise ValueError("amount_str must be non-empty and <= 64 characters")
    try:
        dec = Decimal(stripped)
    except InvalidOperation as exc:
        raise ValueError(f"invalid decimal amount_str: {raw!r}") from exc
    if not dec.is_finite() or dec <= 0:
        raise ValueError(f"amount_str must be finite and > 0: {raw!r}")
    return stripped


class ReservationSpecDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    reservation_id: str
    reservation_key: str
    resource_kind: str
    resource_key: str
    amount_str: str

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "reservation_id",
            _require_nonempty(self.reservation_id, "reservation_id", max_len=128),
        )
        object.__setattr__(
            self,
            "reservation_key",
            _require_nonempty(self.reservation_key, "reservation_key", max_len=128),
        )
        object.__setattr__(
            self,
            "resource_kind",
            _require_nonempty(self.resource_kind, "resource_kind", max_len=64),
        )
        object.__setattr__(
            self,
            "resource_key",
            _require_nonempty(self.resource_key, "resource_key", max_len=128),
        )
        object.__setattr__(
            self, "amount_str", _validate_positive_decimal(self.amount_str)
        )
        return self


class ReservationRecordDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    reservation_id: str
    environment: ExecutionEnvironment
    reservation_key: str
    scope_key: str
    plan_id: str
    fencing_token: int
    resource_kind: str
    resource_key: str
    amount_str: str
    status: ReservationStatus
    receipt_id: str | None
    created_at: str
    updated_at: str


class LeaseAcquireInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    scope_key: str
    owner_id: str
    plan_id: str
    now: str
    ttl_seconds: int
    event_id: str
    reservations: tuple[ReservationSpecDTO, ...] = ()

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "scope_key",
            _require_nonempty(self.scope_key, "scope_key", max_len=128),
        )
        object.__setattr__(
            self,
            "owner_id",
            _require_nonempty(self.owner_id, "owner_id", max_len=128),
        )
        object.__setattr__(
            self,
            "plan_id",
            _require_nonempty(self.plan_id, "plan_id", max_len=128),
        )
        object.__setattr__(self, "now", _canonical_ts(self.now))
        if self.ttl_seconds < 1:
            raise ValueError("ttl_seconds must be >= 1")
        object.__setattr__(
            self,
            "event_id",
            _require_nonempty(self.event_id, "event_id", max_len=128),
        )
        seen_ids: set[str] = set()
        seen_keys: set[str] = set()
        for spec in self.reservations:
            if spec.reservation_id in seen_ids:
                raise ValueError(f"duplicate reservation_id: {spec.reservation_id!r}")
            if spec.reservation_key in seen_keys:
                raise ValueError(f"duplicate reservation_key: {spec.reservation_key!r}")
            seen_ids.add(spec.reservation_id)
            seen_keys.add(spec.reservation_key)
        return self


class LeaseRenewInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    scope_key: str
    owner_id: str
    plan_id: str
    fencing_token: int
    now: str
    ttl_seconds: int
    event_id: str

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "scope_key",
            _require_nonempty(self.scope_key, "scope_key", max_len=128),
        )
        object.__setattr__(
            self,
            "owner_id",
            _require_nonempty(self.owner_id, "owner_id", max_len=128),
        )
        object.__setattr__(
            self,
            "plan_id",
            _require_nonempty(self.plan_id, "plan_id", max_len=128),
        )
        if self.fencing_token < 1:
            raise ValueError("fencing_token must be >= 1")
        object.__setattr__(self, "now", _canonical_ts(self.now))
        if self.ttl_seconds < 1:
            raise ValueError("ttl_seconds must be >= 1")
        object.__setattr__(
            self,
            "event_id",
            _require_nonempty(self.event_id, "event_id", max_len=128),
        )
        return self


class MarkUnknownInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    scope_key: str
    owner_id: str
    plan_id: str
    fencing_token: int
    now: str
    reason: str
    event_id: str

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "scope_key",
            _require_nonempty(self.scope_key, "scope_key", max_len=128),
        )
        object.__setattr__(
            self,
            "owner_id",
            _require_nonempty(self.owner_id, "owner_id", max_len=128),
        )
        object.__setattr__(
            self,
            "plan_id",
            _require_nonempty(self.plan_id, "plan_id", max_len=128),
        )
        if self.fencing_token < 1:
            raise ValueError("fencing_token must be >= 1")
        object.__setattr__(self, "now", _canonical_ts(self.now))
        object.__setattr__(
            self,
            "reason",
            _require_nonempty(self.reason, "reason", max_len=256),
        )
        object.__setattr__(
            self,
            "event_id",
            _require_nonempty(self.event_id, "event_id", max_len=128),
        )
        return self


class ReconcileInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    scope_key: str
    reconciler_id: str
    now: str
    outcome_note: str
    event_id: str

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "scope_key",
            _require_nonempty(self.scope_key, "scope_key", max_len=128),
        )
        object.__setattr__(
            self,
            "reconciler_id",
            _require_nonempty(self.reconciler_id, "reconciler_id", max_len=128),
        )
        object.__setattr__(self, "now", _canonical_ts(self.now))
        object.__setattr__(
            self,
            "outcome_note",
            _require_nonempty(self.outcome_note, "outcome_note", max_len=256),
        )
        object.__setattr__(
            self,
            "event_id",
            _require_nonempty(self.event_id, "event_id", max_len=128),
        )
        return self


class LeaseRecordDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    scope_key: str
    fencing_token: int
    owner_id: str
    plan_id: str
    execution_state: ExecutionState
    lease_acquired_at: str
    lease_expires_at: str
    heartbeat_at: str
    updated_at: str
    reservations: tuple[ReservationRecordDTO, ...] = ()


class RecoverCommitInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    receipt_id: str
    attempt_id: str
    environment: ExecutionEnvironment
    idempotency_key: str
    scope_key: str
    fencing_token: int
    worker_id: str
    plan_id: str
    effect_type: str
    outcome_payload: dict[str, object]
    now: str
    event_id: str
    outbox_messages: tuple[OutboxMessageDTO, ...] = ()
    reservation_keys: tuple[str, ...] = ()

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "receipt_id",
            _require_nonempty(self.receipt_id, "receipt_id", max_len=128),
        )
        object.__setattr__(
            self,
            "attempt_id",
            _require_nonempty(self.attempt_id, "attempt_id", max_len=128),
        )
        object.__setattr__(
            self,
            "idempotency_key",
            _require_nonempty(self.idempotency_key, "idempotency_key", max_len=128),
        )
        object.__setattr__(
            self,
            "scope_key",
            _require_nonempty(self.scope_key, "scope_key", max_len=128),
        )
        if self.fencing_token < 1:
            raise ValueError("fencing_token must be >= 1")
        object.__setattr__(
            self,
            "worker_id",
            _require_nonempty(self.worker_id, "worker_id", max_len=128),
        )
        object.__setattr__(
            self,
            "plan_id",
            _require_nonempty(self.plan_id, "plan_id", max_len=128),
        )
        object.__setattr__(
            self,
            "effect_type",
            _require_nonempty(self.effect_type, "effect_type", max_len=64),
        )
        object.__setattr__(self, "now", _canonical_ts(self.now))
        object.__setattr__(
            self,
            "event_id",
            _require_nonempty(self.event_id, "event_id", max_len=128),
        )
        canonical_fingerprint(self.outcome_payload)
        return self

    def to_commit_effect_dto(self) -> CommitEffectInputDTO:
        return CommitEffectInputDTO(
            receipt_id=self.receipt_id,
            attempt_id=self.attempt_id,
            environment=self.environment,
            idempotency_key=self.idempotency_key,
            scope_key=self.scope_key,
            fencing_token=self.fencing_token,
            worker_id=self.worker_id,
            effect_type=self.effect_type,
            outcome_payload=self.outcome_payload,
            recorded_at=self.now,
            outbox_messages=self.outbox_messages,
        )


class RecoverCommitResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    receipt: EffectReceiptDTO
    outbox_entries: tuple[OutboxEntryDTO, ...]
    attempt: EffectAttemptDTO
    was_deduplicated: bool
    lease: LeaseRecordDTO
    consumed_reservations: tuple[ReservationRecordDTO, ...]


class OwnershipInputDTO(BaseModel):
    """Typed versioned input for `RecoverableExecutionWorkflow` (no credentials)."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    scope_key: str
    idempotency_key: str
    initial_worker_id: str
    recovery_worker_id: str
    initial_plan_id: str
    recovery_plan_id: str
    effect_type: str
    outcome_payload: dict[str, object]
    ttl_seconds: int = 30
    retry_backoff_seconds: int = 15
    reservations: tuple[ReservationSpecDTO, ...] = ()

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "scope_key",
            _require_nonempty(self.scope_key, "scope_key", max_len=128),
        )
        object.__setattr__(
            self,
            "idempotency_key",
            _require_nonempty(self.idempotency_key, "idempotency_key", max_len=128),
        )
        object.__setattr__(
            self,
            "initial_worker_id",
            _require_nonempty(self.initial_worker_id, "initial_worker_id", max_len=128),
        )
        object.__setattr__(
            self,
            "recovery_worker_id",
            _require_nonempty(
                self.recovery_worker_id, "recovery_worker_id", max_len=128
            ),
        )
        object.__setattr__(
            self,
            "initial_plan_id",
            _require_nonempty(self.initial_plan_id, "initial_plan_id", max_len=128),
        )
        object.__setattr__(
            self,
            "recovery_plan_id",
            _require_nonempty(self.recovery_plan_id, "recovery_plan_id", max_len=128),
        )
        object.__setattr__(
            self,
            "effect_type",
            _require_nonempty(self.effect_type, "effect_type", max_len=64),
        )
        if self.ttl_seconds < 1:
            raise ValueError("ttl_seconds must be >= 1")
        if self.retry_backoff_seconds < 1:
            raise ValueError("retry_backoff_seconds must be >= 1")
        canonical_fingerprint(self.outcome_payload)
        return self


class OwnershipOutcomeDTO(BaseModel):
    """Typed versioned result returned by `RecoverableExecutionWorkflow`."""

    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    scope_key: str
    fencing_token: int
    owner_id: str
    plan_id: str
    receipt_id: str
    preserved_reservation_ids: tuple[str, ...]
    was_recovered: bool
    was_deduplicated: bool
    reconciled_unknown: bool


def _reservation_to_dto(row: ExecutionReservation) -> ReservationRecordDTO:
    return ReservationRecordDTO.model_validate(
        {
            "reservation_id": row.reservation_id,
            "environment": row.environment,
            "reservation_key": row.reservation_key,
            "scope_key": row.scope_key,
            "plan_id": row.plan_id,
            "fencing_token": row.fencing_token,
            "resource_kind": row.resource_kind,
            "resource_key": row.resource_key,
            "amount_str": row.amount_str,
            "status": row.status,
            "receipt_id": row.receipt_id,
            "created_at": _format_utc(row.created_at),
            "updated_at": _format_utc(row.updated_at),
        }
    )


def _lease_to_dto(
    row: ExecutionLease,
    reservations: list[ExecutionReservation],
) -> LeaseRecordDTO:
    return LeaseRecordDTO.model_validate(
        {
            "schema_version": 1,
            "environment": row.environment,
            "scope_key": row.scope_key,
            "fencing_token": row.fencing_token,
            "owner_id": row.owner_id,
            "plan_id": row.plan_id,
            "execution_state": row.execution_state,
            "lease_acquired_at": _format_utc(row.lease_acquired_at),
            "lease_expires_at": _format_utc(row.lease_expires_at),
            "heartbeat_at": _format_utc(row.heartbeat_at),
            "updated_at": _format_utc(row.updated_at),
            "reservations": tuple(_reservation_to_dto(r) for r in reservations),
        }
    )


def _held_reservations(
    session: Session,
    environment: ExecutionEnvironment,
    scope_key: str,
) -> list[ExecutionReservation]:
    return list(
        session.scalars(
            select(ExecutionReservation)
            .where(
                ExecutionReservation.environment == environment,
                ExecutionReservation.scope_key == scope_key,
                ExecutionReservation.status == "held",
            )
            .order_by(ExecutionReservation.reservation_id)
            .with_for_update()
        )
    )


def _append_event(
    session: Session,
    *,
    event_id: str,
    environment: ExecutionEnvironment,
    scope_key: str,
    event_type: LeaseEventType,
    fencing_token: int,
    worker_id: str,
    plan_id: str,
    recorded_at: datetime,
    prior_owner_id: str | None = None,
    prior_fencing_token: int | None = None,
    detail: dict[str, object] | None = None,
) -> None:
    try:
        with session.begin_nested():
            session.add(
                ExecutionLeaseEvent(
                    event_id=event_id,
                    environment=environment,
                    scope_key=scope_key,
                    event_type=event_type,
                    fencing_token=fencing_token,
                    worker_id=worker_id,
                    plan_id=plan_id,
                    prior_owner_id=prior_owner_id,
                    prior_fencing_token=prior_fencing_token,
                    detail=detail if detail is not None else {},
                    recorded_at=recorded_at,
                )
            )
            session.flush()
    except IntegrityError as exc:
        if constraint_name(exc) != "execution_lease_events_pkey":
            raise
        existing = session.get(ExecutionLeaseEvent, event_id)
        if (
            existing is not None
            and existing.environment == environment
            and existing.scope_key == scope_key
            and existing.event_type == event_type
            and existing.fencing_token == fencing_token
            and existing.worker_id == worker_id
            and existing.plan_id == plan_id
            and existing.prior_owner_id == prior_owner_id
            and existing.prior_fencing_token == prior_fencing_token
            and existing.detail == (detail if detail is not None else {})
            and _format_utc(existing.recorded_at) == _format_utc(recorded_at)
        ):
            return
        raise LeaseError(f"conflicting lease event_id: {event_id!r}") from exc


def _next_fence_token(
    session: Session,
    environment: ExecutionEnvironment,
    scope_key: str,
) -> int:
    fence = session.scalars(
        select(EffectFence)
        .where(
            EffectFence.environment == environment,
            EffectFence.scope_key == scope_key,
        )
        .with_for_update()
    ).first()
    return 1 if fence is None else fence.fencing_token + 1


def _upsert_reservations(
    session: Session,
    *,
    environment: ExecutionEnvironment,
    scope_key: str,
    plan_id: str,
    fencing_token: int,
    now_dt: datetime,
    specs: tuple[ReservationSpecDTO, ...],
) -> list[ExecutionReservation]:
    for spec in specs:
        existing = session.scalars(
            select(ExecutionReservation)
            .where(
                ExecutionReservation.environment == environment,
                ExecutionReservation.reservation_key == spec.reservation_key,
            )
            .with_for_update()
        ).first()
        if existing is not None:
            if (
                existing.reservation_id != spec.reservation_id
                or existing.scope_key != scope_key
                or existing.plan_id != plan_id
                or existing.fencing_token != fencing_token
                or existing.resource_kind != spec.resource_kind
                or existing.resource_key != spec.resource_key
                or existing.amount_str != spec.amount_str
                or existing.status != "held"
            ):
                raise ReservationConflictError(
                    f"conflicting reservation_key {spec.reservation_key!r} "
                    f"in environment={environment!r} (status={existing.status!r})"
                )
            continue
        try:
            with session.begin_nested():
                session.add(
                    ExecutionReservation(
                        reservation_id=spec.reservation_id,
                        environment=environment,
                        reservation_key=spec.reservation_key,
                        scope_key=scope_key,
                        plan_id=plan_id,
                        fencing_token=fencing_token,
                        resource_kind=spec.resource_kind,
                        resource_key=spec.resource_key,
                        amount_str=spec.amount_str,
                        status="held",
                        receipt_id=None,
                        created_at=now_dt,
                        updated_at=now_dt,
                    )
                )
                session.flush()
        except IntegrityError as exc:
            cname = constraint_name(exc)
            if cname in (
                "execution_reservations_pkey",
                "uq_execution_reservations_env_key",
            ):
                raise ReservationConflictError(
                    f"reservation conflict ({cname}) for {spec.reservation_key!r}"
                ) from exc
            raise
    return _held_reservations(session, environment, scope_key)


def _perform_takeover(
    session: Session,
    lease: ExecutionLease,
    dto: LeaseAcquireInputDTO,
    now_dt: datetime,
    expires_dt: datetime,
) -> LeaseRecordDTO:
    prior_owner = lease.owner_id
    prior_token = lease.fencing_token
    next_token = max(
        prior_token + 1,
        _next_fence_token(session, dto.environment, dto.scope_key),
    )
    acquire_fence(
        session,
        FenceClaimDTO(
            environment=dto.environment,
            scope_key=dto.scope_key,
            fencing_token=next_token,
            owner_id=dto.owner_id,
            updated_at=dto.now,
        ),
    )
    lease.fencing_token = next_token
    lease.owner_id = dto.owner_id
    lease.plan_id = dto.plan_id
    lease.execution_state = "leased"
    lease.lease_acquired_at = now_dt
    lease.lease_expires_at = expires_dt
    lease.heartbeat_at = now_dt
    lease.updated_at = now_dt
    session.flush()

    held = _held_reservations(session, dto.environment, dto.scope_key)
    for res in held:
        res.fencing_token = next_token
        res.plan_id = dto.plan_id
        res.updated_at = now_dt
    session.flush()

    held = _upsert_reservations(
        session,
        environment=dto.environment,
        scope_key=dto.scope_key,
        plan_id=dto.plan_id,
        fencing_token=next_token,
        now_dt=now_dt,
        specs=dto.reservations,
    )
    _append_event(
        session,
        event_id=dto.event_id,
        environment=dto.environment,
        scope_key=dto.scope_key,
        event_type="lease_recovered",
        fencing_token=next_token,
        worker_id=dto.owner_id,
        plan_id=dto.plan_id,
        prior_owner_id=prior_owner,
        prior_fencing_token=prior_token,
        detail={"preserved_reservation_count": len(held)},
        recorded_at=now_dt,
    )
    return _lease_to_dto(lease, held)


def _handle_existing_lease(
    session: Session,
    existing: ExecutionLease,
    dto: LeaseAcquireInputDTO,
    now_dt: datetime,
    expires_dt: datetime,
) -> LeaseRecordDTO:
    if existing.execution_state == "submitted_unknown":
        raise UnknownSubmissionBlockedError(
            f"lease for environment={dto.environment!r}, scope={dto.scope_key!r} "
            "is in submitted_unknown state; reconcile before retrying"
        )
    if existing.execution_state in ("completed", "released"):
        # New execution cycle on a finished scope (distinct from recover_expired_lease);
        # strictly increments fencing_token via _perform_takeover.
        return _perform_takeover(session, existing, dto, now_dt, expires_dt)
    if existing.execution_state == "reconciling":
        return _perform_takeover(session, existing, dto, now_dt, expires_dt)
    if existing.lease_expires_at <= now_dt:
        return _perform_takeover(session, existing, dto, now_dt, expires_dt)
    if existing.owner_id == dto.owner_id and existing.plan_id == dto.plan_id:
        held = _upsert_reservations(
            session,
            environment=dto.environment,
            scope_key=dto.scope_key,
            plan_id=dto.plan_id,
            fencing_token=existing.fencing_token,
            now_dt=now_dt,
            specs=dto.reservations,
        )
        return _lease_to_dto(existing, held)
    raise LeaseHeldError(
        f"lease held by owner={existing.owner_id!r} plan={existing.plan_id!r} "
        f"until {_format_utc(existing.lease_expires_at)}"
    )


def acquire_lease(session: Session, dto: LeaseAcquireInputDTO) -> LeaseRecordDTO:
    """Acquire a new lease, return idempotently for current owner, or recover if expired."""
    now_dt = _parse_utc(dto.now)
    expires_dt = now_dt + timedelta(seconds=dto.ttl_seconds)

    existing = session.scalars(
        select(ExecutionLease)
        .where(
            ExecutionLease.environment == dto.environment,
            ExecutionLease.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()

    if existing is not None:
        return _handle_existing_lease(session, existing, dto, now_dt, expires_dt)

    try:
        with session.begin_nested():
            next_token = _next_fence_token(session, dto.environment, dto.scope_key)
            acquire_fence(
                session,
                FenceClaimDTO(
                    environment=dto.environment,
                    scope_key=dto.scope_key,
                    fencing_token=next_token,
                    owner_id=dto.owner_id,
                    updated_at=dto.now,
                ),
            )
            row = ExecutionLease(
                environment=dto.environment,
                scope_key=dto.scope_key,
                fencing_token=next_token,
                owner_id=dto.owner_id,
                plan_id=dto.plan_id,
                execution_state="leased",
                lease_acquired_at=now_dt,
                lease_expires_at=expires_dt,
                heartbeat_at=now_dt,
                updated_at=now_dt,
            )
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        if constraint_name(exc) != "execution_leases_pkey":
            raise
        winner = session.scalars(
            select(ExecutionLease)
            .where(
                ExecutionLease.environment == dto.environment,
                ExecutionLease.scope_key == dto.scope_key,
            )
            .with_for_update()
        ).first()
        if winner is None:
            raise
        return _handle_existing_lease(session, winner, dto, now_dt, expires_dt)
    except StaleFenceError:
        winner = session.scalars(
            select(ExecutionLease)
            .where(
                ExecutionLease.environment == dto.environment,
                ExecutionLease.scope_key == dto.scope_key,
            )
            .with_for_update()
        ).first()
        if winner is None:
            raise
        return _handle_existing_lease(session, winner, dto, now_dt, expires_dt)

    held = _upsert_reservations(
        session,
        environment=dto.environment,
        scope_key=dto.scope_key,
        plan_id=dto.plan_id,
        fencing_token=next_token,
        now_dt=now_dt,
        specs=dto.reservations,
    )
    _append_event(
        session,
        event_id=dto.event_id,
        environment=dto.environment,
        scope_key=dto.scope_key,
        event_type="lease_acquired",
        fencing_token=next_token,
        worker_id=dto.owner_id,
        plan_id=dto.plan_id,
        detail={"reservation_count": len(held)},
        recorded_at=now_dt,
    )
    return _lease_to_dto(row, held)


def recover_expired_lease(
    session: Session, dto: LeaseAcquireInputDTO
) -> LeaseRecordDTO:
    """Explicitly take over an expired or reconciled lease, preserving held reservations."""
    now_dt = _parse_utc(dto.now)
    expires_dt = now_dt + timedelta(seconds=dto.ttl_seconds)

    existing = session.scalars(
        select(ExecutionLease)
        .where(
            ExecutionLease.environment == dto.environment,
            ExecutionLease.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()
    if existing is None:
        raise LeaseError(
            f"no lease found to recover for environment={dto.environment!r}, "
            f"scope={dto.scope_key!r}"
        )
    if existing.execution_state == "submitted_unknown":
        raise UnknownSubmissionBlockedError(
            f"cannot recover lease in submitted_unknown state for "
            f"environment={dto.environment!r}, scope={dto.scope_key!r}; reconcile first"
        )
    if existing.execution_state in ("completed", "released"):
        raise LeaseError(
            f"cannot recover lease in terminal state {existing.execution_state!r} for "
            f"environment={dto.environment!r}, scope={dto.scope_key!r}; "
            "use acquire_lease for a new cycle"
        )
    if existing.execution_state == "leased" and existing.lease_expires_at > now_dt:
        raise LeaseHeldError(
            f"lease for environment={dto.environment!r}, scope={dto.scope_key!r} "
            f"has not expired (expires at {_format_utc(existing.lease_expires_at)})"
        )
    return _perform_takeover(session, existing, dto, now_dt, expires_dt)


def renew_lease(session: Session, dto: LeaseRenewInputDTO) -> LeaseRecordDTO:
    """Extend an active unexpired lease for the exact current owner, plan, and token."""
    now_dt = _parse_utc(dto.now)
    lease = session.scalars(
        select(ExecutionLease)
        .where(
            ExecutionLease.environment == dto.environment,
            ExecutionLease.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()
    if lease is None:
        raise LeaseError(
            f"lease not found for environment={dto.environment!r}, scope={dto.scope_key!r}"
        )
    if lease.execution_state == "submitted_unknown":
        raise UnknownSubmissionBlockedError("cannot renew lease in submitted_unknown")
    if lease.execution_state != "leased":
        raise StalePlanError(f"lease is not active (state={lease.execution_state!r})")
    if (
        lease.fencing_token != dto.fencing_token
        or lease.owner_id != dto.owner_id
        or lease.plan_id != dto.plan_id
    ):
        raise StalePlanError("lease owner, plan_id, or fencing_token does not match")
    if lease.lease_expires_at <= now_dt:
        raise LeaseExpiredError("lease has already expired")

    lease.heartbeat_at = now_dt
    lease.lease_expires_at = now_dt + timedelta(seconds=dto.ttl_seconds)
    lease.updated_at = now_dt
    session.flush()
    _append_event(
        session,
        event_id=dto.event_id,
        environment=dto.environment,
        scope_key=dto.scope_key,
        event_type="lease_renewed",
        fencing_token=lease.fencing_token,
        worker_id=dto.owner_id,
        plan_id=dto.plan_id,
        detail={"lease_expires_at": _format_utc(lease.lease_expires_at)},
        recorded_at=now_dt,
    )
    held = _held_reservations(session, dto.environment, dto.scope_key)
    return _lease_to_dto(lease, held)


def mark_submission_unknown(
    session: Session, dto: MarkUnknownInputDTO
) -> LeaseRecordDTO:
    """Transition an active lease to submitted_unknown to block blind retries (Q159)."""
    now_dt = _parse_utc(dto.now)
    lease = session.scalars(
        select(ExecutionLease)
        .where(
            ExecutionLease.environment == dto.environment,
            ExecutionLease.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()
    if lease is None:
        raise LeaseError(
            f"lease not found for environment={dto.environment!r}, scope={dto.scope_key!r}"
        )
    if (
        lease.fencing_token != dto.fencing_token
        or lease.owner_id != dto.owner_id
        or lease.plan_id != dto.plan_id
    ):
        raise StalePlanError("cannot mark unknown with stale owner/plan/token")
    if lease.execution_state == "submitted_unknown":
        held = _held_reservations(session, dto.environment, dto.scope_key)
        return _lease_to_dto(lease, held)
    if lease.execution_state != "leased":
        raise LeaseError(
            f"cannot transition from {lease.execution_state!r} to submitted_unknown"
        )

    lease.execution_state = "submitted_unknown"
    lease.updated_at = now_dt
    session.flush()
    _append_event(
        session,
        event_id=dto.event_id,
        environment=dto.environment,
        scope_key=dto.scope_key,
        event_type="submission_unknown",
        fencing_token=lease.fencing_token,
        worker_id=dto.owner_id,
        plan_id=dto.plan_id,
        detail={"reason": dto.reason},
        recorded_at=now_dt,
    )
    held = _held_reservations(session, dto.environment, dto.scope_key)
    return _lease_to_dto(lease, held)


def reconcile_lease(session: Session, dto: ReconcileInputDTO) -> LeaseRecordDTO:
    """Explicitly reconcile a submitted_unknown lease before allowing recovery (Q12)."""
    now_dt = _parse_utc(dto.now)
    lease = session.scalars(
        select(ExecutionLease)
        .where(
            ExecutionLease.environment == dto.environment,
            ExecutionLease.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()
    if lease is None:
        raise LeaseError(
            f"lease not found for environment={dto.environment!r}, scope={dto.scope_key!r}"
        )
    if lease.execution_state == "reconciling":
        held = _held_reservations(session, dto.environment, dto.scope_key)
        return _lease_to_dto(lease, held)
    if lease.execution_state != "submitted_unknown":
        raise LeaseError(
            f"cannot reconcile lease in state {lease.execution_state!r}; "
            "expected submitted_unknown"
        )

    lease.execution_state = "reconciling"
    lease.updated_at = now_dt
    session.flush()
    _append_event(
        session,
        event_id=dto.event_id,
        environment=dto.environment,
        scope_key=dto.scope_key,
        event_type="lease_reconciled",
        fencing_token=lease.fencing_token,
        worker_id=dto.reconciler_id,
        plan_id=lease.plan_id,
        detail={"outcome_note": dto.outcome_note},
        recorded_at=now_dt,
    )
    held = _held_reservations(session, dto.environment, dto.scope_key)
    return _lease_to_dto(lease, held)


def release_lease(session: Session, dto: LeaseRenewInputDTO) -> LeaseRecordDTO:
    """Explicitly release an active lease and all its held reservations.

    Direct/administrative helper; not currently exposed as a Temporal activity.
    """
    now_dt = _parse_utc(dto.now)
    lease = session.scalars(
        select(ExecutionLease)
        .where(
            ExecutionLease.environment == dto.environment,
            ExecutionLease.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()
    if lease is None:
        raise LeaseError(
            f"lease not found for environment={dto.environment!r}, scope={dto.scope_key!r}"
        )
    if lease.execution_state == "submitted_unknown":
        raise UnknownSubmissionBlockedError("cannot release lease in submitted_unknown")
    if (
        lease.fencing_token != dto.fencing_token
        or lease.owner_id != dto.owner_id
        or lease.plan_id != dto.plan_id
    ):
        raise StalePlanError("cannot release lease with stale owner/plan/token")

    held = _held_reservations(session, dto.environment, dto.scope_key)
    for res in held:
        res.status = "released"
        res.updated_at = now_dt
    lease.execution_state = "released"
    lease.updated_at = now_dt
    session.flush()
    _append_event(
        session,
        event_id=dto.event_id,
        environment=dto.environment,
        scope_key=dto.scope_key,
        event_type="lease_released",
        fencing_token=lease.fencing_token,
        worker_id=dto.owner_id,
        plan_id=dto.plan_id,
        detail={"released_reservation_count": len(held)},
        recorded_at=now_dt,
    )
    return _lease_to_dto(lease, [])


def commit_with_lease(
    engine: Engine,
    dto: RecoverCommitInputDTO,
    *,
    on_apply: Callable[[Session], None] | None = None,
) -> RecoverCommitResultDTO:
    """Atomically verify lease ownership, commit effect + outbox, and consume reservations.

    Exact `(environment, idempotency_key)` redelivery is checked before lease/fence
    validation so failover replay returns the original receipt without re-applying.
    """
    commit_dto = dto.to_commit_effect_dto()
    payload_hash = canonical_fingerprint(dto.outcome_payload)
    now_dt = _parse_utc(dto.now)

    try:
        with Session(engine) as session:
            existing_receipt = session.scalars(
                select(EffectReceipt).where(
                    EffectReceipt.environment == dto.environment,
                    EffectReceipt.idempotency_key == dto.idempotency_key,
                )
            ).first()
            lease: ExecutionLease | None = None
            if existing_receipt is None:
                lease = session.scalars(
                    select(ExecutionLease)
                    .where(
                        ExecutionLease.environment == dto.environment,
                        ExecutionLease.scope_key == dto.scope_key,
                    )
                    .with_for_update()
                ).first()
                if lease is None:
                    raise StalePlanError(
                        f"lease not found for environment={dto.environment!r}, "
                        f"scope={dto.scope_key!r}"
                    )
                if lease.execution_state == "submitted_unknown":
                    raise UnknownSubmissionBlockedError(
                        "cannot commit while lease is in submitted_unknown state"
                    )
                if lease.execution_state not in ("leased", "reconciling"):
                    raise StalePlanError(
                        f"lease is not committable (state={lease.execution_state!r})"
                    )
                if (
                    lease.fencing_token != dto.fencing_token
                    or lease.owner_id != dto.worker_id
                    or lease.plan_id != dto.plan_id
                ):
                    raise StalePlanError(
                        f"stale owner/plan/token for environment={dto.environment!r}, "
                        f"scope={dto.scope_key!r}"
                    )
                if lease.lease_expires_at <= now_dt:
                    raise LeaseExpiredError(
                        f"lease expired at {_format_utc(lease.lease_expires_at)}"
                    )

            outcome = commit_effect_with_outbox(session, commit_dto, on_apply=on_apply)

            if lease is None:
                lease = session.scalars(
                    select(ExecutionLease).where(
                        ExecutionLease.environment == dto.environment,
                        ExecutionLease.scope_key == outcome.receipt.scope_key,
                    )
                ).first()
                if lease is None:
                    raise StalePlanError(
                        f"lease record missing for existing receipt {outcome.receipt.receipt_id!r}"
                    )

            consumed_rows: list[ExecutionReservation] = []
            if not outcome.was_deduplicated:
                held = _held_reservations(session, dto.environment, dto.scope_key)
                target_keys = (
                    set(dto.reservation_keys) if dto.reservation_keys else None
                )
                if target_keys is not None:
                    held_keys = {res.reservation_key for res in held}
                    missing = sorted(target_keys - held_keys)
                    if missing:
                        raise ReservationConflictError(
                            f"requested reservation_keys not held for scope={dto.scope_key!r}: "
                            f"{missing}"
                        )
                for res in held:
                    if target_keys is None or res.reservation_key in target_keys:
                        res.status = "consumed"
                        res.receipt_id = outcome.receipt.receipt_id
                        res.updated_at = now_dt
                        consumed_rows.append(res)
                lease.execution_state = "completed"
                lease.updated_at = now_dt
                session.flush()
                _append_event(
                    session,
                    event_id=dto.event_id,
                    environment=dto.environment,
                    scope_key=dto.scope_key,
                    event_type="lease_completed",
                    fencing_token=lease.fencing_token,
                    worker_id=dto.worker_id,
                    plan_id=dto.plan_id,
                    detail={
                        "receipt_id": outcome.receipt.receipt_id,
                        "consumed_reservation_count": len(consumed_rows),
                    },
                    recorded_at=now_dt,
                )
            else:
                consumed_rows = list(
                    session.scalars(
                        select(ExecutionReservation)
                        .where(
                            ExecutionReservation.environment == dto.environment,
                            ExecutionReservation.receipt_id
                            == outcome.receipt.receipt_id,
                        )
                        .order_by(ExecutionReservation.reservation_id)
                    )
                )

            result = RecoverCommitResultDTO(
                receipt=outcome.receipt,
                outbox_entries=outcome.outbox_entries,
                attempt=outcome.attempt,
                was_deduplicated=outcome.was_deduplicated,
                lease=_lease_to_dto(
                    lease,
                    _held_reservations(session, dto.environment, dto.scope_key),
                ),
                consumed_reservations=tuple(
                    _reservation_to_dto(r) for r in consumed_rows
                ),
            )
            session.commit()
            return result
    except (
        StaleFenceError,
        StalePlanError,
        LeaseExpiredError,
        UnknownSubmissionBlockedError,
    ) as exc:
        record_rejection_audit(
            engine,
            commit_dto,
            payload_hash=payload_hash,
            outcome_status="rejected_stale_fence",
            receipt_id=None,
            reason=f"{type(exc).__name__}: {exc}",
        )
        raise
    except (
        IdempotencyConflictError,
        OutboxConflictError,
        ReservationConflictError,
    ) as exc:
        record_rejection_audit(
            engine,
            commit_dto,
            payload_hash=payload_hash,
            outcome_status="rejected_conflict",
            receipt_id=getattr(exc, "existing_receipt_id", None),
            reason=f"{type(exc).__name__}: {exc}",
        )
        raise
