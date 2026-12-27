"""Append-only position events and rebuildable position, lot, and residual cash projections (M03b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0008"
down_revision = "0007"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_EVENT_KINDS = (
    "('buy_fill', 'sell_fill', 'split', 'distribution', "
    "'transfer_out', 'transfer_in', 'set_lot_hold')"
)
_LOT_STATUSES = "('open', 'closed')"
_HOLD_FLAGS = "('none', 'unknown_basis', 'discrepancy_hold')"


def upgrade() -> None:
    op.create_table(
        "position_events",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("sequence_no", sa.BigInteger(), nullable=False),
        sa.Column("event_kind", sa.String(length=32), nullable=False),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("settlement_at", sa.DateTime(timezone=True), nullable=True),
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
            "environment", "idempotency_key", name="uq_position_events_idempotency"
        ),
        sa.ForeignKeyConstraint(
            ["environment", "linked_journal_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_position_events_journal_entry",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_position_events_environment"
        ),
        sa.CheckConstraint(
            f"event_kind IN {_EVENT_KINDS}", name="ck_position_events_kind"
        ),
        sa.CheckConstraint("sequence_no >= 0", name="ck_position_events_seq_nonneg"),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_position_events_currency_len"
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_position_events_hash_len"
        ),
    )
    op.create_index(
        "ix_position_events_replay_order",
        "position_events",
        ["environment", "effective_at", "recorded_at", "sequence_no", "event_id"],
    )

    op.create_table(
        "position_projections",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), primary_key=True),
        sa.Column("instrument_id", sa.String(length=128), primary_key=True),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("quantity_str", sa.String(length=64), nullable=False),
        sa.Column("quantity_scale", sa.Integer(), nullable=False),
        sa.Column("cost_basis_str", sa.String(length=64), nullable=False),
        sa.Column("money_scale", sa.Integer(), nullable=False),
        sa.Column("has_unknown_basis", sa.Boolean(), nullable=False),
        sa.Column("has_discrepancy_hold", sa.Boolean(), nullable=False),
        sa.Column("open_lot_count", sa.BigInteger(), nullable=False),
        sa.Column("closed_lot_count", sa.BigInteger(), nullable=False),
        sa.Column("replay_hash", sa.String(length=64), nullable=False),
        sa.Column("policy_version", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_position_projections_env"
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_position_projections_currency_len"
        ),
        sa.CheckConstraint(
            "quantity_scale >= 0 AND quantity_scale <= 12",
            name="ck_position_projections_qty_scale",
        ),
        sa.CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_position_projections_money_scale",
        ),
        sa.CheckConstraint(
            "length(replay_hash) = 64", name="ck_position_projections_hash_len"
        ),
    )

    op.create_table(
        "tax_lots",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("lot_id", sa.String(length=128), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("source_event_id", sa.String(length=128), nullable=False),
        sa.Column("acquired_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("quantity_open_str", sa.String(length=64), nullable=False),
        sa.Column("quantity_closed_str", sa.String(length=64), nullable=False),
        sa.Column("quantity_scale", sa.Integer(), nullable=False),
        sa.Column("cost_basis_remaining_str", sa.String(length=64), nullable=False),
        sa.Column("cost_basis_closed_str", sa.String(length=64), nullable=False),
        sa.Column("money_scale", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("hold_flag", sa.String(length=32), nullable=False),
        sa.Column("transferred_from_lot_id", sa.String(length=128), nullable=True),
        sa.Column("adjustment_chain_json", postgresql.JSONB(), nullable=False),
        sa.Column("replay_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(f"environment IN {_ENVIRONMENTS}", name="ck_tax_lots_env"),
        sa.CheckConstraint(f"status IN {_LOT_STATUSES}", name="ck_tax_lots_status"),
        sa.CheckConstraint(f"hold_flag IN {_HOLD_FLAGS}", name="ck_tax_lots_hold_flag"),
        sa.CheckConstraint("length(currency) = 3", name="ck_tax_lots_currency_len"),
        sa.CheckConstraint(
            "quantity_scale >= 0 AND quantity_scale <= 12",
            name="ck_tax_lots_qty_scale",
        ),
        sa.CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_tax_lots_money_scale",
        ),
        sa.CheckConstraint("length(replay_hash) = 64", name="ck_tax_lots_hash_len"),
    )
    op.create_index(
        "ix_tax_lots_account_instrument_status",
        "tax_lots",
        ["environment", "ledger_account_id", "instrument_id", "status"],
    )

    op.create_table(
        "residual_cash_balances",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), primary_key=True),
        sa.Column("currency", sa.String(length=3), primary_key=True),
        sa.Column("balance_str", sa.String(length=64), nullable=False),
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
            f"environment IN {_ENVIRONMENTS}", name="ck_residual_cash_env"
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_residual_cash_currency_len"
        ),
        sa.CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_residual_cash_money_scale",
        ),
        sa.CheckConstraint(
            "length(replay_hash) = 64", name="ck_residual_cash_hash_len"
        ),
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m03b_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% table is append-only; % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_position_events_immutable
        BEFORE UPDATE OR DELETE ON position_events
        FOR EACH ROW EXECUTE FUNCTION prevent_m03b_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_position_events_immutable ON position_events"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_m03b_mutation()")
    op.drop_table("residual_cash_balances")
    op.drop_index("ix_tax_lots_account_instrument_status", table_name="tax_lots")
    op.drop_table("tax_lots")
    op.drop_table("position_projections")
    op.drop_index("ix_position_events_replay_order", table_name="position_events")
    op.drop_table("position_events")
