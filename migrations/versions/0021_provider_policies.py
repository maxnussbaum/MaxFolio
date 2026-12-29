"""Provider adapter version pins, policy evaluation audit log, and account health/freshness state (M08b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0021"
down_revision = "0020"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")
_OPERATIONS = (
    "('read_positions', 'read_lots', 'read_balances', 'submit_order', "
    "'cancel_order', 'liquidate', 'bank_transfer', 'deposit', 'withdraw', 'margin_borrow')"
)
_DECISION_TYPES = "('rebalance', 'tax_lot_selection', 'reporting', 'risk_check')"


def upgrade() -> None:
    op.create_table(
        "provider_adapter_pins",
        sa.Column("pin_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "account_id",
            sa.String(length=128),
            sa.ForeignKey("accounts.account_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("provider_id", sa.String(length=64), nullable=False),
        sa.Column("pinned_version", sa.String(length=32), nullable=False),
        sa.Column("template_pack_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "pinned_by",
            sa.String(length=128),
            nullable=False,
            server_default="operator",
        ),
        sa.Column("fixture_replay_hash", sa.String(length=64), nullable=False),
        sa.Column("pinned_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "account_id", "provider_id", name="uq_provider_adapter_pins_acct_prov"
        ),
    )
    op.create_index(
        "ix_provider_adapter_pins_account_id",
        "provider_adapter_pins",
        ["account_id"],
    )

    op.create_table(
        "provider_account_health",
        sa.Column(
            "account_id",
            sa.String(length=128),
            sa.ForeignKey("accounts.account_id", ondelete="RESTRICT"),
            primary_key=True,
        ),
        sa.Column("provider_id", sa.String(length=64), nullable=False),
        sa.Column(
            "outage_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column("outage_reason", sa.String(length=512), nullable=True),
        sa.Column("last_lots_as_of", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "stale_analytics",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "revoked_operations_json",
            _JSONB,
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "rate_limit_used",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("rate_limit_window_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "rate_limit_used >= 0", name="ck_provider_account_health_rate_used_nonneg"
        ),
    )

    op.create_table(
        "provider_policy_evaluations",
        sa.Column("evaluation_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "account_id",
            sa.String(length=128),
            sa.ForeignKey("accounts.account_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("provider_id", sa.String(length=64), nullable=False),
        sa.Column("template_version", sa.String(length=32), nullable=False),
        sa.Column("pinned_version", sa.String(length=32), nullable=True),
        sa.Column("operation", sa.String(length=32), nullable=False),
        sa.Column("decision_type", sa.String(length=32), nullable=False),
        sa.Column("allowed", sa.Boolean(), nullable=False),
        sa.Column(
            "stale_analytics",
            sa.Boolean(),
            nullable=False,
            server_default=sa.false(),
        ),
        sa.Column(
            "refusal_codes_json",
            _JSONB,
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column(
            "reasons_json",
            _JSONB,
            nullable=False,
            server_default=sa.text("'[]'"),
        ),
        sa.Column("manual_fallback_guidance", sa.String(length=512), nullable=True),
        sa.Column("sanitized_payload_hash", sa.String(length=64), nullable=True),
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"operation IN {_OPERATIONS}", name="ck_provider_policy_eval_operation"
        ),
        sa.CheckConstraint(
            f"decision_type IN {_DECISION_TYPES}",
            name="ck_provider_policy_eval_decision_type",
        ),
    )
    op.create_index(
        "ix_provider_policy_evaluations_account_id",
        "provider_policy_evaluations",
        ["account_id"],
    )
    op.create_index(
        "ix_provider_policy_evaluations_evaluated_at",
        "provider_policy_evaluations",
        ["evaluated_at"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_provider_policy_evaluations_evaluated_at",
        table_name="provider_policy_evaluations",
    )
    op.drop_index(
        "ix_provider_policy_evaluations_account_id",
        table_name="provider_policy_evaluations",
    )
    op.drop_table("provider_policy_evaluations")
    op.drop_table("provider_account_health")
    op.drop_index(
        "ix_provider_adapter_pins_account_id",
        table_name="provider_adapter_pins",
    )
    op.drop_table("provider_adapter_pins")
