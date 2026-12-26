"""Atomic effect receipts, monotonic worker fencing, retries, and outbox (M02c)."""

from __future__ import annotations

import logging
from collections.abc import Callable, Sequence
from datetime import UTC, datetime
from typing import Final, Literal, Self

from maxfolio_native import Timestamp
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import Engine, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import EffectAttempt, EffectFence, EffectReceipt, OutboxEntry
from maxfolio.observations import canonical_fingerprint

ExecutionEnvironment = Literal["research", "simulated", "shadow", "live"]
EffectOutcomeStatus = Literal[
    "committed",
    "deduplicated_replay",
    "rejected_stale_fence",
    "rejected_conflict",
]
OutboxStatus = Literal["pending", "dispatched", "dead_letter"]

_MAX_LAST_ERROR_LEN: Final[int] = 512
_logger: Final[logging.Logger] = logging.getLogger(__name__)


class OutcomeError(ValueError):
    """Base error for atomic outcome, fencing, and outbox operations."""


class StaleFenceError(OutcomeError):
    """Raised when a worker lacks the active fencing token for a scope."""


class IdempotencyConflictError(OutcomeError):
    """Raised when an idempotency key or receipt ID is reused with conflicting data."""

    def __init__(self, message: str, *, existing_receipt_id: str | None = None) -> None:
        super().__init__(message)
        self.existing_receipt_id: str | None = existing_receipt_id


class OutboxConflictError(OutcomeError):
    """Raised on outbox uniqueness conflicts, missing rows, or invalid transitions."""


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


def constraint_name(exc: IntegrityError) -> str | None:
    """Extract the PostgreSQL constraint name from psycopg's structured diag metadata.

    Intentionally avoids fragile error-message regex parsing; MaxFolio targets
    PostgreSQL via psycopg 3 (`pyproject.toml`).
    """
    orig: object = exc.orig
    diag: object = getattr(orig, "diag", None)
    name: object = getattr(diag, "constraint_name", None)
    return name if isinstance(name, str) else None


class FenceClaimDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: ExecutionEnvironment
    scope_key: str
    fencing_token: int
    owner_id: str
    updated_at: str

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "scope_key",
            _require_nonempty(self.scope_key, "scope_key", max_len=128),
        )
        if self.fencing_token < 1:
            raise ValueError("fencing_token must be >= 1")
        object.__setattr__(
            self, "owner_id", _require_nonempty(self.owner_id, "owner_id", max_len=128)
        )
        object.__setattr__(self, "updated_at", _canonical_ts(self.updated_at))
        return self


class FenceRecordDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    environment: ExecutionEnvironment
    scope_key: str
    fencing_token: int
    owner_id: str
    updated_at: str


class OutboxMessageDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    outbox_id: str
    topic: str
    dedup_key: str
    payload: dict[str, object]

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "outbox_id",
            _require_nonempty(self.outbox_id, "outbox_id", max_len=128),
        )
        object.__setattr__(
            self, "topic", _require_nonempty(self.topic, "topic", max_len=128)
        )
        object.__setattr__(
            self,
            "dedup_key",
            _require_nonempty(self.dedup_key, "dedup_key", max_len=128),
        )
        canonical_fingerprint(self.payload)
        return self


class OutboxEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    outbox_id: str
    receipt_id: str
    environment: ExecutionEnvironment
    topic: str
    dedup_key: str
    payload: dict[str, object]
    payload_hash: str
    status: OutboxStatus
    attempt_count: int
    created_at: str
    dispatched_at: str | None
    last_error: str | None


class CommitEffectInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    receipt_id: str
    attempt_id: str
    environment: ExecutionEnvironment
    idempotency_key: str
    scope_key: str
    fencing_token: int
    worker_id: str
    effect_type: str
    outcome_payload: dict[str, object]
    recorded_at: str
    outbox_messages: tuple[OutboxMessageDTO, ...] = ()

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
            "effect_type",
            _require_nonempty(self.effect_type, "effect_type", max_len=64),
        )
        object.__setattr__(self, "recorded_at", _canonical_ts(self.recorded_at))
        canonical_fingerprint(self.outcome_payload)

        seen_ids: set[str] = set()
        seen_dedups: set[str] = set()
        for msg in self.outbox_messages:
            if msg.outbox_id in seen_ids:
                raise ValueError(f"duplicate outbox_id in commit: {msg.outbox_id!r}")
            if msg.dedup_key in seen_dedups:
                raise ValueError(f"duplicate dedup_key in commit: {msg.dedup_key!r}")
            seen_ids.add(msg.outbox_id)
            seen_dedups.add(msg.dedup_key)
        return self


class EffectReceiptDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    receipt_id: str
    environment: ExecutionEnvironment
    idempotency_key: str
    scope_key: str
    fencing_token: int
    worker_id: str
    effect_type: str
    payload_hash: str
    outcome_payload: dict[str, object]
    committed_at: str


class EffectAttemptDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    attempt_id: str
    environment: ExecutionEnvironment
    idempotency_key: str
    scope_key: str
    receipt_id: str | None
    worker_id: str
    fencing_token: int
    outcome_status: EffectOutcomeStatus
    payload_hash: str
    detail: dict[str, object]
    recorded_at: str


class CommitEffectResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    receipt: EffectReceiptDTO
    outbox_entries: tuple[OutboxEntryDTO, ...]
    attempt: EffectAttemptDTO
    was_deduplicated: bool


def _fence_to_dto(row: EffectFence) -> FenceRecordDTO:
    return FenceRecordDTO.model_validate(
        {
            "environment": row.environment,
            "scope_key": row.scope_key,
            "fencing_token": row.fencing_token,
            "owner_id": row.owner_id,
            "updated_at": _format_utc(row.updated_at),
        }
    )


def _receipt_to_dto(row: EffectReceipt) -> EffectReceiptDTO:
    return EffectReceiptDTO.model_validate(
        {
            "receipt_id": row.receipt_id,
            "environment": row.environment,
            "idempotency_key": row.idempotency_key,
            "scope_key": row.scope_key,
            "fencing_token": row.fencing_token,
            "worker_id": row.worker_id,
            "effect_type": row.effect_type,
            "payload_hash": row.payload_hash,
            "outcome_payload": row.outcome_payload,
            "committed_at": _format_utc(row.committed_at),
        }
    )


def _attempt_to_dto(row: EffectAttempt) -> EffectAttemptDTO:
    return EffectAttemptDTO.model_validate(
        {
            "attempt_id": row.attempt_id,
            "environment": row.environment,
            "idempotency_key": row.idempotency_key,
            "scope_key": row.scope_key,
            "receipt_id": row.receipt_id,
            "worker_id": row.worker_id,
            "fencing_token": row.fencing_token,
            "outcome_status": row.outcome_status,
            "payload_hash": row.payload_hash,
            "detail": row.detail,
            "recorded_at": _format_utc(row.recorded_at),
        }
    )


def _outbox_to_dto(row: OutboxEntry) -> OutboxEntryDTO:
    return OutboxEntryDTO.model_validate(
        {
            "outbox_id": row.outbox_id,
            "receipt_id": row.receipt_id,
            "environment": row.environment,
            "topic": row.topic,
            "dedup_key": row.dedup_key,
            "payload": row.payload,
            "payload_hash": row.payload_hash,
            "status": row.status,
            "attempt_count": row.attempt_count,
            "created_at": _format_utc(row.created_at),
            "dispatched_at": (
                _format_utc(row.dispatched_at)
                if row.dispatched_at is not None
                else None
            ),
            "last_error": row.last_error,
        }
    )


def _outbox_spec_matches(
    existing: Sequence[OutboxEntry],
    requested: Sequence[OutboxMessageDTO],
) -> bool:
    existing_sig = sorted(
        (row.topic, row.dedup_key, row.payload_hash) for row in existing
    )
    requested_sig = sorted(
        (msg.topic, msg.dedup_key, canonical_fingerprint(msg.payload))
        for msg in requested
    )
    return existing_sig == requested_sig


def _record_attempt_row(
    session: Session,
    dto: CommitEffectInputDTO,
    *,
    payload_hash: str,
    outcome_status: EffectOutcomeStatus,
    receipt_id: str | None,
    detail: dict[str, object],
    allow_committed_replay: bool = False,
) -> EffectAttempt:
    try:
        with session.begin_nested():
            attempt = EffectAttempt(
                attempt_id=dto.attempt_id,
                environment=dto.environment,
                idempotency_key=dto.idempotency_key,
                scope_key=dto.scope_key,
                receipt_id=receipt_id,
                worker_id=dto.worker_id,
                fencing_token=dto.fencing_token,
                outcome_status=outcome_status,
                payload_hash=payload_hash,
                detail=detail,
                recorded_at=_parse_utc(dto.recorded_at),
            )
            session.add(attempt)
            session.flush()
            return attempt
    except IntegrityError as exc:
        if constraint_name(exc) != "effect_attempts_pkey":
            raise
        existing = session.get(EffectAttempt, dto.attempt_id)
        if existing is None:
            raise
        same_context = (
            existing.environment == dto.environment
            and existing.idempotency_key == dto.idempotency_key
            and existing.scope_key == dto.scope_key
            and existing.receipt_id == receipt_id
            and existing.worker_id == dto.worker_id
            and existing.fencing_token == dto.fencing_token
            and existing.payload_hash == payload_hash
        )
        status_matches = existing.outcome_status == outcome_status or (
            allow_committed_replay
            and outcome_status == "deduplicated_replay"
            and existing.outcome_status == "committed"
        )
        if same_context and status_matches:
            return existing
        raise IdempotencyConflictError(
            f"attempt_id collision for {dto.attempt_id!r}",
            existing_receipt_id=(
                existing.receipt_id if existing.environment == dto.environment else None
            ),
        ) from exc


def _handle_existing_receipt(
    session: Session,
    existing: EffectReceipt,
    dto: CommitEffectInputDTO,
    *,
    payload_hash: str,
) -> CommitEffectResultDTO:
    if existing.environment != dto.environment:
        raise IdempotencyConflictError(
            f"conflicting receipt identity across environments for receipt_id={dto.receipt_id!r}",
            existing_receipt_id=None,
        )
    outbox_rows = list(
        session.scalars(
            select(OutboxEntry)
            .where(
                OutboxEntry.receipt_id == existing.receipt_id,
                OutboxEntry.environment == existing.environment,
            )
            .order_by(OutboxEntry.created_at, OutboxEntry.outbox_id)
        )
    )
    if (
        existing.idempotency_key != dto.idempotency_key
        or existing.scope_key != dto.scope_key
        or existing.effect_type != dto.effect_type
        or existing.payload_hash != payload_hash
        or not _outbox_spec_matches(outbox_rows, dto.outbox_messages)
    ):
        raise IdempotencyConflictError(
            f"conflicting redelivery for environment={dto.environment!r}, "
            f"idempotency_key={dto.idempotency_key!r}",
            existing_receipt_id=existing.receipt_id,
        )

    attempt = _record_attempt_row(
        session,
        dto,
        payload_hash=payload_hash,
        outcome_status="deduplicated_replay",
        receipt_id=existing.receipt_id,
        detail={"original_committed_at": _format_utc(existing.committed_at)},
        allow_committed_replay=True,
    )
    return CommitEffectResultDTO(
        receipt=_receipt_to_dto(existing),
        outbox_entries=tuple(_outbox_to_dto(row) for row in outbox_rows),
        attempt=_attempt_to_dto(attempt),
        was_deduplicated=True,
    )


def acquire_fence(session: Session, dto: FenceClaimDTO) -> FenceRecordDTO:
    """Acquire or strictly advance a monotonic per-(environment, scope_key) fencing token."""
    updated_at_dt = _parse_utc(dto.updated_at)

    existing = session.scalars(
        select(EffectFence)
        .where(
            EffectFence.environment == dto.environment,
            EffectFence.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()
    if existing is not None:
        if (
            existing.fencing_token == dto.fencing_token
            and existing.owner_id == dto.owner_id
            and _format_utc(existing.updated_at) == dto.updated_at
        ):
            return _fence_to_dto(existing)
        if dto.fencing_token <= existing.fencing_token:
            raise StaleFenceError(
                f"cannot acquire fence for environment={dto.environment!r}, "
                f"scope={dto.scope_key!r}: "
                f"requested token {dto.fencing_token} <= current {existing.fencing_token}"
            )
        existing.fencing_token = dto.fencing_token
        existing.owner_id = dto.owner_id
        existing.updated_at = updated_at_dt
        session.flush()
        return _fence_to_dto(existing)

    try:
        with session.begin_nested():
            row = EffectFence(
                environment=dto.environment,
                scope_key=dto.scope_key,
                fencing_token=dto.fencing_token,
                owner_id=dto.owner_id,
                updated_at=updated_at_dt,
            )
            session.add(row)
            session.flush()
            return _fence_to_dto(row)
    except IntegrityError as exc:
        if constraint_name(exc) != "effect_fences_pkey":
            raise
        winner = session.scalars(
            select(EffectFence)
            .where(
                EffectFence.environment == dto.environment,
                EffectFence.scope_key == dto.scope_key,
            )
            .with_for_update()
        ).first()
        if winner is None:
            raise
        if (
            winner.fencing_token == dto.fencing_token
            and winner.owner_id == dto.owner_id
            and _format_utc(winner.updated_at) == dto.updated_at
        ):
            return _fence_to_dto(winner)
        if dto.fencing_token <= winner.fencing_token:
            raise StaleFenceError(
                f"cannot acquire fence for environment={dto.environment!r}, "
                f"scope={dto.scope_key!r}: "
                f"requested token {dto.fencing_token} <= current {winner.fencing_token}"
            ) from exc
        winner.fencing_token = dto.fencing_token
        winner.owner_id = dto.owner_id
        winner.updated_at = updated_at_dt
        session.flush()
        return _fence_to_dto(winner)


def commit_effect_with_outbox(
    session: Session,
    dto: CommitEffectInputDTO,
    *,
    on_apply: Callable[[Session], None] | None = None,
) -> CommitEffectResultDTO:
    """Commit receipt, auditable attempt, outbox entries, and projection in one transaction.

    On exact `(environment, idempotency_key)` redelivery, the originally committed
    `receipt_id`, `committed_at`, and `outbox_id` values are preserved and returned.
    Existing-receipt lookup intentionally precedes fencing so failover redelivery
    can confirm an already-committed receipt without re-applying the effect.
    """
    payload_hash = canonical_fingerprint(dto.outcome_payload)

    existing = session.scalars(
        select(EffectReceipt).where(
            EffectReceipt.environment == dto.environment,
            EffectReceipt.idempotency_key == dto.idempotency_key,
        )
    ).first()
    if existing is not None:
        return _handle_existing_receipt(
            session, existing, dto, payload_hash=payload_hash
        )

    fence = session.scalars(
        select(EffectFence)
        .where(
            EffectFence.environment == dto.environment,
            EffectFence.scope_key == dto.scope_key,
        )
        .with_for_update()
    ).first()
    if fence is None:
        raise StaleFenceError(
            f"fence not found for environment={dto.environment!r}, scope={dto.scope_key!r}"
        )
    if dto.fencing_token != fence.fencing_token:
        raise StaleFenceError(
            f"stale fencing_token {dto.fencing_token} for environment={dto.environment!r}, "
            f"scope={dto.scope_key!r}; current is {fence.fencing_token}"
        )
    if dto.worker_id != fence.owner_id:
        raise StaleFenceError(
            f"fence owner mismatch for environment={dto.environment!r}, "
            f"scope={dto.scope_key!r}: worker={dto.worker_id!r} != owner={fence.owner_id!r}"
        )

    recorded_dt = _parse_utc(dto.recorded_at)
    with session.begin_nested():
        try:
            with session.begin_nested():
                receipt = EffectReceipt(
                    receipt_id=dto.receipt_id,
                    environment=dto.environment,
                    idempotency_key=dto.idempotency_key,
                    scope_key=dto.scope_key,
                    fencing_token=dto.fencing_token,
                    worker_id=dto.worker_id,
                    effect_type=dto.effect_type,
                    payload_hash=payload_hash,
                    outcome_payload=dict(dto.outcome_payload),
                    committed_at=recorded_dt,
                )
                session.add(receipt)
                session.flush()

                attempt = _record_attempt_row(
                    session,
                    dto,
                    payload_hash=payload_hash,
                    outcome_status="committed",
                    receipt_id=receipt.receipt_id,
                    detail={"outbox_count": len(dto.outbox_messages)},
                )

                outbox_rows: list[OutboxEntry] = []
                for msg in dto.outbox_messages:
                    entry = OutboxEntry(
                        outbox_id=msg.outbox_id,
                        receipt_id=receipt.receipt_id,
                        environment=dto.environment,
                        topic=msg.topic,
                        dedup_key=msg.dedup_key,
                        payload=dict(msg.payload),
                        payload_hash=canonical_fingerprint(msg.payload),
                        status="pending",
                        attempt_count=0,
                        created_at=recorded_dt,
                        dispatched_at=None,
                        last_error=None,
                    )
                    session.add(entry)
                    outbox_rows.append(entry)
                session.flush()
        except IntegrityError as exc:
            cname = constraint_name(exc)
            if cname == "uq_effect_receipts_env_idempotency":
                winner = session.scalars(
                    select(EffectReceipt).where(
                        EffectReceipt.environment == dto.environment,
                        EffectReceipt.idempotency_key == dto.idempotency_key,
                    )
                ).first()
                if winner is None:
                    raise
                return _handle_existing_receipt(
                    session, winner, dto, payload_hash=payload_hash
                )
            if cname == "effect_receipts_pkey":
                winner = session.get(EffectReceipt, dto.receipt_id)
                if winner is not None:
                    return _handle_existing_receipt(
                        session, winner, dto, payload_hash=payload_hash
                    )
                raise IdempotencyConflictError(
                    f"receipt_id collision for {dto.receipt_id!r}"
                ) from exc
            if cname == "effect_attempts_pkey":
                raise IdempotencyConflictError(
                    f"attempt_id collision for {dto.attempt_id!r}"
                ) from exc
            if cname in ("uq_outbox_entries_env_dedup_key", "outbox_entries_pkey"):
                raise OutboxConflictError(
                    f"outbox uniqueness conflict ({cname}) for environment={dto.environment!r}"
                ) from exc
            raise

        if on_apply is not None:
            on_apply(session)

        return CommitEffectResultDTO(
            receipt=_receipt_to_dto(receipt),
            outbox_entries=tuple(_outbox_to_dto(row) for row in outbox_rows),
            attempt=_attempt_to_dto(attempt),
            was_deduplicated=False,
        )


def _record_rejection_audit(
    engine: Engine,
    dto: CommitEffectInputDTO,
    *,
    payload_hash: str,
    outcome_status: EffectOutcomeStatus,
    receipt_id: str | None,
    reason: str,
) -> None:
    try:
        with Session(engine) as audit_session:
            try:
                _record_attempt_row(
                    audit_session,
                    dto,
                    payload_hash=payload_hash,
                    outcome_status=outcome_status,
                    receipt_id=receipt_id,
                    detail={"reason": reason},
                )
                audit_session.commit()
            except IdempotencyConflictError:
                # Preserve the original immutable attempt row and let caller see the primary error.
                audit_session.rollback()
    except Exception:
        # Never mask the primary StaleFenceError / IdempotencyConflictError / OutboxConflictError.
        _logger.exception(
            "failed to record rejection audit for environment=%s idempotency_key=%s attempt_id=%s",
            dto.environment,
            dto.idempotency_key,
            dto.attempt_id,
        )


def record_rejection_audit(
    engine: Engine,
    dto: CommitEffectInputDTO,
    *,
    payload_hash: str,
    outcome_status: EffectOutcomeStatus,
    receipt_id: str | None,
    reason: str,
) -> None:
    """Persist an auditable rejection attempt in a separate transaction."""
    _record_rejection_audit(
        engine,
        dto,
        payload_hash=payload_hash,
        outcome_status=outcome_status,
        receipt_id=receipt_id,
        reason=reason,
    )


def commit_effect_atomically(
    engine: Engine,
    dto: CommitEffectInputDTO,
    *,
    on_apply: Callable[[Session], None] | None = None,
) -> CommitEffectResultDTO:
    """Own the DB transaction so rejected attempts are audited after rollback."""
    payload_hash = canonical_fingerprint(dto.outcome_payload)
    try:
        with Session(engine) as session:
            result = commit_effect_with_outbox(session, dto, on_apply=on_apply)
            session.commit()
            return result
    except StaleFenceError as exc:
        _record_rejection_audit(
            engine,
            dto,
            payload_hash=payload_hash,
            outcome_status="rejected_stale_fence",
            receipt_id=None,
            reason=str(exc),
        )
        raise
    except IdempotencyConflictError as exc:
        _record_rejection_audit(
            engine,
            dto,
            payload_hash=payload_hash,
            outcome_status="rejected_conflict",
            receipt_id=exc.existing_receipt_id,
            reason=str(exc),
        )
        raise
    except OutboxConflictError as exc:
        _record_rejection_audit(
            engine,
            dto,
            payload_hash=payload_hash,
            outcome_status="rejected_conflict",
            receipt_id=None,
            reason=str(exc),
        )
        raise
    except Exception:
        _logger.exception(
            "unexpected failure during atomic commit for environment=%s idempotency_key=%s attempt_id=%s",
            dto.environment,
            dto.idempotency_key,
            dto.attempt_id,
        )
        raise


def fetch_pending_outbox(
    session: Session,
    *,
    environment: ExecutionEnvironment,
    limit: int = 100,
) -> list[OutboxEntryDTO]:
    """Claim pending outbox entries for one environment in deterministic order.

    Uses ``FOR UPDATE SKIP LOCKED`` so concurrent dispatchers within active
    transactions receive disjoint batches without contending on locked rows.
    """
    if limit < 1:
        raise ValueError("limit must be >= 1")
    rows = session.scalars(
        select(OutboxEntry)
        .where(
            OutboxEntry.status == "pending",
            OutboxEntry.environment == environment,
        )
        .order_by(OutboxEntry.created_at, OutboxEntry.outbox_id)
        .limit(limit)
        .with_for_update(skip_locked=True)
    )
    return [_outbox_to_dto(row) for row in rows]


def mark_outbox_dispatched(
    session: Session,
    *,
    outbox_id: str,
    environment: ExecutionEnvironment,
    dispatched_at: str,
) -> OutboxEntryDTO:
    """Mark an outbox entry dispatched idempotently; fail closed on conflicts."""
    canonical_dispatched = _canonical_ts(dispatched_at)
    entry = session.scalars(
        select(OutboxEntry).where(OutboxEntry.outbox_id == outbox_id).with_for_update()
    ).first()
    if entry is None:
        raise OutboxConflictError(f"outbox entry not found: {outbox_id!r}")
    if entry.environment != environment:
        raise OutboxConflictError(
            f"outbox entry {outbox_id!r} does not belong to environment {environment!r}"
        )
    if entry.status == "dead_letter":
        raise OutboxConflictError(
            f"outbox entry {outbox_id!r} is in dead_letter status"
        )
    if entry.status == "dispatched":
        if (
            entry.dispatched_at is not None
            and _format_utc(entry.dispatched_at) == canonical_dispatched
        ):
            return _outbox_to_dto(entry)
        raise OutboxConflictError(
            f"outbox entry {outbox_id!r} already dispatched at a different timestamp"
        )
    entry.status = "dispatched"
    entry.dispatched_at = _parse_utc(canonical_dispatched)
    entry.last_error = None
    session.flush()
    return _outbox_to_dto(entry)


def mark_outbox_failed(
    session: Session,
    *,
    outbox_id: str,
    environment: ExecutionEnvironment,
    error_message: str,
    max_attempts: int = 5,
) -> OutboxEntryDTO:
    """Record a failed dispatch attempt and transition to dead_letter at max_attempts."""
    if max_attempts < 1:
        raise ValueError("max_attempts must be >= 1")
    entry = session.scalars(
        select(OutboxEntry).where(OutboxEntry.outbox_id == outbox_id).with_for_update()
    ).first()
    if entry is None:
        raise OutboxConflictError(f"outbox entry not found: {outbox_id!r}")
    if entry.environment != environment:
        raise OutboxConflictError(
            f"outbox entry {outbox_id!r} does not belong to environment {environment!r}"
        )
    if entry.status == "dispatched":
        raise OutboxConflictError(
            f"cannot mark dispatched outbox entry {outbox_id!r} as failed"
        )
    if entry.status == "dead_letter":
        raise OutboxConflictError(
            f"outbox entry {outbox_id!r} is in dead_letter status"
        )
    if len(error_message) > _MAX_LAST_ERROR_LEN:
        raise ValueError(f"error_message exceeds max length {_MAX_LAST_ERROR_LEN}")
    entry.attempt_count += 1
    entry.last_error = error_message
    if entry.attempt_count >= max_attempts:
        entry.status = "dead_letter"
    session.flush()
    return _outbox_to_dto(entry)
