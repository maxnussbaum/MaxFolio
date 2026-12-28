"""TDD tests for M23c health reporting, allowlisted telemetry, incidents, and emergency stops."""

from collections.abc import Generator
from datetime import UTC, datetime, timedelta
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from maxfolio import api as api_module
from maxfolio import db as db_module
from maxfolio.db import Base, EmergencyStopEventRecord
from maxfolio.observability import (
    ALLOWED_REMEDIATION_ACTIONS,
    ALLOWED_TELEMETRY_KEYS,
    FORBIDDEN_FINANCIAL_KEYS,
    AlertPolicyInputDTO,
    BoundedDeliveryQueue,
    EmergencyStopError,
    HeartbeatInputDTO,
    IncidentDTO,
    IncidentReportInputDTO,
    MetricSampleDTO,
    MetricThresholdsDTO,
    ResumeEmergencyStopRequest,
    SimulatedEmailSink,
    SimulatedPostHogSink,
    SimulateTelemetryResponse,
    TelemetryEventDTO,
    TriggerEmergencyStopRequest,
    build_health_digest,
    build_local_diagnostics,
    compute_incident_fingerprint,
    detect_metric_anomalies,
    evaluate_heartbeats,
    is_emergency_stopped,
    is_within_quiet_hours,
    list_emergency_stop_events,
    list_emergency_stops,
    list_incidents,
    list_operational_events,
    parse_alert_policy_toml,
    record_heartbeat,
    record_incident,
    redact_metadata,
    resolve_incident,
    resume_emergency_stop,
    trigger_emergency_stop,
    upsert_alert_policy,
)
from pydantic import ValidationError
from sqlalchemy import create_engine, select
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool


@pytest.fixture
def sqlite_engine() -> Generator[Engine, None, None]:
    engine = create_engine(
        "sqlite+pysqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    yield engine
    engine.dispose()


@pytest.fixture
def db_session(sqlite_engine: Engine) -> Generator[Session, None, None]:
    with Session(sqlite_engine) as session:
        yield session


def test_telemetry_rejects_extra_and_financial_fields() -> None:
    event = TelemetryEventDTO(
        event_name="workflow_completed",
        environment="simulated",
        component="worker",
        workflow_kind="reconcile",
        status="ok",
        severity="info",
        error_code=None,
        duration_ms=42,
        queue_depth=3,
        memory_used_ratio=0.45,
        schema_version="1",
        correlation_id="corr-123",
    )
    assert event.replay_enabled is False

    with pytest.raises(ValidationError):
        TelemetryEventDTO.model_validate(
            {
                "event_name": "workflow_completed",
                "environment": "simulated",
                "component": "worker",
                "replay_enabled": True,
            }
        )

    with pytest.raises(ValidationError):
        TelemetryEventDTO.model_validate(
            {
                "event_name": "order_submitted",
                "environment": "simulated",
                "component": "broker",
                "balance": "12345.67",
            }
        )


@given(
    key=st.sampled_from(sorted(FORBIDDEN_FINANCIAL_KEYS)),
    val=st.text(min_size=1, max_size=32),
)
@settings(max_examples=40, deadline=None)
def test_redact_metadata_blocks_all_financial_keys(key: str, val: str) -> None:
    cleaned = redact_metadata({key: val, "component": "worker\n\x00ok"})
    assert key not in cleaned
    assert cleaned == {"component": "worker ok"}


@given(
    extra_keys=st.lists(
        st.text(
            alphabet=st.characters(whitelist_categories=("Ll",)),
            min_size=1,
            max_size=16,
        ).filter(lambda k: k not in ALLOWED_TELEMETRY_KEYS),
        min_size=0,
        max_size=8,
    )
)
@settings(max_examples=40, deadline=None)
def test_redact_metadata_only_keeps_allowlisted_keys(extra_keys: list[str]) -> None:
    raw: dict[str, object] = {k: "secret" for k in extra_keys}
    raw["status"] = "healthy"
    raw["duration_ms"] = 12
    cleaned = redact_metadata(raw)
    assert set(cleaned.keys()).issubset(ALLOWED_TELEMETRY_KEYS)
    assert cleaned["status"] == "healthy"
    assert cleaned["duration_ms"] == 12


def test_bounded_queue_never_blocks_and_counts_drops() -> None:
    q: BoundedDeliveryQueue[TelemetryEventDTO] = BoundedDeliveryQueue(max_size=2)
    events = [
        TelemetryEventDTO(
            event_name=f"evt_{i}",
            environment="simulated",
            component="worker",
        )
        for i in range(4)
    ]
    assert q.enqueue(events[0]) is True
    assert q.enqueue(events[1]) is True
    assert q.enqueue(events[2]) is False
    assert q.enqueue(events[3]) is False
    assert q.dropped_count == 2
    assert q.depth == 2

    offline_posthog = SimulatedPostHogSink(online=False)
    drained = q.flush(offline_posthog.deliver)
    assert drained == 0
    assert offline_posthog.offline_failures == 2
    assert offline_posthog.delivered_count == 0


def test_quiet_hours_wraparound_and_same_day() -> None:
    # Overnight window 22:00 - 07:00 UTC
    assert is_within_quiet_hours(datetime(2026, 1, 1, 23, 0, tzinfo=UTC), 22, 7) is True
    assert is_within_quiet_hours(datetime(2026, 1, 1, 3, 0, tzinfo=UTC), 22, 7) is True
    assert (
        is_within_quiet_hours(datetime(2026, 1, 1, 12, 0, tzinfo=UTC), 22, 7) is False
    )
    # Same-day window 01:00 - 05:00 UTC
    assert is_within_quiet_hours(datetime(2026, 1, 1, 2, 0, tzinfo=UTC), 1, 5) is True
    assert is_within_quiet_hours(datetime(2026, 1, 1, 6, 0, tzinfo=UTC), 1, 5) is False
    # Disabled window (start == end)
    assert is_within_quiet_hours(datetime(2026, 1, 1, 3, 0, tzinfo=UTC), 8, 8) is False


def test_parse_alert_policy_toml_valid_and_fail_closed() -> None:
    valid_toml = """
environment = "simulated"
policy_version = "v1"
dedupe_window_seconds = 300
quiet_hours_start_utc = 22
quiet_hours_end_utc = 7
escalation_threshold_count = 3
heartbeat_timeout_seconds = 60
allow_critical_during_quiet_hours = true
email_enabled = true
posthog_enabled = false
"""
    policy = parse_alert_policy_toml(valid_toml)
    assert policy.environment == "simulated"
    assert len(policy.content_hash) == 64

    bad_toml = valid_toml + '\nscript = "rm -rf /"\n'
    with pytest.raises(ValidationError):
        parse_alert_policy_toml(bad_toml)

    with pytest.raises(ValueError, match="Invalid TOML"):
        parse_alert_policy_toml("not = [valid toml")


def test_emergency_stop_isolation_persistence_and_explicit_resume(
    db_session: Session,
) -> None:
    now = datetime(2026, 12, 27, 16, 0, tzinfo=UTC)
    assert is_emergency_stopped(db_session, "simulated") is False
    assert is_emergency_stopped(db_session, "live") is False

    # Trigger simulated stop only
    stop_sim = trigger_emergency_stop(
        db_session,
        TriggerEmergencyStopRequest(
            scope="simulated",
            reason="Simulated drill",
            actor="operator",
            correlation_id="corr-stop-1",
        ),
        now_utc=now,
    )
    assert stop_sim.active is True
    assert stop_sim.version == 1
    assert is_emergency_stopped(db_session, "simulated") is True
    assert is_emergency_stopped(db_session, "live") is False

    # Wrong confirmation phrase must fail closed and audit resume_denied
    with pytest.raises(EmergencyStopError, match="confirmation"):
        resume_emergency_stop(
            db_session,
            ResumeEmergencyStopRequest(
                scope="simulated",
                reason="Drill complete",
                confirmation_phrase="RESUME WRONG",
                actor="operator",
            ),
            now_utc=now + timedelta(minutes=1),
        )
    assert is_emergency_stopped(db_session, "simulated") is True

    # Global stop blocks all environments and cannot be cleared by per-env resume
    trigger_emergency_stop(
        db_session,
        TriggerEmergencyStopRequest(
            scope="global",
            reason="Global safety halt",
            actor="operator",
        ),
        now_utc=now + timedelta(minutes=2),
    )
    assert is_emergency_stopped(db_session, "live") is True
    assert is_emergency_stopped(db_session, "research") is True

    resume_emergency_stop(
        db_session,
        ResumeEmergencyStopRequest(
            scope="simulated",
            reason="Sim cleared",
            confirmation_phrase="RESUME SIMULATED",
            actor="operator",
        ),
        now_utc=now + timedelta(minutes=3),
    )
    # Still blocked by global!
    assert is_emergency_stopped(db_session, "simulated") is True
    assert is_emergency_stopped(db_session, "live") is True

    resume_emergency_stop(
        db_session,
        ResumeEmergencyStopRequest(
            scope="global",
            reason="Global cleared after review",
            confirmation_phrase="RESUME GLOBAL",
            actor="operator",
        ),
        now_utc=now + timedelta(minutes=4),
    )
    assert is_emergency_stopped(db_session, "simulated") is False
    assert is_emergency_stopped(db_session, "live") is False

    events = list_emergency_stop_events(db_session)
    actions = [e.action for e in events]
    assert "triggered" in actions
    assert "resume_denied" in actions
    assert "resumed" in actions

    # Check raw append-only table count matches
    raw_rows = db_session.scalars(select(EmergencyStopEventRecord)).all()
    assert len(raw_rows) == len(events)
    assert len(list_emergency_stops(db_session)) == 5


def test_incident_grouping_dedupe_quiet_hours_and_escalation(
    db_session: Session,
) -> None:
    upsert_alert_policy(
        db_session,
        AlertPolicyInputDTO(
            environment="simulated",
            policy_version="v1",
            dedupe_window_seconds=300,
            quiet_hours_start_utc=22,
            quiet_hours_end_utc=7,
            escalation_threshold_count=2,
            heartbeat_timeout_seconds=60,
            allow_critical_during_quiet_hours=True,
            email_enabled=True,
            posthog_enabled=False,
        ),
        now_utc=datetime(2026, 12, 27, 10, 0, tzinfo=UTC),
    )

    email_sink = SimulatedEmailSink(online=True)
    req = IncidentReportInputDTO(
        environment="simulated",
        category="dependency",
        component="posthog",
        error_code="OFFLINE_TIMEOUT",
        severity="warning",
        impact="Telemetry buffered locally",
        message="PostHog unreachable",
        actionable_hint="Inspect local queue depth and network policy",
        remediation_action="mark_capability_degraded",
        correlation_id="corr-inc-1",
    )
    t0 = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
    inc1 = record_incident(db_session, req, now_utc=t0, email_sink=email_sink)
    assert inc1.occurrence_count == 1
    assert inc1.escalation_level == 0
    assert inc1.deep_link.startswith("/operations/incidents/")
    assert inc1.alert_suppressed is False
    assert len(email_sink.sent) == 1

    # Recurring within dedupe window groups and escalates, suppressing duplicate email
    inc2 = record_incident(
        db_session,
        req,
        now_utc=t0 + timedelta(seconds=60),
        email_sink=email_sink,
    )
    assert inc2.incident_id == inc1.incident_id
    assert inc2.occurrence_count == 2
    assert inc2.escalation_level == 1
    assert inc2.alert_suppressed is True
    assert inc2.suppression_reason == "deduplicated"
    assert len(email_sink.sent) == 1

    # Warning during quiet hours is suppressed
    quiet_req = req.model_copy(update={"error_code": "QUIET_WARN"})
    inc_q = record_incident(
        db_session,
        quiet_req,
        now_utc=datetime(2026, 12, 27, 23, 0, tzinfo=UTC),
        email_sink=email_sink,
    )
    assert inc_q.alert_suppressed is True
    assert inc_q.suppression_reason == "quiet_hours"
    assert len(email_sink.sent) == 1

    # Critical during quiet hours bypasses suppression when configured
    crit_req = req.model_copy(
        update={"error_code": "CRIT_FAIL", "severity": "critical"}
    )
    inc_c = record_incident(
        db_session,
        crit_req,
        now_utc=datetime(2026, 12, 27, 23, 30, tzinfo=UTC),
        email_sink=email_sink,
    )
    assert inc_c.alert_suppressed is False
    assert len(email_sink.sent) == 2

    # Disallowed remediation action is rejected fail-closed
    assert "trigger_live_order" not in ALLOWED_REMEDIATION_ACTIONS
    with pytest.raises(ValidationError):
        IncidentReportInputDTO.model_validate(
            {
                "environment": "simulated",
                "category": "dependency",
                "component": "broker",
                "error_code": "BAD",
                "severity": "error",
                "impact": "x",
                "message": "x",
                "actionable_hint": "x",
                "remediation_action": "trigger_live_order",
            }
        )

    # Resolve incident
    resolved = resolve_incident(
        db_session,
        inc1.incident_id,
        "Resolved after simulated recovery",
        now_utc=t0 + timedelta(minutes=10),
    )
    assert resolved.status == "resolved"
    assert len(list_incidents(db_session, environment="simulated", status="open")) == 2

    assert compute_incident_fingerprint(
        "simulated", "dependency", "posthog", "OFFLINE_TIMEOUT"
    ) == compute_incident_fingerprint(
        "simulated", "dependency", "posthog", "OFFLINE_TIMEOUT"
    )


def test_missing_heartbeat_triggers_single_email_alert_until_recovered(
    db_session: Session,
) -> None:
    t0 = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
    record_heartbeat(
        db_session,
        HeartbeatInputDTO(
            environment="simulated",
            service_name="worker",
            expected_interval_seconds=30,
            correlation_id="corr-hb-1",
        ),
        now_utc=t0,
    )
    email_sink = SimulatedEmailSink(online=True)

    # Within window: healthy
    statuses_ok = evaluate_heartbeats(
        db_session,
        "simulated",
        now_utc=t0 + timedelta(seconds=20),
        email_sink=email_sink,
    )
    assert len(statuses_ok) == 1
    assert statuses_ok[0].overdue is False
    assert len(email_sink.sent) == 0

    # Overdue: sends missing heartbeat email and creates incident
    statuses_miss_1 = evaluate_heartbeats(
        db_session,
        "simulated",
        now_utc=t0 + timedelta(seconds=120),
        email_sink=email_sink,
    )
    assert statuses_miss_1[0].overdue is True
    assert statuses_miss_1[0].missed_alert_sent is True
    assert len(email_sink.sent) == 1
    assert "heartbeat" in email_sink.sent[0].subject.lower()

    # Subsequent check during same outage does not spam email
    evaluate_heartbeats(
        db_session,
        "simulated",
        now_utc=t0 + timedelta(seconds=150),
        email_sink=email_sink,
    )
    assert len(email_sink.sent) == 1

    # Fresh heartbeat resets missed_alert_sent flag
    record_heartbeat(
        db_session,
        HeartbeatInputDTO(
            environment="simulated",
            service_name="worker",
            expected_interval_seconds=30,
        ),
        now_utc=t0 + timedelta(seconds=160),
    )
    statuses_recovered = evaluate_heartbeats(
        db_session,
        "simulated",
        now_utc=t0 + timedelta(seconds=165),
        email_sink=email_sink,
    )
    assert statuses_recovered[0].overdue is False
    assert statuses_recovered[0].missed_alert_sent is False


def test_detect_metric_anomalies_is_reproducible() -> None:
    sample = MetricSampleDTO(
        error_rate=0.15,
        queue_drop_ratio=0.08,
        memory_used_ratio=0.91,
        worker_throughput_per_min=2.0,
    )
    thresholds = MetricThresholdsDTO()
    first = detect_metric_anomalies(sample, thresholds)
    second = detect_metric_anomalies(sample, thresholds)
    assert first == second
    codes = {f.code for f in first}
    assert "error_rate_high" in codes
    assert "queue_drop_high" in codes
    assert "memory_ratio_high" in codes
    assert "throughput_low" in codes


def test_diagnostics_and_digest_and_history(db_session: Session) -> None:
    t0 = datetime(2026, 12, 27, 14, 0, tzinfo=UTC)
    diag = build_local_diagnostics(db_session, "simulated", now_utc=t0)
    assert diag.privacy_check.financial_fields_blocked is True
    assert diag.privacy_check.replay_enabled is False
    assert diag.privacy_check.telemetry_mode == "offline_simulated"
    assert diag.emergency_stop_active is False
    assert {i.name for i in diag.optional_integrations} >= {
        "posthog",
        "email",
        "push",
        "webhook",
        "bitwarden",
        "github",
        "tailscale",
    }

    digest = build_health_digest(db_session, "simulated", "daily_health", now_utc=t0)
    assert digest.template_name == "daily_health"
    assert digest.environment == "simulated"
    assert digest.open_incident_count == 0
    assert isinstance(
        list_operational_events(db_session, environment="simulated"), list
    )


def test_operations_api_endpoints_and_status_unchanged(sqlite_engine: Engine) -> None:
    client = TestClient(api_module.app)
    with patch.object(api_module, "engine", return_value=sqlite_engine):
        # /api/v1/status invariant unchanged
        st_resp = client.get("/api/v1/status")
        assert st_resp.status_code == 200
        assert st_resp.json()["execution"] == "disabled"

        # Diagnostics
        diag_resp = client.get("/api/v1/operations/diagnostics?environment=simulated")
        assert diag_resp.status_code == 200
        assert diag_resp.json()["privacy_check"]["replay_enabled"] is False

        # Trigger and resume stop
        trig = client.post(
            "/api/v1/operations/stops/trigger",
            json={
                "scope": "simulated",
                "reason": "API drill",
                "actor": "operator",
            },
        )
        assert trig.status_code == 200
        assert trig.json()["active"] is True

        bad_resume = client.post(
            "/api/v1/operations/stops/resume",
            json={
                "scope": "simulated",
                "reason": "bad",
                "confirmation_phrase": "NOPE",
                "actor": "operator",
            },
        )
        assert bad_resume.status_code == 409

        ok_resume = client.post(
            "/api/v1/operations/stops/resume",
            json={
                "scope": "simulated",
                "reason": "drill over",
                "confirmation_phrase": "RESUME SIMULATED",
                "actor": "operator",
            },
        )
        assert ok_resume.status_code == 200
        assert ok_resume.json()["active"] is False

        # Simulate telemetry with offline PostHog
        sim_resp = client.post(
            "/api/v1/operations/telemetry/simulate",
            json={
                "event_name": "health_check",
                "environment": "simulated",
                "component": "api",
                "posthog_online": False,
                "metadata": {"status": "ok", "balance": "99999.00"},
            },
        )
        assert sim_resp.status_code == 200
        sim_body = SimulateTelemetryResponse.model_validate_json(sim_resp.text)
        assert sim_body.posthog_offline_failures == 1
        assert "balance" not in sim_body.sanitized_metadata

        # Heartbeat + digest
        hb_resp = client.post(
            "/api/v1/operations/heartbeats",
            json={
                "environment": "simulated",
                "service_name": "worker",
                "expected_interval_seconds": 30,
            },
        )
        assert hb_resp.status_code == 200

        digest_resp = client.get(
            "/api/v1/operations/digest?environment=simulated&template_name=daily_health"
        )
        assert digest_resp.status_code == 200
        assert digest_resp.json()["template_name"] == "daily_health"

        # Incidents report & resolve
        inc_resp = client.post(
            "/api/v1/operations/incidents",
            json={
                "environment": "simulated",
                "category": "worker",
                "component": "scheduler",
                "error_code": "HEARTBEAT_MISS",
                "severity": "warning",
                "impact": "Delayed job",
                "message": "Missed beat",
                "actionable_hint": "Check worker logs",
                "remediation_action": "none",
            },
        )
        assert inc_resp.status_code == 200
        inc_body = IncidentDTO.model_validate_json(inc_resp.text)
        inc_id = inc_body.incident_id

        res_resp = client.post(
            f"/api/v1/operations/incidents/{inc_id}/resolve",
            json={"reason": "Recovered"},
        )
        assert res_resp.status_code == 200
        assert res_resp.json()["status"] == "resolved"

    # 503 when DB unavailable
    def _boom() -> Engine:
        raise KeyError("MAXFOLIO_DATABASE_URL")

    with (
        patch.object(api_module, "engine", side_effect=_boom),
        patch.object(db_module, "engine", side_effect=_boom),
    ):
        assert client.get("/api/v1/operations/stops").status_code == 503
        assert client.get("/api/v1/operations/incidents").status_code == 503


def test_review_regressions_whitespace_replay_and_readonly_heartbeats(
    sqlite_engine: Engine,
    db_session: Session,
) -> None:
    # replay_enabled can never pass through as True
    assert redact_metadata({"replay_enabled": True, "status": "ok"}) == {
        "replay_enabled": False,
        "status": "ok",
    }

    # Whitespace-only reasons rejected with 422 (never 503 or empty resume)
    client = TestClient(api_module.app)
    with patch.object(api_module, "engine", return_value=sqlite_engine):
        assert (
            client.post(
                "/api/v1/operations/stops/trigger",
                json={"scope": "simulated", "reason": "   ", "actor": "operator"},
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/operations/stops/resume",
                json={
                    "scope": "simulated",
                    "reason": "   ",
                    "confirmation_phrase": "RESUME SIMULATED",
                    "actor": "operator",
                },
            ).status_code
            == 422
        )
        assert (
            client.post(
                "/api/v1/operations/incidents/inc-missing/resolve",
                json={"reason": "   "},
            ).status_code
            == 422
        )

    # Read-only heartbeat check does not suppress subsequent email alert
    t0 = datetime(2026, 12, 27, 12, 0, tzinfo=UTC)
    record_heartbeat(
        db_session,
        HeartbeatInputDTO(
            environment="simulated",
            service_name="scheduler",
            expected_interval_seconds=30,
        ),
        now_utc=t0,
    )
    ro_status = evaluate_heartbeats(
        db_session,
        "simulated",
        now_utc=t0 + timedelta(seconds=120),
        read_only=True,
    )
    assert ro_status[0].overdue is True
    assert ro_status[0].missed_alert_sent is False

    # Monitor pass with online email sink still delivers the alert
    sink = SimulatedEmailSink(online=True)
    sent_status = evaluate_heartbeats(
        db_session,
        "simulated",
        now_utc=t0 + timedelta(seconds=125),
        email_sink=sink,
        read_only=False,
    )
    assert sent_status[0].missed_alert_sent is True
    assert len(sink.sent) == 1
