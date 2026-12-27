"""Policy-driven work scheduling, DAG validation, rate limits, and clock drift (M04b)."""

from __future__ import annotations

import hashlib
import logging
import re
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Final, Literal, Self

from maxfolio_native import Timestamp
from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import ScheduledRun, ScheduleEvent, SchedulePolicy, SourceHealthState
from maxfolio.outcomes import ExecutionEnvironment, constraint_name

TaskKind = Literal[
    "data_backfill",
    "research",
    "order_execution",
    "recovery_check",
    "analytics",
]
TriggerKind = Literal["interval", "calendar", "event_trigger", "dependency"]
IngestionMode = Literal["polling", "streaming", "recovery_check"]
MissedRunPolicy = Literal["backfill_all", "coalesce_latest", "reassess_fresh", "skip"]
TaskPriority = Literal["critical", "high", "normal", "research"]
HealthState = Literal["healthy", "degraded", "outage"]
RunStatus = Literal[
    "pending",
    "running",
    "completed",
    "skipped_unchanged",
    "skipped_missed",
    "coalesced",
    "awaiting_reassessment",
    "blocked_outage",
    "rate_limited",
    "failed",
]
ScheduleEventType = Literal[
    "policy_upserted",
    "run_materialized",
    "run_coalesced",
    "run_skipped_unchanged",
    "run_skipped_missed",
    "run_reassessment_required",
    "run_blocked_outage",
    "run_rate_limited",
    "run_started",
    "run_completed",
    "run_failed",
    "clock_drift_blocked",
    "approval_rejected",
    "source_health_changed",
]
DispatchDecision = Literal[
    "dispatch",
    "defer_capacity",
    "defer_rate_limit",
    "skip_not_pending",
]

_HH_MM_RE: Final[re.Pattern[str]] = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
_PRIORITY_RANK: Final[dict[TaskPriority, int]] = {
    "critical": 0,
    "high": 1,
    "normal": 2,
    "research": 3,
}
_ALLOWED_TRANSITIONS: Final[dict[RunStatus, frozenset[RunStatus]]] = {
    "pending": frozenset(
        {"running", "blocked_outage", "rate_limited", "skipped_unchanged", "failed"}
    ),
    "awaiting_reassessment": frozenset({"pending", "running", "failed"}),
    "blocked_outage": frozenset({"pending", "awaiting_reassessment", "failed"}),
    "rate_limited": frozenset({"pending", "running", "failed"}),
    "running": frozenset({"completed", "failed"}),
    "completed": frozenset(),
    "skipped_unchanged": frozenset(),
    "skipped_missed": frozenset(),
    "coalesced": frozenset(),
    "failed": frozenset({"pending"}),
}
MAX_SLOTS_PER_WINDOW: Final[int] = 10_000
STATUS_EVENT_MAP: Final[dict[RunStatus, ScheduleEventType]] = {
    "pending": "run_materialized",
    "running": "run_started",
    "completed": "run_completed",
    "skipped_unchanged": "run_skipped_unchanged",
    "skipped_missed": "run_skipped_missed",
    "coalesced": "run_coalesced",
    "awaiting_reassessment": "run_reassessment_required",
    "blocked_outage": "run_blocked_outage",
    "rate_limited": "run_rate_limited",
    "failed": "run_failed",
}
_logger = logging.getLogger(__name__)


class SchedulerError(ValueError):
    """Base error for policy-driven work scheduling operations."""


class ScheduleCycleError(SchedulerError):
    """Raised when a task dependency graph contains a cycle or unknown upstream."""


class ClockDriftError(SchedulerError):
    """Raised when processing time drifts from the reference clock beyond tolerance."""


class StaleApprovalError(SchedulerError):
    """Raised when a run attempts to dispatch using a stale or mismatched approval."""


class SourceOutageError(SchedulerError):
    """Raised when work requiring a healthy source is attempted during an outage."""


class RateLimitExceededError(SchedulerError):
    """Raised when a rate-limit budget is exhausted."""


class CapacityExhaustedError(SchedulerError):
    """Raised when concurrency capacity (or critical reservation) is exhausted."""


class InvalidRunTransitionError(SchedulerError):
    """Raised on illegal scheduled_run state-machine transitions."""


CLOCK_DRIFT_ERROR_TYPE: Final[str] = ClockDriftError.__name__
STALE_APPROVAL_ERROR_TYPE: Final[str] = StaleApprovalError.__name__
SOURCE_OUTAGE_ERROR_TYPE: Final[str] = SourceOutageError.__name__


def _require_nonempty(value: str, field_name: str, *, max_len: int) -> str:
    stripped = value.strip()
    if not stripped:
        raise ValueError(f"{field_name} must be non-empty")
    if len(stripped) > max_len:
        raise ValueError(f"{field_name} exceeds max length {max_len}")
    return stripped


def _canonical_ts(raw: str) -> str:
    return Timestamp(raw).to_rfc3339()


def _parse_utc(raw: str) -> datetime:
    canonical = _canonical_ts(raw)
    return datetime.fromisoformat(canonical.replace("Z", "+00:00")).astimezone(UTC)


def _format_utc(value: datetime) -> str:
    utc = (
        value.astimezone(UTC) if value.tzinfo is not None else value.replace(tzinfo=UTC)
    )
    return Timestamp(utc.isoformat().replace("+00:00", "Z")).to_rfc3339()


def _validate_sha256_or_none(value: str | None, field_name: str) -> str | None:
    if value is None:
        return None
    stripped = value.strip().lower()
    if len(stripped) != 64 or any(c not in "0123456789abcdef" for c in stripped):
        raise ValueError(f"{field_name} must be a 64-character hex SHA-256 digest")
    return stripped


def _require_sha256(value: str, field_name: str) -> str:
    stripped = value.strip().lower()
    if len(stripped) != 64 or any(c not in "0123456789abcdef" for c in stripped):
        raise ValueError(f"{field_name} must be a 64-character hex SHA-256 digest")
    return stripped


def _stable_run_id(environment: str, task_key: str, slot_key: str) -> str:
    digest = hashlib.sha256(
        f"{environment}\0{task_key}\0{slot_key}".encode()
    ).hexdigest()[:24]
    return f"srun-{digest}"


def _stable_event_id(prefix: str, key: str) -> str:
    digest = hashlib.sha256(f"{prefix}\0{key}".encode()).hexdigest()[:24]
    return f"sev-{digest}"


# ---------------------------------------------------------------------------
# Strict versioned Pydantic v2 DTOs (Q373)
# ---------------------------------------------------------------------------


class SchedulePolicyDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    task_key: str
    policy_version: int = 1
    task_kind: TaskKind
    trigger_kind: TriggerKind
    ingestion_mode: IngestionMode
    missed_run_policy: MissedRunPolicy
    priority: TaskPriority
    interval_seconds: int | None = None
    calendar_times_utc: tuple[str, ...] = ()
    depends_on_tasks: tuple[str, ...] = ()
    source_key: str | None = None
    decision_type: str | None = None
    max_staleness_seconds: int | None = None
    max_backfill_runs: int = 100
    max_clock_drift_seconds: int = 5
    rate_limit_bucket: str | None = None
    rate_limit_per_window: int | None = None
    rate_limit_window_seconds: int | None = None
    enabled: bool = True

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "task_key",
            _require_nonempty(self.task_key, "task_key", max_len=128),
        )
        if self.policy_version < 1:
            raise ValueError("policy_version must be >= 1")
        if self.trigger_kind == "interval":
            if self.interval_seconds is None or self.interval_seconds < 1:
                raise ValueError(
                    "interval_seconds must be >= 1 when trigger_kind is 'interval'"
                )
        elif self.interval_seconds is not None and self.interval_seconds < 1:
            raise ValueError("interval_seconds must be >= 1")

        if self.trigger_kind == "calendar":
            if not self.calendar_times_utc:
                raise ValueError(
                    "calendar_times_utc must be non-empty when trigger_kind is 'calendar'"
                )
        validated_times: list[str] = []
        for raw_time in self.calendar_times_utc:
            cleaned = raw_time.strip()
            if not _HH_MM_RE.match(cleaned):
                raise ValueError(
                    f"calendar time must be in UTC HH:MM format: {raw_time!r}"
                )
            validated_times.append(cleaned)
        object.__setattr__(
            self, "calendar_times_utc", tuple(sorted(set(validated_times)))
        )

        validated_deps = tuple(
            sorted(
                {
                    _require_nonempty(dep, "depends_on_tasks[]", max_len=128)
                    for dep in self.depends_on_tasks
                }
            )
        )
        object.__setattr__(self, "depends_on_tasks", validated_deps)

        if self.source_key is not None:
            object.__setattr__(
                self,
                "source_key",
                _require_nonempty(self.source_key, "source_key", max_len=128),
            )
        if self.decision_type is not None:
            object.__setattr__(
                self,
                "decision_type",
                _require_nonempty(self.decision_type, "decision_type", max_len=64),
            )
        if self.max_staleness_seconds is not None and self.max_staleness_seconds < 0:
            raise ValueError("max_staleness_seconds must be >= 0")
        if self.max_backfill_runs < 1 or self.max_backfill_runs > 10_000:
            raise ValueError("max_backfill_runs must be between 1 and 10000")
        if self.max_clock_drift_seconds < 0:
            raise ValueError("max_clock_drift_seconds must be >= 0")

        rate_limit_fields = (
            self.rate_limit_bucket,
            self.rate_limit_per_window,
            self.rate_limit_window_seconds,
        )
        if any(f is not None for f in rate_limit_fields) and not all(
            f is not None for f in rate_limit_fields
        ):
            raise ValueError(
                "rate_limit_bucket, rate_limit_per_window, and "
                "rate_limit_window_seconds must all be set together or all be None"
            )
        if self.rate_limit_per_window is not None and self.rate_limit_per_window < 1:
            raise ValueError("rate_limit_per_window must be >= 1")
        if (
            self.rate_limit_window_seconds is not None
            and self.rate_limit_window_seconds < 1
        ):
            raise ValueError("rate_limit_window_seconds must be >= 1")
        if self.rate_limit_bucket is not None:
            object.__setattr__(
                self,
                "rate_limit_bucket",
                _require_nonempty(
                    self.rate_limit_bucket, "rate_limit_bucket", max_len=128
                ),
            )
        return self


class SourceHealthDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    source_key: str
    health_state: HealthState
    last_success_at: str | None = None
    last_error: str | None = None
    stale_analytics_marked: bool = False

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self,
            "source_key",
            _require_nonempty(self.source_key, "source_key", max_len=128),
        )
        if self.last_success_at is not None:
            object.__setattr__(
                self, "last_success_at", _canonical_ts(self.last_success_at)
            )
        if self.last_error is not None:
            object.__setattr__(self, "last_error", self.last_error.strip()[:256])
        return self


class CapacityBudgetDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    max_concurrent_total: int
    reserved_critical_slots: int = 0

    @model_validator(mode="after")
    def _validate(self) -> Self:
        if self.max_concurrent_total < 1:
            raise ValueError("max_concurrent_total must be >= 1")
        if self.reserved_critical_slots < 0:
            raise ValueError("reserved_critical_slots must be >= 0")
        if self.reserved_critical_slots > self.max_concurrent_total:
            raise ValueError("reserved_critical_slots must be <= max_concurrent_total")
        return self


class PlannedRunDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    task_key: str
    policy_version: int
    slot_key: str
    scheduled_for: str
    task_kind: TaskKind
    missed_run_policy: MissedRunPolicy
    priority: TaskPriority
    status: RunStatus
    input_fingerprint: str | None = None
    approval_hash: str | None = None
    coalesced_slots: tuple[str, ...] = ()
    stale_analytics: bool = False
    stale_approval_rejected: bool = False
    detail: dict[str, object] = {}


class ScheduledRunDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    run_id: str
    environment: ExecutionEnvironment
    task_key: str
    policy_version: int
    slot_key: str
    scheduled_for: str
    task_kind: TaskKind
    missed_run_policy: MissedRunPolicy
    priority: TaskPriority
    status: RunStatus
    input_fingerprint: str | None
    approval_hash: str | None
    coalesced_slots: tuple[str, ...]
    stale_analytics: bool
    stale_approval_rejected: bool
    created_at: str
    updated_at: str


class DispatchDecisionDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    task_key: str
    slot_key: str
    priority: TaskPriority
    decision: DispatchDecision
    reason: str


class ScheduleCycleInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    window_start: str
    window_end: str
    processing_time: str
    reference_time: str
    max_clock_drift_seconds: int = 5
    cycle_id: str
    reconciled_after_downtime: bool = False
    data_known_at_by_source: dict[str, str] = {}
    input_fingerprints: dict[str, str] = {}
    prior_approval_hashes: dict[str, str] = {}

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(self, "window_start", _canonical_ts(self.window_start))
        object.__setattr__(self, "window_end", _canonical_ts(self.window_end))
        if _parse_utc(self.window_end) < _parse_utc(self.window_start):
            raise ValueError("window_end must be >= window_start")
        object.__setattr__(self, "processing_time", _canonical_ts(self.processing_time))
        object.__setattr__(self, "reference_time", _canonical_ts(self.reference_time))
        if self.max_clock_drift_seconds < 0:
            raise ValueError("max_clock_drift_seconds must be >= 0")
        object.__setattr__(
            self,
            "cycle_id",
            _require_nonempty(self.cycle_id, "cycle_id", max_len=128),
        )
        canonical_known = {
            _require_nonempty(k, "data_known_at_by_source key", max_len=128): (
                _canonical_ts(v)
            )
            for k, v in self.data_known_at_by_source.items()
        }
        object.__setattr__(self, "data_known_at_by_source", canonical_known)
        validated_fps: dict[str, str] = {}
        for k, v in self.input_fingerprints.items():
            key = _require_nonempty(k, "input_fingerprints key", max_len=128)
            validated_fps[key] = _require_sha256(v, "input_fingerprints value")
        object.__setattr__(self, "input_fingerprints", validated_fps)
        validated_approvals: dict[str, str] = {}
        for k, v in self.prior_approval_hashes.items():
            key = _require_nonempty(k, "prior_approval_hashes key", max_len=128)
            validated_approvals[key] = _require_sha256(v, "prior_approval_hashes value")
        object.__setattr__(self, "prior_approval_hashes", validated_approvals)
        return self


class ScheduleCycleOutcomeDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    cycle_id: str
    materialized_run_ids: tuple[str, ...]
    backfill_count: int
    coalesced_count: int
    reassessment_count: int
    skipped_unchanged_count: int
    skipped_missed_count: int
    blocked_outage_count: int
    clock_drift_blocked: bool = False
    recovery_check_triggered: bool = False


class RunTransitionInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    schema_version: Literal[1] = 1
    environment: ExecutionEnvironment
    run_id: str
    target_status: RunStatus
    now: str
    event_id: str
    approval_hash: str | None = None
    expected_fresh_approval_hash: str | None = None
    reason: str = ""

    @model_validator(mode="after")
    def _validate(self) -> Self:
        object.__setattr__(
            self, "run_id", _require_nonempty(self.run_id, "run_id", max_len=128)
        )
        object.__setattr__(self, "now", _canonical_ts(self.now))
        object.__setattr__(
            self, "event_id", _require_nonempty(self.event_id, "event_id", max_len=128)
        )
        object.__setattr__(
            self,
            "approval_hash",
            _validate_sha256_or_none(self.approval_hash, "approval_hash"),
        )
        object.__setattr__(
            self,
            "expected_fresh_approval_hash",
            _validate_sha256_or_none(
                self.expected_fresh_approval_hash, "expected_fresh_approval_hash"
            ),
        )
        object.__setattr__(self, "reason", self.reason.strip()[:256])
        return self


# ---------------------------------------------------------------------------
# Pure deterministic policy engine (Q120-Q123, Q370-Q376, Q385)
# ---------------------------------------------------------------------------


def check_clock_drift(
    processing_time: str,
    reference_time: str,
    *,
    max_drift_seconds: int,
) -> float:
    """Validate that processing_time is within max_drift_seconds of reference_time."""
    if max_drift_seconds < 0:
        raise ValueError("max_drift_seconds must be >= 0")
    proc_dt = _parse_utc(processing_time)
    ref_dt = _parse_utc(reference_time)
    drift_seconds = abs((proc_dt - ref_dt).total_seconds())
    if drift_seconds > float(max_drift_seconds):
        raise ClockDriftError(
            f"clock drift {drift_seconds:.3f}s exceeds max_drift_seconds={max_drift_seconds}"
        )
    return drift_seconds


def validate_dependency_graph(
    policies: Sequence[SchedulePolicyDTO],
) -> tuple[SchedulePolicyDTO, ...]:
    """Validate DAG acyclicity and upstream references, returning canonical order."""
    by_key: dict[str, SchedulePolicyDTO] = {}
    for pol in policies:
        if pol.task_key in by_key:
            raise ScheduleCycleError(f"duplicate task_key in graph: {pol.task_key!r}")
        by_key[pol.task_key] = pol

    for pol in by_key.values():
        for dep in pol.depends_on_tasks:
            if dep == pol.task_key:
                raise ScheduleCycleError(f"self-dependency cycle on {pol.task_key!r}")
            if dep not in by_key:
                raise ScheduleCycleError(
                    f"task {pol.task_key!r} depends on unknown upstream {dep!r}"
                )

    visiting: set[str] = set()
    visited: set[str] = set()
    ordered: list[SchedulePolicyDTO] = []

    def _visit(key: str) -> None:
        if key in visited:
            return
        if key in visiting:
            raise ScheduleCycleError(f"dependency cycle detected involving {key!r}")
        visiting.add(key)
        for dep in by_key[key].depends_on_tasks:
            _visit(dep)
        visiting.remove(key)
        visited.add(key)
        ordered.append(by_key[key])

    for key in sorted(by_key):
        _visit(key)

    return tuple(ordered)


def generate_due_slots(
    policy: SchedulePolicyDTO,
    window_start: str,
    window_end: str,
) -> tuple[str, ...]:
    """Generate deterministic UTC RFC 3339 due slots within [window_start, window_end]."""
    start_dt = _parse_utc(window_start)
    end_dt = _parse_utc(window_end)
    if end_dt < start_dt:
        return ()

    if policy.trigger_kind == "interval":
        if policy.interval_seconds is None:
            raise ValueError("interval_seconds must be set for interval trigger")
        step = timedelta(seconds=policy.interval_seconds)
        slots: list[str] = []
        cursor = start_dt
        while cursor <= end_dt:
            if len(slots) >= MAX_SLOTS_PER_WINDOW:
                raise ValueError(
                    f"interval slot count exceeds MAX_SLOTS_PER_WINDOW={MAX_SLOTS_PER_WINDOW}"
                )
            slots.append(_format_utc(cursor))
            cursor += step
        return tuple(slots)

    if policy.trigger_kind == "calendar":
        slots = []
        start_day = start_dt.date()
        end_day = end_dt.date()
        day = start_day
        while day <= end_day:
            for hh_mm in policy.calendar_times_utc:
                hour_s, min_s = hh_mm.split(":")
                candidate = datetime(
                    day.year,
                    day.month,
                    day.day,
                    int(hour_s),
                    int(min_s),
                    tzinfo=UTC,
                )
                if start_dt <= candidate <= end_dt:
                    if len(slots) >= MAX_SLOTS_PER_WINDOW:
                        raise ValueError(
                            f"calendar slot count exceeds MAX_SLOTS_PER_WINDOW={MAX_SLOTS_PER_WINDOW}"
                        )
                    slots.append(_format_utc(candidate))
            day += timedelta(days=1)
        return tuple(slots)

    # event_trigger / dependency tasks materialize on the window_end slot when active.
    return (_format_utc(end_dt),)


def _evaluate_freshness_and_outage(
    policy: SchedulePolicyDTO,
    *,
    source_health: Mapping[str, SourceHealthDTO],
    data_known_at_by_source: Mapping[str, str],
    now: str,
) -> tuple[bool, bool]:
    """Return (is_outage_blocked, is_stale) for a policy."""
    outage_blocked = False
    stale = False

    if policy.source_key is not None:
        health = source_health.get(policy.source_key)
        if health is not None and health.health_state in {"degraded", "outage"}:
            outage_blocked = True
            stale = True

        if policy.max_staleness_seconds is not None:
            known_at = data_known_at_by_source.get(policy.source_key)
            if known_at is None:
                stale = True
            else:
                age = (_parse_utc(now) - _parse_utc(known_at)).total_seconds()
                if age > float(policy.max_staleness_seconds):
                    stale = True

    return outage_blocked, stale


def preview_schedule_runs(
    policies: Sequence[SchedulePolicyDTO],
    *,
    last_completed_by_task: Mapping[str, str],
    window_start: str,
    window_end: str,
    source_health: Mapping[str, SourceHealthDTO],
    now: str,
    data_known_at_by_source: Mapping[str, str],
    input_fingerprints: Mapping[str, str],
    prior_fingerprints: Mapping[str, str],
    prior_approval_hashes: Mapping[str, str],
) -> tuple[PlannedRunDTO, ...]:
    """Pure deterministic schedule preview without database mutation (Q376).

    Validates structural DAG acyclicity and emits runs in canonical topological
    order; runtime upstream completion gating is enforced by the dispatcher.
    """
    ordered = validate_dependency_graph(policies)
    planned: list[PlannedRunDTO] = []

    for pol in ordered:
        if not pol.enabled:
            continue

        all_slots = generate_due_slots(pol, window_start, window_end)
        last_done = last_completed_by_task.get(pol.task_key)
        if last_done is not None:
            last_done_dt = _parse_utc(last_done)
            due_slots = tuple(s for s in all_slots if _parse_utc(s) > last_done_dt)
        else:
            due_slots = all_slots

        if not due_slots:
            continue

        outage_blocked, is_stale = _evaluate_freshness_and_outage(
            pol,
            source_health=source_health,
            data_known_at_by_source=data_known_at_by_source,
            now=now,
        )
        curr_fp = input_fingerprints.get(pol.task_key)
        prev_fp = prior_fingerprints.get(pol.task_key)
        unchanged = curr_fp is not None and prev_fp is not None and curr_fp == prev_fp
        has_prior_approval = pol.task_key in prior_approval_hashes

        if pol.missed_run_policy == "backfill_all":
            bounded = due_slots[-pol.max_backfill_runs :]
            for slot in bounded:
                status: RunStatus = "pending"
                if outage_blocked:
                    status = "blocked_outage"
                elif unchanged:
                    status = "skipped_unchanged"
                planned.append(
                    PlannedRunDTO(
                        environment=pol.environment,
                        task_key=pol.task_key,
                        policy_version=pol.policy_version,
                        slot_key=slot,
                        scheduled_for=slot,
                        task_kind=pol.task_kind,
                        missed_run_policy=pol.missed_run_policy,
                        priority=pol.priority,
                        status=status,
                        input_fingerprint=curr_fp,
                        approval_hash=None,
                        coalesced_slots=(),
                        stale_analytics=is_stale,
                        stale_approval_rejected=False,
                        detail={
                            "ingestion_mode": pol.ingestion_mode,
                            "trigger_kind": pol.trigger_kind,
                        },
                    )
                )
            continue

        latest_slot = due_slots[-1]
        earlier_slots = due_slots[:-1]
        stale_approval_rejected = False

        if pol.missed_run_policy == "skip":
            # Single due slot is an on-time run; multiple due slots skip missed downtime windows.
            status = "skipped_missed" if len(due_slots) > 1 else "pending"
            if status == "pending" and outage_blocked:
                status = "blocked_outage"
            elif status == "pending" and unchanged:
                status = "skipped_unchanged"
        elif pol.missed_run_policy == "reassess_fresh":
            missed_multiple = len(due_slots) > 1
            if missed_multiple or is_stale or has_prior_approval:
                status = "awaiting_reassessment"
                stale_approval_rejected = has_prior_approval and (
                    missed_multiple or is_stale
                )
            elif outage_blocked:
                status = "blocked_outage"
            elif unchanged:
                status = "skipped_unchanged"
            else:
                status = "pending"
        else:
            # coalesce_latest
            if outage_blocked:
                status = "blocked_outage"
            elif unchanged:
                status = "skipped_unchanged"
            else:
                status = "pending"

        planned.append(
            PlannedRunDTO(
                environment=pol.environment,
                task_key=pol.task_key,
                policy_version=pol.policy_version,
                slot_key=latest_slot,
                scheduled_for=latest_slot,
                task_kind=pol.task_kind,
                missed_run_policy=pol.missed_run_policy,
                priority=pol.priority,
                status=status,
                input_fingerprint=curr_fp,
                # Never carry forward prior approvals onto materialized runs.
                approval_hash=None,
                coalesced_slots=earlier_slots,
                stale_analytics=is_stale,
                stale_approval_rejected=stale_approval_rejected,
                detail={
                    "ingestion_mode": pol.ingestion_mode,
                    "trigger_kind": pol.trigger_kind,
                    "decision_type": pol.decision_type,
                },
            )
        )

    return tuple(planned)


def allocate_dispatch_batch(
    planned_runs: Sequence[PlannedRunDTO],
    *,
    policies_by_key: Mapping[str, SchedulePolicyDTO],
    budget: CapacityBudgetDTO,
    running_critical: int,
    running_non_critical: int,
    bucket_window_counts: Mapping[str, int],
) -> tuple[DispatchDecisionDTO, ...]:
    """Allocate dispatch slots enforcing critical reservation and rate limits (Q121, Q372)."""
    if running_critical < 0 or running_non_critical < 0:
        raise ValueError("running counts must be >= 0")

    non_critical_cap = budget.max_concurrent_total - budget.reserved_critical_slots
    curr_crit = running_critical
    curr_non_crit = running_non_critical
    bucket_counts = dict(bucket_window_counts)

    sorted_runs = sorted(
        planned_runs,
        key=lambda r: (_PRIORITY_RANK[r.priority], r.scheduled_for, r.task_key),
    )

    decisions: list[DispatchDecisionDTO] = []
    for run in sorted_runs:
        if run.status != "pending":
            decisions.append(
                DispatchDecisionDTO(
                    task_key=run.task_key,
                    slot_key=run.slot_key,
                    priority=run.priority,
                    decision="skip_not_pending",
                    reason=f"status={run.status}",
                )
            )
            continue

        total_running = curr_crit + curr_non_crit
        if run.priority == "critical":
            if total_running >= budget.max_concurrent_total:
                decisions.append(
                    DispatchDecisionDTO(
                        task_key=run.task_key,
                        slot_key=run.slot_key,
                        priority=run.priority,
                        decision="defer_capacity",
                        reason="total_capacity_exhausted",
                    )
                )
                continue
        elif (
            curr_non_crit >= non_critical_cap
            or total_running >= budget.max_concurrent_total
        ):
            decisions.append(
                DispatchDecisionDTO(
                    task_key=run.task_key,
                    slot_key=run.slot_key,
                    priority=run.priority,
                    decision="defer_capacity",
                    reason="reserved_critical_capacity",
                )
            )
            continue

        pol = policies_by_key.get(run.task_key)
        if pol is None:
            raise SchedulerError(
                f"missing policy for pending task {run.task_key!r} during dispatch allocation"
            )
        bucket = pol.rate_limit_bucket
        limit = pol.rate_limit_per_window
        if bucket is not None and limit is not None:
            if bucket_counts.get(bucket, 0) >= limit:
                decisions.append(
                    DispatchDecisionDTO(
                        task_key=run.task_key,
                        slot_key=run.slot_key,
                        priority=run.priority,
                        decision="defer_rate_limit",
                        reason=f"bucket={bucket} limit={limit}",
                    )
                )
                continue

        if run.priority == "critical":
            curr_crit += 1
        else:
            curr_non_crit += 1

        if bucket is not None:
            bucket_counts[bucket] = bucket_counts.get(bucket, 0) + 1

        decisions.append(
            DispatchDecisionDTO(
                task_key=run.task_key,
                slot_key=run.slot_key,
                priority=run.priority,
                decision="dispatch",
                reason="admitted",
            )
        )

    return tuple(decisions)


# ---------------------------------------------------------------------------
# PostgreSQL persistence helpers (Q376, Q377, Q385)
# ---------------------------------------------------------------------------


def _narrow_env(value: str) -> ExecutionEnvironment:
    if value == "research":
        return "research"
    if value == "simulated":
        return "simulated"
    if value == "shadow":
        return "shadow"
    if value == "live":
        return "live"
    raise SchedulerError(f"invalid environment in database row: {value!r}")


def _narrow_task_kind(value: str) -> TaskKind:
    if value == "data_backfill":
        return "data_backfill"
    if value == "research":
        return "research"
    if value == "order_execution":
        return "order_execution"
    if value == "recovery_check":
        return "recovery_check"
    if value == "analytics":
        return "analytics"
    raise SchedulerError(f"invalid task_kind in database row: {value!r}")


def _narrow_trigger_kind(value: str) -> TriggerKind:
    if value == "interval":
        return "interval"
    if value == "calendar":
        return "calendar"
    if value == "event_trigger":
        return "event_trigger"
    if value == "dependency":
        return "dependency"
    raise SchedulerError(f"invalid trigger_kind in database row: {value!r}")


def _narrow_ingestion_mode(value: str) -> IngestionMode:
    if value == "polling":
        return "polling"
    if value == "streaming":
        return "streaming"
    if value == "recovery_check":
        return "recovery_check"
    raise SchedulerError(f"invalid ingestion_mode in database row: {value!r}")


def _narrow_missed_run_policy(value: str) -> MissedRunPolicy:
    if value == "backfill_all":
        return "backfill_all"
    if value == "coalesce_latest":
        return "coalesce_latest"
    if value == "reassess_fresh":
        return "reassess_fresh"
    if value == "skip":
        return "skip"
    raise SchedulerError(f"invalid missed_run_policy in database row: {value!r}")


def _narrow_priority(value: str) -> TaskPriority:
    if value == "critical":
        return "critical"
    if value == "high":
        return "high"
    if value == "normal":
        return "normal"
    if value == "research":
        return "research"
    raise SchedulerError(f"invalid priority in database row: {value!r}")


def _narrow_health_state(value: str) -> HealthState:
    if value == "healthy":
        return "healthy"
    if value == "degraded":
        return "degraded"
    if value == "outage":
        return "outage"
    raise SchedulerError(f"invalid health_state in database row: {value!r}")


def _narrow_run_status(value: str) -> RunStatus:
    if value == "pending":
        return "pending"
    if value == "running":
        return "running"
    if value == "completed":
        return "completed"
    if value == "skipped_unchanged":
        return "skipped_unchanged"
    if value == "skipped_missed":
        return "skipped_missed"
    if value == "coalesced":
        return "coalesced"
    if value == "awaiting_reassessment":
        return "awaiting_reassessment"
    if value == "blocked_outage":
        return "blocked_outage"
    if value == "rate_limited":
        return "rate_limited"
    if value == "failed":
        return "failed"
    raise SchedulerError(f"invalid run status in database row: {value!r}")


def _row_to_policy_dto(row: SchedulePolicy) -> SchedulePolicyDTO:
    return SchedulePolicyDTO(
        environment=_narrow_env(row.environment),
        task_key=row.task_key,
        policy_version=row.policy_version,
        task_kind=_narrow_task_kind(row.task_kind),
        trigger_kind=_narrow_trigger_kind(row.trigger_kind),
        ingestion_mode=_narrow_ingestion_mode(row.ingestion_mode),
        missed_run_policy=_narrow_missed_run_policy(row.missed_run_policy),
        priority=_narrow_priority(row.priority),
        interval_seconds=row.interval_seconds,
        calendar_times_utc=tuple(row.calendar_times_utc),
        depends_on_tasks=tuple(row.depends_on_tasks),
        source_key=row.source_key,
        decision_type=row.decision_type,
        max_staleness_seconds=row.max_staleness_seconds,
        max_backfill_runs=row.max_backfill_runs,
        max_clock_drift_seconds=row.max_clock_drift_seconds,
        rate_limit_bucket=row.rate_limit_bucket,
        rate_limit_per_window=row.rate_limit_per_window,
        rate_limit_window_seconds=row.rate_limit_window_seconds,
        enabled=row.enabled,
    )


def _row_to_health_dto(row: SourceHealthState) -> SourceHealthDTO:
    return SourceHealthDTO(
        environment=_narrow_env(row.environment),
        source_key=row.source_key,
        health_state=_narrow_health_state(row.health_state),
        last_success_at=(
            _format_utc(row.last_success_at)
            if row.last_success_at is not None
            else None
        ),
        last_error=row.last_error,
        stale_analytics_marked=row.stale_analytics_marked,
    )


def _row_to_run_dto(row: ScheduledRun) -> ScheduledRunDTO:
    return ScheduledRunDTO(
        run_id=row.run_id,
        environment=_narrow_env(row.environment),
        task_key=row.task_key,
        policy_version=row.policy_version,
        slot_key=row.slot_key,
        scheduled_for=_format_utc(row.scheduled_for),
        task_kind=_narrow_task_kind(row.task_kind),
        missed_run_policy=_narrow_missed_run_policy(row.missed_run_policy),
        priority=_narrow_priority(row.priority),
        status=_narrow_run_status(row.status),
        input_fingerprint=row.input_fingerprint,
        approval_hash=row.approval_hash,
        coalesced_slots=tuple(row.coalesced_slots),
        stale_analytics=row.stale_analytics,
        stale_approval_rejected=row.stale_approval_rejected,
        created_at=_format_utc(row.created_at),
        updated_at=_format_utc(row.updated_at),
    )


def _env_advisory_lock_key(environment: ExecutionEnvironment) -> int:
    digest = hashlib.sha256(f"maxfolio:scheduler:{environment}".encode()).digest()
    return int.from_bytes(digest[:8], byteorder="big", signed=True)


def _append_event(
    session: Session,
    *,
    event_id: str,
    environment: ExecutionEnvironment,
    task_key: str,
    run_id: str | None,
    event_type: ScheduleEventType,
    detail: Mapping[str, object],
    recorded_at: datetime,
) -> None:
    detail_dict = dict(detail)
    existing = session.get(ScheduleEvent, event_id)
    if existing is not None:
        if (
            existing.environment != environment
            or existing.task_key != task_key
            or existing.run_id != run_id
            or existing.event_type != event_type
            or existing.detail != detail_dict
        ):
            raise SchedulerError(
                f"event_id collision with conflicting payload: {event_id!r}"
            )
        return
    try:
        with session.begin_nested():
            session.add(
                ScheduleEvent(
                    event_id=event_id,
                    environment=environment,
                    task_key=task_key,
                    run_id=run_id,
                    event_type=event_type,
                    detail=detail_dict,
                    recorded_at=recorded_at,
                )
            )
            session.flush()
    except IntegrityError as exc:
        raced = session.get(ScheduleEvent, event_id)
        if raced is None:
            raise
        if (
            raced.environment != environment
            or raced.task_key != task_key
            or raced.run_id != run_id
            or raced.event_type != event_type
            or raced.detail != detail_dict
        ):
            raise SchedulerError(
                f"event_id collision with conflicting payload: {event_id!r}"
            ) from exc


def upsert_schedule_policy(
    session: Session,
    policy: SchedulePolicyDTO,
    *,
    now: str,
    event_id: str,
) -> int:
    """Insert or update a schedule policy, bumping policy_version and checking DAG."""
    now_dt = _parse_utc(now)
    # Serialize DAG validation and policy_version bumps per environment to prevent
    # concurrent A->B / B->A inserts from forming a cycle under READ COMMITTED.
    session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": _env_advisory_lock_key(policy.environment)},
    )
    existing_rows = session.scalars(
        select(SchedulePolicy).where(SchedulePolicy.environment == policy.environment)
    ).all()
    sibling_dtos = [
        _row_to_policy_dto(r) for r in existing_rows if r.task_key != policy.task_key
    ]
    validate_dependency_graph([*sibling_dtos, policy])

    existing = session.scalars(
        select(SchedulePolicy)
        .where(
            SchedulePolicy.environment == policy.environment,
            SchedulePolicy.task_key == policy.task_key,
        )
        .with_for_update()
    ).first()
    if existing is None:
        new_version = 1
        session.add(
            SchedulePolicy(
                environment=policy.environment,
                task_key=policy.task_key,
                policy_version=new_version,
                task_kind=policy.task_kind,
                trigger_kind=policy.trigger_kind,
                ingestion_mode=policy.ingestion_mode,
                missed_run_policy=policy.missed_run_policy,
                priority=policy.priority,
                interval_seconds=policy.interval_seconds,
                calendar_times_utc=list(policy.calendar_times_utc),
                depends_on_tasks=list(policy.depends_on_tasks),
                source_key=policy.source_key,
                decision_type=policy.decision_type,
                max_staleness_seconds=policy.max_staleness_seconds,
                max_backfill_runs=policy.max_backfill_runs,
                max_clock_drift_seconds=policy.max_clock_drift_seconds,
                rate_limit_bucket=policy.rate_limit_bucket,
                rate_limit_per_window=policy.rate_limit_per_window,
                rate_limit_window_seconds=policy.rate_limit_window_seconds,
                enabled=policy.enabled,
                updated_at=now_dt,
            )
        )
    else:
        new_version = existing.policy_version + 1
        existing.policy_version = new_version
        existing.task_kind = policy.task_kind
        existing.trigger_kind = policy.trigger_kind
        existing.ingestion_mode = policy.ingestion_mode
        existing.missed_run_policy = policy.missed_run_policy
        existing.priority = policy.priority
        existing.interval_seconds = policy.interval_seconds
        existing.calendar_times_utc = list(policy.calendar_times_utc)
        existing.depends_on_tasks = list(policy.depends_on_tasks)
        existing.source_key = policy.source_key
        existing.decision_type = policy.decision_type
        existing.max_staleness_seconds = policy.max_staleness_seconds
        existing.max_backfill_runs = policy.max_backfill_runs
        existing.max_clock_drift_seconds = policy.max_clock_drift_seconds
        existing.rate_limit_bucket = policy.rate_limit_bucket
        existing.rate_limit_per_window = policy.rate_limit_per_window
        existing.rate_limit_window_seconds = policy.rate_limit_window_seconds
        existing.enabled = policy.enabled
        existing.updated_at = now_dt

    _append_event(
        session,
        event_id=event_id,
        environment=policy.environment,
        task_key=policy.task_key,
        run_id=None,
        event_type="policy_upserted",
        detail={"policy_version": new_version, "task_kind": policy.task_kind},
        recorded_at=now_dt,
    )
    session.flush()
    return new_version


def set_source_health(
    session: Session,
    health: SourceHealthDTO,
    *,
    now: str,
    event_id: str,
) -> SourceHealthDTO:
    """Persist source health state and mark stale analytics on outage/degradation."""
    now_dt = _parse_utc(now)
    stale_flag = health.stale_analytics_marked or health.health_state in {
        "degraded",
        "outage",
    }
    last_success_dt = (
        _parse_utc(health.last_success_at)
        if health.last_success_at is not None
        else None
    )

    existing = session.scalars(
        select(SourceHealthState)
        .where(
            SourceHealthState.environment == health.environment,
            SourceHealthState.source_key == health.source_key,
        )
        .with_for_update()
    ).first()
    if existing is None:
        try:
            with session.begin_nested():
                existing = SourceHealthState(
                    environment=health.environment,
                    source_key=health.source_key,
                    health_state=health.health_state,
                    last_success_at=last_success_dt,
                    last_error=health.last_error,
                    stale_analytics_marked=stale_flag,
                    updated_at=now_dt,
                )
                session.add(existing)
                session.flush()
        except IntegrityError:
            existing = session.scalars(
                select(SourceHealthState)
                .where(
                    SourceHealthState.environment == health.environment,
                    SourceHealthState.source_key == health.source_key,
                )
                .with_for_update()
            ).one()
            existing.health_state = health.health_state
            existing.last_success_at = last_success_dt
            existing.last_error = health.last_error
            existing.stale_analytics_marked = stale_flag
            existing.updated_at = now_dt
    else:
        existing.health_state = health.health_state
        existing.last_success_at = last_success_dt
        existing.last_error = health.last_error
        existing.stale_analytics_marked = stale_flag
        existing.updated_at = now_dt

    _append_event(
        session,
        event_id=event_id,
        environment=health.environment,
        task_key=f"source:{health.source_key}",
        run_id=None,
        event_type="source_health_changed",
        detail={
            "health_state": health.health_state,
            "stale_analytics_marked": stale_flag,
        },
        recorded_at=now_dt,
    )
    session.flush()
    return _row_to_health_dto(existing)


def get_schedule_preview(
    session: Session,
    *,
    environment: ExecutionEnvironment,
    window_start: str,
    window_end: str,
    now: str,
    data_known_at_by_source: Mapping[str, str] | None = None,
    input_fingerprints: Mapping[str, str] | None = None,
    prior_approval_hashes: Mapping[str, str] | None = None,
) -> tuple[PlannedRunDTO, ...]:
    """Read-only schedule preview backed by persisted policies and history (Q376)."""
    policy_rows = session.scalars(
        select(SchedulePolicy).where(SchedulePolicy.environment == environment)
    ).all()
    policies = [_row_to_policy_dto(r) for r in policy_rows]

    health_rows = session.scalars(
        select(SourceHealthState).where(SourceHealthState.environment == environment)
    ).all()
    health_map = {r.source_key: _row_to_health_dto(r) for r in health_rows}

    completed_rows = session.scalars(
        select(ScheduledRun)
        .where(
            ScheduledRun.environment == environment,
            ScheduledRun.status == "completed",
        )
        .order_by(ScheduledRun.scheduled_for.asc())
    ).all()
    last_completed: dict[str, str] = {}
    prior_fps: dict[str, str] = {}
    for row in completed_rows:
        last_completed[row.task_key] = _format_utc(row.scheduled_for)
        if row.input_fingerprint is not None:
            prior_fps[row.task_key] = row.input_fingerprint

    return preview_schedule_runs(
        policies,
        last_completed_by_task=last_completed,
        window_start=window_start,
        window_end=window_end,
        source_health=health_map,
        now=now,
        data_known_at_by_source=data_known_at_by_source or {},
        input_fingerprints=input_fingerprints or {},
        prior_fingerprints=prior_fps,
        prior_approval_hashes=prior_approval_hashes or {},
    )


def materialize_schedule_cycle(
    session: Session,
    payload: ScheduleCycleInputDTO,
) -> ScheduleCycleOutcomeDTO:
    """Validate clock drift and idempotently materialize planned runs (Q371, Q377, Q385).

    Strictly additive for existing ``(environment, task_key, slot_key)`` runs so replay
    never overwrites progressed states. On clock-drift failure, appends a
    ``clock_drift_blocked`` event and raises ``ClockDriftError`` (converted to
    ``clock_drift_blocked=True`` by ``ScheduledPolicyWorkflow``).
    """
    now_dt = _parse_utc(payload.processing_time)
    session.execute(
        text("SELECT pg_advisory_xact_lock(:key)"),
        {"key": _env_advisory_lock_key(payload.environment)},
    )
    try:
        check_clock_drift(
            payload.processing_time,
            payload.reference_time,
            max_drift_seconds=payload.max_clock_drift_seconds,
        )
    except ClockDriftError as exc:
        try:
            _append_event(
                session,
                event_id=_stable_event_id("drift", payload.cycle_id),
                environment=payload.environment,
                task_key="__scheduler__",
                run_id=None,
                event_type="clock_drift_blocked",
                detail={"reason": str(exc), "cycle_id": payload.cycle_id},
                recorded_at=now_dt,
            )
            session.flush()
        except Exception:
            _logger.exception(
                "failed to append best-effort clock_drift_blocked event for cycle %s",
                payload.cycle_id,
            )
        raise

    planned = get_schedule_preview(
        session,
        environment=payload.environment,
        window_start=payload.window_start,
        window_end=payload.window_end,
        now=payload.processing_time,
        data_known_at_by_source=payload.data_known_at_by_source,
        input_fingerprints=payload.input_fingerprints,
        prior_approval_hashes=payload.prior_approval_hashes,
    )

    run_ids: list[str] = []
    backfill_count = 0
    coalesced_count = 0
    reassessment_count = 0
    skipped_unchanged_count = 0
    skipped_missed_count = 0
    blocked_outage_count = 0

    for item in planned:
        run_id = _stable_run_id(item.environment, item.task_key, item.slot_key)
        run_ids.append(run_id)
        existing = session.get(ScheduledRun, run_id)
        if existing is None:
            inserted = False
            try:
                with session.begin_nested():
                    session.add(
                        ScheduledRun(
                            run_id=run_id,
                            environment=item.environment,
                            task_key=item.task_key,
                            policy_version=item.policy_version,
                            slot_key=item.slot_key,
                            scheduled_for=_parse_utc(item.scheduled_for),
                            task_kind=item.task_kind,
                            missed_run_policy=item.missed_run_policy,
                            priority=item.priority,
                            status=item.status,
                            input_fingerprint=item.input_fingerprint,
                            approval_hash=item.approval_hash,
                            coalesced_slots=list(item.coalesced_slots),
                            stale_analytics=item.stale_analytics,
                            stale_approval_rejected=item.stale_approval_rejected,
                            detail=dict(item.detail),
                            created_at=now_dt,
                            updated_at=now_dt,
                        )
                    )
                    session.flush()
                    inserted = True
            except IntegrityError as exc:
                cname = constraint_name(exc)
                if cname not in {
                    "scheduled_runs_pkey",
                    "uq_scheduled_runs_env_task_slot",
                }:
                    raise
                inserted = False

            if inserted:
                event_type: ScheduleEventType = "run_materialized"
                if item.status == "awaiting_reassessment":
                    event_type = "run_reassessment_required"
                elif item.status == "skipped_unchanged":
                    event_type = "run_skipped_unchanged"
                elif item.status == "skipped_missed":
                    event_type = "run_skipped_missed"
                elif item.status == "blocked_outage":
                    event_type = "run_blocked_outage"
                elif item.coalesced_slots:
                    event_type = "run_coalesced"
                _append_event(
                    session,
                    event_id=_stable_event_id("mat", run_id),
                    environment=item.environment,
                    task_key=item.task_key,
                    run_id=run_id,
                    event_type=event_type,
                    detail={
                        "status": item.status,
                        "coalesced_count": len(item.coalesced_slots),
                        "stale_approval_rejected": item.stale_approval_rejected,
                        "stale_analytics": item.stale_analytics,
                    },
                    recorded_at=now_dt,
                )

        if item.missed_run_policy == "backfill_all":
            backfill_count += 1
        coalesced_count += len(item.coalesced_slots)
        if item.status == "awaiting_reassessment":
            reassessment_count += 1
        elif item.status == "skipped_unchanged":
            skipped_unchanged_count += 1
        elif item.status == "skipped_missed":
            skipped_missed_count += 1
        elif item.status == "blocked_outage":
            blocked_outage_count += 1

    session.flush()
    return ScheduleCycleOutcomeDTO(
        environment=payload.environment,
        cycle_id=payload.cycle_id,
        materialized_run_ids=tuple(run_ids),
        backfill_count=backfill_count,
        coalesced_count=coalesced_count,
        reassessment_count=reassessment_count,
        skipped_unchanged_count=skipped_unchanged_count,
        skipped_missed_count=skipped_missed_count,
        blocked_outage_count=blocked_outage_count,
        clock_drift_blocked=False,
        recovery_check_triggered=payload.reconciled_after_downtime,
    )


def validate_approval_for_transition(
    *,
    current_status: RunStatus,
    missed_run_policy: MissedRunPolicy,
    target_status: RunStatus,
    approval_hash: str | None,
    expected_fresh_approval_hash: str | None,
) -> str | None:
    """Return a rejection reason if approval is missing/unverified/stale, else None."""
    requires_fresh = target_status == "running" and (
        current_status == "awaiting_reassessment"
        or missed_run_policy == "reassess_fresh"
    )
    if requires_fresh:
        if approval_hash is None or expected_fresh_approval_hash is None:
            return "fresh_approval_required"
        if approval_hash != expected_fresh_approval_hash:
            return "stale_approval_mismatch"
        return None
    if approval_hash is not None and expected_fresh_approval_hash is None:
        return "unverified_approval_hash"
    if (
        approval_hash is not None
        and expected_fresh_approval_hash is not None
        and approval_hash != expected_fresh_approval_hash
    ):
        return "stale_approval_mismatch"
    return None


def transition_scheduled_run(
    session: Session,
    payload: RunTransitionInputDTO,
) -> ScheduledRunDTO:
    """Validate and persist a scheduled_run state transition (Q377)."""
    now_dt = _parse_utc(payload.now)
    row = session.scalars(
        select(ScheduledRun)
        .where(
            ScheduledRun.run_id == payload.run_id,
            ScheduledRun.environment == payload.environment,
        )
        .with_for_update()
    ).first()
    if row is None:
        raise InvalidRunTransitionError(
            f"scheduled_run not found: {payload.run_id!r} in {payload.environment!r}"
        )

    current_status = _narrow_run_status(row.status)
    missed_policy = _narrow_missed_run_policy(row.missed_run_policy)
    rejection = validate_approval_for_transition(
        current_status=current_status,
        missed_run_policy=missed_policy,
        target_status=payload.target_status,
        approval_hash=payload.approval_hash,
        expected_fresh_approval_hash=payload.expected_fresh_approval_hash,
    )
    if rejection is not None:
        _append_event(
            session,
            event_id=payload.event_id,
            environment=payload.environment,
            task_key=row.task_key,
            run_id=row.run_id,
            event_type="approval_rejected",
            detail={"reason": rejection},
            recorded_at=now_dt,
        )
        session.flush()
        raise StaleApprovalError(
            f"approval rejected ({rejection}) for run {payload.run_id!r}"
        )

    allowed = _ALLOWED_TRANSITIONS.get(current_status, frozenset())
    if payload.target_status not in allowed:
        raise InvalidRunTransitionError(
            f"cannot transition {row.run_id!r} from {current_status!r} "
            f"to {payload.target_status!r}"
        )

    row.status = payload.target_status
    if payload.target_status == "running" and payload.approval_hash is not None:
        row.approval_hash = payload.approval_hash
    row.updated_at = now_dt

    ev_type = STATUS_EVENT_MAP[payload.target_status]

    _append_event(
        session,
        event_id=payload.event_id,
        environment=payload.environment,
        task_key=row.task_key,
        run_id=row.run_id,
        event_type=ev_type,
        detail={
            "from": current_status,
            "to": payload.target_status,
            "reason": payload.reason,
        },
        recorded_at=now_dt,
    )
    session.flush()
    return _row_to_run_dto(row)
