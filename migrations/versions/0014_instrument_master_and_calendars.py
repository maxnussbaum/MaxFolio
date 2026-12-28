"""Instrument master, dated symbol mappings, provider registry, calendar snapshots, and unified event calendar (M07a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0014"
down_revision = "0013"

_PROVIDER_TIERS = "('free_baseline', 'costed_upgrade')"
_ENRICHMENT_STAGES = "('discovery', 'core_reference', 'enrichment', 'research_only')"
_INSTRUMENT_CLASSES = (
    "('etf', 'equity', 'cash_equivalent', 'fixed_income', "
    "'mutual_fund', 'option', 'future', 'other_approved')"
)
_CALENDAR_KINDS = "('trading', 'settlement', 'bank', 'exceptional_override')"
_CALENDAR_TIERS = "('exceptional_override', 'declarative_pack', 'python_adapter')"
_EVENT_KINDS = (
    "('macro_release', 'dividend_ex_date', 'dividend_pay_date', "
    "'corporate_action', 'rebalance_window', 'trading_halt', "
    "'exchange_early_close', 'settlement_holiday', 'bank_holiday', 'custom')"
)
_JSON_TYPE = postgresql.JSONB(astext_type=sa.Text()).with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "market_data_providers",
        sa.Column("provider_id", sa.String(length=128), primary_key=True),
        sa.Column("display_name", sa.String(length=128), nullable=False),
        sa.Column("tier", sa.String(length=32), nullable=False),
        sa.Column("priority", sa.Integer(), nullable=False),
        sa.Column("enrichment_stage", sa.String(length=32), nullable=False),
        sa.Column("supported_classes", _JSON_TYPE, nullable=False),
        sa.Column("licensing_note", sa.String(length=512), nullable=False),
        sa.Column("retention_limit_days", sa.Integer(), nullable=True),
        sa.Column(
            "enabled",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_market_data_providers_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"tier IN {_PROVIDER_TIERS}",
            name="ck_market_data_providers_tier",
        ),
        sa.CheckConstraint(
            f"enrichment_stage IN {_ENRICHMENT_STAGES}",
            name="ck_market_data_providers_enrichment_stage",
        ),
        sa.CheckConstraint(
            "priority >= 0",
            name="ck_market_data_providers_priority_nonneg",
        ),
        sa.CheckConstraint(
            "retention_limit_days IS NULL OR retention_limit_days > 0",
            name="ck_market_data_providers_retention_pos",
        ),
    )

    op.create_table(
        "instruments",
        sa.Column("instrument_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_class", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=16), nullable=False),
        sa.Column(
            "is_research_only",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("primary_venue_mic", sa.String(length=4), nullable=False),
        sa.Column("description", sa.String(length=512), nullable=False),
        sa.Column("provenance_provider_id", sa.String(length=128), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["provenance_provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_instruments_provider_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_instruments_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"instrument_class IN {_INSTRUMENT_CLASSES}",
            name="ck_instruments_class",
        ),
    )

    op.create_table(
        "instrument_symbol_mappings",
        sa.Column("mapping_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("venue_mic", sa.String(length=4), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("source_provider_id", sa.String(length=128), nullable=False),
        sa.Column("revision", sa.Integer(), nullable=False, server_default="1"),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_instrument_symbol_mappings_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_instrument_symbol_mappings_provider_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="ck_instrument_symbol_mappings_range",
        ),
        sa.CheckConstraint(
            "revision >= 1",
            name="ck_instrument_symbol_mappings_revision_pos",
        ),
    )
    op.create_index(
        "ix_instrument_symbol_mappings_lookup",
        "instrument_symbol_mappings",
        ["symbol", "venue_mic", "effective_from", "known_at"],
    )

    op.create_table(
        "instrument_calendar_bindings",
        sa.Column("binding_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("trading_calendar_id", sa.String(length=64), nullable=False),
        sa.Column("settlement_calendar_id", sa.String(length=64), nullable=False),
        sa.Column("bank_calendar_id", sa.String(length=64), nullable=False),
        sa.Column("settlement_cycle_days", sa.Integer(), nullable=False),
        sa.Column(
            "default_settlement_cutoff_local", sa.String(length=5), nullable=True
        ),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("effective_from", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_instrument_calendar_bindings_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "settlement_cycle_days >= 0 AND settlement_cycle_days <= 10",
            name="ck_instrument_calendar_bindings_cycle",
        ),
        sa.CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="ck_instrument_calendar_bindings_range",
        ),
    )
    op.create_index(
        "ix_instrument_calendar_bindings_lookup",
        "instrument_calendar_bindings",
        ["instrument_id", "effective_from", "known_at"],
    )

    op.create_table(
        "calendar_snapshots",
        sa.Column("snapshot_id", sa.String(length=128), primary_key=True),
        sa.Column("calendar_id", sa.String(length=64), nullable=False),
        sa.Column("calendar_kind", sa.String(length=32), nullable=False),
        sa.Column("tier", sa.String(length=32), nullable=False),
        sa.Column("tier_id", sa.String(length=128), nullable=False),
        sa.Column("timezone", sa.String(length=64), nullable=False),
        sa.Column("effective_from", sa.Date(), nullable=False),
        sa.Column("effective_until", sa.Date(), nullable=False),
        sa.Column("provenance_source", sa.String(length=256), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("payload", _JSON_TYPE, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint("content_hash", name="uq_calendar_snapshots_content_hash"),
        sa.CheckConstraint(
            f"calendar_kind IN {_CALENDAR_KINDS}",
            name="ck_calendar_snapshots_kind",
        ),
        sa.CheckConstraint(
            f"tier IN {_CALENDAR_TIERS}",
            name="ck_calendar_snapshots_tier",
        ),
        sa.CheckConstraint(
            "effective_until >= effective_from",
            name="ck_calendar_snapshots_range",
        ),
    )
    op.create_index(
        "ix_calendar_snapshots_lookup",
        "calendar_snapshots",
        ["calendar_id", "calendar_kind", "effective_from", "effective_until"],
    )

    op.create_table(
        "market_event_calendar",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("event_kind", sa.String(length=32), nullable=False),
        sa.Column("title", sa.String(length=256), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("local_date", sa.Date(), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=True),
        sa.Column("calendar_id", sa.String(length=64), nullable=True),
        sa.Column("source_provider_id", sa.String(length=128), nullable=False),
        sa.Column("provenance_hash", sa.String(length=64), nullable=False),
        sa.Column("metadata_json", _JSON_TYPE, nullable=False),
        sa.ForeignKeyConstraint(
            ["instrument_id"],
            ["instruments.instrument_id"],
            name="fk_market_event_calendar_instrument_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["source_provider_id"],
            ["market_data_providers.provider_id"],
            name="fk_market_event_calendar_provider_id",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"event_kind IN {_EVENT_KINDS}",
            name="ck_market_event_calendar_kind",
        ),
    )
    op.create_index(
        "ix_market_event_calendar_lookup",
        "market_event_calendar",
        ["local_date", "event_kind"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m07a_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% table is append-only; % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in (
        "instruments",
        "instrument_symbol_mappings",
        "instrument_calendar_bindings",
        "calendar_snapshots",
        "market_event_calendar",
    ):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION prevent_m07a_mutation();
            """
        )


def downgrade() -> None:
    for table in (
        "market_event_calendar",
        "calendar_snapshots",
        "instrument_calendar_bindings",
        "instrument_symbol_mappings",
        "instruments",
    ):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
    op.execute("DROP FUNCTION IF EXISTS prevent_m07a_mutation()")
    op.drop_index("ix_market_event_calendar_lookup", table_name="market_event_calendar")
    op.drop_table("market_event_calendar")
    op.drop_index("ix_calendar_snapshots_lookup", table_name="calendar_snapshots")
    op.drop_table("calendar_snapshots")
    op.drop_index(
        "ix_instrument_calendar_bindings_lookup",
        table_name="instrument_calendar_bindings",
    )
    op.drop_table("instrument_calendar_bindings")
    op.drop_index(
        "ix_instrument_symbol_mappings_lookup",
        table_name="instrument_symbol_mappings",
    )
    op.drop_table("instrument_symbol_mappings")
    op.drop_table("instruments")
    op.drop_table("market_data_providers")
