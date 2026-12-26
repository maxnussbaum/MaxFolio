"""Atomic effect receipts, worker fencing, audit attempts, and outbox (M02c)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0003"
down_revision = "0002"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_OUTCOME_STATUSES = (
    "('committed', 'deduplicated_replay', 'rejected_stale_fence', 'rejected_conflict')"
)
_OUTBOX_STATUSES = "('pending', 'dispatched', 'dead_letter')"


def upgrade() -> None:
    op.create_table(
        "effect_fences",
        sa.Column("environment", sa.String(length=32), primary_key=True),
        sa.Column("scope_key", sa.String(length=128), primary_key=True),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("owner_id", sa.String(length=128), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_effect_fences_environment",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_effect_fences_positive_token",
        ),
    )

    op.create_table(
        "effect_receipts",
        sa.Column("receipt_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("scope_key", sa.String(length=128), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("worker_id", sa.String(length=128), nullable=False),
        sa.Column("effect_type", sa.String(length=64), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("outcome_payload", postgresql.JSONB(), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "environment",
            "idempotency_key",
            name="uq_effect_receipts_env_idempotency",
        ),
        sa.UniqueConstraint(
            "receipt_id",
            "environment",
            name="uq_effect_receipts_id_env",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_effect_receipts_environment",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_effect_receipts_positive_token",
        ),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_effect_receipt_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'effect_receipts table is append-only; % is forbidden', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_effect_receipts_immutable
        BEFORE UPDATE OR DELETE ON effect_receipts
        FOR EACH ROW EXECUTE FUNCTION prevent_effect_receipt_mutation();
        """
    )

    op.create_table(
        "effect_attempts",
        sa.Column("attempt_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("scope_key", sa.String(length=128), nullable=False),
        sa.Column("receipt_id", sa.String(length=128), nullable=True),
        sa.Column("worker_id", sa.String(length=128), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("outcome_status", sa.String(length=32), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("detail", postgresql.JSONB(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["receipt_id", "environment"],
            ["effect_receipts.receipt_id", "effect_receipts.environment"],
            name="fk_effect_attempts_receipt_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_effect_attempts_environment",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_effect_attempts_positive_token",
        ),
        sa.CheckConstraint(
            f"outcome_status IN {_OUTCOME_STATUSES}",
            name="ck_effect_attempts_outcome_status",
        ),
    )
    op.create_index(
        "ix_effect_attempts_env_key_recorded",
        "effect_attempts",
        ["environment", "idempotency_key", "recorded_at"],
    )
    op.create_index(
        "ix_effect_attempts_receipt_env",
        "effect_attempts",
        ["receipt_id", "environment"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_effect_attempt_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'effect_attempts table is append-only; % is forbidden', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_effect_attempts_immutable
        BEFORE UPDATE OR DELETE ON effect_attempts
        FOR EACH ROW EXECUTE FUNCTION prevent_effect_attempt_mutation();
        """
    )

    op.create_table(
        "outbox_entries",
        sa.Column("outbox_id", sa.String(length=128), primary_key=True),
        sa.Column("receipt_id", sa.String(length=128), nullable=False),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("topic", sa.String(length=128), nullable=False),
        sa.Column("dedup_key", sa.String(length=128), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("payload_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("attempt_count", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("dispatched_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_error", sa.String(length=512), nullable=True),
        sa.ForeignKeyConstraint(
            ["receipt_id", "environment"],
            ["effect_receipts.receipt_id", "effect_receipts.environment"],
            name="fk_outbox_entries_receipt_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "environment",
            "dedup_key",
            name="uq_outbox_entries_env_dedup_key",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_outbox_entries_environment",
        ),
        sa.CheckConstraint(
            f"status IN {_OUTBOX_STATUSES}",
            name="ck_outbox_entries_status",
        ),
        sa.CheckConstraint(
            "attempt_count >= 0",
            name="ck_outbox_entries_nonnegative_attempts",
        ),
        sa.CheckConstraint(
            "(status = 'dispatched') = (dispatched_at IS NOT NULL)",
            name="ck_outbox_entries_dispatched_at",
        ),
    )
    op.create_index(
        "ix_outbox_entries_pending",
        "outbox_entries",
        ["status", "environment", "created_at"],
    )
    op.create_index(
        "ix_outbox_entries_receipt_env",
        "outbox_entries",
        ["receipt_id", "environment"],
    )


def downgrade() -> None:
    op.drop_index("ix_outbox_entries_receipt_env", table_name="outbox_entries")
    op.drop_index("ix_outbox_entries_pending", table_name="outbox_entries")
    op.drop_table("outbox_entries")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_effect_attempts_immutable ON effect_attempts"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_effect_attempt_mutation()")
    op.drop_index("ix_effect_attempts_receipt_env", table_name="effect_attempts")
    op.drop_index("ix_effect_attempts_env_key_recorded", table_name="effect_attempts")
    op.drop_table("effect_attempts")
    op.execute(
        "DROP TRIGGER IF EXISTS trg_effect_receipts_immutable ON effect_receipts"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_effect_receipt_mutation()")
    op.drop_table("effect_receipts")
    op.drop_table("effect_fences")
