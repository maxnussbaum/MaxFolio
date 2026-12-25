from pathlib import Path

from alembic import context
from maxfolio.db import Base, engine
from maxfolio.migration_guard import MIGRATION_LOCK_ID, verify_migrations

verify_migrations(Path(__file__).resolve().parent.parent)

with engine().connect() as connection:
    context.configure(
        connection=connection,
        target_metadata=Base.metadata,
        compare_server_default=True,
    )
    with context.begin_transaction():
        connection.exec_driver_sql(f"SELECT pg_advisory_xact_lock({MIGRATION_LOCK_ID})")
        context.run_migrations()
