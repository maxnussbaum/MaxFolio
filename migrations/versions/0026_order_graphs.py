"""Durable order graphs and append-only order graph events (M10b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0026"
down_revision = "0025"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "order_graphs",
        sa.Column("graph_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "parent_graph_id",
            sa.String(length=128),
            sa.ForeignKey("order_graphs.graph_id", ondelete="RESTRICT"),
            nullable=True,
        ),
        sa.Column(
            "plan_authorization_id",
            sa.String(length=128),
            sa.ForeignKey(
                "plan_authorization_evaluations.authorization_id",
                ondelete="RESTRICT",
            ),
            nullable=False,
        ),
        sa.Column("plan_hash", sa.String(length=128), nullable=False),
        sa.Column("plan_version", sa.BigInteger(), nullable=False),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("fencing_token", sa.BigInteger(), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("state_payload", _JSONB, nullable=False),
        sa.Column("replan_proposal", _JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_order_graphs_environment",
        ),
        sa.CheckConstraint(
            "status IN ('pending', 'running', 'blocked_unknown', 'partially_complete', 'reconciled', 'completed')",
            name="ck_order_graphs_status",
        ),
        sa.CheckConstraint(
            "plan_version >= 1",
            name="ck_order_graphs_plan_version_pos",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_order_graphs_fencing_token_pos",
        ),
    )
    op.create_index("ix_order_graphs_account_id", "order_graphs", ["account_id"])
    op.create_index("ix_order_graphs_environment", "order_graphs", ["environment"])
    op.create_index("ix_order_graphs_plan_hash", "order_graphs", ["plan_hash"])
    op.create_index(
        "ix_order_graphs_plan_authorization_id",
        "order_graphs",
        ["plan_authorization_id"],
    )

    op.create_table(
        "order_graph_events",
        sa.Column("event_id", sa.String(length=192), primary_key=True),
        sa.Column(
            "graph_id",
            sa.String(length=128),
            sa.ForeignKey("order_graphs.graph_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("seq", sa.BigInteger(), nullable=False),
        sa.Column("idempotency_key", sa.String(length=192), nullable=False),
        sa.Column("event_kind", sa.String(length=64), nullable=False),
        sa.Column("client_order_id", sa.String(length=128), nullable=True),
        sa.Column("payload", _JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "graph_id",
            "idempotency_key",
            name="uq_order_graph_events_graph_idem",
        ),
        sa.UniqueConstraint(
            "graph_id",
            "seq",
            name="uq_order_graph_events_graph_seq",
        ),
    )
    op.create_index(
        "ix_order_graph_events_graph_id",
        "order_graph_events",
        ["graph_id"],
    )

    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_order_graph_events_mutation() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'append-only order_graph_events table forbids %', TG_OP;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_order_graph_events_immutable
            BEFORE UPDATE OR DELETE ON order_graph_events
            FOR EACH ROW EXECUTE FUNCTION prevent_order_graph_events_mutation();
            """
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_order_graph_events_immutable ON order_graph_events;"
        )
        op.execute(
            "DROP FUNCTION IF EXISTS prevent_order_graph_events_mutation();"
        )
    op.drop_index("ix_order_graph_events_graph_id", table_name="order_graph_events")
    op.drop_table("order_graph_events")
    op.drop_index("ix_order_graphs_plan_authorization_id", table_name="order_graphs")
    op.drop_index("ix_order_graphs_plan_hash", table_name="order_graphs")
    op.drop_index("ix_order_graphs_environment", table_name="order_graphs")
    op.drop_index("ix_order_graphs_account_id", table_name="order_graphs")
    op.drop_table("order_graphs")
