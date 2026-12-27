"""Policy-driven work schedules, source health, runs, and append-only events (M04b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0005"
down_revision = "0004"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_TASK_KINDS = (
    "('data_backfill', 'research', 'order_execution', 'recovery_check', 'analytics')"
)
_TRIGGER_KINDS = "('interval', 'calendar', 'event_trigger', 'dependency')"
_INGESTION_MODES = "('polling', 'streaming', 'recovery_check')"
_MISSED_RUN_POLICIES = "('backfill_all', 'coalesce_latest', 'reassess_fresh', 'skip')"
_PRIORITIES = "('critical', 'high', 'normal', 'research')"
_HEALTH_STATES = "('healthy', 'degraded', 'outage')"
_RUN_STATUSES = (
    "('pending', 'running', 'completed', 'skipped_unchanged', 'skipped_missed', "
    "'coalesced', 'awaiting_reassessment', 'blocked_outage', 'rate_limited', 'failed')"
)
_EVENT_TYPES = (
    "('policy_upserted', 'run_materialized', 'run_coalesced', "
    "'run_skipped_unchanged', 'run_skipped_missed', 'run_reassessment_required', "
    "'run_blocked_outage', 'run_rate_limited', 'run_started', 'run_completed', "
    "'run_failed', 'clock_drift_blocked', 'approval_rejected', 'source_health_changed')"
)


def upgrade() -> None:
    op.create_table(
        "schedule_policies",
        sa.Column("environment", sa.String(length=32), primary_key=True),
        sa.Column("task_key", sa.String(length=128), primary_key=True),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("task_kind", sa.String(length=32), nullable=False),
        sa.Column("trigger_kind", sa.String(length=32), nullable=False),
        sa.Column("ingestion_mode", sa.String(length=32), nullable=False),
        sa.Column("missed_run_policy", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("interval_seconds", sa.Integer(), nullable=True),
        sa.Column("calendar_times_utc", postgresql.JSONB(), nullable=False),
        sa.Column("depends_on_tasks", postgresql.JSONB(), nullable=False),
        sa.Column("source_key", sa.String(length=128), nullable=True),
        sa.Column("decision_type", sa.String(length=64), nullable=True),
        sa.Column("max_staleness_seconds", sa.Integer(), nullable=True),
        sa.Column("max_backfill_runs", sa.Integer(), nullable=False),
        sa.Column("max_clock_drift_seconds", sa.Integer(), nullable=False),
        sa.Column("rate_limit_bucket", sa.String(length=128), nullable=True),
        sa.Column("rate_limit_per_window", sa.Integer(), nullable=True),
        sa.Column("rate_limit_window_seconds", sa.Integer(), nullable=True),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_schedule_policies_environment",
        ),
        sa.CheckConstraint(
            "policy_version >= 1",
            name="ck_schedule_policies_positive_version",
        ),
        sa.CheckConstraint(
            f"task_kind IN {_TASK_KINDS}",
            name="ck_schedule_policies_task_kind",
        ),
        sa.CheckConstraint(
            f"trigger_kind IN {_TRIGGER_KINDS}",
            name="ck_schedule_policies_trigger_kind",
        ),
        sa.CheckConstraint(
            f"ingestion_mode IN {_INGESTION_MODES}",
            name="ck_schedule_policies_ingestion_mode",
        ),
        sa.CheckConstraint(
            f"missed_run_policy IN {_MISSED_RUN_POLICIES}",
            name="ck_schedule_policies_missed_run_policy",
        ),
        sa.CheckConstraint(
            f"priority IN {_PRIORITIES}",
            name="ck_schedule_policies_priority",
        ),
        sa.CheckConstraint(
            "interval_seconds IS NULL OR interval_seconds >= 1",
            name="ck_schedule_policies_interval_positive",
        ),
        sa.CheckConstraint(
            "max_backfill_runs >= 1 AND max_backfill_runs <= 10000",
            name="ck_schedule_policies_backfill_bounds",
        ),
        sa.CheckConstraint(
            "max_clock_drift_seconds >= 0",
            name="ck_schedule_policies_drift_nonnegative",
        ),
        sa.CheckConstraint(
            "max_staleness_seconds IS NULL OR max_staleness_seconds >= 0",
            name="ck_schedule_policies_staleness_nonnegative",
        ),
        sa.CheckConstraint(
            "rate_limit_per_window IS NULL OR rate_limit_per_window >= 1",
            name="ck_schedule_policies_rate_limit_positive",
        ),
        sa.CheckConstraint(
            "rate_limit_window_seconds IS NULL OR rate_limit_window_seconds >= 1",
            name="ck_schedule_policies_rate_window_positive",
        ),
        sa.CheckConstraint(
            "(rate_limit_bucket IS NULL) = (rate_limit_per_window IS NULL) AND "
            "(rate_limit_bucket IS NULL) = (rate_limit_window_seconds IS NULL)",
            name="ck_schedule_policies_rate_limit_symmetric",
        ),
    )

    op.create_table(
        "source_health_states",
        sa.Column("environment", sa.String(length=32), primary_key=True),
        sa.Column("source_key", sa.String(length=128), primary_key=True),
        sa.Column("health_state", sa.String(length=16), nullable=False),
        sa.Column("last_success_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=256), nullable=True),
        sa.Column("stale_analytics_marked", sa.Boolean(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_source_health_states_environment",
        ),
        sa.CheckConstraint(
            f"health_state IN {_HEALTH_STATES}",
            name="ck_source_health_states_state",
        ),
    )

    op.create_table(
        "scheduled_runs",
        sa.Column("run_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("task_key", sa.String(length=128), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("slot_key", sa.String(length=128), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=False),
        sa.Column("task_kind", sa.String(length=32), nullable=False),
        sa.Column("missed_run_policy", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("input_fingerprint", sa.String(length=64), nullable=True),
        sa.Column("approval_hash", sa.String(length=64), nullable=True),
        sa.Column("coalesced_slots", postgresql.JSONB(), nullable=False),
        sa.Column(
            "stale_analytics",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "stale_approval_rejected",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("detail", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "environment",
            "task_key",
            "slot_key",
            name="uq_scheduled_runs_env_task_slot",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_scheduled_runs_environment",
        ),
        sa.CheckConstraint(
            "policy_version >= 1",
            name="ck_scheduled_runs_positive_version",
        ),
        sa.CheckConstraint(
            f"task_kind IN {_TASK_KINDS}",
            name="ck_scheduled_runs_task_kind",
        ),
        sa.CheckConstraint(
            f"missed_run_policy IN {_MISSED_RUN_POLICIES}",
            name="ck_scheduled_runs_missed_run_policy",
        ),
        sa.CheckConstraint(
            f"priority IN {_PRIORITIES}",
            name="ck_scheduled_runs_priority",
        ),
        sa.CheckConstraint(
            f"status IN {_RUN_STATUSES}",
            name="ck_scheduled_runs_status",
        ),
    )
    op.create_index(
        "ix_scheduled_runs_env_task_status",
        "scheduled_runs",
        ["environment", "task_key", "status", "scheduled_for"],
    )
    op.create_index(
        "ix_scheduled_runs_env_priority_status",
        "scheduled_runs",
        ["environment", "priority", "status"],
    )

    op.create_table(
        "schedule_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("task_key", sa.String(length=128), nullable=False),
        sa.Column("run_id", sa.String(length=128), nullable=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("detail", postgresql.JSONB(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_schedule_events_environment",
        ),
        sa.CheckConstraint(
            f"event_type IN {_EVENT_TYPES}",
            name="ck_schedule_events_event_type",
        ),
    )
    op.create_index(
        "ix_schedule_events_env_task_recorded",
        "schedule_events",
        ["environment", "task_key", "recorded_at"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_schedule_event_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'schedule_events table is append-only; % is forbidden', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_schedule_events_immutable
        BEFORE UPDATE OR DELETE ON schedule_events
        FOR EACH ROW EXECUTE FUNCTION prevent_schedule_event_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_schedule_events_immutable ON schedule_events"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_schedule_event_mutation()")
    op.drop_index(
        "ix_schedule_events_env_task_recorded",
        table_name="schedule_events",
    )
    op.drop_table("schedule_events")
    op.drop_index(
        "ix_scheduled_runs_env_priority_status",
        table_name="scheduled_runs",
    )
    op.drop_index(
        "ix_scheduled_runs_env_task_status",
        table_name="scheduled_runs",
    )
    op.drop_table("scheduled_runs")
    op.drop_table("source_health_states")
    op.drop_table("schedule_policies")
