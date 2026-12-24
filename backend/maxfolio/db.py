import os
from datetime import datetime
from functools import cache
from uuid import UUID

from sqlalchemy import DateTime, Engine, create_engine, func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Verification(Base):
    __tablename__ = "verification"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


@cache
def engine() -> Engine:
    return create_engine(os.environ["MAXFOLIO_DATABASE_URL"], pool_pre_ping=True)


def record(key: str) -> str:
    identity = UUID(key)
    with engine().begin() as conn:
        conn.execute(
            insert(Verification)
            .values(id=identity)
            .on_conflict_do_nothing(index_elements=["id"])
        )
    return str(identity)


def lookup(key: UUID) -> datetime | None:
    with Session(engine()) as db:
        item = db.get(Verification, key)
        return item.created_at if item else None
