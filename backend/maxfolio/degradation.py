"""Degraded-service policies, resource probes, checkpoints, and layered health (M04c).

Addresses:
- Q378: Bounded retry policies by operation kind.
- Q379: Deterministic classification and sanitized persistence of unresolved failures.
- Q380 (assumed): Layered health and execution readiness per capability.
- Q381: Fail-closed blocking of side effects when persistence is unavailable.
- Q382: Disk headroom protection.
- Q383: Pausing research workloads under memory pressure.
- Q384: Graceful draining and durable monotonic checkpoints.
- Q385: Clock drift protection (reusing ``scheduler.check_clock_drift``).
- Q439 (assumed): Optional integrations degrade without failing core readiness.
"""

from __future__ import annotations

import hashlib
import os
import re
import shutil
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final, Literal, Protocol

from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from temporalio.common import RetryPolicy

from .db import (
    CapabilityHealthStateRecord,
    DegradationEventRecord,
    UnresolvedFailureRecord,
    WorkflowCheckpointRecord,
)

# Matches maxfolio.scheduler.CLOCK_DRIFT_ERROR_TYPE without importing maxfolio_native
# at module load time so scripts/openapi.py remains runnable without compiling Rust.
_CLOCK_DRIFT_ERROR_NAME: Final[str] = "ClockDriftError"

Environment = Literal["research", "simulated", "shadow", "live"]
OperationKind = Literal[
    "read_only",
    "idempotent_write",
    "checkpoint",
    "side_effect",
    "reconciliation",
    "research",
]
FailureClassification = Literal[
    "transient_exhausted",
    "persistence_loss",
    "resource_pressure",
    "clock_drift",
    "unknown_effect",
    "external_dependency",
    "policy_blocked",
    "manual_intervention",
]
CapabilityState = Literal["healthy", "degraded", "unavailable", "paused"]
CheckpointStatus = Literal["running", "drained", "paused", "completed", "failed"]
DegradationEventType = Literal[
    "checkpoint_saved",
    "drain_requested",
    "workflow_drained",
    "failure_classified",
    "failure_resolved",
    "storage_loss_blocked",
    "disk_headroom_blocked",
    "memory_pressure_paused",
    "clock_drift_blocked",
    "capability_health_changed",
]

MAX_REASON_LEN: Final[int] = 256
_CONTROL_CHAR_RE: Final[re.Pattern[str]] = re.compile(r"[\x00-\x1f\x7f]+")


# ---------------------------------------------------------------------------
# Typed domain exceptions & Temporal ApplicationError names
# ---------------------------------------------------------------------------


class DegradationError(Exception):
    """Base error for degraded-service guards and persistence."""


class StorageUnavailableError(DegradationError):
    """Raised when persistence is unreachable or unwritable (Q381)."""


class DiskHeadroomExhaustedError(DegradationError):
    """Raised when free disk drops below configured headroom thresholds (Q382)."""


class MemoryPressureError(DegradationError):
    """Raised when memory usage requires pausing research workloads (Q383)."""


class FailureClassificationError(DegradationError):
    """Raised when failure recording or resolution invariants fail (Q379)."""


class CheckpointConflictError(DegradationError):
    """Raised when a checkpoint write regresses step_index or conflicts (Q384)."""


STORAGE_UNAVAILABLE_ERROR_TYPE: Final[str] = StorageUnavailableError.__name__
DISK_HEADROOM_ERROR_TYPE: Final[str] = DiskHeadroomExhaustedError.__name__
MEMORY_PRESSURE_ERROR_TYPE: Final[str] = MemoryPressureError.__name__
FAILURE_CLASSIFICATION_ERROR_TYPE: Final[str] = FailureClassificationError.__name__
CHECKPOINT_CONFLICT_ERROR_TYPE: Final[str] = CheckpointConflictError.__name__

_COMMON_NON_RETRYABLE_TYPES: Final[tuple[str, ...]] = (
    STORAGE_UNAVAILABLE_ERROR_TYPE,
    DISK_HEADROOM_ERROR_TYPE,
    MEMORY_PRESSURE_ERROR_TYPE,
    FAILURE_CLASSIFICATION_ERROR_TYPE,
    CHECKPOINT_CONFLICT_ERROR_TYPE,
    _CLOCK_DRIFT_ERROR_NAME,
)


# ---------------------------------------------------------------------------
# Pure DTOs
# ---------------------------------------------------------------------------


class RetryPolicySpecDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    operation_kind: OperationKind
    maximum_attempts: int
    initial_interval_seconds: int
    backoff_coefficient: float
    maximum_interval_seconds: int
    non_retryable_error_types: tuple[str, ...]

    @model_validator(mode="after")
    def _validate_bounds(self) -> RetryPolicySpecDTO:
        if not (1 <= self.maximum_attempts <= 10):
            raise ValueError("maximum_attempts must be between 1 and 10")
        if self.initial_interval_seconds < 1:
            raise ValueError("initial_interval_seconds must be >= 1")
        if self.maximum_interval_seconds < self.initial_interval_seconds:
            raise ValueError(
                "maximum_interval_seconds must be >= initial_interval_seconds"
            )
        if self.backoff_coefficient < 1.0:
            raise ValueError("backoff_coefficient must be >= 1.0")
        return self


_RETRY_POLICIES: Final[dict[OperationKind, RetryPolicySpecDTO]] = {
    "read_only": RetryPolicySpecDTO(
        operation_kind="read_only",
        maximum_attempts=4,
        initial_interval_seconds=1,
        backoff_coefficient=2.0,
        maximum_interval_seconds=15,
        non_retryable_error_types=_COMMON_NON_RETRYABLE_TYPES,
    ),
    "idempotent_write": RetryPolicySpecDTO(
        operation_kind="idempotent_write",
        maximum_attempts=3,
        initial_interval_seconds=1,
        backoff_coefficient=2.0,
        maximum_interval_seconds=20,
        non_retryable_error_types=_COMMON_NON_RETRYABLE_TYPES,
    ),
    "checkpoint": RetryPolicySpecDTO(
        operation_kind="checkpoint",
        maximum_attempts=3,
        initial_interval_seconds=1,
        backoff_coefficient=2.0,
        maximum_interval_seconds=10,
        non_retryable_error_types=_COMMON_NON_RETRYABLE_TYPES,
    ),
    # Side effects must never be blindly retried (Q378 / unknown external effects).
    "side_effect": RetryPolicySpecDTO(
        operation_kind="side_effect",
        maximum_attempts=1,
        initial_interval_seconds=1,
        backoff_coefficient=1.0,
        maximum_interval_seconds=1,
        non_retryable_error_types=_COMMON_NON_RETRYABLE_TYPES,
    ),
    "reconciliation": RetryPolicySpecDTO(
        operation_kind="reconciliation",
        maximum_attempts=3,
        initial_interval_seconds=2,
        backoff_coefficient=2.0,
        maximum_interval_seconds=30,
        non_retryable_error_types=_COMMON_NON_RETRYABLE_TYPES,
    ),
    "research": RetryPolicySpecDTO(
        operation_kind="research",
        maximum_attempts=2,
        initial_interval_seconds=2,
        backoff_coefficient=2.0,
        maximum_interval_seconds=20,
        non_retryable_error_types=_COMMON_NON_RETRYABLE_TYPES,
    ),
}


def get_retry_policy_spec(operation_kind: OperationKind) -> RetryPolicySpecDTO:
    """Return the bounded retry specification for an operation kind (Q378)."""
    return _RETRY_POLICIES[operation_kind]


def to_temporal_retry_policy(operation_kind: OperationKind) -> RetryPolicy:
    """Convert an operation's bounded retry specification into a Temporal RetryPolicy."""
    spec = get_retry_policy_spec(operation_kind)
    return RetryPolicy(
        initial_interval=timedelta(seconds=spec.initial_interval_seconds),
        backoff_coefficient=spec.backoff_coefficient,
        maximum_interval=timedelta(seconds=spec.maximum_interval_seconds),
        maximum_attempts=spec.maximum_attempts,
        non_retryable_error_types=list(spec.non_retryable_error_types),
    )


# ---------------------------------------------------------------------------
# Q379: Failure classification and sanitization
# ---------------------------------------------------------------------------


def sanitize_failure_reason(raw: str) -> str:
    """Collapse control chars/whitespace and cap reason length to 256 chars."""
    cleaned = _CONTROL_CHAR_RE.sub(" ", raw).strip()
    cleaned = " ".join(cleaned.split())
    if not cleaned:
        return "unspecified_failure"
    return cleaned[:MAX_REASON_LEN]


def classify_failure(
    exc: BaseException,
    *,
    operation_kind: OperationKind,
    attempts_exhausted: bool = False,
) -> FailureClassification:
    """Deterministically classify an exception into an unresolved failure category."""
    if isinstance(exc, (StorageUnavailableError, SQLAlchemyError)):
        return "persistence_loss"
    if isinstance(exc, (DiskHeadroomExhaustedError, MemoryPressureError)):
        return "resource_pressure"
    if type(exc).__name__ == _CLOCK_DRIFT_ERROR_NAME:
        return "clock_drift"
    if isinstance(exc, CheckpointConflictError):
        return "policy_blocked"
    if operation_kind == "side_effect":
        return "unknown_effect"
    if attempts_exhausted:
        return "transient_exhausted"
    if isinstance(exc, (TimeoutError, ConnectionError)):
        return "external_dependency"
    return "manual_intervention"


# ---------------------------------------------------------------------------
# Q381, Q382, Q383, Q385: Resource probes and pressure decisions
# ---------------------------------------------------------------------------


class ResourceThresholdsDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    min_disk_free_bytes: int = 1 * 1024**3
    min_disk_free_ratio: float = 0.05
    max_memory_used_ratio: float = 0.85
    max_clock_drift_seconds: int = 30

    @model_validator(mode="after")
    def _validate(self) -> ResourceThresholdsDTO:
        if self.min_disk_free_bytes < 0:
            raise ValueError("min_disk_free_bytes must be >= 0")
        if not (0.0 <= self.min_disk_free_ratio <= 1.0):
            raise ValueError("min_disk_free_ratio must be in [0.0, 1.0]")
        if not (0.0 <= self.max_memory_used_ratio <= 1.0):
            raise ValueError("max_memory_used_ratio must be in [0.0, 1.0]")
        if self.max_clock_drift_seconds < 0:
            raise ValueError("max_clock_drift_seconds must be >= 0")
        return self


class ResourceSnapshotDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    disk_free_bytes: int
    disk_total_bytes: int
    memory_used_ratio: float
    persistence_writable: bool
    clock_processing_time: str
    clock_reference_time: str
    captured_at: str

    @model_validator(mode="after")
    def _validate(self) -> ResourceSnapshotDTO:
        if self.disk_free_bytes < 0 or self.disk_total_bytes <= 0:
            raise ValueError("disk byte counts must be valid positive/non-negative")
        if not (0.0 <= self.memory_used_ratio <= 1.0):
            raise ValueError("memory_used_ratio must be in [0.0, 1.0]")
        return self


class ResourceDecisionDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    allow_effects: bool
    allow_writes: bool
    pause_research: bool
    persistence_state: CapabilityState
    disk_state: CapabilityState
    memory_state: CapabilityState
    clock_state: CapabilityState
    reason_codes: tuple[str, ...]


class ResourceProbe(Protocol):
    """Injectable probe contract for deterministic outage & pressure testing."""

    def snapshot(self) -> ResourceSnapshotDTO: ...


def _read_memory_used_ratio() -> float:
    """Zero-dependency Linux /proc/meminfo reader with conservative fallback."""
    meminfo = Path("/proc/meminfo")
    if meminfo.is_file():
        try:
            values: dict[str, int] = {}
            for line in meminfo.read_text(encoding="utf-8").splitlines():
                parts = line.split(":")
                if len(parts) != 2:
                    continue
                key = parts[0].strip()
                raw_num = parts[1].strip().split()[0]
                if raw_num.isdigit():
                    values[key] = int(raw_num)
            total = values.get("MemTotal", 0)
            available = values.get("MemAvailable", values.get("MemFree", 0))
            if total > 0:
                return max(0.0, min(1.0, (total - available) / total))
        except (OSError, UnicodeDecodeError, ValueError):
            pass

    try:
        page_size = os.sysconf("SC_PAGE_SIZE")
        phys_pages = os.sysconf("SC_PHYS_PAGES")
        avail_pages = os.sysconf("SC_AVPHYS_PAGES")
        total_bytes = page_size * phys_pages
        avail_bytes = page_size * avail_pages
        if total_bytes > 0:
            return max(0.0, min(1.0, (total_bytes - avail_bytes) / total_bytes))
    except (OSError, ValueError):
        pass
    return 0.0


def _now_rfc3339() -> str:
    return datetime.now(tz=UTC).isoformat().replace("+00:00", "Z")


class SystemResourceProbe:
    """Stdlib-only host and persistence probe (no external dependencies).

    When ``reference_time`` is omitted, clock drift compares local UTC time to
    itself (0s drift). Callers with an external trusted clock should supply
    ``reference_time`` explicitly.
    """

    def __init__(
        self,
        *,
        disk_path: str = "/",
        session: Session | None = None,
        reference_time: str | None = None,
    ) -> None:
        self._disk_path = disk_path
        self._session = session
        self._reference_time = reference_time

    def _probe_persistence(self) -> bool:
        if self._session is None:
            return False
        try:
            self._session.execute(text("SELECT 1"))
            return True
        except SQLAlchemyError:
            return False

    def snapshot(self) -> ResourceSnapshotDTO:
        try:
            usage = shutil.disk_usage(self._disk_path)
            disk_free = usage.free
            disk_total = max(usage.total, 1)
        except OSError:
            disk_free = 0
            disk_total = 1
        now = _now_rfc3339()
        return ResourceSnapshotDTO(
            disk_free_bytes=disk_free,
            disk_total_bytes=disk_total,
            memory_used_ratio=_read_memory_used_ratio(),
            persistence_writable=self._probe_persistence(),
            clock_processing_time=now,
            clock_reference_time=self._reference_time or now,
            captured_at=now,
        )


def evaluate_resource_pressure(
    snapshot: ResourceSnapshotDTO,
    thresholds: ResourceThresholdsDTO,
) -> ResourceDecisionDTO:
    """Pure fail-closed evaluation of persistence, disk, memory, and clock drift."""
    reasons: list[str] = []
    allow_effects = True
    allow_writes = True
    pause_research = False

    persistence_state: CapabilityState = "healthy"
    if not snapshot.persistence_writable:
        persistence_state = "unavailable"
        allow_effects = False
        allow_writes = False
        reasons.append("persistence_unwritable")

    disk_state: CapabilityState = "healthy"
    free_ratio = snapshot.disk_free_bytes / snapshot.disk_total_bytes
    if (
        snapshot.disk_free_bytes < thresholds.min_disk_free_bytes
        or free_ratio < thresholds.min_disk_free_ratio
    ):
        disk_state = "unavailable"
        allow_writes = False
        allow_effects = False
        reasons.append("disk_headroom_low")

    memory_state: CapabilityState = "healthy"
    if snapshot.memory_used_ratio >= thresholds.max_memory_used_ratio:
        memory_state = "paused"
        pause_research = True
        reasons.append("memory_pressure")

    clock_state: CapabilityState = "healthy"
    # Deferred import keeps scripts/openapi.py runnable without compiling maxfolio_native.
    from .scheduler import ClockDriftError, check_clock_drift

    try:
        check_clock_drift(
            snapshot.clock_processing_time,
            snapshot.clock_reference_time,
            max_drift_seconds=thresholds.max_clock_drift_seconds,
        )
    except ClockDriftError:
        clock_state = "unavailable"
        allow_effects = False
        reasons.append("clock_drift_exceeded")

    return ResourceDecisionDTO(
        allow_effects=allow_effects,
        allow_writes=allow_writes,
        pause_research=pause_research,
        persistence_state=persistence_state,
        disk_state=disk_state,
        memory_state=memory_state,
        clock_state=clock_state,
        reason_codes=tuple(reasons),
    )


# ---------------------------------------------------------------------------
# Q380, Q439: Layered health and execution readiness
# ---------------------------------------------------------------------------


class CapabilitySpecDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    capability_key: str
    state: CapabilityState
    optional: bool = False
    blocks_execution: bool = False
    reason_code: str | None = None


class CapabilityHealthDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    capability_key: str
    state: CapabilityState
    optional: bool
    blocks_execution: bool
    reason_code: str | None
    last_checked_at: str


class LayeredHealthResponseDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    liveness: bool
    core_readiness: bool
    execution_readiness: bool
    execution_mode: Literal["disabled", "enabled"]
    degraded_capabilities: tuple[str, ...]
    capabilities: tuple[CapabilityHealthDTO, ...]
    reason_codes: tuple[str, ...]
    checked_at: str


def build_layered_health(
    *,
    environment: Environment,
    resource_decision: ResourceDecisionDTO,
    checked_at: str,
    execution_enabled: bool = False,
    extra_capabilities: Sequence[CapabilitySpecDTO] = (),
) -> LayeredHealthResponseDTO:
    """Build layered health separating liveness, core readiness, and execution readiness.

    Optional integrations (Q439) surface in ``degraded_capabilities`` when unhealthy
    without failing ``core_readiness``.
    """
    specs: list[CapabilitySpecDTO] = [
        CapabilitySpecDTO(
            capability_key="database",
            state=resource_decision.persistence_state,
            optional=False,
            blocks_execution=resource_decision.persistence_state != "healthy",
            reason_code="persistence_unwritable"
            if resource_decision.persistence_state != "healthy"
            else None,
        ),
        CapabilitySpecDTO(
            capability_key="disk",
            state=resource_decision.disk_state,
            optional=False,
            blocks_execution=resource_decision.disk_state != "healthy",
            reason_code="disk_headroom_low"
            if resource_decision.disk_state != "healthy"
            else None,
        ),
        CapabilitySpecDTO(
            capability_key="memory",
            state=resource_decision.memory_state,
            optional=False,
            blocks_execution=False,
            reason_code="memory_pressure"
            if resource_decision.memory_state != "healthy"
            else None,
        ),
        CapabilitySpecDTO(
            capability_key="clock",
            state=resource_decision.clock_state,
            optional=False,
            blocks_execution=resource_decision.clock_state != "healthy",
            reason_code="clock_drift_exceeded"
            if resource_decision.clock_state != "healthy"
            else None,
        ),
        CapabilitySpecDTO(
            capability_key="research_worker",
            state="paused" if resource_decision.pause_research else "healthy",
            optional=True,
            blocks_execution=False,
            reason_code="memory_pressure" if resource_decision.pause_research else None,
        ),
    ]
    builtin_keys = {spec.capability_key for spec in specs}
    seen_extra: set[str] = set()
    deduped_extra: list[CapabilitySpecDTO] = []
    for spec in extra_capabilities:
        if spec.capability_key in builtin_keys or spec.capability_key in seen_extra:
            continue
        seen_extra.add(spec.capability_key)
        deduped_extra.append(spec)
    specs.extend(deduped_extra)

    capabilities = tuple(
        CapabilityHealthDTO(
            capability_key=spec.capability_key,
            state=spec.state,
            optional=spec.optional,
            blocks_execution=spec.blocks_execution,
            reason_code=spec.reason_code,
            last_checked_at=checked_at,
        )
        for spec in specs
    )
    degraded = tuple(c.capability_key for c in capabilities if c.state != "healthy")
    core_ok = all(c.state != "unavailable" for c in capabilities if not c.optional)
    exec_ok = (
        execution_enabled
        and resource_decision.allow_effects
        and resource_decision.allow_writes
        and core_ok
        and all(not (c.blocks_execution and c.state != "healthy") for c in capabilities)
    )

    reason_codes = list(resource_decision.reason_codes)
    for spec in deduped_extra:
        if spec.state != "healthy" and spec.reason_code:
            reason_codes.append(spec.reason_code)

    return LayeredHealthResponseDTO(
        environment=environment,
        liveness=True,
        core_readiness=core_ok,
        execution_readiness=exec_ok,
        execution_mode="enabled" if execution_enabled else "disabled",
        degraded_capabilities=degraded,
        capabilities=capabilities,
        reason_codes=tuple(dict.fromkeys(reason_codes)),
        checked_at=checked_at,
    )


# ---------------------------------------------------------------------------
# Checkpoint & unresolved-failure DTOs and activity IO payloads
# ---------------------------------------------------------------------------


class CheckpointDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    workflow_id: str
    step_index: int
    cursor_key: str
    completed_steps: tuple[str, ...]
    drain_requested: bool
    status: CheckpointStatus
    fencing_token: int
    updated_at: str


class CheckpointLookupInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    workflow_id: str


class CheckpointWriteInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    workflow_id: str
    step_index: int
    cursor_key: str
    completed_steps: tuple[str, ...]
    drain_requested: bool
    status: CheckpointStatus
    fencing_token: int = 0
    now: str


class UnresolvedFailureDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    failure_id: str
    workflow_id: str
    operation_kind: OperationKind
    classification: FailureClassification
    retry_attempts: int
    sanitized_reason: str
    resolved: bool
    resolution_note: str | None
    occurred_at: str
    resolved_at: str | None


class UnresolvedFailureInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    failure_id: str
    workflow_id: str
    operation_kind: OperationKind
    classification: FailureClassification
    retry_attempts: int = 0
    sanitized_reason: str
    now: str


class GuardCheckInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    operation_kind: OperationKind
    now: str
    thresholds: ResourceThresholdsDTO = ResourceThresholdsDTO()
    snapshot_override: ResourceSnapshotDTO | None = None


class HealthEvalInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    now: str
    thresholds: ResourceThresholdsDTO = ResourceThresholdsDTO()
    snapshot_override: ResourceSnapshotDTO | None = None
    extra_capabilities: tuple[CapabilitySpecDTO, ...] = ()


class ResilientStepDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    step_key: str
    operation_kind: OperationKind


class ResilientWorkflowInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    workflow_id: str
    steps: tuple[ResilientStepDTO, ...]
    thresholds: ResourceThresholdsDTO = ResourceThresholdsDTO()
    fencing_token: int = 0


class ResilientWorkflowOutcomeDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    workflow_id: str
    status: CheckpointStatus
    last_step_index: int
    completed_steps: tuple[str, ...]
    drain_requested: bool
    blocked_reason: str | None = None


# ---------------------------------------------------------------------------
# SQLAlchemy persistence helpers
# ---------------------------------------------------------------------------


def _parse_utc(raw: str) -> datetime:
    dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _format_utc(dt: datetime) -> str:
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _make_event_id(prefix: str, *parts: str) -> str:
    digest = hashlib.sha256("\x1f".join(parts).encode("utf-8")).hexdigest()[:32]
    return f"{prefix}-{digest}"


def _record_event(
    session: Session,
    *,
    environment: Environment,
    event_id: str,
    event_type: DegradationEventType,
    now_dt: datetime,
    capability_key: str | None = None,
    workflow_id: str | None = None,
    detail: dict[str, object] | None = None,
) -> None:
    if len(event_id) > 128:
        raise DegradationError(f"event_id exceeds 128 characters: {len(event_id)}")
    existing = session.get(DegradationEventRecord, (environment, event_id))
    if existing is not None:
        return
    session.add(
        DegradationEventRecord(
            environment=environment,
            event_id=event_id,
            event_type=event_type,
            capability_key=capability_key,
            workflow_id=workflow_id,
            detail=detail or {},
            recorded_at=now_dt,
        )
    )


def _narrow_checkpoint_status(value: str) -> CheckpointStatus:
    if value == "running":
        return "running"
    if value == "drained":
        return "drained"
    if value == "paused":
        return "paused"
    if value == "completed":
        return "completed"
    if value == "failed":
        return "failed"
    raise CheckpointConflictError(f"invalid checkpoint status in DB: {value!r}")


def _narrow_env(value: str) -> Environment:
    if value == "research":
        return "research"
    if value == "simulated":
        return "simulated"
    if value == "shadow":
        return "shadow"
    if value == "live":
        return "live"
    raise DegradationError(f"invalid environment in DB: {value!r}")


def _narrow_op_kind(value: str) -> OperationKind:
    if value == "read_only":
        return "read_only"
    if value == "idempotent_write":
        return "idempotent_write"
    if value == "checkpoint":
        return "checkpoint"
    if value == "side_effect":
        return "side_effect"
    if value == "reconciliation":
        return "reconciliation"
    if value == "research":
        return "research"
    raise FailureClassificationError(f"invalid operation_kind in DB: {value!r}")


def _narrow_classification(value: str) -> FailureClassification:
    if value == "transient_exhausted":
        return "transient_exhausted"
    if value == "persistence_loss":
        return "persistence_loss"
    if value == "resource_pressure":
        return "resource_pressure"
    if value == "clock_drift":
        return "clock_drift"
    if value == "unknown_effect":
        return "unknown_effect"
    if value == "external_dependency":
        return "external_dependency"
    if value == "policy_blocked":
        return "policy_blocked"
    if value == "manual_intervention":
        return "manual_intervention"
    raise FailureClassificationError(f"invalid classification in DB: {value!r}")


def _narrow_cap_state(value: str) -> CapabilityState:
    if value == "healthy":
        return "healthy"
    if value == "degraded":
        return "degraded"
    if value == "unavailable":
        return "unavailable"
    if value == "paused":
        return "paused"
    raise DegradationError(f"invalid capability state in DB: {value!r}")


def _checkpoint_to_dto(row: WorkflowCheckpointRecord) -> CheckpointDTO:
    return CheckpointDTO(
        environment=_narrow_env(row.environment),
        workflow_id=row.workflow_id,
        step_index=row.step_index,
        cursor_key=row.cursor_key,
        completed_steps=tuple(row.completed_steps),
        drain_requested=row.drain_requested,
        status=_narrow_checkpoint_status(row.status),
        fencing_token=row.fencing_token,
        updated_at=_format_utc(row.updated_at),
    )


def load_latest_checkpoint(
    session: Session,
    *,
    environment: Environment,
    workflow_id: str,
) -> CheckpointDTO | None:
    row = session.get(WorkflowCheckpointRecord, (environment, workflow_id))
    return _checkpoint_to_dto(row) if row is not None else None


def save_checkpoint(
    session: Session,
    payload: CheckpointWriteInputDTO,
) -> CheckpointDTO:
    """Persist a workflow checkpoint, rejecting step_index and fencing_token regressions."""
    if payload.step_index < 0:
        raise CheckpointConflictError("step_index must be >= 0")
    if payload.fencing_token < 0:
        raise CheckpointConflictError("fencing_token must be >= 0")

    now_dt = _parse_utc(payload.now)
    event_type: DegradationEventType = (
        "workflow_drained" if payload.status == "drained" else "checkpoint_saved"
    )
    event_id = _make_event_id(
        "cp",
        payload.workflow_id,
        str(payload.step_index),
        payload.cursor_key,
        payload.status,
        str(payload.fencing_token),
        "1" if payload.drain_requested else "0",
        payload.now,
    )
    try:
        with session.begin_nested():
            row = session.execute(
                select(WorkflowCheckpointRecord)
                .where(
                    WorkflowCheckpointRecord.environment == payload.environment,
                    WorkflowCheckpointRecord.workflow_id == payload.workflow_id,
                )
                .with_for_update()
            ).scalar_one_or_none()
            if row is None:
                row = WorkflowCheckpointRecord(
                    environment=payload.environment,
                    workflow_id=payload.workflow_id,
                    step_index=payload.step_index,
                    cursor_key=payload.cursor_key,
                    completed_steps=list(payload.completed_steps),
                    drain_requested=payload.drain_requested,
                    status=payload.status,
                    fencing_token=payload.fencing_token,
                    created_at=now_dt,
                    updated_at=now_dt,
                )
                session.add(row)
            else:
                if payload.fencing_token < row.fencing_token:
                    raise CheckpointConflictError(
                        f"stale fencing_token rejected for {payload.workflow_id}: "
                        f"{payload.fencing_token} < {row.fencing_token}"
                    )
                if payload.step_index < row.step_index:
                    raise CheckpointConflictError(
                        f"checkpoint regression rejected for {payload.workflow_id}: "
                        f"{payload.step_index} < {row.step_index}"
                    )
                row.step_index = payload.step_index
                row.cursor_key = payload.cursor_key
                row.completed_steps = list(payload.completed_steps)
                row.drain_requested = payload.drain_requested
                row.status = payload.status
                row.fencing_token = payload.fencing_token
                row.updated_at = now_dt

            _record_event(
                session,
                environment=payload.environment,
                event_id=event_id,
                event_type=event_type,
                now_dt=now_dt,
                workflow_id=payload.workflow_id,
                detail={
                    "step_index": payload.step_index,
                    "cursor_key": payload.cursor_key,
                    "status": payload.status,
                    "fencing_token": payload.fencing_token,
                    "drain_requested": payload.drain_requested,
                },
            )
            session.flush()
    except IntegrityError as exc:
        raise CheckpointConflictError(
            f"concurrent checkpoint conflict for {payload.environment}/{payload.workflow_id}"
        ) from exc
    return _checkpoint_to_dto(row)


def _failure_to_dto(row: UnresolvedFailureRecord) -> UnresolvedFailureDTO:
    return UnresolvedFailureDTO(
        environment=_narrow_env(row.environment),
        failure_id=row.failure_id,
        workflow_id=row.workflow_id,
        operation_kind=_narrow_op_kind(row.operation_kind),
        classification=_narrow_classification(row.classification),
        retry_attempts=row.retry_attempts,
        sanitized_reason=row.sanitized_reason,
        resolved=row.resolved,
        resolution_note=row.resolution_note,
        occurred_at=_format_utc(row.occurred_at),
        resolved_at=_format_utc(row.resolved_at) if row.resolved_at else None,
    )


def _assert_failure_matches(
    existing: UnresolvedFailureRecord,
    payload: UnresolvedFailureInputDTO,
    sanitized: str,
    retries: int,
) -> None:
    if (
        existing.workflow_id != payload.workflow_id
        or existing.operation_kind != payload.operation_kind
        or existing.classification != payload.classification
        or existing.retry_attempts != retries
        or existing.sanitized_reason != sanitized
    ):
        raise FailureClassificationError(
            f"idempotency conflict for failure {payload.environment}/{payload.failure_id}"
        )


def record_unresolved_failure(
    session: Session,
    payload: UnresolvedFailureInputDTO,
) -> UnresolvedFailureDTO:
    now_dt = _parse_utc(payload.now)
    sanitized = sanitize_failure_reason(payload.sanitized_reason)
    retries = max(0, payload.retry_attempts)
    existing = session.execute(
        select(UnresolvedFailureRecord)
        .where(
            UnresolvedFailureRecord.environment == payload.environment,
            UnresolvedFailureRecord.failure_id == payload.failure_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if existing is not None:
        _assert_failure_matches(existing, payload, sanitized, retries)
        return _failure_to_dto(existing)

    event_id = _make_event_id("fail", payload.environment, payload.failure_id)
    row = UnresolvedFailureRecord(
        environment=payload.environment,
        failure_id=payload.failure_id,
        workflow_id=payload.workflow_id,
        operation_kind=payload.operation_kind,
        classification=payload.classification,
        retry_attempts=retries,
        sanitized_reason=sanitized,
        resolved=False,
        resolution_note=None,
        occurred_at=now_dt,
        resolved_at=None,
    )
    try:
        with session.begin_nested():
            session.add(row)
            _record_event(
                session,
                environment=payload.environment,
                event_id=event_id,
                event_type="failure_classified",
                now_dt=now_dt,
                workflow_id=payload.workflow_id,
                detail={
                    "failure_id": payload.failure_id,
                    "classification": payload.classification,
                    "operation_kind": payload.operation_kind,
                    "retry_attempts": retries,
                },
            )
            session.flush()
    except IntegrityError as exc:
        raced = session.get(
            UnresolvedFailureRecord, (payload.environment, payload.failure_id)
        )
        if raced is not None:
            _assert_failure_matches(raced, payload, sanitized, retries)
            return _failure_to_dto(raced)
        raise FailureClassificationError(
            f"concurrent failure record conflict for {payload.environment}/{payload.failure_id}"
        ) from exc
    return _failure_to_dto(row)


def list_unresolved_failures(
    session: Session,
    *,
    environment: Environment,
    include_resolved: bool = False,
) -> tuple[UnresolvedFailureDTO, ...]:
    stmt = select(UnresolvedFailureRecord).where(
        UnresolvedFailureRecord.environment == environment
    )
    if not include_resolved:
        stmt = stmt.where(UnresolvedFailureRecord.resolved.is_(False))
    stmt = stmt.order_by(
        UnresolvedFailureRecord.occurred_at.desc(),
        UnresolvedFailureRecord.failure_id.desc(),
    )
    rows = session.scalars(stmt).all()
    return tuple(_failure_to_dto(r) for r in rows)


def resolve_failure(
    session: Session,
    *,
    environment: Environment,
    failure_id: str,
    note: str,
    now: str,
) -> UnresolvedFailureDTO:
    sanitized_note = sanitize_failure_reason(note)
    row = session.execute(
        select(UnresolvedFailureRecord)
        .where(
            UnresolvedFailureRecord.environment == environment,
            UnresolvedFailureRecord.failure_id == failure_id,
        )
        .with_for_update()
    ).scalar_one_or_none()
    if row is None:
        raise FailureClassificationError(
            f"unresolved failure not found: {environment}/{failure_id}"
        )
    if row.resolved:
        if row.resolution_note != sanitized_note:
            raise FailureClassificationError(
                f"failure already resolved with different note: {environment}/{failure_id}"
            )
        return _failure_to_dto(row)

    now_dt = _parse_utc(now)
    row.resolved = True
    row.resolution_note = sanitized_note
    row.resolved_at = now_dt
    try:
        with session.begin_nested():
            _record_event(
                session,
                environment=environment,
                event_id=_make_event_id("resolve", environment, failure_id),
                event_type="failure_resolved",
                now_dt=now_dt,
                workflow_id=row.workflow_id,
                detail={"failure_id": failure_id},
            )
            session.flush()
    except IntegrityError as exc:
        raise FailureClassificationError(
            f"concurrent resolution conflict for {environment}/{failure_id}"
        ) from exc
    return _failure_to_dto(row)


def persist_capability_health(
    session: Session,
    health: LayeredHealthResponseDTO,
) -> None:
    checked_dt = _parse_utc(health.checked_at)
    for cap in health.capabilities:
        try:
            with session.begin_nested():
                row = session.execute(
                    select(CapabilityHealthStateRecord)
                    .where(
                        CapabilityHealthStateRecord.environment == health.environment,
                        CapabilityHealthStateRecord.capability_key
                        == cap.capability_key,
                    )
                    .with_for_update()
                ).scalar_one_or_none()
                if row is None:
                    session.add(
                        CapabilityHealthStateRecord(
                            environment=health.environment,
                            capability_key=cap.capability_key,
                            state=cap.state,
                            optional=cap.optional,
                            blocks_execution=cap.blocks_execution,
                            reason_code=cap.reason_code,
                            last_checked_at=checked_dt,
                            updated_at=checked_dt,
                        )
                    )
                else:
                    row.state = cap.state
                    row.optional = cap.optional
                    row.blocks_execution = cap.blocks_execution
                    row.reason_code = cap.reason_code
                    row.last_checked_at = checked_dt
                    row.updated_at = checked_dt
                session.flush()
        except IntegrityError as exc:
            raise DegradationError(
                f"concurrent capability health update conflict for "
                f"{health.environment}/{cap.capability_key}"
            ) from exc


def load_persisted_capabilities(
    session: Session,
    *,
    environment: Environment,
) -> tuple[CapabilitySpecDTO, ...]:
    stmt = select(CapabilityHealthStateRecord).where(
        CapabilityHealthStateRecord.environment == environment
    )
    rows = session.scalars(stmt).all()
    return tuple(
        CapabilitySpecDTO(
            capability_key=r.capability_key,
            state=_narrow_cap_state(r.state),
            optional=r.optional,
            blocks_execution=r.blocks_execution,
            reason_code=r.reason_code,
        )
        for r in rows
    )
