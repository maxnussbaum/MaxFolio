"""Local brokerage simulator durable state, orders, fills, cancels, and audit events (M06a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0019"
down_revision = "0018"

_SIM_ENV = "('simulated')"
_ORDER_SIDES = "('buy', 'sell')"
_ORDER_TYPES = "('market', 'limit')"
_TIME_IN_FORCE = "('day', 'gtc')"
_ORDER_STATUSES = (
    "('pending_submit', 'submitted_unknown', 'accepted', 'partially_filled', "
    "'filled', 'cancel_pending', 'canceled', 'rejected')"
)
_CANCEL_STATUSES = "('pending', 'confirmed', 'rejected')"
_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "sim_broker_accounts",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("account_id", sa.String(length=128), primary_key=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("cash_balance", sa.String(length=64), nullable=False),
        sa.Column("seed", sa.BigInteger(), nullable=False),
        sa.Column("checkpoint_json", _JSONB, nullable=False),
        sa.Column("sequence_no", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_SIM_ENV}",
            name="ck_sim_broker_accounts_env_simulated",
        ),
        sa.CheckConstraint(
            "sequence_no >= 0",
            name="ck_sim_broker_accounts_seq_nonneg",
        ),
    )

    op.create_table(
        "sim_orders",
        sa.Column("order_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("sleeve_id", sa.String(length=128), nullable=False),
        sa.Column("decision_id", sa.String(length=128), nullable=False),
        sa.Column("client_order_id", sa.String(length=128), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("order_type", sa.String(length=16), nullable=False),
        sa.Column("time_in_force", sa.String(length=8), nullable=False),
        sa.Column("ordered_qty", sa.String(length=64), nullable=False),
        sa.Column("filled_qty", sa.String(length=64), nullable=False),
        sa.Column("remaining_qty", sa.String(length=64), nullable=False),
        sa.Column("limit_price", sa.String(length=64), nullable=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("provider_template_id", sa.String(length=64), nullable=False),
        sa.Column("predicted_cost_json", _JSONB, nullable=False),
        sa.Column("realized_cost_json", _JSONB, nullable=True),
        sa.Column("depends_on_json", _JSONB, nullable=False),
        sa.Column("lease_scope_key", sa.String(length=128), nullable=True),
        sa.Column("fencing_token", sa.BigInteger(), nullable=True),
        sa.Column(
            "submission_unknown",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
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
        sa.UniqueConstraint(
            "environment",
            "client_order_id",
            name="uq_sim_orders_env_client_order_id",
        ),
        sa.CheckConstraint(
            f"environment IN {_SIM_ENV}",
            name="ck_sim_orders_env_simulated",
        ),
        sa.CheckConstraint(f"side IN {_ORDER_SIDES}", name="ck_sim_orders_side"),
        sa.CheckConstraint(f"order_type IN {_ORDER_TYPES}", name="ck_sim_orders_type"),
        sa.CheckConstraint(
            f"time_in_force IN {_TIME_IN_FORCE}", name="ck_sim_orders_tif"
        ),
        sa.CheckConstraint(f"status IN {_ORDER_STATUSES}", name="ck_sim_orders_status"),
    )

    op.create_table(
        "sim_fills",
        sa.Column("fill_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "order_id",
            sa.String(length=128),
            sa.ForeignKey("sim_orders.order_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("sequence_no", sa.BigInteger(), nullable=False),
        sa.Column("quantity", sa.String(length=64), nullable=False),
        sa.Column("price", sa.String(length=64), nullable=False),
        sa.Column("fee", sa.String(length=64), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("executed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("idempotency_key", sa.String(length=256), nullable=False),
        sa.Column(
            "recorded_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "environment",
            "idempotency_key",
            name="uq_sim_fills_env_idempotency_key",
        ),
        sa.CheckConstraint(
            f"environment IN {_SIM_ENV}",
            name="ck_sim_fills_env_simulated",
        ),
    )

    op.create_table(
        "sim_cancel_requests",
        sa.Column("cancel_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "order_id",
            sa.String(length=128),
            sa.ForeignKey("sim_orders.order_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("confirmed_filled_qty", sa.String(length=64), nullable=False),
        sa.Column("canceled_remainder_qty", sa.String(length=64), nullable=False),
        sa.Column("detail_json", _JSONB, nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"environment IN {_SIM_ENV}",
            name="ck_sim_cancel_requests_env_simulated",
        ),
        sa.CheckConstraint(
            f"status IN {_CANCEL_STATUSES}",
            name="ck_sim_cancel_requests_status",
        ),
    )

    op.create_table(
        "sim_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("order_id", sa.String(length=128), nullable=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("sequence_no", sa.BigInteger(), nullable=False),
        sa.Column("detail_json", _JSONB, nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_SIM_ENV}",
            name="ck_sim_events_env_simulated",
        ),
    )
    op.create_index("ix_sim_fills_order_id", "sim_fills", ["order_id"])
    op.create_index(
        "ix_sim_cancel_requests_order_id", "sim_cancel_requests", ["order_id"]
    )


def downgrade() -> None:
    op.drop_index("ix_sim_cancel_requests_order_id", table_name="sim_cancel_requests")
    op.drop_index("ix_sim_fills_order_id", table_name="sim_fills")
    op.drop_table("sim_events")
    op.drop_table("sim_cancel_requests")
    op.drop_table("sim_fills")
    op.drop_table("sim_orders")
    op.drop_table("sim_broker_accounts")
