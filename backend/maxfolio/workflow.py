from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy
from temporalio.exceptions import ActivityError, ApplicationError

with workflow.unsafe.imports_passed_through():
    from .activities import (
        acquire_execution_lease,
        commit_execution_outcome,
        mark_execution_unknown,
        materialize_scheduled_work,
        reconcile_execution_lease,
        record_check,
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
