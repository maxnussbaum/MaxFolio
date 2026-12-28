"""Versioned price histories, adjustments, conflicts, overrides, quarantine, checkpoints, and retention policies (M07b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0015"
down_revision = "0014"

_GRANULARITIES = "('daily', 'minute_1', 'minute_5', 'hour_1')"
_ACTION_KINDS = "('split', 'reverse_split', 'cash_dividend')"
_OVERRIDE_KINDS = (
    "('replace_bar', 'suppress_bar', 'accept_conflict', 'manual_adjustment')"
)
_CONFLICT_STATUSES = "('unresolved', 'resolved_by_override')"
_RUN_STATUSES = "('running', 'paused', 'completed', 'failed')"
_CHECKPOINT_STATUSES = "('completed', 'failed')"
_JSON_TYPE = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "price_retention_policies",
        sa.Column("policy_id", sa.String(length=128), primary_key=True),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("retention_limit_days", sa.Integer(), nullable=True),
        sa.Column("export_allowed", sa.Boolean(), nullable=False),
        sa.Column("redistribution_allowed", sa.Boolean(), nullable=False),
        sa.Column("effective_from", sa.String(length=10), nullable=False),
        sa.Column("effective_until", sa.String(length=10), nullable=True),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_price_retention_policies_provider_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_price_retention_policies_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "retention_limit_days IS NULL OR retention_limit_days > 0",
            name="ck_price_retention_policies_days_pos",
        ),
        sa.CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="ck_price_retention_policies_range",
        ),
        sa.CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_price_retention_policies_reason_nonempty",
        ),
    )
    op.create_index(
        "ix_price_retention_policies_lookup",
        "price_retention_policies",
        ["provider_id", "effective_from", "known_at"],
    )

    op.create_table(
        "price_datasets",
        sa.Column("dataset_id", sa.String(length=128), primary_key=True),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("granularity", sa.String(length=16), nullable=False),
        sa.Column("intraday_justification", sa.String(length=512), nullable=True),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("row_count", sa.Integer(), nullable=False),
        sa.Column("min_session_date", sa.String(length=10), nullable=False),
        sa.Column("max_session_date", sa.String(length=10), nullable=False),
        sa.Column("partition_key", sa.String(length=16), nullable=False),
        sa.Column("parquet_path", sa.String(length=512), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_price_datasets_provider_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_price_datasets_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"granularity IN {_GRANULARITIES}",
            name="ck_price_datasets_granularity",
        ),
        sa.CheckConstraint(
            "granularity = 'daily' OR (intraday_justification IS NOT NULL AND length(trim(intraday_justification)) > 0)",
            name="ck_price_datasets_intraday_justification",
        ),
        sa.CheckConstraint("row_count >= 0", name="ck_price_datasets_row_count_nonneg"),
    )

    op.create_table(
        "price_bars",
        sa.Column("bar_id", sa.String(length=128), primary_key=True),
        sa.Column("dataset_id", sa.String(length=128), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("venue_mic", sa.String(length=4), nullable=False),
        sa.Column("granularity", sa.String(length=16), nullable=False),
        sa.Column("session_date", sa.String(length=10), nullable=False),
        sa.Column("open_str", sa.String(length=48), nullable=False),
        sa.Column("high_str", sa.String(length=48), nullable=False),
        sa.Column("low_str", sa.String(length=48), nullable=False),
        sa.Column("close_str", sa.String(length=48), nullable=False),
        sa.Column("volume_str", sa.String(length=48), nullable=False),
        sa.Column("currency", sa.String(length=16), nullable=False),
        sa.Column("bar_timestamp_utc", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "is_synthetic",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("partition_year", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["dataset_id"],
            ["price_datasets.dataset_id"],
            name="fk_price_bars_dataset_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_bars_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_price_bars_provider_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "dataset_id",
            "instrument_id",
            "granularity",
            "session_date",
            "venue_mic",
            name="uq_price_bars_dataset_key",
        ),
        sa.CheckConstraint(
            f"granularity IN {_GRANULARITIES}",
            name="ck_price_bars_granularity",
        ),
    )
    op.create_index(
        "ix_price_bars_lookup",
        "price_bars",
        ["instrument_id", "granularity", "session_date", "known_at"],
    )
    op.create_index(
        "ix_price_bars_partition_year",
        "price_bars",
        ["partition_year", "instrument_id"],
    )

    op.create_table(
        "price_corporate_actions",
        sa.Column("action_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("action_kind", sa.String(length=32), nullable=False),
        sa.Column("ex_date", sa.String(length=10), nullable=False),
        sa.Column("ratio_num_str", sa.String(length=48), nullable=True),
        sa.Column("ratio_den_str", sa.String(length=48), nullable=True),
        sa.Column("cash_amount_str", sa.String(length=48), nullable=True),
        sa.Column("currency", sa.String(length=16), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_corporate_actions_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_price_corporate_actions_provider_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_price_corporate_actions_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"action_kind IN {_ACTION_KINDS}",
            name="ck_price_corporate_actions_kind",
        ),
    )

    op.create_table(
        "price_adjustment_factors",
        sa.Column("factor_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("adjustment_version", sa.String(length=64), nullable=False),
        sa.Column("session_date", sa.String(length=10), nullable=False),
        sa.Column("basis_date", sa.String(length=10), nullable=False),
        sa.Column("split_factor_str", sa.String(length=48), nullable=False),
        sa.Column("total_return_factor_str", sa.String(length=48), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_adjustment_factors_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_price_adjustment_factors_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "instrument_id",
            "adjustment_version",
            "session_date",
            name="uq_price_adjustment_factors_key",
        ),
    )

    op.create_table(
        "price_proxy_links",
        sa.Column("proxy_link_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("proxy_instrument_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("effective_from", sa.String(length=10), nullable=False),
        sa.Column("effective_until", sa.String(length=10), nullable=False),
        sa.Column("scale_factor_str", sa.String(length=48), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_proxy_links_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["proxy_instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_proxy_links_proxy_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_price_proxy_links_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "instrument_id <> proxy_instrument_id",
            name="ck_price_proxy_links_no_self_loop",
        ),
        sa.CheckConstraint(
            "effective_until > effective_from",
            name="ck_price_proxy_links_range",
        ),
    )

    op.create_table(
        "price_conflicts",
        sa.Column("conflict_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("existing_bar_id", sa.String(length=128), nullable=False),
        sa.Column("candidate_bar_id", sa.String(length=128), nullable=False),
        sa.Column("session_date", sa.String(length=10), nullable=False),
        sa.Column("granularity", sa.String(length=16), nullable=False),
        sa.Column("venue_mic", sa.String(length=4), nullable=False),
        sa.Column("diff_json", _JSON_TYPE, nullable=False),
        sa.Column("detected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "resolution_status",
            sa.String(length=32),
            nullable=False,
            server_default=sa.text("'unresolved'"),
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_conflicts_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["existing_bar_id"],
            ["price_bars.bar_id"],
            name="fk_price_conflicts_existing_bar_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["candidate_bar_id"],
            ["price_bars.bar_id"],
            name="fk_price_conflicts_candidate_bar_id",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint(
            "existing_bar_id",
            "candidate_bar_id",
            name="uq_price_conflicts_pair",
        ),
        sa.CheckConstraint(
            f"resolution_status IN {_CONFLICT_STATUSES}",
            name="ck_price_conflicts_status",
        ),
    )

    op.create_table(
        "price_overrides",
        sa.Column("override_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("target_bar_id", sa.String(length=128), nullable=True),
        sa.Column("target_conflict_id", sa.String(length=128), nullable=True),
        sa.Column("reverses_override_id", sa.String(length=128), nullable=True),
        sa.Column("override_kind", sa.String(length=32), nullable=False),
        sa.Column("replacement_payload_json", _JSON_TYPE, nullable=True),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("author", sa.String(length=128), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_overrides_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["target_bar_id"],
            ["price_bars.bar_id"],
            name="fk_price_overrides_target_bar_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["target_conflict_id"],
            ["price_conflicts.conflict_id"],
            name="fk_price_overrides_target_conflict_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["reverses_override_id"],
            ["price_overrides.override_id"],
            name="fk_price_overrides_reverses_override_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"override_kind IN {_OVERRIDE_KINDS}",
            name="ck_price_overrides_kind",
        ),
        sa.CheckConstraint(
            "length(trim(reason)) > 0",
            name="ck_price_overrides_reason_nonempty",
        ),
    )
    op.create_index(
        "ix_price_conflicts_instrument_id",
        "price_conflicts",
        ["instrument_id", "session_date"],
    )
    op.create_index(
        "ix_price_conflicts_candidate_bar_id",
        "price_conflicts",
        ["candidate_bar_id"],
    )
    op.create_index(
        "ix_price_overrides_target_bar_id",
        "price_overrides",
        ["target_bar_id"],
    )
    op.create_index(
        "ix_price_overrides_target_conflict_id",
        "price_overrides",
        ["target_conflict_id"],
    )
    op.create_index(
        "ix_price_overrides_reverses_override_id",
        "price_overrides",
        ["reverses_override_id"],
    )

    op.create_table(
        "price_quarantine_records",
        sa.Column("quarantine_id", sa.String(length=128), primary_key=True),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("detail", sa.String(length=1024), nullable=False),
        sa.Column("payload_json", _JSON_TYPE, nullable=False),
        sa.Column("quarantined_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_price_quarantine_provider_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_price_quarantine_manifest_hash",
            ondelete="RESTRICT",
        ),
    )

    op.create_table(
        "price_ingestion_runs",
        sa.Column("run_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "idempotency_key", sa.String(length=128), nullable=False, unique=True
        ),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("granularity", sa.String(length=16), nullable=False),
        sa.Column("start_date", sa.String(length=10), nullable=False),
        sa.Column("end_date", sa.String(length=10), nullable=False),
        sa.Column(
            "chunks_total", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "chunks_completed",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "bars_ingested", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column(
            "conflicts_detected",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "quarantined_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_price_ingestion_runs_provider_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_price_ingestion_runs_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"status IN {_RUN_STATUSES}",
            name="ck_price_ingestion_runs_status",
        ),
        sa.CheckConstraint(
            f"granularity IN {_GRANULARITIES}",
            name="ck_price_ingestion_runs_granularity",
        ),
    )

    op.create_table(
        "price_ingestion_checkpoints",
        sa.Column("run_id", sa.String(length=128), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("chunk_key", sa.String(length=64), nullable=False),
        sa.Column("chunk_start_date", sa.String(length=10), nullable=False),
        sa.Column("chunk_end_date", sa.String(length=10), nullable=False),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("dataset_id", sa.String(length=128), nullable=True),
        sa.Column(
            "bars_written", sa.Integer(), nullable=False, server_default=sa.text("0")
        ),
        sa.Column("content_hash", sa.String(length=64), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint(
            "run_id",
            "instrument_id",
            "chunk_key",
            name="pk_price_ingestion_checkpoints",
        ),
        sa.ForeignKeyConstraint(
            ["run_id"],
            ["price_ingestion_runs.run_id"],
            name="fk_price_checkpoints_run_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_price_checkpoints_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["dataset_id"],
            ["price_datasets.dataset_id"],
            name="fk_price_checkpoints_dataset_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"status IN {_CHECKPOINT_STATUSES}",
            name="ck_price_checkpoints_status",
        ),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m07b_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% table is append-only; % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in (
        "price_retention_policies",
        "price_datasets",
        "price_bars",
        "price_corporate_actions",
        "price_adjustment_factors",
        "price_proxy_links",
        "price_overrides",
        "price_quarantine_records",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION prevent_m07b_mutation();
            """
        )


def downgrade() -> None:
    for table in (
        "price_quarantine_records",
        "price_overrides",
        "price_proxy_links",
        "price_adjustment_factors",
        "price_corporate_actions",
        "price_bars",
        "price_datasets",
        "price_retention_policies",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
    op.execute("DROP FUNCTION IF EXISTS prevent_m07b_mutation()")
    op.drop_table("price_ingestion_checkpoints")
    op.drop_table("price_ingestion_runs")
    op.drop_table("price_quarantine_records")
    op.drop_index(
        "ix_price_overrides_reverses_override_id", table_name="price_overrides"
    )
    op.drop_index("ix_price_overrides_target_conflict_id", table_name="price_overrides")
    op.drop_index("ix_price_overrides_target_bar_id", table_name="price_overrides")
    op.drop_table("price_overrides")
    op.drop_index("ix_price_conflicts_candidate_bar_id", table_name="price_conflicts")
    op.drop_index("ix_price_conflicts_instrument_id", table_name="price_conflicts")
    op.drop_table("price_conflicts")
    op.drop_table("price_proxy_links")
    op.drop_table("price_adjustment_factors")
    op.drop_table("price_corporate_actions")
    op.drop_index("ix_price_bars_partition_year", table_name="price_bars")
    op.drop_index("ix_price_bars_lookup", table_name="price_bars")
    op.drop_table("price_bars")
    op.drop_table("price_datasets")
    op.drop_index(
        "ix_price_retention_policies_lookup", table_name="price_retention_policies"
    )
    op.drop_table("price_retention_policies")
