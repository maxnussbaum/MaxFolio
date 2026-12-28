"""End-to-end tests for M07a instrument master, dated symbols, provider registry, and tiered calendars."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import cast

import pytest
from fastapi.testclient import TestClient
from maxfolio import api
from maxfolio.calendars import (
    CalendarEventInputDTO,
    CalendarLayerDTO,
    OptionalDependencyError,
    export_layer_to_toml,
    list_calendar_events,
    load_repo_calendar_packs,
    parse_calendar_layer,
    persist_calendar_snapshot,
    record_calendar_event,
    resolve_day,
    validate_and_hash_layer,
)
from maxfolio.db import Base, DataManifest
from maxfolio.instruments import (
    CalendarBindingInputDTO,
    InstrumentConflictError,
    InstrumentInputDTO,
    MarketDataProviderInputDTO,
    SymbolMappingInputDTO,
    bind_instrument_calendar,
    list_instruments,
    list_providers,
    register_instrument,
    register_provider,
    register_symbol_mapping,
    resolve_instrument_behavior,
    resolve_symbol,
)
from sqlalchemy import Engine, create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

MANIFEST_HASH = "a" * 64
DEP_HASH = "b" * 64


@pytest.fixture
def sqlite_engine() -> Iterator[Engine]:
    eng = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(eng)
    with Session(eng) as session:
        session.add(
            DataManifest(
                manifest_hash=MANIFEST_HASH,
                release_version="0.1.0",
                dependency_lock_hash=DEP_HASH,
                data_source_version="synthetic-m07a",
                created_at=datetime(2024, 1, 1, tzinfo=UTC),
            )
        )
        session.commit()
    try:
        yield eng
    finally:
        eng.dispose()


@pytest.fixture
def client(sqlite_engine: Engine, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    monkeypatch.setattr(api, "engine", lambda: sqlite_engine)
    return TestClient(api.app)


def _seed_provider(session: Session) -> None:
    register_provider(
        session,
        MarketDataProviderInputDTO(
            provider_id="prov_free",
            display_name="Free Baseline Synth",
            tier="free_baseline",
            priority=10,
            enrichment_stage="core_reference",
            supported_classes=["etf", "equity", "fixed_income"],
            licensing_note="synthetic-only",
            retention_limit_days=365,
            manifest_hash=MANIFEST_HASH,
        ),
    )
    register_provider(
        session,
        MarketDataProviderInputDTO(
            provider_id="prov_costed",
            display_name="Costed Upgrade Synth",
            tier="costed_upgrade",
            priority=1,
            enrichment_stage="enrichment",
            supported_classes=["equity", "fixed_income"],
            licensing_note="synthetic-only",
            manifest_hash=MANIFEST_HASH,
        ),
    )
    session.flush()


def test_provider_registry_and_research_only_instruments(sqlite_engine: Engine) -> None:
    with Session(sqlite_engine) as session:
        _seed_provider(session)
        providers = list_providers(session)
        assert [p.provider_id for p in providers] == ["prov_costed", "prov_free"]
        assert [
            p.provider_id for p in list_providers(session, tier="free_baseline")
        ] == ["prov_free"]

        register_instrument(
            session,
            InstrumentInputDTO(
                instrument_id="inst_etf_vti",
                instrument_class="etf",
                currency="USD",
                is_research_only=False,
                primary_venue_mic="XNYS",
                description="Synthetic broad equity ETF",
                provenance_provider_id="prov_free",
                manifest_hash=MANIFEST_HASH,
                effective_at="2020-01-01T00:00:00Z",
                known_at="2020-01-01T00:00:00Z",
            ),
        )
        register_instrument(
            session,
            InstrumentInputDTO(
                instrument_id="inst_eq_underlying",
                instrument_class="equity",
                currency="USD",
                is_research_only=True,
                primary_venue_mic="XNYS",
                description="Underlying stock research only (Q209)",
                provenance_provider_id="prov_costed",
                manifest_hash=MANIFEST_HASH,
                effective_at="2020-01-01T00:00:00Z",
                known_at="2020-01-01T00:00:00Z",
            ),
        )
        session.commit()

        assert [
            i.instrument_id for i in list_instruments(session, is_research_only=True)
        ] == ["inst_eq_underlying"]
        assert [
            i.instrument_id for i in list_instruments(session, is_research_only=False)
        ] == ["inst_etf_vti"]


def test_reused_symbol_resolution_and_overlap_rejection(sqlite_engine: Engine) -> None:
    with Session(sqlite_engine) as session:
        _seed_provider(session)
        for iid in ("inst_old", "inst_new"):
            register_instrument(
                session,
                InstrumentInputDTO(
                    instrument_id=iid,
                    instrument_class="equity",
                    currency="USD",
                    is_research_only=False,
                    primary_venue_mic="XNYS",
                    description=f"Synthetic {iid}",
                    provenance_provider_id="prov_free",
                    manifest_hash=MANIFEST_HASH,
                    effective_at="2020-01-01T00:00:00Z",
                    known_at="2020-01-01T00:00:00Z",
                ),
            )
        register_symbol_mapping(
            session,
            "inst_old",
            SymbolMappingInputDTO(
                mapping_id="map_old",
                symbol="ABC",
                venue_mic="XNYS",
                effective_from="2020-01-01T00:00:00Z",
                effective_until="2023-06-01T00:00:00Z",
                known_at="2020-01-01T00:00:00Z",
                source_provider_id="prov_free",
            ),
        )
        register_symbol_mapping(
            session,
            "inst_new",
            SymbolMappingInputDTO(
                mapping_id="map_new",
                symbol="ABC",
                venue_mic="XNYS",
                effective_from="2023-06-01T00:00:00Z",
                effective_until=None,
                known_at="2023-06-01T00:00:00Z",
                source_provider_id="prov_free",
            ),
        )
        session.commit()

        r_early = resolve_symbol(
            session, "ABC", "XNYS", "2022-05-01T14:00:00Z", "2024-01-01T00:00:00Z"
        )
        r_late = resolve_symbol(
            session, "ABC", "XNYS", "2024-05-01T14:00:00Z", "2024-06-01T00:00:00Z"
        )
        assert r_early is not None and r_early.instrument_id == "inst_old"
        assert r_late is not None and r_late.instrument_id == "inst_new"

        with pytest.raises(InstrumentConflictError):
            register_symbol_mapping(
                session,
                "inst_new",
                SymbolMappingInputDTO(
                    mapping_id="map_overlap",
                    symbol="ABC",
                    venue_mic="XNYS",
                    effective_from="2022-01-01T00:00:00Z",
                    effective_until="2023-01-01T00:00:00Z",
                    known_at="2020-01-01T00:00:00Z",
                    source_provider_id="prov_free",
                ),
            )


def test_adapter_export_round_trip_and_equity_vs_bond_calendar(
    sqlite_engine: Engine, tmp_path: Path
) -> None:
    # Tier 3 fake Python adapter layer for 2024-12-26 (overridden by Tier 1 repo pack).
    adapter_layer = validate_and_hash_layer(
        {
            "schema_version": "1",
            "calendar_id": "XNYS",
            "calendar_kind": "trading",
            "tier": "python_adapter",
            "tier_id": "adapter:fake_pmc:1.0.0",
            "timezone": "America/New_York",
            "effective_from": "2024-12-26",
            "effective_until": "2024-12-27",
            "provenance_source": "synthetic_fake_adapter",
            "days": {
                "2024-12-26": {
                    "status": "open",
                    "sessions": [
                        {
                            "kind": "regular",
                            "open_utc": "2024-12-26T14:30:00Z",
                            "close_utc": "2024-12-26T21:00:00Z",
                        }
                    ],
                },
                "2024-12-27": {
                    "status": "open",
                    "sessions": [
                        {
                            "kind": "regular",
                            "open_utc": "2024-12-27T14:30:00Z",
                            "close_utc": "2024-12-27T21:00:00Z",
                        }
                    ],
                },
            },
        }
    )
    exported = export_layer_to_toml(adapter_layer, tmp_path / "frozen.toml")
    reparsed = parse_calendar_layer(exported.read_text(encoding="utf-8"), "toml")
    assert reparsed.content_hash == adapter_layer.content_hash

    packs = load_repo_calendar_packs()
    # ExceptionalOverride beats both DeclarativePack and PythonAdapter on 2024-12-26.
    dec26 = resolve_day([adapter_layer, *packs], "XNYS", "trading", "2024-12-26")
    assert dec26.winning_tier == "exceptional_override"
    assert dec26.status == "exceptional_closure"
    # PythonAdapter answers uncovered 2024-12-27 cleanly.
    dec27 = resolve_day([adapter_layer, *packs], "XNYS", "trading", "2024-12-27")
    assert dec27.winning_tier == "python_adapter"
    assert dec27.is_trading_day is True

    with Session(sqlite_engine) as session:
        _seed_provider(session)
        persist_calendar_snapshot(session, adapter_layer)
        # Idempotent repeat persist returns same snapshot ID.
        snap2 = persist_calendar_snapshot(session, adapter_layer)
        assert snap2.content_hash == adapter_layer.content_hash

        # Equity vs Bond divergence on Columbus Day (2024-10-14).
        register_instrument(
            session,
            InstrumentInputDTO(
                instrument_id="inst_eq",
                instrument_class="equity",
                currency="USD",
                primary_venue_mic="XNYS",
                description="Equity",
                provenance_provider_id="prov_free",
                manifest_hash=MANIFEST_HASH,
                effective_at="2024-01-01T00:00:00Z",
                known_at="2024-01-01T00:00:00Z",
            ),
        )
        register_instrument(
            session,
            InstrumentInputDTO(
                instrument_id="inst_bond",
                instrument_class="fixed_income",
                currency="USD",
                primary_venue_mic="XNYS",
                description="US Treasury Bond",
                provenance_provider_id="prov_free",
                manifest_hash=MANIFEST_HASH,
                effective_at="2024-01-01T00:00:00Z",
                known_at="2024-01-01T00:00:00Z",
            ),
        )
        bind_instrument_calendar(
            session,
            "inst_eq",
            CalendarBindingInputDTO(
                binding_id="bind_eq",
                trading_calendar_id="XNYS",
                settlement_calendar_id="US_FEDWIRE",
                bank_calendar_id="US_FEDWIRE",
                settlement_cycle_days=1,
                default_settlement_cutoff_local="18:00",
                timezone="America/New_York",
                effective_from="2024-05-28T00:00:00Z",
                known_at="2024-05-01T00:00:00Z",
            ),
        )
        bind_instrument_calendar(
            session,
            "inst_bond",
            CalendarBindingInputDTO(
                binding_id="bind_bond",
                trading_calendar_id="SIFMA_US",
                settlement_calendar_id="US_FEDWIRE",
                bank_calendar_id="US_FEDWIRE",
                settlement_cycle_days=1,
                default_settlement_cutoff_local="15:00",
                timezone="America/New_York",
                effective_from="2024-01-01T00:00:00Z",
                known_at="2024-01-01T00:00:00Z",
            ),
        )
        session.commit()

        eq_ctx = resolve_instrument_behavior(session, "inst_eq", "2024-10-14")
        bond_ctx = resolve_instrument_behavior(session, "inst_bond", "2024-10-14")
        assert eq_ctx.trading.is_trading_day is True
        assert eq_ctx.settlement.is_settlement_day is False
        assert eq_ctx.bank.is_bank_day is False
        assert bond_ctx.trading.is_trading_day is False
        assert bond_ctx.default_settlement_cutoff_local == "15:00"

        # Unified event calendar.
        record_calendar_event(
            session,
            CalendarEventInputDTO(
                event_id="evt_columbus",
                event_kind="settlement_holiday",
                title="Columbus Day Fedwire Closure",
                effective_at="2024-10-14T00:00:00Z",
                known_at="2024-01-01T00:00:00Z",
                local_date="2024-10-14",
                calendar_id="US_FEDWIRE",
                source_provider_id="prov_free",
            ),
        )
        session.commit()
        events = list_calendar_events(session, event_kind="settlement_holiday")
        assert len(events) == 1
        assert events[0].event_id == "evt_columbus"


def test_api_routes_end_to_end(client: TestClient) -> None:
    resp = client.post(
        "/api/v1/market-data/providers",
        json={
            "provider_id": "prov_api",
            "display_name": "API Synth",
            "tier": "free_baseline",
            "priority": 1,
            "enrichment_stage": "core_reference",
            "supported_classes": ["etf", "equity"],
            "licensing_note": "synthetic",
            "manifest_hash": MANIFEST_HASH,
        },
    )
    assert resp.status_code == 200

    assert (
        client.post(
            "/api/v1/instruments",
            json={
                "instrument_id": "inst_api_1",
                "instrument_class": "etf",
                "currency": "USD",
                "is_research_only": False,
                "primary_venue_mic": "XNYS",
                "description": "API ETF 1",
                "provenance_provider_id": "prov_api",
                "manifest_hash": MANIFEST_HASH,
                "effective_at": "2020-01-01T00:00:00Z",
                "known_at": "2020-01-01T00:00:00Z",
            },
        ).status_code
        == 200
    )

    assert (
        client.post(
            "/api/v1/instruments/inst_api_1/symbols",
            json={
                "mapping_id": "map_api_1",
                "symbol": "TEST",
                "venue_mic": "XNYS",
                "effective_from": "2020-01-01T00:00:00Z",
                "effective_until": "2025-01-01T00:00:00Z",
                "known_at": "2020-01-01T00:00:00Z",
                "source_provider_id": "prov_api",
            },
        ).status_code
        == 200
    )

    resolved = client.get(
        "/api/v1/instruments/resolve",
        params={
            "symbol": "TEST",
            "venue_mic": "XNYS",
            "effective_at": "2024-07-03T15:00:00Z",
            "as_of_known_at": "2024-08-01T00:00:00Z",
        },
    )
    assert resolved.status_code == 200
    assert cast(dict[str, object], resolved.json())["instrument_id"] == "inst_api_1"

    early = client.get(
        "/api/v1/calendars/resolve",
        params={
            "calendar_id": "XNYS",
            "calendar_kind": "trading",
            "target_date": "2024-07-03",
        },
    )
    assert early.status_code == 200
    assert cast(dict[str, object], early.json())["is_early_close"] is True

    stl = client.get(
        "/api/v1/calendars/settlement",
        params={
            "trade_date": "2024-10-11",
            "cycle_days": 1,
            "settlement_calendar_id": "US_FEDWIRE",
        },
    )
    assert stl.status_code == 200
    assert cast(dict[str, object], stl.json())["settlement_date"] == "2024-10-15"

    # Uncovered date fails closed with 422.
    missing = client.get(
        "/api/v1/calendars/resolve",
        params={
            "calendar_id": "XNYS",
            "calendar_kind": "trading",
            "target_date": "2029-01-02",
        },
    )
    assert missing.status_code == 422


def test_optional_adapter_missing_raises_explicit_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import importlib

    from maxfolio.calendars import (
        ExchangeCalendarsAdapter,
        PandasMarketCalendarsAdapter,
    )

    def _raise_missing(name: str) -> object:
        raise ImportError(f"simulated missing optional package: {name}")

    monkeypatch.setattr(importlib, "import_module", _raise_missing)
    for adapter in (PandasMarketCalendarsAdapter(), ExchangeCalendarsAdapter()):
        with pytest.raises(OptionalDependencyError):
            _ = adapter.fetch_layer("XNYS", "2024-07-01", "2024-07-05")
    # Sanity check DTO validation works independently.
    assert (
        str(cast(object, CalendarLayerDTO.model_fields["schema_version"].default))
        == "1"
    )


def test_review_regressions_conflicts_snapshots_and_bad_queries(
    client: TestClient, sqlite_engine: Engine
) -> None:
    # 1. POST /api/v1/calendars/snapshots accepts CalendarLayerInputDTO (declared_content_hash).
    snap_body: dict[str, object] = {
        "schema_version": "1",
        "calendar_id": "XNYS",
        "calendar_kind": "trading",
        "tier": "python_adapter",
        "tier_id": "adapter:fake:2.0",
        "timezone": "America/New_York",
        "effective_from": "2024-12-30",
        "effective_until": "2024-12-30",
        "provenance_source": "synthetic_regression",
        "days": {
            "2024-12-30": {
                "status": "open",
                "sessions": [
                    {
                        "kind": "regular",
                        "open_utc": "2024-12-30T14:30:00Z",
                        "close_utc": "2024-12-30T21:00:00Z",
                    }
                ],
            }
        },
    }
    s1 = client.post("/api/v1/calendars/snapshots", json=snap_body)
    assert s1.status_code == 200
    s2 = client.post("/api/v1/calendars/snapshots", json=snap_body)
    assert s2.status_code == 200
    assert s2.json() == s1.json()

    # 2. Conflicting provider retry returns 409 instead of silent 200.
    prov_body: dict[str, object] = {
        "provider_id": "prov_reg",
        "display_name": "Reg Provider",
        "tier": "free_baseline",
        "priority": 5,
        "enrichment_stage": "core_reference",
        "supported_classes": ["etf"],
        "licensing_note": "synthetic",
        "manifest_hash": MANIFEST_HASH,
    }
    assert (
        client.post("/api/v1/market-data/providers", json=prov_body).status_code == 200
    )
    conflict_prov = dict(prov_body)
    conflict_prov["tier"] = "costed_upgrade"
    assert (
        client.post("/api/v1/market-data/providers", json=conflict_prov).status_code
        == 409
    )

    # 3. Calendar event conflict returns 409 (not 422); bad start_date returns 422 (not 500).
    evt_body: dict[str, object] = {
        "event_id": "evt_reg",
        "event_kind": "macro_release",
        "title": "CPI Synthetic",
        "effective_at": "2024-10-15T12:30:00Z",
        "known_at": "2024-10-01T00:00:00Z",
        "local_date": "2024-10-15",
        "source_provider_id": "prov_reg",
    }
    assert client.post("/api/v1/calendars/events", json=evt_body).status_code == 200
    conflict_evt = dict(evt_body)
    conflict_evt["title"] = "Tampered CPI"
    assert client.post("/api/v1/calendars/events", json=conflict_evt).status_code == 409
    assert (
        client.get(
            "/api/v1/calendars/events", params={"start_date": "not-a-date"}
        ).status_code
        == 422
    )

    # 4. Instrument calendar-day endpoint returns 200 normally and 422 on bad as_of_known_at.
    assert (
        client.post(
            "/api/v1/instruments",
            json={
                "instrument_id": "inst_reg_1",
                "instrument_class": "etf",
                "currency": "USD",
                "is_research_only": False,
                "primary_venue_mic": "XNYS",
                "description": "Regression ETF",
                "provenance_provider_id": "prov_reg",
                "manifest_hash": MANIFEST_HASH,
                "effective_at": "2024-01-01T00:00:00Z",
                "known_at": "2024-01-01T00:00:00Z",
            },
        ).status_code
        == 200
    )
    # Invalid symbol & invalid cutoff return 422 (not 409).
    assert (
        client.post(
            "/api/v1/instruments/inst_reg_1/symbols",
            json={
                "mapping_id": "map_bad_sym",
                "symbol": "lowercase",
                "venue_mic": "XNYS",
                "effective_from": "2024-01-01T00:00:00Z",
                "known_at": "2024-01-01T00:00:00Z",
                "source_provider_id": "prov_reg",
            },
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/api/v1/instruments/inst_reg_1/calendars",
            json={
                "binding_id": "bind_bad_cutoff",
                "trading_calendar_id": "XNYS",
                "settlement_calendar_id": "US_FEDWIRE",
                "bank_calendar_id": "US_FEDWIRE",
                "settlement_cycle_days": 1,
                "default_settlement_cutoff_local": "99:99",
                "timezone": "America/New_York",
                "effective_from": "2024-05-28T00:00:00Z",
                "known_at": "2024-05-01T00:00:00Z",
            },
        ).status_code
        == 422
    )
    bind_resp = client.post(
        "/api/v1/instruments/inst_reg_1/calendars",
        json={
            "binding_id": "bind_reg_1",
            "trading_calendar_id": "XNYS",
            "settlement_calendar_id": "US_FEDWIRE",
            "bank_calendar_id": "US_FEDWIRE",
            "settlement_cycle_days": 1,
            "default_settlement_cutoff_local": "18:00",
            "timezone": "America/New_York",
            "effective_from": "2024-05-28T00:00:00Z",
            "known_at": "2024-05-01T00:00:00Z",
        },
    )
    assert bind_resp.status_code == 200
    # Conflicting binding_id retry returns 409.
    assert (
        client.post(
            "/api/v1/instruments/inst_reg_1/calendars",
            json={
                "binding_id": "bind_reg_1",
                "trading_calendar_id": "XNYS",
                "settlement_calendar_id": "US_FEDWIRE",
                "bank_calendar_id": "US_FEDWIRE",
                "settlement_cycle_days": 2,
                "timezone": "America/New_York",
                "effective_from": "2024-05-28T00:00:00Z",
                "known_at": "2024-05-01T00:00:00Z",
            },
        ).status_code
        == 409
    )
    assert (
        client.get(
            "/api/v1/instruments/inst_reg_1/calendar-day",
            params={"target_date": "2024-10-14"},
        ).status_code
        == 200
    )
    assert (
        client.get(
            "/api/v1/instruments/inst_reg_1/calendar-day",
            params={"target_date": "2024-10-14", "as_of_known_at": "bad-ts"},
        ).status_code
        == 422
    )

    # 5. Direct DB overlapping bindings with tied known_at fail closed via Rust resolver.
    from maxfolio.db import InstrumentCalendarBinding
    from maxfolio.instruments import InstrumentError, get_instrument_calendar_binding

    with Session(sqlite_engine) as session:
        session.add(
            InstrumentCalendarBinding(
                binding_id="bind_reg_tie",
                instrument_id="inst_reg_1",
                trading_calendar_id="XNYS",
                settlement_calendar_id="US_FEDWIRE",
                bank_calendar_id="US_FEDWIRE",
                settlement_cycle_days=1,
                default_settlement_cutoff_local="18:00",
                timezone="America/New_York",
                effective_from=datetime(2024, 5, 28, tzinfo=UTC),
                effective_until=None,
                known_at=datetime(2024, 5, 1, tzinfo=UTC),
                content_hash="c" * 64,
            )
        )
        session.commit()
        with pytest.raises(InstrumentError, match="overlapping"):
            get_instrument_calendar_binding(
                session, "inst_reg_1", "2024-10-14T12:00:00Z", "2024-10-14T23:59:59Z"
            )
