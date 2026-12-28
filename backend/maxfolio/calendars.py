"""Tiered calendar pack loading, optional Python adapters, snapshots, and unified event calendar (M07a)."""

from __future__ import annotations

import hashlib
import importlib
import json
from collections.abc import Sequence
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Literal, Protocol, Self, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import CalendarSnapshot, MarketEventCalendar

CalendarKind = Literal["trading", "settlement", "bank", "exceptional_override"]
CalendarTierKind = Literal["exceptional_override", "declarative_pack", "python_adapter"]
DayStatus = Literal["open", "early_close", "holiday", "weekend", "exceptional_closure"]
SessionKind = Literal["pre_market", "regular", "after_hours", "auction", "extended"]
UnifiedEventKind = Literal[
    "macro_release",
    "dividend_ex_date",
    "dividend_pay_date",
    "corporate_action",
    "rebalance_window",
    "trading_halt",
    "exchange_early_close",
    "settlement_holiday",
    "bank_holiday",
    "custom",
]

REPO_CALENDARS_DIR = Path(__file__).resolve().parents[2] / "config" / "calendars"


class CalendarError(ValueError):
    """Base error for calendar loading, adaptation, persistence, and resolution."""


class CalendarConflictError(CalendarError):
    """Raised when an immutable calendar snapshot or event conflicts with an existing record."""


class OptionalDependencyError(CalendarError):
    """Raised when an optional calendar adapter library is not installed."""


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


def _toml_escape(value: str) -> str:
    return json.dumps(value)


class SessionWindowDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    kind: SessionKind
    open_utc: str
    close_utc: str


class CalendarDayEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    status: DayStatus
    sessions: list[SessionWindowDTO] = Field(default_factory=list)
    settlement_cutoff_utc: str | None = None
    reason: str | None = None


class CalendarLayerInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: str = "1"
    calendar_id: str
    calendar_kind: CalendarKind
    tier: CalendarTierKind
    tier_id: str
    timezone: str
    effective_from: str
    effective_until: str
    provenance_source: str
    declared_content_hash: str | None = None
    days: dict[str, CalendarDayEntryDTO]


class CalendarLayerDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: str = "1"
    calendar_id: str
    calendar_kind: CalendarKind
    tier: CalendarTierKind
    tier_id: str
    timezone: str
    effective_from: str
    effective_until: str
    provenance_source: str
    content_hash: str
    days: dict[str, CalendarDayEntryDTO]


class ResolvedDayDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    date: str
    calendar_id: str
    calendar_kind: CalendarKind
    status: DayStatus
    sessions: list[SessionWindowDTO]
    regular_open_utc: str | None = None
    regular_close_utc: str | None = None
    settlement_cutoff_utc: str | None = None
    is_trading_day: bool
    is_early_close: bool
    is_settlement_day: bool
    is_bank_day: bool
    winning_tier: CalendarTierKind
    winning_tier_id: str
    winning_source_hash: str
    reason: str | None = None


class InstrumentDayContextDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    instrument_id: str
    date: str
    settlement_cycle_days: int
    default_settlement_cutoff_local: str | None = None
    timezone: str
    trading: ResolvedDayDTO
    settlement: ResolvedDayDTO
    bank: ResolvedDayDTO


class SettlementDateResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    trade_date: str
    settlement_date: str
    settlement_cycle_days: int
    settlement_calendar_id: str
    skipped_settlement_holidays: list[str]
    skipped_weekends: list[str]
    winning_tier_ids: list[str]
    snapshot_hash: str


class CalendarSnapshotRecordDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    snapshot_id: str
    calendar_id: str
    calendar_kind: CalendarKind
    tier: CalendarTierKind
    tier_id: str
    timezone: str
    effective_from: str
    effective_until: str
    provenance_source: str
    content_hash: str


class CalendarEventInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str
    event_kind: UnifiedEventKind
    title: str
    effective_at: str
    known_at: str
    published_at: str | None = None
    local_date: str
    instrument_id: str | None = None
    calendar_id: str | None = None
    source_provider_id: str
    metadata: dict[str, object] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _validate(self) -> Self:
        import maxfolio_native

        if not self.event_id.strip():
            raise ValueError("event_id must be non-empty")
        if not self.title.strip():
            raise ValueError("title must be non-empty")
        _ = date.fromisoformat(self.local_date)
        object.__setattr__(
            self,
            "effective_at",
            maxfolio_native.Timestamp(self.effective_at).to_rfc3339(),
        )
        object.__setattr__(
            self, "known_at", maxfolio_native.Timestamp(self.known_at).to_rfc3339()
        )
        if self.published_at is not None:
            object.__setattr__(
                self,
                "published_at",
                maxfolio_native.Timestamp(self.published_at).to_rfc3339(),
            )
        return self


class CalendarEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str
    event_kind: UnifiedEventKind
    title: str
    effective_at: str
    known_at: str
    published_at: str | None = None
    local_date: str
    instrument_id: str | None = None
    calendar_id: str | None = None
    source_provider_id: str
    provenance_hash: str
    metadata: dict[str, object]


class CalendarAdapter(Protocol):
    """Protocol for pluggable Python calendar library adapters (Tier 3 pass-through)."""

    adapter_name: str

    def fetch_layer(
        self,
        calendar_id: str,
        start_date: str,
        end_date: str,
        *,
        calendar_kind: CalendarKind = "trading",
    ) -> CalendarLayerDTO: ...


class _TimestampLike(Protocol):
    def strftime(self, fmt: str) -> str: ...
    def tz_convert(self, tz: str) -> _TimestampLike: ...


class _IndexLike(Protocol):
    def strftime(self, fmt: str) -> _ListLike: ...


class _ListLike(Protocol):
    def tolist(self) -> list[str]: ...


class _RowLike(Protocol):
    def __getitem__(self, key: str) -> _TimestampLike: ...


class _ScheduleLike(Protocol):
    @property
    def index(self) -> _IndexLike: ...
    def iterrows(self) -> Sequence[tuple[_TimestampLike, _RowLike]]: ...


class _LocIndexerLike(Protocol):
    def __getitem__(self, key: slice) -> _ScheduleLike: ...


class _IndexedScheduleLike(_ScheduleLike, Protocol):
    @property
    def loc(self) -> _LocIndexerLike: ...


class _PmcCalendarLike(Protocol):
    tz: object

    def schedule(self, *, start_date: str, end_date: str) -> _ScheduleLike: ...
    def early_closes(self, schedule: _ScheduleLike) -> _ScheduleLike: ...


class _PmcModuleLike(Protocol):
    __version__: str

    def get_calendar(self, name: str) -> _PmcCalendarLike: ...


class _XcalCalendarLike(Protocol):
    tz: object
    schedule: _IndexedScheduleLike
    early_closes: _IndexLike


class _XcalModuleLike(Protocol):
    __version__: str

    def get_calendar(self, name: str) -> _XcalCalendarLike: ...


def _build_adapter_days(
    start_date: str,
    end_date: str,
    schedule_map: dict[str, tuple[str, str]],
    early_closes: set[str],
) -> dict[str, object]:
    days: dict[str, object] = {}
    start = date.fromisoformat(start_date)
    end = date.fromisoformat(end_date)
    cursor = start
    while cursor <= end:
        key = cursor.isoformat()
        if key in schedule_map:
            open_utc, close_utc = schedule_map[key]
            status: DayStatus = "early_close" if key in early_closes else "open"
            days[key] = {
                "status": status,
                "sessions": [
                    {"kind": "regular", "open_utc": open_utc, "close_utc": close_utc}
                ],
            }
        elif cursor.weekday() >= 5:
            days[key] = {"status": "weekend", "sessions": []}
        else:
            days[key] = {"status": "holiday", "sessions": []}
        cursor = date.fromordinal(cursor.toordinal() + 1)
    return days


class PandasMarketCalendarsAdapter:
    """Optional Tier 3 adapter wrapping `pandas_market_calendars`."""

    adapter_name: str = "pandas_market_calendars"

    def fetch_layer(
        self,
        calendar_id: str,
        start_date: str,
        end_date: str,
        *,
        calendar_kind: CalendarKind = "trading",
    ) -> CalendarLayerDTO:
        try:
            raw_mod = importlib.import_module("pandas_market_calendars")
        except ImportError as exc:
            raise OptionalDependencyError(
                "optional dependency 'pandas-market-calendars' is not installed; "
                "install the 'calendars' extra or use pinned TOML/JSON calendar packs"
            ) from exc
        # Optional dynamic import has no static stubs; narrow to the minimal Protocol shape used here.
        pmc = cast(_PmcModuleLike, cast(object, raw_mod))
        version = str(getattr(raw_mod, "__version__", "unknown"))
        cal = pmc.get_calendar(calendar_id)
        schedule = cal.schedule(start_date=start_date, end_date=end_date)
        early = set(cal.early_closes(schedule).index.strftime("%Y-%m-%d").tolist())
        schedule_map: dict[str, tuple[str, str]] = {}
        for idx, row in schedule.iterrows():
            key = idx.strftime("%Y-%m-%d")
            open_utc = (
                row["market_open"].tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            )
            close_utc = (
                row["market_close"].tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            )
            schedule_map[key] = (open_utc, close_utc)
        days = _build_adapter_days(start_date, end_date, schedule_map, early)
        payload: dict[str, object] = {
            "schema_version": "1",
            "calendar_id": calendar_id,
            "calendar_kind": calendar_kind,
            "tier": "python_adapter",
            "tier_id": f"adapter:{self.adapter_name}:{version}",
            "timezone": str(cal.tz),
            "effective_from": start_date,
            "effective_until": end_date,
            "provenance_source": f"python_adapter:{self.adapter_name}:{version}",
            "days": days,
        }
        return validate_and_hash_layer(payload)


class ExchangeCalendarsAdapter:
    """Optional Tier 3 adapter wrapping `exchange_calendars`."""

    adapter_name: str = "exchange_calendars"

    def fetch_layer(
        self,
        calendar_id: str,
        start_date: str,
        end_date: str,
        *,
        calendar_kind: CalendarKind = "trading",
    ) -> CalendarLayerDTO:
        try:
            raw_mod = importlib.import_module("exchange_calendars")
        except ImportError as exc:
            raise OptionalDependencyError(
                "optional dependency 'exchange-calendars' is not installed; "
                "install the 'calendars' extra or use pinned TOML/JSON calendar packs"
            ) from exc
        # Optional dynamic import has no static stubs; narrow to the minimal Protocol shape used here.
        xcals = cast(_XcalModuleLike, cast(object, raw_mod))
        version = str(getattr(raw_mod, "__version__", "unknown"))
        cal = xcals.get_calendar(calendar_id)
        schedule = cal.schedule.loc[start_date:end_date]
        early = {
            d
            for d in cal.early_closes.strftime("%Y-%m-%d").tolist()
            if start_date <= d <= end_date
        }
        schedule_map: dict[str, tuple[str, str]] = {}
        for idx, row in schedule.iterrows():
            key = idx.strftime("%Y-%m-%d")
            open_utc = row["open"].tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            close_utc = row["close"].tz_convert("UTC").strftime("%Y-%m-%dT%H:%M:%SZ")
            schedule_map[key] = (open_utc, close_utc)
        days = _build_adapter_days(start_date, end_date, schedule_map, early)
        payload: dict[str, object] = {
            "schema_version": "1",
            "calendar_id": calendar_id,
            "calendar_kind": calendar_kind,
            "tier": "python_adapter",
            "tier_id": f"adapter:{self.adapter_name}:{version}",
            "timezone": str(cal.tz),
            "effective_from": start_date,
            "effective_until": end_date,
            "provenance_source": f"python_adapter:{self.adapter_name}:{version}",
            "days": days,
        }
        return validate_and_hash_layer(payload)


def parse_calendar_layer(raw: str, fmt: Literal["toml", "json"]) -> CalendarLayerDTO:
    """Parse and validate a declarative TOML or JSON calendar layer using Rust."""
    import maxfolio_native

    try:
        parsed_json = maxfolio_native.parse_calendar_layer_json(raw, fmt)
    except ValueError as exc:
        raise CalendarError(str(exc)) from exc
    return CalendarLayerDTO.model_validate_json(parsed_json)


def validate_and_hash_layer(layer_input: dict[str, object]) -> CalendarLayerDTO:
    """Validate and SHA-256 hash a normalized calendar layer dict via Rust."""
    import maxfolio_native

    try:
        parsed_json = maxfolio_native.validate_and_hash_calendar_layer_json(
            json.dumps(layer_input, sort_keys=True, separators=(",", ":"))
        )
    except ValueError as exc:
        raise CalendarError(str(exc)) from exc
    return CalendarLayerDTO.model_validate_json(parsed_json)


def load_repo_calendar_packs(directory: Path | None = None) -> list[CalendarLayerDTO]:
    """Load and validate all checked-in TOML/JSON calendar packs from `config/calendars/`."""
    target = directory if directory is not None else REPO_CALENDARS_DIR
    if not target.exists():
        return []
    layers: list[CalendarLayerDTO] = []
    for path in sorted(target.iterdir()):
        if path.suffix == ".toml":
            layers.append(
                parse_calendar_layer(path.read_text(encoding="utf-8"), "toml")
            )
        elif path.suffix == ".json":
            layers.append(
                parse_calendar_layer(path.read_text(encoding="utf-8"), "json")
            )
    return layers


def serialize_layer_to_toml(layer: CalendarLayerDTO) -> str:
    """Serialize a validated CalendarLayerDTO into a deterministic, hash-pinned TOML pack."""
    lines = [
        f"schema_version = {_toml_escape(layer.schema_version)}",
        f"calendar_id = {_toml_escape(layer.calendar_id)}",
        f"calendar_kind = {_toml_escape(layer.calendar_kind)}",
        f"tier = {_toml_escape(layer.tier)}",
        f"tier_id = {_toml_escape(layer.tier_id)}",
        f"timezone = {_toml_escape(layer.timezone)}",
        f"effective_from = {_toml_escape(layer.effective_from)}",
        f"effective_until = {_toml_escape(layer.effective_until)}",
        f"provenance_source = {_toml_escape(layer.provenance_source)}",
        f"declared_content_hash = {_toml_escape(layer.content_hash)}",
        "",
    ]
    for day_key in sorted(layer.days.keys()):
        entry = layer.days[day_key]
        lines.append(f'[days."{day_key}"]')
        lines.append(f"status = {_toml_escape(entry.status)}")
        if entry.settlement_cutoff_utc is not None:
            lines.append(
                f"settlement_cutoff_utc = {_toml_escape(entry.settlement_cutoff_utc)}"
            )
        if entry.reason is not None:
            lines.append(f"reason = {_toml_escape(entry.reason)}")
        if not entry.sessions:
            lines.append("sessions = []")
        else:
            lines.append("sessions = [")
            for sess in entry.sessions:
                lines.append(
                    f"  {{ kind = {_toml_escape(sess.kind)}, "
                    f"open_utc = {_toml_escape(sess.open_utc)}, "
                    f"close_utc = {_toml_escape(sess.close_utc)} }},"
                )
            lines.append("]")
        lines.append("")
    return "\n".join(lines)


def export_layer_to_toml(layer: CalendarLayerDTO, path: Path) -> Path:
    """Write a frozen, hash-pinned TOML pack to disk and verify round-trip hash in Rust."""
    toml_text = serialize_layer_to_toml(layer)
    reparsed = parse_calendar_layer(toml_text, "toml")
    if reparsed.content_hash != layer.content_hash:
        raise CalendarError("exported TOML round-trip hash mismatch")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(toml_text, encoding="utf-8")
    return path


def _snapshot_row_to_dto(row: CalendarSnapshot) -> CalendarSnapshotRecordDTO:
    return CalendarSnapshotRecordDTO(
        snapshot_id=row.snapshot_id,
        calendar_id=row.calendar_id,
        calendar_kind=cast(CalendarKind, row.calendar_kind),
        tier=cast(CalendarTierKind, row.tier),
        tier_id=row.tier_id,
        timezone=row.timezone,
        effective_from=row.effective_from.isoformat(),
        effective_until=row.effective_until.isoformat(),
        provenance_source=row.provenance_source,
        content_hash=row.content_hash,
    )


def persist_calendar_snapshot(
    session: Session,
    layer: CalendarLayerDTO,
    *,
    snapshot_id: str | None = None,
) -> CalendarSnapshotRecordDTO:
    """Persist an immutable, SHA-256 hash-pinned CalendarSnapshot idempotently."""
    snap_id = (
        snapshot_id
        if snapshot_id is not None
        else f"cal_{layer.calendar_id.lower()}_{layer.content_hash[:16]}"
    )

    def _check_existing() -> CalendarSnapshotRecordDTO | None:
        by_hash = session.scalar(
            select(CalendarSnapshot).where(
                CalendarSnapshot.content_hash == layer.content_hash
            )
        )
        if by_hash is not None:
            if snapshot_id is not None and by_hash.snapshot_id != snapshot_id:
                raise CalendarConflictError(
                    f"calendar snapshot content_hash={layer.content_hash} already stored "
                    f"under snapshot_id={by_hash.snapshot_id}"
                )
            return _snapshot_row_to_dto(by_hash)
        by_id = session.get(CalendarSnapshot, snap_id)
        if by_id is not None:
            if by_id.content_hash != layer.content_hash:
                raise CalendarConflictError(
                    f"conflicting calendar snapshot already exists for snapshot_id={snap_id}"
                )
            return _snapshot_row_to_dto(by_id)
        return None

    existing = _check_existing()
    if existing is not None:
        return existing

    row = CalendarSnapshot(
        snapshot_id=snap_id,
        calendar_id=layer.calendar_id,
        calendar_kind=layer.calendar_kind,
        tier=layer.tier,
        tier_id=layer.tier_id,
        timezone=layer.timezone,
        effective_from=date.fromisoformat(layer.effective_from),
        effective_until=date.fromisoformat(layer.effective_until),
        provenance_source=layer.provenance_source,
        content_hash=layer.content_hash,
        payload=layer.model_dump(mode="json"),
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        existing_after = _check_existing()
        if existing_after is not None:
            return existing_after
        raise CalendarConflictError(
            f"failed to persist calendar snapshot {snap_id}: uniqueness conflict"
        ) from exc
    return _snapshot_row_to_dto(row)


def load_calendar_layers(
    session: Session,
    *,
    calendar_ids: Sequence[str] | None = None,
    extra_layers: Sequence[CalendarLayerDTO] = (),
    include_repo_packs: bool = True,
) -> list[CalendarLayerDTO]:
    """Gather calendar layers from DB snapshots, optional repo packs, and extra pass-through layers."""
    stmt = select(CalendarSnapshot)
    if calendar_ids is not None:
        stmt = stmt.where(CalendarSnapshot.calendar_id.in_(list(calendar_ids)))
    rows = session.scalars(stmt).all()
    layers: list[CalendarLayerDTO] = [
        CalendarLayerDTO.model_validate(row.payload) for row in rows
    ]
    if include_repo_packs:
        id_filter = set(calendar_ids) if calendar_ids is not None else None
        for pack in load_repo_calendar_packs():
            if id_filter is None or pack.calendar_id in id_filter:
                layers.append(pack)
    layers.extend(extra_layers)
    return layers


def resolve_day(
    layers: Sequence[CalendarLayerDTO],
    calendar_id: str,
    calendar_kind: CalendarKind,
    target_date: str,
) -> ResolvedDayDTO:
    """Resolve one day via the pure Rust tiered resolver."""
    import maxfolio_native

    payload = json.dumps([layer.model_dump(mode="json") for layer in layers])
    try:
        resolved_json = maxfolio_native.resolve_calendar_day_json(
            payload, calendar_id, calendar_kind, target_date
        )
    except ValueError as exc:
        raise CalendarError(str(exc)) from exc
    return ResolvedDayDTO.model_validate_json(resolved_json)


def resolve_instrument_day(
    binding: dict[str, object],
    layers: Sequence[CalendarLayerDTO],
    target_date: str,
) -> InstrumentDayContextDTO:
    """Resolve combined trading, settlement, and bank statuses for an instrument binding."""
    import maxfolio_native

    layers_json = json.dumps([layer.model_dump(mode="json") for layer in layers])
    binding_json = json.dumps(binding)
    try:
        resolved_json = maxfolio_native.resolve_instrument_day_json(
            binding_json, layers_json, target_date
        )
    except ValueError as exc:
        raise CalendarError(str(exc)) from exc
    return InstrumentDayContextDTO.model_validate_json(resolved_json)


def compute_settlement_date(
    trade_date: str,
    cycle_days: int,
    layers: Sequence[CalendarLayerDTO],
    settlement_calendar_id: str,
) -> SettlementDateResultDTO:
    """Compute `T+N` settlement date over settlement calendar layers via Rust."""
    import maxfolio_native

    if cycle_days < 0 or cycle_days > 10:
        raise CalendarError(
            f"invalid settlement cycle_days={cycle_days}: must be 0..=10"
        )
    layers_json = json.dumps([layer.model_dump(mode="json") for layer in layers])
    try:
        resolved_json = maxfolio_native.compute_settlement_date_json(
            trade_date, cycle_days, layers_json, settlement_calendar_id
        )
    except ValueError as exc:
        raise CalendarError(str(exc)) from exc
    return SettlementDateResultDTO.model_validate_json(resolved_json)


def record_calendar_event(
    session: Session,
    event: CalendarEventInputDTO,
) -> CalendarEventDTO:
    """Persist a unified market calendar event with deterministic provenance hash."""
    canonical = json.dumps(
        event.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
        allow_nan=False,
    ).encode("utf-8")
    provenance_hash = hashlib.sha256(canonical).hexdigest()

    existing = session.get(MarketEventCalendar, event.event_id)
    if existing is not None:
        if existing.provenance_hash != provenance_hash:
            raise CalendarConflictError(
                f"conflicting calendar event already exists for event_id={event.event_id}"
            )
        return _event_row_to_dto(existing)

    row = MarketEventCalendar(
        event_id=event.event_id,
        event_kind=event.event_kind,
        title=event.title,
        effective_at=_parse_utc(event.effective_at),
        known_at=_parse_utc(event.known_at),
        published_at=_parse_utc(event.published_at) if event.published_at else None,
        local_date=date.fromisoformat(event.local_date),
        instrument_id=event.instrument_id,
        calendar_id=event.calendar_id,
        source_provider_id=event.source_provider_id,
        provenance_hash=provenance_hash,
        metadata_json=dict(event.metadata),
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        existing_after = session.get(MarketEventCalendar, event.event_id)
        if existing_after is not None:
            if existing_after.provenance_hash != provenance_hash:
                raise CalendarConflictError(
                    f"conflicting calendar event already exists for event_id={event.event_id}"
                ) from exc
            return _event_row_to_dto(existing_after)
        raise CalendarError(
            f"invalid reference while recording calendar event {event.event_id}"
        ) from exc
    return _event_row_to_dto(row)


def list_calendar_events(
    session: Session,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    event_kind: UnifiedEventKind | None = None,
    instrument_id: str | None = None,
    calendar_id: str | None = None,
) -> list[CalendarEventDTO]:
    """Query unified market calendar events ordered deterministically."""
    stmt = select(MarketEventCalendar)
    if start_date is not None:
        try:
            parsed_start = date.fromisoformat(start_date)
        except ValueError as exc:
            raise CalendarError(f"invalid start_date {start_date!r}") from exc
        stmt = stmt.where(MarketEventCalendar.local_date >= parsed_start)
    if end_date is not None:
        try:
            parsed_end = date.fromisoformat(end_date)
        except ValueError as exc:
            raise CalendarError(f"invalid end_date {end_date!r}") from exc
        stmt = stmt.where(MarketEventCalendar.local_date <= parsed_end)
    if event_kind is not None:
        stmt = stmt.where(MarketEventCalendar.event_kind == event_kind)
    if instrument_id is not None:
        stmt = stmt.where(MarketEventCalendar.instrument_id == instrument_id)
    if calendar_id is not None:
        stmt = stmt.where(MarketEventCalendar.calendar_id == calendar_id)
    stmt = stmt.order_by(
        MarketEventCalendar.local_date.asc(),
        MarketEventCalendar.effective_at.asc(),
        MarketEventCalendar.event_id.asc(),
    )
    return [_event_row_to_dto(row) for row in session.scalars(stmt).all()]


def _event_row_to_dto(row: MarketEventCalendar) -> CalendarEventDTO:
    return CalendarEventDTO(
        event_id=row.event_id,
        event_kind=cast(UnifiedEventKind, row.event_kind),
        title=row.title,
        effective_at=_format_utc(row.effective_at),
        known_at=_format_utc(row.known_at),
        published_at=_format_utc(row.published_at) if row.published_at else None,
        local_date=row.local_date.isoformat(),
        instrument_id=row.instrument_id,
        calendar_id=row.calendar_id,
        source_provider_id=row.source_provider_id,
        provenance_hash=row.provenance_hash,
        metadata=dict(row.metadata_json),
    )
