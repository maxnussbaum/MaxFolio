"""Tests for policy-driven work scheduling, DAGs, rate limits, and clock drift (M04b)."""

from __future__ import annotations

import os
import subprocess
import sys
import uuid
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from maxfolio.db import ScheduledRun, ScheduleEvent, SchedulePolicy, SourceHealthState
from maxfolio.outcomes import ExecutionEnvironment
from maxfolio.scheduler import (
    CapacityBudgetDTO,
    ClockDriftError,
    IngestionMode,
    InvalidRunTransitionError,
    MissedRunPolicy,
    RunTransitionInputDTO,
    ScheduleCycleError,
    ScheduleCycleInputDTO,
    SchedulePolicyDTO,
    SchedulerError,
    SourceHealthDTO,
    StaleApprovalError,
    TaskKind,
    TaskPriority,
    TriggerKind,
    allocate_dispatch_batch,
    check_clock_drift,
    generate_due_slots,
    get_schedule_preview,
    materialize_schedule_cycle,
    preview_schedule_runs,
    set_source_health,
    transition_scheduled_run,
    upsert_schedule_policy,
    validate_approval_for_transition,
    validate_dependency_graph,
)
from pydantic import ValidationError
from sqlalchemy import create_engine, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import DBAPIError
from sqlalchemy.orm import Session

REPO_ROOT: Final[Path] = Path(__file__).resolve().parent.parent


def _ts(hour: int, minute: int = 0, second: int = 0, *, day: int = 2) -> str:
    return (
        datetime(2026, 1, day, hour, minute, second, tzinfo=UTC)
        .isoformat()
        .replace("+00:00", "Z")
    )


def _policy(
    *,
    environment: ExecutionEnvironment = "simulated",
    task_key: str = "task-a",
    task_kind: TaskKind = "data_backfill",
    trigger_kind: TriggerKind = "interval",
    ingestion_mode: IngestionMode = "polling",
    missed_run_policy: MissedRunPolicy = "backfill_all",
    priority: TaskPriority = "normal",
    interval_seconds: int | None = 3600,
    calendar_times_utc: tuple[str, ...] = (),
    depends_on_tasks: tuple[str, ...] = (),
    source_key: str | None = "src-mkt",
    decision_type: str | None = None,
    max_staleness_seconds: int | None = None,
    max_backfill_runs: int = 100,
    max_clock_drift_seconds: int = 5,
    rate_limit_bucket: str | None = None,
    rate_limit_per_window: int | None = None,
    rate_limit_window_seconds: int | None = None,
    enabled: bool = True,
) -> SchedulePolicyDTO:
    return SchedulePolicyDTO(
        environment=environment,
        task_key=task_key,
        task_kind=task_kind,
        trigger_kind=trigger_kind,
        ingestion_mode=ingestion_mode,
        missed_run_policy=missed_run_policy,
        priority=priority,
        interval_seconds=interval_seconds,
        calendar_times_utc=calendar_times_utc,
        depends_on_tasks=depends_on_tasks,
        source_key=source_key,
        decision_type=decision_type,
        max_staleness_seconds=max_staleness_seconds,
        max_backfill_runs=max_backfill_runs,
        max_clock_drift_seconds=max_clock_drift_seconds,
        rate_limit_bucket=rate_limit_bucket,
        rate_limit_per_window=rate_limit_per_window,
        rate_limit_window_seconds=rate_limit_window_seconds,
        enabled=enabled,
    )


# ---------------------------------------------------------------------------
# Strict DTO validation (Q373)
# ---------------------------------------------------------------------------


def test_policy_dto_rejects_extra_fields_and_invalid_bounds() -> None:
    with pytest.raises(ValidationError):
        SchedulePolicyDTO.model_validate(
            {
                "environment": "simulated",
                "task_key": "t1",
                "task_kind": "data_backfill",
                "trigger_kind": "interval",
                "ingestion_mode": "polling",
                "missed_run_policy": "backfill_all",
                "priority": "normal",
                "interval_seconds": 60,
                "unexpected": True,
            }
        )

    with pytest.raises(ValidationError, match="interval_seconds"):
        _policy(trigger_kind="interval", interval_seconds=None)

    with pytest.raises(ValidationError, match="calendar_times_utc"):
        _policy(
            trigger_kind="calendar",
            interval_seconds=None,
            calendar_times_utc=(),
        )

    with pytest.raises(ValidationError, match="HH:MM"):
        _policy(
            trigger_kind="calendar",
            interval_seconds=None,
            calendar_times_utc=("25:99",),
        )

    with pytest.raises(ValidationError, match="max_backfill_runs"):
        _policy(max_backfill_runs=0)

    with pytest.raises(ValidationError, match="max_backfill_runs"):
        _policy(max_backfill_runs=10_001)

    with pytest.raises(ValidationError, match="max_clock_drift_seconds"):
        _policy(max_clock_drift_seconds=-1)


def test_capacity_budget_rejects_reserved_exceeding_total() -> None:
    with pytest.raises(ValidationError, match="reserved_critical_slots"):
        CapacityBudgetDTO(max_concurrent_total=2, reserved_critical_slots=3)


# ---------------------------------------------------------------------------
# Dependency graph validation (Q374)
# ---------------------------------------------------------------------------


def test_dependency_graph_orders_topologically_and_rejects_cycles() -> None:
    c = _policy(task_key="c", depends_on_tasks=("b",))
    b = _policy(task_key="b", depends_on_tasks=("a",))
    a = _policy(task_key="a")

    ordered = validate_dependency_graph([c, b, a])
    assert [p.task_key for p in ordered] == ["a", "b", "c"]

    with pytest.raises(ScheduleCycleError, match="cycle"):
        validate_dependency_graph(
            [_policy(task_key="self", depends_on_tasks=("self",))]
        )

    with pytest.raises(ScheduleCycleError, match="cycle"):
        validate_dependency_graph(
            [
                _policy(task_key="x", depends_on_tasks=("y",)),
                _policy(task_key="y", depends_on_tasks=("z",)),
                _policy(task_key="z", depends_on_tasks=("x",)),
            ]
        )

    with pytest.raises(ScheduleCycleError, match="unknown"):
        validate_dependency_graph(
            [_policy(task_key="child", depends_on_tasks=("ghost",))]
        )


# ---------------------------------------------------------------------------
# Clock drift guard (Q385)
# ---------------------------------------------------------------------------


def test_clock_drift_guard_allows_within_threshold_and_blocks_excess() -> None:
    check_clock_drift(_ts(10, 0, 5), _ts(10, 0, 0), max_drift_seconds=5)
    check_clock_drift(_ts(10, 0, 0), _ts(10, 0, 5), max_drift_seconds=5)

    with pytest.raises(ClockDriftError, match="clock drift"):
        check_clock_drift(_ts(10, 0, 6), _ts(10, 0, 0), max_drift_seconds=5)

    with pytest.raises(ClockDriftError, match="clock drift"):
        check_clock_drift(_ts(9, 59, 54), _ts(10, 0, 0), max_drift_seconds=5)


# ---------------------------------------------------------------------------
# Slot generation (Q370)
# ---------------------------------------------------------------------------


def test_generate_due_slots_for_interval_and_calendar() -> None:
    interval_pol = _policy(trigger_kind="interval", interval_seconds=3600)
    slots = generate_due_slots(interval_pol, _ts(10), _ts(13))
    assert slots == (_ts(10), _ts(11), _ts(12), _ts(13))

    assert generate_due_slots(interval_pol, _ts(14), _ts(13)) == ()

    cal_pol = _policy(
        trigger_kind="calendar",
        interval_seconds=None,
        calendar_times_utc=("09:30", "16:00"),
    )
    cal_slots = generate_due_slots(cal_pol, _ts(0, day=2), _ts(23, 59, day=3))
    assert cal_slots == (
        _ts(9, 30, day=2),
        _ts(16, 0, day=2),
        _ts(9, 30, day=3),
        _ts(16, 0, day=3),
    )

    tiny_pol = _policy(trigger_kind="interval", interval_seconds=1)
    with pytest.raises(ValueError, match="MAX_SLOTS_PER_WINDOW"):
        generate_due_slots(tiny_pol, _ts(0, day=2), _ts(4, day=2))


# ---------------------------------------------------------------------------
# Missed-run rules (Q371), dedup (Q375), outages (Q122), freshness (Q123)
# ---------------------------------------------------------------------------


def test_missed_run_backfill_coalesce_reassess_and_skip() -> None:
    backfill = _policy(
        task_key="mkt-backfill",
        task_kind="data_backfill",
        missed_run_policy="backfill_all",
        interval_seconds=3600,
        max_backfill_runs=3,
    )
    research = _policy(
        task_key="res-sweep",
        task_kind="research",
        missed_run_policy="coalesce_latest",
        interval_seconds=3600,
    )
    order = _policy(
        task_key="order-exec",
        task_kind="order_execution",
        missed_run_policy="reassess_fresh",
        priority="critical",
        interval_seconds=3600,
        decision_type="rebalance_order",
        max_staleness_seconds=300,
    )
    skipped = _policy(
        task_key="heartbeat",
        task_kind="recovery_check",
        missed_run_policy="skip",
        interval_seconds=3600,
    )

    plan = preview_schedule_runs(
        [backfill, research, order, skipped],
        last_completed_by_task={},
        window_start=_ts(10),
        window_end=_ts(13),
        source_health={},
        now=_ts(13),
        data_known_at_by_source={"src-mkt": _ts(12, 59)},
        input_fingerprints={},
        prior_fingerprints={},
        prior_approval_hashes={"order-exec": "a" * 64},
    )

    bf_runs = [r for r in plan if r.task_key == "mkt-backfill"]
    assert len(bf_runs) == 3  # capped by max_backfill_runs
    assert [r.status for r in bf_runs] == ["pending", "pending", "pending"]
    assert [r.scheduled_for for r in bf_runs] == [_ts(11), _ts(12), _ts(13)]

    res_runs = [r for r in plan if r.task_key == "res-sweep"]
    assert len(res_runs) == 1
    assert res_runs[0].status == "pending"
    assert res_runs[0].scheduled_for == _ts(13)
    assert res_runs[0].coalesced_slots == (_ts(10), _ts(11), _ts(12))

    ord_runs = [r for r in plan if r.task_key == "order-exec"]
    assert len(ord_runs) == 1
    assert ord_runs[0].status == "awaiting_reassessment"
    assert ord_runs[0].approval_hash is None
    assert ord_runs[0].stale_approval_rejected is True
    assert ord_runs[0].coalesced_slots == (_ts(10), _ts(11), _ts(12))

    skip_runs = [r for r in plan if r.task_key == "heartbeat"]
    assert len(skip_runs) == 1
    assert skip_runs[0].status == "skipped_missed"

    # A single due slot under skip is an on-time run (not a missed downtime window).
    single_skip_plan = preview_schedule_runs(
        [skipped],
        last_completed_by_task={},
        window_start=_ts(13),
        window_end=_ts(13),
        source_health={},
        now=_ts(13),
        data_known_at_by_source={"src-mkt": _ts(12, 59)},
        input_fingerprints={},
        prior_fingerprints={},
        prior_approval_hashes={},
    )
    assert len(single_skip_plan) == 1
    assert single_skip_plan[0].status == "pending"


def test_unchanged_input_fingerprint_skips_redundant_work() -> None:
    pol = _policy(
        task_key="res-unchanged",
        task_kind="research",
        missed_run_policy="coalesce_latest",
    )
    fp = "b" * 64
    plan = preview_schedule_runs(
        [pol],
        last_completed_by_task={},
        window_start=_ts(10),
        window_end=_ts(10),
        source_health={},
        now=_ts(10),
        data_known_at_by_source={},
        input_fingerprints={"res-unchanged": fp},
        prior_fingerprints={"res-unchanged": fp},
        prior_approval_hashes={},
    )
    assert len(plan) == 1
    assert plan[0].status == "skipped_unchanged"
    assert plan[0].input_fingerprint == fp


def test_outage_isolates_affected_source_and_marks_stale_analytics() -> None:
    affected = _policy(
        task_key="analytics-bad",
        task_kind="analytics",
        source_key="src-down",
    )
    healthy = _policy(
        task_key="analytics-ok",
        task_kind="analytics",
        source_key="src-up",
    )
    plan = preview_schedule_runs(
        [affected, healthy],
        last_completed_by_task={},
        window_start=_ts(10),
        window_end=_ts(10),
        source_health={
            "src-down": SourceHealthDTO(
                environment="simulated",
                source_key="src-down",
                health_state="outage",
                last_error="timeout",
                stale_analytics_marked=True,
            ),
            "src-up": SourceHealthDTO(
                environment="simulated",
                source_key="src-up",
                health_state="healthy",
                stale_analytics_marked=False,
            ),
        },
        now=_ts(10),
        data_known_at_by_source={},
        input_fingerprints={},
        prior_fingerprints={},
        prior_approval_hashes={},
    )
    by_task = {r.task_key: r for r in plan}
    assert by_task["analytics-bad"].status == "blocked_outage"
    assert by_task["analytics-bad"].stale_analytics is True
    assert by_task["analytics-ok"].status == "pending"
    assert by_task["analytics-ok"].stale_analytics is False

    # Multi-slot outage precedence: skip reports blocked_outage; reassess_fresh keeps awaiting_reassessment.
    skip_outage = _policy(
        task_key="skip-down",
        task_kind="recovery_check",
        missed_run_policy="skip",
        source_key="src-down",
    )
    reassess_outage = _policy(
        task_key="reassess-down",
        task_kind="order_execution",
        missed_run_policy="reassess_fresh",
        priority="critical",
        source_key="src-down",
    )
    outage_plan = preview_schedule_runs(
        [skip_outage, reassess_outage],
        last_completed_by_task={},
        window_start=_ts(10),
        window_end=_ts(12),
        source_health={
            "src-down": SourceHealthDTO(
                environment="simulated",
                source_key="src-down",
                health_state="outage",
                last_error="timeout",
                stale_analytics_marked=True,
            ),
        },
        now=_ts(12),
        data_known_at_by_source={},
        input_fingerprints={},
        prior_fingerprints={},
        prior_approval_hashes={"reassess-down": "a" * 64},
    )
    outage_by_task = {r.task_key: r for r in outage_plan}
    assert outage_by_task["skip-down"].status == "blocked_outage"
    assert outage_by_task["skip-down"].stale_analytics is True
    assert outage_by_task["reassess-down"].status == "awaiting_reassessment"
    assert outage_by_task["reassess-down"].stale_analytics is True
    assert outage_by_task["reassess-down"].stale_approval_rejected is True


def test_freshness_sla_forces_reassessment_for_stale_order_data() -> None:
    order = _policy(
        task_key="order-stale-data",
        task_kind="order_execution",
        missed_run_policy="reassess_fresh",
        source_key="src-mkt",
        decision_type="rebalance_order",
        max_staleness_seconds=60,
    )
    plan = preview_schedule_runs(
        [order],
        last_completed_by_task={},
        window_start=_ts(10),
        window_end=_ts(10),
        source_health={},
        now=_ts(10, 5),
        data_known_at_by_source={"src-mkt": _ts(10, 0)},
        input_fingerprints={},
        prior_fingerprints={},
        prior_approval_hashes={"order-stale-data": "c" * 64},
    )
    assert len(plan) == 1
    assert plan[0].status == "awaiting_reassessment"
    assert plan[0].stale_analytics is True
    assert plan[0].approval_hash is None
    assert plan[0].stale_approval_rejected is True


# ---------------------------------------------------------------------------
# Priority-aware rate limits & reserved critical capacity (Q121, Q372)
# ---------------------------------------------------------------------------


def test_reserved_critical_capacity_and_rate_limits() -> None:
    budget = CapacityBudgetDTO(max_concurrent_total=3, reserved_critical_slots=1)
    research_a = _policy(
        task_key="res-a",
        task_kind="research",
        priority="research",
        rate_limit_bucket="b1",
        rate_limit_per_window=1,
        rate_limit_window_seconds=60,
    )
    normal_b = _policy(
        task_key="norm-b",
        task_kind="data_backfill",
        priority="normal",
        rate_limit_bucket="b1",
        rate_limit_per_window=1,
        rate_limit_window_seconds=60,
    )
    crit_c = _policy(
        task_key="crit-c",
        task_kind="order_execution",
        priority="critical",
        rate_limit_bucket="b1",
        rate_limit_per_window=2,
        rate_limit_window_seconds=60,
    )

    plan = preview_schedule_runs(
        [research_a, normal_b, crit_c],
        last_completed_by_task={},
        window_start=_ts(10),
        window_end=_ts(10),
        source_health={},
        now=_ts(10),
        data_known_at_by_source={"src-mkt": _ts(10)},
        input_fingerprints={},
        prior_fingerprints={},
        prior_approval_hashes={},
    )
    policies_by_key = {p.task_key: p for p in (research_a, normal_b, crit_c)}

    # 2 non-critical already running -> non-critical slots exhausted, critical slot still open.
    decisions = allocate_dispatch_batch(
        plan,
        policies_by_key=policies_by_key,
        budget=budget,
        running_critical=0,
        running_non_critical=2,
        bucket_window_counts={"b1": 0},
    )
    by_task = {d.task_key: d for d in decisions}
    assert by_task["crit-c"].decision == "dispatch"
    assert by_task["norm-b"].decision == "defer_capacity"
    assert by_task["res-a"].decision == "defer_capacity"

    # With open capacity, crit-c consumes 1 slot in b1 and norm-b/res-a hit rate limit.
    rl_decisions = allocate_dispatch_batch(
        plan,
        policies_by_key=policies_by_key,
        budget=CapacityBudgetDTO(max_concurrent_total=5, reserved_critical_slots=1),
        running_critical=0,
        running_non_critical=0,
        bucket_window_counts={"b1": 0},
    )
    rl_by_task = {d.task_key: d for d in rl_decisions}
    assert rl_by_task["crit-c"].decision == "dispatch"
    assert rl_by_task["norm-b"].decision == "defer_rate_limit"
    assert rl_by_task["res-a"].decision == "defer_rate_limit"

    # Missing policy must fail closed rather than bypass rate limiting.
    with pytest.raises(SchedulerError, match="missing policy"):
        allocate_dispatch_batch(
            plan,
            policies_by_key={"crit-c": crit_c},
            budget=budget,
            running_critical=0,
            running_non_critical=0,
            bucket_window_counts={},
        )


def test_approval_transition_guard_fails_closed_on_missing_or_stale_approval() -> None:
    fresh = "a" * 64
    stale = "b" * 64

    # All bypass combinations fail closed for awaiting_reassessment -> running.
    assert (
        validate_approval_for_transition(
            current_status="awaiting_reassessment",
            missed_run_policy="reassess_fresh",
            target_status="running",
            approval_hash=None,
            expected_fresh_approval_hash=None,
        )
        == "fresh_approval_required"
    )
    assert (
        validate_approval_for_transition(
            current_status="awaiting_reassessment",
            missed_run_policy="reassess_fresh",
            target_status="running",
            approval_hash=None,
            expected_fresh_approval_hash=fresh,
        )
        == "fresh_approval_required"
    )
    assert (
        validate_approval_for_transition(
            current_status="awaiting_reassessment",
            missed_run_policy="reassess_fresh",
            target_status="running",
            approval_hash=stale,
            expected_fresh_approval_hash=None,
        )
        == "fresh_approval_required"
    )
    assert (
        validate_approval_for_transition(
            current_status="awaiting_reassessment",
            missed_run_policy="reassess_fresh",
            target_status="running",
            approval_hash=stale,
            expected_fresh_approval_hash=fresh,
        )
        == "stale_approval_mismatch"
    )
    # Matching fresh approval succeeds.
    assert (
        validate_approval_for_transition(
            current_status="awaiting_reassessment",
            missed_run_policy="reassess_fresh",
            target_status="running",
            approval_hash=fresh,
            expected_fresh_approval_hash=fresh,
        )
        is None
    )
    # Unverified approval_hash on non-reassess run is also rejected.
    assert (
        validate_approval_for_transition(
            current_status="pending",
            missed_run_policy="backfill_all",
            target_status="running",
            approval_hash=stale,
            expected_fresh_approval_hash=None,
        )
        == "unverified_approval_hash"
    )


def test_dto_rejects_inverted_window_invalid_digests_and_nonpositive_rate_limits() -> (
    None
):
    with pytest.raises(ValidationError, match="window_end"):
        ScheduleCycleInputDTO(
            environment="simulated",
            window_start=_ts(12),
            window_end=_ts(10),
            processing_time=_ts(12),
            reference_time=_ts(12),
            cycle_id="bad-window",
        )

    with pytest.raises(ValidationError, match="64-character hex"):
        ScheduleCycleInputDTO(
            environment="simulated",
            window_start=_ts(10),
            window_end=_ts(11),
            processing_time=_ts(11),
            reference_time=_ts(11),
            cycle_id="bad-fp",
            input_fingerprints={"task-a": "not-a-sha256"},
        )

    with pytest.raises(ValidationError, match="64-character hex"):
        ScheduleCycleInputDTO(
            environment="simulated",
            window_start=_ts(10),
            window_end=_ts(11),
            processing_time=_ts(11),
            reference_time=_ts(11),
            cycle_id="bad-appr",
            prior_approval_hashes={"task-a": "xyz"},
        )

    with pytest.raises(ValidationError, match="must all be set together"):
        _policy(rate_limit_bucket=None, rate_limit_per_window=5)

    with pytest.raises(ValidationError, match="must all be set together"):
        _policy(rate_limit_bucket=None, rate_limit_window_seconds=60)

    with pytest.raises(ValidationError, match="rate_limit_per_window"):
        _policy(
            rate_limit_bucket="b1",
            rate_limit_per_window=0,
            rate_limit_window_seconds=60,
        )

    with pytest.raises(ValidationError, match="rate_limit_window_seconds"):
        _policy(
            rate_limit_bucket="b1",
            rate_limit_per_window=5,
            rate_limit_window_seconds=0,
        )


# ---------------------------------------------------------------------------
# Property-based invariants (Hypothesis)
# ---------------------------------------------------------------------------


@given(n_slots=st.integers(min_value=1, max_value=12))
@settings(max_examples=40)
def test_property_coalesce_never_loses_slots_and_reassess_drops_approval(
    n_slots: int,
) -> None:
    start = datetime(2026, 2, 1, 0, 0, tzinfo=UTC)
    end = start + timedelta(hours=n_slots - 1)
    start_s = start.isoformat().replace("+00:00", "Z")
    end_s = end.isoformat().replace("+00:00", "Z")

    research = _policy(
        task_key="prop-res",
        task_kind="research",
        missed_run_policy="coalesce_latest",
        interval_seconds=3600,
    )
    order = _policy(
        task_key="prop-ord",
        task_kind="order_execution",
        missed_run_policy="reassess_fresh",
        priority="critical",
        interval_seconds=3600,
    )

    plan = preview_schedule_runs(
        [research, order],
        last_completed_by_task={},
        window_start=start_s,
        window_end=end_s,
        source_health={},
        now=end_s,
        data_known_at_by_source={},
        input_fingerprints={},
        prior_fingerprints={},
        prior_approval_hashes={"prop-ord": "f" * 64},
    )

    res_runs = [r for r in plan if r.task_key == "prop-res"]
    assert len(res_runs) == 1
    assert len(res_runs[0].coalesced_slots) == n_slots - 1
    assert res_runs[0].scheduled_for == end_s

    ord_runs = [r for r in plan if r.task_key == "prop-ord"]
    assert len(ord_runs) == 1
    assert ord_runs[0].approval_hash is None
    if n_slots > 1:
        assert ord_runs[0].status == "awaiting_reassessment"
        assert ord_runs[0].stale_approval_rejected is True


# ---------------------------------------------------------------------------
# PostgreSQL integration tests (M04b, migration 0005)
# ---------------------------------------------------------------------------


def _run_alembic_upgrade(db_url: str) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "backend")
    env["MAXFOLIO_DATABASE_URL"] = db_url
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(REPO_ROOT / "alembic.ini"),
            "upgrade",
            "head",
        ],
        cwd=str(REPO_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(f"alembic upgrade failed: {result.stderr}")


@pytest.fixture
def pg_engine() -> Iterator[Engine]:
    if os.getenv("MAXFOLIO_INTEGRATION") != "1":
        pytest.skip("MAXFOLIO_INTEGRATION=1 required for PostgreSQL scheduler tests")
    base_url = os.getenv("MAXFOLIO_DATABASE_URL")
    if not base_url:
        pytest.skip("MAXFOLIO_DATABASE_URL required for PostgreSQL scheduler tests")

    url = make_url(base_url)
    admin_url = url.set(database="postgres")
    db_name = f"maxfolio_sched_{uuid.uuid4().hex[:12]}"
    admin_engine = create_engine(admin_url, isolation_level="AUTOCOMMIT")
    with admin_engine.connect() as conn:
        conn.execute(text(f'CREATE DATABASE "{db_name}"'))
    test_url = url.set(database=db_name)
    eng = create_engine(test_url.render_as_string(hide_password=False))
    try:
        _run_alembic_upgrade(test_url.render_as_string(hide_password=False))
        yield eng
    finally:
        eng.dispose()
        with admin_engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) FROM pg_stat_activity "
                    "WHERE datname = :db AND pid <> pg_backend_pid()"
                ),
                {"db": db_name},
            )
            conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}"'))
        admin_engine.dispose()


def test_pg_materialize_idempotent_events_immutable_and_drift_blocked(
    pg_engine: Engine,
) -> None:
    with Session(pg_engine) as session:
        pol = _policy(
            task_key="pg-backfill",
            task_kind="data_backfill",
            missed_run_policy="backfill_all",
            max_clock_drift_seconds=5,
        )
        ver1 = upsert_schedule_policy(session, pol, now=_ts(9), event_id="ev-pol-1")
        assert ver1 == 1
        ver2 = upsert_schedule_policy(session, pol, now=_ts(9, 1), event_id="ev-pol-2")
        assert ver2 == 2

        set_source_health(
            session,
            SourceHealthDTO(
                environment="simulated",
                source_key="src-mkt",
                health_state="healthy",
                stale_analytics_marked=False,
            ),
            now=_ts(9, 5),
            event_id="ev-health-1",
        )
        session.commit()

        # Preview must be read-only.
        preview = get_schedule_preview(
            session,
            environment="simulated",
            window_start=_ts(10),
            window_end=_ts(11),
            now=_ts(11),
        )
        assert len(preview) == 2
        assert session.scalars(select(ScheduledRun)).all() == []

        # Materialize twice -> idempotent (no duplicate runs).
        cycle = ScheduleCycleInputDTO(
            environment="simulated",
            window_start=_ts(10),
            window_end=_ts(11),
            processing_time=_ts(11),
            reference_time=_ts(11, 0, 2),
            max_clock_drift_seconds=5,
            cycle_id="cycle-1",
        )
        out1 = materialize_schedule_cycle(session, cycle)
        session.commit()
        assert len(out1.materialized_run_ids) == 2

        out2 = materialize_schedule_cycle(session, cycle)
        session.commit()
        assert out2.materialized_run_ids == out1.materialized_run_ids
        assert len(session.scalars(select(ScheduledRun)).all()) == 2

        # Clock drift beyond threshold blocks and writes audit row.
        bad_cycle = ScheduleCycleInputDTO(
            environment="simulated",
            window_start=_ts(12),
            window_end=_ts(12),
            processing_time=_ts(12, 0, 30),
            reference_time=_ts(12, 0, 0),
            max_clock_drift_seconds=5,
            cycle_id="cycle-drift",
        )
        with pytest.raises(ClockDriftError):
            materialize_schedule_cycle(session, bad_cycle)
        session.commit()

        drift_events = session.scalars(
            select(ScheduleEvent).where(
                ScheduleEvent.event_type == "clock_drift_blocked"
            )
        ).all()
        assert len(drift_events) == 1

        # Append-only trigger rejects UPDATE and DELETE on schedule_events.
        first_event = session.scalars(select(ScheduleEvent)).first()
        assert first_event is not None
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(
                text(
                    "UPDATE schedule_events SET event_type = 'run_failed' "
                    "WHERE event_id = :eid"
                ),
                {"eid": first_event.event_id},
            )
        session.rollback()

        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(
                text("DELETE FROM schedule_events WHERE event_id = :eid"),
                {"eid": first_event.event_id},
            )
        session.rollback()

        # Verify transition guard rejects stale approval and invalid transitions.
        run_id = out1.materialized_run_ids[0]
        with pytest.raises(StaleApprovalError):
            transition_scheduled_run(
                session,
                RunTransitionInputDTO(
                    environment="simulated",
                    run_id=run_id,
                    target_status="running",
                    now=_ts(11, 1),
                    event_id="ev-stale-appr",
                    approval_hash="d" * 64,
                    expected_fresh_approval_hash="e" * 64,
                ),
            )
        session.rollback()

        with pytest.raises(InvalidRunTransitionError):
            transition_scheduled_run(
                session,
                RunTransitionInputDTO(
                    environment="simulated",
                    run_id=run_id,
                    target_status="completed",
                    now=_ts(11, 2),
                    event_id="ev-bad-trans",
                ),
            )
        session.rollback()

        fresh_hash = "e" * 64
        started = transition_scheduled_run(
            session,
            RunTransitionInputDTO(
                environment="simulated",
                run_id=run_id,
                target_status="running",
                now=_ts(11, 3),
                event_id="ev-run-start",
                approval_hash=fresh_hash,
                expected_fresh_approval_hash=fresh_hash,
            ),
        )
        assert started.status == "running"
        assert started.approval_hash == fresh_hash

        completed = transition_scheduled_run(
            session,
            RunTransitionInputDTO(
                environment="simulated",
                run_id=run_id,
                target_status="completed",
                now=_ts(11, 4),
                event_id="ev-run-complete",
            ),
        )
        assert completed.status == "completed"
        assert completed.approval_hash == fresh_hash
        session.commit()

        # Environment isolation: live sees zero simulated policies/runs.
        assert (
            session.scalars(
                select(SchedulePolicy).where(SchedulePolicy.environment == "live")
            ).all()
            == []
        )
        assert (
            session.scalars(
                select(SourceHealthState).where(SourceHealthState.environment == "live")
            ).all()
            == []
        )


# ---------------------------------------------------------------------------
# Direct unit tests for Temporal activity wrappers (Robin suggestion)
# ---------------------------------------------------------------------------


def test_activity_wrappers_commit_audit_events_and_map_non_retryable_errors(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio import activities as acts
    from maxfolio.scheduler import (
        CLOCK_DRIFT_ERROR_TYPE,
        STALE_APPROVAL_ERROR_TYPE,
        ScheduleCycleOutcomeDTO,
    )
    from temporalio.exceptions import ApplicationError

    commits: list[str] = []

    class _FakeSession:
        def __init__(self, _engine: object) -> None:
            pass

        def __enter__(self) -> _FakeSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def commit(self) -> None:
            commits.append("commit")

    monkeypatch.setattr(acts, "Session", _FakeSession)
    monkeypatch.setattr(acts, "engine", lambda: object())

    cycle = ScheduleCycleInputDTO(
        environment="simulated",
        window_start=_ts(10),
        window_end=_ts(11),
        processing_time=_ts(11),
        reference_time=_ts(11),
        cycle_id="act-cycle-1",
    )
    expected_out = ScheduleCycleOutcomeDTO(
        environment="simulated",
        cycle_id="act-cycle-1",
        materialized_run_ids=("srun-1",),
        backfill_count=1,
        coalesced_count=0,
        reassessment_count=0,
        skipped_unchanged_count=0,
        skipped_missed_count=0,
        blocked_outage_count=0,
    )

    def _ok_materialize(
        _session: object, _payload: ScheduleCycleInputDTO
    ) -> ScheduleCycleOutcomeDTO:
        return expected_out

    monkeypatch.setattr(acts, "materialize_schedule_cycle", _ok_materialize)
    assert acts.materialize_scheduled_work(cycle) == expected_out
    assert commits == ["commit"]

    commits.clear()

    def _drift_materialize(
        _session: object, _payload: ScheduleCycleInputDTO
    ) -> ScheduleCycleOutcomeDTO:
        raise ClockDriftError("clock drifted")

    monkeypatch.setattr(acts, "materialize_schedule_cycle", _drift_materialize)
    with pytest.raises(ApplicationError) as exc_info:
        acts.materialize_scheduled_work(cycle)
    assert exc_info.value.type == CLOCK_DRIFT_ERROR_TYPE
    assert exc_info.value.non_retryable is True
    assert commits == ["commit"]

    commits.clear()
    trans = RunTransitionInputDTO(
        environment="simulated",
        run_id="srun-1",
        target_status="running",
        now=_ts(11, 1),
        event_id="ev-act-stale",
    )

    def _stale_transition(_session: object, _payload: RunTransitionInputDTO) -> object:
        raise StaleApprovalError("stale approval")

    monkeypatch.setattr(acts, "transition_scheduled_run", _stale_transition)
    with pytest.raises(ApplicationError) as trans_exc:
        acts.transition_scheduled_run_activity(trans)
    assert trans_exc.value.type == STALE_APPROVAL_ERROR_TYPE
    assert trans_exc.value.non_retryable is True
    assert commits == ["commit"]

    # Failing best-effort audit commit must roll back and never mask ClockDriftError.
    rollbacks: list[str] = []

    class _FailingCommitSession:
        def __init__(self, _engine: object) -> None:
            pass

        def __enter__(self) -> _FailingCommitSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def commit(self) -> None:
            raise RuntimeError("audit commit db blip")

        def rollback(self) -> None:
            rollbacks.append("rollback")

    monkeypatch.setattr(acts, "Session", _FailingCommitSession)
    with pytest.raises(ApplicationError) as mask_exc:
        acts.materialize_scheduled_work(cycle)
    assert mask_exc.value.type == CLOCK_DRIFT_ERROR_TYPE
    assert mask_exc.value.non_retryable is True
    assert rollbacks == ["rollback"]
