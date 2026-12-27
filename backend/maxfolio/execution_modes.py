"""Execution-mode isolation, 4-tier queue budgets, admission control, and experiment cache (M04d).

Addresses:
- Q603: Configurable intraday systematic investing with a strict non-HFT interval floor.
- Q624: 10 independent per-strategy execution modes.
- Q625: Zero bleed from research/simulation/shadow into live state, reservations, or credentials.
- Q653: Live-workload isolation, worker pool budgets, prioritization, and content-addressed
  experiment caching on modest self-hosted hardware.
"""

from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime
from typing import Final, Literal, Protocol, cast

from pydantic import BaseModel, ConfigDict, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    ExecutionModeAuditEventRecord,
    ExperimentCacheEntryRecord,
    StrategyExecutionConfigRecord,
)
from .degradation import Environment, ResourceDecisionDTO
from .sleeves import ExecutionMode

ExecutionPortKind = Literal[
    "none",
    "simulated_broker",
    "paper_broker",
    "recommendation_only",
    "approval_live",
    "automated_live",
]

AuditEventType = Literal[
    "mode_configured",
    "mode_transitioned",
    "transition_denied",
    "port_access_denied",
    "admission_accepted",
    "admission_deferred",
    "cache_hit",
    "cache_miss",
]

QUEUE_SYSTEM: Final[str] = "maxfolio-system-v1"
QUEUE_LIVE: Final[str] = "maxfolio-live-v1"
QUEUE_SHADOW: Final[str] = "maxfolio-shadow-v1"
QUEUE_SIMULATED: Final[str] = "maxfolio-simulated-v1"
QUEUE_RESEARCH: Final[str] = "maxfolio-research-v1"

MIN_INTRADAY_INTERVAL_SECONDS: Final[int] = 60
MAX_REASON_LEN: Final[int] = 256

ALL_ENVIRONMENT_QUEUES: Final[dict[Environment, str]] = {
    "live": QUEUE_LIVE,
    "shadow": QUEUE_SHADOW,
    "simulated": QUEUE_SIMULATED,
    "research": QUEUE_RESEARCH,
}


# ---------------------------------------------------------------------------
# Typed domain exceptions
# ---------------------------------------------------------------------------


class ExecutionModeIsolationError(Exception):
    """Base error for M04d execution-mode isolation violations."""


class ExecutionPortDeniedError(ExecutionModeIsolationError):
    """Raised when a strategy attempts to acquire an unauthorized execution port."""


class ModeTransitionDeniedError(ExecutionModeIsolationError):
    """Raised when a mode transition fails canonical Rust promotion guards."""


class EnvironmentModeMismatchError(ExecutionModeIsolationError):
    """Raised when a strategy's mode does not align with its target environment."""


class IntradayScheduleRejectedError(ExecutionModeIsolationError):
    """Raised when an intraday schedule violates the non-HFT floor or mode policy."""


class ExperimentCacheIsolationError(ExecutionModeIsolationError):
    """Raised when experiment caching is attempted in a live or shadow environment."""


class ModeConflictError(ExecutionModeIsolationError):
    """Raised when an idempotent audit event or cache entry conflicts on content."""


EXECUTION_PORT_DENIED_ERROR_TYPE: Final[str] = ExecutionPortDeniedError.__name__
MODE_TRANSITION_DENIED_ERROR_TYPE: Final[str] = ModeTransitionDeniedError.__name__
ENV_MODE_MISMATCH_ERROR_TYPE: Final[str] = EnvironmentModeMismatchError.__name__
INTRADAY_REJECTED_ERROR_TYPE: Final[str] = IntradayScheduleRejectedError.__name__
CACHE_ISOLATION_ERROR_TYPE: Final[str] = ExperimentCacheIsolationError.__name__
MODE_CONFLICT_ERROR_TYPE: Final[str] = ModeConflictError.__name__


# ---------------------------------------------------------------------------
# Pure DTOs
# ---------------------------------------------------------------------------


class ModePolicyDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    mode: ExecutionMode
    environment: Environment | None
    task_queue: str | None
    priority: int
    execution_port: ExecutionPortKind
    allows_live_credentials: bool
    allows_live_reservations: bool
    allows_live_state_mutation: bool
    requires_immutable_partition_ref: bool
    allows_intraday_schedule: bool
    allows_experiment_cache: bool


class WorkerPoolBudgetDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    task_queue: str
    max_concurrent_activities: int
    max_concurrent_workflow_tasks: int
    memory_budget_mb: int
    cpu_shares: int
    priority: int
    pauses_on_memory_pressure: bool

    @model_validator(mode="after")
    def _validate_bounds(self) -> WorkerPoolBudgetDTO:
        if self.max_concurrent_activities < 1:
            raise ValueError("max_concurrent_activities must be >= 1")
        if self.max_concurrent_workflow_tasks < 1:
            raise ValueError("max_concurrent_workflow_tasks must be >= 1")
        if self.memory_budget_mb < 64:
            raise ValueError("memory_budget_mb must be >= 64")
        if self.cpu_shares < 1:
            raise ValueError("cpu_shares must be >= 1")
        return self


# Conservative defaults for modest self-hosted hardware (Q653).
# Live operational slots are isolated and never paused by research memory pressure.
DEFAULT_WORKER_POOL_BUDGETS: Final[dict[Environment, WorkerPoolBudgetDTO]] = {
    "live": WorkerPoolBudgetDTO(
        environment="live",
        task_queue=QUEUE_LIVE,
        max_concurrent_activities=4,
        max_concurrent_workflow_tasks=8,
        memory_budget_mb=512,
        cpu_shares=400,
        priority=4,
        pauses_on_memory_pressure=False,
    ),
    "shadow": WorkerPoolBudgetDTO(
        environment="shadow",
        task_queue=QUEUE_SHADOW,
        max_concurrent_activities=2,
        max_concurrent_workflow_tasks=4,
        memory_budget_mb=256,
        cpu_shares=200,
        priority=3,
        pauses_on_memory_pressure=False,
    ),
    "simulated": WorkerPoolBudgetDTO(
        environment="simulated",
        task_queue=QUEUE_SIMULATED,
        max_concurrent_activities=2,
        max_concurrent_workflow_tasks=4,
        memory_budget_mb=384,
        cpu_shares=200,
        priority=2,
        pauses_on_memory_pressure=True,
    ),
    "research": WorkerPoolBudgetDTO(
        environment="research",
        task_queue=QUEUE_RESEARCH,
        max_concurrent_activities=1,
        max_concurrent_workflow_tasks=2,
        memory_budget_mb=512,
        cpu_shares=100,
        priority=1,
        pauses_on_memory_pressure=True,
    ),
}


class IntradayScheduleDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    enabled: bool = False
    min_interval_seconds: int = 0
    max_runs_per_day: int = 0


class ModeTransitionRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    strategy_id: str
    instance_id: str
    from_mode: ExecutionMode
    to_mode: ExecutionMode
    config_snapshot_id: str
    authorization_ref: str | None = None
    evidence_hash: str | None = None
    approved_target_mode: ExecutionMode | None = None
    event_id: str | None = None
    now: str | None = None


class ModeTransitionResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    allowed: bool
    from_mode: ExecutionMode
    to_mode: ExecutionMode
    reason: str


class StrategyExecutionConfigDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    strategy_id: str
    instance_id: str
    execution_mode: ExecutionMode
    config_snapshot_id: str
    config_hash: str
    partition_ref: str | None = None
    intraday_enabled: bool = False
    intraday_min_interval_seconds: int = 0
    max_concurrency: int = 1
    memory_budget_mb: int = 256
    authorization_ref: str | None = None
    promotion_evidence_hash: str | None = None
    updated_at: str | None = None


class ModeAuditEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    environment: Environment
    strategy_id: str
    instance_id: str
    event_type: AuditEventType
    from_mode: ExecutionMode | None = None
    to_mode: ExecutionMode | None = None
    reason: str
    config_snapshot_id: str | None = None
    occurred_at: str | None = None


class ModeAuditEventInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    environment: Environment
    strategy_id: str
    instance_id: str
    event_type: AuditEventType
    from_mode: ExecutionMode | None = None
    to_mode: ExecutionMode | None = None
    reason: str
    config_snapshot_id: str | None = None
    occurred_at: str | None = None


class ExperimentCacheKeyInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    strategy_dsl_hash: str
    partition_ref: str
    params_hash: str
    engine_version: str = "0.1.0"


class ExperimentCacheLookupDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    cache_key: str
    now: str | None = None


class ExperimentCacheStoreDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    cache_key: str
    strategy_id: str
    partition_ref: str
    params_hash: str
    result_payload: dict[str, object]
    now: str | None = None


class ExperimentCacheEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    cache_key: str
    strategy_id: str
    partition_ref: str
    params_hash: str
    result_hash: str
    result_payload: dict[str, object]
    hit_count: int


class PortCheckInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    execution_mode: ExecutionMode
    requested_port: ExecutionPortKind


class AdmissionDecisionDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    admitted: bool
    queue_name: str | None
    environment: Environment
    execution_mode: ExecutionMode
    reason: str
    deferred_for_live_priority: bool = False


class ExecutionModeDispatchInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    workflow_id: str
    environment: Environment
    strategy_id: str
    instance_id: str
    execution_mode: ExecutionMode
    config_snapshot_id: str
    partition_ref: str | None = None
    requested_port: ExecutionPortKind = "none"
    intraday_schedule: IntradayScheduleDTO | None = None
    params_hash: str | None = None
    strategy_dsl_hash: str | None = None
    steps: tuple[str, ...] = ("evaluate", "finalize")
    fencing_token: int = 0
    active_slots_in_pool: int = 0
    resource_decision: ResourceDecisionDTO | None = None


class ExecutionModeDispatchOutcomeDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    workflow_id: str
    environment: Environment
    execution_mode: ExecutionMode
    queue_name: str
    status: Literal["completed", "drained", "deferred", "blocked", "cache_hit"]
    cache_hit: bool = False
    completed_steps: tuple[str, ...] = ()
    last_step_index: int = 0
    config_snapshot_id: str
    partition_ref: str | None = None
    blocked_reason: str | None = None


# ---------------------------------------------------------------------------
# Lazy PyO3 policy helpers (keeps scripts/openapi.py Rust-independent on import)
# ---------------------------------------------------------------------------


def get_mode_policy(mode: ExecutionMode) -> ModePolicyDTO:
    """Return the canonical Rust isolation policy for a single execution mode."""
    import maxfolio_native

    raw = maxfolio_native.get_execution_mode_policy_json(mode)
    return ModePolicyDTO.model_validate(json.loads(raw))


def list_mode_policies() -> list[ModePolicyDTO]:
    """Return canonical Rust isolation policies for all 10 execution modes."""
    import maxfolio_native

    raw = maxfolio_native.list_execution_mode_policies_json()
    items = cast(list[dict[str, object]], json.loads(raw))
    return [ModePolicyDTO.model_validate(item) for item in items]


def check_port_access(mode: ExecutionMode, requested_port: ExecutionPortKind) -> bool:
    """Validate port access fail-closed via Rust; raises ExecutionPortDeniedError."""
    import maxfolio_native

    try:
        maxfolio_native.check_execution_port_access_json(mode, requested_port)
        return True
    except ValueError as exc:
        raise ExecutionPortDeniedError(str(exc)) from exc


def validate_intraday_schedule(
    schedule: IntradayScheduleDTO, mode: ExecutionMode
) -> bool:
    """Validate an intraday schedule via Rust; raises IntradayScheduleRejectedError."""
    import maxfolio_native

    try:
        maxfolio_native.validate_intraday_schedule_json(
            schedule.model_dump_json(), mode
        )
        return True
    except ValueError as exc:
        raise IntradayScheduleRejectedError(str(exc)) from exc


def validate_environment_mode_alignment(
    environment: Environment, mode: ExecutionMode
) -> ModePolicyDTO:
    """Ensure `mode` is permitted in `environment`; fails closed on mismatch."""
    policy = get_mode_policy(mode)
    if mode != "disabled" and policy.environment != environment:
        raise EnvironmentModeMismatchError(
            f"mode {mode!r} belongs to environment {policy.environment!r}, "
            f"not {environment!r}"
        )
    return policy


# ---------------------------------------------------------------------------
# Capability-scoped execution ports
# ---------------------------------------------------------------------------


class ExecutionPortProtocol(Protocol):
    @property
    def port_kind(self) -> ExecutionPortKind: ...

    @property
    def environment(self) -> Environment: ...


class _ScopedExecutionPort:
    def __init__(
        self,
        *,
        port_kind: ExecutionPortKind,
        environment: Environment,
        execution_mode: ExecutionMode,
    ) -> None:
        self._port_kind: ExecutionPortKind = port_kind
        self._environment: Environment = environment
        self._execution_mode: ExecutionMode = execution_mode

    @property
    def port_kind(self) -> ExecutionPortKind:
        return self._port_kind

    @property
    def environment(self) -> Environment:
        return self._environment


def build_scoped_execution_port(
    *,
    mode: ExecutionMode,
    environment: Environment,
    requested_port: ExecutionPortKind,
) -> ExecutionPortProtocol:
    """Build a capability-scoped port handle or fail closed on unauthorized access."""
    validate_environment_mode_alignment(environment, mode)
    check_port_access(mode, requested_port)
    return _ScopedExecutionPort(
        port_kind=requested_port,
        environment=environment,
        execution_mode=mode,
    )


# ---------------------------------------------------------------------------
# Content-addressed experiment cache helpers (Q653)
# ---------------------------------------------------------------------------


def compute_sha256_json(payload: object) -> str:
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def compute_experiment_cache_key(inputs: ExperimentCacheKeyInputDTO) -> str:
    """Compute a deterministic 64-hex SHA-256 key for experiment/incremental caching."""
    return compute_sha256_json(
        {
            "engine_version": inputs.engine_version,
            "params_hash": inputs.params_hash,
            "partition_ref": inputs.partition_ref,
            "strategy_dsl_hash": inputs.strategy_dsl_hash,
        }
    )


# ---------------------------------------------------------------------------
# Admission control & live-workload starvation protection (Q653)
# ---------------------------------------------------------------------------


def evaluate_mode_admission(
    payload: ExecutionModeDispatchInputDTO,
    *,
    budgets: dict[Environment, WorkerPoolBudgetDTO] | None = None,
) -> AdmissionDecisionDTO:
    """Evaluate queue routing, slot limits, intraday gating, and memory-pressure pauses."""
    pool_budgets = budgets if budgets is not None else DEFAULT_WORKER_POOL_BUDGETS
    policy = validate_environment_mode_alignment(
        payload.environment, payload.execution_mode
    )

    if payload.execution_mode == "disabled":
        return AdmissionDecisionDTO(
            admitted=False,
            queue_name=None,
            environment=payload.environment,
            execution_mode=payload.execution_mode,
            reason="strategy_mode_disabled",
        )

    if policy.requires_immutable_partition_ref and (
        payload.partition_ref is None or not payload.partition_ref.strip()
    ):
        return AdmissionDecisionDTO(
            admitted=False,
            queue_name=policy.task_queue,
            environment=payload.environment,
            execution_mode=payload.execution_mode,
            reason="missing_immutable_partition_ref",
        )

    if payload.intraday_schedule is not None:
        _ = validate_intraday_schedule(
            payload.intraday_schedule, payload.execution_mode
        )  # raises on rejection

    check_port_access(payload.execution_mode, payload.requested_port)

    budget = pool_budgets[payload.environment]
    if (
        payload.resource_decision is not None
        and payload.resource_decision.pause_research
        and budget.pauses_on_memory_pressure
    ):
        return AdmissionDecisionDTO(
            admitted=False,
            queue_name=budget.task_queue,
            environment=payload.environment,
            execution_mode=payload.execution_mode,
            reason="memory_pressure_paused_for_live_priority",
            deferred_for_live_priority=True,
        )

    if payload.active_slots_in_pool >= budget.max_concurrent_activities:
        return AdmissionDecisionDTO(
            admitted=False,
            queue_name=budget.task_queue,
            environment=payload.environment,
            execution_mode=payload.execution_mode,
            reason="worker_pool_capacity_reached",
            deferred_for_live_priority=payload.environment != "live",
        )

    return AdmissionDecisionDTO(
        admitted=True,
        queue_name=budget.task_queue,
        environment=payload.environment,
        execution_mode=payload.execution_mode,
        reason="admitted",
    )


# ---------------------------------------------------------------------------
# Persistence helpers (PostgreSQL + SQLite test compatibility)
# ---------------------------------------------------------------------------


def _parse_ts(value: str | None) -> datetime:
    if value is None or not value.strip():
        return datetime.now(UTC)
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def _bounded_reason(reason: str) -> str:
    cleaned = " ".join(reason.split())
    return (cleaned or "unspecified")[:MAX_REASON_LEN]


def _audit_row_to_dto(row: ExecutionModeAuditEventRecord) -> ModeAuditEventDTO:
    return ModeAuditEventDTO(
        event_id=row.event_id,
        environment=cast(Environment, row.environment),
        strategy_id=row.strategy_id,
        instance_id=row.instance_id,
        event_type=cast(AuditEventType, row.event_type),
        from_mode=cast(ExecutionMode | None, row.from_mode),
        to_mode=cast(ExecutionMode | None, row.to_mode),
        reason=row.reason,
        config_snapshot_id=row.config_snapshot_id,
        occurred_at=row.occurred_at.isoformat() if row.occurred_at else None,
    )


def _assert_audit_event_matches(
    existing: ExecutionModeAuditEventRecord,
    event: ModeAuditEventInputDTO,
    reason: str,
) -> None:
    if (
        existing.environment != event.environment
        or existing.strategy_id != event.strategy_id
        or existing.instance_id != event.instance_id
        or existing.event_type != event.event_type
        or existing.from_mode != event.from_mode
        or existing.to_mode != event.to_mode
        or existing.reason != reason
        or existing.config_snapshot_id != event.config_snapshot_id
    ):
        raise ModeConflictError(
            f"audit event {event.event_id!r} already exists with different payload"
        )


def record_mode_audit_event(
    session: Session, event: ModeAuditEventInputDTO
) -> ModeAuditEventDTO:
    occurred = _parse_ts(event.occurred_at)
    reason = _bounded_reason(event.reason)
    row = ExecutionModeAuditEventRecord(
        event_id=event.event_id,
        environment=event.environment,
        strategy_id=event.strategy_id,
        instance_id=event.instance_id,
        event_type=event.event_type,
        from_mode=event.from_mode,
        to_mode=event.to_mode,
        reason=reason,
        config_snapshot_id=event.config_snapshot_id,
        occurred_at=occurred,
    )
    try:
        with session.begin_nested():
            session.add(row)
            session.flush()
    except IntegrityError:
        existing = session.get(ExecutionModeAuditEventRecord, event.event_id)
        if existing is None:
            raise
        _assert_audit_event_matches(existing, event, reason)
        return _audit_row_to_dto(existing)
    return _audit_row_to_dto(row)


def _validate_live_promotion_evidence(
    *,
    from_mode: ExecutionMode,
    to_mode: ExecutionMode,
    authorization_ref: str | None,
    evidence_hash: str | None,
) -> None:
    import maxfolio_native

    native_req = {
        "from_mode": from_mode,
        "to_mode": to_mode,
        "authorization_ref": authorization_ref,
        "evidence_hash": evidence_hash,
        "approved_target_mode": to_mode
        if authorization_ref and evidence_hash
        else None,
    }
    try:
        maxfolio_native.validate_mode_transition_json(json.dumps(native_req))
    except ValueError as exc:
        raise ModeTransitionDeniedError(_bounded_reason(str(exc))) from exc


def _is_sha256_hex(value: str | None) -> bool:
    if value is None or len(value) != 64:
        return False
    return all(c in "0123456789abcdef" for c in value)


def _require_live_auth_fields(cfg: StrategyExecutionConfigDTO) -> None:
    if (
        not cfg.authorization_ref
        or not cfg.authorization_ref.strip()
        or not _is_sha256_hex(cfg.promotion_evidence_hash)
    ):
        raise ModeTransitionDeniedError(
            f"mode {cfg.execution_mode!r} requires non-empty authorization_ref "
            "and 64-char lowercase hex promotion_evidence_hash"
        )


def _apply_config_fields(
    row: StrategyExecutionConfigRecord,
    cfg: StrategyExecutionConfigDTO,
    updated_at: datetime,
) -> None:
    row.execution_mode = cfg.execution_mode
    row.config_snapshot_id = cfg.config_snapshot_id
    row.config_hash = cfg.config_hash
    row.partition_ref = cfg.partition_ref
    row.intraday_enabled = cfg.intraday_enabled
    row.intraday_min_interval_seconds = cfg.intraday_min_interval_seconds
    row.max_concurrency = cfg.max_concurrency
    row.memory_budget_mb = cfg.memory_budget_mb
    row.authorization_ref = cfg.authorization_ref
    row.promotion_evidence_hash = cfg.promotion_evidence_hash
    row.updated_at = updated_at


def upsert_strategy_execution_config(
    session: Session,
    cfg: StrategyExecutionConfigDTO,
    *,
    event_id: str | None = None,
    now: str | None = None,
) -> StrategyExecutionConfigDTO:
    policy = validate_environment_mode_alignment(cfg.environment, cfg.execution_mode)
    if policy.requires_immutable_partition_ref and (
        cfg.partition_ref is None or not cfg.partition_ref.strip()
    ):
        raise ValueError(
            f"mode {cfg.execution_mode!r} requires a non-empty immutable partition_ref"
        )
    validate_intraday_schedule(
        IntradayScheduleDTO(
            enabled=cfg.intraday_enabled,
            min_interval_seconds=cfg.intraday_min_interval_seconds,
            max_runs_per_day=1 if cfg.intraday_enabled else 0,
        ),
        cfg.execution_mode,
    )
    updated_at = _parse_ts(now or cfg.updated_at)
    existing = session.get(
        StrategyExecutionConfigRecord,
        (cfg.environment, cfg.strategy_id, cfg.instance_id),
    )
    effective_from: ExecutionMode = (
        cast(ExecutionMode, existing.execution_mode)
        if existing is not None
        else "disabled"
    )
    if cfg.execution_mode in ("approval_live", "automated_live"):
        _require_live_auth_fields(cfg)
        if existing is None or existing.execution_mode != cfg.execution_mode:
            _validate_live_promotion_evidence(
                from_mode=effective_from,
                to_mode=cfg.execution_mode,
                authorization_ref=cfg.authorization_ref,
                evidence_hash=cfg.promotion_evidence_hash,
            )

    from_mode: ExecutionMode | None = None
    if existing is None:
        row = StrategyExecutionConfigRecord(
            environment=cfg.environment,
            strategy_id=cfg.strategy_id,
            instance_id=cfg.instance_id,
            execution_mode=cfg.execution_mode,
            config_snapshot_id=cfg.config_snapshot_id,
            config_hash=cfg.config_hash,
            partition_ref=cfg.partition_ref,
            intraday_enabled=cfg.intraday_enabled,
            intraday_min_interval_seconds=cfg.intraday_min_interval_seconds,
            max_concurrency=cfg.max_concurrency,
            memory_budget_mb=cfg.memory_budget_mb,
            authorization_ref=cfg.authorization_ref,
            promotion_evidence_hash=cfg.promotion_evidence_hash,
            updated_at=updated_at,
        )
        try:
            with session.begin_nested():
                session.add(row)
                session.flush()
        except IntegrityError:
            existing = session.get(
                StrategyExecutionConfigRecord,
                (cfg.environment, cfg.strategy_id, cfg.instance_id),
            )
            if existing is None:
                raise
            from_mode = cast(ExecutionMode, existing.execution_mode)
            if cfg.execution_mode in ("approval_live", "automated_live"):
                if from_mode != cfg.execution_mode:
                    _validate_live_promotion_evidence(
                        from_mode=from_mode,
                        to_mode=cfg.execution_mode,
                        authorization_ref=cfg.authorization_ref,
                        evidence_hash=cfg.promotion_evidence_hash,
                    )
            _apply_config_fields(existing, cfg, updated_at)
            session.flush()
            row = existing
    else:
        from_mode = cast(ExecutionMode, existing.execution_mode)
        _apply_config_fields(existing, cfg, updated_at)
        session.flush()
        row = existing

    if event_id is not None:
        record_mode_audit_event(
            session,
            ModeAuditEventInputDTO(
                event_id=event_id,
                environment=cfg.environment,
                strategy_id=cfg.strategy_id,
                instance_id=cfg.instance_id,
                event_type="mode_configured",
                from_mode=from_mode,
                to_mode=cfg.execution_mode,
                reason="config_upserted",
                config_snapshot_id=cfg.config_snapshot_id,
                occurred_at=updated_at.isoformat(),
            ),
        )
    return _config_row_to_dto(row)


def _config_row_to_dto(
    row: StrategyExecutionConfigRecord,
) -> StrategyExecutionConfigDTO:
    return StrategyExecutionConfigDTO(
        environment=cast(Environment, row.environment),
        strategy_id=row.strategy_id,
        instance_id=row.instance_id,
        execution_mode=cast(ExecutionMode, row.execution_mode),
        config_snapshot_id=row.config_snapshot_id,
        config_hash=row.config_hash,
        partition_ref=row.partition_ref,
        intraday_enabled=row.intraday_enabled,
        intraday_min_interval_seconds=row.intraday_min_interval_seconds,
        max_concurrency=row.max_concurrency,
        memory_budget_mb=row.memory_budget_mb,
        authorization_ref=row.authorization_ref,
        promotion_evidence_hash=row.promotion_evidence_hash,
        updated_at=row.updated_at.isoformat() if row.updated_at else None,
    )


def list_strategy_execution_configs(
    session: Session, *, environment: Environment
) -> list[StrategyExecutionConfigDTO]:
    stmt = (
        select(StrategyExecutionConfigRecord)
        .where(StrategyExecutionConfigRecord.environment == environment)
        .order_by(
            StrategyExecutionConfigRecord.strategy_id,
            StrategyExecutionConfigRecord.instance_id,
        )
    )
    rows = session.scalars(stmt).all()
    return [_config_row_to_dto(row) for row in rows]


def transition_strategy_mode(
    session: Session, req: ModeTransitionRequestDTO
) -> ModeTransitionResultDTO:
    """Validate environment alignment and transition guard, persisting an append-only audit event."""
    import maxfolio_native

    hash_payload = req.model_dump(exclude={"now", "event_id"})
    event_id = req.event_id or f"trans-{compute_sha256_json(hash_payload)[:24]}"
    validate_environment_mode_alignment(req.environment, req.to_mode)
    existing = session.get(
        StrategyExecutionConfigRecord,
        (req.environment, req.strategy_id, req.instance_id),
    )
    current_mode: ExecutionMode = (
        cast(ExecutionMode, existing.execution_mode)
        if existing is not None
        else "disabled"
    )
    if current_mode != req.from_mode and req.to_mode != "disabled":
        reason = _bounded_reason(
            f"current mode is {current_mode!r}, not {req.from_mode!r}"
        )
        record_mode_audit_event(
            session,
            ModeAuditEventInputDTO(
                event_id=event_id,
                environment=req.environment,
                strategy_id=req.strategy_id,
                instance_id=req.instance_id,
                event_type="transition_denied",
                from_mode=current_mode,
                to_mode=req.to_mode,
                reason=reason,
                config_snapshot_id=req.config_snapshot_id,
                occurred_at=req.now,
            ),
        )
        raise ModeTransitionDeniedError(reason)
    native_req = {
        "from_mode": req.from_mode,
        "to_mode": req.to_mode,
        "authorization_ref": req.authorization_ref,
        "evidence_hash": req.evidence_hash,
        "approved_target_mode": req.approved_target_mode,
    }
    try:
        maxfolio_native.validate_mode_transition_json(json.dumps(native_req))
    except ValueError as exc:
        reason = _bounded_reason(str(exc))
        record_mode_audit_event(
            session,
            ModeAuditEventInputDTO(
                event_id=event_id,
                environment=req.environment,
                strategy_id=req.strategy_id,
                instance_id=req.instance_id,
                event_type="transition_denied",
                from_mode=req.from_mode,
                to_mode=req.to_mode,
                reason=reason,
                config_snapshot_id=req.config_snapshot_id,
                occurred_at=req.now,
            ),
        )
        raise ModeTransitionDeniedError(reason) from exc

    record_mode_audit_event(
        session,
        ModeAuditEventInputDTO(
            event_id=event_id,
            environment=req.environment,
            strategy_id=req.strategy_id,
            instance_id=req.instance_id,
            event_type="mode_transitioned",
            from_mode=req.from_mode,
            to_mode=req.to_mode,
            reason="transition_allowed",
            config_snapshot_id=req.config_snapshot_id,
            occurred_at=req.now,
        ),
    )
    return ModeTransitionResultDTO(
        allowed=True,
        from_mode=req.from_mode,
        to_mode=req.to_mode,
        reason="transition_allowed",
    )


def list_execution_mode_audit_events(
    session: Session,
    *,
    environment: Environment,
    strategy_id: str | None = None,
    limit: int = 100,
) -> list[ModeAuditEventDTO]:
    stmt = select(ExecutionModeAuditEventRecord).where(
        ExecutionModeAuditEventRecord.environment == environment
    )
    if strategy_id is not None:
        stmt = stmt.where(ExecutionModeAuditEventRecord.strategy_id == strategy_id)
    stmt = stmt.order_by(
        ExecutionModeAuditEventRecord.occurred_at.desc(),
        ExecutionModeAuditEventRecord.event_id.desc(),
    ).limit(limit)
    rows = session.scalars(stmt).all()
    return [_audit_row_to_dto(row) for row in rows]


def lookup_experiment_cache(
    session: Session, req: ExperimentCacheLookupDTO
) -> ExperimentCacheEntryDTO | None:
    if req.environment not in ("research", "simulated"):
        raise ExperimentCacheIsolationError(
            f"experiment cache is forbidden in environment {req.environment!r}"
        )
    row = session.get(ExperimentCacheEntryRecord, (req.environment, req.cache_key))
    if row is None:
        return None
    row.hit_count += 1
    row.last_accessed_at = _parse_ts(req.now)
    session.flush()
    return ExperimentCacheEntryDTO(
        environment=cast(Environment, row.environment),
        cache_key=row.cache_key,
        strategy_id=row.strategy_id,
        partition_ref=row.partition_ref,
        params_hash=row.params_hash,
        result_hash=row.result_hash,
        result_payload=row.result_payload,
        hit_count=row.hit_count,
    )


def _assert_cache_entry_matches(
    existing: ExperimentCacheEntryRecord,
    req: ExperimentCacheStoreDTO,
    result_hash: str,
) -> None:
    if (
        existing.strategy_id != req.strategy_id
        or existing.partition_ref != req.partition_ref
        or existing.params_hash != req.params_hash
        or existing.result_hash != result_hash
    ):
        raise ModeConflictError(
            f"experiment cache key {req.cache_key!r} already exists with different payload"
        )


def store_experiment_cache(
    session: Session, req: ExperimentCacheStoreDTO
) -> ExperimentCacheEntryDTO:
    if req.environment not in ("research", "simulated"):
        raise ExperimentCacheIsolationError(
            f"experiment cache is forbidden in environment {req.environment!r}"
        )
    result_hash = compute_sha256_json(req.result_payload)
    now = _parse_ts(req.now)
    existing = session.get(ExperimentCacheEntryRecord, (req.environment, req.cache_key))
    if existing is None:
        row = ExperimentCacheEntryRecord(
            environment=req.environment,
            cache_key=req.cache_key,
            strategy_id=req.strategy_id,
            partition_ref=req.partition_ref,
            params_hash=req.params_hash,
            result_hash=result_hash,
            result_payload=req.result_payload,
            hit_count=0,
            created_at=now,
            last_accessed_at=now,
        )
        try:
            with session.begin_nested():
                session.add(row)
                session.flush()
        except IntegrityError:
            existing = session.get(
                ExperimentCacheEntryRecord, (req.environment, req.cache_key)
            )
            if existing is None:
                raise
            _assert_cache_entry_matches(existing, req, result_hash)
            row = existing
    else:
        _assert_cache_entry_matches(existing, req, result_hash)
        row = existing
    return ExperimentCacheEntryDTO(
        environment=cast(Environment, row.environment),
        cache_key=row.cache_key,
        strategy_id=row.strategy_id,
        partition_ref=row.partition_ref,
        params_hash=row.params_hash,
        result_hash=row.result_hash,
        result_payload=row.result_payload,
        hit_count=row.hit_count,
    )
