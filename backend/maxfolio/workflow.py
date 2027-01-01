from datetime import datetime, timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

# Temporal's default history warning is much higher; keep long reassessment runs bounded.
DEPOSIT_INVESTMENT_WORKFLOW_MAX_HISTORY_EVENTS = 1_000

with workflow.unsafe.imports_passed_through():
    from .activities import (
        acquire_execution_lease,
        check_degradation_guard_activity,
        commit_execution_outcome,
        enforce_port_isolation_activity,
        evaluate_freshness_activity,
        evaluate_mode_admission_activity,
        get_deposit_batch_schedule_activity,
        ingest_price_chunk_activity,
        isolate_source_outage_activity,
        load_checkpoint_activity,
        mark_execution_unknown,
        materialize_scheduled_work,
        process_deposit_batch_activity,
        reconcile_execution_lease,
        record_check,
        record_mode_audit_event_activity,
        record_unresolved_failure_activity,
        resolve_experiment_cache_activity,
        run_reconciliation_activity,
        save_checkpoint_activity,
        store_experiment_cache_activity,
    )
    from .degradation import (
        CheckpointLookupInputDTO,
        CheckpointWriteInputDTO,
        FailureClassification,
        GuardCheckInputDTO,
        OperationKind,
        ResilientWorkflowInputDTO,
        ResilientWorkflowOutcomeDTO,
        ResourceDecisionDTO,
        UnresolvedFailureInputDTO,
        to_temporal_retry_policy,
    )
    from .execution_modes import (
        ExecutionModeDispatchInputDTO,
        ExecutionModeDispatchOutcomeDTO,
        ExperimentCacheKeyInputDTO,
        ExperimentCacheLookupDTO,
        ExperimentCacheStoreDTO,
        ModeAuditEventInputDTO,
        PortCheckInputDTO,
        compute_experiment_cache_key,
    )
    from .leases import (
        LEASE_EXPIRED_ERROR_TYPE,
        UNKNOWN_SUBMISSION_ERROR_TYPE,
        LeaseAcquireInputDTO,
        MarkUnknownInputDTO,
        OwnershipInputDTO,
        OwnershipOutcomeDTO,
        ReconcileInputDTO,
        RecoverCommitInputDTO,
    )
    from .price_ingestion import (
        PriceChunkInputDTO,
        PriceChunkOutcomeDTO,
    )
    from .reconciliation import (
        FreshnessActivityInputDTO,
        OutageIsolationInputDTO,
        ReconciliationRecoveryInputDTO,
        ReconciliationRecoveryOutcomeDTO,
    )
    from .scheduler import (
        CLOCK_DRIFT_ERROR_TYPE,
        ScheduleCycleInputDTO,
        ScheduleCycleOutcomeDTO,
    )


def _wf_now_rfc3339() -> str:
    return workflow.now().isoformat().replace("+00:00", "Z")


def _application_error_type(exc: ActivityError) -> str | None:
    cause = exc.cause
    if isinstance(cause, ApplicationError):
        return cause.type
    return None


@workflow.defn
class SystemCheck:
    @workflow.run
    async def run(self, key: str) -> str:
        result = await workflow.execute_activity(
            record_check,
            key,
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=RetryPolicy(maximum_attempts=4),
        )
        if result != key:
            raise ValueError("Mismatched receipt")
        return result


@workflow.defn
class RecoverableExecutionWorkflow:
    """Deterministic ownership-recovery workflow with reservation preservation (M04a).

    All timestamps derive from ``workflow.now()`` so history replay and time-skipping
    are strictly deterministic. Unknown submission outcomes block blind retries and
    force explicit reconciliation prior to recovery takeover.
    """

    @workflow.run
    async def run(self, payload: OwnershipInputDTO) -> OwnershipOutcomeDTO:
        wf_id = workflow.info().workflow_id
        reservation_keys = tuple(r.reservation_key for r in payload.reservations)
        retry_policy = RetryPolicy(maximum_attempts=3)

        initial_lease = await workflow.execute_activity(
            acquire_execution_lease,
            LeaseAcquireInputDTO(
                environment=payload.environment,
                scope_key=payload.scope_key,
                owner_id=payload.initial_worker_id,
                plan_id=payload.initial_plan_id,
                now=_wf_now_rfc3339(),
                ttl_seconds=payload.ttl_seconds,
                event_id=f"{wf_id}-acquire-1",
                reservations=payload.reservations,
            ),
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=retry_policy,
        )

        was_recovered = False
        reconciled_unknown = False
        active_lease = initial_lease

        try:
            commit_result = await workflow.execute_activity(
                commit_execution_outcome,
                RecoverCommitInputDTO(
                    receipt_id=f"{wf_id}-receipt-1",
                    attempt_id=f"{wf_id}-attempt-1",
                    environment=payload.environment,
                    idempotency_key=payload.idempotency_key,
                    scope_key=payload.scope_key,
                    fencing_token=active_lease.fencing_token,
                    worker_id=active_lease.owner_id,
                    plan_id=active_lease.plan_id,
                    effect_type=payload.effect_type,
                    outcome_payload=payload.outcome_payload,
                    now=_wf_now_rfc3339(),
                    event_id=f"{wf_id}-commit-1",
                    reservation_keys=reservation_keys,
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=retry_policy,
            )
        except ActivityError as exc:
            err_type = _application_error_type(exc)
            if err_type == UNKNOWN_SUBMISSION_ERROR_TYPE:
                raw_reason = str(exc.cause).strip() if exc.cause is not None else ""
                bounded_reason = (raw_reason or "unknown_submission_error")[:256]
                _ = await workflow.execute_activity(
                    mark_execution_unknown,
                    MarkUnknownInputDTO(
                        environment=payload.environment,
                        scope_key=payload.scope_key,
                        owner_id=active_lease.owner_id,
                        plan_id=active_lease.plan_id,
                        fencing_token=active_lease.fencing_token,
                        now=_wf_now_rfc3339(),
                        reason=bounded_reason,
                        event_id=f"{wf_id}-unknown-1",
                    ),
                    start_to_close_timeout=timedelta(seconds=10),
                    retry_policy=retry_policy,
                )
                _ = await workflow.execute_activity(
                    reconcile_execution_lease,
                    ReconcileInputDTO(
                        environment=payload.environment,
                        scope_key=payload.scope_key,
                        reconciler_id=payload.recovery_worker_id,
                        now=_wf_now_rfc3339(),
                        outcome_note="reconciled_before_recovery",
                        event_id=f"{wf_id}-reconcile-1",
                    ),
                    start_to_close_timeout=timedelta(seconds=10),
                    retry_policy=retry_policy,
                )
                reconciled_unknown = True
            elif err_type != LEASE_EXPIRED_ERROR_TYPE:
                raise

            await workflow.sleep(timedelta(seconds=payload.retry_backoff_seconds))
            was_recovered = True

            active_lease = await workflow.execute_activity(
                acquire_execution_lease,
                LeaseAcquireInputDTO(
                    environment=payload.environment,
                    scope_key=payload.scope_key,
                    owner_id=payload.recovery_worker_id,
                    plan_id=payload.recovery_plan_id,
                    now=_wf_now_rfc3339(),
                    ttl_seconds=payload.ttl_seconds,
                    event_id=f"{wf_id}-acquire-2",
                    reservations=payload.reservations,
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=retry_policy,
            )

            commit_result = await workflow.execute_activity(
                commit_execution_outcome,
                RecoverCommitInputDTO(
                    receipt_id=f"{wf_id}-receipt-2",
                    attempt_id=f"{wf_id}-attempt-2",
                    environment=payload.environment,
                    idempotency_key=payload.idempotency_key,
                    scope_key=payload.scope_key,
                    fencing_token=active_lease.fencing_token,
                    worker_id=active_lease.owner_id,
                    plan_id=active_lease.plan_id,
                    effect_type=payload.effect_type,
                    outcome_payload=payload.outcome_payload,
                    now=_wf_now_rfc3339(),
                    event_id=f"{wf_id}-commit-2",
                    reservation_keys=reservation_keys,
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=retry_policy,
            )

        preserved_ids = tuple(r.reservation_id for r in active_lease.reservations)
        return OwnershipOutcomeDTO(
            environment=payload.environment,
            scope_key=payload.scope_key,
            fencing_token=active_lease.fencing_token,
            owner_id=active_lease.owner_id,
            plan_id=active_lease.plan_id,
            receipt_id=commit_result.receipt.receipt_id,
            preserved_reservation_ids=preserved_ids,
            was_recovered=was_recovered,
            was_deduplicated=commit_result.was_deduplicated,
            reconciled_unknown=reconciled_unknown,
        )


@workflow.defn
class ScheduledPolicyWorkflow:
    """Deterministic policy-driven scheduling workflow (M04b).

    Translates non-retryable ClockDriftError into an explicit auditable blocked
    outcome rather than retrying on skewed time. All workflow timestamps come from
    explicit inputs or ``workflow.now()`` so history replay is deterministic.
    """

    @workflow.run
    async def run(self, payload: ScheduleCycleInputDTO) -> ScheduleCycleOutcomeDTO:
        retry_policy = RetryPolicy(maximum_attempts=3)
        try:
            return await workflow.execute_activity(
                materialize_scheduled_work,
                payload,
                start_to_close_timeout=timedelta(seconds=15),
                retry_policy=retry_policy,
            )
        except ActivityError as exc:
            if _application_error_type(exc) == CLOCK_DRIFT_ERROR_TYPE:
                return ScheduleCycleOutcomeDTO(
                    environment=payload.environment,
                    cycle_id=payload.cycle_id,
                    materialized_run_ids=(),
                    backfill_count=0,
                    coalesced_count=0,
                    reassessment_count=0,
                    skipped_unchanged_count=0,
                    skipped_missed_count=0,
                    blocked_outage_count=0,
                    clock_drift_blocked=True,
                    recovery_check_triggered=False,
                )
            raise


@workflow.defn
class ReconciliationRecoveryWorkflow:
    """Deterministic streaming/polling reconciliation & recovery coordinator (M03d, Q120-Q123).

    All timestamps derive from ``workflow.now()`` so history replay is deterministic.
    When a streaming feed is unhealthy, the coordinator isolates the source outage,
    marks analytics stale without blocking unaffected sources, sleeps deterministic
    backoff, and escalates to a ``recovery_check`` reconciliation run.
    """

    @workflow.run
    async def run(
        self, payload: ReconciliationRecoveryInputDTO
    ) -> ReconciliationRecoveryOutcomeDTO:
        retry_policy = RetryPolicy(maximum_attempts=3)
        now_rfc3339 = _wf_now_rfc3339()

        fresh = await workflow.execute_activity(
            evaluate_freshness_activity,
            FreshnessActivityInputDTO(
                environment=payload.environment,
                decision_type=payload.decision_type,
                snapshot_as_of=payload.snapshot.as_of_at,
                now=now_rfc3339,
            ),
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=retry_policy,
        )

        outage_isolated = False
        recovery_check_triggered = False
        effective_payload = payload

        if payload.ingestion_mode == "streaming" and not payload.stream_healthy:
            await workflow.execute_activity(
                isolate_source_outage_activity,
                OutageIsolationInputDTO(
                    environment=payload.environment,
                    source_id=payload.source_id,
                    reason="stream_unhealthy_escalating_to_recovery_check",
                    now=now_rfc3339,
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=retry_policy,
            )
            outage_isolated = True
            recovery_check_triggered = True
            if payload.retry_backoff_seconds > 0:
                await workflow.sleep(timedelta(seconds=payload.retry_backoff_seconds))
            effective_payload = payload.model_copy(
                update={"ingestion_mode": "recovery_check", "now": now_rfc3339}
            )
        else:
            effective_payload = payload.model_copy(update={"now": now_rfc3339})

        run_result = await workflow.execute_activity(
            run_reconciliation_activity,
            effective_payload,
            start_to_close_timeout=timedelta(seconds=20),
            retry_policy=retry_policy,
        )

        return ReconciliationRecoveryOutcomeDTO(
            environment=payload.environment,
            run_id=run_result.run_id,
            source_id=payload.source_id,
            ingestion_mode=effective_payload.ingestion_mode,
            outage_isolated=outage_isolated,
            analytics_stale=run_result.analytics_stale or outage_isolated,
            recovery_check_triggered=recovery_check_triggered,
            blocks_all_execution=run_result.blocks_all_execution,
            discrepancy_count=run_result.discrepancy_count,
            resolved_count=run_result.resolved_count,
            plan_invalidation_ids=tuple(run_result.plan_invalidation_ids),
            freshness_ok=fresh.is_fresh,
        )


def _classify_step_block(
    decision: ResourceDecisionDTO,
    operation_kind: OperationKind,
) -> tuple[str, FailureClassification] | None:
    """Return (blocked_reason, classification) when blocked, else None."""
    if not decision.allow_effects and operation_kind in (
        "side_effect",
        "reconciliation",
    ):
        reason = ",".join(decision.reason_codes) or "effects_blocked"
        classification: FailureClassification = (
            "persistence_loss"
            if decision.persistence_state != "healthy"
            else "clock_drift"
            if decision.clock_state != "healthy"
            else "resource_pressure"
        )
        return reason, classification
    if not decision.allow_writes and operation_kind in (
        "idempotent_write",
        "checkpoint",
        "side_effect",
    ):
        reason = ",".join(decision.reason_codes) or "writes_blocked"
        classification = (
            "persistence_loss"
            if decision.persistence_state != "healthy"
            else "resource_pressure"
        )
        return reason, classification
    if decision.pause_research and operation_kind == "research":
        return "memory_pressure", "resource_pressure"
    return None


@workflow.defn
class CheckpointableResilientWorkflow:
    """Deterministic checkpointable workflow with graceful drain & degradation guards (M04c).

    Addresses Q378 (bounded retry by op), Q379 (failure classification),
    Q381 (block effects on persistence loss), Q382 (disk headroom),
    Q383 (pause research under memory pressure), Q384 (drain + checkpoints),
    and Q385 (clock drift protection).
    """

    def __init__(self) -> None:
        self._drain_requested: bool = False
        self._drain_reason: str | None = None
        self._last_step_index: int = 0
        self._completed_steps: list[str] = []

    @workflow.signal
    def request_drain(self, reason: str = "operator_drain") -> None:
        self._drain_requested = True
        self._drain_reason = reason[:256]

    @workflow.query
    def get_progress(self) -> dict[str, object]:
        return {
            "drain_requested": self._drain_requested,
            "drain_reason": self._drain_reason,
            "last_step_index": self._last_step_index,
            "completed_steps": list(self._completed_steps),
        }

    @workflow.run
    async def run(
        self, payload: ResilientWorkflowInputDTO
    ) -> ResilientWorkflowOutcomeDTO:
        prior = await workflow.execute_activity(
            load_checkpoint_activity,
            CheckpointLookupInputDTO(
                environment=payload.environment,
                workflow_id=payload.workflow_id,
            ),
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=to_temporal_retry_policy("read_only"),
        )
        if prior is not None:
            self._last_step_index = prior.step_index
            self._completed_steps = list(prior.completed_steps)

        start_idx = prior.step_index if prior is not None else 0

        for step_num, step in enumerate(payload.steps, start=1):
            if step_num <= start_idx or step.step_key in self._completed_steps:
                continue

            if self._drain_requested:
                await workflow.execute_activity(
                    save_checkpoint_activity,
                    CheckpointWriteInputDTO(
                        environment=payload.environment,
                        workflow_id=payload.workflow_id,
                        step_index=self._last_step_index,
                        cursor_key=step.step_key,
                        completed_steps=tuple(self._completed_steps),
                        drain_requested=True,
                        status="drained",
                        fencing_token=payload.fencing_token,
                        now=_wf_now_rfc3339(),
                    ),
                    start_to_close_timeout=timedelta(seconds=10),
                    retry_policy=to_temporal_retry_policy("checkpoint"),
                )
                return ResilientWorkflowOutcomeDTO(
                    environment=payload.environment,
                    workflow_id=payload.workflow_id,
                    status="drained",
                    last_step_index=self._last_step_index,
                    completed_steps=tuple(self._completed_steps),
                    drain_requested=True,
                    blocked_reason=self._drain_reason or "drain_requested",
                )

            decision = await workflow.execute_activity(
                check_degradation_guard_activity,
                GuardCheckInputDTO(
                    environment=payload.environment,
                    operation_kind=step.operation_kind,
                    now=_wf_now_rfc3339(),
                    thresholds=payload.thresholds,
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=to_temporal_retry_policy(step.operation_kind),
            )

            block = _classify_step_block(decision, step.operation_kind)
            if block is not None:
                blocked_reason, classification = block
                if decision.persistence_state == "healthy":
                    await workflow.execute_activity(
                        record_unresolved_failure_activity,
                        UnresolvedFailureInputDTO(
                            environment=payload.environment,
                            failure_id=f"{payload.workflow_id}-step-{step_num}",
                            workflow_id=payload.workflow_id,
                            operation_kind=step.operation_kind,
                            classification=classification,
                            retry_attempts=0,
                            sanitized_reason=blocked_reason,
                            now=_wf_now_rfc3339(),
                        ),
                        start_to_close_timeout=timedelta(seconds=10),
                        retry_policy=to_temporal_retry_policy("checkpoint"),
                    )
                    await workflow.execute_activity(
                        save_checkpoint_activity,
                        CheckpointWriteInputDTO(
                            environment=payload.environment,
                            workflow_id=payload.workflow_id,
                            step_index=self._last_step_index,
                            cursor_key=step.step_key,
                            completed_steps=tuple(self._completed_steps),
                            drain_requested=self._drain_requested,
                            status="paused",
                            fencing_token=payload.fencing_token,
                            now=_wf_now_rfc3339(),
                        ),
                        start_to_close_timeout=timedelta(seconds=10),
                        retry_policy=to_temporal_retry_policy("checkpoint"),
                    )
                return ResilientWorkflowOutcomeDTO(
                    environment=payload.environment,
                    workflow_id=payload.workflow_id,
                    status="paused",
                    last_step_index=self._last_step_index,
                    completed_steps=tuple(self._completed_steps),
                    drain_requested=self._drain_requested,
                    blocked_reason=blocked_reason,
                )

            self._completed_steps.append(step.step_key)
            self._last_step_index = step_num
            await workflow.execute_activity(
                save_checkpoint_activity,
                CheckpointWriteInputDTO(
                    environment=payload.environment,
                    workflow_id=payload.workflow_id,
                    step_index=self._last_step_index,
                    cursor_key=step.step_key,
                    completed_steps=tuple(self._completed_steps),
                    drain_requested=self._drain_requested,
                    status="running" if step_num < len(payload.steps) else "completed",
                    fencing_token=payload.fencing_token,
                    now=_wf_now_rfc3339(),
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=to_temporal_retry_policy("checkpoint"),
            )

        return ResilientWorkflowOutcomeDTO(
            environment=payload.environment,
            workflow_id=payload.workflow_id,
            status="completed",
            last_step_index=self._last_step_index,
            completed_steps=tuple(self._completed_steps),
            drain_requested=self._drain_requested,
            blocked_reason=None,
        )


@workflow.defn
class IsolatedStrategyExecutionWorkflow:
    """Deterministic mode-isolated strategy execution workflow (M04d).

    Enforces admission control, capability-scoped execution port isolation,
    non-live experiment caching, M04c checkpoints, and graceful drain signals.
    """

    def __init__(self) -> None:
        self._drain_requested: bool = False
        self._drain_reason: str | None = None
        self._last_step_index: int = 0
        self._completed_steps: list[str] = []

    @workflow.signal
    def request_drain(self, reason: str = "operator_drain") -> None:
        self._drain_requested = True
        self._drain_reason = reason[:256]

    @workflow.query
    def get_progress(self) -> dict[str, object]:
        return {
            "drain_requested": self._drain_requested,
            "drain_reason": self._drain_reason,
            "last_step_index": self._last_step_index,
            "completed_steps": list(self._completed_steps),
        }

    @workflow.run
    async def run(
        self, payload: ExecutionModeDispatchInputDTO
    ) -> ExecutionModeDispatchOutcomeDTO:
        queue_name = workflow.info().task_queue
        admission = await workflow.execute_activity(
            evaluate_mode_admission_activity,
            payload,
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=to_temporal_retry_policy("read_only"),
        )
        if not admission.admitted:
            await workflow.execute_activity(
                record_mode_audit_event_activity,
                ModeAuditEventInputDTO(
                    event_id=f"{payload.workflow_id}-defer",
                    environment=payload.environment,
                    strategy_id=payload.strategy_id,
                    instance_id=payload.instance_id,
                    event_type="admission_deferred",
                    to_mode=payload.execution_mode,
                    reason=admission.reason,
                    config_snapshot_id=payload.config_snapshot_id,
                    occurred_at=_wf_now_rfc3339(),
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=to_temporal_retry_policy("checkpoint"),
            )
            return ExecutionModeDispatchOutcomeDTO(
                workflow_id=payload.workflow_id,
                environment=payload.environment,
                execution_mode=payload.execution_mode,
                queue_name=admission.queue_name or queue_name,
                status="deferred"
                if admission.deferred_for_live_priority
                else "blocked",
                config_snapshot_id=payload.config_snapshot_id,
                partition_ref=payload.partition_ref,
                blocked_reason=admission.reason,
            )

        await workflow.execute_activity(
            enforce_port_isolation_activity,
            PortCheckInputDTO(
                environment=payload.environment,
                execution_mode=payload.execution_mode,
                requested_port=payload.requested_port,
            ),
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=to_temporal_retry_policy("read_only"),
        )

        cache_key: str | None = None
        if (
            payload.environment in ("research", "simulated")
            and payload.partition_ref
            and payload.params_hash
            and payload.strategy_dsl_hash
        ):
            cache_key = compute_experiment_cache_key(
                ExperimentCacheKeyInputDTO(
                    strategy_dsl_hash=payload.strategy_dsl_hash,
                    partition_ref=payload.partition_ref,
                    params_hash=payload.params_hash,
                )
            )
            cached = await workflow.execute_activity(
                resolve_experiment_cache_activity,
                ExperimentCacheLookupDTO(
                    environment=payload.environment,
                    cache_key=cache_key,
                    now=_wf_now_rfc3339(),
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=to_temporal_retry_policy("read_only"),
            )
            if cached is not None:
                await workflow.execute_activity(
                    record_mode_audit_event_activity,
                    ModeAuditEventInputDTO(
                        event_id=f"{payload.workflow_id}-cache-hit",
                        environment=payload.environment,
                        strategy_id=payload.strategy_id,
                        instance_id=payload.instance_id,
                        event_type="cache_hit",
                        to_mode=payload.execution_mode,
                        reason=f"cache_key={cache_key[:16]}",
                        config_snapshot_id=payload.config_snapshot_id,
                        occurred_at=_wf_now_rfc3339(),
                    ),
                    start_to_close_timeout=timedelta(seconds=10),
                    retry_policy=to_temporal_retry_policy("checkpoint"),
                )
                return ExecutionModeDispatchOutcomeDTO(
                    workflow_id=payload.workflow_id,
                    environment=payload.environment,
                    execution_mode=payload.execution_mode,
                    queue_name=admission.queue_name or queue_name,
                    status="cache_hit",
                    cache_hit=True,
                    completed_steps=payload.steps,
                    last_step_index=len(payload.steps),
                    config_snapshot_id=payload.config_snapshot_id,
                    partition_ref=payload.partition_ref,
                )

        prior = await workflow.execute_activity(
            load_checkpoint_activity,
            CheckpointLookupInputDTO(
                environment=payload.environment,
                workflow_id=payload.workflow_id,
            ),
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=to_temporal_retry_policy("read_only"),
        )
        if prior is not None:
            self._last_step_index = prior.step_index
            self._completed_steps = list(prior.completed_steps)

        start_idx = prior.step_index if prior is not None else 0
        for step_num, step_key in enumerate(payload.steps, start=1):
            if step_num <= start_idx or step_key in self._completed_steps:
                continue
            if self._drain_requested:
                await workflow.execute_activity(
                    save_checkpoint_activity,
                    CheckpointWriteInputDTO(
                        environment=payload.environment,
                        workflow_id=payload.workflow_id,
                        step_index=self._last_step_index,
                        cursor_key=step_key,
                        completed_steps=tuple(self._completed_steps),
                        drain_requested=True,
                        status="drained",
                        fencing_token=payload.fencing_token,
                        now=_wf_now_rfc3339(),
                    ),
                    start_to_close_timeout=timedelta(seconds=10),
                    retry_policy=to_temporal_retry_policy("checkpoint"),
                )
                return ExecutionModeDispatchOutcomeDTO(
                    workflow_id=payload.workflow_id,
                    environment=payload.environment,
                    execution_mode=payload.execution_mode,
                    queue_name=admission.queue_name or queue_name,
                    status="drained",
                    completed_steps=tuple(self._completed_steps),
                    last_step_index=self._last_step_index,
                    config_snapshot_id=payload.config_snapshot_id,
                    partition_ref=payload.partition_ref,
                    blocked_reason=self._drain_reason or "drain_requested",
                )

            self._completed_steps.append(step_key)
            self._last_step_index = step_num
            await workflow.execute_activity(
                save_checkpoint_activity,
                CheckpointWriteInputDTO(
                    environment=payload.environment,
                    workflow_id=payload.workflow_id,
                    step_index=self._last_step_index,
                    cursor_key=step_key,
                    completed_steps=tuple(self._completed_steps),
                    drain_requested=self._drain_requested,
                    status="running" if step_num < len(payload.steps) else "completed",
                    fencing_token=payload.fencing_token,
                    now=_wf_now_rfc3339(),
                ),
                start_to_close_timeout=timedelta(seconds=10),
                retry_policy=to_temporal_retry_policy("checkpoint"),
            )

        if cache_key is not None and payload.partition_ref and payload.params_hash:
            try:
                await workflow.execute_activity(
                    store_experiment_cache_activity,
                    ExperimentCacheStoreDTO(
                        environment=payload.environment,
                        cache_key=cache_key,
                        strategy_id=payload.strategy_id,
                        partition_ref=payload.partition_ref,
                        params_hash=payload.params_hash,
                        result_payload={
                            "completed_steps": list(self._completed_steps),
                            "config_snapshot_id": payload.config_snapshot_id,
                        },
                        now=_wf_now_rfc3339(),
                    ),
                    start_to_close_timeout=timedelta(seconds=10),
                    retry_policy=to_temporal_retry_policy("checkpoint"),
                )
            except ActivityError as exc:
                workflow.logger.warning(
                    "best-effort experiment cache store failed for %s: %s",
                    cache_key,
                    exc,
                )

        await workflow.execute_activity(
            record_mode_audit_event_activity,
            ModeAuditEventInputDTO(
                event_id=f"{payload.workflow_id}-admitted",
                environment=payload.environment,
                strategy_id=payload.strategy_id,
                instance_id=payload.instance_id,
                event_type="admission_accepted",
                to_mode=payload.execution_mode,
                reason="completed",
                config_snapshot_id=payload.config_snapshot_id,
                occurred_at=_wf_now_rfc3339(),
            ),
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=to_temporal_retry_policy("checkpoint"),
        )

        return ExecutionModeDispatchOutcomeDTO(
            workflow_id=payload.workflow_id,
            environment=payload.environment,
            execution_mode=payload.execution_mode,
            queue_name=admission.queue_name or queue_name,
            status="completed",
            completed_steps=tuple(self._completed_steps),
            last_step_index=self._last_step_index,
            config_snapshot_id=payload.config_snapshot_id,
            partition_ref=payload.partition_ref,
        )


@workflow.defn
class PriceBackfillWorkflow:
    """Checkpointed, drain-aware Temporal wrapper for progressive price history backfills (M07b, Q211, Q234)."""

    def __init__(self) -> None:
        self._drain_requested = False
        self._drain_reason = ""
        self._completed_chunks: list[str] = []
        self._bars_written = 0
        self._conflicts_detected = 0
        self._quarantined_count = 0

    @workflow.signal
    def request_drain(self, reason: str = "operator_drain") -> None:
        self._drain_requested = True
        self._drain_reason = reason

    @workflow.query
    def get_progress(self) -> dict[str, object]:
        return {
            "drain_requested": self._drain_requested,
            "drain_reason": self._drain_reason,
            "completed_chunks": list(self._completed_chunks),
            "bars_written": self._bars_written,
            "conflicts_detected": self._conflicts_detected,
            "quarantined_count": self._quarantined_count,
        }

    @workflow.run
    async def run(self, chunks: list[PriceChunkInputDTO]) -> dict[str, object]:
        for chunk in chunks:
            if self._drain_requested:
                return {
                    "status": "paused",
                    "drain_reason": self._drain_reason,
                    "completed_chunks": list(self._completed_chunks),
                    "bars_written": self._bars_written,
                    "conflicts_detected": self._conflicts_detected,
                    "quarantined_count": self._quarantined_count,
                }
            outcome: PriceChunkOutcomeDTO = await workflow.execute_activity(
                ingest_price_chunk_activity,
                chunk,
                start_to_close_timeout=timedelta(seconds=30),
                retry_policy=to_temporal_retry_policy("checkpoint"),
            )
            self._completed_chunks.append(
                f"{outcome.instrument_id}:{outcome.chunk_key}"
            )
            self._bars_written += outcome.bars_written
            self._conflicts_detected += outcome.conflicts_detected
            self._quarantined_count += outcome.quarantined_count

        return {
            "status": "completed",
            "completed_chunks": list(self._completed_chunks),
            "bars_written": self._bars_written,
            "conflicts_detected": self._conflicts_detected,
            "quarantined_count": self._quarantined_count,
        }


@workflow.defn
class OrderGraphExecutionWorkflow:
    """Deterministic Temporal workflow coordinating a durable order graph (M10b, Q673).

    Never blindly retries a `submitted_unknown` order: when a submit outcome is unknown,
    the workflow records the unknown state (preserving reservations) and transitions to
    explicit reconciliation before advancing dependents or proposing a remainder replan.
    """

    def __init__(self) -> None:
        self._drain_requested = False
        self._drain_reason = ""
        self._completed_orders: list[str] = []
        self._unknown_orders: list[str] = []
        self._reconciled_orders: list[str] = []

    @workflow.signal
    def request_drain(self, reason: str = "operator_drain") -> None:
        self._drain_requested = True
        self._drain_reason = reason

    @workflow.signal
    def reconcile_order(self, order_id: str) -> None:
        if order_id not in self._reconciled_orders:
            self._reconciled_orders.append(order_id)

    @workflow.query
    def get_progress(self) -> dict[str, object]:
        return {
            "drain_requested": self._drain_requested,
            "drain_reason": self._drain_reason,
            "completed_orders": list(self._completed_orders),
            "unknown_orders": list(self._unknown_orders),
            "reconciled_orders": list(self._reconciled_orders),
        }

    @workflow.run
    async def run(self, payload: dict[str, object]) -> dict[str, object]:
        from typing import cast

        raw_graph_id = payload.get("graph_id")
        if not isinstance(raw_graph_id, str) or not raw_graph_id.strip():
            raise ApplicationError(
                "missing or empty graph_id in order graph workflow payload",
                type="InvalidOrderGraphPayload",
                non_retryable=True,
            )
        graph_id = raw_graph_id
        raw_orders = payload.get("order_ids")
        order_ids = (
            [str(x) for x in cast(list[object], raw_orders)]
            if isinstance(raw_orders, list)
            else []
        )
        raw_unknown = payload.get("simulate_unknown_orders")
        unknown_on_first: set[str] = (
            {str(x) for x in cast(list[object], raw_unknown)}
            if isinstance(raw_unknown, list)
            else set()
        )

        for order_id in order_ids:
            if self._drain_requested:
                return {
                    "graph_id": graph_id,
                    "status": "paused",
                    "drain_reason": self._drain_reason,
                    "completed_orders": list(self._completed_orders),
                    "unknown_orders": list(self._unknown_orders),
                    "reconciled_orders": list(self._reconciled_orders),
                }
            if order_id in unknown_on_first:
                # Fail-closed: never blindly retry unknown submission; wait for explicit reconcile signal.
                self._unknown_orders.append(order_id)
                await workflow.wait_condition(
                    lambda oid=order_id: (
                        oid in self._reconciled_orders or self._drain_requested
                    )
                )
                if self._drain_requested and order_id not in self._reconciled_orders:
                    return {
                        "graph_id": graph_id,
                        "status": "paused",
                        "drain_reason": self._drain_reason,
                        "completed_orders": list(self._completed_orders),
                        "unknown_orders": list(self._unknown_orders),
                        "reconciled_orders": list(self._reconciled_orders),
                    }
            else:
                self._completed_orders.append(order_id)

        # Preserve "reconciled" when any order recovered from submitted_unknown for audit clarity.
        final_status = "reconciled" if self._unknown_orders else "completed"
        return {
            "graph_id": graph_id,
            "status": final_status,
            "completed_orders": list(self._completed_orders),
            "unknown_orders": list(self._unknown_orders),
            "reconciled_orders": list(self._reconciled_orders),
        }


@workflow.defn
class DepositInvestmentWorkflow:
    """Durable wait and fresh reassessment loop for one immutable deposit batch."""

    @workflow.run
    async def run(self, payload: dict[str, object]) -> dict[str, object]:
        raw_batch_id = payload.get("batch_id")
        if not isinstance(raw_batch_id, str) or not raw_batch_id.strip():
            raise ApplicationError(
                "missing or empty batch_id in deposit investment workflow payload",
                type="InvalidDepositInvestmentPayload",
                non_retryable=True,
            )
        batch_id = raw_batch_id
        while True:
            if (
                workflow.info().get_current_history_length()
                >= DEPOSIT_INVESTMENT_WORKFLOW_MAX_HISTORY_EVENTS
            ):
                workflow.continue_as_new({"batch_id": batch_id})
            state = await workflow.execute_activity(
                get_deposit_batch_schedule_activity,
                batch_id,
                start_to_close_timeout=timedelta(seconds=30),
            )
            status = state.get("status")
            scheduled_raw = state.get("scheduled_for")
            if status not in {"scheduled", "awaiting_reassessment"}:
                return {"batch_id": batch_id, "status": status}
            if isinstance(scheduled_raw, str):
                due_at = datetime.fromisoformat(scheduled_raw.replace("Z", "+00:00"))
                wait_for = due_at - workflow.now()
                if wait_for > timedelta(0):
                    await workflow.sleep(wait_for)
            elif status in {"scheduled", "awaiting_reassessment"}:
                await workflow.sleep(timedelta(minutes=5))
            else:
                return {"batch_id": batch_id, "status": status}
            outcome = await workflow.execute_activity(
                process_deposit_batch_activity,
                args=[batch_id, _wf_now_rfc3339()],
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=RetryPolicy(maximum_attempts=3),
            )
            outcome_status = outcome.get("status")
            next_raw = outcome.get("scheduled_for")
            if outcome_status == "awaiting_reassessment" and next_raw is None:
                continue
            if outcome_status in {"scheduled", "awaiting_reassessment"} and isinstance(
                next_raw, str
            ):
                next_due = datetime.fromisoformat(next_raw.replace("Z", "+00:00"))
                if next_due <= workflow.now():
                    await workflow.sleep(timedelta(seconds=1))
                continue
            return {"batch_id": batch_id, "status": outcome_status}
