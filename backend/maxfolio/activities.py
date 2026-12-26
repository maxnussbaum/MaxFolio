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

_NON_RETRYABLE_ERRORS = (
    LeaseHeldError,
    LeaseExpiredError,
    StalePlanError,
    StaleFenceError,
    UnknownSubmissionBlockedError,
    ReservationConflictError,
    IdempotencyConflictError,
    OutboxConflictError,
)

_ERROR_TYPE_MAP: dict[type[Exception], str] = {
    LeaseExpiredError: LEASE_EXPIRED_ERROR_TYPE,
    UnknownSubmissionBlockedError: UNKNOWN_SUBMISSION_ERROR_TYPE,
}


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
