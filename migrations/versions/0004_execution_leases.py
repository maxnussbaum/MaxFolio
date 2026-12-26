"""Execution leases, reservations, and append-only lease events (M04a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0004"
down_revision = "0003"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_EXECUTION_STATES = (
    "('leased', 'submitted_unknown', 'reconciling', 'completed', 'released')"
)
_RESERVATION_STATUSES = "('held', 'consumed', 'released')"
_EVENT_TYPES = (
    "('lease_acquired', 'lease_renewed', 'lease_recovered', "
    "'submission_unknown', 'lease_reconciled', 'lease_completed', "
    "'lease_released', 'write_rejected')"
)


def upgrade() -> None:
    op.create_table(
        "execution_leases",
        sa.Column("environment", sa.String(length=32), primary_key=True),
        sa.Column("scope_key", sa.String(length=128), primary_key=True),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("owner_id", sa.String(length=128), nullable=False),
        sa.Column("plan_id", sa.String(length=128), nullable=False),
        sa.Column("execution_state", sa.String(length=32), nullable=False),
        sa.Column("lease_acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_execution_leases_environment",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_execution_leases_positive_token",
        ),
        sa.CheckConstraint(
            f"execution_state IN {_EXECUTION_STATES}",
            name="ck_execution_leases_state",
        ),
        sa.CheckConstraint(
            "lease_expires_at > lease_acquired_at",
            name="ck_execution_leases_expiry_after_acquire",
        ),
    )

    op.create_table(
        "execution_reservations",
        sa.Column("reservation_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("reservation_key", sa.String(length=128), nullable=False),
        sa.Column("scope_key", sa.String(length=128), nullable=False),
        sa.Column("plan_id", sa.String(length=128), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("resource_kind", sa.String(length=64), nullable=False),
        sa.Column("resource_key", sa.String(length=128), nullable=False),
        sa.Column("amount_str", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("receipt_id", sa.String(length=128), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "environment",
            "reservation_key",
            name="uq_execution_reservations_env_key",
        ),
        sa.ForeignKeyConstraint(
            ["receipt_id", "environment"],
            ["effect_receipts.receipt_id", "effect_receipts.environment"],
            name="fk_execution_reservations_receipt_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_execution_reservations_environment",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_execution_reservations_positive_token",
        ),
        sa.CheckConstraint(
            f"status IN {_RESERVATION_STATUSES}",
            name="ck_execution_reservations_status",
        ),
        sa.CheckConstraint(
            "(status = 'consumed') = (receipt_id IS NOT NULL)",
            name="ck_execution_reservations_consumed_receipt",
        ),
    )
    op.create_index(
        "ix_execution_reservations_env_scope_status",
        "execution_reservations",
        ["environment", "scope_key", "status"],
    )
    op.create_index(
        "ix_execution_reservations_receipt_env",
        "execution_reservations",
        ["receipt_id", "environment"],
    )

    op.create_table(
        "execution_lease_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("scope_key", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("worker_id", sa.String(length=128), nullable=False),
        sa.Column("plan_id", sa.String(length=128), nullable=False),
        sa.Column("prior_owner_id", sa.String(length=128), nullable=True),
        sa.Column("prior_fencing_token", sa.BigInteger(), nullable=True),
        sa.Column("detail", postgresql.JSONB(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_execution_lease_events_environment",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_execution_lease_events_positive_token",
        ),
        sa.CheckConstraint(
            f"event_type IN {_EVENT_TYPES}",
            name="ck_execution_lease_events_event_type",
        ),
    )
    op.create_index(
        "ix_execution_lease_events_env_scope_recorded",
        "execution_lease_events",
        ["environment", "scope_key", "recorded_at"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_execution_lease_event_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'execution_lease_events table is append-only; % is forbidden', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_execution_lease_events_immutable
        BEFORE UPDATE OR DELETE ON execution_lease_events
        FOR EACH ROW EXECUTE FUNCTION prevent_execution_lease_event_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_execution_lease_events_immutable "
        "ON execution_lease_events"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_execution_lease_event_mutation()")
    op.drop_index(
        "ix_execution_lease_events_env_scope_recorded",
        table_name="execution_lease_events",
    )
    op.drop_table("execution_lease_events")
    op.drop_index(
        "ix_execution_reservations_receipt_env",
        table_name="execution_reservations",
    )
    op.drop_index(
        "ix_execution_reservations_env_scope_status",
        table_name="execution_reservations",
    )
    op.drop_table("execution_reservations")
    op.drop_table("execution_leases")
