"""Index source event IDs used to tie journal postings to order graph fills."""

import sqlalchemy as sa
from alembic import op

revision = "0028"
down_revision = "0027"


def upgrade() -> None:
    op.create_index(
        "ix_journal_entries_external_event",
        "journal_entries",
        ["environment", "external_event_id"],
        postgresql_where=sa.text("external_event_id IS NOT NULL"),
    )


def downgrade() -> None:
    op.drop_index("ix_journal_entries_external_event", table_name="journal_entries")
