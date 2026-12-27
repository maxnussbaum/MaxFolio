"""Unit, property, and boundary tests for degraded-service handling (M04c, Q378-Q385, Q439)."""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from hypothesis import given
from hypothesis import strategies as st
from maxfolio.degradation import (
    CHECKPOINT_CONFLICT_ERROR_TYPE,
    DISK_HEADROOM_ERROR_TYPE,
    MEMORY_PRESSURE_ERROR_TYPE,
    STORAGE_UNAVAILABLE_ERROR_TYPE,
    CapabilitySpecDTO,
    CheckpointConflictError,
    DiskHeadroomExhaustedError,
    MemoryPressureError,
    OperationKind,
    ResourceSnapshotDTO,
    ResourceThresholdsDTO,
    StorageUnavailableError,
    build_layered_health,
    classify_failure,
    evaluate_resource_pressure,
    get_retry_policy_spec,
    sanitize_failure_reason,
    to_temporal_retry_policy,
)
from maxfolio.scheduler import ClockDriftError
from sqlalchemy.engine import Engine
from sqlalchemy.exc import OperationalError
from sqlalchemy.orm import Session

# ---------------------------------------------------------------------------
# Q378: Bounded retry policies by operation kind
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "kind",
    [
        "read_only",
        "idempotent_write",
        "checkpoint",
        "side_effect",
        "reconciliation",
        "research",
    ],
)
def test_retry_policy_is_always_bounded(kind: OperationKind) -> None:
    spec = get_retry_policy_spec(kind)
    assert 1 <= spec.maximum_attempts <= 10
    assert spec.initial_interval_seconds >= 1
    assert spec.maximum_interval_seconds >= spec.initial_interval_seconds
    assert spec.backoff_coefficient >= 1.0
    assert STORAGE_UNAVAILABLE_ERROR_TYPE in spec.non_retryable_error_types
    assert DISK_HEADROOM_ERROR_TYPE in spec.non_retryable_error_types

    tp = to_temporal_retry_policy(kind)
    assert tp.maximum_attempts == spec.maximum_attempts
    assert tp.non_retryable_error_types is not None
    assert STORAGE_UNAVAILABLE_ERROR_TYPE in tp.non_retryable_error_types


def test_side_effect_never_blindly_retries() -> None:
    spec = get_retry_policy_spec("side_effect")
    assert spec.maximum_attempts == 1


def test_read_only_allows_more_retries_than_idempotent_write() -> None:
    ro = get_retry_policy_spec("read_only")
    iw = get_retry_policy_spec("idempotent_write")
    assert ro.maximum_attempts >= iw.maximum_attempts


# ---------------------------------------------------------------------------
# Q379: Deterministic failure classification & sanitization
# ---------------------------------------------------------------------------


def test_classify_failure_maps_domain_errors() -> None:
    assert (
        classify_failure(
            StorageUnavailableError("db down"),
            operation_kind="idempotent_write",
        )
        == "persistence_loss"
    )
    assert (
        classify_failure(
            DiskHeadroomExhaustedError("disk full"),
            operation_kind="checkpoint",
        )
        == "resource_pressure"
    )
    assert (
        classify_failure(
            MemoryPressureError("oom risk"),
            operation_kind="research",
        )
        == "resource_pressure"
    )
    assert (
        classify_failure(
            ClockDriftError("skew > 30s"),
            operation_kind="reconciliation",
        )
        == "clock_drift"
    )
    assert (
        classify_failure(
            CheckpointConflictError("regression"),
            operation_kind="checkpoint",
        )
        == "policy_blocked"
    )
    assert (
        classify_failure(
            OperationalError("SELECT 1", {}, Exception("connection refused")),
            operation_kind="idempotent_write",
        )
        == "persistence_loss"
    )


def test_classify_failure_side_effect_unknown_and_exhausted() -> None:
    assert (
        classify_failure(
            TimeoutError("broker timeout"),
            operation_kind="side_effect",
        )
        == "unknown_effect"
    )
    assert (
        classify_failure(
            TimeoutError("read timeout"),
            operation_kind="read_only",
            attempts_exhausted=True,
        )
        == "transient_exhausted"
    )
    assert (
        classify_failure(
            RuntimeError("unexpected"),
            operation_kind="research",
            attempts_exhausted=False,
        )
        == "manual_intervention"
    )


def test_sanitize_failure_reason_strips_controls_and_bounds_length() -> None:
    raw = "line1\nline2\r\t\x00" + ("x" * 400)
    cleaned = sanitize_failure_reason(raw)
    assert "\n" not in cleaned
    assert "\r" not in cleaned
    assert "\x00" not in cleaned
    assert len(cleaned) == 256
    assert sanitize_failure_reason("   ") == "unspecified_failure"


def test_error_type_constants_match_exception_names() -> None:
    from maxfolio.scheduler import CLOCK_DRIFT_ERROR_TYPE

    assert CHECKPOINT_CONFLICT_ERROR_TYPE == "CheckpointConflictError"
    assert MEMORY_PRESSURE_ERROR_TYPE == "MemoryPressureError"
    assert (
        CLOCK_DRIFT_ERROR_TYPE
        in get_retry_policy_spec("read_only").non_retryable_error_types
    )


def test_system_resource_probe_fails_closed_without_session_or_disk() -> None:
    from maxfolio.degradation import SystemResourceProbe

    snap = SystemResourceProbe(
        disk_path="/nonexistent/maxfolio/path", session=None
    ).snapshot()
    assert snap.persistence_writable is False
    assert snap.disk_free_bytes == 0
    decision = evaluate_resource_pressure(snap, ResourceThresholdsDTO())
    assert decision.allow_effects is False
    assert decision.allow_writes is False
    assert decision.persistence_state == "unavailable"
    assert decision.disk_state == "unavailable"


# ---------------------------------------------------------------------------
# Q381, Q382, Q383, Q385: Resource pressure, storage loss, clock drift
# ---------------------------------------------------------------------------


def _healthy_snapshot(
    *,
    disk_free_bytes: int = 20 * 1024**3,
    disk_total_bytes: int = 100 * 1024**3,
    memory_used_ratio: float = 0.45,
    persistence_writable: bool = True,
    processing_time: str = "2026-12-27T20:00:00Z",
    reference_time: str = "2026-12-27T20:00:01Z",
) -> ResourceSnapshotDTO:
    return ResourceSnapshotDTO(
        disk_free_bytes=disk_free_bytes,
        disk_total_bytes=disk_total_bytes,
        memory_used_ratio=memory_used_ratio,
        persistence_writable=persistence_writable,
        clock_processing_time=processing_time,
        clock_reference_time=reference_time,
        captured_at=processing_time,
    )


def test_healthy_snapshot_allows_all() -> None:
    decision = evaluate_resource_pressure(_healthy_snapshot(), ResourceThresholdsDTO())
    assert decision.allow_effects is True
    assert decision.allow_writes is True
    assert decision.pause_research is False
    assert decision.persistence_state == "healthy"
    assert decision.disk_state == "healthy"
    assert decision.memory_state == "healthy"
    assert decision.clock_state == "healthy"
    assert decision.reason_codes == ()


def test_storage_loss_blocks_effects_and_writes() -> None:
    decision = evaluate_resource_pressure(
        _healthy_snapshot(persistence_writable=False),
        ResourceThresholdsDTO(),
    )
    assert decision.allow_effects is False
    assert decision.allow_writes is False
    assert decision.persistence_state == "unavailable"
    assert "persistence_unwritable" in decision.reason_codes


def test_disk_headroom_exhaustion_blocks_writes_and_effects() -> None:
    thresholds = ResourceThresholdsDTO(
        min_disk_free_bytes=5 * 1024**3,
        min_disk_free_ratio=0.10,
    )
    low_bytes = evaluate_resource_pressure(
        _healthy_snapshot(disk_free_bytes=4 * 1024**3, disk_total_bytes=100 * 1024**3),
        thresholds,
    )
    assert low_bytes.allow_writes is False
    assert low_bytes.allow_effects is False
    assert low_bytes.disk_state == "unavailable"
    assert "disk_headroom_low" in low_bytes.reason_codes

    low_ratio = evaluate_resource_pressure(
        _healthy_snapshot(disk_free_bytes=8 * 1024**3, disk_total_bytes=100 * 1024**3),
        thresholds,
    )
    assert low_ratio.allow_writes is False
    assert low_ratio.disk_state == "unavailable"


def test_memory_pressure_pauses_research_without_blocking_core() -> None:
    thresholds = ResourceThresholdsDTO(max_memory_used_ratio=0.85)
    decision = evaluate_resource_pressure(
        _healthy_snapshot(memory_used_ratio=0.92),
        thresholds,
    )
    assert decision.pause_research is True
    assert decision.memory_state == "paused"
    assert decision.allow_writes is True
    assert decision.allow_effects is True
    assert "memory_pressure" in decision.reason_codes


def test_clock_drift_reuses_scheduler_guard_and_blocks_effects() -> None:
    thresholds = ResourceThresholdsDTO(max_clock_drift_seconds=5)
    decision = evaluate_resource_pressure(
        _healthy_snapshot(
            processing_time="2026-12-27T20:00:00Z",
            reference_time="2026-12-27T20:01:00Z",
        ),
        thresholds,
    )
    assert decision.allow_effects is False
    assert decision.clock_state == "unavailable"
    assert "clock_drift_exceeded" in decision.reason_codes


@given(
    disk_free=st.integers(min_value=0, max_value=100 * 1024**3),
    delta=st.integers(min_value=0, max_value=10 * 1024**3),
    mem_used=st.floats(min_value=0.0, max_value=1.0, allow_nan=False),
)
def test_resource_decision_monotonicity(
    disk_free: int,
    delta: int,
    mem_used: float,
) -> None:
    """Lower disk headroom never flips blocked->allowed; higher memory never unpauses."""
    thresholds = ResourceThresholdsDTO(
        min_disk_free_bytes=10 * 1024**3,
        min_disk_free_ratio=0.10,
        max_memory_used_ratio=0.85,
    )
    total = 100 * 1024**3
    high_mem = min(1.0, mem_used + 0.05)

    better = evaluate_resource_pressure(
        _healthy_snapshot(
            disk_free_bytes=min(total, disk_free + delta),
            disk_total_bytes=total,
            memory_used_ratio=mem_used,
        ),
        thresholds,
    )
    worse = evaluate_resource_pressure(
        _healthy_snapshot(
            disk_free_bytes=disk_free,
            disk_total_bytes=total,
            memory_used_ratio=high_mem,
        ),
        thresholds,
    )
    if not better.allow_writes:
        assert not worse.allow_writes
    if better.pause_research:
        assert worse.pause_research


# ---------------------------------------------------------------------------
# Q380, Q439: Layered health and optional integrations
# ---------------------------------------------------------------------------


def test_optional_integration_outage_does_not_fail_core_readiness() -> None:
    now = (
        datetime(2026, 12, 27, 20, 0, 0, tzinfo=UTC).isoformat().replace("+00:00", "Z")
    )
    decision = evaluate_resource_pressure(_healthy_snapshot(), ResourceThresholdsDTO())
    health = build_layered_health(
        environment="simulated",
        resource_decision=decision,
        checked_at=now,
        extra_capabilities=(
            CapabilitySpecDTO(
                capability_key="posthog_telemetry",
                state="unavailable",
                optional=True,
                reason_code="optional_offline",
            ),
            CapabilitySpecDTO(
                capability_key="optional_market_feed",
                state="degraded",
                optional=True,
                reason_code="rate_limited",
            ),
        ),
    )
    assert health.liveness is True
    assert health.core_readiness is True
    assert health.execution_readiness is False
    assert health.execution_mode == "disabled"
    assert "posthog_telemetry" in health.degraded_capabilities
    assert "optional_market_feed" in health.degraded_capabilities


def test_persistence_loss_fails_core_and_execution_readiness() -> None:
    now = (
        datetime(2026, 12, 27, 20, 0, 0, tzinfo=UTC).isoformat().replace("+00:00", "Z")
    )
    decision = evaluate_resource_pressure(
        _healthy_snapshot(persistence_writable=False),
        ResourceThresholdsDTO(),
    )
    health = build_layered_health(
        environment="simulated",
        resource_decision=decision,
        checked_at=now,
    )
    assert health.liveness is True
    assert health.core_readiness is False
    assert health.execution_readiness is False
    assert "database" in health.degraded_capabilities
    assert "persistence_unwritable" in health.reason_codes


# ---------------------------------------------------------------------------
# Persistence helpers (checkpoints, unresolved failures, capability health)
# ---------------------------------------------------------------------------


def _sqlite_session() -> tuple[Engine, Session]:
    from maxfolio.db import Base
    from sqlalchemy import create_engine

    eng = create_engine("sqlite:///:memory:")
    names = (
        "workflow_checkpoints",
        "unresolved_failures",
        "capability_health_states",
        "degradation_events",
    )
    Base.metadata.create_all(eng, tables=[Base.metadata.tables[n] for n in names])
    return eng, Session(eng)


def test_checkpoint_save_monotonic_and_conflict() -> None:
    from maxfolio.degradation import (
        CheckpointWriteInputDTO,
        load_latest_checkpoint,
        save_checkpoint,
    )

    eng, session = _sqlite_session()
    try:
        assert (
            load_latest_checkpoint(session, environment="simulated", workflow_id="wf-1")
            is None
        )
        cp1 = save_checkpoint(
            session,
            CheckpointWriteInputDTO(
                environment="simulated",
                workflow_id="wf-1",
                step_index=2,
                cursor_key="step-2",
                completed_steps=("step-1", "step-2"),
                drain_requested=False,
                status="paused",
                fencing_token=2,
                now="2026-12-27T20:00:00Z",
            ),
        )
        session.commit()
        assert cp1.step_index == 2
        assert cp1.completed_steps == ("step-1", "step-2")

        # Repeated pause at same step_index with newer timestamp must not collide
        cp1_again = save_checkpoint(
            session,
            CheckpointWriteInputDTO(
                environment="simulated",
                workflow_id="wf-1",
                step_index=2,
                cursor_key="step-2",
                completed_steps=("step-1", "step-2"),
                drain_requested=False,
                status="paused",
                fencing_token=2,
                now="2026-12-27T20:00:02Z",
            ),
        )
        session.commit()
        assert cp1_again.step_index == 2

        # Reject step_index regression
        with pytest.raises(CheckpointConflictError):
            save_checkpoint(
                session,
                CheckpointWriteInputDTO(
                    environment="simulated",
                    workflow_id="wf-1",
                    step_index=1,
                    cursor_key="step-1",
                    completed_steps=("step-1",),
                    drain_requested=False,
                    status="running",
                    fencing_token=2,
                    now="2026-12-27T20:00:05Z",
                ),
            )

        # Reject stale fencing_token regression
        with pytest.raises(CheckpointConflictError):
            save_checkpoint(
                session,
                CheckpointWriteInputDTO(
                    environment="simulated",
                    workflow_id="wf-1",
                    step_index=2,
                    cursor_key="step-2",
                    completed_steps=("step-1", "step-2"),
                    drain_requested=False,
                    status="running",
                    fencing_token=1,
                    now="2026-12-27T20:00:06Z",
                ),
            )
    finally:
        session.close()
        eng.dispose()


def test_unresolved_failure_record_list_and_resolve() -> None:
    from maxfolio.degradation import (
        FailureClassificationError,
        UnresolvedFailureInputDTO,
        list_unresolved_failures,
        record_unresolved_failure,
        resolve_failure,
    )

    eng, session = _sqlite_session()
    try:
        f1 = record_unresolved_failure(
            session,
            UnresolvedFailureInputDTO(
                environment="simulated",
                failure_id="fail-1",
                workflow_id="wf-1",
                operation_kind="side_effect",
                classification="persistence_loss",
                retry_attempts=0,
                sanitized_reason="db\nerror\x00",
                now="2026-12-27T20:00:00Z",
            ),
        )
        session.commit()
        assert f1.sanitized_reason == "db error"
        assert f1.resolved is False

        # Exact idempotent replay returns existing record
        f1_dup = record_unresolved_failure(
            session,
            UnresolvedFailureInputDTO(
                environment="simulated",
                failure_id="fail-1",
                workflow_id="wf-1",
                operation_kind="side_effect",
                classification="persistence_loss",
                retry_attempts=0,
                sanitized_reason="db error",
                now="2026-12-27T20:00:01Z",
            ),
        )
        assert f1_dup.retry_attempts == 0

        # Conflicting replay raises FailureClassificationError
        with pytest.raises(FailureClassificationError):
            record_unresolved_failure(
                session,
                UnresolvedFailureInputDTO(
                    environment="simulated",
                    failure_id="fail-1",
                    workflow_id="wf-1",
                    operation_kind="side_effect",
                    classification="persistence_loss",
                    retry_attempts=2,
                    sanitized_reason="different",
                    now="2026-12-27T20:00:02Z",
                ),
            )

        open_list = list_unresolved_failures(session, environment="simulated")
        assert len(open_list) == 1

        resolved = resolve_failure(
            session,
            environment="simulated",
            failure_id="fail-1",
            note="restored persistence",
            now="2026-12-27T20:01:00Z",
        )
        session.commit()
        assert resolved.resolved is True

        # Idempotent same-note resolve succeeds; different note raises
        resolved_dup = resolve_failure(
            session,
            environment="simulated",
            failure_id="fail-1",
            note="restored persistence",
            now="2026-12-27T20:01:05Z",
        )
        assert resolved_dup.resolved is True
        with pytest.raises(FailureClassificationError):
            resolve_failure(
                session,
                environment="simulated",
                failure_id="fail-1",
                note="different note",
                now="2026-12-27T20:01:06Z",
            )

        assert list_unresolved_failures(session, environment="simulated") == ()
        assert (
            len(
                list_unresolved_failures(
                    session, environment="simulated", include_resolved=True
                )
            )
            == 1
        )
    finally:
        session.close()
        eng.dispose()


def test_layered_health_ignores_stale_persisted_builtin_capabilities() -> None:
    now = (
        datetime(2026, 12, 27, 20, 0, 0, tzinfo=UTC).isoformat().replace("+00:00", "Z")
    )
    decision = evaluate_resource_pressure(_healthy_snapshot(), ResourceThresholdsDTO())
    health = build_layered_health(
        environment="simulated",
        resource_decision=decision,
        checked_at=now,
        extra_capabilities=(
            CapabilitySpecDTO(
                capability_key="database",
                state="unavailable",
                optional=False,
                blocks_execution=True,
                reason_code="persistence_unwritable",
            ),
            CapabilitySpecDTO(
                capability_key="posthog_telemetry",
                state="degraded",
                optional=True,
                reason_code="optional_offline",
            ),
        ),
    )
    db_entries = [c for c in health.capabilities if c.capability_key == "database"]
    assert len(db_entries) == 1
    assert db_entries[0].state == "healthy"
    assert health.core_readiness is True
    assert "database" not in health.degraded_capabilities
    assert "posthog_telemetry" in health.degraded_capabilities


def test_capability_health_api_degrades_gracefully_without_db(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from fastapi.testclient import TestClient
    from maxfolio import api

    monkeypatch.delenv("MAXFOLIO_DATABASE_URL", raising=False)
    api.engine.cache_clear()
    client = TestClient(api.app)

    status_resp = client.get("/api/v1/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["execution"] == "disabled"

    from maxfolio.degradation import LayeredHealthResponseDTO

    health_resp = client.get("/api/v1/health/capabilities?environment=simulated")
    assert health_resp.status_code == 200
    body = LayeredHealthResponseDTO.model_validate(health_resp.json())
    assert body.liveness is True
    assert body.core_readiness is False
    assert body.execution_readiness is False
    assert body.execution_mode == "disabled"
    assert "database" in body.degraded_capabilities

    bad_env = client.get("/api/v1/health/capabilities?environment=invalid")
    assert bad_env.status_code == 422

    failures_resp = client.get("/api/v1/health/failures?environment=simulated")
    assert failures_resp.status_code == 503

    cp_resp = client.get("/api/v1/health/checkpoints/wf-1?environment=simulated")
    assert cp_resp.status_code == 503
