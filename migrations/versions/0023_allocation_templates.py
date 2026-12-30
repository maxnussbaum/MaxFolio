"""Append-only versioned allocation tree templates table (M09a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0023"
down_revision = "0022"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")
_FORMATS = "('toml', 'json', 'yaml')"


def upgrade() -> None:
    op.create_table(
        "allocation_templates",
        sa.Column("id", sa.String(length=128), primary_key=True),
        sa.Column("template_id", sa.String(length=128), nullable=False),
        sa.Column("version", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=256), nullable=False),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("raw_source", sa.Text(), nullable=False),
        sa.Column("compiled_json", _JSONB, nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("cloned_from_template_id", sa.String(length=128), nullable=True),
        sa.Column("cloned_from_version", sa.String(length=64), nullable=True),
        sa.Column("cloned_from_hash", sa.String(length=64), nullable=True),
        sa.Column(
            "is_synthetic_template",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("provenance_source", sa.String(length=256), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"format IN {_FORMATS}",
            name="ck_allocation_templates_format",
        ),
        sa.UniqueConstraint(
            "template_id",
            "version",
            name="uq_allocation_templates_template_version",
        ),
    )
    op.create_index(
        "ix_allocation_templates_template_id",
        "allocation_templates",
        ["template_id"],
    )
    op.create_index(
        "ix_allocation_templates_content_hash",
        "allocation_templates",
        ["content_hash"],
    )
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            """
            CREATE OR REPLACE FUNCTION prevent_allocation_templates_mutation() RETURNS trigger AS $$
            BEGIN
                RAISE EXCEPTION 'append-only allocation_templates table forbids %', TG_OP;
            END;
            $$ LANGUAGE plpgsql;
            """
        )
        op.execute(
            """
            CREATE TRIGGER trg_allocation_templates_immutable
            BEFORE UPDATE OR DELETE ON allocation_templates
            FOR EACH ROW EXECUTE FUNCTION prevent_allocation_templates_mutation();
            """
        )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        op.execute(
            "DROP TRIGGER IF EXISTS trg_allocation_templates_immutable ON allocation_templates;"
        )
        op.execute("DROP FUNCTION IF EXISTS prevent_allocation_templates_mutation();")
    op.drop_index(
        "ix_allocation_templates_content_hash",
        table_name="allocation_templates",
    )
    op.drop_index(
        "ix_allocation_templates_template_id",
        table_name="allocation_templates",
    )
    op.drop_table("allocation_templates")
