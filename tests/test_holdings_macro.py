"""End-to-end tests for M07c holdings look-through, cycle detection, macro vintages,
yield curves, Parquet/DuckDB store, retention enforcement, and differential Python Decimal oracle.
"""

from __future__ import annotations

from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from maxfolio import api
from maxfolio.db import (
    Base,
    DataManifest,
    Instrument,
    MarketDataProvider,
    PriceRetentionPolicy,
)
from maxfolio.holdings_macro import (
    HoldingEntryInput,
    HoldingsCycleError,
    HoldingsMacroServiceError,
    HoldingsSnapshotCreate,
    MacroObservationCreate,
    MacroSeriesCreate,
    get_holdings_coverage,
    get_macro_vintages,
    get_yield_curve,
    ingest_holdings_fixture_pack,
    ingest_holdings_snapshot,
    ingest_macro_fixture_pack,
    ingest_macro_observation,
    register_macro_series,
    resolve_holdings_look_through,
)
from maxfolio.holdings_macro_store import (
    export_holdings_to_parquet,
    export_macro_to_parquet,
    query_holdings_parquet,
    query_macro_parquet,
)
from maxfolio.price_ingestion import RetentionDeniedError
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

REPO_ROOT = Path(__file__).resolve().parents[1]
HOLDINGS_FIXTURE = REPO_ROOT / "config" / "holdings" / "synthetic_holdings_v1.toml"
MACRO_FIXTURE = REPO_ROOT / "config" / "macro" / "synthetic_macro_vintages_v1.toml"


def _make_sqlite_engine() -> Engine:
    eng = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )

    @event.listens_for(eng, "connect")
    def _set_fk_pragma(dbapi_conn: object, _rec: object) -> None:
        from typing import Protocol, cast

        class _Cursor(Protocol):
            def execute(self, sql: str) -> object: ...
            def close(self) -> None: ...

        class _Conn(Protocol):
            def cursor(self) -> _Cursor: ...

        cursor = cast(_Conn, dbapi_conn).cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(eng)
    return eng


def _seed_reference_rows(session: Session) -> None:
    manifest_hash = "0" * 64
    session.add(
        DataManifest(
            manifest_hash=manifest_hash,
            release_version="0.1.0",
            dependency_lock_hash=manifest_hash,
            data_source_version="synthetic_seed_m07c",
            created_at=datetime(2024, 1, 1, tzinfo=UTC),
        )
    )
    session.flush()
    session.add(
        MarketDataProvider(
            provider_id="synth_prov_a",
            display_name="Synthetic Provider A",
            tier="free_baseline",
            priority=1,
            enrichment_stage="core_reference",
            supported_classes=["etf", "equity"],
            licensing_note="Synthetic only",
            retention_limit_days=None,
            enabled=True,
            manifest_hash=manifest_hash,
        )
    )
    session.flush()
    for inst_id in (
        "inst_synth_fof",
        "inst_synth_etf_a",
        "inst_synth_etf_b",
        "inst_synth_cyc_a",
        "inst_synth_cyc_b",
    ):
        session.add(
            Instrument(
                instrument_id=inst_id,
                instrument_class="etf",
                currency="USD",
                is_research_only=True,
                primary_venue_mic="XNYS",
                description=f"Synthetic instrument {inst_id}",
                provenance_provider_id="synth_prov_a",
                manifest_hash=manifest_hash,
                effective_at=datetime(2024, 1, 1, tzinfo=UTC),
                known_at=datetime(2024, 1, 1, tzinfo=UTC),
                published_at=datetime(2024, 1, 1, tzinfo=UTC),
                content_hash=f"{inst_id:<64}".replace(" ", "a")[:64],
            )
        )
    session.commit()


def _naive_python_lookthrough(
    root: str,
    graph: dict[str, list[tuple[str, Decimal]]],
) -> tuple[dict[str, Decimal], Decimal]:
    """Differential pure-Python Decimal oracle (Q671) for acyclic look-through."""
    leaves: dict[str, Decimal] = {}
    unknown = Decimal("0")

    def walk(node: str, w: Decimal) -> None:
        nonlocal unknown
        children = graph.get(node)
        if not children:
            unknown += w
            return
        total_child = Decimal("0")
        for child_id, cw in children:
            total_child += cw
            if child_id in graph:
                walk(child_id, w * cw)
            else:
                leaves[child_id] = leaves.get(child_id, Decimal("0")) + w * cw
        if total_child < Decimal("1"):
            unknown += w * (Decimal("1") - total_child)

    walk(root, Decimal("1"))
    return leaves, unknown


def test_holdings_fixture_diamond_dag_and_differential_oracle() -> None:
    eng = _make_sqlite_engine()
    with Session(eng) as session:
        _seed_reference_rows(session)
        first = ingest_holdings_fixture_pack(session, HOLDINGS_FIXTURE)
        second = ingest_holdings_fixture_pack(session, HOLDINGS_FIXTURE)
        session.commit()
        assert len(first) == 3
        assert [s.snapshot_id for s in first] == [s.snapshot_id for s in second]

        result = resolve_holdings_look_through(
            session,
            "inst_synth_fof",
            as_of_known_at="2024-06-01T00:00:00Z",
        )
        oracle_leaves, oracle_unknown = _naive_python_lookthrough(
            "inst_synth_fof",
            {
                "inst_synth_fof": [
                    ("inst_synth_etf_a", Decimal("0.60")),
                    ("inst_synth_etf_b", Decimal("0.40")),
                ],
                "inst_synth_etf_a": [
                    ("synth_leaf_common", Decimal("0.50")),
                    ("synth_leaf_alpha", Decimal("0.50")),
                ],
                "inst_synth_etf_b": [
                    ("synth_leaf_common", Decimal("0.25")),
                    ("synth_leaf_beta", Decimal("0.50")),
                ],
            },
        )
        rust_leaves = {
            leaf.instrument_id: Decimal(leaf.weight_str)
            for leaf in result.leaf_exposures
        }
        assert rust_leaves == oracle_leaves
        assert Decimal(result.unknown_exposure_str) == oracle_unknown
        assert Decimal(result.disclosed_weight_str) + Decimal(
            result.unknown_exposure_str
        ) == Decimal("1")

        coverage = get_holdings_coverage(
            session,
            ["inst_synth_fof", "inst_synth_cyc_a"],
            as_of_known_at="2024-06-01T00:00:00Z",
        )
        assert coverage.requested_count == 2
        assert coverage.disclosed_count == 1
        assert coverage.missing_count == 1
        assert Decimal(coverage.coverage_ratio_str) == Decimal("0.5")


def test_holdings_cycle_detection_and_overweight_rejection() -> None:
    eng = _make_sqlite_engine()
    with Session(eng) as session:
        _seed_reference_rows(session)
        ingest_holdings_snapshot(
            session,
            HoldingsSnapshotCreate(
                parent_instrument_id="inst_synth_cyc_a",
                provider_id="synth_prov_a",
                as_of_date="2024-05-24",
                disclosure_source="synth",
                effective_at="2024-05-24T20:00:00Z",
                published_at="2024-05-25T00:00:00Z",
                known_at="2024-05-25T00:05:00Z",
                entries=[
                    HoldingEntryInput(
                        child_instrument_id="inst_synth_cyc_b",
                        weight_str="1.0",
                        child_is_registered=True,
                    )
                ],
            ),
        )
        ingest_holdings_snapshot(
            session,
            HoldingsSnapshotCreate(
                parent_instrument_id="inst_synth_cyc_b",
                provider_id="synth_prov_a",
                as_of_date="2024-05-24",
                disclosure_source="synth",
                effective_at="2024-05-24T20:00:00Z",
                published_at="2024-05-25T00:00:00Z",
                known_at="2024-05-25T00:05:00Z",
                entries=[
                    HoldingEntryInput(
                        child_instrument_id="inst_synth_cyc_a",
                        weight_str="1.0",
                        child_is_registered=True,
                    )
                ],
            ),
        )
        session.commit()

        with pytest.raises(
            HoldingsCycleError,
            match="inst_synth_cyc_a -> inst_synth_cyc_b -> inst_synth_cyc_a",
        ):
            resolve_holdings_look_through(
                session,
                "inst_synth_cyc_a",
                as_of_known_at="2024-06-01T00:00:00Z",
            )

        with pytest.raises(HoldingsMacroServiceError, match="exceeds 1.0"):
            ingest_holdings_snapshot(
                session,
                HoldingsSnapshotCreate(
                    parent_instrument_id="inst_synth_fof",
                    provider_id="synth_prov_a",
                    as_of_date="2024-05-24",
                    disclosure_source="synth",
                    effective_at="2024-05-24T20:00:00Z",
                    published_at="2024-05-25T00:00:00Z",
                    known_at="2024-05-25T00:05:00Z",
                    entries=[
                        HoldingEntryInput(child_instrument_id="x", weight_str="0.7"),
                        HoldingEntryInput(child_instrument_id="y", weight_str="0.4"),
                    ],
                ),
            )


def test_macro_vintages_yield_curve_and_parquet_duckdb(tmp_path: Path) -> None:
    eng = _make_sqlite_engine()
    with Session(eng) as session:
        _seed_reference_rows(session)
        series, obs = ingest_macro_fixture_pack(session, MACRO_FIXTURE)
        ingest_holdings_fixture_pack(session, HOLDINGS_FIXTURE)
        session.commit()
        assert len(series) == 7
        assert len(obs) == 8

        june_latest = get_macro_vintages(
            session,
            "synth_cpi_yoy",
            as_of_known_at="2024-06-20T00:00:00Z",
            mode="latest_as_of",
        )
        assert len(june_latest) == 1
        assert june_latest[0].value_str == "3.2"
        assert june_latest[0].release_kind == "first_release"
        assert june_latest[0].is_revised is False

        aug_latest = get_macro_vintages(
            session,
            "synth_cpi_yoy",
            as_of_known_at="2024-08-01T00:00:00Z",
            mode="latest_as_of",
        )
        assert aug_latest[0].value_str == "3.35"
        assert aug_latest[0].release_kind == "revised"
        assert aug_latest[0].is_revised is True
        assert aug_latest[0].first_release_value_str == "3.2"
        assert aug_latest[0].delta_from_first_release_str == "0.15"

        aug_first = get_macro_vintages(
            session,
            "synth_cpi_yoy",
            as_of_known_at="2024-08-01T00:00:00Z",
            mode="first_release",
        )
        assert aug_first[0].value_str == "3.2"
        assert aug_first[0].release_kind == "first_release"

        curve = get_yield_curve(
            session, "2024-05-24", as_of_known_at="2024-06-01T00:00:00Z"
        )
        assert [p.tenor_months for p in curve.points] == [3, 24, 120, 360]

        h_files = export_holdings_to_parquet(session, tmp_path / "holdings")
        assert len(h_files) == 1
        h_rows = query_holdings_parquet(
            tmp_path / "holdings",
            parent_instrument_id="inst_synth_fof",
            as_of_known_at="2024-06-01T00:00:00Z",
        )
        assert len(h_rows) == 2
        assert {r["child_instrument_id"] for r in h_rows} == {
            "inst_synth_etf_a",
            "inst_synth_etf_b",
        }
        assert {r["weight_str"] for r in h_rows} == {"0.6", "0.4"}

        m_files = export_macro_to_parquet(session, tmp_path / "macro")
        assert len(m_files) == 1
        m_rows = query_macro_parquet(
            tmp_path / "macro",
            series_id="synth_cpi_yoy",
            as_of_known_at="2024-06-20T00:00:00Z",
        )
        assert len(m_rows) == 1
        assert m_rows[0]["release_kind"] == "first_release"
        assert m_rows[0]["value_str"] == "3.2"
        assert m_rows[0]["observation_period"] == "2024-05-01"


def test_api_routes_and_retention_export_denial(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    eng = _make_sqlite_engine()
    with Session(eng) as session:
        _seed_reference_rows(session)
        ingest_holdings_fixture_pack(session, HOLDINGS_FIXTURE)
        ingest_macro_fixture_pack(session, MACRO_FIXTURE)
        session.add(
            PriceRetentionPolicy(
                policy_id="pol_no_export",
                provider_id="synth_prov_a",
                retention_limit_days=30,
                export_allowed=False,
                redistribution_allowed=False,
                effective_from="2024-01-01",
                effective_until=None,
                reason="Deny export in test",
                manifest_hash="0" * 64,
                known_at=datetime(2024, 1, 1, tzinfo=UTC),
            )
        )
        session.commit()

    monkeypatch.setattr(api, "engine", lambda: eng)
    client = TestClient(api.app)

    from typing import cast

    lt = client.get(
        "/api/v1/holdings/inst_synth_fof/look-through",
        params={"as_of_known_at": "2024-06-01T00:00:00Z"},
    )
    assert lt.status_code == 200
    lt_body = cast(dict[str, object], lt.json())
    assert lt_body["unknown_exposure_str"] == "0.1"

    series_resp = client.get("/api/v1/macro/series")
    assert series_resp.status_code == 200
    series_body = cast(list[dict[str, object]], series_resp.json())
    assert len(series_body) == 7

    vint_resp = client.get(
        "/api/v1/macro/series/synth_cpi_yoy/vintages",
        params={"as_of_known_at": "2024-08-01T00:00:00Z", "mode": "full_history"},
    )
    assert vint_resp.status_code == 200
    vint_body = cast(list[dict[str, object]], vint_resp.json())
    assert [v["release_kind"] for v in vint_body] == [
        "first_release",
        "revised",
    ]

    yc_resp = client.get(
        "/api/v1/macro/yield-curves/2024-05-24",
        params={"as_of_known_at": "2024-06-01T00:00:00Z"},
    )
    assert yc_resp.status_code == 200
    yc_body = cast(dict[str, object], yc_resp.json())
    yc_points = cast(list[dict[str, object]], yc_body["points"])
    assert [p["tenor_months"] for p in yc_points] == [3, 24, 120, 360]

    exp_denied = client.post(
        "/api/v1/holdings/export-parquet",
        json={},
    )
    assert exp_denied.status_code == 403

    exp_macro_denied = client.post(
        "/api/v1/macro/export-parquet",
        json={},
    )
    assert exp_macro_denied.status_code == 403

    exp_bad_field = client.post(
        "/api/v1/holdings/export-parquet",
        json={"output_dir": str(tmp_path / "arbitrary")},
    )
    assert exp_bad_field.status_code == 422

    # DuckDB parameterized path with single quote and TIMESTAMPTZ offset comparison.
    quoted_dir = tmp_path / "o'brien_macro"
    with Session(eng) as session:
        export_macro_to_parquet(session, quoted_dir)
    offset_rows = query_macro_parquet(
        quoted_dir,
        series_id="synth_cpi_yoy",
        as_of_known_at="2024-06-12T12:35:00+00:00",
    )
    assert len(offset_rows) == 1
    assert offset_rows[0]["release_kind"] == "first_release"

    with Session(eng) as session:
        with pytest.raises(RetentionDeniedError):
            from maxfolio.holdings_macro import check_export_allowed

            check_export_allowed(session, "synth_prov_a")

        register_macro_series(
            session,
            MacroSeriesCreate(
                series_id="synth_extra_rate",
                series_kind="financing_rate",
                name="Extra Rate",
                unit="percent",
                frequency="daily",
                provider_id="synth_prov_a",
                currency="USD",
                known_at="2024-01-01T00:00:00Z",
            ),
        )
        for bad_val in ("NaN", "Infinity", "-Infinity"):
            with pytest.raises(HoldingsMacroServiceError, match="non-finite"):
                ingest_macro_observation(
                    session,
                    MacroObservationCreate(
                        series_id="synth_extra_rate",
                        provider_id="synth_prov_a",
                        observation_period="2024-05-24",
                        value_str=bad_val,
                        revision_number=1,
                        effective_at="2024-05-24T12:00:00Z",
                        published_at="2024-05-24T12:15:00Z",
                        known_at="2024-05-24T12:20:00Z",
                    ),
                )
        ingest_macro_observation(
            session,
            MacroObservationCreate(
                series_id="synth_extra_rate",
                provider_id="synth_prov_a",
                observation_period="2024-05-24",
                value_str="5.10",
                revision_number=1,
                effective_at="2024-05-24T12:00:00Z",
                published_at="2024-05-24T12:15:00Z",
                known_at="2024-05-24T12:20:00Z",
            ),
        )
        session.commit()


def test_api_export_success_and_error_codes(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    from typing import cast

    eng = _make_sqlite_engine()
    with Session(eng) as session:
        _seed_reference_rows(session)
        ingest_holdings_fixture_pack(session, HOLDINGS_FIXTURE)
        ingest_macro_fixture_pack(session, MACRO_FIXTURE)
        session.add(
            PriceRetentionPolicy(
                policy_id="pol_allow_export",
                provider_id="synth_prov_a",
                retention_limit_days=365,
                export_allowed=True,
                redistribution_allowed=False,
                effective_from="2024-01-01",
                effective_until=None,
                reason="Allow export in test",
                manifest_hash="0" * 64,
                known_at=datetime(2024, 1, 1, tzinfo=UTC),
            )
        )
        session.commit()

    monkeypatch.setattr(api, "engine", lambda: eng)
    monkeypatch.setenv("MAXFOLIO_PARQUET_DIR", str(tmp_path / "parquet"))
    client = TestClient(api.app)

    # 200 successful Parquet exports
    h_exp = client.post("/api/v1/holdings/export-parquet", json={})
    assert h_exp.status_code == 200
    h_body = cast(dict[str, object], h_exp.json())
    assert h_body["file_count"] == 1
    assert len(cast(list[str], h_body["files_written"])) == 1

    m_exp = client.post("/api/v1/macro/export-parquet", json={})
    assert m_exp.status_code == 200
    m_body = cast(dict[str, object], m_exp.json())
    assert m_body["file_count"] == 1
    assert len(cast(list[str], m_body["files_written"])) == 1

    # 404 missing macro series & missing instrument
    assert client.get("/api/v1/macro/series/does_not_exist/vintages").status_code == 404
    assert (
        client.post(
            "/api/v1/holdings/snapshots",
            json={
                "parent_instrument_id": "missing_inst",
                "provider_id": "synth_prov_a",
                "as_of_date": "2024-05-24",
                "disclosure_source": "synth",
                "effective_at": "2024-05-24T20:00:00Z",
                "published_at": "2024-05-25T00:00:00Z",
                "known_at": "2024-05-25T00:05:00Z",
                "entries": [{"child_instrument_id": "x", "weight_str": "1.0"}],
            },
        ).status_code
        == 404
    )

    # 409 conflicting macro series definition
    assert (
        client.post(
            "/api/v1/macro/series",
            json={
                "series_id": "synth_cpi_yoy",
                "series_kind": "economic_indicator",
                "name": "Conflicting CPI Name",
                "unit": "percent",
                "frequency": "monthly",
                "provider_id": "synth_prov_a",
                "known_at": "2024-01-01T00:00:00Z",
            },
        ).status_code
        == 409
    )

    # 422 invalid decimal on macro observation
    assert (
        client.post(
            "/api/v1/macro/observations",
            json={
                "series_id": "synth_cpi_yoy",
                "provider_id": "synth_prov_a",
                "observation_period": "2024-06-01",
                "value_str": "not-a-number",
                "revision_number": 1,
                "effective_at": "2024-06-30T00:00:00Z",
                "published_at": "2024-07-12T12:30:00Z",
                "known_at": "2024-07-12T12:35:00Z",
            },
        ).status_code
        == 422
    )
