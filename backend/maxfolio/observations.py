"""Immutable bitemporal observations, linked corrections, and rebuildable views (M02b)."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, date, datetime
from typing import Final, Literal, Self

from maxfolio_native import AccountId, EventId, ObservationId, SnapshotId, Timestamp
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import delete, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.clocks import BiTemporalStampDTO
from maxfolio.db import (
    DataManifest,
    Observation,
    ObservationProjection,
    ObservationSnapshot,
)

EventClass = Literal[
    "market_observation",
    "income",
    "internal_transfer",
    "external_flow",
    "adjustment",
]

DEFAULT_PROJECTION_NAME: Final[str] = "current_view"
_SHA256_RE: Final[re.Pattern[str]] = re.compile(r"^[0-9a-f]{64}$")


class ObservationError(ValueError):
    """Base error for bitemporal observation and correction operations."""


class DuplicateConflictError(ObservationError):
    """Raised when an existing identity is reused with conflicting content."""


class CorrectionTargetError(ObservationError):
    """Raised when a correction references an invalid, missing, or conflicting target."""


class ProjectionIntegrityError(ObservationError):
    """Raised when correction chains contain cycles or dangling references."""


def _validate_sha256(value: str, field_name: str) -> str:
    if not _SHA256_RE.fullmatch(value):
        raise ValueError(f"{field_name} must be a 64-character lowercase SHA-256 hex")
    return value


def _parse_utc_datetime(raw: str) -> datetime:
    canonical = Timestamp(raw).to_rfc3339()
    return datetime.fromisoformat(canonical.replace("Z", "+00:00")).astimezone(UTC)


def _format_utc_datetime(value: datetime) -> str:
    utc = (
        value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
    )
    return Timestamp(utc.isoformat().replace("+00:00", "Z")).to_rfc3339()


def _timestamp_sort_key(raw: str) -> int:
    return Timestamp(raw).as_unix_nanos()


def canonical_fingerprint(payload: Mapping[str, object]) -> str:
    """Compute a deterministic SHA-256 hex digest of a JSON-compatible mapping."""
    encoded = json.dumps(
        dict(payload),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class DataManifestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    manifest_hash: str
    release_version: str
    dependency_lock_hash: str
    data_source_version: str
    created_at: str

    @model_validator(mode="after")
    def _validate(self) -> Self:
        _validate_sha256(self.manifest_hash, "manifest_hash")
        _validate_sha256(self.dependency_lock_hash, "dependency_lock_hash")
        if not self.release_version.strip():
            raise ValueError("release_version must be non-empty")
        if not self.data_source_version.strip():
            raise ValueError("data_source_version must be non-empty")
        object.__setattr__(self, "created_at", Timestamp(self.created_at).to_rfc3339())
        return self


class ObservationInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    observation_id: str
    event_id: str
    provider: str
    account_id: str
    external_event_id: str
    event_class: EventClass
    stamp: BiTemporalStampDTO
    manifest_hash: str
    payload: dict[str, object]
    published_at: str | None = None
    local_trade_date: date | None = None
    corrects_observation_id: str | None = None

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self, "observation_id", ObservationId(self.observation_id).value
        )
        object.__setattr__(self, "event_id", EventId(self.event_id).value)
        object.__setattr__(self, "account_id", AccountId(self.account_id).value)
        if not self.provider.strip():
            raise ValueError("provider must be non-empty")
        if not self.external_event_id.strip():
            raise ValueError("external_event_id must be non-empty")
        _validate_sha256(self.manifest_hash, "manifest_hash")
        if self.published_at is not None:
            object.__setattr__(
                self, "published_at", Timestamp(self.published_at).to_rfc3339()
            )
        if self.corrects_observation_id is not None:
            canonical_target = ObservationId(self.corrects_observation_id).value
            if canonical_target == self.observation_id:
                raise ValueError("observation cannot correct itself")
            object.__setattr__(self, "corrects_observation_id", canonical_target)
        # Validate payload is strictly canonicalizable JSON without NaN/Infinity.
        canonical_fingerprint(self.payload)
        return self


class ObservationRecordDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    observation_id: str
    event_id: str
    provider: str
    account_id: str
    external_event_id: str
    source_fingerprint: str
    event_class: EventClass
    stamp: BiTemporalStampDTO
    published_at: str | None = None
    local_trade_date: date | None = None
    corrects_observation_id: str | None = None
    payload: dict[str, object]
    manifest_hash: str


class ViewDiffEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    root_observation_id: str
    before: ObservationRecordDTO
    after: ObservationRecordDTO


class ViewComparisonDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    baseline_known_at: str
    comparison_known_at: str
    added: tuple[ObservationRecordDTO, ...]
    corrected: tuple[ViewDiffEntryDTO, ...]
    removed: tuple[ObservationRecordDTO, ...]
    unchanged: tuple[ObservationRecordDTO, ...]


class ObservationSnapshotDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    snapshot_id: str
    content_hash: str
    as_of_known_at: str
    effective_start: str | None = None
    effective_end: str | None = None
    manifest_hash: str
    observation_ids: tuple[str, ...]
    created_at: str


def _resolve_root_id(
    observation_id: str,
    links: Mapping[str, str | None],
) -> str:
    visited: set[str] = set()
    current = observation_id
    while True:
        if current in visited:
            raise ProjectionIntegrityError(
                f"correction cycle detected involving {current!r}"
            )
        visited.add(current)
        parent = links.get(current)
        if parent is None:
            return current
        if parent not in links:
            raise ProjectionIntegrityError(
                f"missing correction target {parent!r} for observation {current!r}"
            )
        current = parent


def _select_chain_heads(
    records: Sequence[ObservationRecordDTO],
) -> dict[str, ObservationRecordDTO]:
    by_id: dict[str, ObservationRecordDTO] = {}
    for rec in records:
        if rec.observation_id not in by_id:
            by_id[rec.observation_id] = rec
    links: dict[str, str | None] = {
        rec_id: rec.corrects_observation_id for rec_id, rec in by_id.items()
    }
    superseded: set[str] = {parent for parent in links.values() if parent is not None}

    root_by_id: dict[str, str] = {
        rec_id: _resolve_root_id(rec_id, links) for rec_id in by_id
    }

    roots: dict[str, ObservationRecordDTO] = {}
    for rec in sorted(
        (item for item in by_id.values() if item.observation_id not in superseded),
        key=lambda item: (
            _timestamp_sort_key(item.stamp.known_at),
            item.observation_id,
        ),
    ):
        root_id = root_by_id[rec.observation_id]
        if root_id in roots:
            raise ProjectionIntegrityError(
                f"forked correction chain detected for root {root_id!r}"
            )
        roots[root_id] = rec
    return roots


def resolve_view_records(
    records: Sequence[ObservationRecordDTO],
    *,
    as_of_known_at: str,
    effective_start: str | None = None,
    effective_end: str | None = None,
    event_class: EventClass | None = None,
) -> list[ObservationRecordDTO]:
    """Resolve bitemporal correction chains as known at ``as_of_known_at``."""
    cutoff_nanos = _timestamp_sort_key(as_of_known_at)
    start_nanos = (
        _timestamp_sort_key(effective_start) if effective_start is not None else None
    )
    end_nanos = (
        _timestamp_sort_key(effective_end) if effective_end is not None else None
    )

    available = [
        rec
        for rec in records
        if _timestamp_sort_key(rec.stamp.known_at) <= cutoff_nanos
    ]
    heads = _select_chain_heads(available)

    result: list[ObservationRecordDTO] = []
    for rec in heads.values():
        eff_nanos = _timestamp_sort_key(rec.stamp.effective_at)
        if start_nanos is not None and eff_nanos < start_nanos:
            continue
        if end_nanos is not None and eff_nanos > end_nanos:
            continue
        if event_class is not None and rec.event_class != event_class:
            continue
        result.append(rec)

    result.sort(
        key=lambda item: (
            _timestamp_sort_key(item.stamp.effective_at),
            _timestamp_sort_key(item.stamp.known_at),
            item.observation_id,
        )
    )
    return result


def diff_views(
    baseline: Sequence[ObservationRecordDTO],
    comparison: Sequence[ObservationRecordDTO],
    *,
    baseline_known_at: str,
    comparison_known_at: str,
    chain_links: Mapping[str, str | None] | None = None,
) -> ViewComparisonDTO:
    """Compare two resolved views keyed by each observation's root identity.

    Pass ``chain_links`` (as ``compare_views`` does) when comparing views that
    may differ by multi-hop corrections whose intermediate links are absent from
    both ``baseline`` and ``comparison``.
    """
    links: dict[str, str | None] = {}
    for rec in baseline:
        links[rec.observation_id] = rec.corrects_observation_id
    for rec in comparison:
        links[rec.observation_id] = rec.corrects_observation_id
    if chain_links is not None:
        for obs_id, parent_id in chain_links.items():
            links[obs_id] = parent_id
            if parent_id is not None and parent_id not in links:
                links[parent_id] = None

    base_by_root = {
        _resolve_root_id(rec.observation_id, links): rec for rec in baseline
    }
    cmp_by_root = {
        _resolve_root_id(rec.observation_id, links): rec for rec in comparison
    }

    added: list[ObservationRecordDTO] = []
    corrected: list[ViewDiffEntryDTO] = []
    removed: list[ObservationRecordDTO] = []
    unchanged: list[ObservationRecordDTO] = []

    for root_id in sorted(base_by_root.keys() | cmp_by_root.keys()):
        before = base_by_root.get(root_id)
        after = cmp_by_root.get(root_id)
        if before is None and after is not None:
            added.append(after)
        elif before is not None and after is None:
            removed.append(before)
        elif before is not None and after is not None:
            if before.observation_id == after.observation_id:
                unchanged.append(after)
            else:
                corrected.append(
                    ViewDiffEntryDTO(
                        root_observation_id=root_id,
                        before=before,
                        after=after,
                    )
                )

    return ViewComparisonDTO(
        baseline_known_at=Timestamp(baseline_known_at).to_rfc3339(),
        comparison_known_at=Timestamp(comparison_known_at).to_rfc3339(),
        added=tuple(added),
        corrected=tuple(corrected),
        removed=tuple(removed),
        unchanged=tuple(unchanged),
    )


def _observation_to_dto(row: Observation) -> ObservationRecordDTO:
    event_class: EventClass
    match row.event_class:
        case "market_observation":
            event_class = "market_observation"
        case "income":
            event_class = "income"
        case "internal_transfer":
            event_class = "internal_transfer"
        case "external_flow":
            event_class = "external_flow"
        case "adjustment":
            event_class = "adjustment"
        case other:
            raise ProjectionIntegrityError(f"unknown event_class in DB: {other!r}")

    return ObservationRecordDTO(
        observation_id=row.observation_id,
        event_id=row.event_id,
        provider=row.provider,
        account_id=row.account_id,
        external_event_id=row.external_event_id,
        source_fingerprint=row.source_fingerprint,
        event_class=event_class,
        stamp=BiTemporalStampDTO(
            effective_at=_format_utc_datetime(row.effective_at),
            known_at=_format_utc_datetime(row.known_at),
        ),
        published_at=(
            _format_utc_datetime(row.published_at)
            if row.published_at is not None
            else None
        ),
        local_trade_date=row.local_trade_date,
        corrects_observation_id=row.corrects_observation_id,
        payload=dict(row.payload),
        manifest_hash=row.manifest_hash,
    )


def _manifest_to_dto(row: DataManifest) -> DataManifestDTO:
    return DataManifestDTO(
        manifest_hash=row.manifest_hash,
        release_version=row.release_version,
        dependency_lock_hash=row.dependency_lock_hash,
        data_source_version=row.data_source_version,
        created_at=_format_utc_datetime(row.created_at),
    )


def _snapshot_to_dto(row: ObservationSnapshot) -> ObservationSnapshotDTO:
    return ObservationSnapshotDTO(
        snapshot_id=row.snapshot_id,
        content_hash=row.content_hash,
        as_of_known_at=_format_utc_datetime(row.as_of_known_at),
        effective_start=(
            _format_utc_datetime(row.effective_start)
            if row.effective_start is not None
            else None
        ),
        effective_end=(
            _format_utc_datetime(row.effective_end)
            if row.effective_end is not None
            else None
        ),
        manifest_hash=row.manifest_hash,
        observation_ids=tuple(row.observation_ids),
        created_at=_format_utc_datetime(row.created_at),
    )


def register_manifest(session: Session, dto: DataManifestDTO) -> DataManifestDTO:
    """Register a pinned data manifest idempotently, failing closed on hash mismatch."""
    existing = session.get(DataManifest, dto.manifest_hash)
    if existing is not None:
        existing_dto = _manifest_to_dto(existing)
        if existing_dto != dto:
            raise DuplicateConflictError(
                f"manifest_hash {dto.manifest_hash} already registered with different metadata"
            )
        return existing_dto

    row = DataManifest(
        manifest_hash=dto.manifest_hash,
        release_version=dto.release_version,
        dependency_lock_hash=dto.dependency_lock_hash,
        data_source_version=dto.data_source_version,
        created_at=_parse_utc_datetime(dto.created_at),
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        concurrent = session.get(DataManifest, dto.manifest_hash)
        if concurrent is not None:
            concurrent_dto = _manifest_to_dto(concurrent)
            if concurrent_dto != dto:
                raise DuplicateConflictError(
                    f"manifest_hash {dto.manifest_hash} already registered with different metadata"
                ) from exc
            return concurrent_dto
        raise
    return dto


def _find_root_observation_id(session: Session, observation_id: str) -> str:
    visited: set[str] = set()
    current = observation_id
    while True:
        if current in visited:
            raise ProjectionIntegrityError(
                f"correction cycle detected involving {current!r}"
            )
        visited.add(current)
        row = session.get(Observation, current)
        if row is None:
            raise ProjectionIntegrityError(f"missing observation {current!r}")
        if row.corrects_observation_id is None:
            return row.observation_id
        current = row.corrects_observation_id


def _upsert_projection_row(
    session: Session,
    *,
    projection_name: str,
    root_observation_id: str,
    record: ObservationRecordDTO,
) -> None:
    stmt = pg_insert(ObservationProjection).values(
        projection_name=projection_name,
        root_observation_id=root_observation_id,
        effective_observation_id=record.observation_id,
        effective_at=_parse_utc_datetime(record.stamp.effective_at),
        known_at=_parse_utc_datetime(record.stamp.known_at),
        event_class=record.event_class,
        source_fingerprint=record.source_fingerprint,
        payload=dict(record.payload),
        manifest_hash=record.manifest_hash,
    )
    stmt = stmt.on_conflict_do_update(
        index_elements=["projection_name", "root_observation_id"],
        set_={
            "effective_observation_id": stmt.excluded.effective_observation_id,
            "effective_at": stmt.excluded.effective_at,
            "known_at": stmt.excluded.known_at,
            "event_class": stmt.excluded.event_class,
            "source_fingerprint": stmt.excluded.source_fingerprint,
            "payload": stmt.excluded.payload,
            "manifest_hash": stmt.excluded.manifest_hash,
        },
    )
    session.execute(stmt)


def _constraint_name(exc: IntegrityError) -> str | None:
    orig: object = exc.orig
    diag: object = getattr(orig, "diag", None)
    name: object = getattr(diag, "constraint_name", None)
    return name if isinstance(name, str) else None


def append_observation(
    session: Session,
    dto: ObservationInputDTO,
    *,
    projection_name: str = DEFAULT_PROJECTION_NAME,
) -> ObservationRecordDTO:
    """Append an immutable observation or linked correction and update projection atomically."""
    fingerprint = canonical_fingerprint(dto.payload)

    existing = session.scalars(
        select(Observation).where(
            or_(
                Observation.observation_id == dto.observation_id,
                Observation.event_id == dto.event_id,
                (
                    (Observation.provider == dto.provider)
                    & (Observation.account_id == dto.account_id)
                    & (Observation.external_event_id == dto.external_event_id)
                ),
            )
        )
    ).first()
    if existing is not None:
        if (
            existing.observation_id == dto.observation_id
            and existing.event_id == dto.event_id
            and existing.provider == dto.provider
            and existing.account_id == dto.account_id
            and existing.external_event_id == dto.external_event_id
            and existing.source_fingerprint == fingerprint
            and existing.event_class == dto.event_class
            and existing.corrects_observation_id == dto.corrects_observation_id
            and existing.manifest_hash == dto.manifest_hash
            and _format_utc_datetime(existing.effective_at) == dto.stamp.effective_at
            and _format_utc_datetime(existing.known_at) == dto.stamp.known_at
            and (
                _format_utc_datetime(existing.published_at)
                if existing.published_at is not None
                else None
            )
            == dto.published_at
            and existing.local_trade_date == dto.local_trade_date
        ):
            return _observation_to_dto(existing)
        raise DuplicateConflictError(
            f"conflicting observation identity for event_id={dto.event_id!r}"
        )

    root_observation_id = dto.observation_id
    if dto.corrects_observation_id is not None:
        target = session.scalars(
            select(Observation)
            .where(Observation.observation_id == dto.corrects_observation_id)
            .with_for_update()
        ).first()
        if target is None:
            raise CorrectionTargetError(
                f"correction target not found: {dto.corrects_observation_id!r}"
            )
        if target.provider != dto.provider or target.account_id != dto.account_id:
            raise CorrectionTargetError(
                "correction must match target provider and account_id"
            )
        if _timestamp_sort_key(dto.stamp.known_at) < _timestamp_sort_key(
            _format_utc_datetime(target.known_at)
        ):
            raise CorrectionTargetError(
                "correction known_at cannot be before target known_at"
            )
        prior_correction = session.scalars(
            select(Observation.observation_id).where(
                Observation.corrects_observation_id == dto.corrects_observation_id
            )
        ).first()
        if prior_correction is not None:
            raise CorrectionTargetError(
                f"target {dto.corrects_observation_id!r} already has a correction ({prior_correction!r})"
            )
        root_observation_id = _find_root_observation_id(
            session, dto.corrects_observation_id
        )

    row = Observation(
        observation_id=dto.observation_id,
        event_id=dto.event_id,
        provider=dto.provider,
        account_id=dto.account_id,
        external_event_id=dto.external_event_id,
        source_fingerprint=fingerprint,
        event_class=dto.event_class,
        effective_at=_parse_utc_datetime(dto.stamp.effective_at),
        known_at=_parse_utc_datetime(dto.stamp.known_at),
        published_at=(
            _parse_utc_datetime(dto.published_at)
            if dto.published_at is not None
            else None
        ),
        local_trade_date=dto.local_trade_date,
        corrects_observation_id=dto.corrects_observation_id,
        payload=dict(dto.payload),
        manifest_hash=dto.manifest_hash,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        constraint = _constraint_name(exc)
        detail = str(exc.orig)
        if constraint == "uq_observations_single_correction" or (
            constraint is None and "uq_observations_single_correction" in detail
        ):
            raise CorrectionTargetError(
                f"target {dto.corrects_observation_id!r} already has a correction"
            ) from exc
        identity_constraints = {
            "uq_observations_event_id",
            "uq_observations_source_event",
            "observations_pkey",
        }
        if constraint in identity_constraints or (
            constraint is None and any(name in detail for name in identity_constraints)
        ):
            raise DuplicateConflictError(
                f"conflicting observation identity for event_id={dto.event_id!r}"
            ) from exc
        raise

    record = _observation_to_dto(row)
    _upsert_projection_row(
        session,
        projection_name=projection_name,
        root_observation_id=root_observation_id,
        record=record,
    )
    session.flush()
    return record


def query_view(
    session: Session,
    *,
    as_of_known_at: str,
    effective_start: str | None = None,
    effective_end: str | None = None,
    event_class: EventClass | None = None,
) -> list[ObservationRecordDTO]:
    """Query the resolved observation view as known at ``as_of_known_at``."""
    cutoff = _parse_utc_datetime(as_of_known_at)
    rows = session.scalars(
        select(Observation).where(Observation.known_at <= cutoff)
    ).all()
    records = [_observation_to_dto(row) for row in rows]
    return resolve_view_records(
        records,
        as_of_known_at=as_of_known_at,
        effective_start=effective_start,
        effective_end=effective_end,
        event_class=event_class,
    )


def compare_views(
    session: Session,
    *,
    baseline_known_at: str,
    comparison_known_at: str,
    effective_start: str | None = None,
    effective_end: str | None = None,
    event_class: EventClass | None = None,
) -> ViewComparisonDTO:
    """Compare two as-of views backed by persisted observation history."""
    max_cutoff = max(
        _parse_utc_datetime(baseline_known_at),
        _parse_utc_datetime(comparison_known_at),
    )
    rows = session.scalars(
        select(Observation).where(Observation.known_at <= max_cutoff)
    ).all()
    records = [_observation_to_dto(row) for row in rows]
    chain_links = {rec.observation_id: rec.corrects_observation_id for rec in records}
    baseline = resolve_view_records(
        records,
        as_of_known_at=baseline_known_at,
        effective_start=effective_start,
        effective_end=effective_end,
        event_class=event_class,
    )
    comparison = resolve_view_records(
        records,
        as_of_known_at=comparison_known_at,
        effective_start=effective_start,
        effective_end=effective_end,
        event_class=event_class,
    )
    return diff_views(
        baseline,
        comparison,
        baseline_known_at=baseline_known_at,
        comparison_known_at=comparison_known_at,
        chain_links=chain_links,
    )


def rebuild_projections(
    session: Session,
    *,
    projection_name: str = DEFAULT_PROJECTION_NAME,
) -> int:
    """Rebuild the disposable projection table deterministically from ``observations``."""
    session.execute(
        delete(ObservationProjection).where(
            ObservationProjection.projection_name == projection_name
        )
    )
    rows = session.scalars(select(Observation)).all()
    records = [_observation_to_dto(row) for row in rows]
    heads = _select_chain_heads(records)
    for root_id in sorted(heads.keys()):
        _upsert_projection_row(
            session,
            projection_name=projection_name,
            root_observation_id=root_id,
            record=heads[root_id],
        )
    session.flush()
    return len(heads)


def capture_observation_snapshot(
    session: Session,
    *,
    snapshot_id: str,
    as_of_known_at: str,
    manifest_hash: str,
    created_at: str,
    effective_start: str | None = None,
    effective_end: str | None = None,
) -> ObservationSnapshotDTO:
    """Persist a content-addressed snapshot of the resolved observation view.

    When an identical canonical ``content_hash`` already exists, the existing
    snapshot DTO (including its original ``snapshot_id`` and ``created_at``) is
    returned without inserting a duplicate row.
    """
    canonical_snapshot_id = SnapshotId(snapshot_id).value
    canonical_as_of = Timestamp(as_of_known_at).to_rfc3339()
    canonical_start = (
        Timestamp(effective_start).to_rfc3339() if effective_start is not None else None
    )
    canonical_end = (
        Timestamp(effective_end).to_rfc3339() if effective_end is not None else None
    )
    canonical_created_at = Timestamp(created_at).to_rfc3339()
    _validate_sha256(manifest_hash, "manifest_hash")

    view = query_view(
        session,
        as_of_known_at=canonical_as_of,
        effective_start=canonical_start,
        effective_end=canonical_end,
    )
    obs_ids = [rec.observation_id for rec in view]
    content_hash = canonical_fingerprint(
        {
            "as_of_known_at": canonical_as_of,
            "effective_start": canonical_start,
            "effective_end": canonical_end,
            "manifest_hash": manifest_hash,
            "observation_ids": obs_ids,
        }
    )

    existing = session.scalars(
        select(ObservationSnapshot).where(
            ObservationSnapshot.content_hash == content_hash
        )
    ).first()
    if existing is not None:
        return _snapshot_to_dto(existing)

    row = ObservationSnapshot(
        snapshot_id=canonical_snapshot_id,
        content_hash=content_hash,
        as_of_known_at=_parse_utc_datetime(canonical_as_of),
        effective_start=(
            _parse_utc_datetime(canonical_start)
            if canonical_start is not None
            else None
        ),
        effective_end=(
            _parse_utc_datetime(canonical_end) if canonical_end is not None else None
        ),
        manifest_hash=manifest_hash,
        observation_ids=obs_ids,
        created_at=_parse_utc_datetime(canonical_created_at),
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        constraint = _constraint_name(exc)
        detail = str(exc.orig)
        if constraint == "uq_observation_snapshots_content_hash" or (
            constraint is None and "uq_observation_snapshots_content_hash" in detail
        ):
            concurrent = session.scalars(
                select(ObservationSnapshot).where(
                    ObservationSnapshot.content_hash == content_hash
                )
            ).first()
            if concurrent is not None:
                return _snapshot_to_dto(concurrent)
        if constraint == "observation_snapshots_pkey" or (
            constraint is None and "observation_snapshots_pkey" in detail
        ):
            raise DuplicateConflictError(
                f"snapshot_id {canonical_snapshot_id!r} already exists with different content"
            ) from exc
        raise
    return _snapshot_to_dto(row)
