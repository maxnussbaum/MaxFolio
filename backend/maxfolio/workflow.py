from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

with workflow.unsafe.imports_passed_through():
    from .activities import (
        acquire_execution_lease,
        check_degradation_guard_activity,
        commit_execution_outcome,
        evaluate_freshness_activity,
        isolate_source_outage_activity,
        load_checkpoint_activity,
        mark_execution_unknown,
        materialize_scheduled_work,
        reconcile_execution_lease,
        record_check,
        record_unresolved_failure_activity,
        run_reconciliation_activity,
        save_checkpoint_activity,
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
) -> tuple[str | None, FailureClassification]:
    """Return (blocked_reason, classification) for a step under a resource decision."""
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
    return None, "resource_pressure"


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

            blocked_reason, classification = _classify_step_block(
                decision, step.operation_kind
            )

            if blocked_reason is not None:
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
