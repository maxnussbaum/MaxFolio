"""Strategy sleeves, rule packs, compiled Strategy DSL IR, and decision envelopes (M01d)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0006"
down_revision = "0005"

_EXECUTION_MODES = (
    "('disabled', 'backtest', 'replay', 'research', 'local_simulation', "
    "'broker_paper', 'live_shadow', 'recommendation_only', 'approval_live', 'automated_live')"
)
_RULE_PACK_KINDS = (
    "('tax_jurisdiction', 'compliance_policy', 'strategy_template', "
    "'provider_capabilities', 'stress_scenario', 'planning_preset')"
)
_DECISION_KINDS = "('do_nothing', 'proposed_rebalance')"
_DSL_FORMATS = "('toml', 'json')"


def upgrade() -> None:
    op.create_table(
        "portfolio_configs",
        sa.Column("portfolio_id", sa.String(length=128), primary_key=True),
        sa.Column("content_hash", sa.String(length=64), primary_key=True),
        sa.Column("owner_id", sa.String(length=128), nullable=False),
        sa.Column("base_currency", sa.String(length=3), nullable=False),
        sa.Column("hidden_default_mode", sa.Boolean(), nullable=False),
        sa.Column("config_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_portfolio_configs_hash_len"
        ),
        sa.CheckConstraint(
            "length(base_currency) = 3", name="ck_portfolio_configs_currency_len"
        ),
    )

    op.create_table(
        "rule_packs",
        sa.Column("pack_id", sa.String(length=128), primary_key=True),
        sa.Column("content_hash", sa.String(length=64), primary_key=True),
        sa.Column("kind", sa.String(length=64), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("provenance_source", sa.String(length=256), nullable=False),
        sa.Column("is_synthetic_template", sa.Boolean(), nullable=False),
        sa.Column("pack_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint("length(content_hash) = 64", name="ck_rule_packs_hash_len"),
        sa.CheckConstraint(f"kind IN {_RULE_PACK_KINDS}", name="ck_rule_packs_kind"),
        sa.CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="ck_rule_packs_effective_range",
        ),
    )
    op.create_index("ix_rule_packs_pack_kind", "rule_packs", ["pack_id", "kind"])

    op.create_table(
        "strategy_dsl_documents",
        sa.Column("strategy_id", sa.String(length=128), primary_key=True),
        sa.Column("content_hash", sa.String(length=64), primary_key=True),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("dsl_format", sa.String(length=16), nullable=False),
        sa.Column("ir_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_strategy_dsl_hash_len"
        ),
        sa.CheckConstraint(
            f"dsl_format IN {_DSL_FORMATS}", name="ck_strategy_dsl_format"
        ),
    )

    op.create_table(
        "decision_envelopes",
        sa.Column("decision_id", sa.String(length=128), primary_key=True),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("portfolio_id", sa.String(length=128), nullable=False),
        sa.Column("sleeve_id", sa.String(length=128), nullable=False),
        sa.Column("instance_id", sa.String(length=128), nullable=False),
        sa.Column("strategy_id", sa.String(length=128), nullable=False),
        sa.Column("input_snapshot_id", sa.String(length=128), nullable=False),
        sa.Column("input_snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("strategy_dsl_hash", sa.String(length=64), nullable=False),
        sa.Column("decision_kind", sa.String(length=32), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("envelope_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"execution_mode IN {_EXECUTION_MODES}",
            name="ck_decision_envelopes_execution_mode",
        ),
        sa.CheckConstraint(
            f"decision_kind IN {_DECISION_KINDS}",
            name="ck_decision_envelopes_decision_kind",
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_decision_envelopes_hash_len"
        ),
        sa.CheckConstraint(
            "length(input_snapshot_hash) = 64",
            name="ck_decision_envelopes_snapshot_hash_len",
        ),
        sa.CheckConstraint(
            "length(strategy_dsl_hash) = 64",
            name="ck_decision_envelopes_dsl_hash_len",
        ),
    )
    op.create_index(
        "ix_decision_envelopes_portfolio_sleeve",
        "decision_envelopes",
        ["portfolio_id", "sleeve_id"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m01d_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% table is append-only; % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in (
        "portfolio_configs",
        "rule_packs",
        "strategy_dsl_documents",
        "decision_envelopes",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION prevent_m01d_mutation();
            """
        )


def downgrade() -> None:
    for table in (
        "decision_envelopes",
        "strategy_dsl_documents",
        "rule_packs",
        "portfolio_configs",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
    op.execute("DROP FUNCTION IF EXISTS prevent_m01d_mutation()")
    op.drop_index(
        "ix_decision_envelopes_portfolio_sleeve", table_name="decision_envelopes"
    )
    op.drop_table("decision_envelopes")
    op.drop_table("strategy_dsl_documents")
    op.drop_index("ix_rule_packs_pack_kind", table_name="rule_packs")
    op.drop_table("rule_packs")
    op.drop_table("portfolio_configs")
