"""Unit, property-based, persistence, and API tests for M04d execution-mode isolation."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from maxfolio.api import app
from maxfolio.db import Base, StrategyExecutionConfigRecord
from maxfolio.degradation import ResourceDecisionDTO
from maxfolio.execution_modes import (
    ALL_ENVIRONMENT_QUEUES,
    DEFAULT_WORKER_POOL_BUDGETS,
    MIN_INTRADAY_INTERVAL_SECONDS,
    EnvironmentModeMismatchError,
    ExecutionModeDispatchInputDTO,
    ExecutionPortDeniedError,
    ExperimentCacheIsolationError,
    ExperimentCacheKeyInputDTO,
    ExperimentCacheLookupDTO,
    ExperimentCacheStoreDTO,
    IntradayScheduleDTO,
    IntradayScheduleRejectedError,
    ModeTransitionDeniedError,
    ModeTransitionRequestDTO,
    StrategyExecutionConfigDTO,
    build_scoped_execution_port,
    check_port_access,
    compute_experiment_cache_key,
    evaluate_mode_admission,
    get_mode_policy,
    list_execution_mode_audit_events,
    list_mode_policies,
    list_strategy_execution_configs,
    lookup_experiment_cache,
    store_experiment_cache,
    transition_strategy_mode,
    upsert_strategy_execution_config,
    validate_intraday_schedule,
)
from maxfolio.sleeves import ExecutionMode
from sqlalchemy import create_engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

VALID_HASH = "a" * 64
PARAMS_HASH = "b" * 64
DSL_HASH = "c" * 64

NON_LIVE_MODES: tuple[ExecutionMode, ...] = (
    "disabled",
    "backtest",
    "replay",
    "research",
    "local_simulation",
    "broker_paper",
    "live_shadow",
)
LIVE_MODES: tuple[ExecutionMode, ...] = (
    "recommendation_only",
    "approval_live",
    "automated_live",
)
ALL_MODES: tuple[ExecutionMode, ...] = NON_LIVE_MODES + LIVE_MODES


def _make_sqlite_session() -> Session:
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    return Session(eng)


def _memory_pressure_decision() -> ResourceDecisionDTO:
    return ResourceDecisionDTO(
        persistence_state="healthy",
        disk_state="healthy",
        memory_state="paused",
        clock_state="healthy",
        allow_writes=True,
        allow_effects=True,
        pause_research=True,
        reason_codes=("memory_pressure",),
    )


def test_all_ten_policies_and_four_tier_queues() -> None:
    policies = list_mode_policies()
    assert len(policies) == 10
    assert set(ALL_ENVIRONMENT_QUEUES.keys()) == {
        "live",
        "shadow",
        "simulated",
        "research",
    }
    for mode in NON_LIVE_MODES:
        p = get_mode_policy(mode)
        assert not p.allows_live_credentials
        assert not p.allows_live_reservations
        assert not p.allows_live_state_mutation

    assert DEFAULT_WORKER_POOL_BUDGETS["live"].priority == 4
    assert not DEFAULT_WORKER_POOL_BUDGETS["live"].pauses_on_memory_pressure
    assert DEFAULT_WORKER_POOL_BUDGETS["research"].pauses_on_memory_pressure
    assert (
        DEFAULT_WORKER_POOL_BUDGETS["live"].priority
        > DEFAULT_WORKER_POOL_BUDGETS["shadow"].priority
        > DEFAULT_WORKER_POOL_BUDGETS["simulated"].priority
        > DEFAULT_WORKER_POOL_BUDGETS["research"].priority
    )


def test_scoped_port_access_and_environment_alignment() -> None:
    port = build_scoped_execution_port(
        mode="local_simulation",
        environment="simulated",
        requested_port="simulated_broker",
    )
    assert port.port_kind == "simulated_broker"
    assert port.environment == "simulated"

    with pytest.raises(ExecutionPortDeniedError):
        check_port_access("research", "simulated_broker")
    with pytest.raises(ExecutionPortDeniedError):
        check_port_access("live_shadow", "approval_live")
    with pytest.raises(EnvironmentModeMismatchError):
        build_scoped_execution_port(
            mode="research",
            environment="live",
            requested_port="none",
        )


def test_intraday_schedule_non_hft_floor() -> None:
    valid = IntradayScheduleDTO(
        enabled=True,
        min_interval_seconds=MIN_INTRADAY_INTERVAL_SECONDS,
        max_runs_per_day=12,
    )
    assert validate_intraday_schedule(valid, "local_simulation") is True
    assert validate_intraday_schedule(valid, "live_shadow") is True

    hft = IntradayScheduleDTO(
        enabled=True, min_interval_seconds=10, max_runs_per_day=100
    )
    with pytest.raises(IntradayScheduleRejectedError):
        validate_intraday_schedule(hft, "approval_live")

    with pytest.raises(IntradayScheduleRejectedError):
        validate_intraday_schedule(valid, "research")


def test_admission_control_pauses_research_without_starving_live() -> None:
    pressure = _memory_pressure_decision()
    res_decision = evaluate_mode_admission(
        ExecutionModeDispatchInputDTO(
            workflow_id="wf-res-1",
            environment="research",
            strategy_id="s-res",
            instance_id="i-1",
            execution_mode="research",
            config_snapshot_id="cfg-1",
            partition_ref="part://synth/2026-01",
            resource_decision=pressure,
        )
    )
    assert not res_decision.admitted
    assert res_decision.deferred_for_live_priority

    live_decision = evaluate_mode_admission(
        ExecutionModeDispatchInputDTO(
            workflow_id="wf-live-1",
            environment="live",
            strategy_id="s-live",
            instance_id="i-1",
            execution_mode="recommendation_only",
            config_snapshot_id="cfg-2",
            requested_port="recommendation_only",
            resource_decision=pressure,
        )
    )
    assert live_decision.admitted
    assert live_decision.queue_name == "maxfolio-live-v1"

    missing_part = evaluate_mode_admission(
        ExecutionModeDispatchInputDTO(
            workflow_id="wf-bt-1",
            environment="research",
            strategy_id="s-bt",
            instance_id="i-1",
            execution_mode="backtest",
            config_snapshot_id="cfg-3",
        )
    )
    assert not missing_part.admitted
    assert missing_part.reason == "missing_immutable_partition_ref"


def test_mode_transitions_and_audit_persistence() -> None:
    with _make_sqlite_session() as session:
        cfg = upsert_strategy_execution_config(
            session,
            StrategyExecutionConfigDTO(
                environment="research",
                strategy_id="s1",
                instance_id="i1",
                execution_mode="research",
                config_snapshot_id="snap-1",
                config_hash=VALID_HASH,
                partition_ref="part://synth/v1",
            ),
            event_id="evt-cfg-1",
            now="2026-12-27T00:00:00Z",
        )
        assert cfg.execution_mode == "research"
        assert (
            len(list_strategy_execution_configs(session, environment="research")) == 1
        )

        # Mismatched environment/mode transition fails closed even with auth
        with pytest.raises(EnvironmentModeMismatchError):
            transition_strategy_mode(
                session,
                ModeTransitionRequestDTO(
                    environment="research",
                    strategy_id="s1",
                    instance_id="i1",
                    from_mode="research",
                    to_mode="approval_live",
                    config_snapshot_id="snap-mismatch",
                    authorization_ref="op-auth-1",
                    evidence_hash=VALID_HASH,
                    approved_target_mode="approval_live",
                    event_id="evt-mismatch-1",
                    now="2026-12-27T00:00:30Z",
                ),
            )

        # Denied unauthorized promotion (in aligned live environment)
        with pytest.raises(ModeTransitionDeniedError):
            transition_strategy_mode(
                session,
                ModeTransitionRequestDTO(
                    environment="live",
                    strategy_id="s1",
                    instance_id="i1",
                    from_mode="research",
                    to_mode="automated_live",
                    config_snapshot_id="snap-2",
                    event_id="evt-deny-1",
                    now="2026-12-27T00:01:00Z",
                ),
            )

        # Unauthorized live config upsert fails closed
        with pytest.raises(ModeTransitionDeniedError):
            upsert_strategy_execution_config(
                session,
                StrategyExecutionConfigDTO(
                    environment="live",
                    strategy_id="s1",
                    instance_id="i1",
                    execution_mode="automated_live",
                    config_snapshot_id="snap-unauth",
                    config_hash=VALID_HASH,
                ),
                now="2026-12-27T00:01:30Z",
            )

        # Persist authorized automated_live, then verify downgrade to approval_live without auth fails closed
        upsert_strategy_execution_config(
            session,
            StrategyExecutionConfigDTO(
                environment="live",
                strategy_id="s1",
                instance_id="i1",
                execution_mode="automated_live",
                config_snapshot_id="snap-auto",
                config_hash=VALID_HASH,
                authorization_ref="op-auth-auto",
                promotion_evidence_hash=VALID_HASH,
            ),
            now="2026-12-27T00:01:45Z",
        )
        with pytest.raises(ModeTransitionDeniedError):
            upsert_strategy_execution_config(
                session,
                StrategyExecutionConfigDTO(
                    environment="live",
                    strategy_id="s1",
                    instance_id="i1",
                    execution_mode="approval_live",
                    config_snapshot_id="snap-down-no-auth",
                    config_hash=VALID_HASH,
                ),
                now="2026-12-27T00:01:50Z",
            )

        # Authorized promotion fails if caller supplies false from_mode vs persisted config
        with pytest.raises(ModeTransitionDeniedError):
            transition_strategy_mode(
                session,
                ModeTransitionRequestDTO(
                    environment="live",
                    strategy_id="s1",
                    instance_id="i1",
                    from_mode="research",
                    to_mode="approval_live",
                    config_snapshot_id="snap-3",
                    authorization_ref="op-auth-1",
                    evidence_hash=VALID_HASH,
                    approved_target_mode="approval_live",
                    event_id="evt-false-from-1",
                    now="2026-12-27T00:02:00Z",
                ),
            )

        # Transition matching persisted automated_live succeeds and replays idempotently
        res = transition_strategy_mode(
            session,
            ModeTransitionRequestDTO(
                environment="live",
                strategy_id="s1",
                instance_id="i1",
                from_mode="automated_live",
                to_mode="approval_live",
                config_snapshot_id="snap-3",
                authorization_ref="op-auth-1",
                evidence_hash=VALID_HASH,
                approved_target_mode="approval_live",
                event_id="evt-allow-1",
                now="2026-12-27T00:02:00Z",
            ),
        )
        assert res.allowed

        # Replaying the exact same transition event_id is idempotent
        res_dup = transition_strategy_mode(
            session,
            ModeTransitionRequestDTO(
                environment="live",
                strategy_id="s1",
                instance_id="i1",
                from_mode="automated_live",
                to_mode="approval_live",
                config_snapshot_id="snap-3",
                authorization_ref="op-auth-1",
                evidence_hash=VALID_HASH,
                approved_target_mode="approval_live",
                event_id="evt-allow-1",
                now="2026-12-27T00:02:00Z",
            ),
        )
        assert res_dup.allowed

        res_events = list_execution_mode_audit_events(session, environment="research")
        assert {e.event_type for e in res_events} == {"mode_configured"}
        live_events = list_execution_mode_audit_events(session, environment="live")
        assert {e.event_type for e in live_events} == {
            "transition_denied",
            "mode_transitioned",
        }


def test_experiment_cache_determinism_and_nonlive_isolation() -> None:
    key1 = compute_experiment_cache_key(
        ExperimentCacheKeyInputDTO(
            strategy_dsl_hash=DSL_HASH,
            partition_ref="part://synth/v1",
            params_hash=PARAMS_HASH,
        )
    )
    key2 = compute_experiment_cache_key(
        ExperimentCacheKeyInputDTO(
            strategy_dsl_hash=DSL_HASH,
            partition_ref="part://synth/v1",
            params_hash=PARAMS_HASH,
        )
    )
    assert key1 == key2
    assert len(key1) == 64

    with _make_sqlite_session() as session:
        stored = store_experiment_cache(
            session,
            ExperimentCacheStoreDTO(
                environment="research",
                cache_key=key1,
                strategy_id="s1",
                partition_ref="part://synth/v1",
                params_hash=PARAMS_HASH,
                result_payload={"sharpe": "1.20"},
                now="2026-12-27T00:00:00Z",
            ),
        )
        assert stored.hit_count == 0
        hit = lookup_experiment_cache(
            session,
            ExperimentCacheLookupDTO(environment="research", cache_key=key1),
        )
        assert hit is not None
        assert hit.hit_count == 1

        with pytest.raises(ExperimentCacheIsolationError):
            store_experiment_cache(
                session,
                ExperimentCacheStoreDTO(
                    environment="live",
                    cache_key=key1,
                    strategy_id="s1",
                    partition_ref="part://synth/v1",
                    params_hash=PARAMS_HASH,
                    result_payload={},
                ),
            )
        with pytest.raises(ExperimentCacheIsolationError):
            lookup_experiment_cache(
                session,
                ExperimentCacheLookupDTO(environment="shadow", cache_key=key1),
            )


def test_db_check_rejects_mismatched_env_and_mode() -> None:
    with _make_sqlite_session() as session:
        session.add(
            StrategyExecutionConfigRecord(
                environment="research",
                strategy_id="bad",
                instance_id="bad-1",
                execution_mode="automated_live",
                config_snapshot_id="snap-bad",
                config_hash=VALID_HASH,
                partition_ref="part://synth/v1",
                intraday_enabled=False,
                intraday_min_interval_seconds=0,
                max_concurrency=1,
                memory_budget_mb=256,
            )
        )
        with pytest.raises(IntegrityError):
            session.flush()


@given(
    non_live=st.sampled_from(NON_LIVE_MODES),
    live=st.sampled_from(LIVE_MODES),
)
@settings(max_examples=50)
def test_property_concurrent_modes_never_bleed_authority(
    non_live: ExecutionMode, live: ExecutionMode
) -> None:
    p_nl = get_mode_policy(non_live)
    p_live = get_mode_policy(live)
    assert not p_nl.allows_live_credentials
    assert not p_nl.allows_live_reservations
    assert not p_nl.allows_live_state_mutation
    assert p_nl.task_queue != p_live.task_queue
    assert p_nl.priority < p_live.priority


def test_api_read_only_execution_mode_endpoints(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from typing import cast

    client = TestClient(app)
    status_resp = client.get("/api/v1/status")
    assert status_resp.status_code == 200
    status_data = cast(dict[str, object], status_resp.json())
    assert status_data["execution"] == "disabled"

    policies_resp = client.get("/api/v1/execution-modes/policies")
    assert policies_resp.status_code == 200
    policies_data = cast(list[dict[str, object]], policies_resp.json())
    assert len(policies_data) == 10

    queues_resp = client.get("/api/v1/execution-modes/queues")
    assert queues_resp.status_code == 200
    queues_data = cast(list[dict[str, object]], queues_resp.json())
    queues = {q["task_queue"] for q in queues_data}
    assert queues == {
        "maxfolio-live-v1",
        "maxfolio-shadow-v1",
        "maxfolio-simulated-v1",
        "maxfolio-research-v1",
    }

    # Query validation rejects invalid environment and out-of-range limit
    assert (
        client.get("/api/v1/execution-modes/configs?environment=invalid").status_code
        == 422
    )
    assert (
        client.get(
            "/api/v1/execution-modes/audit-events?environment=research&limit=0"
        ).status_code
        == 422
    )

    def _unavailable_engine() -> object:
        raise KeyError("MAXFOLIO_DATABASE_URL")

    # DB-backed read-only endpoints return 503 when persistence is unavailable
    monkeypatch.setattr("maxfolio.api.engine", _unavailable_engine)
    assert (
        client.get("/api/v1/execution-modes/configs?environment=research").status_code
        == 503
    )
    assert (
        client.get(
            "/api/v1/execution-modes/audit-events?environment=research"
        ).status_code
        == 503
    )
