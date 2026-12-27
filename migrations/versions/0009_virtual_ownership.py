"""Append-only virtual ownership events and rebuildable sleeve projections (M03c)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0009"
down_revision = "0008"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_EVENT_KINDS = (
    "('external_cash_flow', 'capital_transfer', 'position_transfer', "
    "'netted_fill_allocation', 'fee_allocation', 'distribution_attribution', "
    "'interest_margin_attribution', 'corporate_action_attribution', "
    "'reserve_funds', 'release_reservation')"
)
_RESIDUAL_MODES = "('largest_remainder', 'last_sleeve', 'residual_bucket')"


def upgrade() -> None:
    op.create_table(
        "virtual_ownership_events",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("sequence_no", sa.BigInteger(), nullable=False),
        sa.Column("event_kind", sa.String(length=40), nullable=False),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("linked_journal_entry_id", sa.String(length=128), nullable=True),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("event_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "environment",
            "idempotency_key",
            name="uq_virtual_ownership_events_idempotency",
        ),
        sa.ForeignKeyConstraint(
            ["environment", "linked_journal_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_virtual_ownership_events_journal_entry",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}",
            name="ck_virtual_ownership_events_env",
        ),
        sa.CheckConstraint(
            f"event_kind IN {_EVENT_KINDS}",
            name="ck_virtual_ownership_events_kind",
        ),
        sa.CheckConstraint(
            "sequence_no >= 0", name="ck_virtual_ownership_events_seq_nonneg"
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_virtual_ownership_events_currency_len"
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_virtual_ownership_events_hash_len"
        ),
    )
    op.create_index(
        "ix_virtual_ownership_events_replay_order",
        "virtual_ownership_events",
        ["environment", "effective_at", "recorded_at", "sequence_no", "event_id"],
    )

    op.create_table(
        "virtual_sleeve_cash",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), primary_key=True),
        sa.Column("sleeve_id", sa.String(length=128), primary_key=True),
        sa.Column("currency", sa.String(length=3), primary_key=True),
        sa.Column("balance_str", sa.String(length=64), nullable=False),
        sa.Column("reserved_str", sa.String(length=64), nullable=False),
        sa.Column("borrowed_str", sa.String(length=64), nullable=False),
        sa.Column("money_scale", sa.Integer(), nullable=False),
        sa.Column("residual_mode", sa.String(length=32), nullable=False),
        sa.Column("replay_hash", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_virtual_sleeve_cash_env"
        ),
        sa.CheckConstraint(
            f"residual_mode IN {_RESIDUAL_MODES}",
            name="ck_virtual_sleeve_cash_residual_mode",
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_virtual_sleeve_cash_currency_len"
        ),
        sa.CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_sleeve_cash_money_scale",
        ),
        sa.CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_sleeve_cash_hash_len"
        ),
    )

    op.create_table(
        "virtual_sleeve_positions",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), primary_key=True),
        sa.Column("sleeve_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), primary_key=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("quantity_str", sa.String(length=64), nullable=False),
        sa.Column("quantity_scale", sa.Integer(), nullable=False),
        sa.Column("cost_basis_str", sa.String(length=64), nullable=False),
        sa.Column("money_scale", sa.Integer(), nullable=False),
        sa.Column("replay_hash", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_virtual_sleeve_positions_env"
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_virtual_sleeve_positions_currency_len"
        ),
        sa.CheckConstraint(
            "quantity_scale >= 0 AND quantity_scale <= 12",
            name="ck_virtual_sleeve_positions_qty_scale",
        ),
        sa.CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_sleeve_positions_money_scale",
        ),
        sa.CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_sleeve_positions_hash_len"
        ),
    )

    op.create_table(
        "virtual_reservations",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("reservation_id", sa.String(length=128), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=False),
        sa.Column("sleeve_id", sa.String(length=128), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("amount_str", sa.String(length=64), nullable=False),
        sa.Column("money_scale", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column("replay_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_virtual_reservations_env"
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_virtual_reservations_currency_len"
        ),
        sa.CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_reservations_money_scale",
        ),
        sa.CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_reservations_hash_len"
        ),
    )
    op.create_index(
        "ix_virtual_reservations_acct_sleeve_active",
        "virtual_reservations",
        ["environment", "ledger_account_id", "sleeve_id", "is_active"],
    )

    op.create_table(
        "virtual_rounding_residuals",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), primary_key=True),
        sa.Column("currency", sa.String(length=3), primary_key=True),
        sa.Column("amount_str", sa.String(length=64), nullable=False),
        sa.Column("money_scale", sa.Integer(), nullable=False),
        sa.Column("replay_hash", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_virtual_rounding_residuals_env"
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_virtual_rounding_residuals_currency_len"
        ),
        sa.CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_rounding_residuals_money_scale",
        ),
        sa.CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_rounding_residuals_hash_len"
        ),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m03c_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% table is append-only; % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_virtual_ownership_events_immutable
        BEFORE UPDATE OR DELETE ON virtual_ownership_events
        FOR EACH ROW EXECUTE FUNCTION prevent_m03c_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_virtual_ownership_events_immutable "
        "ON virtual_ownership_events"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_m03c_mutation()")
    op.drop_table("virtual_rounding_residuals")
    op.drop_index(
        "ix_virtual_reservations_acct_sleeve_active",
        table_name="virtual_reservations",
    )
    op.drop_table("virtual_reservations")
    op.drop_table("virtual_sleeve_positions")
    op.drop_table("virtual_sleeve_cash")
    op.drop_index(
        "ix_virtual_ownership_events_replay_order",
        table_name="virtual_ownership_events",
    )
    op.drop_table("virtual_ownership_events")
