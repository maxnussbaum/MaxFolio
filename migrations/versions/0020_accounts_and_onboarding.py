"""Manual and direct account onboarding, groups, household owners, drafts, and imports (M08a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0020"
down_revision = "0019"

_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")
_VISIBILITIES = "('visible', 'masked', 'hidden')"
_PERMISSIONS = "('read_only', 'observation_only', 'paper_simulation')"
_ENVIRONMENTS = "('research', 'simulated', 'shadow', 'live')"
_COMPLETENESS = "('complete', 'partial', 'missing_gap', 'unverified')"
_DRAFT_STATUSES = "('in_progress', 'completed', 'discarded')"
_TX_KINDS = "('buy', 'sell', 'dividend', 'deposit', 'withdrawal', 'fee', 'adjustment')"
_IMPORT_FORMATS = "('csv', 'xlsx', 'json', 'ofx')"
_IMPORT_STATUSES = "('previewed', 'committed', 'discarded')"


def upgrade() -> None:
    op.create_table(
        "household_owners",
        sa.Column("owner_id", sa.String(length=128), primary_key=True),
        sa.Column("display_label", sa.String(length=128), nullable=False),
        sa.Column("relationship", sa.String(length=64), nullable=False),
        sa.Column("visibility", sa.String(length=16), nullable=False),
        sa.Column(
            "is_primary", sa.Boolean(), nullable=False, server_default=sa.false()
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"visibility IN {_VISIBILITIES}", name="ck_household_owners_visibility"
        ),
    )

    op.create_table(
        "account_groups",
        sa.Column("group_id", sa.String(length=128), primary_key=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column(
            "read_only_constraint",
            sa.Boolean(),
            nullable=False,
            server_default=sa.true(),
        ),
        sa.Column("default_environment", sa.String(length=16), nullable=False),
        sa.Column(
            "description", sa.String(length=512), nullable=False, server_default=""
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"default_environment IN {_ENVIRONMENTS}",
            name="ck_account_groups_environment",
        ),
    )

    op.create_table(
        "accounts",
        sa.Column("account_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "owner_id",
            sa.String(length=128),
            sa.ForeignKey("household_owners.owner_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column(
            "group_id",
            sa.String(length=128),
            sa.ForeignKey("account_groups.group_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("provider_id", sa.String(length=64), nullable=False),
        sa.Column("label", sa.String(length=128), nullable=False),
        sa.Column("tax_type_id", sa.String(length=64), nullable=False),
        sa.Column("permission_level", sa.String(length=32), nullable=False),
        sa.Column("read_only", sa.Boolean(), nullable=False, server_default=sa.true()),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("base_currency", sa.String(length=8), nullable=False),
        sa.Column(
            "history_completeness",
            sa.String(length=24),
            nullable=False,
            server_default="unverified",
        ),
        sa.Column("last_synced_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"permission_level IN {_PERMISSIONS}",
            name="ck_accounts_permission_level",
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVIRONMENTS}", name="ck_accounts_environment"
        ),
        sa.CheckConstraint(
            f"history_completeness IN {_COMPLETENESS}",
            name="ck_accounts_history_completeness",
        ),
        sa.CheckConstraint(
            "(permission_level = 'read_only' AND read_only = true) "
            "OR (permission_level = 'observation_only' AND read_only = true) "
            "OR (permission_level = 'paper_simulation')",
            name="ck_accounts_readonly_invariant",
        ),
    )

    op.create_table(
        "onboarding_drafts",
        sa.Column("draft_id", sa.String(length=128), primary_key=True),
        sa.Column("schema_id", sa.String(length=64), nullable=False),
        sa.Column("schema_version", sa.String(length=32), nullable=False),
        sa.Column("schema_content_hash", sa.String(length=64), nullable=False),
        sa.Column("current_step_id", sa.String(length=64), nullable=False),
        sa.Column("completed_step_ids_json", _JSONB, nullable=False),
        sa.Column("draft_values_json", _JSONB, nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"status IN {_DRAFT_STATUSES}", name="ck_onboarding_drafts_status"
        ),
    )

    op.create_table(
        "account_import_batches",
        sa.Column("import_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "account_id",
            sa.String(length=128),
            sa.ForeignKey("accounts.account_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("format", sa.String(length=16), nullable=False),
        sa.Column("filename", sa.String(length=256), nullable=False),
        sa.Column("file_sha256", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=24), nullable=False),
        sa.Column("total_rows", sa.Integer(), nullable=False),
        sa.Column("new_rows", sa.Integer(), nullable=False),
        sa.Column("duplicate_in_batch_rows", sa.Integer(), nullable=False),
        sa.Column("duplicate_existing_rows", sa.Integer(), nullable=False),
        sa.Column("invalid_rows", sa.Integer(), nullable=False),
        sa.Column("preview_json", _JSONB, nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("committed_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"format IN {_IMPORT_FORMATS}", name="ck_account_import_batches_format"
        ),
        sa.CheckConstraint(
            f"status IN {_IMPORT_STATUSES}", name="ck_account_import_batches_status"
        ),
    )

    op.create_table(
        "account_positions",
        sa.Column("position_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "account_id",
            sa.String(length=128),
            sa.ForeignKey("accounts.account_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("symbol", sa.String(length=32), nullable=False),
        sa.Column("quantity", sa.String(length=64), nullable=False),
        sa.Column("cost_basis", sa.String(length=64), nullable=True),
        sa.Column("market_value", sa.String(length=64), nullable=True),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("as_of_date", sa.String(length=32), nullable=False),
        sa.Column(
            "source_import_id",
            sa.String(length=128),
            sa.ForeignKey("account_import_batches.import_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column("freshness_status", sa.String(length=24), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "account_id", "symbol", name="uq_account_positions_acct_sym"
        ),
    )

    op.create_table(
        "account_transactions",
        sa.Column("transaction_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "account_id",
            sa.String(length=128),
            sa.ForeignKey("accounts.account_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("fingerprint", sa.String(length=64), nullable=False),
        sa.Column("tx_kind", sa.String(length=24), nullable=False),
        sa.Column("symbol", sa.String(length=32), nullable=True),
        sa.Column("quantity", sa.String(length=64), nullable=False),
        sa.Column("price", sa.String(length=64), nullable=True),
        sa.Column("amount", sa.String(length=64), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("trade_date", sa.String(length=32), nullable=False),
        sa.Column("external_tx_id", sa.String(length=128), nullable=True),
        sa.Column(
            "source_import_id",
            sa.String(length=128),
            sa.ForeignKey("account_import_batches.import_id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "completeness_flag",
            sa.String(length=24),
            nullable=False,
            server_default="unverified",
        ),
        sa.Column("recorded_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint(
            "account_id", "fingerprint", name="uq_account_transactions_acct_fp"
        ),
        sa.CheckConstraint(
            f"tx_kind IN {_TX_KINDS}", name="ck_account_transactions_kind"
        ),
        sa.CheckConstraint(
            f"completeness_flag IN {_COMPLETENESS}",
            name="ck_account_transactions_completeness",
        ),
    )

    op.create_index("ix_accounts_owner_id", "accounts", ["owner_id"])
    op.create_index("ix_accounts_group_id", "accounts", ["group_id"])
    op.create_index(
        "ix_account_import_batches_account_id",
        "account_import_batches",
        ["account_id"],
    )
    op.create_index(
        "ix_account_positions_account_id", "account_positions", ["account_id"]
    )
    op.create_index(
        "ix_account_positions_source_import_id",
        "account_positions",
        ["source_import_id"],
    )
    op.create_index(
        "ix_account_transactions_account_id", "account_transactions", ["account_id"]
    )
    op.create_index(
        "ix_account_transactions_source_import_id",
        "account_transactions",
        ["source_import_id"],
    )


def downgrade() -> None:
    op.drop_index(
        "ix_account_transactions_source_import_id", table_name="account_transactions"
    )
    op.drop_index(
        "ix_account_transactions_account_id", table_name="account_transactions"
    )
    op.drop_index(
        "ix_account_positions_source_import_id", table_name="account_positions"
    )
    op.drop_index("ix_account_positions_account_id", table_name="account_positions")
    op.drop_index(
        "ix_account_import_batches_account_id", table_name="account_import_batches"
    )
    op.drop_index("ix_accounts_group_id", table_name="accounts")
    op.drop_index("ix_accounts_owner_id", table_name="accounts")
    op.drop_table("account_transactions")
    op.drop_table("account_positions")
    op.drop_table("account_import_batches")
    op.drop_table("onboarding_drafts")
    op.drop_table("accounts")
    op.drop_table("account_groups")
    op.drop_table("household_owners")
