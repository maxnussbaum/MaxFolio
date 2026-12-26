import os
from datetime import date, datetime
from functools import cache
from uuid import UUID

from sqlalchemy import (
    CheckConstraint,
    Date,
    DateTime,
    Engine,
    ForeignKey,
    Index,
    String,
    UniqueConstraint,
    create_engine,
    func,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB, insert
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column


class Base(DeclarativeBase):
    pass


class Verification(Base):
    __tablename__ = "verification"
    id: Mapped[UUID] = mapped_column(primary_key=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )


class DataManifest(Base):
    __tablename__ = "data_manifests"

    manifest_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    release_version: Mapped[str] = mapped_column(String(64), nullable=False)
    dependency_lock_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    data_source_version: Mapped[str] = mapped_column(String(128), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class Observation(Base):
    __tablename__ = "observations"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        UniqueConstraint("event_id", name="uq_observations_event_id"),
        UniqueConstraint(
            "provider",
            "account_id",
            "external_event_id",
            name="uq_observations_source_event",
        ),
        CheckConstraint(
            "event_class IN ('market_observation', 'income', 'internal_transfer', "
            "'external_flow', 'adjustment')",
            name="ck_observations_event_class",
        ),
        CheckConstraint(
            "corrects_observation_id IS NULL "
            "OR corrects_observation_id <> observation_id",
            name="ck_observations_no_self_correction",
        ),
        Index("ix_observations_effective_known", "effective_at", "known_at"),
        Index(
            "uq_observations_single_correction",
            "corrects_observation_id",
            unique=True,
            postgresql_where=text("corrects_observation_id IS NOT NULL"),
        ),
    )

    observation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    provider: Mapped[str] = mapped_column(String(64), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    external_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    event_class: Mapped[str] = mapped_column(String(32), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    local_trade_date: Mapped[date | None] = mapped_column(Date(), nullable=True)
    corrects_observation_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey(
            "observations.observation_id",
            name="fk_observations_corrects_observation_id",
            ondelete="RESTRICT",
        ),
        nullable=True,
    )
    payload: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "data_manifests.manifest_hash",
            name="fk_observations_manifest_hash",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )


class ObservationProjection(Base):
    __tablename__ = "observation_projections"
    __table_args__: tuple[Index, ...] = (
        Index(
            "ix_observation_projections_effective_known",
            "projection_name",
            "effective_at",
            "known_at",
        ),
    )

    projection_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    root_observation_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "observations.observation_id",
            name="fk_observation_projections_root_observation_id",
            ondelete="RESTRICT",
        ),
        primary_key=True,
    )
    effective_observation_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "observations.observation_id",
            name="fk_observation_projections_effective_observation_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    event_class: Mapped[str] = mapped_column(String(32), nullable=False)
    source_fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "data_manifests.manifest_hash",
            name="fk_observation_projections_manifest_hash",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )


class ObservationSnapshot(Base):
    __tablename__ = "observation_snapshots"
    __table_args__: tuple[UniqueConstraint, ...] = (
        UniqueConstraint("content_hash", name="uq_observation_snapshots_content_hash"),
    )

    snapshot_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    as_of_known_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    effective_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    effective_end: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "data_manifests.manifest_hash",
            name="fk_observation_snapshots_manifest_hash",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    observation_ids: Mapped[list[str]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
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
