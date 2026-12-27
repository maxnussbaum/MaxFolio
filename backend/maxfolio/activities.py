import logging
from typing import NoReturn

from sqlalchemy.orm import Session
from temporalio import activity
from temporalio.exceptions import ApplicationError

from .db import engine, record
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
)

_ERROR_TYPE_MAP: dict[type[Exception], str] = {
    LeaseExpiredError: LEASE_EXPIRED_ERROR_TYPE,
    UnknownSubmissionBlockedError: UNKNOWN_SUBMISSION_ERROR_TYPE,
    ClockDriftError: CLOCK_DRIFT_ERROR_TYPE,
    StaleApprovalError: STALE_APPROVAL_ERROR_TYPE,
    SourceOutageError: SOURCE_OUTAGE_ERROR_TYPE,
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
