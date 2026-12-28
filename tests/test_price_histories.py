"""Tests for M07b: versioned price histories, adjustments, conflicts, overrides,
quarantine, proxy links, retention enforcement, Parquet/DuckDB, and Temporal wrapper.
"""

from __future__ import annotations

import json
from collections.abc import Generator
from datetime import UTC, datetime
from decimal import Decimal
from pathlib import Path
from typing import cast

import maxfolio_native
import pytest
from maxfolio.db import (
    Base,
    DataManifest,
    Instrument,
    MarketDataProvider,
    PriceBar,
    PriceConflict,
    PriceDataset,
    PriceOverride,
    PriceQuarantineRecord,
    SourceHealthState,
)
from maxfolio.price_ingestion import (
    BackfillInputDTO,
    CorporateActionInputDTO,
    FixturePriceBarSource,
    PriceChunkInputDTO,
    PriceConflictValidationError,
    PriceOverrideInputDTO,
    ProxyLinkInputDTO,
    RetentionDeniedError,
    RetentionPolicyInputDTO,
    compute_and_store_adjustment_factors,
    compute_coverage_report,
    compute_source_poll_plan,
    export_dataset_parquet_enforced,
    ingest_price_chunk,
    query_bitemporal_bars,
    record_corporate_action,
    record_price_override,
    record_price_proxy_link,
    record_retention_policy,
    reverse_price_override,
    run_backfill,
)
from maxfolio.price_store import query_prices_duckdb
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

MANIFEST_HASH = "a" * 64
DEP_HASH = "b" * 64
FIXTURE_PATH = Path("config/prices/synthetic_daily_bars_v1.toml")


def _seed_base(session: Session) -> None:
    session.add(
        DataManifest(
            manifest_hash=MANIFEST_HASH,
            release_version="0.1.0",
            dependency_lock_hash=DEP_HASH,
            data_source_version="synth-v1",
            created_at=datetime(2024, 1, 1, tzinfo=UTC),
        )
    )
    for pid in ("synth_prov_a", "synth_prov_b"):
        session.add(
            MarketDataProvider(
                provider_id=pid,
                display_name=f"Synthetic {pid}",
                tier="free_baseline",
                priority=1,
                enrichment_stage="core_reference",
                supported_classes=["etf"],
                licensing_note="Synthetic fixture only",
                retention_limit_days=None,
                enabled=True,
                manifest_hash=MANIFEST_HASH,
            )
        )
    for inst_id in ("inst_synth_eq", "inst_synth_old_proxy", "inst_synth_other"):
        session.add(
            Instrument(
                instrument_id=inst_id,
                instrument_class="etf",
                currency="USD",
                is_research_only=True,
                primary_venue_mic="XNYS",
                description=f"Synthetic {inst_id}",
                provenance_provider_id="synth_prov_a",
                manifest_hash=MANIFEST_HASH,
                effective_at=datetime(2024, 1, 1, tzinfo=UTC),
                known_at=datetime(2024, 1, 1, tzinfo=UTC),
                published_at=datetime(2024, 1, 1, tzinfo=UTC),
                content_hash="c" * 64,
            )
        )
    session.commit()


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    with Session(eng) as session:
        _seed_base(session)
        yield session


def test_interrupted_backfill_resumes_without_duplicates(db_session: Session) -> None:
    source = FixturePriceBarSource(FIXTURE_PATH)
    req = BackfillInputDTO(
        run_id="run_m07b_1",
        idempotency_key="idem_m07b_1",
        provider_id="synth_prov_a",
        manifest_hash=MANIFEST_HASH,
        instrument_ids=["inst_synth_eq", "inst_synth_old_proxy"],
        start_date="2024-05-20",
        end_date="2024-05-31",
        chunk_days=4,
        processed_at="2024-06-01T00:00:00Z",
    )

    with pytest.raises(RuntimeError, match="simulated interruption"):
        run_backfill(db_session, req, source, fail_after_chunks=2)
    db_session.commit()

    # Resume the exact same run
    resumed = run_backfill(db_session, req, source)
    db_session.commit()
    assert resumed.status == "completed"
    assert resumed.chunks_completed == resumed.chunks_total

    # Exact bar count: 3 for inst_synth_eq + 1 for inst_synth_old_proxy = 4
    all_bars = list(db_session.scalars(select(PriceBar)))
    assert len(all_bars) == 4
    assert resumed.bars_ingested == 4


def test_bitemporal_cutoff_hides_future_known_bars(db_session: Session) -> None:
    source = FixturePriceBarSource(FIXTURE_PATH)
    run_backfill(
        db_session,
        BackfillInputDTO(
            run_id="run_bt",
            idempotency_key="idem_bt",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_ids=["inst_synth_eq"],
            start_date="2024-05-22",
            end_date="2024-05-29",
            chunk_days=10,
            processed_at="2024-06-01T00:00:00Z",
        ),
        source,
    )
    db_session.commit()

    early = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-24T00:00:00Z",
    )
    assert [b.session_date for b in early] == ["2024-05-23"]

    full = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-30T00:00:00Z",
    )
    assert [b.session_date for b in full] == ["2024-05-23", "2024-05-24", "2024-05-28"]


def test_split_and_dividend_adjustments_match_python_decimal_oracle(
    db_session: Session,
) -> None:
    source = FixturePriceBarSource(FIXTURE_PATH)
    run_backfill(
        db_session,
        BackfillInputDTO(
            run_id="run_adj",
            idempotency_key="idem_adj",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_ids=["inst_synth_eq"],
            start_date="2024-05-22",
            end_date="2024-05-29",
            chunk_days=10,
            processed_at="2024-06-01T00:00:00Z",
        ),
        source,
    )
    record_corporate_action(
        db_session,
        CorporateActionInputDTO(
            action_id="act_split_2_1",
            instrument_id="inst_synth_eq",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            action_kind="split",
            ex_date="2024-05-24",
            ratio_num_str="2",
            ratio_den_str="1",
            effective_at="2024-05-24T13:30:00Z",
            known_at="2024-05-23T21:00:00Z",
        ),
    )
    record_corporate_action(
        db_session,
        CorporateActionInputDTO(
            action_id="act_div_1",
            instrument_id="inst_synth_eq",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            action_kind="cash_dividend",
            ex_date="2024-05-28",
            cash_amount_str="1.00",
            currency="USD",
            effective_at="2024-05-28T13:30:00Z",
            known_at="2024-05-20T21:00:00Z",
        ),
    )
    db_session.commit()

    compute_and_store_adjustment_factors(
        db_session,
        instrument_id="inst_synth_eq",
        manifest_hash=MANIFEST_HASH,
        adjustment_version="v1",
        basis_date="2024-05-28",
        as_of_known_at="2024-06-01T00:00:00Z",
    )
    db_session.commit()

    bars = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        include_adjusted=True,
        adjustment_version="v1",
        as_of_known_at="2024-06-01T00:00:00Z",
    )
    # Differential check vs Python Decimal oracle
    # 2024-05-23 raw close = 200.00; 2:1 split -> adj close = 100.00; TR factor = 0.5 * 0.99 = 0.495 -> 99.00
    assert Decimal(bars[0].close_str) == Decimal("200.00")
    assert bars[0].adjusted_close_str is not None
    assert bars[0].total_return_close_str is not None
    assert Decimal(bars[0].adjusted_close_str) == Decimal("100.000000")
    assert Decimal(bars[0].total_return_close_str) == Decimal("99.000000")


def test_conflicting_observations_quarantine_and_reversible_override(
    db_session: Session,
) -> None:
    good_bar: dict[str, object] = {
        "schema_version": "1.0",
        "instrument_id": "inst_synth_eq",
        "provider_id": "synth_prov_a",
        "venue_mic": "XNYS",
        "granularity": "daily",
        "session_date": "2024-05-24",
        "open_str": "100.00",
        "high_str": "102.00",
        "low_str": "99.00",
        "close_str": "100.00",
        "volume_str": "1000",
        "currency": "USD",
        "bar_timestamp_utc": "2024-05-24T17:00:00Z",
        "effective_at": "2024-05-24T17:00:00Z",
        "known_at": "2024-05-24T17:05:00Z",
        "is_synthetic": True,
    }
    bad_schema: dict[str, object] = {
        "schema_version": "9.9",
        "instrument_id": "inst_synth_eq",
    }
    ingest_price_chunk(
        db_session,
        PriceChunkInputDTO(
            run_id="r_c1",
            idempotency_key="ik_c1",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_id="inst_synth_eq",
            chunk_key="c1",
            chunk_start_date="2024-05-24",
            chunk_end_date="2024-05-24",
            raw_bars=[good_bar, bad_schema],
            processed_at="2024-05-25T00:00:00Z",
        ),
    )

    conflicting_bar = dict(good_bar)
    conflicting_bar["provider_id"] = "synth_prov_b"
    conflicting_bar["close_str"] = "100.50"
    ingest_price_chunk(
        db_session,
        PriceChunkInputDTO(
            run_id="r_c2",
            idempotency_key="ik_c2",
            provider_id="synth_prov_b",
            manifest_hash=MANIFEST_HASH,
            instrument_id="inst_synth_eq",
            chunk_key="c1",
            chunk_start_date="2024-05-24",
            chunk_end_date="2024-05-24",
            raw_bars=[conflicting_bar],
            processed_at="2024-05-25T00:05:00Z",
        ),
    )
    db_session.commit()

    # Both raw observations retained + conflict + quarantine recorded
    assert len(list(db_session.scalars(select(PriceBar)))) == 2
    conflicts = list(db_session.scalars(select(PriceConflict)))
    assert len(conflicts) == 1
    assert conflicts[0].resolution_status == "unresolved"
    assert len(list(db_session.scalars(select(PriceQuarantineRecord)))) == 1

    target_bar_id = conflicts[0].existing_bar_id
    record_price_override(
        db_session,
        PriceOverrideInputDTO(
            override_id="ov_1",
            instrument_id="inst_synth_eq",
            target_bar_id=target_bar_id,
            target_conflict_id=conflicts[0].conflict_id,
            override_kind="replace_bar",
            replacement_payload_json={"close_str": "100.25"},
            reason="Manual synthetic reconciliation",
            author="operator",
            effective_at="2024-05-24T17:00:00Z",
            known_at="2024-05-25T01:00:00Z",
        ),
    )
    db_session.commit()

    bars_ov = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-25T02:00:00Z",
    )
    assert any(
        b.close_str == "100.25" and b.applied_override_id == "ov_1" for b in bars_ov
    )

    reverse_price_override(
        db_session,
        "ov_1",
        reversal_id="ov_1_rev",
        reason="Reverting synthetic override",
        author="operator",
        known_at="2024-05-25T03:00:00Z",
    )
    db_session.commit()

    bars_rev = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-25T04:00:00Z",
    )
    assert all(b.applied_override_id is None for b in bars_rev)
    assert len(list(db_session.scalars(select(PriceOverride)))) == 2


def test_proxy_stitching_and_cycle_rejection(db_session: Session) -> None:
    source = FixturePriceBarSource(FIXTURE_PATH)
    run_backfill(
        db_session,
        BackfillInputDTO(
            run_id="run_px",
            idempotency_key="idem_px",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_ids=["inst_synth_eq", "inst_synth_old_proxy"],
            start_date="2024-05-20",
            end_date="2024-05-31",
            chunk_days=14,
            processed_at="2024-06-01T00:00:00Z",
        ),
        source,
    )
    record_price_proxy_link(
        db_session,
        ProxyLinkInputDTO(
            proxy_link_id="px_1",
            instrument_id="inst_synth_eq",
            proxy_instrument_id="inst_synth_old_proxy",
            manifest_hash=MANIFEST_HASH,
            effective_from="2024-05-01",
            effective_until="2024-05-23",
            scale_factor_str="2",
            known_at="2024-05-01T00:00:00Z",
            reason="Synthetic pre-inception proxy",
        ),
    )
    db_session.commit()

    # Cycle rejected fail-closed
    with pytest.raises(PriceConflictValidationError, match="cycle"):
        record_price_proxy_link(
            db_session,
            ProxyLinkInputDTO(
                proxy_link_id="px_cycle",
                instrument_id="inst_synth_old_proxy",
                proxy_instrument_id="inst_synth_eq",
                manifest_hash=MANIFEST_HASH,
                effective_from="2024-05-01",
                effective_until="2024-05-23",
                scale_factor_str="1",
                known_at="2024-05-01T00:00:00Z",
                reason="Invalid reverse cycle",
            ),
        )

    stitched = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        include_proxy=True,
        as_of_known_at="2024-06-01T00:00:00Z",
    )
    proxied = [b for b in stitched if b.is_proxy]
    assert len(proxied) == 1
    assert proxied[0].session_date == "2024-05-22"
    assert proxied[0].proxy_source_instrument_id == "inst_synth_old_proxy"
    assert Decimal(proxied[0].close_str) == Decimal("196")  # 98 * 2

    cov = compute_coverage_report(
        db_session,
        instrument_id="inst_synth_eq",
        start_date="2024-05-20",
        end_date="2024-05-31",
        as_of_known_at="2024-06-01T00:00:00Z",
    )
    assert cov.proxy_session_count == 1
    assert cov.synthetic_bar_count == 4


def test_retention_enforcement_and_parquet_duckdb_parity(
    db_session: Session, tmp_path: Path
) -> None:
    source = FixturePriceBarSource(FIXTURE_PATH)
    run_backfill(
        db_session,
        BackfillInputDTO(
            run_id="run_ret",
            idempotency_key="idem_ret",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_ids=["inst_synth_eq"],
            start_date="2024-05-22",
            end_date="2024-05-29",
            chunk_days=10,
            processed_at="2024-06-01T00:00:00Z",
        ),
        source,
    )
    ds = db_session.scalar(select(PriceDataset))
    assert ds is not None

    # Disallow export -> RetentionDeniedError
    record_retention_policy(
        db_session,
        RetentionPolicyInputDTO(
            policy_id="pol_deny",
            provider_id="synth_prov_a",
            retention_limit_days=30,
            export_allowed=False,
            redistribution_allowed=False,
            effective_from="2024-01-01",
            effective_until="2024-06-15",
            reason="Synthetic export restriction",
            manifest_hash=MANIFEST_HASH,
            known_at="2024-01-01T00:00:00Z",
        ),
    )
    db_session.commit()
    with pytest.raises(RetentionDeniedError, match="export disallowed"):
        export_dataset_parquet_enforced(
            db_session, ds.dataset_id, as_of_date="2024-06-01", root_dir=tmp_path
        )

    # New policy allowing export after 2024-06-15
    record_retention_policy(
        db_session,
        RetentionPolicyInputDTO(
            policy_id="pol_allow",
            provider_id="synth_prov_a",
            retention_limit_days=60,
            export_allowed=True,
            redistribution_allowed=False,
            effective_from="2024-06-15",
            effective_until=None,
            reason="Synthetic export enabled",
            manifest_hash=MANIFEST_HASH,
            known_at="2024-06-15T00:00:00Z",
        ),
    )
    db_session.commit()

    paths = export_dataset_parquet_enforced(
        db_session, ds.dataset_id, as_of_date="2024-06-20", root_dir=tmp_path
    )
    assert len(paths) == 1
    assert "instrument_id=inst_synth_eq" in paths[0]
    assert "year=2024" in paths[0]

    duck_rows = query_prices_duckdb(
        tmp_path,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-25T00:00:00Z",
    )
    assert [r["session_date"] for r in duck_rows] == ["2024-05-23", "2024-05-24"]

    # Older than 30 days under pol_deny is filtered on read
    filtered = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_date="2024-06-14",
        backend="duckdb",
        parquet_root=tmp_path,
    )
    assert len(filtered) == 3  # 2024-05-23 is 22 days before 2024-06-14

    # Under pol_allow with limit=60, 2024-05-23 is > 60 days old at 2024-08-10
    expired = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_date="2024-08-10",
        backend="duckdb",
        parquet_root=tmp_path,
    )
    assert expired == []


def test_intraday_policy_and_adaptive_polling(db_session: Session) -> None:
    with pytest.raises(ValueError, match="intraday_justification"):
        maxfolio_native.validate_granularity_policy_json("minute_5", None)

    db_session.add(
        SourceHealthState(
            environment="simulated",
            source_key="synth_prov_a",
            health_state="degraded",
            last_success_at=None,
            last_error="timeout",
            stale_analytics_marked=False,
            updated_at=datetime(2024, 5, 24, tzinfo=UTC),
        )
    )
    db_session.commit()
    plan = compute_source_poll_plan(
        db_session,
        environment="simulated",
        source_key="synth_prov_a",
        consecutive_failures=2,
        base_seconds=15,
        max_seconds=300,
    )
    assert plan["mode"] == "polling"
    assert plan["next_interval_seconds"] == 60
    assert isinstance(json.dumps(plan), str)

    # Missing source health fails closed to outage_backoff
    missing_plan = compute_source_poll_plan(
        db_session,
        environment="simulated",
        source_key="nonexistent_source",
        base_seconds=15,
        max_seconds=300,
    )
    assert missing_plan["mode"] == "outage_backoff"
    assert missing_plan["next_interval_seconds"] == 300


def test_review_regressions_fail_closed(db_session: Session, tmp_path: Path) -> None:
    from maxfolio.price_ingestion import PriceHistoryServiceError

    source = FixturePriceBarSource(FIXTURE_PATH)
    run_backfill(
        db_session,
        BackfillInputDTO(
            run_id="run_reg",
            idempotency_key="idem_reg",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_ids=["inst_synth_eq", "inst_synth_old_proxy"],
            start_date="2024-05-20",
            end_date="2024-05-31",
            chunk_days=14,
            processed_at="2024-06-01T00:00:00Z",
        ),
        source,
    )
    record_price_proxy_link(
        db_session,
        ProxyLinkInputDTO(
            proxy_link_id="px_reg",
            instrument_id="inst_synth_eq",
            proxy_instrument_id="inst_synth_old_proxy",
            manifest_hash=MANIFEST_HASH,
            effective_from="2024-05-01",
            effective_until="2024-05-23",
            scale_factor_str="2",
            known_at="2024-05-01T00:00:00Z",
            reason="Synthetic proxy",
        ),
    )
    db_session.commit()

    # Future-known proxy bar must NOT leak before its known_at
    early_stitched = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-20T00:00:00Z",
        include_proxy=True,
    )
    assert early_stitched == []

    # Export with NO retention policy must fail closed
    ds = db_session.scalar(select(PriceDataset))
    assert ds is not None
    with pytest.raises(RetentionDeniedError, match="no explicit retention policy"):
        export_dataset_parquet_enforced(
            db_session, ds.dataset_id, as_of_date="2024-06-01", root_dir=tmp_path
        )

    # DuckDB backend must reject unsupported adjusted/proxy flags fail closed
    with pytest.raises(PriceHistoryServiceError, match="duckdb"):
        query_bitemporal_bars(
            db_session,
            instrument_id="inst_synth_eq",
            include_adjusted=True,
            backend="duckdb",
            parquet_root=tmp_path,
        )

    # Invalid override decimal rejected at write time
    with pytest.raises(PriceHistoryServiceError, match="invalid decimal"):
        record_price_override(
            db_session,
            PriceOverrideInputDTO(
                override_id="ov_bad",
                instrument_id="inst_synth_eq",
                override_kind="replace_bar",
                replacement_payload_json={"close_str": "not-a-number"},
                reason="Bad test payload",
                author="operator",
                effective_at="2024-05-24T17:00:00Z",
                known_at="2024-05-25T01:00:00Z",
            ),
        )

    # Allow export and verify DuckDB timezone-offset comparison (+00:00 vs Z)
    record_retention_policy(
        db_session,
        RetentionPolicyInputDTO(
            policy_id="pol_reg_allow",
            provider_id="synth_prov_a",
            retention_limit_days=None,
            export_allowed=True,
            redistribution_allowed=False,
            effective_from="2024-01-01",
            effective_until=None,
            reason="Test export",
            manifest_hash=MANIFEST_HASH,
            known_at="2024-01-01T00:00:00Z",
        ),
    )
    db_session.commit()
    export_dataset_parquet_enforced(
        db_session, ds.dataset_id, as_of_date="2024-06-01", root_dir=tmp_path
    )
    duck_offset = query_prices_duckdb(
        tmp_path,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-24T17:05:00+00:00",
    )
    assert [r["session_date"] for r in duck_offset] == ["2024-05-23", "2024-05-24"]


def test_lookahead_bias_guards(db_session: Session) -> None:
    from maxfolio.price_ingestion import PriceHistoryServiceError

    # 1. Bar claiming known_at < effective_at must be quarantined at ingestion
    time_travel_bar: dict[str, object] = {
        "schema_version": "1.0",
        "instrument_id": "inst_synth_eq",
        "provider_id": "synth_prov_a",
        "venue_mic": "XNYS",
        "granularity": "daily",
        "session_date": "2024-05-24",
        "open_str": "100.00",
        "high_str": "102.00",
        "low_str": "99.00",
        "close_str": "101.00",
        "volume_str": "1000",
        "currency": "USD",
        "bar_timestamp_utc": "2024-05-24T20:00:00Z",
        "effective_at": "2024-05-24T20:00:00Z",
        "known_at": "2024-05-24T19:00:00Z",
        "is_synthetic": True,
    }
    outcome = ingest_price_chunk(
        db_session,
        PriceChunkInputDTO(
            run_id="r_la_1",
            idempotency_key="ik_la_1",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_id="inst_synth_eq",
            chunk_key="c1",
            chunk_start_date="2024-05-24",
            chunk_end_date="2024-05-24",
            raw_bars=[time_travel_bar],
            processed_at="2024-05-25T00:00:00Z",
        ),
    )
    assert outcome.bars_written == 0
    assert outcome.quarantined_count == 1

    # 2. require_as_of=True without as_of_known_at fails closed
    with pytest.raises(PriceHistoryServiceError, match="lookahead bias"):
        query_bitemporal_bars(
            db_session,
            instrument_id="inst_synth_eq",
            require_as_of=True,
        )

    # 3. Conflict resolved by override at t2 must STILL appear unresolved at t1 < t2
    bar_a = dict(time_travel_bar)
    bar_a["known_at"] = "2024-05-24T20:05:00Z"
    bar_b = dict(bar_a)
    bar_b["provider_id"] = "synth_prov_b"
    bar_b["close_str"] = "101.50"
    ingest_price_chunk(
        db_session,
        PriceChunkInputDTO(
            run_id="r_la_2",
            idempotency_key="ik_la_2",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_id="inst_synth_eq",
            chunk_key="c1",
            chunk_start_date="2024-05-24",
            chunk_end_date="2024-05-24",
            raw_bars=[bar_a],
            processed_at="2024-05-24T20:10:00Z",
        ),
    )
    ingest_price_chunk(
        db_session,
        PriceChunkInputDTO(
            run_id="r_la_3",
            idempotency_key="ik_la_3",
            provider_id="synth_prov_b",
            manifest_hash=MANIFEST_HASH,
            instrument_id="inst_synth_eq",
            chunk_key="c1",
            chunk_start_date="2024-05-24",
            chunk_end_date="2024-05-24",
            raw_bars=[bar_b],
            processed_at="2024-05-24T20:15:00Z",
        ),
    )
    conflict = db_session.scalar(select(PriceConflict))
    assert conflict is not None
    record_price_override(
        db_session,
        PriceOverrideInputDTO(
            override_id="ov_la",
            instrument_id="inst_synth_eq",
            target_conflict_id=conflict.conflict_id,
            override_kind="accept_conflict",
            reason="Resolved later",
            author="operator",
            effective_at="2024-05-24T20:00:00Z",
            known_at="2024-05-26T00:00:00Z",
        ),
    )
    db_session.commit()

    cov_before = compute_coverage_report(
        db_session,
        instrument_id="inst_synth_eq",
        start_date="2024-05-24",
        end_date="2024-05-24",
        as_of_known_at="2024-05-25T00:00:00Z",
    )
    assert cov_before.unresolved_conflict_count == 1

    cov_after = compute_coverage_report(
        db_session,
        instrument_id="inst_synth_eq",
        start_date="2024-05-24",
        end_date="2024-05-24",
        as_of_known_at="2024-05-27T00:00:00Z",
    )
    assert cov_after.unresolved_conflict_count == 0


def test_second_review_regressions(db_session: Session, tmp_path: Path) -> None:
    from maxfolio.price_ingestion import PriceHistoryServiceError

    # 1. Split action on missing/non-trading ex_date must still adjust earlier closes
    factors_json = maxfolio_native.compute_split_adjustment_factors_json(
        json.dumps(
            [
                {"session_date": "2024-05-23", "close_str": "200.00"},
                {"session_date": "2024-05-28", "close_str": "100.00"},
            ]
        ),
        json.dumps(
            [
                {
                    "action_kind": "split",
                    "ex_date": "2024-05-24",
                    "ratio_num_str": "2",
                    "ratio_den_str": "1",
                }
            ]
        ),
        "2024-05-28",
    )
    factors = cast(list[dict[str, str]], json.loads(factors_json))
    assert factors[0]["split_factor_str"] == "0.5"
    assert factors[1]["split_factor_str"] == "1"

    # 2. Override with Infinity or empty author must be rejected
    with pytest.raises(PriceHistoryServiceError, match="finite"):
        record_price_override(
            db_session,
            PriceOverrideInputDTO(
                override_id="ov_inf",
                instrument_id="inst_synth_eq",
                override_kind="replace_bar",
                replacement_payload_json={"open_str": "Infinity"},
                reason="Bad infinite",
                author="operator",
                effective_at="2024-05-24T17:00:00Z",
                known_at="2024-05-24T17:00:00Z",
            ),
        )
    with pytest.raises(PriceHistoryServiceError, match="author"):
        record_price_override(
            db_session,
            PriceOverrideInputDTO(
                override_id="ov_no_author",
                instrument_id="inst_synth_eq",
                override_kind="suppress_bar",
                reason="Missing author",
                author="   ",
                effective_at="2024-05-24T17:00:00Z",
                known_at="2024-05-24T17:00:00Z",
            ),
        )

    # 3. Semantic idempotency conflict on record_corporate_action
    record_corporate_action(
        db_session,
        CorporateActionInputDTO(
            action_id="act_idem_1",
            instrument_id="inst_synth_eq",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            action_kind="cash_dividend",
            ex_date="2024-05-28",
            cash_amount_str="1.00",
            currency="USD",
            effective_at="2024-05-28T13:30:00Z",
            known_at="2024-05-20T21:00:00Z",
        ),
    )
    db_session.commit()
    with pytest.raises(PriceConflictValidationError, match="already exists"):
        record_corporate_action(
            db_session,
            CorporateActionInputDTO(
                action_id="act_idem_1",
                instrument_id="inst_synth_eq",
                provider_id="synth_prov_a",
                manifest_hash=MANIFEST_HASH,
                action_kind="cash_dividend",
                ex_date="2024-05-28",
                cash_amount_str="2.00",
                currency="USD",
                effective_at="2024-05-28T13:30:00Z",
                known_at="2024-05-20T21:00:00Z",
            ),
        )

    # 4. Future-effective override must NOT apply before its effective_at
    source = FixturePriceBarSource(FIXTURE_PATH)
    run_backfill(
        db_session,
        BackfillInputDTO(
            run_id="run_sr",
            idempotency_key="idem_sr",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_ids=["inst_synth_eq"],
            start_date="2024-05-22",
            end_date="2024-05-29",
            chunk_days=10,
            processed_at="2024-06-01T00:00:00Z",
        ),
        source,
    )
    bar = db_session.scalar(select(PriceBar))
    assert bar is not None
    record_price_override(
        db_session,
        PriceOverrideInputDTO(
            override_id="ov_fut_eff",
            instrument_id="inst_synth_eq",
            target_bar_id=bar.bar_id,
            override_kind="replace_bar",
            replacement_payload_json={"close_str": "123.45"},
            reason="Future effective test",
            author="operator",
            effective_at="2024-06-10T00:00:00Z",
            known_at="2024-05-24T00:00:00Z",
        ),
    )
    db_session.commit()
    at_may29 = query_bitemporal_bars(
        db_session,
        instrument_id="inst_synth_eq",
        as_of_known_at="2024-05-29T00:00:00Z",
    )
    assert all(b.applied_override_id is None for b in at_may29)

    # 5. Export must fail closed when dataset contains bars newer than as_of_date
    ds = db_session.scalar(select(PriceDataset))
    assert ds is not None
    with pytest.raises(RetentionDeniedError, match="beyond as_of_date"):
        export_dataset_parquet_enforced(
            db_session, ds.dataset_id, as_of_date="2024-05-25", root_dir=tmp_path
        )

    # 6. Trailing ex_date (max(session_dates) < ex_date <= basis_date) must adjust prior bars
    trailing_json = maxfolio_native.compute_split_adjustment_factors_json(
        json.dumps(
            [
                {"session_date": "2024-05-23", "close_str": "200.00"},
                {"session_date": "2024-05-24", "close_str": "100.00"},
            ]
        ),
        json.dumps(
            [
                {
                    "action_kind": "split",
                    "ex_date": "2024-05-28",
                    "ratio_num_str": "2",
                    "ratio_den_str": "1",
                }
            ]
        ),
        "2024-05-28",
    )
    trailing = cast(list[dict[str, str]], json.loads(trailing_json))
    assert trailing[0]["split_factor_str"] == "0.5"
    assert trailing[1]["split_factor_str"] == "0.5"

    # 7. Identical record_price_proxy_link retry must be idempotent (no self-overlap)
    px_payload = ProxyLinkInputDTO(
        proxy_link_id="px_idem_retry",
        instrument_id="inst_synth_eq",
        proxy_instrument_id="inst_synth_old_proxy",
        manifest_hash=MANIFEST_HASH,
        effective_from="2024-05-01",
        effective_until="2024-05-23",
        scale_factor_str="2",
        known_at="2024-05-01T00:00:00Z",
        reason="Idempotent retry test",
    )
    first_px = record_price_proxy_link(db_session, px_payload)
    db_session.commit()
    second_px = record_price_proxy_link(db_session, px_payload)
    assert first_px == second_px


def test_final_review_followups(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi.testclient import TestClient
    from maxfolio import api
    from maxfolio.price_ingestion import PriceHistoryServiceError

    # 1. Empty/whitespace author rejected on reverse_price_override
    with pytest.raises(PriceHistoryServiceError, match="author"):
        reverse_price_override(
            db_session,
            "ov_missing",
            reversal_id="ov_rev_bad",
            reason="Valid reason",
            author="   ",
            known_at="2024-05-25T00:00:00Z",
        )

    # Wire FastAPI app to a file-backed SQLite engine so separate Session() calls share state
    api_eng = create_engine(f"sqlite:///{tmp_path / 'api_test.db'}")
    Base.metadata.create_all(api_eng)
    with Session(api_eng) as seed_sess:
        _seed_base(seed_sess)
    monkeypatch.setattr(api, "engine", lambda: api_eng)
    client = TestClient(api.app)

    # 2. HTTP 422 on malformed timestamps/dates (not HTTP 500)
    bad_cov = client.get(
        "/api/v1/prices/coverage/inst_synth_eq",
        params={"start_date": "not-a-date", "end_date": "2024-05-31"},
    )
    assert bad_cov.status_code == 422

    bad_proxy = client.post(
        "/api/v1/prices/proxy-links",
        json={
            "proxy_link_id": "px_bad_ts",
            "instrument_id": "inst_synth_eq",
            "proxy_instrument_id": "inst_synth_old_proxy",
            "manifest_hash": MANIFEST_HASH,
            "effective_from": "2024-05-01",
            "effective_until": "2024-05-23",
            "scale_factor_str": "1",
            "known_at": "not-a-timestamp",
            "reason": "Bad timestamp test",
        },
    )
    assert bad_proxy.status_code == 422

    # 3. HTTP 409 on conflicting retention policy_id and corporate action_id
    pol_body = {
        "policy_id": "pol_http_409",
        "provider_id": "synth_prov_a",
        "retention_limit_days": 30,
        "export_allowed": False,
        "redistribution_allowed": False,
        "effective_from": "2024-01-01",
        "effective_until": None,
        "reason": "First policy",
        "manifest_hash": MANIFEST_HASH,
        "known_at": "2024-01-01T00:00:00Z",
    }
    assert (
        client.post("/api/v1/prices/retention-policies", json=pol_body).status_code
        == 200
    )
    pol_conflict = dict(pol_body)
    pol_conflict["export_allowed"] = True
    assert (
        client.post("/api/v1/prices/retention-policies", json=pol_conflict).status_code
        == 409
    )

    act_body = {
        "action_id": "act_http_409",
        "instrument_id": "inst_synth_eq",
        "provider_id": "synth_prov_a",
        "manifest_hash": MANIFEST_HASH,
        "action_kind": "cash_dividend",
        "ex_date": "2024-05-28",
        "cash_amount_str": "1.00",
        "currency": "USD",
        "effective_at": "2024-05-28T13:30:00Z",
        "known_at": "2024-05-20T21:00:00Z",
    }
    assert (
        client.post("/api/v1/prices/corporate-actions", json=act_body).status_code
        == 200
    )
    act_conflict = dict(act_body)
    act_conflict["cash_amount_str"] = "2.00"
    assert (
        client.post("/api/v1/prices/corporate-actions", json=act_conflict).status_code
        == 409
    )


def test_robin_review_fixes(
    db_session: Session, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import hashlib
    import json
    from datetime import timedelta, timezone

    from fastapi.testclient import TestClient
    from maxfolio import api
    from maxfolio.db import PriceBar, PriceConflict, PriceQuarantineRecord

    def _bar(
        session_date: str = "2024-05-24",
        close_str: str = "100.00",
        schema_version: str = "1.0",
    ) -> dict[str, object]:
        return {
            "schema_version": schema_version,
            "instrument_id": "inst_synth_eq",
            "provider_id": "synth_prov_a",
            "venue_mic": "XNYS",
            "granularity": "daily",
            "session_date": session_date,
            "open_str": "100.00",
            "high_str": "105.00",
            "low_str": "99.00",
            "close_str": close_str,
            "volume_str": "1000",
            "currency": "USD",
            "bar_timestamp_utc": f"{session_date}T17:00:00Z",
            "effective_at": f"{session_date}T17:00:00Z",
            "known_at": f"{session_date}T17:05:00Z",
            "is_synthetic": True,
        }

    # 1. Pre-existing quarantine record must not inflate quarantined_count on retry
    bad_bar = _bar(schema_version="99.0")
    bad_json = json.dumps(bad_bar, sort_keys=True, separators=(",", ":"))
    q_id = (
        "q_"
        + hashlib.sha256(
            f"r_qretry:inst_synth_eq:c_q1:0:{bad_json}".encode()
        ).hexdigest()[:24]
    )
    db_session.add(
        PriceQuarantineRecord(
            quarantine_id=q_id,
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            schema_version="99.0",
            reason_code="unsupported_schema_version",
            detail="already persisted",
            payload_json=bad_bar,
            quarantined_at=datetime(2024, 5, 25, tzinfo=UTC),
        )
    )
    db_session.flush()

    q_out = ingest_price_chunk(
        db_session,
        PriceChunkInputDTO(
            run_id="r_qretry",
            idempotency_key="ik_qretry",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_id="inst_synth_eq",
            chunk_key="c_q1",
            chunk_start_date="2024-05-24",
            chunk_end_date="2024-05-24",
            raw_bars=[bad_bar],
            processed_at="2024-05-25T00:00:00Z",
        ),
    )
    assert q_out.quarantined_count == 0

    # 2. Intra-batch duplicate logical key with different content_hash must not hit UNIQUE violation
    bar_a = _bar(session_date="2024-05-28", close_str="101.00")
    bar_b = _bar(session_date="2024-05-28", close_str="102.00")
    dup_out = ingest_price_chunk(
        db_session,
        PriceChunkInputDTO(
            run_id="r_intrabatch",
            idempotency_key="ik_intrabatch",
            provider_id="synth_prov_a",
            manifest_hash=MANIFEST_HASH,
            instrument_id="inst_synth_eq",
            chunk_key="c_dup",
            chunk_start_date="2024-05-28",
            chunk_end_date="2024-05-28",
            raw_bars=[bar_a, bar_b],
            processed_at="2024-05-29T00:00:00Z",
        ),
    )
    assert dup_out.bars_written == 1
    assert dup_out.quarantined_count == 1
    q_records = list(
        db_session.scalars(
            select(PriceQuarantineRecord).where(
                PriceQuarantineRecord.reason_code == "intra_batch_conflict"
            )
        )
    )
    assert len(q_records) == 1

    # 3. Conflict API normalizes non-UTC offset timestamps to canonical UTC 'Z'
    api_eng = create_engine(f"sqlite:///{tmp_path / 'robin_api.db'}")
    Base.metadata.create_all(api_eng)
    with Session(api_eng) as s:
        _seed_base(s)
        ingest_price_chunk(
            s,
            PriceChunkInputDTO(
                run_id="r_cnf_tz",
                idempotency_key="ik_cnf_tz",
                provider_id="synth_prov_a",
                manifest_hash=MANIFEST_HASH,
                instrument_id="inst_synth_eq",
                chunk_key="c_tz",
                chunk_start_date="2024-05-24",
                chunk_end_date="2024-05-24",
                raw_bars=[_bar(close_str="100.50")],
                processed_at="2024-05-25T00:00:00Z",
            ),
        )
        bar_id = s.scalars(select(PriceBar.bar_id)).first()
        assert bar_id is not None
        tz_plus2 = timezone(timedelta(hours=2))
        s.add(
            PriceConflict(
                conflict_id="cnf_tz_test",
                instrument_id="inst_synth_eq",
                existing_bar_id=bar_id,
                candidate_bar_id=bar_id,
                session_date="2024-05-24",
                granularity="daily",
                venue_mic="XNYS",
                diff_json=[],
                detected_at=datetime(2024, 5, 25, 14, 0, 0, tzinfo=tz_plus2),
                resolution_status="unresolved",
            )
        )
        s.commit()

    monkeypatch.setattr(api, "engine", lambda: api_eng)
    client = TestClient(api.app)
    resp = client.get("/api/v1/prices/conflicts")
    assert resp.status_code == 200
    from typing import cast

    rows = cast(list[dict[str, object]], resp.json())
    assert len(rows) == 1
    # SQLite drops tzinfo on DateTime(timezone=True) roundtrip; assert canonical UTC 'Z' suffix
    assert rows[0]["detected_at"] == "2024-05-25T14:00:00Z"


def test_missing_fixture_returns_422(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from fastapi.testclient import TestClient
    from maxfolio import api

    api_eng = create_engine(f"sqlite:///{tmp_path / 'fixture_422.db'}")
    Base.metadata.create_all(api_eng)
    monkeypatch.setattr(api, "engine", lambda: api_eng)
    monkeypatch.setenv("MAXFOLIO_PRICE_FIXTURE", str(tmp_path / "does_not_exist.toml"))
    client = TestClient(api.app, raise_server_exceptions=False)
    resp = client.post(
        "/api/v1/prices/ingest/backfill",
        json={
            "run_id": "r_missing_fix",
            "idempotency_key": "ik_missing_fix",
            "provider_id": "synth_prov_a",
            "manifest_hash": MANIFEST_HASH,
            "instrument_ids": ["inst_synth_eq"],
            "start_date": "2024-05-24",
            "end_date": "2024-05-24",
            "processed_at": "2024-05-25T00:00:00Z",
        },
    )
    assert resp.status_code == 422
    assert "fixture" in resp.text.lower()


def test_non_unique_integrity_error_propagates(tmp_path: Path) -> None:
    from sqlalchemy import text
    from sqlalchemy.exc import IntegrityError

    fk_eng = create_engine(f"sqlite:///{tmp_path / 'fk_check.db'}")
    Base.metadata.create_all(fk_eng)
    try:
        with Session(fk_eng) as s:
            _seed_base(s)
            _ = s.execute(text("PRAGMA foreign_keys=ON"))
            bad_fk_bar: dict[str, object] = {
                "schema_version": "1.0",
                "instrument_id": "inst_nonexistent_fk",
                "provider_id": "synth_prov_a",
                "venue_mic": "XNYS",
                "granularity": "daily",
                "session_date": "2024-05-24",
                "open_str": "100.00",
                "high_str": "105.00",
                "low_str": "99.00",
                "close_str": "101.00",
                "volume_str": "1000",
                "currency": "USD",
                "bar_timestamp_utc": "2024-05-24T17:00:00Z",
                "effective_at": "2024-05-24T17:00:00Z",
                "known_at": "2024-05-24T17:05:00Z",
                "is_synthetic": True,
            }
            with pytest.raises(IntegrityError):
                ingest_price_chunk(
                    s,
                    PriceChunkInputDTO(
                        run_id="r_fk_fail",
                        idempotency_key="ik_fk_fail",
                        provider_id="synth_prov_a",
                        manifest_hash=MANIFEST_HASH,
                        instrument_id="inst_synth_eq",
                        chunk_key="c_fk",
                        chunk_start_date="2024-05-24",
                        chunk_end_date="2024-05-24",
                        raw_bars=[bad_fk_bar],
                        processed_at="2024-05-25T00:00:00Z",
                    ),
                )
    finally:
        fk_eng.dispose()
