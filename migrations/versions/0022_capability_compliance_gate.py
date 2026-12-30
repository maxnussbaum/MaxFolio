"""Capability & compliance gate audit table and decision reproducibility columns (M28a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0022"
down_revision = "0021"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")
_MODES = (
    "('disabled', 'backtest', 'replay', 'research', 'local_simulation', "
    "'broker_paper', 'live_shadow', 'recommendation_only', 'approval_live', 'automated_live')"
)


def upgrade() -> None:
    op.create_table(
        "capability_gate_evaluations",
        sa.Column("evaluation_id", sa.String(length=128), primary_key=True),
        sa.Column("decision_id", sa.String(length=128), nullable=True),
        sa.Column("execution_mode", sa.String(length=32), nullable=False),
        sa.Column("manifest_version", sa.String(length=64), nullable=False),
        sa.Column("compliance_policy_version", sa.String(length=64), nullable=True),
        sa.Column("compliance_policy_hash", sa.String(length=64), nullable=True),
        sa.Column("allowed", sa.Boolean(), nullable=False),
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
        sa.Column("evaluated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"execution_mode IN {_MODES}",
            name="ck_capability_gate_eval_execution_mode",
        ),
    )
    op.create_index(
        "ix_capability_gate_evaluations_decision_id",
        "capability_gate_evaluations",
        ["decision_id"],
    )
    op.create_index(
        "ix_capability_gate_evaluations_evaluated_at",
        "capability_gate_evaluations",
        ["evaluated_at"],
    )

    op.add_column(
        "decision_envelopes",
        sa.Column("capability_manifest_version", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "decision_envelopes",
        sa.Column("compliance_policy_version", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "decision_envelopes",
        sa.Column("compliance_policy_hash", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "decision_envelopes",
        sa.Column("gate_refusal_codes_json", _JSONB, nullable=True),
    )


def downgrade() -> None:
    op.drop_column("decision_envelopes", "gate_refusal_codes_json")
    op.drop_column("decision_envelopes", "compliance_policy_hash")
    op.drop_column("decision_envelopes", "compliance_policy_version")
    op.drop_column("decision_envelopes", "capability_manifest_version")
    op.drop_index(
        "ix_capability_gate_evaluations_evaluated_at",
        table_name="capability_gate_evaluations",
    )
    op.drop_index(
        "ix_capability_gate_evaluations_decision_id",
        table_name="capability_gate_evaluations",
    )
    op.drop_table("capability_gate_evaluations")
