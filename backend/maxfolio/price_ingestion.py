"""Reusable price history ingestion pipeline, checkpointed backfill, bitemporal queries,
conflict preservation, reversible overrides, quarantine, coverage reporting, and retention
enforcement (M07b).
"""

from __future__ import annotations

import hashlib
import json
import tomllib
from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from typing import Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, tuple_
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.calendars import load_calendar_layers, resolve_instrument_day
from maxfolio.db import (
    Instrument,
    InstrumentCalendarBinding,
    PriceAdjustmentFactor,
    PriceBar,
    PriceConflict,
    PriceCorporateAction,
    PriceDataset,
    PriceIngestionCheckpoint,
    PriceIngestionRun,
    PriceOverride,
    PriceProxyLink,
    PriceQuarantineRecord,
    PriceRetentionPolicy,
    SourceHealthState,
)
from maxfolio.price_store import (
    default_parquet_root,
    export_dataset_to_parquet,
    query_prices_duckdb,
)

PRICE_BAR_SCHEMA_VERSION = "1.0"

Granularity = Literal["daily", "minute_1", "minute_5", "hour_1"]
CorporateActionKind = Literal["split", "reverse_split", "cash_dividend"]
OverrideKind = Literal[
    "replace_bar", "suppress_bar", "accept_conflict", "manual_adjustment"
]
RetentionRequestKind = Literal["read", "export", "redistribute"]


class PriceHistoryServiceError(ValueError):
    """Base error for price history operations."""


class RetentionDeniedError(PermissionError):
    """Raised when a read/export/redistribute operation violates retention policy."""


class PriceConflictValidationError(PriceHistoryServiceError):
    """Raised when proxy link overlap/cycle or immutable record conflict occurs."""


class PriceNotFoundError(PriceHistoryServiceError):
    """Raised when a referenced dataset, bar, override, or instrument does not exist."""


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
    msg = str(orig if orig is not None else exc).lower()
    return "unique constraint failed" in msg or "primary key constraint failed" in msg


def _sha256_canonical(payload: dict[str, object]) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


class RetentionPolicyInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    policy_id: str
    provider_id: str
    retention_limit_days: int | None = None
    export_allowed: bool
    redistribution_allowed: bool
    effective_from: str
    effective_until: str | None = None
    reason: str
    manifest_hash: str
    known_at: str


class RetentionPolicyDTO(RetentionPolicyInputDTO):
    created_at: str


class PriceChunkInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    idempotency_key: str
    provider_id: str
    manifest_hash: str
    instrument_id: str
    chunk_key: str
    chunk_start_date: str
    chunk_end_date: str
    granularity: Granularity = "daily"
    intraday_justification: str | None = None
    raw_bars: list[dict[str, object]] = Field(default_factory=list)
    processed_at: str


class PriceChunkOutcomeDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    instrument_id: str
    chunk_key: str
    skipped_already_completed: bool
    dataset_id: str | None
    bars_written: int
    conflicts_detected: int
    quarantined_count: int
    content_hash: str | None


class BackfillInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    idempotency_key: str
    provider_id: str
    manifest_hash: str
    instrument_ids: list[str]
    start_date: str
    end_date: str
    chunk_days: int = 7
    granularity: Granularity = "daily"
    intraday_justification: str | None = None
    processed_at: str


class BackfillRunDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    run_id: str
    idempotency_key: str
    provider_id: str
    status: str
    granularity: str
    start_date: str
    end_date: str
    chunks_total: int
    chunks_completed: int
    bars_ingested: int
    conflicts_detected: int
    quarantined_count: int
    checkpoints: list[dict[str, object]]


class CorporateActionInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    action_id: str
    instrument_id: str
    provider_id: str
    manifest_hash: str
    action_kind: CorporateActionKind
    ex_date: str
    ratio_num_str: str | None = None
    ratio_den_str: str | None = None
    cash_amount_str: str | None = None
    currency: str | None = None
    effective_at: str
    known_at: str
    published_at: str | None = None


class ProxyLinkInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    proxy_link_id: str
    instrument_id: str
    proxy_instrument_id: str
    manifest_hash: str
    effective_from: str
    effective_until: str
    scale_factor_str: str
    known_at: str
    reason: str


class PriceOverrideInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    override_id: str
    instrument_id: str
    target_bar_id: str | None = None
    target_conflict_id: str | None = None
    override_kind: OverrideKind
    replacement_payload_json: dict[str, object] | None = None
    reason: str
    author: str
    effective_at: str
    known_at: str


class PriceBarViewDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    bar_id: str
    dataset_id: str
    instrument_id: str
    provider_id: str
    venue_mic: str
    granularity: str
    session_date: str
    open_str: str
    high_str: str
    low_str: str
    close_str: str
    volume_str: str
    currency: str
    effective_at: str
    known_at: str
    is_synthetic: bool
    is_proxy: bool = False
    proxy_source_instrument_id: str | None = None
    adjusted_close_str: str | None = None
    total_return_close_str: str | None = None
    applied_override_id: str | None = None
    content_hash: str


class CoverageReportDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    instrument_id: str
    start_date: str
    end_date: str
    as_of_known_at: str | None
    expected_open_sessions: int
    observed_sessions: int
    completeness_ratio: float
    synthetic_bar_count: int
    proxy_session_count: int
    unresolved_conflict_count: int
    quarantined_record_count: int
    gaps: list[dict[str, str]]
    downstream_impact: dict[str, object]


class PriceBarSource(Protocol):
    """Reusable protocol for fetching raw price bar payloads for a chunk (Q231)."""

    def fetch_chunk(
        self,
        instrument_id: str,
        start_date: str,
        end_date: str,
        granularity: Granularity,
    ) -> Sequence[dict[str, object]]: ...


class FixturePriceBarSource:
    """Offline deterministic fixture source reading synthetic TOML/JSON packs (Q231)."""

    def __init__(self, fixture_path: Path) -> None:
        self._fixture_path = fixture_path
        if fixture_path.suffix == ".toml":
            raw = tomllib.loads(fixture_path.read_text(encoding="utf-8"))
        else:
            raw = cast(
                dict[str, object],
                json.loads(fixture_path.read_text(encoding="utf-8")),
            )
        bars_obj = raw.get("bars", [])
        if not isinstance(bars_obj, list):
            raise PriceHistoryServiceError("fixture 'bars' must be a list")
        self._bars: list[dict[str, object]] = []
        for item in cast(list[object], bars_obj):
            if isinstance(item, dict):
                self._bars.append(cast(dict[str, object], item))

    def fetch_chunk(
        self,
        instrument_id: str,
        start_date: str,
        end_date: str,
        granularity: Granularity,
    ) -> Sequence[dict[str, object]]:
        matched: list[dict[str, object]] = []
        for bar in self._bars:
            if (
                str(bar.get("instrument_id", "")) == instrument_id
                and str(bar.get("granularity", "daily")) == granularity
            ):
                s_date = str(bar.get("session_date", ""))
                if start_date <= s_date <= end_date:
                    matched.append(dict(bar))
        return matched


def record_retention_policy(
    session: Session, payload: RetentionPolicyInputDTO
) -> RetentionPolicyDTO:
    if not payload.reason.strip():
        raise PriceHistoryServiceError("retention policy reason must be non-empty")
    if payload.retention_limit_days is not None and payload.retention_limit_days <= 0:
        raise PriceHistoryServiceError("retention_limit_days must be > 0")
    if (
        payload.effective_until is not None
        and payload.effective_until <= payload.effective_from
    ):
        raise PriceHistoryServiceError(
            "effective_until must be strictly after effective_from"
        )
    existing = session.get(PriceRetentionPolicy, payload.policy_id)
    if existing is not None:
        if (
            existing.provider_id != payload.provider_id
            or existing.retention_limit_days != payload.retention_limit_days
            or existing.export_allowed != payload.export_allowed
            or existing.redistribution_allowed != payload.redistribution_allowed
            or existing.effective_from != payload.effective_from
            or existing.effective_until != payload.effective_until
            or existing.reason != payload.reason.strip()
            or existing.manifest_hash != payload.manifest_hash
            or existing.known_at != _parse_utc(payload.known_at)
        ):
            raise PriceConflictValidationError(
                f"policy_id {payload.policy_id!r} already exists with conflicting fields"
            )
        return RetentionPolicyDTO(
            policy_id=existing.policy_id,
            provider_id=existing.provider_id,
            retention_limit_days=existing.retention_limit_days,
            export_allowed=existing.export_allowed,
            redistribution_allowed=existing.redistribution_allowed,
            effective_from=existing.effective_from,
            effective_until=existing.effective_until,
            reason=existing.reason,
            manifest_hash=existing.manifest_hash,
            known_at=_format_utc(existing.known_at),
            created_at=_format_utc(existing.created_at),
        )
    row = PriceRetentionPolicy(
        policy_id=payload.policy_id,
        provider_id=payload.provider_id,
        retention_limit_days=payload.retention_limit_days,
        export_allowed=payload.export_allowed,
        redistribution_allowed=payload.redistribution_allowed,
        effective_from=payload.effective_from,
        effective_until=payload.effective_until,
        reason=payload.reason.strip(),
        manifest_hash=payload.manifest_hash,
        known_at=_parse_utc(payload.known_at),
    )
    session.add(row)
    session.flush()
    return RetentionPolicyDTO(
        policy_id=row.policy_id,
        provider_id=row.provider_id,
        retention_limit_days=row.retention_limit_days,
        export_allowed=row.export_allowed,
        redistribution_allowed=row.redistribution_allowed,
        effective_from=row.effective_from,
        effective_until=row.effective_until,
        reason=row.reason,
        manifest_hash=row.manifest_hash,
        known_at=_format_utc(row.known_at),
        created_at=_format_utc(row.created_at),
    )


def list_retention_policies(
    session: Session, provider_id: str | None = None
) -> list[RetentionPolicyDTO]:
    stmt = select(PriceRetentionPolicy).order_by(
        PriceRetentionPolicy.provider_id, PriceRetentionPolicy.effective_from
    )
    if provider_id is not None:
        stmt = stmt.where(PriceRetentionPolicy.provider_id == provider_id)
    rows = session.scalars(stmt).all()
    return [
        RetentionPolicyDTO(
            policy_id=r.policy_id,
            provider_id=r.provider_id,
            retention_limit_days=r.retention_limit_days,
            export_allowed=r.export_allowed,
            redistribution_allowed=r.redistribution_allowed,
            effective_from=r.effective_from,
            effective_until=r.effective_until,
            reason=r.reason,
            manifest_hash=r.manifest_hash,
            known_at=_format_utc(r.known_at),
            created_at=_format_utc(r.created_at),
        )
        for r in rows
    ]


def _active_retention_policy(
    session: Session,
    provider_id: str,
    as_of_date: str,
    as_of_known_at: str | None = None,
) -> PriceRetentionPolicy | None:
    stmt = select(PriceRetentionPolicy).where(
        PriceRetentionPolicy.provider_id == provider_id,
        PriceRetentionPolicy.effective_from <= as_of_date,
    )
    if as_of_known_at is not None:
        stmt = stmt.where(PriceRetentionPolicy.known_at <= _parse_utc(as_of_known_at))
    policies = list(
        session.scalars(
            stmt.order_by(
                PriceRetentionPolicy.effective_from.desc(),
                PriceRetentionPolicy.known_at.desc(),
            )
        )
    )
    for pol in policies:
        if pol.effective_until is None or as_of_date < pol.effective_until:
            return pol
    return None


def _check_retention(
    policy: PriceRetentionPolicy | None,
    as_of_date: str,
    session_date: str,
    request_kind: RetentionRequestKind,
) -> tuple[bool, str]:
    if policy is None:
        if request_kind in ("export", "redistribute"):
            return False, f"no explicit retention policy grants {request_kind} rights"
        return True, "no explicit retention policy for read"
    import maxfolio_native

    policy_json = json.dumps(
        {
            "retention_limit_days": policy.retention_limit_days,
            "export_allowed": policy.export_allowed,
            "redistribution_allowed": policy.redistribution_allowed,
        }
    )
    raw = maxfolio_native.evaluate_retention_policy_json(
        policy_json, as_of_date, session_date, request_kind
    )
    parsed = cast(dict[str, object], json.loads(raw))
    return bool(parsed["allowed"]), str(parsed["reason"])


def export_dataset_parquet_enforced(
    session: Session,
    dataset_id: str,
    *,
    as_of_date: str,
    as_of_known_at: str | None = None,
    root_dir: Path | None = None,
) -> list[str]:
    """Enforce retention & export rights fail-closed before writing Parquet (Q238)."""
    dataset = session.get(PriceDataset, dataset_id)
    if dataset is None:
        raise PriceNotFoundError(f"dataset not found: {dataset_id}")
    if dataset.max_session_date > as_of_date:
        raise RetentionDeniedError(
            f"dataset {dataset_id} contains bars up to {dataset.max_session_date}, beyond as_of_date={as_of_date}"
        )
    policy = _active_retention_policy(
        session, dataset.provider_id, as_of_date, as_of_known_at
    )
    allowed, reason = _check_retention(
        policy, as_of_date, dataset.min_session_date, "export"
    )
    if not allowed:
        raise RetentionDeniedError(reason)
    target_root = root_dir if root_dir is not None else default_parquet_root()
    return export_dataset_to_parquet(session, dataset_id, root_dir=target_root)


def _get_or_create_run(
    session: Session,
    *,
    run_id: str,
    idempotency_key: str,
    provider_id: str,
    manifest_hash: str,
    granularity: Granularity,
    start_date: str,
    end_date: str,
    now_dt: datetime,
    chunks_total: int = 0,
) -> PriceIngestionRun:
    existing = session.scalar(
        select(PriceIngestionRun).where(
            PriceIngestionRun.idempotency_key == idempotency_key
        )
    )
    if existing is not None:
        if (
            existing.provider_id != provider_id
            or existing.manifest_hash != manifest_hash
            or existing.granularity != granularity
        ):
            raise PriceConflictValidationError(
                f"idempotency_key {idempotency_key!r} already exists with conflicting run metadata"
            )
        return existing
    run = PriceIngestionRun(
        run_id=run_id,
        idempotency_key=idempotency_key,
        provider_id=provider_id,
        manifest_hash=manifest_hash,
        status="running",
        granularity=granularity,
        start_date=start_date,
        end_date=end_date,
        chunks_total=chunks_total,
        chunks_completed=0,
        bars_ingested=0,
        conflicts_detected=0,
        quarantined_count=0,
        started_at=now_dt,
        updated_at=now_dt,
    )
    session.add(run)
    session.flush()
    return run


def ingest_price_chunk(
    session: Session, payload: PriceChunkInputDTO
) -> PriceChunkOutcomeDTO:
    """Ingest a single chunk idempotently with checkpointing, quarantine, and conflict detection."""
    import maxfolio_native

    maxfolio_native.validate_granularity_policy_json(
        payload.granularity, payload.intraday_justification
    )
    now_dt = _parse_utc(payload.processed_at)
    run = _get_or_create_run(
        session,
        run_id=payload.run_id,
        idempotency_key=payload.idempotency_key,
        provider_id=payload.provider_id,
        manifest_hash=payload.manifest_hash,
        granularity=payload.granularity,
        start_date=payload.chunk_start_date,
        end_date=payload.chunk_end_date,
        now_dt=now_dt,
    )

    existing_cp = session.get(
        PriceIngestionCheckpoint,
        (run.run_id, payload.instrument_id, payload.chunk_key),
    )
    if existing_cp is not None and existing_cp.status == "completed":
        return PriceChunkOutcomeDTO(
            run_id=run.run_id,
            instrument_id=payload.instrument_id,
            chunk_key=payload.chunk_key,
            skipped_already_completed=True,
            dataset_id=existing_cp.dataset_id,
            bars_written=0,
            conflicts_detected=0,
            quarantined_count=0,
            content_hash=existing_cp.content_hash,
        )

    valid_bars: list[tuple[dict[str, object], str]] = []
    quarantined_count = 0
    for idx, raw_bar in enumerate(payload.raw_bars):
        raw_json = json.dumps(raw_bar, sort_keys=True, separators=(",", ":"))
        val_raw = maxfolio_native.validate_price_bar_json(
            raw_json, PRICE_BAR_SCHEMA_VERSION
        )
        val = cast(dict[str, object], json.loads(val_raw))
        if not bool(val["valid"]):
            reason_obj = cast(dict[str, str], val["quarantine_reason"])
            q_id = (
                "q_"
                + hashlib.sha256(
                    f"{run.run_id}:{payload.instrument_id}:{payload.chunk_key}:{idx}:{raw_json}".encode()
                ).hexdigest()[:24]
            )
            if session.get(PriceQuarantineRecord, q_id) is None:
                try:
                    with session.begin_nested():
                        session.add(
                            PriceQuarantineRecord(
                                quarantine_id=q_id,
                                provider_id=payload.provider_id,
                                manifest_hash=payload.manifest_hash,
                                schema_version=str(
                                    raw_bar.get("schema_version", "unknown")
                                ),
                                reason_code=reason_obj["reason_code"],
                                detail=reason_obj["detail"][:1024],
                                payload_json=raw_bar,
                                quarantined_at=now_dt,
                            )
                        )
                        session.flush()
                    quarantined_count += 1
                except IntegrityError as exc:
                    if not _is_unique_violation(exc):
                        raise
            continue
        valid_bars.append((raw_bar, str(val["content_hash"])))

    # Deduplicate intra-batch logical keys so uq_price_bars_dataset_key is never violated
    deduped_bars: list[tuple[dict[str, object], str]] = []
    seen_logical_keys: dict[tuple[str, str, str, str], str] = {}
    for idx, (bar, b_hash) in enumerate(valid_bars):
        key = (
            str(bar["instrument_id"]),
            str(bar["granularity"]),
            str(bar["session_date"]),
            str(bar["venue_mic"]),
        )
        prev_hash = seen_logical_keys.get(key)
        if prev_hash is None:
            seen_logical_keys[key] = b_hash
            deduped_bars.append((bar, b_hash))
            continue
        if prev_hash == b_hash:
            continue
        raw_json = json.dumps(bar, sort_keys=True, separators=(",", ":"))
        q_id = (
            "q_"
            + hashlib.sha256(
                f"{run.run_id}:{payload.instrument_id}:{payload.chunk_key}:dup:{idx}:{raw_json}".encode()
            ).hexdigest()[:24]
        )
        if session.get(PriceQuarantineRecord, q_id) is None:
            try:
                with session.begin_nested():
                    session.add(
                        PriceQuarantineRecord(
                            quarantine_id=q_id,
                            provider_id=payload.provider_id,
                            manifest_hash=payload.manifest_hash,
                            schema_version=str(bar.get("schema_version", "unknown")),
                            reason_code="intra_batch_conflict",
                            detail=(
                                f"Conflicting duplicate bar for {key[0]} {key[1]} "
                                f"{key[2]} {key[3]} within same chunk"
                            ),
                            payload_json=bar,
                            quarantined_at=now_dt,
                        )
                    )
                    session.flush()
                quarantined_count += 1
            except IntegrityError as exc:
                if not _is_unique_violation(exc):
                    raise
    valid_bars = deduped_bars

    dataset_id: str | None = None
    dataset_hash: str | None = None
    bars_written = 0
    conflicts_detected = 0

    if valid_bars:
        bar_hashes = [h for _, h in valid_bars]
        dataset_hash = maxfolio_native.compute_dataset_content_hash_json(
            json.dumps(bar_hashes)
        )
        existing_ds = session.scalar(
            select(PriceDataset).where(PriceDataset.content_hash == dataset_hash)
        )
        if existing_ds is not None:
            dataset_id = existing_ds.dataset_id
        else:
            dates = sorted(str(b["session_date"]) for b, _ in valid_bars)
            is_synth = any(bool(b.get("is_synthetic", False)) for b, _ in valid_bars)
            eff_vals = [_parse_utc(str(b["effective_at"])) for b, _ in valid_bars]
            known_vals = [_parse_utc(str(b["known_at"])) for b, _ in valid_bars]
            dataset_id = f"ds_{dataset_hash[:20]}"
            session.add(
                PriceDataset(
                    dataset_id=dataset_id,
                    provider_id=payload.provider_id,
                    manifest_hash=payload.manifest_hash,
                    content_hash=dataset_hash,
                    schema_version=PRICE_BAR_SCHEMA_VERSION,
                    granularity=payload.granularity,
                    intraday_justification=payload.intraday_justification,
                    is_synthetic=is_synth,
                    row_count=len(valid_bars),
                    min_session_date=dates[0],
                    max_session_date=dates[-1],
                    partition_key=dates[0][:7],
                    effective_at=min(eff_vals),
                    known_at=max(known_vals),
                    published_at=None,
                )
            )
            session.flush()

            # Batch-load already-stored raw bars sharing any logical key in this chunk (Q232)
            existing_by_key: dict[tuple[str, str, str, str], list[PriceBar]] = {}
            chunk_keys = list(seen_logical_keys.keys())
            for start in range(0, len(chunk_keys), 500):
                key_batch = chunk_keys[start : start + 500]
                for prev in session.scalars(
                    select(PriceBar).where(
                        tuple_(
                            PriceBar.instrument_id,
                            PriceBar.granularity,
                            PriceBar.session_date,
                            PriceBar.venue_mic,
                        ).in_(key_batch)
                    )
                ):
                    p_key = (
                        prev.instrument_id,
                        prev.granularity,
                        prev.session_date,
                        prev.venue_mic,
                    )
                    existing_by_key.setdefault(p_key, []).append(prev)

            for bar, b_hash in valid_bars:
                inst_id = str(bar["instrument_id"])
                sess_date = str(bar["session_date"])
                venue = str(bar["venue_mic"])
                gran = str(bar["granularity"])
                bar_id = f"bar_{b_hash[:24]}"
                existing_same_key = existing_by_key.get(
                    (inst_id, gran, sess_date, venue), []
                )

                new_bar_row = PriceBar(
                    bar_id=bar_id,
                    dataset_id=dataset_id,
                    instrument_id=inst_id,
                    provider_id=str(bar["provider_id"]),
                    venue_mic=venue,
                    granularity=gran,
                    session_date=sess_date,
                    open_str=str(bar["open_str"]),
                    high_str=str(bar["high_str"]),
                    low_str=str(bar["low_str"]),
                    close_str=str(bar["close_str"]),
                    volume_str=str(bar["volume_str"]),
                    currency=str(bar["currency"]),
                    bar_timestamp_utc=_parse_utc(str(bar["bar_timestamp_utc"])),
                    effective_at=_parse_utc(str(bar["effective_at"])),
                    known_at=_parse_utc(str(bar["known_at"])),
                    published_at=(
                        _parse_utc(str(bar["published_at"]))
                        if bar.get("published_at") is not None
                        else None
                    ),
                    is_synthetic=bool(bar.get("is_synthetic", False)),
                    partition_year=int(sess_date[:4]),
                    content_hash=b_hash,
                )
                if session.get(PriceBar, bar_id) is None:
                    inserted = False
                    try:
                        with session.begin_nested():
                            session.add(new_bar_row)
                            session.flush()
                        bars_written += 1
                        inserted = True
                    except IntegrityError as exc:
                        if not _is_unique_violation(exc):
                            raise
                    if not inserted:
                        continue

                    for prev in existing_same_key:
                        if prev.bar_id == bar_id:
                            continue
                        prev_dict = {
                            "schema_version": PRICE_BAR_SCHEMA_VERSION,
                            "instrument_id": prev.instrument_id,
                            "provider_id": prev.provider_id,
                            "venue_mic": prev.venue_mic,
                            "granularity": prev.granularity,
                            "session_date": prev.session_date,
                            "open_str": prev.open_str,
                            "high_str": prev.high_str,
                            "low_str": prev.low_str,
                            "close_str": prev.close_str,
                            "volume_str": prev.volume_str,
                            "currency": prev.currency,
                            "bar_timestamp_utc": _format_utc(prev.bar_timestamp_utc),
                            "effective_at": _format_utc(prev.effective_at),
                            "known_at": _format_utc(prev.known_at),
                            "is_synthetic": prev.is_synthetic,
                        }
                        cmp_raw = maxfolio_native.detect_price_bar_conflict_json(
                            json.dumps(prev_dict),
                            json.dumps(bar),
                        )
                        cmp_res = cast(dict[str, object], json.loads(cmp_raw))
                        if bool(cmp_res["has_conflict"]):
                            c_id = (
                                "cnf_"
                                + hashlib.sha256(
                                    f"{prev.bar_id}:{bar_id}".encode()
                                ).hexdigest()[:24]
                            )
                            if session.get(PriceConflict, c_id) is None:
                                session.add(
                                    PriceConflict(
                                        conflict_id=c_id,
                                        instrument_id=inst_id,
                                        existing_bar_id=prev.bar_id,
                                        candidate_bar_id=bar_id,
                                        session_date=sess_date,
                                        granularity=gran,
                                        venue_mic=venue,
                                        diff_json=cast(
                                            list[dict[str, str]], cmp_res["diffs"]
                                        ),
                                        detected_at=now_dt,
                                        resolution_status="unresolved",
                                    )
                                )
                                conflicts_detected += 1

    session.add(
        PriceIngestionCheckpoint(
            run_id=run.run_id,
            instrument_id=payload.instrument_id,
            chunk_key=payload.chunk_key,
            chunk_start_date=payload.chunk_start_date,
            chunk_end_date=payload.chunk_end_date,
            status="completed",
            dataset_id=dataset_id,
            bars_written=bars_written,
            content_hash=dataset_hash,
            completed_at=now_dt,
        )
    )
    run.chunks_completed += 1
    run.bars_ingested += bars_written
    run.conflicts_detected += conflicts_detected
    run.quarantined_count += quarantined_count
    run.updated_at = now_dt
    session.flush()

    return PriceChunkOutcomeDTO(
        run_id=run.run_id,
        instrument_id=payload.instrument_id,
        chunk_key=payload.chunk_key,
        skipped_already_completed=False,
        dataset_id=dataset_id,
        bars_written=bars_written,
        conflicts_detected=conflicts_detected,
        quarantined_count=quarantined_count,
        content_hash=dataset_hash,
    )


def _date_chunks(
    start_date: str, end_date: str, chunk_days: int
) -> list[tuple[str, str, str]]:
    if chunk_days <= 0:
        raise PriceHistoryServiceError("chunk_days must be > 0")
    cur = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    if end < cur:
        raise PriceHistoryServiceError("end_date must be >= start_date")
    chunks: list[tuple[str, str, str]] = []
    while cur <= end:
        chunk_end = min(cur + timedelta(days=chunk_days - 1), end)
        key = f"{cur.isoformat()}_{chunk_end.isoformat()}"
        chunks.append((key, cur.isoformat(), chunk_end.isoformat()))
        cur = chunk_end + timedelta(days=1)
    return chunks


def run_backfill(
    session: Session,
    payload: BackfillInputDTO,
    source: PriceBarSource,
    *,
    fail_after_chunks: int | None = None,
) -> BackfillRunDTO:
    """Progressive checkpointed backfill resumable without duplicates (Q211, Q234)."""
    chunks = _date_chunks(payload.start_date, payload.end_date, payload.chunk_days)
    total_chunks = len(chunks) * len(payload.instrument_ids)
    now_dt = _parse_utc(payload.processed_at)
    run = _get_or_create_run(
        session,
        run_id=payload.run_id,
        idempotency_key=payload.idempotency_key,
        provider_id=payload.provider_id,
        manifest_hash=payload.manifest_hash,
        granularity=payload.granularity,
        start_date=payload.start_date,
        end_date=payload.end_date,
        now_dt=now_dt,
        chunks_total=total_chunks,
    )
    run.chunks_total = total_chunks
    if run.status in ("running", "paused"):
        run.start_date = min(run.start_date, payload.start_date)
        run.end_date = max(run.end_date, payload.end_date)
    run.status = "running"

    processed_now = 0
    for inst_id in payload.instrument_ids:
        for chunk_key, c_start, c_end in chunks:
            if fail_after_chunks is not None and processed_now >= fail_after_chunks:
                run.status = "paused"
                run.updated_at = now_dt
                session.flush()
                raise RuntimeError(
                    f"simulated interruption after {processed_now} chunks"
                )
            raw_bars = list(
                source.fetch_chunk(inst_id, c_start, c_end, payload.granularity)
            )
            outcome = ingest_price_chunk(
                session,
                PriceChunkInputDTO(
                    run_id=run.run_id,
                    idempotency_key=payload.idempotency_key,
                    provider_id=payload.provider_id,
                    manifest_hash=payload.manifest_hash,
                    instrument_id=inst_id,
                    chunk_key=chunk_key,
                    chunk_start_date=c_start,
                    chunk_end_date=c_end,
                    granularity=payload.granularity,
                    intraday_justification=payload.intraday_justification,
                    raw_bars=raw_bars,
                    processed_at=payload.processed_at,
                ),
            )
            if not outcome.skipped_already_completed:
                processed_now += 1

    run.status = "completed"
    run.completed_at = now_dt
    run.updated_at = now_dt
    session.flush()
    return get_ingestion_run(session, run.run_id)


def get_ingestion_run(session: Session, run_id: str) -> BackfillRunDTO:
    run = session.get(PriceIngestionRun, run_id)
    if run is None:
        raise PriceNotFoundError(f"ingestion run not found: {run_id}")
    cps = list(
        session.scalars(
            select(PriceIngestionCheckpoint)
            .where(PriceIngestionCheckpoint.run_id == run_id)
            .order_by(
                PriceIngestionCheckpoint.instrument_id,
                PriceIngestionCheckpoint.chunk_key,
            )
        )
    )
    return BackfillRunDTO(
        run_id=run.run_id,
        idempotency_key=run.idempotency_key,
        provider_id=run.provider_id,
        status=run.status,
        granularity=run.granularity,
        start_date=run.start_date,
        end_date=run.end_date,
        chunks_total=run.chunks_total,
        chunks_completed=run.chunks_completed,
        bars_ingested=run.bars_ingested,
        conflicts_detected=run.conflicts_detected,
        quarantined_count=run.quarantined_count,
        checkpoints=[
            {
                "instrument_id": cp.instrument_id,
                "chunk_key": cp.chunk_key,
                "chunk_start_date": cp.chunk_start_date,
                "chunk_end_date": cp.chunk_end_date,
                "status": cp.status,
                "dataset_id": cp.dataset_id,
                "bars_written": cp.bars_written,
                "content_hash": cp.content_hash,
            }
            for cp in cps
        ],
    )


def record_corporate_action(
    session: Session, payload: CorporateActionInputDTO
) -> dict[str, object]:
    c_hash = _sha256_canonical(payload.model_dump(mode="json"))
    existing = session.get(PriceCorporateAction, payload.action_id)
    if existing is not None:
        if existing.content_hash != c_hash:
            raise PriceConflictValidationError(
                f"action_id {payload.action_id!r} already exists with different payload"
            )
        return {"action_id": payload.action_id, "content_hash": existing.content_hash}
    session.add(
        PriceCorporateAction(
            action_id=payload.action_id,
            instrument_id=payload.instrument_id,
            provider_id=payload.provider_id,
            manifest_hash=payload.manifest_hash,
            action_kind=payload.action_kind,
            ex_date=payload.ex_date,
            ratio_num_str=payload.ratio_num_str,
            ratio_den_str=payload.ratio_den_str,
            cash_amount_str=payload.cash_amount_str,
            currency=payload.currency,
            effective_at=_parse_utc(payload.effective_at),
            known_at=_parse_utc(payload.known_at),
            published_at=(
                _parse_utc(payload.published_at)
                if payload.published_at is not None
                else None
            ),
            content_hash=c_hash,
        )
    )
    session.flush()
    return {"action_id": payload.action_id, "content_hash": c_hash}


def compute_and_store_adjustment_factors(
    session: Session,
    *,
    instrument_id: str,
    manifest_hash: str,
    adjustment_version: str,
    basis_date: str,
    as_of_known_at: str,
) -> list[dict[str, str]]:
    known_dt = _parse_utc(as_of_known_at)
    bars = list(
        session.scalars(
            select(PriceBar)
            .where(
                PriceBar.instrument_id == instrument_id,
                PriceBar.granularity == "daily",
                PriceBar.known_at <= known_dt,
                PriceBar.effective_at <= known_dt,
                (PriceBar.published_at.is_(None) | (PriceBar.published_at <= known_dt)),
            )
            .order_by(PriceBar.session_date, PriceBar.known_at, PriceBar.bar_id)
        )
    )
    closes_by_date: dict[str, str] = {}
    for b in bars:
        closes_by_date[b.session_date] = b.close_str
    session_closes = [
        {"session_date": d, "close_str": c} for d, c in sorted(closes_by_date.items())
    ]

    actions = list(
        session.scalars(
            select(PriceCorporateAction)
            .where(
                PriceCorporateAction.instrument_id == instrument_id,
                PriceCorporateAction.known_at <= known_dt,
                PriceCorporateAction.effective_at <= known_dt,
                (
                    PriceCorporateAction.published_at.is_(None)
                    | (PriceCorporateAction.published_at <= known_dt)
                ),
            )
            .order_by(PriceCorporateAction.ex_date)
        )
    )
    action_dicts = [
        {
            "action_kind": a.action_kind,
            "ex_date": a.ex_date,
            "ratio_num_str": a.ratio_num_str,
            "ratio_den_str": a.ratio_den_str,
            "cash_amount_str": a.cash_amount_str,
        }
        for a in actions
    ]
    import maxfolio_native

    raw_factors = maxfolio_native.compute_split_adjustment_factors_json(
        json.dumps(session_closes), json.dumps(action_dicts), basis_date
    )
    factors = cast(list[dict[str, str]], json.loads(raw_factors))
    for pt in factors:
        f_id = (
            "adj_"
            + hashlib.sha256(
                f"{instrument_id}:{adjustment_version}:{pt['session_date']}".encode()
            ).hexdigest()[:24]
        )
        if session.get(PriceAdjustmentFactor, f_id) is None:
            c_hash = _sha256_canonical(
                {
                    "instrument_id": instrument_id,
                    "adjustment_version": adjustment_version,
                    "basis_date": basis_date,
                    **pt,
                }
            )
            session.add(
                PriceAdjustmentFactor(
                    factor_id=f_id,
                    instrument_id=instrument_id,
                    manifest_hash=manifest_hash,
                    adjustment_version=adjustment_version,
                    session_date=pt["session_date"],
                    basis_date=basis_date,
                    split_factor_str=pt["split_factor_str"],
                    total_return_factor_str=pt["total_return_factor_str"],
                    effective_at=known_dt,
                    known_at=known_dt,
                    content_hash=c_hash,
                )
            )
    session.flush()
    return factors


def record_price_proxy_link(
    session: Session, payload: ProxyLinkInputDTO
) -> dict[str, object]:
    import maxfolio_native

    c_hash = _sha256_canonical(payload.model_dump(mode="json"))
    existing_link = session.get(PriceProxyLink, payload.proxy_link_id)
    if existing_link is not None:
        if existing_link.content_hash != c_hash:
            raise PriceConflictValidationError(
                f"proxy_link_id {payload.proxy_link_id!r} already exists with different payload"
            )
        return {
            "proxy_link_id": payload.proxy_link_id,
            "content_hash": existing_link.content_hash,
        }

    existing_links = list(session.scalars(select(PriceProxyLink)))
    candidate_list: list[dict[str, str]] = [
        {
            "proxy_link_id": lnk.proxy_link_id,
            "instrument_id": lnk.instrument_id,
            "proxy_instrument_id": lnk.proxy_instrument_id,
            "effective_from": lnk.effective_from,
            "effective_until": lnk.effective_until,
            "scale_factor_str": lnk.scale_factor_str,
        }
        for lnk in existing_links
    ]
    candidate_list.append(
        {
            "proxy_link_id": payload.proxy_link_id,
            "instrument_id": payload.instrument_id,
            "proxy_instrument_id": payload.proxy_instrument_id,
            "effective_from": payload.effective_from,
            "effective_until": payload.effective_until,
            "scale_factor_str": payload.scale_factor_str,
        }
    )

    try:
        maxfolio_native.validate_proxy_links_json(json.dumps(candidate_list))
    except ValueError as exc:
        raise PriceConflictValidationError(str(exc)) from exc

    session.add(
        PriceProxyLink(
            proxy_link_id=payload.proxy_link_id,
            instrument_id=payload.instrument_id,
            proxy_instrument_id=payload.proxy_instrument_id,
            manifest_hash=payload.manifest_hash,
            effective_from=payload.effective_from,
            effective_until=payload.effective_until,
            scale_factor_str=payload.scale_factor_str,
            known_at=_parse_utc(payload.known_at),
            reason=payload.reason.strip(),
            content_hash=c_hash,
        )
    )
    session.flush()
    return {"proxy_link_id": payload.proxy_link_id, "content_hash": c_hash}


def _validate_override_payload(payload: dict[str, object] | None) -> None:
    if payload is None:
        return
    allowed = {"open_str", "high_str", "low_str", "close_str", "volume_str"}
    unexpected = set(payload.keys()) - allowed
    if unexpected:
        raise PriceHistoryServiceError(
            f"unexpected fields in override payload: {sorted(unexpected)}"
        )
    parsed: dict[str, Decimal] = {}
    for key in ("open_str", "high_str", "low_str", "close_str"):
        if key in payload:
            try:
                val = Decimal(str(payload[key]))
            except (InvalidOperation, ValueError) as exc:
                raise PriceHistoryServiceError(
                    f"invalid decimal for override field {key}: {payload[key]!r}"
                ) from exc
            if not val.is_finite():
                raise PriceHistoryServiceError(
                    f"override field {key} must be finite, got {val}"
                )
            if val <= 0:
                raise PriceHistoryServiceError(
                    f"override field {key} must be positive, got {val}"
                )
            parsed[key] = val
    if "high_str" in parsed:
        h = parsed["high_str"]
        for other_key in ("open_str", "close_str", "low_str"):
            if other_key in parsed and h < parsed[other_key]:
                raise PriceHistoryServiceError(
                    f"override high_str ({h}) must be >= {other_key} ({parsed[other_key]})"
                )
    if "low_str" in parsed:
        low_v = parsed["low_str"]
        for other_key in ("open_str", "close_str"):
            if other_key in parsed and low_v > parsed[other_key]:
                raise PriceHistoryServiceError(
                    f"override low_str ({low_v}) must be <= {other_key} ({parsed[other_key]})"
                )
    if "volume_str" in payload:
        try:
            vol = Decimal(str(payload["volume_str"]))
        except (InvalidOperation, ValueError) as exc:
            raise PriceHistoryServiceError(
                f"invalid decimal for override field volume_str: {payload['volume_str']!r}"
            ) from exc
        if not vol.is_finite() or vol < 0:
            raise PriceHistoryServiceError(
                f"override field volume_str must be finite and non-negative, got {vol}"
            )


def record_price_override(
    session: Session, payload: PriceOverrideInputDTO
) -> dict[str, object]:
    if not payload.reason.strip():
        raise PriceHistoryServiceError("override reason must be non-empty")
    if not payload.author.strip():
        raise PriceHistoryServiceError("override author must be non-empty")
    if payload.override_kind == "replace_bar" and not payload.replacement_payload_json:
        raise PriceHistoryServiceError(
            "replace_bar override requires a non-empty replacement_payload_json"
        )
    _validate_override_payload(payload.replacement_payload_json)
    c_hash = _sha256_canonical(payload.model_dump(mode="json"))
    existing = session.get(PriceOverride, payload.override_id)
    if existing is not None:
        if existing.content_hash != c_hash:
            raise PriceConflictValidationError(
                f"override_id {payload.override_id!r} already exists with different payload"
            )
        return {"override_id": payload.override_id, "content_hash": c_hash}
    session.add(
        PriceOverride(
            override_id=payload.override_id,
            instrument_id=payload.instrument_id,
            target_bar_id=payload.target_bar_id,
            target_conflict_id=payload.target_conflict_id,
            reverses_override_id=None,
            override_kind=payload.override_kind,
            replacement_payload_json=payload.replacement_payload_json,
            reason=payload.reason.strip(),
            author=payload.author.strip(),
            effective_at=_parse_utc(payload.effective_at),
            known_at=_parse_utc(payload.known_at),
            content_hash=c_hash,
        )
    )
    if payload.target_conflict_id is not None:
        conflict = session.get(PriceConflict, payload.target_conflict_id)
        if conflict is not None:
            conflict.resolution_status = "resolved_by_override"
    session.flush()
    return {"override_id": payload.override_id, "content_hash": c_hash}


def reverse_price_override(
    session: Session,
    override_id: str,
    *,
    reversal_id: str,
    reason: str,
    author: str,
    known_at: str,
) -> dict[str, object]:
    if not reason.strip():
        raise PriceHistoryServiceError("reversal reason must be non-empty")
    if not author.strip():
        raise PriceHistoryServiceError("reversal author must be non-empty")
    target = session.get(PriceOverride, override_id)
    if target is None:
        raise PriceNotFoundError(f"override not found: {override_id}")
    c_hash = _sha256_canonical(
        {
            "reversal_id": reversal_id,
            "reverses_override_id": override_id,
            "reason": reason,
            "author": author,
            "known_at": known_at,
        }
    )
    existing_rev = session.get(PriceOverride, reversal_id)
    if existing_rev is not None:
        if existing_rev.content_hash != c_hash:
            raise PriceConflictValidationError(
                f"reversal_id {reversal_id!r} already exists with different payload"
            )
        return {
            "override_id": reversal_id,
            "reverses_override_id": override_id,
            "content_hash": c_hash,
        }
    session.add(
        PriceOverride(
            override_id=reversal_id,
            instrument_id=target.instrument_id,
            target_bar_id=target.target_bar_id,
            target_conflict_id=target.target_conflict_id,
            reverses_override_id=target.override_id,
            override_kind=target.override_kind,
            replacement_payload_json=None,
            reason=reason.strip(),
            author=author.strip(),
            effective_at=target.effective_at,
            known_at=_parse_utc(known_at),
            content_hash=c_hash,
        )
    )
    session.flush()
    if target.target_conflict_id is not None:
        related = list(
            session.scalars(
                select(PriceOverride).where(
                    PriceOverride.target_conflict_id == target.target_conflict_id
                )
            )
        )
        reversed_ids = {
            r.reverses_override_id
            for r in related
            if r.reverses_override_id is not None
        }
        still_active = any(
            r.reverses_override_id is None and r.override_id not in reversed_ids
            for r in related
        )
        conflict = session.get(PriceConflict, target.target_conflict_id)
        if conflict is not None and not still_active:
            conflict.resolution_status = "unresolved"
        session.flush()
    return {
        "override_id": reversal_id,
        "reverses_override_id": override_id,
        "content_hash": c_hash,
    }


def query_bitemporal_bars(
    session: Session,
    *,
    instrument_id: str,
    start_date: str | None = None,
    end_date: str | None = None,
    as_of_known_at: str | None = None,
    as_of_date: str | None = None,
    require_as_of: bool = False,
    granularity: Granularity = "daily",
    include_adjusted: bool = False,
    adjustment_version: str | None = None,
    include_proxy: bool = False,
    backend: Literal["postgres", "duckdb"] = "postgres",
    parquet_root: Path | None = None,
) -> list[PriceBarViewDTO]:
    """Query raw/adjusted/proxied bars with strict bitemporal cutoff and retention enforcement."""
    if require_as_of and as_of_known_at is None:
        raise PriceHistoryServiceError(
            "as_of_known_at is required when require_as_of=True to prevent lookahead bias"
        )
    effective_as_of_date: str | None = (
        as_of_date
        if as_of_date is not None
        else (
            _parse_utc(as_of_known_at).date().isoformat()
            if as_of_known_at is not None
            else None
        )
    )
    policy_cache: dict[str, PriceRetentionPolicy | None] = {}

    def _retention_allowed(provider_id: str, session_date: str) -> bool:
        if effective_as_of_date is None:
            return True
        if provider_id not in policy_cache:
            policy_cache[provider_id] = _active_retention_policy(
                session, provider_id, effective_as_of_date, as_of_known_at
            )
        allowed, _ = _check_retention(
            policy_cache[provider_id], effective_as_of_date, session_date, "read"
        )
        return allowed

    if backend == "duckdb":
        if include_adjusted or include_proxy:
            raise PriceHistoryServiceError(
                "backend='duckdb' supports raw bars only; use backend='postgres' for adjusted or proxy series"
            )
        root = parquet_root if parquet_root is not None else default_parquet_root()
        duck_rows = query_prices_duckdb(
            root,
            instrument_id=instrument_id,
            granularity=granularity,
            start_date=start_date,
            end_date=end_date,
            as_of_known_at=as_of_known_at,
        )
        views: list[PriceBarViewDTO] = []
        for dr in duck_rows:
            if not _retention_allowed(dr["provider_id"], dr["session_date"]):
                continue
            views.append(
                PriceBarViewDTO(
                    bar_id=dr["bar_id"],
                    dataset_id=dr["dataset_id"],
                    instrument_id=dr["instrument_id"],
                    provider_id=dr["provider_id"],
                    venue_mic=dr["venue_mic"],
                    granularity=dr["granularity"],
                    session_date=dr["session_date"],
                    open_str=dr["open_str"],
                    high_str=dr["high_str"],
                    low_str=dr["low_str"],
                    close_str=dr["close_str"],
                    volume_str=dr["volume_str"],
                    currency=dr["currency"],
                    effective_at=dr["effective_at"],
                    known_at=dr["known_at"],
                    is_synthetic=dr["is_synthetic"],
                    content_hash=dr["content_hash"],
                )
            )
        return views

    stmt = select(PriceBar).where(
        PriceBar.instrument_id == instrument_id,
        PriceBar.granularity == granularity,
    )
    if start_date is not None:
        stmt = stmt.where(PriceBar.session_date >= start_date)
    if end_date is not None:
        stmt = stmt.where(PriceBar.session_date <= end_date)
    if as_of_known_at is not None:
        cutoff_dt = _parse_utc(as_of_known_at)
        stmt = stmt.where(
            PriceBar.known_at <= cutoff_dt,
            PriceBar.effective_at <= cutoff_dt,
            (PriceBar.published_at.is_(None) | (PriceBar.published_at <= cutoff_dt)),
        )
    bars = list(
        session.scalars(
            stmt.order_by(PriceBar.session_date, PriceBar.known_at, PriceBar.bar_id)
        )
    )

    # Load active (unreversed) overrides known and effective by as_of_known_at
    ov_stmt = select(PriceOverride).where(PriceOverride.instrument_id == instrument_id)
    if as_of_known_at is not None:
        ov_cutoff = _parse_utc(as_of_known_at)
        ov_stmt = ov_stmt.where(
            PriceOverride.known_at <= ov_cutoff,
            PriceOverride.effective_at <= ov_cutoff,
        )
    all_overrides = list(
        session.scalars(
            ov_stmt.order_by(PriceOverride.known_at, PriceOverride.override_id)
        )
    )
    reversed_ids = {
        ov.reverses_override_id
        for ov in all_overrides
        if ov.reverses_override_id is not None
    }
    active_by_bar: dict[str, PriceOverride] = {}
    for ov in all_overrides:
        if ov.reverses_override_id is not None or ov.override_id in reversed_ids:
            continue
        if ov.target_bar_id is not None:
            active_by_bar[ov.target_bar_id] = ov

    # Load adjustment factors if requested
    factors_by_date: dict[str, PriceAdjustmentFactor] = {}
    if include_adjusted:
        f_stmt = select(PriceAdjustmentFactor).where(
            PriceAdjustmentFactor.instrument_id == instrument_id
        )
        if adjustment_version is not None:
            f_stmt = f_stmt.where(
                PriceAdjustmentFactor.adjustment_version == adjustment_version
            )
        if as_of_known_at is not None:
            f_cutoff = _parse_utc(as_of_known_at)
            f_stmt = f_stmt.where(
                PriceAdjustmentFactor.known_at <= f_cutoff,
                PriceAdjustmentFactor.effective_at <= f_cutoff,
            )
        for fac in session.scalars(f_stmt.order_by(PriceAdjustmentFactor.known_at)):
            factors_by_date[fac.session_date] = fac

    out: list[PriceBarViewDTO] = []
    observed_dates: set[str] = set()
    for b in bars:
        if not _retention_allowed(b.provider_id, b.session_date):
            continue

        ov = active_by_bar.get(b.bar_id)
        if ov is not None and ov.override_kind == "suppress_bar":
            continue

        open_s, high_s, low_s, close_s, vol_s = (
            b.open_str,
            b.high_str,
            b.low_str,
            b.close_str,
            b.volume_str,
        )
        applied_ov_id: str | None = None
        if (
            ov is not None
            and ov.override_kind == "replace_bar"
            and ov.replacement_payload_json is not None
        ):
            rp = ov.replacement_payload_json
            open_s = str(rp.get("open_str", open_s))
            high_s = str(rp.get("high_str", high_s))
            low_s = str(rp.get("low_str", low_s))
            close_s = str(rp.get("close_str", close_s))
            vol_s = str(rp.get("volume_str", vol_s))
            applied_ov_id = ov.override_id

        adj_close: str | None = None
        tr_close: str | None = None
        if include_adjusted and b.session_date in factors_by_date:
            fac = factors_by_date[b.session_date]
            c_dec = Decimal(close_s)
            adj_close = str(
                (c_dec * Decimal(fac.split_factor_str)).quantize(Decimal("0.000001"))
            )
            tr_close = str(
                (c_dec * Decimal(fac.total_return_factor_str)).quantize(
                    Decimal("0.000001")
                )
            )

        observed_dates.add(b.session_date)
        out.append(
            PriceBarViewDTO(
                bar_id=b.bar_id,
                dataset_id=b.dataset_id,
                instrument_id=b.instrument_id,
                provider_id=b.provider_id,
                venue_mic=b.venue_mic,
                granularity=b.granularity,
                session_date=b.session_date,
                open_str=open_s,
                high_str=high_s,
                low_str=low_s,
                close_str=close_s,
                volume_str=vol_s,
                currency=b.currency,
                effective_at=_format_utc(b.effective_at),
                known_at=_format_utc(b.known_at),
                is_synthetic=b.is_synthetic,
                adjusted_close_str=adj_close,
                total_return_close_str=tr_close,
                applied_override_id=applied_ov_id,
                content_hash=b.content_hash,
            )
        )

    if include_proxy:
        p_stmt = select(PriceProxyLink).where(
            PriceProxyLink.instrument_id == instrument_id
        )
        if as_of_known_at is not None:
            p_stmt = p_stmt.where(PriceProxyLink.known_at <= _parse_utc(as_of_known_at))
        links = list(session.scalars(p_stmt.order_by(PriceProxyLink.effective_from)))
        active_windows: list[tuple[PriceProxyLink, str, str]] = []
        for lnk in links:
            p_start = (
                max(start_date, lnk.effective_from)
                if start_date
                else lnk.effective_from
            )
            p_end = (
                min(end_date, lnk.effective_until) if end_date else lnk.effective_until
            )
            if p_end > p_start:
                active_windows.append((lnk, p_start, p_end))

        bars_by_proxy: dict[str, list[PriceBar]] = {}
        if active_windows:
            proxy_ids = sorted(
                {lnk.proxy_instrument_id for lnk, _, _ in active_windows}
            )
            min_start = min(p_start for _, p_start, _ in active_windows)
            max_end = max(p_end for _, _, p_end in active_windows)
            proxy_stmt = select(PriceBar).where(
                PriceBar.instrument_id.in_(proxy_ids),
                PriceBar.granularity == granularity,
                PriceBar.session_date >= min_start,
                PriceBar.session_date < max_end,
            )
            if as_of_known_at is not None:
                p_cutoff = _parse_utc(as_of_known_at)
                proxy_stmt = proxy_stmt.where(
                    PriceBar.known_at <= p_cutoff,
                    PriceBar.effective_at <= p_cutoff,
                    (
                        PriceBar.published_at.is_(None)
                        | (PriceBar.published_at <= p_cutoff)
                    ),
                )
            for pb in session.scalars(
                proxy_stmt.order_by(
                    PriceBar.session_date, PriceBar.known_at, PriceBar.bar_id
                )
            ):
                bars_by_proxy.setdefault(pb.instrument_id, []).append(pb)

        for lnk, p_start, p_end in active_windows:
            scale = Decimal(lnk.scale_factor_str)
            for pb in bars_by_proxy.get(lnk.proxy_instrument_id, []):
                if pb.session_date < p_start or pb.session_date >= p_end:
                    continue
                if pb.session_date in observed_dates:
                    continue
                if not _retention_allowed(pb.provider_id, pb.session_date):
                    continue
                out.append(
                    PriceBarViewDTO(
                        bar_id=pb.bar_id,
                        dataset_id=pb.dataset_id,
                        instrument_id=instrument_id,
                        provider_id=pb.provider_id,
                        venue_mic=pb.venue_mic,
                        granularity=pb.granularity,
                        session_date=pb.session_date,
                        open_str=str((Decimal(pb.open_str) * scale).normalize()),
                        high_str=str((Decimal(pb.high_str) * scale).normalize()),
                        low_str=str((Decimal(pb.low_str) * scale).normalize()),
                        close_str=str((Decimal(pb.close_str) * scale).normalize()),
                        volume_str=pb.volume_str,
                        currency=pb.currency,
                        effective_at=_format_utc(pb.effective_at),
                        known_at=_format_utc(pb.known_at),
                        is_synthetic=pb.is_synthetic,
                        is_proxy=True,
                        proxy_source_instrument_id=lnk.proxy_instrument_id,
                        content_hash=pb.content_hash,
                    )
                )
        out.sort(key=lambda r: (r.session_date, r.known_at, r.bar_id))

    return out


def compute_coverage_report(
    session: Session,
    *,
    instrument_id: str,
    start_date: str,
    end_date: str,
    as_of_known_at: str | None = None,
) -> CoverageReportDTO:
    """Explain coverage, gaps, conflicts, proxy segments, and downstream impact (Q233)."""
    inst = session.get(Instrument, instrument_id)
    if inst is None:
        raise PriceNotFoundError(f"instrument not found: {instrument_id}")

    bars = query_bitemporal_bars(
        session,
        instrument_id=instrument_id,
        start_date=start_date,
        end_date=end_date,
        as_of_known_at=as_of_known_at,
        include_proxy=True,
    )
    observed_dates = sorted({b.session_date for b in bars if not b.is_proxy})
    proxy_dates = sorted({b.session_date for b in bars if b.is_proxy})
    synthetic_dates = sorted({b.session_date for b in bars if b.is_synthetic})

    # Derive expected trading days from M07a calendars if binding exists, else weekdays
    day_expectations: list[dict[str, str]] = []
    cur = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    binding = session.scalar(
        select(InstrumentCalendarBinding).where(
            InstrumentCalendarBinding.instrument_id == instrument_id
        )
    )
    layers = load_calendar_layers(session) if binding is not None else []

    while cur <= end:
        d_str = cur.isoformat()
        status = "open" if cur.weekday() < 5 else "closed"
        if binding is not None and layers:
            binding_dict: dict[str, object] = {
                "binding_id": binding.binding_id,
                "instrument_id": binding.instrument_id,
                "trading_calendar_id": binding.trading_calendar_id,
                "settlement_calendar_id": binding.settlement_calendar_id,
                "bank_calendar_id": binding.bank_calendar_id,
                "settlement_cycle_days": binding.settlement_cycle_days,
                "default_settlement_cutoff_local": binding.default_settlement_cutoff_local,
                "timezone": binding.timezone,
                "effective_from": _format_utc(binding.effective_from),
                "effective_until": (
                    _format_utc(binding.effective_until)
                    if binding.effective_until is not None
                    else None
                ),
                "known_at": _format_utc(binding.known_at),
            }
            try:
                ctx = resolve_instrument_day(binding_dict, layers, d_str)
                status = ctx.trading.status
            except ValueError:
                pass
        day_expectations.append({"date": d_str, "status": status})
        cur += timedelta(days=1)

    expected_open = sum(
        1 for d in day_expectations if d["status"] in ("open", "early_close")
    )
    import maxfolio_native

    raw_gaps = maxfolio_native.classify_price_gaps_json(
        json.dumps(day_expectations),
        json.dumps(observed_dates),
        json.dumps([]),
        json.dumps(synthetic_dates),
        None,
    )
    gaps = cast(list[dict[str, str]], json.loads(raw_gaps))
    missing_count = sum(1 for g in gaps if g["gap_kind"] == "missing_unexplained")

    conflict_stmt = select(PriceConflict).where(
        PriceConflict.instrument_id == instrument_id,
        PriceConflict.session_date >= start_date,
        PriceConflict.session_date <= end_date,
    )
    if as_of_known_at is not None:
        cov_cutoff = _parse_utc(as_of_known_at)
        conflict_stmt = conflict_stmt.where(PriceConflict.detected_at <= cov_cutoff)
        all_conflicts = list(session.scalars(conflict_stmt))
        ov_rows = list(
            session.scalars(
                select(PriceOverride).where(
                    PriceOverride.instrument_id == instrument_id,
                    PriceOverride.target_conflict_id.is_not(None),
                    PriceOverride.known_at <= cov_cutoff,
                    PriceOverride.effective_at <= cov_cutoff,
                )
            )
        )
        rev_ids = {
            r.reverses_override_id
            for r in ov_rows
            if r.reverses_override_id is not None
        }
        resolved_conflict_ids = {
            r.target_conflict_id
            for r in ov_rows
            if r.target_conflict_id is not None
            and r.reverses_override_id is None
            and r.override_id not in rev_ids
        }
        conflicts = [
            c for c in all_conflicts if c.conflict_id not in resolved_conflict_ids
        ]
    else:
        conflict_stmt = conflict_stmt.where(
            PriceConflict.resolution_status == "unresolved"
        )
        conflicts = list(session.scalars(conflict_stmt))

    quar_stmt = select(PriceQuarantineRecord)
    if as_of_known_at is not None:
        quar_stmt = quar_stmt.where(
            PriceQuarantineRecord.quarantined_at <= _parse_utc(as_of_known_at)
        )
    quarantined = [
        q
        for q in session.scalars(quar_stmt)
        if q.payload_json.get("instrument_id") == instrument_id
    ]

    ratio = (
        round(len(set(observed_dates) | set(proxy_dates)) / expected_open, 4)
        if expected_open > 0
        else 1.0
    )
    return CoverageReportDTO(
        instrument_id=instrument_id,
        start_date=start_date,
        end_date=end_date,
        as_of_known_at=as_of_known_at,
        expected_open_sessions=expected_open,
        observed_sessions=len(observed_dates),
        completeness_ratio=min(ratio, 1.0),
        synthetic_bar_count=len(synthetic_dates),
        proxy_session_count=len(proxy_dates),
        unresolved_conflict_count=len(conflicts),
        quarantined_record_count=len(quarantined),
        gaps=gaps,
        downstream_impact={
            "missing_unexplained_sessions": missing_count,
            "blocks_backtest_confidence": missing_count > 0 or len(conflicts) > 0,
            "uses_synthetic_data": len(synthetic_dates) > 0,
            "uses_proxy_history": len(proxy_dates) > 0,
        },
    )


def compute_source_poll_plan(
    session: Session,
    *,
    environment: str,
    source_key: str,
    consecutive_failures: int = 0,
    base_seconds: int = 30,
    max_seconds: int = 900,
) -> dict[str, object]:
    """Compute adaptive transport & polling plan reusing M04b SourceHealthState (Q213)."""
    health = session.get(SourceHealthState, (environment, source_key))
    status = health.health_state if health is not None else "unknown"
    import maxfolio_native

    raw = maxfolio_native.compute_adaptive_poll_interval_json(
        status, consecutive_failures, base_seconds, max_seconds
    )
    return cast(dict[str, object], json.loads(raw))
