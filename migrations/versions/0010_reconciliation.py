"""Append-only reconciliation audit, discrepancies, designations, invalidations, blocks, and freshness policies (M03d)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0010"
down_revision = "0009"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_RECON_MODES = "('incremental', 'daily', 'startup', 'pretrade')"
_COMPLETENESS = "('complete', 'partial', 'missing_gap', 'unverified')"
_SEVERITIES = "('info', 'warning', 'high', 'critical')"
_IMPACT_SCOPES = "('position', 'cash', 'lot', 'sleeve', 'account', 'environment')"
_DISC_STATUSES = "('open', 'evidence_recorded', 'acknowledged', 'verified_resolved')"
_DESIGNATION_KINDS = "('managed', 'protected', 'unmanaged')"
_DECISION_TYPES = (
    "('order_execution', 'rebalance', 'risk_report', 'analytics', 'research')"
)
_EVENT_TYPES = (
    "('run_started', 'run_completed', 'discrepancy_opened', 'evidence_recorded', "
    "'discrepancy_acknowledged', 'discrepancy_verified_resolved', 'plan_invalidated', "
    "'designation_set', 'outage_isolated', 'analytics_marked_stale', 'freshness_blocked')"
)


def upgrade() -> None:
    op.create_table(
        "reconciliation_runs",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("run_id", sa.String(length=128), primary_key=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("mode", sa.String(length=24), nullable=False),
        sa.Column("source_id", sa.String(length=128), nullable=False),
        sa.Column("completeness_flag", sa.String(length=24), nullable=False),
        sa.Column("analytics_stale", sa.Boolean(), nullable=False),
        sa.Column("blocks_all_execution", sa.Boolean(), nullable=False),
        sa.Column("as_of_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("discrepancy_count", sa.BigInteger(), nullable=False),
        sa.Column("resolved_count", sa.BigInteger(), nullable=False),
        sa.Column("invariant_failures", sa.BigInteger(), nullable=False),
        sa.Column("snapshot_hash", sa.String(length=64), nullable=False),
        sa.Column("run_hash", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("request_json", postgresql.JSONB(), nullable=False),
        sa.Column("result_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "environment", "idempotency_key", name="uq_reconciliation_runs_idempotency"
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_reconciliation_runs_env"
        ),
        sa.CheckConstraint(
            f"mode IN {_RECON_MODES}", name="ck_reconciliation_runs_mode"
        ),
        sa.CheckConstraint(
            f"completeness_flag IN {_COMPLETENESS}",
            name="ck_reconciliation_runs_completeness",
        ),
        sa.CheckConstraint(
            "length(snapshot_hash) = 64", name="ck_reconciliation_runs_snap_hash_len"
        ),
        sa.CheckConstraint(
            "length(run_hash) = 64", name="ck_reconciliation_runs_run_hash_len"
        ),
    )

    op.create_table(
        "reconciliation_discrepancies",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("discrepancy_id", sa.String(length=128), primary_key=True),
        sa.Column("scope_key", sa.String(length=256), nullable=False),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=True),
        sa.Column("lot_id", sa.String(length=128), nullable=True),
        sa.Column("sleeve_id", sa.String(length=128), nullable=True),
        sa.Column("currency", sa.String(length=3), nullable=True),
        sa.Column("kind", sa.String(length=48), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("impact_scope", sa.String(length=24), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("blocks_operations", sa.Boolean(), nullable=False),
        sa.Column("expected_value_str", sa.String(length=128), nullable=False),
        sa.Column("actual_value_str", sa.String(length=128), nullable=False),
        sa.Column("delta_value_str", sa.String(length=256), nullable=False),
        sa.Column("detected_run_id", sa.String(length=128), nullable=False),
        sa.Column("verified_run_id", sa.String(length=128), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["environment", "detected_run_id"],
            ["reconciliation_runs.environment", "reconciliation_runs.run_id"],
            name="fk_recon_disc_detected_run",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["environment", "verified_run_id"],
            ["reconciliation_runs.environment", "reconciliation_runs.run_id"],
            name="fk_recon_disc_verified_run",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"environment IN {_ENVIRONMENTS}", name="ck_recon_disc_env"),
        sa.CheckConstraint(f"severity IN {_SEVERITIES}", name="ck_recon_disc_severity"),
        sa.CheckConstraint(
            f"impact_scope IN {_IMPACT_SCOPES}", name="ck_recon_disc_impact_scope"
        ),
        sa.CheckConstraint(f"status IN {_DISC_STATUSES}", name="ck_recon_disc_status"),
        sa.CheckConstraint("length(content_hash) = 64", name="ck_recon_disc_hash_len"),
    )
    op.create_index(
        "ix_recon_disc_scope_status",
        "reconciliation_discrepancies",
        ["environment", "scope_key", "status"],
    )
    op.create_index(
        "ix_recon_disc_detected_run",
        "reconciliation_discrepancies",
        ["environment", "detected_run_id"],
    )
    op.create_index(
        "ix_recon_disc_verified_run",
        "reconciliation_discrepancies",
        ["environment", "verified_run_id"],
    )

    op.create_table(
        "reconciliation_events",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("discrepancy_id", sa.String(length=128), nullable=True),
        sa.Column("run_id", sa.String(length=128), nullable=True),
        sa.Column("event_type", sa.String(length=40), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("note", sa.String(length=512), nullable=False),
        sa.Column("evidence_hash", sa.String(length=64), nullable=True),
        sa.Column("event_json", postgresql.JSONB(), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_recon_events_env"
        ),
        sa.CheckConstraint(
            f"event_type IN {_EVENT_TYPES}", name="ck_recon_events_type"
        ),
    )

    op.create_table(
        "position_designations",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("designation_id", sa.String(length=128), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("lot_id", sa.String(length=128), nullable=True),
        sa.Column("designation_kind", sa.String(length=24), nullable=False),
        sa.Column("protected_quantity_str", sa.String(length=64), nullable=True),
        sa.Column("reason", sa.String(length=256), nullable=False),
        sa.Column("set_by", sa.String(length=128), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_pos_designations_env"
        ),
        sa.CheckConstraint(
            f"designation_kind IN {_DESIGNATION_KINDS}",
            name="ck_pos_designations_kind",
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_pos_designations_hash_len"
        ),
    )
    op.create_index(
        "ix_pos_designations_lookup",
        "position_designations",
        ["environment", "ledger_account_id", "instrument_id", "effective_at"],
    )

    op.create_table(
        "plan_invalidations",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("invalidation_id", sa.String(length=128), primary_key=True),
        sa.Column("decision_id", sa.String(length=128), nullable=False),
        sa.Column("triggering_discrepancy_id", sa.String(length=128), nullable=False),
        sa.Column("external_trade_id", sa.String(length=128), nullable=True),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("invalidated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["decision_id"],
            ["decision_envelopes.decision_id"],
            name="fk_plan_invalidations_decision",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_plan_invalidations_env"
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_plan_invalidations_hash_len"
        ),
    )
    op.create_index(
        "ix_plan_invalidations_decision",
        "plan_invalidations",
        ["decision_id"],
    )

    op.create_table(
        "operation_blocks",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("scope_key", sa.String(length=256), primary_key=True),
        sa.Column("discrepancy_id", sa.String(length=128), nullable=False),
        sa.Column("severity", sa.String(length=16), nullable=False),
        sa.Column("impact_scope", sa.String(length=24), nullable=False),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("blocked_since_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_operation_blocks_env"
        ),
        sa.CheckConstraint(
            f"severity IN {_SEVERITIES}", name="ck_operation_blocks_severity"
        ),
        sa.CheckConstraint(
            f"impact_scope IN {_IMPACT_SCOPES}", name="ck_operation_blocks_scope"
        ),
    )

    op.create_table(
        "reconciliation_freshness_policies",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("decision_type", sa.String(length=32), primary_key=True),
        sa.Column("max_age_seconds", sa.BigInteger(), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_recon_freshness_env"
        ),
        sa.CheckConstraint(
            f"decision_type IN {_DECISION_TYPES}",
            name="ck_recon_freshness_decision_type",
        ),
        sa.CheckConstraint(
            "max_age_seconds > 0", name="ck_recon_freshness_max_age_pos"
        ),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m03d_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'append-only M03d table % forbids %', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in (
        "reconciliation_runs",
        "reconciliation_events",
        "position_designations",
        "plan_invalidations",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION prevent_m03d_mutation();
            """
        )


def downgrade() -> None:
    for table in (
        "plan_invalidations",
        "position_designations",
        "reconciliation_events",
        "reconciliation_runs",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table};")
    op.execute("DROP FUNCTION IF EXISTS prevent_m03d_mutation();")
    op.drop_table("reconciliation_freshness_policies")
    op.drop_table("operation_blocks")
    op.drop_index("ix_plan_invalidations_decision", table_name="plan_invalidations")
    op.drop_table("plan_invalidations")
    op.drop_index("ix_pos_designations_lookup", table_name="position_designations")
    op.drop_table("position_designations")
    op.drop_table("reconciliation_events")
    op.drop_index(
        "ix_recon_disc_verified_run", table_name="reconciliation_discrepancies"
    )
    op.drop_index(
        "ix_recon_disc_detected_run", table_name="reconciliation_discrepancies"
    )
    op.drop_index(
        "ix_recon_disc_scope_status", table_name="reconciliation_discrepancies"
    )
    op.drop_table("reconciliation_discrepancies")
    op.drop_table("reconciliation_runs")
