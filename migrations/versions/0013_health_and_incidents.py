"""Health reporting, incidents, alert policies, heartbeats, operational events, and emergency stops (M23c)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0013"
down_revision = "0012"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_STOP_SCOPES = "('global', 'research', 'simulated', 'shadow', 'live')"
_STOP_ACTIONS = "('triggered', 'resumed', 'resume_denied')"
_SEVERITIES = "('info', 'warning', 'error', 'critical')"
_INCIDENT_STATUSES = "('open', 'acknowledged', 'resolved')"
_REMEDIATION_ACTIONS = (
    "('none', 'pause_research_queue', 'mark_capability_degraded', "
    "'request_worker_drain', 'trigger_environment_stop')"
)
_JSON_TYPE = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "emergency_stops",
        sa.Column("scope", sa.String(length=16), primary_key=True),
        sa.Column(
            "active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("reason", sa.String(length=256), nullable=True),
        sa.Column("triggered_by", sa.String(length=128), nullable=True),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resumed_by", sa.String(length=128), nullable=True),
        sa.Column("resumed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resume_reason", sa.String(length=256), nullable=True),
        sa.Column("version", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"scope IN {_STOP_SCOPES}",
            name="ck_emergency_stop_scope",
        ),
        sa.CheckConstraint(
            "version >= 0",
            name="ck_emergency_stop_version_nonneg",
        ),
        sa.CheckConstraint(
            "NOT active OR (reason IS NOT NULL AND length(trim(reason)) > 0)",
            name="ck_emergency_stop_active_reason",
        ),
    )

    op.create_table(
        "emergency_stop_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("scope", sa.String(length=16), nullable=False),
        sa.Column("action", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.String(length=256), nullable=False),
        sa.Column("actor", sa.String(length=128), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"scope IN {_STOP_SCOPES}",
            name="ck_emergency_stop_event_scope",
        ),
        sa.CheckConstraint(
            f"action IN {_STOP_ACTIONS}",
            name="ck_emergency_stop_event_action",
        ),
    )
    op.create_index(
        "ix_emergency_stop_events_scope_created",
        "emergency_stop_events",
        ["scope", "created_at"],
    )

    op.create_table(
        "incidents",
        sa.Column("incident_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("category", sa.String(length=64), nullable=False),
        sa.Column("component", sa.String(length=64), nullable=False),
        sa.Column("error_code", sa.String(length=64), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("impact", sa.String(length=256), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("escalation_level", sa.Integer(), nullable=False, server_default="0"),
        sa.Column(
            "occurrence_count", sa.BigInteger(), nullable=False, server_default="1"
        ),
        sa.Column("sanitized_message", sa.String(length=256), nullable=False),
        sa.Column("actionable_hint", sa.String(length=256), nullable=False),
        sa.Column(
            "remediation_action",
            sa.String(length=32),
            nullable=False,
            server_default="none",
        ),
        sa.Column("deep_link", sa.String(length=256), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=True),
        sa.Column(
            "alert_suppressed",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("suppression_reason", sa.String(length=64), nullable=True),
        sa.Column("last_alerted_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "first_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_seen_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("resolution_reason", sa.String(length=256), nullable=True),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_incident_env",
        ),
        sa.CheckConstraint(
            f"severity IN {_SEVERITIES}",
            name="ck_incident_severity",
        ),
        sa.CheckConstraint(
            f"status IN {_INCIDENT_STATUSES}",
            name="ck_incident_status",
        ),
        sa.CheckConstraint(
            f"remediation_action IN {_REMEDIATION_ACTIONS}",
            name="ck_incident_remediation",
        ),
        sa.CheckConstraint(
            "escalation_level >= 0",
            name="ck_incident_escalation_nonneg",
        ),
        sa.CheckConstraint(
            "occurrence_count >= 1",
            name="ck_incident_occurrences_pos",
        ),
    )
    op.create_index(
        "ix_incidents_env_status_fp",
        "incidents",
        ["environment", "status", "fingerprint"],
    )
    op.create_index(
        "uq_incidents_env_fp_active",
        "incidents",
        ["environment", "fingerprint"],
        unique=True,
        sqlite_where=sa.text("status IN ('open', 'acknowledged')"),
        postgresql_where=sa.text("status IN ('open', 'acknowledged')"),
    )

    op.create_table(
        "alert_policies",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("dedupe_window_seconds", sa.Integer(), nullable=False),
        sa.Column("quiet_hours_start_utc", sa.Integer(), nullable=False),
        sa.Column("quiet_hours_end_utc", sa.Integer(), nullable=False),
        sa.Column("escalation_threshold_count", sa.Integer(), nullable=False),
        sa.Column("heartbeat_timeout_seconds", sa.Integer(), nullable=False),
        sa.Column(
            "allow_critical_during_quiet_hours",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column(
            "email_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "posthog_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_alert_policy_env",
        ),
        sa.CheckConstraint(
            "dedupe_window_seconds >= 0 AND dedupe_window_seconds <= 86400",
            name="ck_alert_policy_dedupe_bounds",
        ),
        sa.CheckConstraint(
            "quiet_hours_start_utc >= 0 AND quiet_hours_start_utc <= 23 "
            "AND quiet_hours_end_utc >= 0 AND quiet_hours_end_utc <= 23",
            name="ck_alert_policy_quiet_hours_bounds",
        ),
        sa.CheckConstraint(
            "escalation_threshold_count >= 1",
            name="ck_alert_policy_escalation_pos",
        ),
        sa.CheckConstraint(
            "heartbeat_timeout_seconds >= 10",
            name="ck_alert_policy_heartbeat_floor",
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64",
            name="ck_alert_policy_hash_len",
        ),
    )

    op.create_table(
        "heartbeats",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("service_name", sa.String(length=64), primary_key=True),
        sa.Column("expected_interval_seconds", sa.Integer(), nullable=False),
        sa.Column("last_seen_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "missed_alert_sent",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("correlation_id", sa.String(length=128), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_heartbeat_env",
        ),
        sa.CheckConstraint(
            "expected_interval_seconds >= 5",
            name="ck_heartbeat_interval_floor",
        ),
    )

    op.create_table(
        "operational_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("event_type", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("component", sa.String(length=64), nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=True),
        sa.Column("summary", sa.String(length=256), nullable=False),
        sa.Column("metadata_json", _JSON_TYPE, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_operational_event_env",
        ),
        sa.CheckConstraint(
            f"severity IN {_SEVERITIES}",
            name="ck_operational_event_severity",
        ),
    )
    op.create_index(
        "ix_operational_events_env_created",
        "operational_events",
        ["environment", "created_at"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m23c_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'append-only M23c table % forbids %', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_emergency_stop_events_immutable
        BEFORE UPDATE OR DELETE ON emergency_stop_events
        FOR EACH ROW EXECUTE FUNCTION prevent_m23c_mutation();
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_operational_events_immutable
        BEFORE UPDATE OR DELETE ON operational_events
        FOR EACH ROW EXECUTE FUNCTION prevent_m23c_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_operational_events_immutable ON operational_events;"
    )
    op.execute(
        "DROP TRIGGER IF EXISTS trg_emergency_stop_events_immutable ON emergency_stop_events;"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_m23c_mutation();")
    op.drop_index("ix_operational_events_env_created", table_name="operational_events")
    op.drop_table("operational_events")
    op.drop_table("heartbeats")
    op.drop_table("alert_policies")
    op.drop_index("uq_incidents_env_fp_active", table_name="incidents")
    op.drop_index("ix_incidents_env_status_fp", table_name="incidents")
    op.drop_table("incidents")
    op.drop_index(
        "ix_emergency_stop_events_scope_created", table_name="emergency_stop_events"
    )
    op.drop_table("emergency_stop_events")
    op.drop_table("emergency_stops")
