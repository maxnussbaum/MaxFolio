"""Dated holdings snapshots, look-through entries, configurable macro series, and macro vintages (M07c)."""

import sqlalchemy as sa
from alembic import op

revision = "0016"
down_revision = "0015"

_SERIES_KINDS = (
    "('economic_indicator', 'yield_curve_point', 'credit_spread', 'financing_rate')"
)
_FREQUENCIES = "('daily', 'weekly', 'monthly', 'quarterly', 'annual', 'event_driven')"
_RELEASE_KINDS = "('first_release', 'revised')"


def upgrade() -> None:
    op.create_table(
        "holdings_snapshots",
        sa.Column("snapshot_id", sa.String(length=128), primary_key=True),
        sa.Column("parent_instrument_id", sa.String(length=128), nullable=False),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("as_of_date", sa.String(length=10), nullable=False),
        sa.Column("disclosure_source", sa.String(length=128), nullable=False),
        sa.Column("reported_total_weight_str", sa.String(length=64), nullable=False),
        sa.Column("disclosed_weight_str", sa.String(length=64), nullable=False),
        sa.Column("unknown_weight_str", sa.String(length=64), nullable=False),
        sa.Column("entry_count", sa.Integer(), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["parent_instrument_id"],
            ["instruments.instrument_id"],
            name="fk_holdings_snapshots_parent_instrument_id",
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_holdings_snapshots_provider_id",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_holdings_snapshots_manifest_hash",
        ),
        sa.CheckConstraint(
            "entry_count >= 0", name="ck_holdings_snapshots_entry_count"
        ),
        sa.UniqueConstraint(
            "parent_instrument_id",
            "provider_id",
            "as_of_date",
            "content_hash",
            name="uq_holdings_snapshots_natural_key",
        ),
    )
    op.create_index(
        "ix_holdings_snapshots_lookup",
        "holdings_snapshots",
        ["parent_instrument_id", "as_of_date", "known_at"],
    )

    op.create_table(
        "holdings_entries",
        sa.Column("entry_id", sa.String(length=128), primary_key=True),
        sa.Column("snapshot_id", sa.String(length=128), nullable=False),
        sa.Column("child_instrument_id", sa.String(length=128), nullable=False),
        sa.Column("child_is_registered", sa.Boolean(), nullable=False),
        sa.Column("weight_str", sa.String(length=64), nullable=False),
        sa.Column("asset_class", sa.String(length=64), nullable=True),
        sa.Column("sector", sa.String(length=64), nullable=True),
        sa.Column("region", sa.String(length=64), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["snapshot_id"],
            ["holdings_snapshots.snapshot_id"],
            name="fk_holdings_entries_snapshot_id",
        ),
        sa.UniqueConstraint(
            "snapshot_id",
            "child_instrument_id",
            name="uq_holdings_entries_snapshot_child",
        ),
    )
    op.create_index(
        "ix_holdings_entries_child",
        "holdings_entries",
        ["child_instrument_id"],
    )

    op.create_table(
        "macro_series_definitions",
        sa.Column("series_id", sa.String(length=128), primary_key=True),
        sa.Column("series_kind", sa.String(length=32), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("unit", sa.String(length=64), nullable=False),
        sa.Column("frequency", sa.String(length=32), nullable=False),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("tenor_months", sa.Integer(), nullable=True),
        sa.Column("reference_series_id", sa.String(length=128), nullable=True),
        sa.Column("currency", sa.String(length=16), nullable=True),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False, unique=True),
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
            name="fk_macro_series_definitions_provider_id",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_macro_series_definitions_manifest_hash",
        ),
        sa.CheckConstraint(
            f"series_kind IN {_SERIES_KINDS}",
            name="ck_macro_series_definitions_kind",
        ),
        sa.CheckConstraint(
            f"frequency IN {_FREQUENCIES}",
            name="ck_macro_series_definitions_frequency",
        ),
        sa.CheckConstraint(
            "tenor_months IS NULL OR tenor_months > 0",
            name="ck_macro_series_definitions_tenor_positive",
        ),
        sa.CheckConstraint(
            "series_kind <> 'yield_curve_point' OR tenor_months IS NOT NULL",
            name="ck_macro_series_definitions_yc_requires_tenor",
        ),
    )
    op.create_index(
        "ix_macro_series_definitions_kind",
        "macro_series_definitions",
        ["series_kind"],
    )

    op.create_table(
        "macro_observations",
        sa.Column("observation_id", sa.String(length=128), primary_key=True),
        sa.Column("series_id", sa.String(length=128), nullable=False),
        sa.Column("provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("observation_period", sa.String(length=32), nullable=False),
        sa.Column("value_str", sa.String(length=64), nullable=False),
        sa.Column("revision_number", sa.Integer(), nullable=False),
        sa.Column("release_kind", sa.String(length=32), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_synthetic", sa.Boolean(), nullable=False),
        sa.Column("partition_year", sa.Integer(), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["series_id"],
            ["macro_series_definitions.series_id"],
            name="fk_macro_observations_series_id",
        ),
        sa.ForeignKeyConstraint(
            ["provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_macro_observations_provider_id",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_macro_observations_manifest_hash",
        ),
        sa.CheckConstraint(
            "revision_number >= 1",
            name="ck_macro_observations_revision_positive",
        ),
        sa.CheckConstraint(
            f"release_kind IN {_RELEASE_KINDS}",
            name="ck_macro_observations_release_kind",
        ),
        sa.UniqueConstraint(
            "series_id",
            "observation_period",
            "revision_number",
            "provider_id",
            "content_hash",
            name="uq_macro_observations_natural_key",
        ),
    )
    op.create_index(
        "ix_macro_observations_lookup",
        "macro_observations",
        ["series_id", "observation_period", "known_at"],
    )
    op.create_index(
        "ix_macro_observations_partition_year",
        "macro_observations",
        ["partition_year"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m07c_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% table is append-only; % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in (
        "holdings_snapshots",
        "holdings_entries",
        "macro_series_definitions",
        "macro_observations",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION prevent_m07c_mutation();
            """
        )


def downgrade() -> None:
    for table in (
        "macro_observations",
        "macro_series_definitions",
        "holdings_entries",
        "holdings_snapshots",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
    op.execute("DROP FUNCTION IF EXISTS prevent_m07c_mutation()")
    op.drop_index(
        "ix_macro_observations_partition_year", table_name="macro_observations"
    )
    op.drop_index("ix_macro_observations_lookup", table_name="macro_observations")
    op.drop_table("macro_observations")
    op.drop_index(
        "ix_macro_series_definitions_kind", table_name="macro_series_definitions"
    )
    op.drop_table("macro_series_definitions")
    op.drop_index("ix_holdings_entries_child", table_name="holdings_entries")
    op.drop_table("holdings_entries")
    op.drop_index("ix_holdings_snapshots_lookup", table_name="holdings_snapshots")
    op.drop_table("holdings_snapshots")
