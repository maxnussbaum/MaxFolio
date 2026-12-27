"""Append-only double-entry accounting ledger and cash balance projection (M03a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0007"
down_revision = "0006"

_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_ACCOUNT_TYPES = "('asset', 'liability', 'equity', 'income', 'expense', 'clearing')"
_ENTRY_SIDES = "('debit', 'credit')"


def upgrade() -> None:
    op.create_table(
        "ledger_accounts",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), primary_key=True),
        sa.Column("account_type", sa.String(length=32), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("code", sa.String(length=64), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_ledger_accounts_environment"
        ),
        sa.CheckConstraint(
            f"account_type IN {_ACCOUNT_TYPES}", name="ck_ledger_accounts_account_type"
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_ledger_accounts_currency_len"
        ),
    )

    op.create_table(
        "journal_entries",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("entry_id", sa.String(length=128), primary_key=True),
        sa.Column("idempotency_key", sa.String(length=128), nullable=False),
        sa.Column("external_event_id", sa.String(length=128), nullable=True),
        sa.Column("effective_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("reverses_entry_id", sa.String(length=128), nullable=True),
        sa.Column("description", sa.String(length=512), nullable=False),
        sa.Column("content_hash", sa.String(length=64), nullable=False),
        sa.Column("entry_json", postgresql.JSONB(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.UniqueConstraint(
            "environment", "idempotency_key", name="uq_journal_entries_idempotency"
        ),
        sa.ForeignKeyConstraint(
            ["environment", "reverses_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_journal_entries_reverses_entry",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_journal_entries_environment"
        ),
        sa.CheckConstraint(
            "reverses_entry_id IS NULL OR reverses_entry_id <> entry_id",
            name="ck_journal_entries_no_self_reversal",
        ),
        sa.CheckConstraint(
            "length(content_hash) = 64", name="ck_journal_entries_hash_len"
        ),
    )
    op.create_index(
        "uq_journal_entries_single_reversal",
        "journal_entries",
        ["environment", "reverses_entry_id"],
        unique=True,
        postgresql_where=sa.text("reverses_entry_id IS NOT NULL"),
    )
    op.create_index(
        "ix_journal_entries_effective_recorded",
        "journal_entries",
        ["environment", "effective_at", "recorded_at"],
    )

    op.create_table(
        "journal_lines",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("entry_id", sa.String(length=128), primary_key=True),
        sa.Column("line_index", sa.Integer(), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=False),
        sa.Column("side", sa.String(length=8), nullable=False),
        sa.Column("currency", sa.String(length=3), nullable=False),
        sa.Column("amount_str", sa.String(length=64), nullable=False),
        sa.Column("scale", sa.Integer(), nullable=False),
        sa.Column("memo", sa.String(length=256), nullable=True),
        sa.ForeignKeyConstraint(
            ["environment", "entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_journal_lines_entry",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["environment", "ledger_account_id"],
            ["ledger_accounts.environment", "ledger_accounts.ledger_account_id"],
            name="fk_journal_lines_account",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(f"side IN {_ENTRY_SIDES}", name="ck_journal_lines_side"),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_journal_lines_currency_len"
        ),
        sa.CheckConstraint("scale >= 0 AND scale <= 12", name="ck_journal_lines_scale"),
        sa.CheckConstraint("line_index >= 0", name="ck_journal_lines_index_nonneg"),
    )
    op.create_index(
        "ix_journal_lines_account_currency",
        "journal_lines",
        ["environment", "ledger_account_id", "currency"],
    )

    op.create_table(
        "journal_quantities",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("entry_id", sa.String(length=128), primary_key=True),
        sa.Column("movement_index", sa.Integer(), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), nullable=False),
        sa.Column("instrument_id", sa.String(length=128), nullable=False),
        sa.Column("quantity_str", sa.String(length=64), nullable=False),
        sa.Column("scale", sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(
            ["environment", "entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_journal_quantities_entry",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["environment", "ledger_account_id"],
            ["ledger_accounts.environment", "ledger_accounts.ledger_account_id"],
            name="fk_journal_quantities_account",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "scale >= 0 AND scale <= 12", name="ck_journal_quantities_scale"
        ),
        sa.CheckConstraint(
            "movement_index >= 0", name="ck_journal_quantities_index_nonneg"
        ),
    )
    op.create_index(
        "ix_journal_quantities_account",
        "journal_quantities",
        ["environment", "ledger_account_id"],
    )

    op.create_table(
        "cash_balances",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("ledger_account_id", sa.String(length=128), primary_key=True),
        sa.Column("currency", sa.String(length=3), primary_key=True),
        sa.Column("debit_total_str", sa.String(length=64), nullable=False),
        sa.Column("credit_total_str", sa.String(length=64), nullable=False),
        sa.Column("net_balance_str", sa.String(length=64), nullable=False),
        sa.Column("scale", sa.Integer(), nullable=False),
        sa.Column("last_entry_id", sa.String(length=128), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["environment", "ledger_account_id"],
            ["ledger_accounts.environment", "ledger_accounts.ledger_account_id"],
            name="fk_cash_balances_account",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["environment", "last_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_cash_balances_last_entry",
            ondelete="RESTRICT",
        ),
        sa.CheckConstraint(
            "length(currency) = 3", name="ck_cash_balances_currency_len"
        ),
        sa.CheckConstraint("scale >= 0 AND scale <= 12", name="ck_cash_balances_scale"),
    )
    op.create_index(
        "ix_cash_balances_last_entry",
        "cash_balances",
        ["environment", "last_entry_id"],
    )

    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m03a_mutation()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION '% table is append-only; % is forbidden', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    for table in ("journal_entries", "journal_lines", "journal_quantities"):
        op.execute(
            f"""
            CREATE TRIGGER trg_{table}_immutable
            BEFORE UPDATE OR DELETE ON {table}
            FOR EACH ROW EXECUTE FUNCTION prevent_m03a_mutation();
            """
        )


def downgrade() -> None:
    for table in ("journal_quantities", "journal_lines", "journal_entries"):
        op.execute(f"DROP TRIGGER IF EXISTS trg_{table}_immutable ON {table}")
    op.execute("DROP FUNCTION IF EXISTS prevent_m03a_mutation()")
    op.drop_index("ix_cash_balances_last_entry", table_name="cash_balances")
    op.drop_table("cash_balances")
    op.drop_index("ix_journal_quantities_account", table_name="journal_quantities")
    op.drop_table("journal_quantities")
    op.drop_index("ix_journal_lines_account_currency", table_name="journal_lines")
    op.drop_table("journal_lines")
    op.drop_index("ix_journal_entries_effective_recorded", table_name="journal_entries")
    op.drop_index("uq_journal_entries_single_reversal", table_name="journal_entries")
    op.drop_table("journal_entries")
    op.drop_table("ledger_accounts")
