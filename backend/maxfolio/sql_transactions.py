"""Transaction helpers for dialects with deferred physical transactions."""

from __future__ import annotations

import sqlite3

from sqlalchemy.orm import Session


def ensure_outer_transaction(session: Session, *, immediate: bool = False) -> None:
    """Ensure SQLite savepoints stay nested inside a rollbackable transaction.

    SQLAlchemy's transaction state tracks its logical autobegin. SQLite's legacy
    driver may still defer the physical BEGIN until a write, so this checks the
    SQLite DBAPI transaction state before opening a savepoint.
    """
    if session.get_bind().dialect.name != "sqlite":
        return
    connection = session.connection()
    # SQLAlchemy's 2.x pool proxy exposes driver_connection for the DBAPI state;
    # sqlite3.in_transaction detects physical BEGIN, unlike Session autobegin.
    driver_connection = connection.connection.driver_connection
    if (
        isinstance(driver_connection, sqlite3.Connection)
        and not driver_connection.in_transaction
    ):
        connection.exec_driver_sql("BEGIN IMMEDIATE" if immediate else "BEGIN")
