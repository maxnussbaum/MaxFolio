from __future__ import annotations

import os
import subprocess
import sys
import threading
import uuid
from collections.abc import Iterator
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Final

import pytest
from maxfolio.clocks import BiTemporalStampDTO
from maxfolio.db import Base, DataManifest, Observation, ObservationProjection
from maxfolio.observations import (
    CorrectionTargetError,
    DataManifestDTO,
    DuplicateConflictError,
    EventClass,
    ObservationInputDTO,
    ObservationRecordDTO,
    ProjectionIntegrityError,
    append_observation,
    canonical_fingerprint,
    capture_observation_snapshot,
    compare_views,
    diff_views,
    query_view,
    rebuild_projections,
    register_manifest,
    resolve_view_records,
)
from pydantic import ValidationError
from sqlalchemy import create_engine, delete, inspect, select, text
from sqlalchemy.engine import make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

REPO_ROOT: Final[Path] = Path(__file__).resolve().parent.parent
MANIFEST_HASH: Final[str] = "a" * 64
DEP_LOCK_HASH: Final[str] = "b" * 64
DEFAULT_CREATED_AT: Final[str] = "2026-01-01T00:00:00Z"


def _make_record(
    *,
    observation_id: str,
    event_id: str,
    external_event_id: str,
    effective_at: str,
    known_at: str,
    payload: dict[str, object],
    event_class: EventClass = "market_observation",
    provider: str = "synthetic-feed",
    account_id: str = "acct-main",
    corrects_observation_id: str | None = None,
    published_at: str | None = None,
    local_trade_date: date | None = None,
) -> ObservationRecordDTO:
    return ObservationRecordDTO(
        observation_id=observation_id,
        event_id=event_id,
        provider=provider,
        account_id=account_id,
        external_event_id=external_event_id,
        source_fingerprint=canonical_fingerprint(payload),
        event_class=event_class,
        stamp=BiTemporalStampDTO(effective_at=effective_at, known_at=known_at),
        published_at=published_at,
        local_trade_date=local_trade_date,
        corrects_observation_id=corrects_observation_id,
        payload=payload,
        manifest_hash=MANIFEST_HASH,
    )


def test_march_correction_preserves_original_january_view() -> None:
    jan_original = _make_record(
        observation_id="obs-jan-1",
        event_id="evt-jan-1",
        external_event_id="ext-1",
        effective_at="2026-01-15T21:00:00Z",
        known_at="2026-01-16T02:00:00Z",
        payload={"price": "100.00", "symbol": "SYN_ETF"},
    )
    mar_correction = _make_record(
        observation_id="obs-mar-1",
        event_id="evt-mar-1",
        external_event_id="ext-1-corr-1",
        effective_at="2026-01-15T21:00:00Z",
        known_at="2026-03-05T14:30:00Z",
        payload={"price": "101.25", "symbol": "SYN_ETF"},
        corrects_observation_id="obs-jan-1",
    )

    records = [jan_original, mar_correction]

    jan_view = resolve_view_records(
        records,
        as_of_known_at="2026-01-31T23:59:59Z",
        effective_start="2026-01-01T00:00:00Z",
        effective_end="2026-01-31T23:59:59Z",
    )
    assert len(jan_view) == 1
    assert jan_view[0].observation_id == "obs-jan-1"
    assert jan_view[0].payload["price"] == "100.00"

    corrected_view = resolve_view_records(
        records,
        as_of_known_at="2026-03-31T23:59:59Z",
        effective_start="2026-01-01T00:00:00Z",
        effective_end="2026-01-31T23:59:59Z",
    )
    assert len(corrected_view) == 1
    assert corrected_view[0].observation_id == "obs-mar-1"
    assert corrected_view[0].payload["price"] == "101.25"

    # Original January view remains unchanged when re-queried.
    replayed_jan = resolve_view_records(
        records,
        as_of_known_at="2026-01-31T23:59:59Z",
        effective_start="2026-01-01T00:00:00Z",
        effective_end="2026-01-31T23:59:59Z",
    )
    assert replayed_jan == jan_view

    comparison = diff_views(
        jan_view,
        corrected_view,
        baseline_known_at="2026-01-31T23:59:59Z",
        comparison_known_at="2026-03-31T23:59:59Z",
        chain_links={"obs-mar-1": "obs-jan-1"},
    )
    assert len(comparison.added) == 0
    assert len(comparison.removed) == 0
    assert len(comparison.unchanged) == 0
    assert len(comparison.corrected) == 1
    assert comparison.corrected[0].root_observation_id == "obs-jan-1"
    assert comparison.corrected[0].before.payload["price"] == "100.00"
    assert comparison.corrected[0].after.payload["price"] == "101.25"


def test_multihop_correction_chain_resolves_per_known_at() -> None:
    v1 = _make_record(
        observation_id="obs-1",
        event_id="evt-1",
        external_event_id="ext-1",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-10T01:00:00Z",
        payload={"amount": "10.00"},
        event_class="income",
    )
    v2 = _make_record(
        observation_id="obs-2",
        event_id="evt-2",
        external_event_id="ext-2",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-02-01T01:00:00Z",
        payload={"amount": "12.00"},
        event_class="income",
        corrects_observation_id="obs-1",
    )
    v3 = _make_record(
        observation_id="obs-3",
        event_id="evt-3",
        external_event_id="ext-3",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-03-15T01:00:00Z",
        payload={"amount": "12.50"},
        event_class="income",
        corrects_observation_id="obs-2",
    )

    records = [v3, v1, v2]  # intentionally out of order
    assert [
        r.observation_id
        for r in resolve_view_records(records, as_of_known_at="2026-01-20T00:00:00Z")
    ] == ["obs-1"]
    assert [
        r.observation_id
        for r in resolve_view_records(records, as_of_known_at="2026-02-20T00:00:00Z")
    ] == ["obs-2"]
    assert [
        r.observation_id
        for r in resolve_view_records(records, as_of_known_at="2026-03-20T00:00:00Z")
    ] == ["obs-3"]


def test_equal_known_at_multihop_chain_selects_topological_head() -> None:
    obs_root = _make_record(
        observation_id="obs-1",
        event_id="evt-1",
        external_event_id="ext-1",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-10T01:00:00Z",
        payload={"amount": "10.00"},
        event_class="income",
    )
    obs_mid = _make_record(
        observation_id="obs-z",
        event_id="evt-z",
        external_event_id="ext-z",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-02-01T00:00:00Z",
        payload={"amount": "12.00"},
        event_class="income",
        corrects_observation_id="obs-1",
    )
    obs_tip = _make_record(
        observation_id="obs-a",
        event_id="evt-a",
        external_event_id="ext-a",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-02-01T00:00:00Z",
        payload={"amount": "15.00"},
        event_class="income",
        corrects_observation_id="obs-z",
    )

    resolved = resolve_view_records(
        [obs_root, obs_mid, obs_tip],
        as_of_known_at="2026-02-01T00:00:00Z",
    )
    assert [r.observation_id for r in resolved] == ["obs-a"]
    assert resolved[0].payload["amount"] == "15.00"


def test_select_chain_heads_rejects_forked_chain() -> None:
    obs_root = _make_record(
        observation_id="obs-fork-root",
        event_id="evt-fork-root",
        external_event_id="ext-fork-root",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-10T01:00:00Z",
        payload={"amount": "10.00"},
    )
    fork_a = _make_record(
        observation_id="obs-fork-a",
        event_id="evt-fork-a",
        external_event_id="ext-fork-a",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-02-01T00:00:00Z",
        payload={"amount": "11.00"},
        corrects_observation_id="obs-fork-root",
    )
    fork_b = _make_record(
        observation_id="obs-fork-b",
        event_id="evt-fork-b",
        external_event_id="ext-fork-b",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-02-02T00:00:00Z",
        payload={"amount": "12.00"},
        corrects_observation_id="obs-fork-root",
    )

    with pytest.raises(ProjectionIntegrityError, match="forked correction chain"):
        resolve_view_records(
            [obs_root, fork_a, fork_b],
            as_of_known_at="2026-03-01T00:00:00Z",
        )


def test_event_class_separation_filters_cleanly() -> None:
    obs_income = _make_record(
        observation_id="obs-inc",
        event_id="evt-inc",
        external_event_id="ext-inc",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-10T01:00:00Z",
        payload={"amount": "25.00"},
        event_class="income",
    )
    obs_transfer = _make_record(
        observation_id="obs-xfer",
        event_id="evt-xfer",
        external_event_id="ext-xfer",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-10T02:00:00Z",
        payload={"amount": "500.00"},
        event_class="internal_transfer",
    )
    obs_flow = _make_record(
        observation_id="obs-flow",
        event_id="evt-flow",
        external_event_id="ext-flow",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-10T03:00:00Z",
        payload={"amount": "1000.00"},
        event_class="external_flow",
    )

    records = [obs_income, obs_transfer, obs_flow]
    assert [
        r.observation_id
        for r in resolve_view_records(
            records,
            as_of_known_at="2026-01-31T00:00:00Z",
            event_class="income",
        )
    ] == ["obs-inc"]
    assert [
        r.observation_id
        for r in resolve_view_records(
            records,
            as_of_known_at="2026-01-31T00:00:00Z",
            event_class="internal_transfer",
        )
    ] == ["obs-xfer"]
    assert [
        r.observation_id
        for r in resolve_view_records(
            records,
            as_of_known_at="2026-01-31T00:00:00Z",
            event_class="external_flow",
        )
    ] == ["obs-flow"]


def test_effective_window_shift_appears_as_removed_in_baseline_window() -> None:
    jan_obs = _make_record(
        observation_id="obs-shift-1",
        event_id="evt-shift-1",
        external_event_id="ext-shift-1",
        effective_at="2026-01-31T20:00:00Z",
        known_at="2026-01-31T21:00:00Z",
        payload={"amount": "42.00"},
        event_class="external_flow",
    )
    feb_correction = _make_record(
        observation_id="obs-shift-2",
        event_id="evt-shift-2",
        external_event_id="ext-shift-2",
        effective_at="2026-02-01T20:00:00Z",
        known_at="2026-02-02T10:00:00Z",
        payload={"amount": "42.00"},
        event_class="external_flow",
        corrects_observation_id="obs-shift-1",
    )

    records = [jan_obs, feb_correction]
    jan_before = resolve_view_records(
        records,
        as_of_known_at="2026-01-31T23:59:59Z",
        effective_start="2026-01-01T00:00:00Z",
        effective_end="2026-01-31T23:59:59Z",
    )
    jan_after = resolve_view_records(
        records,
        as_of_known_at="2026-02-28T23:59:59Z",
        effective_start="2026-01-01T00:00:00Z",
        effective_end="2026-01-31T23:59:59Z",
    )
    assert len(jan_before) == 1
    assert len(jan_after) == 0

    comparison = diff_views(
        jan_before,
        jan_after,
        baseline_known_at="2026-01-31T23:59:59Z",
        comparison_known_at="2026-02-28T23:59:59Z",
        chain_links={"obs-shift-2": "obs-shift-1"},
    )
    assert [r.observation_id for r in comparison.removed] == ["obs-shift-1"]


def test_resolve_rejects_dangling_target_and_cycle() -> None:
    dangling = _make_record(
        observation_id="obs-orphan",
        event_id="evt-orphan",
        external_event_id="ext-orphan",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-11T00:00:00Z",
        payload={"price": "1.00"},
        corrects_observation_id="obs-missing",
    )
    with pytest.raises(ProjectionIntegrityError, match="missing correction target"):
        resolve_view_records([dangling], as_of_known_at="2026-02-01T00:00:00Z")

    cyc_a = _make_record(
        observation_id="obs-a",
        event_id="evt-a",
        external_event_id="ext-a",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-11T00:00:00Z",
        payload={"price": "1.00"},
        corrects_observation_id="obs-b",
    )
    cyc_b = _make_record(
        observation_id="obs-b",
        event_id="evt-b",
        external_event_id="ext-b",
        effective_at="2026-01-10T00:00:00Z",
        known_at="2026-01-12T00:00:00Z",
        payload={"price": "2.00"},
        corrects_observation_id="obs-a",
    )
    with pytest.raises(ProjectionIntegrityError, match="cycle"):
        resolve_view_records([cyc_a, cyc_b], as_of_known_at="2026-02-01T00:00:00Z")


def test_canonical_fingerprint_is_key_order_independent_and_rejects_nan() -> None:
    fp1 = canonical_fingerprint({"b": "2.00", "a": "1.00"})
    fp2 = canonical_fingerprint({"a": "1.00", "b": "2.00"})
    assert fp1 == fp2
    assert len(fp1) == 64

    with pytest.raises(ValueError, match="Out of range float"):
        canonical_fingerprint({"bad": float("nan")})


def test_dto_validation_rejects_ambiguous_time_and_self_correction() -> None:
    with pytest.raises(ValidationError):
        ObservationInputDTO(
            observation_id="obs-1",
            event_id="evt-1",
            provider="synthetic-feed",
            account_id="acct-main",
            external_event_id="ext-1",
            event_class="market_observation",
            stamp=BiTemporalStampDTO(
                effective_at="2026-01-15T12:00:00",  # naive timestamp
                known_at="2026-01-15T12:00:00Z",
            ),
            manifest_hash=MANIFEST_HASH,
            payload={"price": "10.00"},
        )

    with pytest.raises(ValidationError, match="cannot correct itself"):
        ObservationInputDTO(
            observation_id="obs-self",
            event_id="evt-self",
            provider="synthetic-feed",
            account_id="acct-main",
            external_event_id="ext-self",
            event_class="market_observation",
            stamp=BiTemporalStampDTO(
                effective_at="2026-01-15T12:00:00Z",
                known_at="2026-01-16T12:00:00Z",
            ),
            manifest_hash=MANIFEST_HASH,
            payload={"price": "10.00"},
            corrects_observation_id="obs-self",
        )

    with pytest.raises(ValidationError):
        DataManifestDTO(
            manifest_hash="not-a-sha256",
            release_version="0.1.0",
            dependency_lock_hash=DEP_LOCK_HASH,
            data_source_version="synthetic-v1",
            created_at=DEFAULT_CREATED_AT,
        )


@pytest.fixture
def disposable_db_url() -> Iterator[str]:
    base_raw = os.getenv("MAXFOLIO_DATABASE_URL")
    if not base_raw:
        pytest.skip("MAXFOLIO_DATABASE_URL is not set")
    base_url = make_url(base_raw)
    db_name = f"maxfolio_m02b_{uuid.uuid4().hex[:12]}"
    admin_engine = create_engine(base_url, isolation_level="AUTOCOMMIT")
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
        yield base_url.set(database=db_name).render_as_string(hide_password=False)
    finally:
        with admin_engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) "
                    "FROM pg_stat_activity "
                    "WHERE datname = :db_name AND pid <> pg_backend_pid()"
                ),
                {"db_name": db_name},
            )
            conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}"'))
        admin_engine.dispose()


def _run_alembic(db_url: str, *args: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "backend")
    env["MAXFOLIO_DATABASE_URL"] = db_url
    return subprocess.run(
        [sys.executable, "-m", "alembic", "-c", str(REPO_ROOT / "alembic.ini"), *args],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )


def _seed_manifest(session: Session) -> DataManifestDTO:
    return register_manifest(
        session,
        DataManifestDTO(
            manifest_hash=MANIFEST_HASH,
            release_version="0.1.0",
            dependency_lock_hash=DEP_LOCK_HASH,
            data_source_version="synthetic-v1",
            created_at=DEFAULT_CREATED_AT,
        ),
    )


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_postgres_bitemporal_correction_and_views(disposable_db_url: str) -> None:
    assert _run_alembic(disposable_db_url, "upgrade", "head").returncode == 0
    assert _run_alembic(disposable_db_url, "check").returncode == 0

    db_engine = create_engine(disposable_db_url)
    try:
        with Session(db_engine) as session:
            _seed_manifest(session)
            jan = append_observation(
                session,
                ObservationInputDTO(
                    observation_id="obs-jan-1",
                    event_id="evt-jan-1",
                    provider="synthetic-feed",
                    account_id="acct-main",
                    external_event_id="ext-1",
                    event_class="market_observation",
                    stamp=BiTemporalStampDTO(
                        effective_at="2026-01-15T21:00:00Z",
                        known_at="2026-01-16T02:00:00Z",
                    ),
                    local_trade_date=date(2026, 1, 15),
                    manifest_hash=MANIFEST_HASH,
                    payload={"price": "100.00", "symbol": "SYN_ETF"},
                ),
            )
            mar = append_observation(
                session,
                ObservationInputDTO(
                    observation_id="obs-mar-1",
                    event_id="evt-mar-1",
                    provider="synthetic-feed",
                    account_id="acct-main",
                    external_event_id="ext-1-corr",
                    event_class="market_observation",
                    stamp=BiTemporalStampDTO(
                        effective_at="2026-01-15T21:00:00Z",
                        known_at="2026-03-05T14:30:00Z",
                    ),
                    local_trade_date=date(2026, 1, 15),
                    corrects_observation_id=jan.observation_id,
                    manifest_hash=MANIFEST_HASH,
                    payload={"price": "101.25", "symbol": "SYN_ETF"},
                ),
            )
            session.commit()

            jan_view = query_view(
                session,
                as_of_known_at="2026-01-31T23:59:59Z",
                effective_start="2026-01-01T00:00:00Z",
                effective_end="2026-01-31T23:59:59Z",
            )
            mar_view = query_view(
                session,
                as_of_known_at="2026-03-31T23:59:59Z",
                effective_start="2026-01-01T00:00:00Z",
                effective_end="2026-01-31T23:59:59Z",
            )
            assert [r.observation_id for r in jan_view] == [jan.observation_id]
            assert jan_view[0].payload["price"] == "100.00"
            assert [r.observation_id for r in mar_view] == [mar.observation_id]
            assert mar_view[0].payload["price"] == "101.25"

            cmp_result = compare_views(
                session,
                baseline_known_at="2026-01-31T23:59:59Z",
                comparison_known_at="2026-03-31T23:59:59Z",
                effective_start="2026-01-01T00:00:00Z",
                effective_end="2026-01-31T23:59:59Z",
            )
            assert len(cmp_result.corrected) == 1
            assert cmp_result.corrected[0].before.payload["price"] == "100.00"
            assert cmp_result.corrected[0].after.payload["price"] == "101.25"

            # Verify projection updated transactionally and rebuild matches identically.
            before_rebuild = list(
                session.scalars(
                    select(ObservationProjection).order_by(
                        ObservationProjection.root_observation_id
                    )
                )
            )
            assert len(before_rebuild) == 1
            assert before_rebuild[0].effective_observation_id == mar.observation_id

            session.execute(delete(ObservationProjection))
            session.flush()
            rebuilt_count = rebuild_projections(session)
            assert rebuilt_count == 1
            after_rebuild = list(
                session.scalars(
                    select(ObservationProjection).order_by(
                        ObservationProjection.root_observation_id
                    )
                )
            )
            assert [
                (p.root_observation_id, p.effective_observation_id, p.payload)
                for p in after_rebuild
            ] == [
                (p.root_observation_id, p.effective_observation_id, p.payload)
                for p in before_rebuild
            ]
    finally:
        db_engine.dispose()


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_postgres_immutability_dedup_and_guards(disposable_db_url: str) -> None:
    assert _run_alembic(disposable_db_url, "upgrade", "head").returncode == 0
    db_engine = create_engine(disposable_db_url)
    try:
        with Session(db_engine) as session:
            _seed_manifest(session)
            base_input = ObservationInputDTO(
                observation_id="obs-imm-1",
                event_id="evt-imm-1",
                provider="synthetic-feed",
                account_id="acct-main",
                external_event_id="ext-imm-1",
                event_class="income",
                stamp=BiTemporalStampDTO(
                    effective_at="2026-01-10T00:00:00Z",
                    known_at="2026-01-10T01:00:00Z",
                ),
                manifest_hash=MANIFEST_HASH,
                payload={"amount": "50.00"},
            )
            first = append_observation(session, base_input)
            session.commit()

            # Exact retry is idempotent.
            retry = append_observation(session, base_input)
            assert retry == first

            # Conflicting fingerprint fails closed.
            with pytest.raises(DuplicateConflictError):
                append_observation(
                    session,
                    base_input.model_copy(
                        update={
                            "observation_id": "obs-imm-dup",
                            "event_id": "evt-imm-dup",
                            "payload": {"amount": "99.99"},
                        }
                    ),
                )
            session.rollback()

            # Causal inversion fails closed.
            with pytest.raises(CorrectionTargetError, match="before target"):
                append_observation(
                    session,
                    ObservationInputDTO(
                        observation_id="obs-early-corr",
                        event_id="evt-early-corr",
                        provider="synthetic-feed",
                        account_id="acct-main",
                        external_event_id="ext-early-corr",
                        event_class="income",
                        stamp=BiTemporalStampDTO(
                            effective_at="2026-01-10T00:00:00Z",
                            known_at="2026-01-09T00:00:00Z",
                        ),
                        corrects_observation_id="obs-imm-1",
                        manifest_hash=MANIFEST_HASH,
                        payload={"amount": "51.00"},
                    ),
                )

            # First valid correction succeeds; second branch fails closed.
            append_observation(
                session,
                ObservationInputDTO(
                    observation_id="obs-corr-a",
                    event_id="evt-corr-a",
                    provider="synthetic-feed",
                    account_id="acct-main",
                    external_event_id="ext-corr-a",
                    event_class="external_flow",  # reclassification allowed
                    stamp=BiTemporalStampDTO(
                        effective_at="2026-01-10T00:00:00Z",
                        known_at="2026-01-12T00:00:00Z",
                    ),
                    corrects_observation_id="obs-imm-1",
                    manifest_hash=MANIFEST_HASH,
                    payload={"amount": "50.00"},
                ),
            )
            session.commit()

            with pytest.raises(CorrectionTargetError, match="already has a correction"):
                append_observation(
                    session,
                    ObservationInputDTO(
                        observation_id="obs-corr-b",
                        event_id="evt-corr-b",
                        provider="synthetic-feed",
                        account_id="acct-main",
                        external_event_id="ext-corr-b",
                        event_class="income",
                        stamp=BiTemporalStampDTO(
                            effective_at="2026-01-10T00:00:00Z",
                            known_at="2026-01-13T00:00:00Z",
                        ),
                        corrects_observation_id="obs-imm-1",
                        manifest_hash=MANIFEST_HASH,
                        payload={"amount": "52.00"},
                    ),
                )
            session.rollback()

            # Snapshot deduplication returns the same snapshot for identical inputs.
            snap1 = capture_observation_snapshot(
                session,
                snapshot_id="snap-1",
                as_of_known_at="2026-01-31T00:00:00Z",
                manifest_hash=MANIFEST_HASH,
                created_at="2026-02-01T00:00:00Z",
            )
            session.commit()
            snap2 = capture_observation_snapshot(
                session,
                snapshot_id="snap-2",
                as_of_known_at="2026-01-31T00:00:00Z",
                manifest_hash=MANIFEST_HASH,
                created_at="2026-02-02T00:00:00Z",
            )
            assert snap2.snapshot_id == snap1.snapshot_id
            assert snap2.content_hash == snap1.content_hash

            # Trigger forbids raw UPDATE and DELETE on observations.
            with pytest.raises(DBAPIError, match="append-only"):
                session.execute(
                    text(
                        "UPDATE observations SET provider = 'evil' "
                        "WHERE observation_id = 'obs-imm-1'"
                    )
                )
            session.rollback()

            with pytest.raises(DBAPIError, match="append-only"):
                session.execute(
                    text("DELETE FROM observations WHERE observation_id = 'obs-imm-1'")
                )
            session.rollback()

            # Manifest collision with different release_version fails closed.
            with pytest.raises(DuplicateConflictError):
                register_manifest(
                    session,
                    DataManifestDTO(
                        manifest_hash=MANIFEST_HASH,
                        release_version="9.9.9",
                        dependency_lock_hash=DEP_LOCK_HASH,
                        data_source_version="synthetic-v1",
                        created_at=DEFAULT_CREATED_AT,
                    ),
                )
            session.rollback()

            # Conflicting metadata (published_at / local_trade_date) fails closed.
            with pytest.raises(DuplicateConflictError):
                append_observation(
                    session,
                    base_input.model_copy(
                        update={"published_at": "2026-01-16T00:00:00Z"}
                    ),
                )
            with pytest.raises(DuplicateConflictError):
                append_observation(
                    session,
                    base_input.model_copy(
                        update={"local_trade_date": date(2026, 1, 10)}
                    ),
                )

            # Reusing an existing snapshot_id for a different content_hash fails closed.
            with pytest.raises(DuplicateConflictError):
                capture_observation_snapshot(
                    session,
                    snapshot_id="snap-1",
                    as_of_known_at="2026-01-11T00:00:00Z",
                    manifest_hash=MANIFEST_HASH,
                    created_at="2026-02-02T00:00:00Z",
                )
            session.rollback()

            # Confirm UTC timestamps preserved.
            row = session.get(Observation, "obs-imm-1")
            assert row is not None
            assert row.effective_at.astimezone(UTC) == datetime(
                2026, 1, 10, 0, 0, tzinfo=UTC
            )
            assert session.get(DataManifest, MANIFEST_HASH) is not None
            assert "observations" in Base.metadata.tables
    finally:
        db_engine.dispose()


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_postgres_downgrade_removes_m02b_objects(disposable_db_url: str) -> None:
    assert _run_alembic(disposable_db_url, "upgrade", "head").returncode == 0
    assert _run_alembic(disposable_db_url, "downgrade", "0001").returncode == 0
    db_engine = create_engine(disposable_db_url)
    try:
        tables = set(inspect(db_engine).get_table_names())
        assert "verification" in tables
        for name in (
            "data_manifests",
            "observations",
            "observation_projections",
            "observation_snapshots",
        ):
            assert name not in tables
    finally:
        db_engine.dispose()

    assert _run_alembic(disposable_db_url, "upgrade", "head").returncode == 0
    assert _run_alembic(disposable_db_url, "check").returncode == 0


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_postgres_concurrent_corrections_raise_domain_error(
    disposable_db_url: str,
) -> None:
    assert _run_alembic(disposable_db_url, "upgrade", "head").returncode == 0
    db_engine = create_engine(disposable_db_url)
    try:
        with Session(db_engine) as session:
            _seed_manifest(session)
            append_observation(
                session,
                ObservationInputDTO(
                    observation_id="obs-race-target",
                    event_id="evt-race-target",
                    provider="synthetic-feed",
                    account_id="acct-main",
                    external_event_id="ext-race-target",
                    event_class="market_observation",
                    stamp=BiTemporalStampDTO(
                        effective_at="2026-01-15T21:00:00Z",
                        known_at="2026-01-16T02:00:00Z",
                    ),
                    manifest_hash=MANIFEST_HASH,
                    payload={"price": "100.00"},
                ),
            )
            session.commit()

        barrier = threading.Barrier(2)
        outcomes: list[tuple[str, str]] = []
        lock = threading.Lock()

        def worker(suffix: str, price: str) -> None:
            with Session(db_engine) as worker_session:
                barrier.wait(timeout=10)
                try:
                    append_observation(
                        worker_session,
                        ObservationInputDTO(
                            observation_id=f"obs-race-{suffix}",
                            event_id=f"evt-race-{suffix}",
                            provider="synthetic-feed",
                            account_id="acct-main",
                            external_event_id=f"ext-race-{suffix}",
                            event_class="market_observation",
                            stamp=BiTemporalStampDTO(
                                effective_at="2026-01-15T21:00:00Z",
                                known_at="2026-03-01T12:00:00Z",
                            ),
                            corrects_observation_id="obs-race-target",
                            manifest_hash=MANIFEST_HASH,
                            payload={"price": price},
                        ),
                    )
                    worker_session.commit()
                    result = ("ok", suffix)
                except CorrectionTargetError:
                    worker_session.rollback()
                    result = ("correction_target_error", suffix)
                except Exception as exc:
                    worker_session.rollback()
                    result = (type(exc).__name__, str(exc))
                with lock:
                    outcomes.append(result)

        t1 = threading.Thread(target=worker, args=("a", "101.00"))
        t2 = threading.Thread(target=worker, args=("b", "102.00"))
        t1.start()
        t2.start()
        t1.join(timeout=30)
        t2.join(timeout=30)

        assert len(outcomes) == 2
        statuses = sorted(item[0] for item in outcomes)
        assert statuses == ["correction_target_error", "ok"], outcomes
    finally:
        db_engine.dispose()
