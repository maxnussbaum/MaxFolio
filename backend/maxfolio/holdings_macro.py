"""Holdings look-through ingestion, cycle-safe resolution, configurable macro series,
and bitemporal macro vintage queries (M07c: Q218, Q219, Q226-Q228, Q240).
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import (
    DataManifest,
    HoldingsEntry,
    HoldingsSnapshot,
    Instrument,
    MacroObservation,
    MacroSeriesDefinition,
    MarketDataProvider,
    PriceRetentionPolicy,
)
from maxfolio.price_ingestion import RetentionDeniedError


def _is_unique_violation(exc: IntegrityError) -> bool:
    """Return True only for UNIQUE / PRIMARY KEY violations, never FK/CHECK/NOT NULL."""
    orig: object = getattr(exc, "orig", None)
    if orig is not None:
        sqlstate: object = getattr(orig, "sqlstate", None) or getattr(
            orig, "pgcode", None
        )
        if sqlstate is None:
            diag: object = getattr(orig, "diag", None)
            if diag is not None:
                sqlstate = getattr(diag, "sqlstate", None)
        if sqlstate is not None:
            return str(sqlstate) == "23505"
        code: object = getattr(orig, "sqlite_errorcode", None)
        if code is not None and isinstance(code, int):
            return code in (1555, 2067)
    msg = str(exc).upper()
    return "UNIQUE CONSTRAINT" in msg or "PRIMARY KEY" in msg or "DUPLICATE KEY" in msg


MacroSeriesKind = Literal[
    "economic_indicator", "yield_curve_point", "credit_spread", "financing_rate"
]
MacroFrequency = Literal[
    "daily", "weekly", "monthly", "quarterly", "annual", "event_driven"
]
VintageMode = Literal["first_release", "latest_as_of", "full_history"]
MacroReleaseKind = Literal["first_release", "revised"]


class HoldingsMacroServiceError(ValueError):
    """Base validation/domain error for holdings and macro operations."""


class HoldingsCycleError(HoldingsMacroServiceError):
    """Raised when recursive holdings look-through encounters a cycle."""


class HoldingsMacroNotFoundError(HoldingsMacroServiceError):
    """Raised when a referenced instrument, provider, or macro series does not exist."""


class HoldingsMacroConflictError(HoldingsMacroServiceError):
    """Raised on conflicting immutable identifiers or content hashes."""


def _parse_utc(raw: str) -> datetime:
    import maxfolio_native

    canonical = maxfolio_native.Timestamp(raw).to_rfc3339()
    return datetime.fromisoformat(canonical.replace("Z", "+00:00")).astimezone(UTC)


def _format_utc(value: datetime) -> str:
    import maxfolio_native

    utc = (
        value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
    )
    return maxfolio_native.Timestamp(
        utc.isoformat().replace("+00:00", "Z")
    ).to_rfc3339()


def _parse_decimal_str(raw: str, field_name: str) -> Decimal:
    try:
        val = Decimal(raw.strip())
    except (InvalidOperation, ValueError) as exc:
        raise HoldingsMacroServiceError(
            f"invalid decimal for {field_name}: {raw!r}"
        ) from exc
    if not val.is_finite():
        raise HoldingsMacroServiceError(
            f"invalid non-finite decimal for {field_name}: {raw!r}"
        )
    return val


def _sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _ensure_manifest(session: Session, manifest_hash: str, description: str) -> str:
    existing = session.get(DataManifest, manifest_hash)
    if existing is not None:
        return manifest_hash
    with session.begin_nested():
        try:
            session.add(
                DataManifest(
                    manifest_hash=manifest_hash,
                    release_version="0.1.0",
                    dependency_lock_hash=manifest_hash,
                    data_source_version=f"synthetic_m07c:{description}"[:128],
                    created_at=datetime.now(UTC),
                )
            )
            session.flush()
        except IntegrityError as exc:
            if not _is_unique_violation(exc):
                raise
    return manifest_hash


def check_export_allowed(
    session: Session,
    provider_id: str | None = None,
    as_of_date: str | None = None,
) -> None:
    """Fail-closed check against active `price_retention_policies.export_allowed`.

    If any active policy (matching `effective_from <= as_of_date <= effective_until`)
    for the target provider sets `export_allowed = False`, export is denied.
    """
    check_date = as_of_date or datetime.now(UTC).date().isoformat()
    stmt = select(PriceRetentionPolicy).where(
        PriceRetentionPolicy.effective_from <= check_date,
        (PriceRetentionPolicy.effective_until.is_(None))
        | (PriceRetentionPolicy.effective_until >= check_date),
    )
    if provider_id is not None:
        stmt = stmt.where(PriceRetentionPolicy.provider_id == provider_id)
    for policy in session.scalars(stmt).all():
        if not policy.export_allowed:
            raise RetentionDeniedError(
                f"export denied by retention policy {policy.policy_id} for provider {policy.provider_id}"
            )


def check_holdings_export_allowed(
    session: Session, parent_instrument_id: str | None = None
) -> None:
    """Check export permission only for providers owning the holdings rows to export."""
    stmt = select(HoldingsSnapshot.provider_id).distinct()
    if parent_instrument_id is not None:
        stmt = stmt.where(HoldingsSnapshot.parent_instrument_id == parent_instrument_id)
    for provider_id in session.scalars(stmt).all():
        check_export_allowed(session, provider_id=provider_id)


def check_macro_export_allowed(session: Session, series_id: str | None = None) -> None:
    """Check export permission only for providers owning the macro rows to export."""
    stmt = select(MacroObservation.provider_id).distinct()
    if series_id is not None:
        stmt = stmt.where(MacroObservation.series_id == series_id)
    for provider_id in session.scalars(stmt).all():
        check_export_allowed(session, provider_id=provider_id)


class HoldingEntryInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    child_instrument_id: str
    weight_str: str
    child_is_registered: bool = False
    asset_class: str | None = None
    sector: str | None = None
    region: str | None = None


class HoldingsSnapshotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot_id: str | None = None
    parent_instrument_id: str
    provider_id: str
    as_of_date: str
    disclosure_source: str
    effective_at: str
    published_at: str
    known_at: str
    reported_total_weight_str: str | None = None
    entries: list[HoldingEntryInput]
    manifest_hash: str | None = None
    is_synthetic: bool = True


class HoldingsSnapshotView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot_id: str
    parent_instrument_id: str
    provider_id: str
    as_of_date: str
    disclosure_source: str
    reported_total_weight_str: str
    disclosed_weight_str: str
    unknown_weight_str: str
    entry_count: int
    effective_at: str
    published_at: str
    known_at: str
    is_synthetic: bool
    content_hash: str
    entries: list[HoldingEntryInput]


class ResolvedLeafView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str
    weight_str: str
    asset_class: str | None = None
    sector: str | None = None
    region: str | None = None
    source_paths: list[list[str]]


class UndisclosedNodeView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str
    weight_str: str
    reason: str
    path: list[str]


class LookThroughResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    root_instrument_id: str
    as_of_known_at: str
    max_depth: int
    max_depth_reached: int
    leaf_exposures: list[ResolvedLeafView]
    disclosed_weight_str: str
    unknown_exposure_str: str
    total_weight_str: str
    undisclosed_nodes: list[UndisclosedNodeView]
    used_snapshot_ids: list[str]


class InstrumentHoldingsCoverageView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str
    has_disclosure: bool
    latest_as_of_date: str | None = None
    latest_known_at: str | None = None
    disclosed_weight_str: str
    unknown_weight_str: str
    snapshot_id: str | None = None


class HoldingsCoverageResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    as_of_known_at: str
    requested_count: int
    disclosed_count: int
    missing_count: int
    coverage_ratio_str: str
    instruments: list[InstrumentHoldingsCoverageView]


class MacroSeriesCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_id: str
    series_kind: MacroSeriesKind
    name: str
    unit: str
    frequency: MacroFrequency
    provider_id: str
    tenor_months: int | None = None
    reference_series_id: str | None = None
    currency: str | None = None
    known_at: str
    manifest_hash: str | None = None
    is_synthetic: bool = True


class MacroSeriesView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_id: str
    series_kind: MacroSeriesKind
    name: str
    unit: str
    frequency: MacroFrequency
    provider_id: str
    tenor_months: int | None = None
    reference_series_id: str | None = None
    currency: str | None = None
    known_at: str
    is_synthetic: bool
    content_hash: str


class MacroObservationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str | None = None
    series_id: str
    provider_id: str
    observation_period: str
    value_str: str
    revision_number: int = Field(ge=1)
    effective_at: str
    published_at: str
    known_at: str
    manifest_hash: str | None = None
    is_synthetic: bool = True


class MacroVintageView(BaseModel):
    model_config = ConfigDict(extra="forbid")

    observation_id: str
    series_id: str
    provider_id: str
    observation_period: str
    value_str: str
    revision_number: int
    release_kind: MacroReleaseKind
    is_revised: bool
    first_release_value_str: str
    delta_from_first_release_str: str
    effective_at: str
    published_at: str
    known_at: str
    is_synthetic: bool


class YieldCurvePointOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_id: str
    name: str
    tenor_months: int
    unit: str
    value_str: str
    revision_number: int
    release_kind: MacroReleaseKind
    is_revised: bool
    published_at: str
    known_at: str


class YieldCurveResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")

    curve_date: str
    as_of_known_at: str
    points: list[YieldCurvePointOut]


def _snapshot_to_view(
    snap: HoldingsSnapshot, entries: list[HoldingsEntry]
) -> HoldingsSnapshotView:
    return HoldingsSnapshotView(
        snapshot_id=snap.snapshot_id,
        parent_instrument_id=snap.parent_instrument_id,
        provider_id=snap.provider_id,
        as_of_date=snap.as_of_date,
        disclosure_source=snap.disclosure_source,
        reported_total_weight_str=snap.reported_total_weight_str,
        disclosed_weight_str=snap.disclosed_weight_str,
        unknown_weight_str=snap.unknown_weight_str,
        entry_count=snap.entry_count,
        effective_at=_format_utc(snap.effective_at),
        published_at=_format_utc(snap.published_at),
        known_at=_format_utc(snap.known_at),
        is_synthetic=snap.is_synthetic,
        content_hash=snap.content_hash,
        entries=[
            HoldingEntryInput(
                child_instrument_id=e.child_instrument_id,
                weight_str=e.weight_str,
                child_is_registered=e.child_is_registered,
                asset_class=e.asset_class,
                sector=e.sector,
                region=e.region,
            )
            for e in sorted(entries, key=lambda x: x.child_instrument_id)
        ],
    )


def ingest_holdings_snapshot(
    session: Session, payload: HoldingsSnapshotCreate
) -> HoldingsSnapshotView:
    """Validate via Rust core and idempotently persist an append-only holdings snapshot."""
    import maxfolio_native

    if session.get(Instrument, payload.parent_instrument_id) is None:
        raise HoldingsMacroNotFoundError(
            f"instrument not found: {payload.parent_instrument_id}"
        )
    if session.get(MarketDataProvider, payload.provider_id) is None:
        raise HoldingsMacroNotFoundError(f"provider not found: {payload.provider_id}")

    rust_input = payload.model_dump(exclude={"manifest_hash"})
    try:
        validated_json = maxfolio_native.validate_holdings_snapshot_json(
            json.dumps(rust_input)
        )
    except ValueError as exc:
        raise HoldingsMacroServiceError(str(exc)) from exc
    validated = cast(dict[str, object], json.loads(validated_json))
    content_hash = str(validated["content_hash"])
    snapshot_id = str(validated["snapshot_id"])

    existing_by_hash = session.scalar(
        select(HoldingsSnapshot).where(HoldingsSnapshot.content_hash == content_hash)
    )
    if existing_by_hash is not None:
        entries = list(
            session.scalars(
                select(HoldingsEntry).where(
                    HoldingsEntry.snapshot_id == existing_by_hash.snapshot_id
                )
            ).all()
        )
        return _snapshot_to_view(existing_by_hash, entries)

    existing_by_id = session.get(HoldingsSnapshot, snapshot_id)
    if existing_by_id is not None:
        raise HoldingsMacroConflictError(
            f"snapshot_id {snapshot_id} already exists with different content_hash"
        )

    manifest_hash = payload.manifest_hash or content_hash
    _ensure_manifest(session, manifest_hash, f"holdings snapshot {snapshot_id}")

    snap = HoldingsSnapshot(
        snapshot_id=snapshot_id,
        parent_instrument_id=str(validated["parent_instrument_id"]),
        provider_id=str(validated["provider_id"]),
        manifest_hash=manifest_hash,
        as_of_date=str(validated["as_of_date"]),
        disclosure_source=str(validated["disclosure_source"]),
        reported_total_weight_str=str(validated["reported_total_weight_str"]),
        disclosed_weight_str=str(validated["disclosed_weight_str"]),
        unknown_weight_str=str(validated["unknown_weight_str"]),
        entry_count=int(cast(int, validated["entry_count"])),
        effective_at=_parse_utc(str(validated["effective_at"])),
        published_at=_parse_utc(str(validated["published_at"])),
        known_at=_parse_utc(str(validated["known_at"])),
        is_synthetic=bool(validated["is_synthetic"]),
        content_hash=content_hash,
    )
    raw_entries = cast(list[dict[str, object]], validated["entries"])
    entry_rows: list[HoldingsEntry] = []
    for item in raw_entries:
        child_id = str(item["child_instrument_id"])
        entry_rows.append(
            HoldingsEntry(
                entry_id=f"hent_{_sha256_text(f'{snapshot_id}:{child_id}')[:16]}",
                snapshot_id=snapshot_id,
                child_instrument_id=child_id,
                child_is_registered=bool(item.get("child_is_registered", False)),
                weight_str=str(item["weight_str"]),
                asset_class=(
                    str(item["asset_class"])
                    if item.get("asset_class") is not None
                    else None
                ),
                sector=(
                    str(item["sector"]) if item.get("sector") is not None else None
                ),
                region=(
                    str(item["region"]) if item.get("region") is not None else None
                ),
            )
        )
    with session.begin_nested():
        try:
            session.add(snap)
            session.flush()
            session.add_all(entry_rows)
            session.flush()
        except IntegrityError as exc:
            if not _is_unique_violation(exc):
                raise
            existing = session.scalar(
                select(HoldingsSnapshot).where(
                    HoldingsSnapshot.content_hash == content_hash
                )
            )
            if existing is None:
                raise HoldingsMacroConflictError(
                    f"conflicting holdings snapshot for {snapshot_id}"
                ) from exc
            entries = list(
                session.scalars(
                    select(HoldingsEntry).where(
                        HoldingsEntry.snapshot_id == existing.snapshot_id
                    )
                ).all()
            )
            return _snapshot_to_view(existing, entries)
    return _snapshot_to_view(snap, entry_rows)


def _load_all_snapshot_payloads(
    session: Session, as_of_known_at: datetime | None = None
) -> list[dict[str, object]]:
    stmt = select(HoldingsSnapshot).order_by(
        HoldingsSnapshot.as_of_date,
        HoldingsSnapshot.known_at,
        HoldingsSnapshot.snapshot_id,
    )
    if as_of_known_at is not None:
        stmt = stmt.where(HoldingsSnapshot.known_at <= as_of_known_at)
    snaps = list(session.scalars(stmt).all())
    if not snaps:
        return []
    snap_ids = [s.snapshot_id for s in snaps]
    entries_by_snap: dict[str, list[dict[str, object]]] = {sid: [] for sid in snap_ids}
    for entry in session.scalars(
        select(HoldingsEntry)
        .where(HoldingsEntry.snapshot_id.in_(snap_ids))
        .order_by(HoldingsEntry.child_instrument_id)
    ).all():
        entries_by_snap[entry.snapshot_id].append(
            {
                "child_instrument_id": entry.child_instrument_id,
                "weight_str": entry.weight_str,
                "child_is_registered": entry.child_is_registered,
                "asset_class": entry.asset_class,
                "sector": entry.sector,
                "region": entry.region,
            }
        )
    return [
        {
            "snapshot_id": s.snapshot_id,
            "parent_instrument_id": s.parent_instrument_id,
            "provider_id": s.provider_id,
            "as_of_date": s.as_of_date,
            "disclosure_source": s.disclosure_source,
            "effective_at": _format_utc(s.effective_at),
            "published_at": _format_utc(s.published_at),
            "known_at": _format_utc(s.known_at),
            "reported_total_weight_str": s.reported_total_weight_str,
            "disclosed_weight_str": s.disclosed_weight_str,
            "unknown_weight_str": s.unknown_weight_str,
            "entry_count": s.entry_count,
            "entries": entries_by_snap[s.snapshot_id],
            "is_synthetic": s.is_synthetic,
            "content_hash": s.content_hash,
        }
        for s in snaps
    ]


def list_holdings_snapshots(
    session: Session,
    parent_instrument_id: str | None = None,
    as_of_known_at: str | None = None,
) -> list[HoldingsSnapshotView]:
    stmt = select(HoldingsSnapshot).order_by(
        HoldingsSnapshot.parent_instrument_id,
        HoldingsSnapshot.as_of_date,
        HoldingsSnapshot.known_at,
    )
    if parent_instrument_id is not None:
        stmt = stmt.where(HoldingsSnapshot.parent_instrument_id == parent_instrument_id)
    if as_of_known_at is not None:
        cutoff = _parse_utc(as_of_known_at)
        stmt = stmt.where(HoldingsSnapshot.known_at <= cutoff)
    snaps = list(session.scalars(stmt).all())
    if not snaps:
        return []
    snap_ids = [s.snapshot_id for s in snaps]
    entries_by_snap: dict[str, list[HoldingsEntry]] = {sid: [] for sid in snap_ids}
    for entry in session.scalars(
        select(HoldingsEntry).where(HoldingsEntry.snapshot_id.in_(snap_ids))
    ).all():
        entries_by_snap[entry.snapshot_id].append(entry)
    return [_snapshot_to_view(s, entries_by_snap[s.snapshot_id]) for s in snaps]


def resolve_holdings_look_through(
    session: Session,
    root_instrument_id: str,
    as_of_known_at: str | None = None,
    max_depth: int = 16,
) -> LookThroughResponse:
    """Resolve recursive fund holdings via Rust core; fail closed on cycles."""
    import maxfolio_native

    cutoff = as_of_known_at or _format_utc(datetime.now(UTC))
    cutoff_dt = _parse_utc(cutoff)
    snapshots = _load_all_snapshot_payloads(session, as_of_known_at=cutoff_dt)
    try:
        raw_json = maxfolio_native.resolve_look_through_json(
            root_instrument_id,
            json.dumps(snapshots),
            cutoff,
            max_depth,
        )
    except ValueError as exc:
        msg = str(exc)
        if "cycle detected" in msg:
            raise HoldingsCycleError(msg) from exc
        raise HoldingsMacroServiceError(msg) from exc
    return LookThroughResponse.model_validate(json.loads(raw_json))


def get_holdings_coverage(
    session: Session,
    instrument_ids: list[str],
    as_of_known_at: str | None = None,
) -> HoldingsCoverageResponse:
    import maxfolio_native

    cutoff = as_of_known_at or _format_utc(datetime.now(UTC))
    cutoff_dt = _parse_utc(cutoff)
    snapshots = _load_all_snapshot_payloads(session, as_of_known_at=cutoff_dt)
    try:
        raw_json = maxfolio_native.compute_holdings_coverage_json(
            json.dumps(instrument_ids),
            json.dumps(snapshots),
            cutoff,
        )
    except ValueError as exc:
        raise HoldingsMacroServiceError(str(exc)) from exc
    return HoldingsCoverageResponse.model_validate(json.loads(raw_json))


def _series_to_view(row: MacroSeriesDefinition) -> MacroSeriesView:
    return MacroSeriesView(
        series_id=row.series_id,
        series_kind=cast(MacroSeriesKind, row.series_kind),
        name=row.name,
        unit=row.unit,
        frequency=cast(MacroFrequency, row.frequency),
        provider_id=row.provider_id,
        tenor_months=row.tenor_months,
        reference_series_id=row.reference_series_id,
        currency=row.currency,
        known_at=_format_utc(row.known_at),
        is_synthetic=row.is_synthetic,
        content_hash=row.content_hash,
    )


def register_macro_series(
    session: Session, payload: MacroSeriesCreate
) -> MacroSeriesView:
    """Validate via Rust core and idempotently persist a macro series definition."""
    import maxfolio_native

    if session.get(MarketDataProvider, payload.provider_id) is None:
        raise HoldingsMacroNotFoundError(f"provider not found: {payload.provider_id}")

    rust_input = payload.model_dump(exclude={"manifest_hash"})
    try:
        validated_json = maxfolio_native.validate_macro_series_json(
            json.dumps(rust_input)
        )
    except ValueError as exc:
        raise HoldingsMacroServiceError(str(exc)) from exc
    validated = cast(dict[str, object], json.loads(validated_json))
    series_id = str(validated["series_id"])
    content_hash = str(validated["content_hash"])

    existing = session.get(MacroSeriesDefinition, series_id)
    if existing is not None:
        if existing.content_hash == content_hash:
            return _series_to_view(existing)
        raise HoldingsMacroConflictError(
            f"macro series {series_id} already exists with different content_hash"
        )

    manifest_hash = payload.manifest_hash or content_hash
    _ensure_manifest(session, manifest_hash, f"macro series {series_id}")

    row = MacroSeriesDefinition(
        series_id=series_id,
        series_kind=str(validated["series_kind"]),
        name=str(validated["name"]),
        unit=str(validated["unit"]),
        frequency=str(validated["frequency"]),
        provider_id=str(validated["provider_id"]),
        manifest_hash=manifest_hash,
        tenor_months=(
            int(cast(int, validated["tenor_months"]))
            if validated.get("tenor_months") is not None
            else None
        ),
        reference_series_id=(
            str(validated["reference_series_id"])
            if validated.get("reference_series_id") is not None
            else None
        ),
        currency=(
            str(validated["currency"])
            if validated.get("currency") is not None
            else None
        ),
        is_synthetic=bool(validated["is_synthetic"]),
        content_hash=content_hash,
        known_at=_parse_utc(str(validated["known_at"])),
    )
    with session.begin_nested():
        try:
            session.add(row)
            session.flush()
        except IntegrityError as exc:
            if not _is_unique_violation(exc):
                raise
            existing = session.get(MacroSeriesDefinition, series_id)
            if existing is not None and existing.content_hash == content_hash:
                return _series_to_view(existing)
            raise HoldingsMacroConflictError(
                f"conflicting macro series definition for {series_id}"
            ) from exc
    return _series_to_view(row)


def list_macro_series(
    session: Session, series_kind: MacroSeriesKind | None = None
) -> list[MacroSeriesView]:
    stmt = select(MacroSeriesDefinition).order_by(MacroSeriesDefinition.series_id)
    if series_kind is not None:
        stmt = stmt.where(MacroSeriesDefinition.series_kind == series_kind)
    return [_series_to_view(r) for r in session.scalars(stmt).all()]


def ingest_macro_observation(
    session: Session, payload: MacroObservationCreate
) -> MacroVintageView:
    """Persist an append-only macro observation distinguishing first release from revisions."""
    if session.get(MacroSeriesDefinition, payload.series_id) is None:
        raise HoldingsMacroNotFoundError(f"macro series not found: {payload.series_id}")
    if session.get(MarketDataProvider, payload.provider_id) is None:
        raise HoldingsMacroNotFoundError(f"provider not found: {payload.provider_id}")

    val = _parse_decimal_str(payload.value_str, "value_str")
    val_clean = format(val.normalize(), "f")
    eff = _parse_utc(payload.effective_at)
    pub = _parse_utc(payload.published_at)
    known = _parse_utc(payload.known_at)
    period = payload.observation_period.strip()
    if not period:
        raise HoldingsMacroServiceError("observation_period must not be empty")
    if len(period) < 4 or not (period[:4].isdigit() and period[:4].isascii()):
        raise HoldingsMacroServiceError(
            f"observation_period must start with YYYY: {period!r}"
        )
    partition_year = int(period[:4])

    release_kind: MacroReleaseKind = (
        "first_release" if payload.revision_number == 1 else "revised"
    )
    canonical = json.dumps(
        {
            "series_id": payload.series_id,
            "provider_id": payload.provider_id,
            "observation_period": period,
            "value_str": val_clean,
            "revision_number": payload.revision_number,
            "effective_at": _format_utc(eff),
            "published_at": _format_utc(pub),
            "known_at": _format_utc(known),
            "is_synthetic": payload.is_synthetic,
        },
        sort_keys=True,
    )
    content_hash = _sha256_text(canonical)
    obs_id = (
        payload.observation_id.strip()
        if payload.observation_id and payload.observation_id.strip()
        else f"mobs_{content_hash[:16]}"
    )

    target_obs_id = obs_id
    existing_by_hash = session.scalar(
        select(MacroObservation).where(MacroObservation.content_hash == content_hash)
    )
    if existing_by_hash is not None:
        target_obs_id = existing_by_hash.observation_id
    else:
        existing_by_id = session.get(MacroObservation, obs_id)
        if existing_by_id is not None:
            raise HoldingsMacroConflictError(
                f"observation_id {obs_id} already exists with different content_hash"
            )
        manifest_hash = payload.manifest_hash or content_hash
        _ensure_manifest(session, manifest_hash, f"macro observation {obs_id}")
        row = MacroObservation(
            observation_id=obs_id,
            series_id=payload.series_id,
            provider_id=payload.provider_id,
            manifest_hash=manifest_hash,
            observation_period=period,
            value_str=val_clean,
            revision_number=payload.revision_number,
            release_kind=release_kind,
            effective_at=eff,
            published_at=pub,
            known_at=known,
            is_synthetic=payload.is_synthetic,
            partition_year=partition_year,
            content_hash=content_hash,
        )
        with session.begin_nested():
            try:
                session.add(row)
                session.flush()
            except IntegrityError as exc:
                if not _is_unique_violation(exc):
                    raise
                existing_after = session.scalar(
                    select(MacroObservation).where(
                        MacroObservation.content_hash == content_hash
                    )
                )
                if existing_after is None:
                    raise HoldingsMacroConflictError(
                        f"conflicting macro observation for {obs_id}"
                    ) from exc
                target_obs_id = existing_after.observation_id

    vintages = get_macro_vintages(
        session,
        payload.series_id,
        as_of_known_at=_format_utc(known),
        mode="full_history",
    )
    for v in vintages:
        if v.observation_id == target_obs_id:
            return v
    raise HoldingsMacroServiceError(
        f"ingested macro observation {target_obs_id} not visible as of {_format_utc(known)}"
    )


def _obs_to_dict(obs: MacroObservation) -> dict[str, object]:
    return {
        "observation_id": obs.observation_id,
        "series_id": obs.series_id,
        "provider_id": obs.provider_id,
        "observation_period": obs.observation_period,
        "value_str": obs.value_str,
        "revision_number": obs.revision_number,
        "effective_at": _format_utc(obs.effective_at),
        "published_at": _format_utc(obs.published_at),
        "known_at": _format_utc(obs.known_at),
        "is_synthetic": obs.is_synthetic,
    }


def get_macro_vintages(
    session: Session,
    series_id: str,
    as_of_known_at: str | None = None,
    mode: VintageMode = "latest_as_of",
) -> list[MacroVintageView]:
    """Resolve bitemporal macro vintages as-of `as_of_known_at` via Rust core."""
    import maxfolio_native

    if session.get(MacroSeriesDefinition, series_id) is None:
        raise HoldingsMacroNotFoundError(f"macro series not found: {series_id}")
    cutoff = as_of_known_at or _format_utc(datetime.now(UTC))
    cutoff_dt = _parse_utc(cutoff)
    rows = list(
        session.scalars(
            select(MacroObservation)
            .where(
                MacroObservation.series_id == series_id,
                MacroObservation.known_at <= cutoff_dt,
            )
            .order_by(
                MacroObservation.observation_period, MacroObservation.revision_number
            )
        ).all()
    )
    try:
        raw_json = maxfolio_native.resolve_macro_vintages_json(
            json.dumps([_obs_to_dict(r) for r in rows]),
            cutoff,
            mode,
        )
    except ValueError as exc:
        raise HoldingsMacroServiceError(str(exc)) from exc
    items = cast(list[dict[str, object]], json.loads(raw_json))
    return [MacroVintageView.model_validate(item) for item in items]


def get_yield_curve(
    session: Session,
    curve_date: str,
    as_of_known_at: str | None = None,
) -> YieldCurveResponse:
    """Resolve ordered yield curve points for `curve_date` as-of `as_of_known_at`."""
    import maxfolio_native

    cutoff = as_of_known_at or _format_utc(datetime.now(UTC))
    cutoff_dt = _parse_utc(cutoff)
    defs = list(
        session.scalars(
            select(MacroSeriesDefinition).where(
                MacroSeriesDefinition.series_kind == "yield_curve_point"
            )
        ).all()
    )
    def_ids = [d.series_id for d in defs]
    obs_rows: list[MacroObservation] = []
    if def_ids:
        obs_rows = list(
            session.scalars(
                select(MacroObservation).where(
                    MacroObservation.series_id.in_(def_ids),
                    MacroObservation.observation_period == curve_date.strip(),
                    MacroObservation.known_at <= cutoff_dt,
                )
            ).all()
        )
    def_dicts = [
        {
            "series_id": d.series_id,
            "series_kind": d.series_kind,
            "name": d.name,
            "unit": d.unit,
            "frequency": d.frequency,
            "provider_id": d.provider_id,
            "tenor_months": d.tenor_months,
            "reference_series_id": d.reference_series_id,
            "currency": d.currency,
            "known_at": _format_utc(d.known_at),
            "is_synthetic": d.is_synthetic,
            "content_hash": d.content_hash,
        }
        for d in defs
    ]
    try:
        raw_json = maxfolio_native.resolve_yield_curve_json(
            json.dumps(def_dicts),
            json.dumps([_obs_to_dict(r) for r in obs_rows]),
            curve_date,
            cutoff,
        )
    except ValueError as exc:
        raise HoldingsMacroServiceError(str(exc)) from exc
    return YieldCurveResponse.model_validate(json.loads(raw_json))


def ingest_holdings_fixture_pack(
    session: Session, fixture_path: Path
) -> list[HoldingsSnapshotView]:
    raw = tomllib.loads(fixture_path.read_text(encoding="utf-8"))
    snaps = cast(list[dict[str, object]], raw.get("snapshots", []))
    return [
        ingest_holdings_snapshot(session, HoldingsSnapshotCreate.model_validate(s))
        for s in snaps
    ]


def ingest_macro_fixture_pack(
    session: Session, fixture_path: Path
) -> tuple[list[MacroSeriesView], list[MacroVintageView]]:
    raw = tomllib.loads(fixture_path.read_text(encoding="utf-8"))
    series_list = cast(list[dict[str, object]], raw.get("series", []))
    obs_list = cast(list[dict[str, object]], raw.get("observations", []))
    created_series = [
        register_macro_series(session, MacroSeriesCreate.model_validate(s))
        for s in series_list
    ]
    created_obs = [
        ingest_macro_observation(session, MacroObservationCreate.model_validate(o))
        for o in obs_list
    ]
    return created_series, created_obs
