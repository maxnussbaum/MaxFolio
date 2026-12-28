"""Instrument master, market data provider registry, dated symbol mappings, and calendar bindings (M07a)."""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from datetime import UTC, datetime
from typing import Literal, Self, cast

from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.calendars import (
    CalendarLayerDTO,
    InstrumentDayContextDTO,
    load_calendar_layers,
    resolve_instrument_day,
)
from maxfolio.db import (
    Instrument,
    InstrumentCalendarBinding,
    InstrumentSymbolMapping,
    MarketDataProvider,
)

MarketDataTier = Literal["free_baseline", "costed_upgrade"]
EnrichmentStage = Literal["discovery", "core_reference", "enrichment", "research_only"]
InstrumentClass = Literal[
    "etf",
    "equity",
    "cash_equivalent",
    "fixed_income",
    "mutual_fund",
    "option",
    "future",
    "other_approved",
]


class InstrumentError(ValueError):
    """Base error for instrument master, symbol mapping, or provider registry operations."""


class InstrumentNotFoundError(InstrumentError):
    """Raised when an instrument or required calendar binding does not exist."""


class InstrumentConflictError(InstrumentError):
    """Raised when an existing immutable record conflicts with a new write."""


def _parse_utc(raw: str) -> datetime:
    import maxfolio_native

    canonical = maxfolio_native.Timestamp(raw).to_rfc3339()
    return datetime.fromisoformat(canonical.replace("Z", "+00:00")).astimezone(UTC)


def _ensure_utc(value: datetime) -> datetime:
    return (
        value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
    )


def _format_utc(value: datetime) -> str:
    import maxfolio_native

    utc = _ensure_utc(value)
    return maxfolio_native.Timestamp(
        utc.isoformat().replace("+00:00", "Z")
    ).to_rfc3339()


def _sha256_canonical(payload: dict[str, object]) -> str:
    encoded = json.dumps(
        payload, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")
    return hashlib.sha256(encoded).hexdigest()


def _acquire_tx_advisory_lock(session: Session, namespace: str, key: str) -> None:
    """Serialize concurrent writers on PostgreSQL using a transaction-scoped advisory lock."""
    bind = session.get_bind()
    if bind.dialect.name != "postgresql":
        return
    digest = hashlib.sha256(f"{namespace}:{key}".encode()).digest()
    lock_id = int.from_bytes(digest[:8], byteorder="big", signed=True)
    session.execute(
        text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": lock_id}
    )


def _is_fk_violation(exc: IntegrityError) -> bool:
    """Detect foreign-key violations using structured DBAPI error metadata first."""
    orig: object = exc.orig
    if orig is not None:
        sqlstate: object = getattr(orig, "sqlstate", None) or getattr(
            orig, "pgcode", None
        )
        if sqlstate is not None:
            return str(sqlstate) == "23503"
        diag: object = getattr(orig, "diag", None)
        diag_state: object = (
            getattr(diag, "sqlstate", None) if diag is not None else None
        )
        if diag_state is not None:
            return str(diag_state) == "23503"
    return "foreign key" in str(exc).lower()


def _classify_rust_validation_error(exc: ValueError) -> InstrumentError:
    """Map Rust overlap/ambiguity errors to InstrumentConflictError (409) and validation errors to InstrumentError (422)."""
    msg = str(exc)
    if msg.startswith(("overlapping", "ambiguous")):
        return InstrumentConflictError(msg)
    return InstrumentError(msg)


class MarketDataProviderInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    provider_id: str
    display_name: str
    tier: MarketDataTier
    priority: int = Field(ge=0)
    enrichment_stage: EnrichmentStage
    supported_classes: list[InstrumentClass]
    licensing_note: str
    retention_limit_days: int | None = Field(default=None, gt=0)
    enabled: bool = True
    manifest_hash: str


class MarketDataProviderDTO(MarketDataProviderInputDTO):
    created_at: str


class InstrumentInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    instrument_id: str
    instrument_class: InstrumentClass
    currency: str
    is_research_only: bool = False
    primary_venue_mic: str
    description: str
    provenance_provider_id: str
    manifest_hash: str
    effective_at: str
    known_at: str
    published_at: str | None = None

    @model_validator(mode="after")
    def _validate(self) -> Self:
        import maxfolio_native

        _ = maxfolio_native.InstrumentId(self.instrument_id)
        if len(self.currency) != 3 or not self.currency.isupper():
            raise ValueError("currency must be a 3-letter uppercase ISO code")
        if len(self.primary_venue_mic) != 4 or not self.primary_venue_mic.isupper():
            raise ValueError("primary_venue_mic must be a 4-char uppercase MIC")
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


class InstrumentDTO(InstrumentInputDTO):
    content_hash: str


class SymbolMappingInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    mapping_id: str
    symbol: str
    venue_mic: str
    effective_from: str
    effective_until: str | None = None
    known_at: str
    published_at: str | None = None
    source_provider_id: str
    revision: int = Field(default=1, ge=1)

    @model_validator(mode="after")
    def _validate(self) -> Self:
        import maxfolio_native

        object.__setattr__(
            self,
            "effective_from",
            maxfolio_native.Timestamp(self.effective_from).to_rfc3339(),
        )
        if self.effective_until is not None:
            object.__setattr__(
                self,
                "effective_until",
                maxfolio_native.Timestamp(self.effective_until).to_rfc3339(),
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


class SymbolMappingDTO(SymbolMappingInputDTO):
    instrument_id: str
    content_hash: str


class CalendarBindingInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    binding_id: str
    trading_calendar_id: str
    settlement_calendar_id: str
    bank_calendar_id: str
    settlement_cycle_days: int = Field(ge=0, le=10)
    default_settlement_cutoff_local: str | None = None
    timezone: str
    effective_from: str
    effective_until: str | None = None
    known_at: str

    @model_validator(mode="after")
    def _validate(self) -> Self:
        import maxfolio_native

        object.__setattr__(
            self,
            "effective_from",
            maxfolio_native.Timestamp(self.effective_from).to_rfc3339(),
        )
        if self.effective_until is not None:
            object.__setattr__(
                self,
                "effective_until",
                maxfolio_native.Timestamp(self.effective_until).to_rfc3339(),
            )
        object.__setattr__(
            self, "known_at", maxfolio_native.Timestamp(self.known_at).to_rfc3339()
        )
        return self


class CalendarBindingDTO(CalendarBindingInputDTO):
    instrument_id: str
    content_hash: str


def _provider_matches(
    existing: MarketDataProvider, req: MarketDataProviderInputDTO
) -> bool:
    return (
        existing.display_name == req.display_name
        and existing.tier == req.tier
        and existing.priority == req.priority
        and existing.enrichment_stage == req.enrichment_stage
        and list(existing.supported_classes) == list(req.supported_classes)
        and existing.licensing_note == req.licensing_note
        and existing.retention_limit_days == req.retention_limit_days
        and existing.enabled == req.enabled
        and existing.manifest_hash == req.manifest_hash
    )


def register_provider(
    session: Session,
    provider: MarketDataProviderInputDTO,
) -> MarketDataProviderDTO:
    """Register or idempotently fetch a market data provider entry."""
    existing = session.get(MarketDataProvider, provider.provider_id)
    if existing is not None:
        if not _provider_matches(existing, provider):
            raise InstrumentConflictError(
                f"conflicting provider record for {provider.provider_id}"
            )
        return _provider_row_to_dto(existing)

    row = MarketDataProvider(
        provider_id=provider.provider_id,
        display_name=provider.display_name,
        tier=provider.tier,
        priority=provider.priority,
        enrichment_stage=provider.enrichment_stage,
        supported_classes=list(provider.supported_classes),
        licensing_note=provider.licensing_note,
        retention_limit_days=provider.retention_limit_days,
        enabled=provider.enabled,
        manifest_hash=provider.manifest_hash,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        existing_after = session.get(MarketDataProvider, provider.provider_id)
        if existing_after is not None:
            if not _provider_matches(existing_after, provider):
                raise InstrumentConflictError(
                    f"conflicting provider record for {provider.provider_id}"
                ) from exc
            return _provider_row_to_dto(existing_after)
        if _is_fk_violation(exc):
            raise InstrumentError(
                f"invalid reference while registering provider {provider.provider_id}"
            ) from exc
        raise InstrumentConflictError(
            f"failed to register provider {provider.provider_id}: uniqueness conflict"
        ) from exc
    return _provider_row_to_dto(row)


def list_providers(
    session: Session,
    *,
    tier: MarketDataTier | None = None,
    enabled_only: bool = False,
) -> list[MarketDataProviderDTO]:
    """List market data providers ordered deterministically by priority then provider_id."""
    stmt = select(MarketDataProvider)
    if tier is not None:
        stmt = stmt.where(MarketDataProvider.tier == tier)
    if enabled_only:
        stmt = stmt.where(MarketDataProvider.enabled.is_(True))
    stmt = stmt.order_by(
        MarketDataProvider.priority.asc(), MarketDataProvider.provider_id.asc()
    )
    return [_provider_row_to_dto(row) for row in session.scalars(stmt).all()]


def register_instrument(
    session: Session,
    instrument: InstrumentInputDTO,
) -> InstrumentDTO:
    """Persist an immutable Instrument master record idempotently."""
    content_hash = _sha256_canonical(instrument.model_dump(mode="json"))
    existing = session.get(Instrument, instrument.instrument_id)
    if existing is not None:
        if existing.content_hash != content_hash:
            raise InstrumentConflictError(
                f"conflicting instrument record for {instrument.instrument_id}"
            )
        return _instrument_row_to_dto(existing)

    row = Instrument(
        instrument_id=instrument.instrument_id,
        instrument_class=instrument.instrument_class,
        currency=instrument.currency,
        is_research_only=instrument.is_research_only,
        primary_venue_mic=instrument.primary_venue_mic,
        description=instrument.description,
        provenance_provider_id=instrument.provenance_provider_id,
        manifest_hash=instrument.manifest_hash,
        effective_at=_parse_utc(instrument.effective_at),
        known_at=_parse_utc(instrument.known_at),
        published_at=(
            _parse_utc(instrument.published_at) if instrument.published_at else None
        ),
        content_hash=content_hash,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        existing_after = session.get(Instrument, instrument.instrument_id)
        if existing_after is not None:
            if existing_after.content_hash != content_hash:
                raise InstrumentConflictError(
                    f"conflicting instrument record for {instrument.instrument_id}"
                ) from exc
            return _instrument_row_to_dto(existing_after)
        if _is_fk_violation(exc):
            raise InstrumentError(
                f"invalid reference while registering instrument {instrument.instrument_id}"
            ) from exc
        raise InstrumentConflictError(
            f"failed to register instrument {instrument.instrument_id}: uniqueness conflict"
        ) from exc
    return _instrument_row_to_dto(row)


def get_instrument(session: Session, instrument_id: str) -> InstrumentDTO:
    row = session.get(Instrument, instrument_id)
    if row is None:
        raise InstrumentNotFoundError(f"instrument {instrument_id!r} not found")
    return _instrument_row_to_dto(row)


def list_instruments(
    session: Session,
    *,
    is_research_only: bool | None = None,
    instrument_class: InstrumentClass | None = None,
) -> list[InstrumentDTO]:
    stmt = select(Instrument)
    if is_research_only is not None:
        stmt = stmt.where(Instrument.is_research_only.is_(is_research_only))
    if instrument_class is not None:
        stmt = stmt.where(Instrument.instrument_class == instrument_class)
    stmt = stmt.order_by(Instrument.instrument_id.asc())
    return [_instrument_row_to_dto(row) for row in session.scalars(stmt).all()]


def register_symbol_mapping(
    session: Session,
    instrument_id: str,
    mapping: SymbolMappingInputDTO,
) -> SymbolMappingDTO:
    """Validate non-overlap via Rust and persist a dated symbol mapping."""
    import maxfolio_native

    if session.get(Instrument, instrument_id) is None:
        raise InstrumentNotFoundError(f"instrument {instrument_id!r} not found")

    _acquire_tx_advisory_lock(
        session, "symbol_mapping", f"{mapping.symbol}:{mapping.venue_mic}"
    )

    candidate_rust: dict[str, object] = {
        "mapping_id": mapping.mapping_id,
        "instrument_id": instrument_id,
        "symbol": mapping.symbol,
        "venue_mic": mapping.venue_mic,
        "effective_from": mapping.effective_from,
        "effective_until": mapping.effective_until,
        "known_at": mapping.known_at,
        "published_at": mapping.published_at,
        "source_provider": mapping.source_provider_id,
        "revision": mapping.revision,
    }
    content_hash = _sha256_canonical(candidate_rust)

    existing_by_id = session.get(InstrumentSymbolMapping, mapping.mapping_id)
    if existing_by_id is not None:
        if existing_by_id.content_hash != content_hash:
            raise InstrumentConflictError(
                f"conflicting symbol mapping for mapping_id={mapping.mapping_id}"
            )
        return _mapping_row_to_dto(existing_by_id)

    existing_rows = session.scalars(
        select(InstrumentSymbolMapping).where(
            InstrumentSymbolMapping.symbol == mapping.symbol,
            InstrumentSymbolMapping.venue_mic == mapping.venue_mic,
        )
    ).all()
    rust_mappings: list[dict[str, object]] = [
        _mapping_row_to_rust_dict(r) for r in existing_rows
    ]
    rust_mappings.append(candidate_rust)

    try:
        maxfolio_native.validate_symbol_mappings_json(json.dumps(rust_mappings))
    except ValueError as exc:
        raise _classify_rust_validation_error(exc) from exc

    row = InstrumentSymbolMapping(
        mapping_id=mapping.mapping_id,
        instrument_id=instrument_id,
        symbol=mapping.symbol,
        venue_mic=mapping.venue_mic,
        effective_from=_parse_utc(mapping.effective_from),
        effective_until=(
            _parse_utc(mapping.effective_until) if mapping.effective_until else None
        ),
        known_at=_parse_utc(mapping.known_at),
        published_at=(
            _parse_utc(mapping.published_at) if mapping.published_at else None
        ),
        source_provider_id=mapping.source_provider_id,
        revision=mapping.revision,
        content_hash=content_hash,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        existing_after = session.get(InstrumentSymbolMapping, mapping.mapping_id)
        if existing_after is not None:
            if existing_after.content_hash != content_hash:
                raise InstrumentConflictError(
                    f"conflicting symbol mapping for mapping_id={mapping.mapping_id}"
                ) from exc
            return _mapping_row_to_dto(existing_after)
        if _is_fk_violation(exc):
            raise InstrumentError(
                f"invalid reference while registering symbol mapping {mapping.mapping_id}"
            ) from exc
        raise InstrumentConflictError(
            f"failed to register symbol mapping {mapping.mapping_id}: uniqueness conflict"
        ) from exc
    return _mapping_row_to_dto(row)


def resolve_symbol(
    session: Session,
    symbol: str,
    venue_mic: str,
    effective_at: str,
    as_of_known_at: str,
) -> SymbolMappingDTO | None:
    """Resolve a (possibly reused) ticker symbol at effective/known timestamps via Rust."""
    import maxfolio_native

    rows = session.scalars(
        select(InstrumentSymbolMapping).where(
            InstrumentSymbolMapping.symbol == symbol,
            InstrumentSymbolMapping.venue_mic == venue_mic,
        )
    ).all()
    if not rows:
        return None
    rust_mappings = [_mapping_row_to_rust_dict(r) for r in rows]
    try:
        resolved_json = maxfolio_native.resolve_symbol_mapping_json(
            json.dumps(rust_mappings), symbol, venue_mic, effective_at, as_of_known_at
        )
    except ValueError as exc:
        raise InstrumentError(str(exc)) from exc
    if resolved_json is None:
        return None
    parsed = cast(dict[str, object], json.loads(resolved_json))
    mapping_id = str(parsed["mapping_id"])
    row = next(r for r in rows if r.mapping_id == mapping_id)
    return _mapping_row_to_dto(row)


def bind_instrument_calendar(
    session: Session,
    instrument_id: str,
    binding: CalendarBindingInputDTO,
) -> CalendarBindingDTO:
    """Validate non-overlap via Rust and persist a versioned CalendarBinding."""
    import maxfolio_native

    parent = session.scalar(
        select(Instrument)
        .where(Instrument.instrument_id == instrument_id)
        .with_for_update()
    )
    if parent is None:
        raise InstrumentNotFoundError(f"instrument {instrument_id!r} not found")

    _acquire_tx_advisory_lock(session, "calendar_binding", instrument_id)

    candidate_rust: dict[str, object] = {
        "binding_id": binding.binding_id,
        "instrument_id": instrument_id,
        "trading_calendar_id": binding.trading_calendar_id,
        "settlement_calendar_id": binding.settlement_calendar_id,
        "bank_calendar_id": binding.bank_calendar_id,
        "settlement_cycle_days": binding.settlement_cycle_days,
        "default_settlement_cutoff_local": binding.default_settlement_cutoff_local,
        "timezone": binding.timezone,
        "effective_from": binding.effective_from,
        "effective_until": binding.effective_until,
        "known_at": binding.known_at,
    }
    content_hash = _sha256_canonical(candidate_rust)

    existing_by_id = session.get(InstrumentCalendarBinding, binding.binding_id)
    if existing_by_id is not None:
        if existing_by_id.content_hash != content_hash:
            raise InstrumentConflictError(
                f"conflicting calendar binding for binding_id={binding.binding_id}"
            )
        return _binding_row_to_dto(existing_by_id)

    existing_rows = session.scalars(
        select(InstrumentCalendarBinding).where(
            InstrumentCalendarBinding.instrument_id == instrument_id
        )
    ).all()
    rust_bindings = [_binding_row_to_rust_dict(r) for r in existing_rows]
    rust_bindings.append(candidate_rust)

    try:
        maxfolio_native.validate_calendar_bindings_json(json.dumps(rust_bindings))
    except ValueError as exc:
        raise _classify_rust_validation_error(exc) from exc

    row = InstrumentCalendarBinding(
        binding_id=binding.binding_id,
        instrument_id=instrument_id,
        trading_calendar_id=binding.trading_calendar_id,
        settlement_calendar_id=binding.settlement_calendar_id,
        bank_calendar_id=binding.bank_calendar_id,
        settlement_cycle_days=binding.settlement_cycle_days,
        default_settlement_cutoff_local=binding.default_settlement_cutoff_local,
        timezone=binding.timezone,
        effective_from=_parse_utc(binding.effective_from),
        effective_until=(
            _parse_utc(binding.effective_until) if binding.effective_until else None
        ),
        known_at=_parse_utc(binding.known_at),
        content_hash=content_hash,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError as exc:
        existing_after = session.get(InstrumentCalendarBinding, binding.binding_id)
        if existing_after is not None:
            if existing_after.content_hash != content_hash:
                raise InstrumentConflictError(
                    f"conflicting calendar binding for binding_id={binding.binding_id}"
                ) from exc
            return _binding_row_to_dto(existing_after)
        if _is_fk_violation(exc):
            raise InstrumentError(
                f"invalid reference while binding calendar {binding.binding_id}"
            ) from exc
        raise InstrumentConflictError(
            f"failed to bind calendar {binding.binding_id}: uniqueness conflict"
        ) from exc
    return _binding_row_to_dto(row)


def get_instrument_calendar_binding(
    session: Session,
    instrument_id: str,
    effective_at: str,
    as_of_known_at: str,
) -> CalendarBindingDTO:
    """Resolve the active CalendarBinding for an instrument via Rust (fail-closed on overlap)."""
    import maxfolio_native

    rows = session.scalars(
        select(InstrumentCalendarBinding).where(
            InstrumentCalendarBinding.instrument_id == instrument_id
        )
    ).all()
    if not rows:
        raise InstrumentNotFoundError(
            f"no calendar binding covers instrument {instrument_id!r} at {effective_at}"
        )
    rust_bindings = [_binding_row_to_rust_dict(r) for r in rows]
    try:
        resolved_json = maxfolio_native.resolve_calendar_binding_json(
            json.dumps(rust_bindings), instrument_id, effective_at, as_of_known_at
        )
    except ValueError as exc:
        msg = str(exc)
        if msg.startswith("no calendar binding covers"):
            raise InstrumentNotFoundError(msg) from exc
        raise InstrumentError(msg) from exc
    parsed = cast(dict[str, object], json.loads(resolved_json))
    binding_id = str(parsed["binding_id"])
    row = next(r for r in rows if r.binding_id == binding_id)
    return _binding_row_to_dto(row)


def resolve_instrument_behavior(
    session: Session,
    instrument_id: str,
    target_date: str,
    *,
    as_of_known_at: str | None = None,
    extra_layers: Sequence[CalendarLayerDTO] = (),
    include_repo_packs: bool = True,
) -> InstrumentDayContextDTO:
    """Resolve trading, settlement, and bank calendar statuses for an instrument on a date."""
    eff_iso = f"{target_date}T12:00:00Z"
    known_iso = (
        as_of_known_at if as_of_known_at is not None else f"{target_date}T23:59:59Z"
    )
    binding_dto = get_instrument_calendar_binding(
        session, instrument_id, eff_iso, known_iso
    )
    cal_ids = [
        binding_dto.trading_calendar_id,
        binding_dto.settlement_calendar_id,
        binding_dto.bank_calendar_id,
    ]
    layers = load_calendar_layers(
        session,
        calendar_ids=cal_ids,
        extra_layers=extra_layers,
        include_repo_packs=include_repo_packs,
    )
    binding_rust: dict[str, object] = {
        "binding_id": binding_dto.binding_id,
        "instrument_id": binding_dto.instrument_id,
        "trading_calendar_id": binding_dto.trading_calendar_id,
        "settlement_calendar_id": binding_dto.settlement_calendar_id,
        "bank_calendar_id": binding_dto.bank_calendar_id,
        "settlement_cycle_days": binding_dto.settlement_cycle_days,
        "default_settlement_cutoff_local": binding_dto.default_settlement_cutoff_local,
        "timezone": binding_dto.timezone,
        "effective_from": binding_dto.effective_from,
        "effective_until": binding_dto.effective_until,
        "known_at": binding_dto.known_at,
    }
    return resolve_instrument_day(binding_rust, layers, target_date)


def _provider_row_to_dto(row: MarketDataProvider) -> MarketDataProviderDTO:
    return MarketDataProviderDTO(
        provider_id=row.provider_id,
        display_name=row.display_name,
        tier=cast(MarketDataTier, row.tier),
        priority=row.priority,
        enrichment_stage=cast(EnrichmentStage, row.enrichment_stage),
        supported_classes=cast(list[InstrumentClass], list(row.supported_classes)),
        licensing_note=row.licensing_note,
        retention_limit_days=row.retention_limit_days,
        enabled=row.enabled,
        manifest_hash=row.manifest_hash,
        created_at=_format_utc(row.created_at),
    )


def _instrument_row_to_dto(row: Instrument) -> InstrumentDTO:
    return InstrumentDTO(
        instrument_id=row.instrument_id,
        instrument_class=cast(InstrumentClass, row.instrument_class),
        currency=row.currency,
        is_research_only=row.is_research_only,
        primary_venue_mic=row.primary_venue_mic,
        description=row.description,
        provenance_provider_id=row.provenance_provider_id,
        manifest_hash=row.manifest_hash,
        effective_at=_format_utc(row.effective_at),
        known_at=_format_utc(row.known_at),
        published_at=_format_utc(row.published_at) if row.published_at else None,
        content_hash=row.content_hash,
    )


def _mapping_row_to_rust_dict(row: InstrumentSymbolMapping) -> dict[str, object]:
    return {
        "mapping_id": row.mapping_id,
        "instrument_id": row.instrument_id,
        "symbol": row.symbol,
        "venue_mic": row.venue_mic,
        "effective_from": _format_utc(row.effective_from),
        "effective_until": (
            _format_utc(row.effective_until) if row.effective_until else None
        ),
        "known_at": _format_utc(row.known_at),
        "published_at": _format_utc(row.published_at) if row.published_at else None,
        "source_provider": row.source_provider_id,
        "revision": row.revision,
    }


def _mapping_row_to_dto(row: InstrumentSymbolMapping) -> SymbolMappingDTO:
    return SymbolMappingDTO(
        mapping_id=row.mapping_id,
        instrument_id=row.instrument_id,
        symbol=row.symbol,
        venue_mic=row.venue_mic,
        effective_from=_format_utc(row.effective_from),
        effective_until=(
            _format_utc(row.effective_until) if row.effective_until else None
        ),
        known_at=_format_utc(row.known_at),
        published_at=_format_utc(row.published_at) if row.published_at else None,
        source_provider_id=row.source_provider_id,
        revision=row.revision,
        content_hash=row.content_hash,
    )


def _binding_row_to_rust_dict(row: InstrumentCalendarBinding) -> dict[str, object]:
    return {
        "binding_id": row.binding_id,
        "instrument_id": row.instrument_id,
        "trading_calendar_id": row.trading_calendar_id,
        "settlement_calendar_id": row.settlement_calendar_id,
        "bank_calendar_id": row.bank_calendar_id,
        "settlement_cycle_days": row.settlement_cycle_days,
        "default_settlement_cutoff_local": row.default_settlement_cutoff_local,
        "timezone": row.timezone,
        "effective_from": _format_utc(row.effective_from),
        "effective_until": (
            _format_utc(row.effective_until) if row.effective_until else None
        ),
        "known_at": _format_utc(row.known_at),
    }


def _binding_row_to_dto(row: InstrumentCalendarBinding) -> CalendarBindingDTO:
    return CalendarBindingDTO(
        binding_id=row.binding_id,
        instrument_id=row.instrument_id,
        trading_calendar_id=row.trading_calendar_id,
        settlement_calendar_id=row.settlement_calendar_id,
        bank_calendar_id=row.bank_calendar_id,
        settlement_cycle_days=row.settlement_cycle_days,
        default_settlement_cutoff_local=row.default_settlement_cutoff_local,
        timezone=row.timezone,
        effective_from=_format_utc(row.effective_from),
        effective_until=(
            _format_utc(row.effective_until) if row.effective_until else None
        ),
        known_at=_format_utc(row.known_at),
        content_hash=row.content_hash,
    )
