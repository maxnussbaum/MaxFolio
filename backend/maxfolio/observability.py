"""Health reporting, allowlisted telemetry, incidents, heartbeats, and emergency stops (M23c).

Satisfies Q380 and Q440-Q468:
- Strict allowlist telemetry with zero financial values (Q440, Q442) and replay off (Q443).
- Bounded non-blocking delivery queue with offline/simulated PostHog & Email ports (Q441, Q444, Q453, Q463).
- Structured redacted metadata & correlation IDs (Q445, Q446).
- Local operational history, diagnostics, metrics, version inspection & digests (Q447-Q451, Q458, Q459, Q464, Q466, Q467).
- DB-persisted validated alert policies with optional TOML seed/schema validator (Q454, Q456, Q460).
- Incident grouping, escalation, quiet hours, dedupe & bounded remediation allowlist (Q456, Q460-Q462).
- Reproducible metric anomaly detection (Q465).
- Persistent per-environment + global emergency stop latches with explicit resume confirmation (Q457).
- Read-only external integration status metadata (Q468; zero live secrets or network calls).
"""

from __future__ import annotations

import hashlib
import json
import tomllib
import uuid
from collections import deque
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Final, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    AlertPolicyRecord,
    EmergencyStopEventRecord,
    EmergencyStopRecord,
    HeartbeatRecord,
    IncidentRecord,
    OperationalEventRecord,
)
from .degradation import (
    Environment,
    LayeredHealthResponseDTO,
    ResourceThresholdsDTO,
    SystemResourceProbe,
    build_layered_health,
    evaluate_resource_pressure,
    load_persisted_capabilities,
    sanitize_failure_reason,
)

# ---------------------------------------------------------------------------
# Constants & types
# ---------------------------------------------------------------------------

StopScope = Literal["global", "research", "simulated", "shadow", "live"]
StopAction = Literal["triggered", "resumed", "resume_denied"]
Severity = Literal["info", "warning", "error", "critical"]
IncidentStatus = Literal["open", "acknowledged", "resolved"]
RemediationAction = Literal[
    "none",
    "pause_research_queue",
    "mark_capability_degraded",
    "request_worker_drain",
    "trigger_environment_stop",
]

ALL_STOP_SCOPES: Final[tuple[StopScope, ...]] = (
    "global",
    "research",
    "simulated",
    "shadow",
    "live",
)
RESUME_CONFIRMATION_PREFIX: Final[str] = "RESUME "

ALLOWED_REMEDIATION_ACTIONS: Final[frozenset[str]] = frozenset(
    {
        "none",
        "pause_research_queue",
        "mark_capability_degraded",
        "request_worker_drain",
        "trigger_environment_stop",
    }
)

ALLOWED_TELEMETRY_KEYS: Final[frozenset[str]] = frozenset(
    {
        "event_name",
        "environment",
        "component",
        "workflow_kind",
        "status",
        "severity",
        "error_code",
        "duration_ms",
        "queue_depth",
        "memory_used_ratio",
        "schema_version",
        "correlation_id",
        "replay_enabled",
    }
)

# Defense-in-depth blocklist checked before allowlisting (Q442).
FORBIDDEN_FINANCIAL_KEYS: Final[frozenset[str]] = frozenset(
    {
        "account_number",
        "amount",
        "balance",
        "cash",
        "cost_basis",
        "currency_amount",
        "equity",
        "fill_price",
        "holding",
        "holdings",
        "lot_cost",
        "market_value",
        "nav",
        "net_worth",
        "notional",
        "order_value",
        "pnl",
        "portfolio_value",
        "position",
        "positions",
        "price",
        "quantity",
        "shares",
        "symbol",
        "tax_lot",
        "ticker",
    }
)

_SEVERITY_ORDER: Final[dict[Severity, int]] = {
    "info": 0,
    "warning": 1,
    "error": 2,
    "critical": 3,
}

_SCHEMA_VERSIONS: Final[dict[str, str]] = {
    "api_version": "0.1.0",
    "migration_head": "0013",
    "observability_schema": "1",
    "telemetry_allowlist_version": "1",
}


class EmergencyStopError(Exception):
    """Raised when an emergency stop resume or transition fails closed."""


class IncidentNotFoundError(Exception):
    """Raised when a referenced incident does not exist."""


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _format_utc(dt: datetime) -> str:
    return _ensure_utc(dt).isoformat().replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def _narrow_severity(value: str) -> Severity:
    if value in ("info", "warning", "error", "critical"):
        return value
    return "info"


def _narrow_env(value: str) -> Environment:
    if value in ("research", "simulated", "shadow", "live"):
        return value
    return "simulated"


def _narrow_stop_scope(value: str) -> StopScope:
    if value in ("global", "research", "simulated", "shadow", "live"):
        return value
    return "global"


def _narrow_stop_action(value: str) -> StopAction:
    if value in ("triggered", "resumed", "resume_denied"):
        return value
    return "triggered"


def _narrow_incident_status(value: str) -> IncidentStatus:
    if value in ("open", "acknowledged", "resolved"):
        return value
    return "open"


def _narrow_remediation(value: str) -> RemediationAction:
    if value in (
        "none",
        "pause_research_queue",
        "mark_capability_degraded",
        "request_worker_drain",
        "trigger_environment_stop",
    ):
        return value
    return "none"


def _escalate_severity(current: Severity) -> Severity:
    if current == "info":
        return "warning"
    if current == "warning":
        return "error"
    return "critical"


def _compute_policy_hash(policy: AlertPolicyInputDTO) -> str:
    canonical = json.dumps(
        policy.model_dump(mode="json"),
        sort_keys=True,
        separators=(",", ":"),
    ).encode("utf-8")
    return hashlib.sha256(canonical).hexdigest()


# ---------------------------------------------------------------------------
# Q440-Q446: Strict allowlisted telemetry, redaction & bounded queue
# ---------------------------------------------------------------------------


class TelemetryEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_name: str = Field(min_length=1, max_length=64)
    environment: Environment
    component: str = Field(min_length=1, max_length=64)
    workflow_kind: str | None = Field(default=None, max_length=64)
    status: str = Field(default="ok", min_length=1, max_length=32)
    severity: Severity = "info"
    error_code: str | None = Field(default=None, max_length=64)
    duration_ms: int | None = Field(default=None, ge=0)
    queue_depth: int | None = Field(default=None, ge=0)
    memory_used_ratio: float | None = Field(default=None, ge=0.0, le=1.0)
    schema_version: str = Field(default="1", min_length=1, max_length=32)
    correlation_id: str | None = Field(default=None, max_length=128)
    replay_enabled: Literal[False] = False


def redact_metadata(
    raw: Mapping[str, object],
) -> dict[str, str | int | float | bool]:
    """Return a copy containing only allowlisted non-financial scalar metadata."""
    cleaned: dict[str, str | int | float | bool] = {}
    for key, value in raw.items():
        lowered = key.strip().lower()
        if lowered in FORBIDDEN_FINANCIAL_KEYS:
            continue
        if key not in ALLOWED_TELEMETRY_KEYS:
            continue
        if key == "replay_enabled":
            cleaned[key] = False
        elif isinstance(value, bool):
            cleaned[key] = value
        elif isinstance(value, (int, float)):
            cleaned[key] = value
        elif isinstance(value, str):
            cleaned[key] = sanitize_failure_reason(value)
    return cleaned


class BoundedDeliveryQueue[T]:
    """Fixed-capacity queue that never blocks callers and counts drops."""

    def __init__(self, max_size: int = 256) -> None:
        if max_size < 1:
            raise ValueError("max_size must be >= 1")
        self._max_size = max_size
        self._items: deque[T] = deque()
        self._dropped_count = 0

    @property
    def depth(self) -> int:
        return len(self._items)

    @property
    def max_size(self) -> int:
        return self._max_size

    @property
    def dropped_count(self) -> int:
        return self._dropped_count

    def enqueue(self, item: T) -> bool:
        if len(self._items) >= self._max_size:
            self._dropped_count += 1
            return False
        self._items.append(item)
        return True

    def flush(self, deliver: Callable[[T], bool]) -> int:
        delivered = 0
        while self._items:
            item = self._items.popleft()
            if deliver(item):
                delivered += 1
        return delivered


@dataclass
class SimulatedPostHogSink:
    """Offline/simulated PostHog Cloud sink (zero network calls, replay off)."""

    online: bool = False
    delivered_count: int = 0
    offline_failures: int = 0
    delivered_events: list[TelemetryEventDTO] = field(default_factory=list)

    def deliver(self, event: TelemetryEventDTO) -> bool:
        if not self.online:
            self.offline_failures += 1
            return False
        self.delivered_count += 1
        self.delivered_events.append(event)
        return True


class EmailAlertMessage(BaseModel):
    model_config = ConfigDict(frozen=True)

    subject: str
    severity: Severity
    environment: Environment
    deep_link: str
    correlation_id: str | None = None
    body: str


@dataclass
class SimulatedEmailSink:
    """Offline/simulated email notification sink (privacy-safe deep links only)."""

    online: bool = True
    sent: list[EmailAlertMessage] = field(default_factory=list)
    failures: int = 0

    def send(self, msg: EmailAlertMessage) -> bool:
        if not self.online:
            self.failures += 1
            return False
        self.sent.append(msg)
        return True


# ---------------------------------------------------------------------------
# Operational event history helper (Q447)
# ---------------------------------------------------------------------------


class OperationalEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_id: str
    environment: Environment
    event_type: str
    severity: Severity
    component: str
    correlation_id: str | None
    summary: str
    metadata: dict[str, object]
    created_at: str


def append_operational_event(
    session: Session,
    *,
    environment: Environment,
    event_type: str,
    severity: Severity,
    component: str,
    summary: str,
    metadata: Mapping[str, object] | None = None,
    correlation_id: str | None = None,
    now_utc: datetime | None = None,
) -> OperationalEventDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    safe_meta = redact_metadata(metadata or {})
    row = OperationalEventRecord(
        event_id=_new_id("op"),
        environment=environment,
        event_type=sanitize_failure_reason(event_type)[:48],
        severity=severity,
        component=sanitize_failure_reason(component)[:64],
        correlation_id=correlation_id,
        summary=sanitize_failure_reason(summary),
        metadata_json=dict(safe_meta),
        created_at=ts,
    )
    session.add(row)
    session.commit()
    return OperationalEventDTO(
        event_id=row.event_id,
        environment=environment,
        event_type=row.event_type,
        severity=severity,
        component=row.component,
        correlation_id=row.correlation_id,
        summary=row.summary,
        metadata=row.metadata_json,
        created_at=_format_utc(ts),
    )


def list_operational_events(
    session: Session,
    *,
    environment: Environment,
    limit: int = 50,
) -> list[OperationalEventDTO]:
    stmt = (
        select(OperationalEventRecord)
        .where(OperationalEventRecord.environment == environment)
        .order_by(OperationalEventRecord.created_at.desc())
        .limit(max(1, min(limit, 500)))
    )
    rows = session.scalars(stmt).all()
    return [
        OperationalEventDTO(
            event_id=r.event_id,
            environment=_narrow_env(r.environment),
            event_type=r.event_type,
            severity=_narrow_severity(r.severity),
            component=r.component,
            correlation_id=r.correlation_id,
            summary=r.summary,
            metadata=r.metadata_json,
            created_at=_format_utc(r.created_at),
        )
        for r in rows
    ]


# ---------------------------------------------------------------------------
# Q457: Persistent Emergency Stop latches (per-environment + global)
# ---------------------------------------------------------------------------


class EmergencyStopDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    scope: StopScope
    active: bool
    reason: str | None
    triggered_by: str | None
    triggered_at: str | None
    resumed_by: str | None
    resumed_at: str | None
    resume_reason: str | None
    version: int


class EmergencyStopEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    event_id: str
    scope: StopScope
    action: StopAction
    reason: str
    actor: str
    correlation_id: str | None
    created_at: str


def _require_non_blank(value: str) -> str:
    if not value.strip():
        raise ValueError("value must not be blank")
    return value.strip()


class TriggerEmergencyStopRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    scope: StopScope
    reason: str = Field(min_length=1, max_length=256)
    actor: str = Field(default="operator", min_length=1, max_length=128)
    correlation_id: str | None = Field(default=None, max_length=128)

    @field_validator("reason", "actor")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        return _require_non_blank(value)


class ResumeEmergencyStopRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    scope: StopScope
    reason: str = Field(min_length=1, max_length=256)
    confirmation_phrase: str = Field(min_length=1, max_length=64)
    actor: str = Field(default="operator", min_length=1, max_length=128)
    correlation_id: str | None = Field(default=None, max_length=128)

    @field_validator("reason", "confirmation_phrase", "actor")
    @classmethod
    def _validate_non_blank(cls, value: str) -> str:
        return _require_non_blank(value)


def _stop_to_dto(row: EmergencyStopRecord | None, scope: StopScope) -> EmergencyStopDTO:
    if row is None:
        return EmergencyStopDTO(
            scope=scope,
            active=False,
            reason=None,
            triggered_by=None,
            triggered_at=None,
            resumed_by=None,
            resumed_at=None,
            resume_reason=None,
            version=0,
        )
    return EmergencyStopDTO(
        scope=scope,
        active=row.active,
        reason=row.reason,
        triggered_by=row.triggered_by,
        triggered_at=_format_utc(row.triggered_at) if row.triggered_at else None,
        resumed_by=row.resumed_by,
        resumed_at=_format_utc(row.resumed_at) if row.resumed_at else None,
        resume_reason=row.resume_reason,
        version=int(row.version),
    )


def list_emergency_stops(session: Session) -> list[EmergencyStopDTO]:
    rows = {r.scope: r for r in session.scalars(select(EmergencyStopRecord)).all()}
    return [_stop_to_dto(rows.get(scope), scope) for scope in ALL_STOP_SCOPES]


def list_emergency_stop_events(
    session: Session,
    *,
    scope: StopScope | None = None,
    limit: int = 100,
) -> list[EmergencyStopEventDTO]:
    stmt = select(EmergencyStopEventRecord)
    if scope is not None:
        stmt = stmt.where(EmergencyStopEventRecord.scope == scope)
    stmt = stmt.order_by(EmergencyStopEventRecord.created_at.desc()).limit(
        max(1, min(limit, 500))
    )
    rows = session.scalars(stmt).all()
    return [
        EmergencyStopEventDTO(
            event_id=r.event_id,
            scope=_narrow_stop_scope(r.scope),
            action=_narrow_stop_action(r.action),
            reason=r.reason,
            actor=r.actor,
            correlation_id=r.correlation_id,
            created_at=_format_utc(r.created_at),
        )
        for r in rows
    ]


def is_emergency_stopped(session: Session, environment: Environment) -> bool:
    """Fail-closed check: True if either global or environment latch is active."""
    stmt = select(EmergencyStopRecord).where(
        EmergencyStopRecord.scope.in_(["global", environment])
    )
    rows = session.scalars(stmt).all()
    return any(r.active for r in rows)


def _get_or_create_stop_row(
    session: Session,
    scope: StopScope,
    ts: datetime,
) -> EmergencyStopRecord:
    row = session.scalars(
        select(EmergencyStopRecord)
        .where(EmergencyStopRecord.scope == scope)
        .with_for_update()
    ).first()
    if row is not None:
        return row
    candidate = EmergencyStopRecord(
        scope=scope,
        active=False,
        version=0,
        updated_at=ts,
    )
    try:
        with session.begin_nested():
            session.add(candidate)
            session.flush()
        return candidate
    except IntegrityError:
        existing = session.scalars(
            select(EmergencyStopRecord)
            .where(EmergencyStopRecord.scope == scope)
            .with_for_update()
        ).first()
        if existing is None:
            raise
        return existing


def trigger_emergency_stop(
    session: Session,
    req: TriggerEmergencyStopRequest,
    *,
    now_utc: datetime | None = None,
) -> EmergencyStopDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    clean_reason = sanitize_failure_reason(req.reason)
    row = _get_or_create_stop_row(session, req.scope, ts)
    row.active = True
    row.reason = clean_reason
    row.triggered_by = req.actor
    row.triggered_at = ts
    row.version = int(row.version) + 1
    row.updated_at = ts

    session.add(
        EmergencyStopEventRecord(
            event_id=_new_id("stop-evt"),
            scope=req.scope,
            action="triggered",
            reason=clean_reason,
            actor=req.actor,
            correlation_id=req.correlation_id,
            created_at=ts,
        )
    )
    session.commit()
    return _stop_to_dto(row, req.scope)


def resume_emergency_stop(
    session: Session,
    req: ResumeEmergencyStopRequest,
    *,
    now_utc: datetime | None = None,
) -> EmergencyStopDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    expected = f"{RESUME_CONFIRMATION_PREFIX}{req.scope.upper()}"
    clean_reason = sanitize_failure_reason(req.reason)
    if req.confirmation_phrase.strip() != expected:
        session.add(
            EmergencyStopEventRecord(
                event_id=_new_id("stop-evt"),
                scope=req.scope,
                action="resume_denied",
                reason=f"Invalid confirmation phrase ({clean_reason})"[:256],
                actor=req.actor,
                correlation_id=req.correlation_id,
                created_at=ts,
            )
        )
        session.commit()
        raise EmergencyStopError(f"Invalid confirmation phrase; expected '{expected}'")

    row = _get_or_create_stop_row(session, req.scope, ts)
    row.active = False
    row.resumed_by = req.actor
    row.resumed_at = ts
    row.resume_reason = clean_reason
    row.version = int(row.version) + 1
    row.updated_at = ts

    session.add(
        EmergencyStopEventRecord(
            event_id=_new_id("stop-evt"),
            scope=req.scope,
            action="resumed",
            reason=clean_reason,
            actor=req.actor,
            correlation_id=req.correlation_id,
            created_at=ts,
        )
    )
    session.commit()
    return _stop_to_dto(row, req.scope)


# ---------------------------------------------------------------------------
# Q454, Q456, Q460: Alert policies & TOML schema validator
# ---------------------------------------------------------------------------


class AlertPolicyInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    policy_version: str = Field(default="v1", min_length=1, max_length=64)
    dedupe_window_seconds: int = Field(default=300, ge=0, le=86400)
    quiet_hours_start_utc: int = Field(default=22, ge=0, le=23)
    quiet_hours_end_utc: int = Field(default=7, ge=0, le=23)
    escalation_threshold_count: int = Field(default=3, ge=1, le=1000)
    heartbeat_timeout_seconds: int = Field(default=90, ge=10, le=86400)
    allow_critical_during_quiet_hours: bool = True
    email_enabled: bool = False
    posthog_enabled: bool = False


class AlertPolicyDTO(AlertPolicyInputDTO):
    model_config = ConfigDict(frozen=True)

    content_hash: str
    updated_at: str


def default_alert_policy_input(environment: Environment) -> AlertPolicyInputDTO:
    return AlertPolicyInputDTO(environment=environment)


def _policy_input_to_dto(inp: AlertPolicyInputDTO) -> AlertPolicyDTO:
    return AlertPolicyDTO(
        environment=inp.environment,
        policy_version=inp.policy_version,
        dedupe_window_seconds=inp.dedupe_window_seconds,
        quiet_hours_start_utc=inp.quiet_hours_start_utc,
        quiet_hours_end_utc=inp.quiet_hours_end_utc,
        escalation_threshold_count=inp.escalation_threshold_count,
        heartbeat_timeout_seconds=inp.heartbeat_timeout_seconds,
        allow_critical_during_quiet_hours=inp.allow_critical_during_quiet_hours,
        email_enabled=inp.email_enabled,
        posthog_enabled=inp.posthog_enabled,
        content_hash=_compute_policy_hash(inp),
        updated_at=_format_utc(datetime.now(tz=UTC)),
    )


def parse_alert_policy_toml(raw_toml: str) -> AlertPolicyDTO:
    """Validate a data-only TOML alert policy pack and pin its SHA-256 hash."""
    try:
        parsed = tomllib.loads(raw_toml)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"Invalid TOML alert policy: {exc}") from exc
    inp = AlertPolicyInputDTO.model_validate(parsed)
    return _policy_input_to_dto(inp)


def _policy_to_dto(row: AlertPolicyRecord) -> AlertPolicyDTO:
    return AlertPolicyDTO(
        environment=_narrow_env(row.environment),
        policy_version=row.policy_version,
        dedupe_window_seconds=row.dedupe_window_seconds,
        quiet_hours_start_utc=row.quiet_hours_start_utc,
        quiet_hours_end_utc=row.quiet_hours_end_utc,
        escalation_threshold_count=row.escalation_threshold_count,
        heartbeat_timeout_seconds=row.heartbeat_timeout_seconds,
        allow_critical_during_quiet_hours=row.allow_critical_during_quiet_hours,
        email_enabled=row.email_enabled,
        posthog_enabled=row.posthog_enabled,
        content_hash=row.content_hash,
        updated_at=_format_utc(row.updated_at),
    )


def get_alert_policy(session: Session, environment: Environment) -> AlertPolicyDTO:
    row = session.get(AlertPolicyRecord, environment)
    if row is not None:
        return _policy_to_dto(row)
    return _policy_input_to_dto(default_alert_policy_input(environment))


def upsert_alert_policy(
    session: Session,
    inp: AlertPolicyInputDTO,
    *,
    now_utc: datetime | None = None,
) -> AlertPolicyDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    digest = _compute_policy_hash(inp)
    row = session.scalars(
        select(AlertPolicyRecord)
        .where(AlertPolicyRecord.environment == inp.environment)
        .with_for_update()
    ).first()
    if row is None:
        candidate = AlertPolicyRecord(
            environment=inp.environment,
            policy_version=inp.policy_version,
            dedupe_window_seconds=inp.dedupe_window_seconds,
            quiet_hours_start_utc=inp.quiet_hours_start_utc,
            quiet_hours_end_utc=inp.quiet_hours_end_utc,
            escalation_threshold_count=inp.escalation_threshold_count,
            heartbeat_timeout_seconds=inp.heartbeat_timeout_seconds,
            allow_critical_during_quiet_hours=inp.allow_critical_during_quiet_hours,
            email_enabled=inp.email_enabled,
            posthog_enabled=inp.posthog_enabled,
            content_hash=digest,
            updated_at=ts,
        )
        try:
            with session.begin_nested():
                session.add(candidate)
                session.flush()
            session.commit()
            return _policy_to_dto(candidate)
        except IntegrityError:
            row = session.scalars(
                select(AlertPolicyRecord)
                .where(AlertPolicyRecord.environment == inp.environment)
                .with_for_update()
            ).first()
            if row is None:
                raise
    row.policy_version = inp.policy_version
    row.dedupe_window_seconds = inp.dedupe_window_seconds
    row.quiet_hours_start_utc = inp.quiet_hours_start_utc
    row.quiet_hours_end_utc = inp.quiet_hours_end_utc
    row.escalation_threshold_count = inp.escalation_threshold_count
    row.heartbeat_timeout_seconds = inp.heartbeat_timeout_seconds
    row.allow_critical_during_quiet_hours = inp.allow_critical_during_quiet_hours
    row.email_enabled = inp.email_enabled
    row.posthog_enabled = inp.posthog_enabled
    row.content_hash = digest
    row.updated_at = ts
    session.commit()
    return _policy_to_dto(row)


def is_within_quiet_hours(
    now_utc: datetime,
    start_hour_utc: int,
    end_hour_utc: int,
) -> bool:
    """Return True if now_utc falls inside [start_hour_utc, end_hour_utc)."""
    if start_hour_utc == end_hour_utc:
        return False
    hour = _ensure_utc(now_utc).hour
    if start_hour_utc < end_hour_utc:
        return start_hour_utc <= hour < end_hour_utc
    return hour >= start_hour_utc or hour < end_hour_utc


# ---------------------------------------------------------------------------
# Q451, Q455, Q456, Q460-Q462: Incident grouping, escalation & remediation
# ---------------------------------------------------------------------------


class IncidentReportInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    category: str = Field(min_length=1, max_length=64)
    component: str = Field(min_length=1, max_length=64)
    error_code: str = Field(min_length=1, max_length=64)
    severity: Severity
    impact: str = Field(min_length=1, max_length=256)
    message: str = Field(min_length=1, max_length=256)
    actionable_hint: str = Field(min_length=1, max_length=256)
    remediation_action: RemediationAction = "none"
    correlation_id: str | None = Field(default=None, max_length=128)


class IncidentDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    incident_id: str
    environment: Environment
    fingerprint: str
    category: str
    component: str
    error_code: str
    severity: Severity
    impact: str
    status: IncidentStatus
    escalation_level: int
    occurrence_count: int
    sanitized_message: str
    actionable_hint: str
    remediation_action: RemediationAction
    deep_link: str
    correlation_id: str | None
    alert_suppressed: bool
    suppression_reason: str | None
    first_seen_at: str
    last_seen_at: str
    resolved_at: str | None
    resolution_reason: str | None


def compute_incident_fingerprint(
    environment: Environment,
    category: str,
    component: str,
    error_code: str,
) -> str:
    raw = f"{environment}|{category.strip().lower()}|{component.strip().lower()}|{error_code.strip().upper()}"
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()[:32]


def _incident_to_dto(row: IncidentRecord) -> IncidentDTO:
    return IncidentDTO(
        incident_id=row.incident_id,
        environment=_narrow_env(row.environment),
        fingerprint=row.fingerprint,
        category=row.category,
        component=row.component,
        error_code=row.error_code,
        severity=_narrow_severity(row.severity),
        impact=row.impact,
        status=_narrow_incident_status(row.status),
        escalation_level=row.escalation_level,
        occurrence_count=int(row.occurrence_count),
        sanitized_message=row.sanitized_message,
        actionable_hint=row.actionable_hint,
        remediation_action=_narrow_remediation(row.remediation_action),
        deep_link=row.deep_link,
        correlation_id=row.correlation_id,
        alert_suppressed=row.alert_suppressed,
        suppression_reason=row.suppression_reason,
        first_seen_at=_format_utc(row.first_seen_at),
        last_seen_at=_format_utc(row.last_seen_at),
        resolved_at=_format_utc(row.resolved_at) if row.resolved_at else None,
        resolution_reason=row.resolution_reason,
    )


def _should_suppress_alert(
    *,
    policy: AlertPolicyDTO,
    severity: Severity,
    now_utc: datetime,
    last_alerted_at: datetime | None,
) -> tuple[bool, str | None]:
    if last_alerted_at is not None and policy.dedupe_window_seconds > 0:
        elapsed = (_ensure_utc(now_utc) - _ensure_utc(last_alerted_at)).total_seconds()
        if elapsed < policy.dedupe_window_seconds:
            return True, "deduplicated"
    if is_within_quiet_hours(
        now_utc, policy.quiet_hours_start_utc, policy.quiet_hours_end_utc
    ):
        if severity == "critical" and policy.allow_critical_during_quiet_hours:
            return False, None
        return True, "quiet_hours"
    return False, None


def record_incident(
    session: Session,
    req: IncidentReportInputDTO,
    *,
    now_utc: datetime | None = None,
    email_sink: SimulatedEmailSink | None = None,
    commit: bool = True,
) -> IncidentDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    policy = get_alert_policy(session, req.environment)
    fp = compute_incident_fingerprint(
        req.environment, req.category, req.component, req.error_code
    )
    active_stmt = (
        select(IncidentRecord)
        .where(
            IncidentRecord.environment == req.environment,
            IncidentRecord.fingerprint == fp,
            IncidentRecord.status.in_(["open", "acknowledged"]),
        )
        .with_for_update()
    )
    existing = session.scalars(active_stmt).first()
    row: IncidentRecord | None = None

    if existing is None:
        inc_id = _new_id("inc")
        deep_link = f"/operations/incidents/{inc_id}"
        suppressed, supp_reason = _should_suppress_alert(
            policy=policy,
            severity=req.severity,
            now_utc=ts,
            last_alerted_at=None,
        )
        candidate = IncidentRecord(
            incident_id=inc_id,
            environment=req.environment,
            fingerprint=fp,
            category=sanitize_failure_reason(req.category)[:64],
            component=sanitize_failure_reason(req.component)[:64],
            error_code=sanitize_failure_reason(req.error_code)[:64],
            severity=req.severity,
            impact=sanitize_failure_reason(req.impact),
            status="open",
            escalation_level=0,
            occurrence_count=1,
            sanitized_message=sanitize_failure_reason(req.message),
            actionable_hint=sanitize_failure_reason(req.actionable_hint),
            remediation_action=req.remediation_action,
            deep_link=deep_link,
            correlation_id=req.correlation_id,
            alert_suppressed=suppressed,
            suppression_reason=supp_reason,
            last_alerted_at=None if suppressed else ts,
            first_seen_at=ts,
            last_seen_at=ts,
        )
        try:
            with session.begin_nested():
                session.add(candidate)
                session.flush()
            row = candidate
            existing = None
        except IntegrityError:
            existing = session.scalars(active_stmt).first()
            if existing is None:
                raise

    if existing is not None:
        row = existing
        row.occurrence_count = int(row.occurrence_count) + 1
        row.last_seen_at = ts
        row.sanitized_message = sanitize_failure_reason(req.message)
        if (
            _SEVERITY_ORDER[req.severity]
            > _SEVERITY_ORDER[_narrow_severity(row.severity)]
        ):
            row.severity = req.severity
        if row.occurrence_count >= policy.escalation_threshold_count:
            expected_level = row.occurrence_count // policy.escalation_threshold_count
            if expected_level > row.escalation_level:
                steps = expected_level - row.escalation_level
                row.escalation_level = expected_level
                new_sev = _narrow_severity(row.severity)
                for _ in range(steps):
                    new_sev = _escalate_severity(new_sev)
                row.severity = new_sev
        suppressed, supp_reason = _should_suppress_alert(
            policy=policy,
            severity=_narrow_severity(row.severity),
            now_utc=ts,
            last_alerted_at=row.last_alerted_at,
        )
        row.alert_suppressed = suppressed
        row.suppression_reason = supp_reason
        if not suppressed:
            row.last_alerted_at = ts

    if row is None:
        raise RuntimeError("Internal error: incident row was not initialized")
    if commit:
        session.commit()
    else:
        session.flush()

    if not row.alert_suppressed and email_sink is not None and policy.email_enabled:
        email_sink.send(
            EmailAlertMessage(
                subject=f"[Maxfolio {row.severity.upper()}] {row.component}: {row.error_code}",
                severity=_narrow_severity(row.severity),
                environment=req.environment,
                deep_link=row.deep_link,
                correlation_id=row.correlation_id,
                body=f"{row.sanitized_message} | Hint: {row.actionable_hint}",
            )
        )

    return _incident_to_dto(row)


def list_incidents(
    session: Session,
    *,
    environment: Environment | None = None,
    status: IncidentStatus | None = None,
    limit: int = 100,
) -> list[IncidentDTO]:
    stmt = select(IncidentRecord)
    if environment is not None:
        stmt = stmt.where(IncidentRecord.environment == environment)
    if status is not None:
        stmt = stmt.where(IncidentRecord.status == status)
    stmt = stmt.order_by(IncidentRecord.last_seen_at.desc()).limit(
        max(1, min(limit, 500))
    )
    rows = session.scalars(stmt).all()
    return [_incident_to_dto(r) for r in rows]


def resolve_incident(
    session: Session,
    incident_id: str,
    reason: str,
    *,
    now_utc: datetime | None = None,
) -> IncidentDTO:
    row = session.get(IncidentRecord, incident_id)
    if row is None:
        raise IncidentNotFoundError(f"Unknown incident: {incident_id}")
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    row.status = "resolved"
    row.resolved_at = ts
    row.resolution_reason = sanitize_failure_reason(reason)
    session.commit()
    return _incident_to_dto(row)


# ---------------------------------------------------------------------------
# Q463: Heartbeats & missing-heartbeat email alerts
# ---------------------------------------------------------------------------


class HeartbeatInputDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    environment: Environment
    service_name: str = Field(min_length=1, max_length=64)
    expected_interval_seconds: int = Field(default=30, ge=5, le=86400)
    correlation_id: str | None = Field(default=None, max_length=128)


class HeartbeatStatusDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    service_name: str
    expected_interval_seconds: int
    last_seen_at: str
    age_seconds: float
    overdue: bool
    missed_alert_sent: bool


def record_heartbeat(
    session: Session,
    inp: HeartbeatInputDTO,
    *,
    now_utc: datetime | None = None,
) -> HeartbeatStatusDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    stmt = (
        select(HeartbeatRecord)
        .where(
            HeartbeatRecord.environment == inp.environment,
            HeartbeatRecord.service_name == inp.service_name,
        )
        .with_for_update()
    )
    row = session.scalars(stmt).first()
    if row is None:
        candidate = HeartbeatRecord(
            environment=inp.environment,
            service_name=inp.service_name,
            expected_interval_seconds=inp.expected_interval_seconds,
            last_seen_at=ts,
            missed_alert_sent=False,
            correlation_id=inp.correlation_id,
            updated_at=ts,
        )
        try:
            with session.begin_nested():
                session.add(candidate)
                session.flush()
            session.commit()
            return HeartbeatStatusDTO(
                environment=inp.environment,
                service_name=inp.service_name,
                expected_interval_seconds=candidate.expected_interval_seconds,
                last_seen_at=_format_utc(ts),
                age_seconds=0.0,
                overdue=False,
                missed_alert_sent=False,
            )
        except IntegrityError:
            row = session.scalars(stmt).first()
            if row is None:
                raise
    row.expected_interval_seconds = inp.expected_interval_seconds
    row.last_seen_at = ts
    row.missed_alert_sent = False
    row.correlation_id = inp.correlation_id
    row.updated_at = ts
    session.commit()
    return HeartbeatStatusDTO(
        environment=inp.environment,
        service_name=inp.service_name,
        expected_interval_seconds=row.expected_interval_seconds,
        last_seen_at=_format_utc(ts),
        age_seconds=0.0,
        overdue=False,
        missed_alert_sent=False,
    )


def evaluate_heartbeats(
    session: Session,
    environment: Environment,
    *,
    now_utc: datetime | None = None,
    email_sink: SimulatedEmailSink | None = None,
    read_only: bool = False,
) -> list[HeartbeatStatusDTO]:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    rows = session.scalars(
        select(HeartbeatRecord).where(HeartbeatRecord.environment == environment)
    ).all()
    statuses: list[HeartbeatStatusDTO] = []
    for row in rows:
        age = max(0.0, (ts - _ensure_utc(row.last_seen_at)).total_seconds())
        timeout = max(row.expected_interval_seconds * 2, 10)
        overdue = age > timeout
        if not read_only and overdue and not row.missed_alert_sent:
            inc = record_incident(
                session,
                IncidentReportInputDTO(
                    environment=environment,
                    category="heartbeat",
                    component=row.service_name,
                    error_code="MISSING_HEARTBEAT",
                    severity="error",
                    impact="Service liveness unconfirmed",
                    message=f"No heartbeat from {row.service_name} for {int(age)}s",
                    actionable_hint="Inspect worker process logs and Temporal connectivity",
                    remediation_action="mark_capability_degraded",
                    correlation_id=row.correlation_id,
                ),
                now_utc=ts,
                commit=False,
            )
            if email_sink is not None:
                sent = email_sink.send(
                    EmailAlertMessage(
                        subject=f"[Maxfolio ALERT] Missing heartbeat: {row.service_name}",
                        severity="error",
                        environment=environment,
                        deep_link=inc.deep_link,
                        correlation_id=row.correlation_id,
                        body=f"Service {row.service_name} missed heartbeat ({int(age)}s > {timeout}s).",
                    )
                )
                if sent:
                    row.missed_alert_sent = True
                    row.updated_at = ts
            session.commit()
        statuses.append(
            HeartbeatStatusDTO(
                environment=environment,
                service_name=row.service_name,
                expected_interval_seconds=row.expected_interval_seconds,
                last_seen_at=_format_utc(row.last_seen_at),
                age_seconds=round(age, 2),
                overdue=overdue,
                missed_alert_sent=row.missed_alert_sent,
            )
        )
    return statuses


# ---------------------------------------------------------------------------
# Q465: Reproducible metric anomaly detection
# ---------------------------------------------------------------------------


class MetricSampleDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    error_rate: float = Field(ge=0.0, le=1.0)
    queue_drop_ratio: float = Field(ge=0.0, le=1.0)
    memory_used_ratio: float = Field(ge=0.0, le=1.0)
    worker_throughput_per_min: float = Field(ge=0.0)


class MetricThresholdsDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    max_error_rate: float = 0.05
    max_queue_drop_ratio: float = 0.01
    max_memory_used_ratio: float = 0.85
    min_worker_throughput_per_min: float = 5.0


class AnomalyFindingDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    code: str
    severity: Severity
    observed: float
    threshold: float
    summary: str


def detect_metric_anomalies(
    sample: MetricSampleDTO,
    thresholds: MetricThresholdsDTO,
) -> list[AnomalyFindingDTO]:
    findings: list[AnomalyFindingDTO] = []
    if sample.error_rate > thresholds.max_error_rate:
        findings.append(
            AnomalyFindingDTO(
                code="error_rate_high",
                severity="error",
                observed=sample.error_rate,
                threshold=thresholds.max_error_rate,
                summary="Observed error rate exceeds policy threshold",
            )
        )
    if sample.queue_drop_ratio > thresholds.max_queue_drop_ratio:
        findings.append(
            AnomalyFindingDTO(
                code="queue_drop_high",
                severity="warning",
                observed=sample.queue_drop_ratio,
                threshold=thresholds.max_queue_drop_ratio,
                summary="Telemetry delivery queue drop ratio exceeded threshold",
            )
        )
    if sample.memory_used_ratio > thresholds.max_memory_used_ratio:
        findings.append(
            AnomalyFindingDTO(
                code="memory_ratio_high",
                severity="warning",
                observed=sample.memory_used_ratio,
                threshold=thresholds.max_memory_used_ratio,
                summary="Worker memory ratio exceeded threshold",
            )
        )
    if sample.worker_throughput_per_min < thresholds.min_worker_throughput_per_min:
        findings.append(
            AnomalyFindingDTO(
                code="throughput_low",
                severity="warning",
                observed=sample.worker_throughput_per_min,
                threshold=thresholds.min_worker_throughput_per_min,
                summary="Worker throughput fell below expected floor",
            )
        )
    return findings


# ---------------------------------------------------------------------------
# Q448-Q450, Q458-Q459, Q464, Q466-Q468: Local diagnostics & digests
# ---------------------------------------------------------------------------


class PrivacySelfCheckDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    financial_fields_blocked: bool
    replay_enabled: bool
    telemetry_mode: Literal["offline_simulated"]
    allowlisted_key_count: int


class ExternalIntegrationStatusDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    name: str
    status: Literal["disabled", "simulated_offline"]
    optional: bool
    note: str


class LocalDiagnosticsDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    environment: Environment
    checked_at: str
    layered_health: LayeredHealthResponseDTO
    emergency_stop_active: bool
    emergency_stops: list[EmergencyStopDTO]
    heartbeats: list[HeartbeatStatusDTO]
    open_incident_count: int
    schema_versions: dict[str, str]
    privacy_check: PrivacySelfCheckDTO
    optional_integrations: list[ExternalIntegrationStatusDTO]
    recent_history: list[OperationalEventDTO]


class HealthDigestDTO(BaseModel):
    model_config = ConfigDict(frozen=True)

    template_name: str
    environment: Environment
    generated_at: str
    core_readiness: bool
    emergency_stop_active: bool
    open_incident_count: int
    overdue_heartbeat_count: int
    unresolved_summaries: list[str]
    next_scheduled_hint: str


class SimulateTelemetryRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_name: str = Field(min_length=1, max_length=64)
    environment: Environment = "simulated"
    component: str = Field(default="api", min_length=1, max_length=64)
    posthog_online: bool = False
    metadata: dict[str, object] = Field(default_factory=dict)


class SimulateTelemetryResponse(BaseModel):
    model_config = ConfigDict(frozen=True)

    accepted: bool
    replay_enabled: bool
    sanitized_metadata: dict[str, str | int | float | bool]
    posthog_delivered: int
    posthog_offline_failures: int
    queue_dropped: int


def _optional_integrations() -> list[ExternalIntegrationStatusDTO]:
    return [
        ExternalIntegrationStatusDTO(
            name="posthog",
            status="simulated_offline",
            optional=True,
            note="Offline simulated sink; zero network calls, replay off",
        ),
        ExternalIntegrationStatusDTO(
            name="email",
            status="simulated_offline",
            optional=True,
            note="Simulated alert sink with privacy-safe deep links",
        ),
        ExternalIntegrationStatusDTO(
            name="push",
            status="disabled",
            optional=True,
            note="Future notification channel",
        ),
        ExternalIntegrationStatusDTO(
            name="webhook",
            status="disabled",
            optional=True,
            note="Future notification channel",
        ),
        ExternalIntegrationStatusDTO(
            name="bitwarden",
            status="disabled",
            optional=True,
            note="Optional machine secrets integration (unconfigured)",
        ),
        ExternalIntegrationStatusDTO(
            name="github",
            status="disabled",
            optional=True,
            note="Optional external tooling metadata only",
        ),
        ExternalIntegrationStatusDTO(
            name="tailscale",
            status="disabled",
            optional=True,
            note="Optional private network overlay (unconfigured)",
        ),
    ]


def build_local_diagnostics(
    session: Session,
    environment: Environment,
    *,
    now_utc: datetime | None = None,
) -> LocalDiagnosticsDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    checked_at = _format_utc(ts)
    snapshot = SystemResourceProbe(session=session).snapshot()
    decision = evaluate_resource_pressure(snapshot, ResourceThresholdsDTO())
    extra_caps = load_persisted_capabilities(session, environment=environment)
    layered = build_layered_health(
        environment=environment,
        resource_decision=decision,
        checked_at=checked_at,
        execution_enabled=False,
        extra_capabilities=extra_caps,
    )
    stops = list_emergency_stops(session)
    stop_active = any(s.active and s.scope in ("global", environment) for s in stops)
    heartbeats = evaluate_heartbeats(session, environment, now_utc=ts, read_only=True)
    open_incidents = list_incidents(session, environment=environment, status="open")
    history = list_operational_events(session, environment=environment, limit=25)
    return LocalDiagnosticsDTO(
        environment=environment,
        checked_at=checked_at,
        layered_health=layered,
        emergency_stop_active=stop_active,
        emergency_stops=stops,
        heartbeats=heartbeats,
        open_incident_count=len(open_incidents),
        schema_versions=dict(_SCHEMA_VERSIONS),
        privacy_check=PrivacySelfCheckDTO(
            financial_fields_blocked=True,
            replay_enabled=False,
            telemetry_mode="offline_simulated",
            allowlisted_key_count=len(ALLOWED_TELEMETRY_KEYS),
        ),
        optional_integrations=_optional_integrations(),
        recent_history=history,
    )


def build_health_digest(
    session: Session,
    environment: Environment,
    template_name: str = "daily_health",
    *,
    now_utc: datetime | None = None,
) -> HealthDigestDTO:
    ts = _ensure_utc(now_utc or datetime.now(tz=UTC))
    diag = build_local_diagnostics(session, environment, now_utc=ts)
    open_incidents = list_incidents(session, environment=environment, status="open")
    overdue_count = sum(1 for h in diag.heartbeats if h.overdue)
    summaries = [
        f"[{i.severity.upper()}] {i.component}/{i.error_code} (x{i.occurrence_count})"
        for i in open_incidents[:10]
    ]
    next_hint = _format_utc(ts + timedelta(hours=24))
    return HealthDigestDTO(
        template_name=sanitize_failure_reason(template_name)[:64],
        environment=environment,
        generated_at=_format_utc(ts),
        core_readiness=diag.layered_health.core_readiness,
        emergency_stop_active=diag.emergency_stop_active,
        open_incident_count=len(open_incidents),
        overdue_heartbeat_count=overdue_count,
        unresolved_summaries=summaries,
        next_scheduled_hint=next_hint,
    )
