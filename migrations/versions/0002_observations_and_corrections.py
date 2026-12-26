"""Versioned bitemporal observations, corrections, projections, and snapshots (M02b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002"
down_revision = "0001"


def upgrade() -> None:
    op.create_table(
        "data_manifests",
        sa.Column("manifest_hash", sa.String(length=64), primary_key=True),
        sa.Column("release_version", sa.String(length=64), nullable=False),
        sa.Column("dependency_lock_hash", sa.String(length=64), nullable=False),
        sa.Column("data_source_version", sa.String(length=128), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
    )

    op.create_table(
        "observations",
        sa.Column("observation_id", sa.String(length=128), primary_key=True),
        sa.Column("event_id", sa.String(length=128), nullable=False),
        sa.Column("provider", sa.String(length=64), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("external_event_id", sa.String(length=128), nullable=False),
        sa.Column("source_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("event_class", sa.String(length=32), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("local_trade_date", sa.Date(), nullable=True),
        sa.Column("corrects_observation_id", sa.String(length=128), nullable=True),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.UniqueConstraint("event_id", name="uq_observations_event_id"),
        sa.UniqueConstraint(
            "provider",
            "account_id",
            "external_event_id",
            name="uq_observations_source_event",
        ),
        sa.ForeignKeyConstraint(
            ["corrects_observation_id"],
            ["observations.observation_id"],
            name="fk_observations_corrects_observation_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_observations_manifest_hash",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "event_class IN ('market_observation', 'income', 'internal_transfer', "
            "'external_flow', 'adjustment')",
            name="ck_observations_event_class",
        ),
        sa.CheckConstraint(
            "corrects_observation_id IS NULL "
            "OR corrects_observation_id <> observation_id",
            name="ck_observations_no_self_correction",
        ),
    )
    op.create_index(
        "ix_observations_effective_known",
        "observations",
        ["effective_at", "known_at"],
    )
    op.create_index(
        "uq_observations_single_correction",
        "observations",
        ["corrects_observation_id"],
        unique=True,
        postgresql_where=sa.text("corrects_observation_id IS NOT NULL"),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_observation_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'observations table is append-only; % is forbidden', TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_observations_immutable
        BEFORE UPDATE OR DELETE ON observations
        FOR EACH ROW EXECUTE FUNCTION prevent_observation_mutation();
        """
    )

    op.create_table(
        "observation_projections",
        sa.Column("projection_name", sa.String(length=64), primary_key=True),
        sa.Column("root_observation_id", sa.String(length=128), primary_key=True),
        sa.Column("effective_observation_id", sa.String(length=128), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_class", sa.String(length=32), nullable=False),
        sa.Column("source_fingerprint", sa.String(length=64), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.ForeignKeyConstraint(
            ["root_observation_id"],
            ["observations.observation_id"],
            name="fk_observation_projections_root_observation_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["effective_observation_id"],
            ["observations.observation_id"],
            name="fk_observation_projections_effective_observation_id",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_observation_projections_manifest_hash",
            ondelete="RESTRICT",
        ),
    )
    op.create_index(
        "ix_observation_projections_effective_known",
        "observation_projections",
        ["projection_name", "effective_at", "known_at"],
    )

    op.create_table(
        "observation_snapshots",
        sa.Column("snapshot_id", sa.String(length=128), primary_key=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("as_of_known_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("effective_start", sa.DateTime(timezone=True), nullable=True),
        sa.Column("effective_end", sa.DateTime(timezone=True), nullable=True),
        sa.Column("manifest_hash", sa.String(length=64), nullable=False),
        sa.Column("observation_ids", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "content_hash", name="uq_observation_snapshots_content_hash"
        ),
        sa.ForeignKeyConstraint(
            ["manifest_hash"],
            ["data_manifests.manifest_hash"],
            name="fk_observation_snapshots_manifest_hash",
            ondelete="RESTRICT",
        ),
    )


def downgrade() -> None:
    op.drop_table("observation_snapshots")
    op.drop_index(
        "ix_observation_projections_effective_known",
        table_name="observation_projections",
    )
    op.drop_table("observation_projections")
    op.execute("DROP TRIGGER IF EXISTS trg_observations_immutable ON observations")
    op.execute("DROP FUNCTION IF EXISTS prevent_observation_mutation()")
    op.drop_index("uq_observations_single_correction", table_name="observations")
    op.drop_index("ix_observations_effective_known", table_name="observations")
    op.drop_table("observations")
    op.drop_table("data_manifests")
