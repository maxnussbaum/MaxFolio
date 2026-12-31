"""Durable simulated irregular-deposit investment batches (M11a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0027"
down_revision = "0026"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "deposit_investment_policies",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("account_id", sa.String(length=128), primary_key=True),
        sa.Column("consolidation_template_id", sa.String(length=128), nullable=False),
        sa.Column("authorization_template_id", sa.String(length=128), nullable=False),
        sa.Column("calendar_id", sa.String(length=64), nullable=False),
        sa.Column("session_kind", sa.String(length=16), nullable=False),
        sa.Column("cancellation_lead_seconds", sa.Integer(), nullable=False),
        sa.Column("cancellation_enabled", sa.Boolean(), nullable=False),
        sa.Column("enabled", sa.Boolean(), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_investment_policies_environment",
        ),
        sa.CheckConstraint(
            "session_kind IN ('regular', 'pre_market', 'after_hours', 'auction', 'extended')",
            name="ck_deposit_investment_policies_session_kind",
        ),
        sa.CheckConstraint(
            "cancellation_lead_seconds >= 0 AND cancellation_lead_seconds <= 604800",
            name="ck_deposit_investment_policies_cancellation_lead",
        ),
        sa.CheckConstraint(
            "policy_version >= 1",
            name="ck_deposit_investment_policies_positive_version",
        ),
    )

    op.create_table(
        "deposit_investment_batches",
        sa.Column("batch_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("calendar_id", sa.String(length=64), nullable=False),
        sa.Column("calendar_hash", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.Integer(), nullable=False),
        sa.Column("policy_snapshot", _JSONB, nullable=False),
        sa.Column("queued_amount_str", sa.String(length=64), nullable=False),
        sa.Column("scheduled_for", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cancellation_cutoff", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("order_graph_id", sa.String(length=128), nullable=True),
        sa.Column("last_refusal_codes", _JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "environment", "batch_id", name="uq_deposit_investment_batches_env_id"
        ),
        sa.CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_investment_batches_environment",
        ),
        sa.CheckConstraint(
            "length(currency) = 3",
            name="ck_deposit_investment_batches_currency_len",
        ),
        sa.CheckConstraint(
            "status IN ('scheduled', 'cancelled', 'awaiting_reassessment', 'graph_created', 'no_op')",
            name="ck_deposit_investment_batches_status",
        ),
        sa.CheckConstraint(
            "policy_version >= 1",
            name="ck_deposit_investment_batches_policy_version",
        ),
    )
    op.create_index(
        "ix_deposit_investment_batches_account_status_window",
        "deposit_investment_batches",
        ["environment", "account_id", "status", "scheduled_for"],
    )
    op.create_index(
        "uq_deposit_investment_batch_account_window",
        "deposit_investment_batches",
        ["environment", "account_id", "currency", "scheduled_for"],
        unique=True,
        postgresql_where=sa.text("status IN ('scheduled', 'awaiting_reassessment')"),
        sqlite_where=sa.text("status IN ('scheduled', 'awaiting_reassessment')"),
    )
    op.create_index(
        "uq_deposit_investment_batch_account_pending_reassessment",
        "deposit_investment_batches",
        ["environment", "account_id", "currency"],
        unique=True,
        postgresql_where=sa.text(
            "status = 'awaiting_reassessment' AND scheduled_for IS NULL"
        ),
        sqlite_where=sa.text(
            "status = 'awaiting_reassessment' AND scheduled_for IS NULL"
        ),
    )

    op.create_table(
        "deposit_investment_batch_deposits",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("source_event_id", sa.String(length=128), primary_key=True),
        sa.Column("batch_id", sa.String(length=128), nullable=False),
        sa.Column("linked_journal_entry_id", sa.String(length=128), nullable=False),
        sa.Column("sleeve_id", sa.String(length=128), nullable=False),
        sa.Column("amount_str", sa.String(length=64), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("source_content_hash", sa.String(length=64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["environment", "batch_id"],
            [
                "deposit_investment_batches.environment",
                "deposit_investment_batches.batch_id",
            ],
            name="fk_deposit_batch_deposits_batch",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["environment", "source_event_id"],
            [
                "virtual_ownership_events.environment",
                "virtual_ownership_events.event_id",
            ],
            name="fk_deposit_batch_deposits_source_event",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["environment", "linked_journal_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_deposit_batch_deposits_journal_entry",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_batch_deposits_environment",
        ),
    )
    op.create_index(
        "ix_deposit_batch_deposits_batch",
        "deposit_investment_batch_deposits",
        ["environment", "batch_id"],
    )
    op.create_index(
        "ix_deposit_batch_deposits_journal",
        "deposit_investment_batch_deposits",
        ["environment", "linked_journal_entry_id"],
    )

    op.create_table(
        "deposit_investment_batch_events",
        sa.Column("event_id", sa.String(length=192), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("batch_id", sa.String(length=128), nullable=False),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=192), nullable=False),
        sa.Column("event_kind", sa.String(length=48), nullable=False),
        sa.Column("payload", _JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["environment", "batch_id"],
            [
                "deposit_investment_batches.environment",
                "deposit_investment_batches.batch_id",
            ],
            name="fk_deposit_batch_events_batch",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "environment",
            "batch_id",
            "idempotency_key",
            name="uq_deposit_batch_events_idem",
        ),
        sa.UniqueConstraint(
            "environment",
            "batch_id",
            "seq",
            name="uq_deposit_batch_events_seq",
        ),
        sa.CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_batch_events_environment",
        ),
    )
    op.create_index(
        "ix_deposit_batch_events_batch",
        "deposit_investment_batch_events",
        ["environment", "batch_id", "seq"],
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_deposit_investment_mutation() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'append-only deposit investment table forbids %', TG_OP;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        for table_name in (
            "deposit_investment_batch_deposits",
            "deposit_investment_batch_events",
        ):
            op.execute(
                f"CREATE TRIGGER trg_{table_name}_immutable "
                f"BEFORE UPDATE OR DELETE ON {table_name} "
                "FOR EACH ROW EXECUTE FUNCTION prevent_deposit_investment_mutation();"
            )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_deposit_investment_batch_events_immutable "
            "ON deposit_investment_batch_events;"
        )
        op.execute(
            "DROP TRIGGER IF EXISTS trg_deposit_investment_batch_deposits_immutable "
            "ON deposit_investment_batch_deposits;"
        )
        op.execute("DROP FUNCTION IF EXISTS prevent_deposit_investment_mutation();")
    op.drop_index(
        "ix_deposit_batch_events_batch", table_name="deposit_investment_batch_events"
    )
    op.drop_table("deposit_investment_batch_events")
    op.drop_index(
        "ix_deposit_batch_deposits_journal",
        table_name="deposit_investment_batch_deposits",
    )
    op.drop_index(
        "ix_deposit_batch_deposits_batch",
        table_name="deposit_investment_batch_deposits",
    )
    op.drop_table("deposit_investment_batch_deposits")
    op.drop_index(
        "uq_deposit_investment_batch_account_pending_reassessment",
        table_name="deposit_investment_batches",
    )
    op.drop_index(
        "uq_deposit_investment_batch_account_window",
        table_name="deposit_investment_batches",
    )
    op.drop_index(
        "ix_deposit_investment_batches_account_status_window",
        table_name="deposit_investment_batches",
    )
    op.drop_table("deposit_investment_batches")
    op.drop_table("deposit_investment_policies")
