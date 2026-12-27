"""Degraded-service checkpoints, unresolved failures, capability health, and audit events (M04c)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0011"
down_revision = "0010"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_CHECKPOINT_STATUSES = "('running', 'drained', 'paused', 'completed', 'failed')"
_OPERATION_KINDS = (
    "('read_only', 'idempotent_write', 'checkpoint', "
    "'side_effect', 'reconciliation', 'research')"
)
_FAILURE_CLASSIFICATIONS = (
    "('transient_exhausted', 'persistence_loss', 'resource_pressure', "
    "'clock_drift', 'unknown_effect', 'external_dependency', "
    "'policy_blocked', 'manual_intervention')"
)
_CAPABILITY_STATES = "('healthy', 'degraded', 'unavailable', 'paused')"
_EVENT_TYPES = (
    "('checkpoint_saved', 'drain_requested', 'workflow_drained', "
    "'failure_classified', 'failure_resolved', 'storage_loss_blocked', "
    "'disk_headroom_blocked', 'memory_pressure_paused', 'clock_drift_blocked', "
    "'capability_health_changed')"
)


def upgrade() -> None:
    op.create_table(
        "workflow_checkpoints",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("workflow_id", sa.String(length=128), primary_key=True),
        sa.Column("step_index", sa.BigInteger(), nullable=False),
        sa.Column("cursor_key", sa.String(length=128), nullable=False),
        sa.Column(
            "completed_steps",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "drain_requested",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_wf_checkpoint_env",
        ),
        sa.CheckConstraint(
            "step_index >= 0",
            name="ck_wf_checkpoint_step_nonneg",
        ),
        sa.CheckConstraint(
            "fencing_token >= 0",
            name="ck_wf_checkpoint_fence_nonneg",
        ),
        sa.CheckConstraint(
            f"status IN {_CHECKPOINT_STATUSES}",
            name="ck_wf_checkpoint_status",
        ),
    )

    op.create_table(
        "unresolved_failures",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("failure_id", sa.String(length=128), primary_key=True),
        sa.Column("workflow_id", sa.String(length=128), nullable=False),
        sa.Column("operation_kind", sa.String(length=24), nullable=False),
        sa.Column("classification", sa.String(length=32), nullable=False),
        sa.Column(
            "retry_attempts",
            sa.BigInteger(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("sanitized_reason", sa.String(length=256), nullable=False),
        sa.Column(
            "resolved",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("resolution_note", sa.String(length=256), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_unresolved_failure_env",
        ),
        sa.CheckConstraint(
            f"operation_kind IN {_OPERATION_KINDS}",
            name="ck_unresolved_failure_op_kind",
        ),
        sa.CheckConstraint(
            f"classification IN {_FAILURE_CLASSIFICATIONS}",
            name="ck_unresolved_failure_class",
        ),
        sa.CheckConstraint(
            "retry_attempts >= 0",
            name="ck_unresolved_failure_retries_nonneg",
        ),
    )
    op.create_index(
        "ix_unresolved_failures_env_resolved",
        "unresolved_failures",
        ["environment", "resolved", "occurred_at"],
    )

    op.create_table(
        "capability_health_states",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("capability_key", sa.String(length=64), primary_key=True),
        sa.Column("state", sa.String(length=16), nullable=False),
        sa.Column(
            "optional",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "blocks_execution",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("reason_code", sa.String(length=64), nullable=True),
        sa.Column(
            "last_checked_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_cap_health_env",
        ),
        sa.CheckConstraint(
            f"state IN {_CAPABILITY_STATES}",
            name="ck_cap_health_state",
        ),
    )

    op.create_table(
        "degradation_events",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("capability_key", sa.String(length=64), nullable=True),
        sa.Column("workflow_id", sa.String(length=128), nullable=True),
        sa.Column(
            "detail",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_degradation_event_env",
        ),
        sa.CheckConstraint(
            f"event_type IN {_EVENT_TYPES}",
            name="ck_degradation_event_type",
        ),
    )
    op.create_index(
        "ix_degradation_events_env_recorded",
        "degradation_events",
        ["environment", "recorded_at"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m04c_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'append-only M04c table % forbids %', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_degradation_events_immutable
        BEFORE UPDATE OR DELETE ON degradation_events
        FOR EACH ROW EXECUTE FUNCTION prevent_m04c_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_degradation_events_immutable ON degradation_events;"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_m04c_mutation();")
    op.drop_index("ix_degradation_events_env_recorded", table_name="degradation_events")
    op.drop_table("degradation_events")
    op.drop_table("capability_health_states")
    op.drop_index(
        "ix_unresolved_failures_env_resolved", table_name="unresolved_failures"
    )
    op.drop_table("unresolved_failures")
    op.drop_table("workflow_checkpoints")
