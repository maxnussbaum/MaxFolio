"""Append-only intention consolidation runs table (M09b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0024"
down_revision = "0023"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "intention_consolidation_runs",
        sa.Column("consolidation_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("selected_candidate", sa.String(length=64), nullable=False),
        sa.Column("input_hash", sa.String(length=64), nullable=False),
        sa.Column("plan_hash", sa.String(length=64), nullable=False),
        sa.Column("request_payload", _JSONB, nullable=False),
        sa.Column("result_payload", _JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index(
        "ix_intention_consolidation_runs_environment",
        "intention_consolidation_runs",
        ["environment"],
    )
    op.create_index(
        "ix_intention_consolidation_runs_account_id",
        "intention_consolidation_runs",
        ["account_id"],
    )
    op.create_index(
        "ix_intention_consolidation_runs_input_hash",
        "intention_consolidation_runs",
        ["input_hash"],
    )
    op.create_index(
        "ix_intention_consolidation_runs_plan_hash",
        "intention_consolidation_runs",
        ["plan_hash"],
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_intention_consolidation_runs_mutation() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'append-only intention_consolidation_runs table forbids %', TG_OP;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_intention_consolidation_runs_immutable
            BEFORE UPDATE OR DELETE ON intention_consolidation_runs
            FOR EACH ROW EXECUTE FUNCTION prevent_intention_consolidation_runs_mutation();
            """
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_intention_consolidation_runs_immutable ON intention_consolidation_runs;"
        )
        op.execute(
            "DROP FUNCTION IF EXISTS prevent_intention_consolidation_runs_mutation();"
        )
    op.drop_index(
        "ix_intention_consolidation_runs_plan_hash",
        table_name="intention_consolidation_runs",
    )
    op.drop_index(
        "ix_intention_consolidation_runs_input_hash",
        table_name="intention_consolidation_runs",
    )
    op.drop_index(
        "ix_intention_consolidation_runs_account_id",
        table_name="intention_consolidation_runs",
    )
    op.drop_index(
        "ix_intention_consolidation_runs_environment",
        table_name="intention_consolidation_runs",
    )
    op.drop_table("intention_consolidation_runs")
