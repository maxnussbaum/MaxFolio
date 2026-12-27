import logging
from typing import NoReturn

from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from temporalio import activity
from temporalio.exceptions import ApplicationError

from .db import engine, record
from .degradation import (
    CHECKPOINT_CONFLICT_ERROR_TYPE,
    DISK_HEADROOM_ERROR_TYPE,
    FAILURE_CLASSIFICATION_ERROR_TYPE,
    MEMORY_PRESSURE_ERROR_TYPE,
    STORAGE_UNAVAILABLE_ERROR_TYPE,
    CheckpointConflictError,
    CheckpointDTO,
    CheckpointLookupInputDTO,
    CheckpointWriteInputDTO,
    DiskHeadroomExhaustedError,
    FailureClassificationError,
    GuardCheckInputDTO,
    HealthEvalInputDTO,
    LayeredHealthResponseDTO,
    MemoryPressureError,
    ResourceDecisionDTO,
    StorageUnavailableError,
    SystemResourceProbe,
    UnresolvedFailureDTO,
    UnresolvedFailureInputDTO,
    build_layered_health,
    evaluate_resource_pressure,
    load_latest_checkpoint,
    load_persisted_capabilities,
    persist_capability_health,
    record_unresolved_failure,
    save_checkpoint,
)
from .leases import (
    LEASE_EXPIRED_ERROR_TYPE,
    UNKNOWN_SUBMISSION_ERROR_TYPE,
    LeaseAcquireInputDTO,
    LeaseExpiredError,
    LeaseHeldError,
    LeaseRecordDTO,
    LeaseRenewInputDTO,
    MarkUnknownInputDTO,
    ReconcileInputDTO,
    RecoverCommitInputDTO,
    RecoverCommitResultDTO,
    ReservationConflictError,
    StalePlanError,
    UnknownSubmissionBlockedError,
    acquire_lease,
    commit_with_lease,
    mark_submission_unknown,
    reconcile_lease,
    renew_lease,
)
from .outcomes import IdempotencyConflictError, OutboxConflictError, StaleFenceError
from .reconciliation import (
    RECONCILIATION_BLOCKED_ERROR_TYPE,
    STALE_DATA_ERROR_TYPE,
    DiscrepancyNotFoundError,
    FreshnessActivityInputDTO,
    FreshnessActivityResultDTO,
    OutageIsolationInputDTO,
    ReconciliationBlockedError,
    ReconciliationConflictError,
    ReconciliationError,
    ReconciliationRecoveryInputDTO,
    ReconciliationRunResponse,
    RunReconciliationRequest,
    StaleDataError,
    evaluate_freshness,
    isolate_source_outage,
    run_reconciliation,
)
from .scheduler import (
    CLOCK_DRIFT_ERROR_TYPE,
    SOURCE_OUTAGE_ERROR_TYPE,
    STALE_APPROVAL_ERROR_TYPE,
    CapacityExhaustedError,
    ClockDriftError,
    InvalidRunTransitionError,
    RateLimitExceededError,
    RunTransitionInputDTO,
    ScheduleCycleError,
    ScheduleCycleInputDTO,
    ScheduleCycleOutcomeDTO,
    ScheduledRunDTO,
    SchedulerError,
    SourceOutageError,
    StaleApprovalError,
    materialize_schedule_cycle,
    transition_scheduled_run,
)

_NON_RETRYABLE_ERRORS = (
    LeaseHeldError,
    LeaseExpiredError,
    StalePlanError,
    StaleFenceError,
    UnknownSubmissionBlockedError,
    ReservationConflictError,
    IdempotencyConflictError,
    OutboxConflictError,
    SchedulerError,
    ScheduleCycleError,
    ClockDriftError,
    StaleApprovalError,
    SourceOutageError,
    RateLimitExceededError,
    CapacityExhaustedError,
    InvalidRunTransitionError,
    ReconciliationError,
    ReconciliationBlockedError,
    StaleDataError,
    DiscrepancyNotFoundError,
    ReconciliationConflictError,
    StorageUnavailableError,
    DiskHeadroomExhaustedError,
    MemoryPressureError,
    FailureClassificationError,
    CheckpointConflictError,
)

_ERROR_TYPE_MAP: dict[type[Exception], str] = {
    LeaseExpiredError: LEASE_EXPIRED_ERROR_TYPE,
    UnknownSubmissionBlockedError: UNKNOWN_SUBMISSION_ERROR_TYPE,
    ClockDriftError: CLOCK_DRIFT_ERROR_TYPE,
    StaleApprovalError: STALE_APPROVAL_ERROR_TYPE,
    SourceOutageError: SOURCE_OUTAGE_ERROR_TYPE,
    ReconciliationBlockedError: RECONCILIATION_BLOCKED_ERROR_TYPE,
    StaleDataError: STALE_DATA_ERROR_TYPE,
    StorageUnavailableError: STORAGE_UNAVAILABLE_ERROR_TYPE,
    DiskHeadroomExhaustedError: DISK_HEADROOM_ERROR_TYPE,
    MemoryPressureError: MEMORY_PRESSURE_ERROR_TYPE,
    FailureClassificationError: FAILURE_CLASSIFICATION_ERROR_TYPE,
    CheckpointConflictError: CHECKPOINT_CONFLICT_ERROR_TYPE,
}

_logger = logging.getLogger(__name__)


def _commit_audit_best_effort(session: Session, *, context: str) -> None:
    """Commit a secondary audit event without ever masking the primary domain error.

    Catching ``Exception`` intentionally covers both SQLAlchemy and driver/hook
    failures so the caller's ``ClockDriftError`` or ``StaleApprovalError`` always
    propagates after rolling back the failed commit.
    """
    try:
        session.commit()
    except Exception:
        session.rollback()
        _logger.exception("failed to commit best-effort audit event (%s)", context)


def _raise_typed(exc: Exception) -> NoReturn:
    err_type = _ERROR_TYPE_MAP.get(type(exc), type(exc).__name__)
    raise ApplicationError(
        str(exc),
        type=err_type,
        non_retryable=True,
    ) from exc


@activity.defn
def record_check(key: str) -> str:
    return record(key)


@activity.defn
def acquire_execution_lease(payload: LeaseAcquireInputDTO) -> LeaseRecordDTO:
    try:
        with Session(engine()) as session:
            result = acquire_lease(session, payload)
            session.commit()
            return result
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def renew_execution_lease(payload: LeaseRenewInputDTO) -> LeaseRecordDTO:
    try:
        with Session(engine()) as session:
            result = renew_lease(session, payload)
            session.commit()
            return result
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def mark_execution_unknown(payload: MarkUnknownInputDTO) -> LeaseRecordDTO:
    try:
        with Session(engine()) as session:
            result = mark_submission_unknown(session, payload)
            session.commit()
            return result
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def reconcile_execution_lease(payload: ReconcileInputDTO) -> LeaseRecordDTO:
    try:
        with Session(engine()) as session:
            result = reconcile_lease(session, payload)
            session.commit()
            return result
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def commit_execution_outcome(
    payload: RecoverCommitInputDTO,
) -> RecoverCommitResultDTO:
    try:
        return commit_with_lease(engine(), payload)
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def materialize_scheduled_work(
    payload: ScheduleCycleInputDTO,
) -> ScheduleCycleOutcomeDTO:
    with Session(engine()) as session:
        try:
            result = materialize_schedule_cycle(session, payload)
            session.commit()
            return result
        except _NON_RETRYABLE_ERRORS as exc:
            if isinstance(exc, ClockDriftError):
                # Best-effort commit of clock_drift_blocked audit event; never mask primary error.
                _commit_audit_best_effort(session, context="clock_drift_blocked")
            _raise_typed(exc)


@activity.defn
def transition_scheduled_run_activity(
    payload: RunTransitionInputDTO,
) -> ScheduledRunDTO:
    with Session(engine()) as session:
        try:
            result = transition_scheduled_run(session, payload)
            session.commit()
            return result
        except _NON_RETRYABLE_ERRORS as exc:
            if isinstance(exc, StaleApprovalError):
                # Best-effort commit of approval_rejected audit event; never mask primary error.
                _commit_audit_best_effort(session, context="approval_rejected")
            _raise_typed(exc)


@activity.defn
def run_reconciliation_activity(
    payload: ReconciliationRecoveryInputDTO,
) -> ReconciliationRunResponse:
    if payload.now is None or not payload.now.strip():
        _raise_typed(
            ReconciliationError(
                "run_reconciliation_activity requires deterministic workflow payload.now"
            )
        )
    req = RunReconciliationRequest(
        run_id=payload.workflow_run_id,
        idempotency_key=f"wf-{payload.workflow_run_id}",
        mode=payload.reconciliation_mode,
        now=payload.now,
        snapshot=payload.snapshot,
        policy=payload.policy,
        known_external_trade_ids=payload.known_external_trade_ids,
        pending_plans=payload.pending_plans,
        ledger_balanced=payload.ledger_balanced,
    )
    with Session(engine()) as session:
        try:
            result = run_reconciliation(payload.environment, req, session=session)
            session.commit()
            return result
        except _NON_RETRYABLE_ERRORS as exc:
            _raise_typed(exc)


@activity.defn
def isolate_source_outage_activity(payload: OutageIsolationInputDTO) -> bool:
    with Session(engine()) as session:
        try:
            isolate_source_outage(session, payload)
            session.commit()
            return True
        except _NON_RETRYABLE_ERRORS as exc:
            _raise_typed(exc)


@activity.defn
def evaluate_freshness_activity(
    payload: FreshnessActivityInputDTO,
) -> FreshnessActivityResultDTO:
    try:
        return evaluate_freshness(
            payload.environment,
            payload.decision_type,
            payload.snapshot_as_of,
            payload.now,
        )
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def check_degradation_guard_activity(
    payload: GuardCheckInputDTO,
) -> ResourceDecisionDTO:
    """Evaluate storage writability, disk headroom, memory pressure, and clock drift."""
    try:
        if payload.snapshot_override is not None:
            snapshot = payload.snapshot_override
        else:
            try:
                with Session(engine()) as session:
                    snapshot = SystemResourceProbe(session=session).snapshot()
            except (KeyError, SQLAlchemyError):
                raw = SystemResourceProbe(session=None).snapshot()
                snapshot = raw.model_copy(update={"persistence_writable": False})
        return evaluate_resource_pressure(snapshot, payload.thresholds)
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def load_checkpoint_activity(
    payload: CheckpointLookupInputDTO,
) -> CheckpointDTO | None:
    try:
        with Session(engine()) as session:
            return load_latest_checkpoint(
                session,
                environment=payload.environment,
                workflow_id=payload.workflow_id,
            )
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)


@activity.defn
def save_checkpoint_activity(
    payload: CheckpointWriteInputDTO,
) -> CheckpointDTO:
    with Session(engine()) as session:
        try:
            result = save_checkpoint(session, payload)
            session.commit()
            return result
        except _NON_RETRYABLE_ERRORS as exc:
            session.rollback()
            _raise_typed(exc)


@activity.defn
def record_unresolved_failure_activity(
    payload: UnresolvedFailureInputDTO,
) -> UnresolvedFailureDTO:
    with Session(engine()) as session:
        try:
            result = record_unresolved_failure(session, payload)
            session.commit()
            return result
        except _NON_RETRYABLE_ERRORS as exc:
            session.rollback()
            _raise_typed(exc)


@activity.defn
def evaluate_capability_health_activity(
    payload: HealthEvalInputDTO,
) -> LayeredHealthResponseDTO:
    try:
        with Session(engine()) as session:
            snapshot = (
                payload.snapshot_override
                if payload.snapshot_override is not None
                else SystemResourceProbe(session=session).snapshot()
            )
            decision = evaluate_resource_pressure(snapshot, payload.thresholds)
            persisted_extra = (
                payload.extra_capabilities
                if payload.extra_capabilities
                else load_persisted_capabilities(
                    session, environment=payload.environment
                )
            )
            health = build_layered_health(
                environment=payload.environment,
                resource_decision=decision,
                checked_at=payload.now,
                extra_capabilities=persisted_extra,
            )
            persist_capability_health(session, health)
            session.commit()
            return health
    except (KeyError, SQLAlchemyError):
        raw = SystemResourceProbe(session=None).snapshot()
        snapshot = (
            payload.snapshot_override.model_copy(update={"persistence_writable": False})
            if payload.snapshot_override is not None
            else raw.model_copy(update={"persistence_writable": False})
        )
        decision = evaluate_resource_pressure(snapshot, payload.thresholds)
        return build_layered_health(
            environment=payload.environment,
            resource_decision=decision,
            checked_at=payload.now,
            extra_capabilities=payload.extra_capabilities,
        )
    except _NON_RETRYABLE_ERRORS as exc:
        _raise_typed(exc)
