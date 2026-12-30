"""Append-only plan approvals, revocations, and authorization evaluations (M10a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0025"
down_revision = "0024"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "plan_approvals",
        sa.Column("approval_id", sa.String(length=128), primary_key=True),
        sa.Column("plan_hash", sa.String(length=128), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("policy_hash", sa.String(length=128), nullable=False),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("approved_by", sa.String(length=128), nullable=False),
        sa.Column("approval_kind", sa.String(length=32), nullable=False),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_plan_approvals_environment",
        ),
        sa.CheckConstraint(
            "approval_kind IN ('manual_plan', 'paper_auto', 'live_explicit', 'research_promotion')",
            name="ck_plan_approvals_kind",
        ),
        sa.CheckConstraint(
            "expires_at > approved_at",
            name="ck_plan_approvals_expiry_after_approved",
        ),
    )
    op.create_index("ix_plan_approvals_plan_hash", "plan_approvals", ["plan_hash"])
    op.create_index("ix_plan_approvals_account_id", "plan_approvals", ["account_id"])
    op.create_index("ix_plan_approvals_environment", "plan_approvals", ["environment"])

    op.create_table(
        "plan_approval_revocations",
        sa.Column("revocation_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "approval_id",
            sa.String(length=128),
            sa.ForeignKey("plan_approvals.approval_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("revoked_by", sa.String(length=128), nullable=False),
        sa.Column("reason", sa.String(length=512), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "approval_id",
            name="uq_plan_approval_revocations_approval_id",
        ),
    )
    op.create_index(
        "ix_plan_approval_revocations_approval_id",
        "plan_approval_revocations",
        ["approval_id"],
    )

    op.create_table(
        "plan_authorization_evaluations",
        sa.Column("authorization_id", sa.String(length=128), primary_key=True),
        sa.Column("consolidation_id", sa.String(length=128), nullable=False),
        sa.Column("plan_hash", sa.String(length=128), nullable=False),
        sa.Column("approval_id", sa.String(length=128), nullable=True),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column("policy_hash", sa.String(length=128), nullable=False),
        sa.Column("environment", sa.String(length=32), nullable=False),
        sa.Column("account_id", sa.String(length=128), nullable=False),
        sa.Column("authorized", sa.Boolean(), nullable=False),
        sa.Column("refusal_codes", _JSONB, nullable=False),
        sa.Column("request_payload", _JSONB, nullable=False),
        sa.Column("verdict_payload", _JSONB, nullable=False),
        sa.Column("export_manifest", _JSONB, nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_plan_auth_eval_environment",
        ),
    )
    op.create_index(
        "ix_plan_auth_eval_plan_hash",
        "plan_authorization_evaluations",
        ["plan_hash"],
    )
    op.create_index(
        "ix_plan_auth_eval_consolidation_id",
        "plan_authorization_evaluations",
        ["consolidation_id"],
    )
    op.create_index(
        "ix_plan_auth_eval_account_id",
        "plan_authorization_evaluations",
        ["account_id"],
    )
    op.create_index(
        "ix_plan_auth_eval_environment",
        "plan_authorization_evaluations",
        ["environment"],
    )

    if op.get_bind().dialect.name == "postgresql":
        for table in (
            "plan_approvals",
            "plan_approval_revocations",
            "plan_authorization_evaluations",
        ):
            op.execute(
                f"""
                CREATE OR REPLACE FUNCTION prevent_{table}_mutation() RETURNS trigger AS $$
                BEGIN
                    RAISE EXCEPTION 'append-only {table} table forbids %', TG_OP;
                END;
                $$ LANGUAGE plpgsql;
                """
            )
            op.execute(
                f"""
                CREATE TRIGGER trg_{table}_immutable
                BEFORE UPDATE OR DELETE ON {table}
                FOR EACH ROW EXECUTE FUNCTION prevent_{table}_mutation();
                """
            )


def downgrade() -> None:
    if op.get_bind().dialect.name == "postgresql":
        for table in (
            "plan_authorization_evaluations",
            "plan_approval_revocations",
            "plan_approvals",
        ):
            op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table};")
            op.execute(f"DROP FUNCTION IF EXISTS prevent_{table}_mutation();")

    op.drop_index(
        "ix_plan_auth_eval_environment", table_name="plan_authorization_evaluations"
    )
    op.drop_index(
        "ix_plan_auth_eval_account_id", table_name="plan_authorization_evaluations"
    )
    op.drop_index(
        "ix_plan_auth_eval_consolidation_id",
        table_name="plan_authorization_evaluations",
    )
    op.drop_index(
        "ix_plan_auth_eval_plan_hash", table_name="plan_authorization_evaluations"
    )
    op.drop_table("plan_authorization_evaluations")

    op.drop_index(
        "ix_plan_approval_revocations_approval_id",
        table_name="plan_approval_revocations",
    )
    op.drop_table("plan_approval_revocations")

    op.drop_index("ix_plan_approvals_environment", table_name="plan_approvals")
    op.drop_index("ix_plan_approvals_account_id", table_name="plan_approvals")
    op.drop_index("ix_plan_approvals_plan_hash", table_name="plan_approvals")
    op.drop_table("plan_approvals")
