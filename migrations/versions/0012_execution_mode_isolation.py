"""Execution-mode isolation configs, append-only audit events, and experiment cache (M04d)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0012"
down_revision = "0011"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_CACHE_ENVIRONMENTS = "('research', 'simulated')"
_EXECUTION_MODES = (
    "('disabled', 'backtest', 'replay', 'research', "
    "'local_simulation', 'broker_paper', 'live_shadow', "
    "'recommendation_only', 'approval_live', 'automated_live')"
)
_AUDIT_EVENT_TYPES = (
    "('mode_configured', 'mode_transitioned', 'transition_denied', "
    "'port_access_denied', 'admission_accepted', 'admission_deferred', "
    "'cache_hit', 'cache_miss')"
)
_ENV_MODE_ALIGNMENT = (
    "(execution_mode = 'disabled') OR "
    "(environment = 'research' AND execution_mode IN ('backtest', 'replay', 'research')) OR "
    "(environment = 'simulated' AND execution_mode IN ('local_simulation', 'broker_paper')) OR "
    "(environment = 'shadow' AND execution_mode = 'live_shadow') OR "
    "(environment = 'live' AND execution_mode IN ('recommendation_only', 'approval_live', 'automated_live'))"
)
_PARTITION_REF_REQUIRED = (
    "(execution_mode NOT IN ('backtest', 'replay', 'research', 'local_simulation')) OR "
    "(partition_ref IS NOT NULL AND length(trim(partition_ref)) > 0)"
)
_LIVE_AUTH_REQUIRED = (
    "(execution_mode NOT IN ('approval_live', 'automated_live')) OR "
    "(authorization_ref IS NOT NULL AND length(trim(authorization_ref)) > 0 "
    "AND promotion_evidence_hash IS NOT NULL AND length(promotion_evidence_hash) = 64)"
)


def upgrade() -> None:
    op.create_table(
        "strategy_execution_configs",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("strategy_id", sa.String(length=128), primary_key=True),
        sa.Column("instance_id", sa.String(length=128), primary_key=True),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("config_snapshot_id", sa.String(length=128), nullable=False),
        sa.Column("config_hash", sa.String(length=64), nullable=False),
        sa.Column("partition_ref", sa.String(length=256), nullable=True),
        sa.Column(
            "intraday_enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "intraday_min_interval_seconds",
            sa.Integer(),
            nullable=False,
            server_default="0",
        ),
        sa.Column("max_concurrency", sa.Integer(), nullable=False, server_default="1"),
        sa.Column(
            "memory_budget_mb", sa.Integer(), nullable=False, server_default="256"
        ),
        sa.Column("authorization_ref", sa.String(length=128), nullable=True),
        sa.Column("promotion_evidence_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_strat_exec_cfg_env",
        ),
        sa.CheckConstraint(
            f"execution_mode IN {_EXECUTION_MODES}",
            name="ck_strat_exec_cfg_mode",
        ),
        sa.CheckConstraint(
            _ENV_MODE_ALIGNMENT,
            name="ck_strat_exec_cfg_env_mode_align",
        ),
        sa.CheckConstraint(
            _PARTITION_REF_REQUIRED,
            name="ck_strat_exec_cfg_partition_req",
        ),
        sa.CheckConstraint(
            _LIVE_AUTH_REQUIRED,
            name="ck_strat_exec_cfg_live_auth_req",
        ),
        sa.CheckConstraint(
            "length(config_hash) = 64",
            name="ck_strat_exec_cfg_hash_len",
        ),
        sa.CheckConstraint(
            "promotion_evidence_hash IS NULL OR length(promotion_evidence_hash) = 64",
            name="ck_strat_exec_cfg_evidence_hash_len",
        ),
        sa.CheckConstraint(
            "NOT intraday_enabled OR intraday_min_interval_seconds >= 60",
            name="ck_strat_exec_cfg_intraday_floor",
        ),
        sa.CheckConstraint(
            "max_concurrency >= 1 AND memory_budget_mb >= 64",
            name="ck_strat_exec_cfg_budget_bounds",
        ),
    )

    op.create_table(
        "execution_mode_audit_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("strategy_id", sa.String(length=128), nullable=False),
        sa.Column("instance_id", sa.String(length=128), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("from_mode", sa.String(length=32), nullable=True),
        sa.Column("to_mode", sa.String(length=32), nullable=True),
        sa.Column("reason", sa.String(length=256), nullable=False),
        sa.Column("config_snapshot_id", sa.String(length=128), nullable=True),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_exec_mode_audit_env",
        ),
        sa.CheckConstraint(
            f"event_type IN {_AUDIT_EVENT_TYPES}",
            name="ck_exec_mode_audit_event_type",
        ),
        sa.CheckConstraint(
            f"from_mode IS NULL OR from_mode IN {_EXECUTION_MODES}",
            name="ck_exec_mode_audit_from_mode",
        ),
        sa.CheckConstraint(
            f"to_mode IS NULL OR to_mode IN {_EXECUTION_MODES}",
            name="ck_exec_mode_audit_to_mode",
        ),
        sa.Index(
            "ix_exec_mode_audit_env_strat_time",
            "environment",
            "strategy_id",
            "occurred_at",
        ),
    )

    op.create_table(
        "experiment_cache_entries",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("cache_key", sa.String(length=64), primary_key=True),
        sa.Column("strategy_id", sa.String(length=128), nullable=False),
        sa.Column("partition_ref", sa.String(length=256), nullable=False),
        sa.Column("params_hash", sa.String(length=64), nullable=False),
        sa.Column("result_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "result_payload",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
        ),
        sa.Column("hit_count", sa.BigInteger(), nullable=False, server_default="0"),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column(
            "last_accessed_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_CACHE_ENVIRONMENTS}",
            name="ck_exp_cache_env_nonlive",
        ),
        sa.CheckConstraint(
            "length(cache_key) = 64 AND length(params_hash) = 64 AND length(result_hash) = 64",
            name="ck_exp_cache_hash_lens",
        ),
        sa.CheckConstraint(
            "hit_count >= 0",
            name="ck_exp_cache_hits_nonneg",
        ),
        sa.Index(
            "ix_exp_cache_env_strategy",
            "environment",
            "strategy_id",
        ),
    )

    op.execute(
        """
        CREATE FUNCTION prevent_exec_mode_audit_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'execution_mode_audit_events is append-only';
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_execution_mode_audit_events_immutable
        BEFORE UPDATE OR DELETE ON execution_mode_audit_events
        FOR EACH ROW EXECUTE FUNCTION prevent_exec_mode_audit_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_execution_mode_audit_events_immutable "
        "ON execution_mode_audit_events"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_exec_mode_audit_mutation()")
    op.drop_table("experiment_cache_entries")
    op.drop_table("execution_mode_audit_events")
    op.drop_table("strategy_execution_configs")
