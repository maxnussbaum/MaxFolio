import os
from datetime import date, datetime
from functools import cache
from uuid import UUID

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Engine,
    ForeignKey,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Text,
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


class EffectFence(Base):
    __tablename__ = "effect_fences"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_effect_fences_environment",
        ),
        CheckConstraint("fencing_token >= 1", name="ck_effect_fences_positive_token"),
    )

    environment: Mapped[str] = mapped_column(String(32), primary_key=True)
    scope_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    fencing_token: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    owner_id: Mapped[str] = mapped_column(String(128), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class EffectReceipt(Base):
    __tablename__ = "effect_receipts"
    __table_args__: tuple[UniqueConstraint | CheckConstraint, ...] = (
        UniqueConstraint(
            "environment",
            "idempotency_key",
            name="uq_effect_receipts_env_idempotency",
        ),
        UniqueConstraint(
            "receipt_id",
            "environment",
            name="uq_effect_receipts_id_env",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_effect_receipts_environment",
        ),
        CheckConstraint(
            "fencing_token >= 1",
            name="ck_effect_receipts_positive_token",
        ),
    )

    receipt_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(128), nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    worker_id: Mapped[str] = mapped_column(String(128), nullable=False)
    effect_type: Mapped[str] = mapped_column(String(64), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    outcome_payload: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    committed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class EffectAttempt(Base):
    __tablename__ = "effect_attempts"
    __table_args__: tuple[ForeignKeyConstraint | CheckConstraint | Index, ...] = (
        ForeignKeyConstraint(
            ["receipt_id", "environment"],
            ["effect_receipts.receipt_id", "effect_receipts.environment"],
            name="fk_effect_attempts_receipt_id",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_effect_attempts_environment",
        ),
        CheckConstraint(
            "fencing_token >= 1",
            name="ck_effect_attempts_positive_token",
        ),
        CheckConstraint(
            "outcome_status IN ('committed', 'deduplicated_replay', "
            "'rejected_stale_fence', 'rejected_conflict')",
            name="ck_effect_attempts_outcome_status",
        ),
        Index(
            "ix_effect_attempts_env_key_recorded",
            "environment",
            "idempotency_key",
            "recorded_at",
        ),
        Index(
            "ix_effect_attempts_receipt_env",
            "receipt_id",
            "environment",
        ),
    )

    attempt_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(128), nullable=False)
    receipt_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    worker_id: Mapped[str] = mapped_column(String(128), nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    outcome_status: Mapped[str] = mapped_column(String(32), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class OutboxEntry(Base):
    __tablename__ = "outbox_entries"
    __table_args__: tuple[
        ForeignKeyConstraint | UniqueConstraint | CheckConstraint | Index, ...
    ] = (
        ForeignKeyConstraint(
            ["receipt_id", "environment"],
            ["effect_receipts.receipt_id", "effect_receipts.environment"],
            name="fk_outbox_entries_receipt_id",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "environment",
            "dedup_key",
            name="uq_outbox_entries_env_dedup_key",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_outbox_entries_environment",
        ),
        CheckConstraint(
            "status IN ('pending', 'dispatched', 'dead_letter')",
            name="ck_outbox_entries_status",
        ),
        CheckConstraint(
            "attempt_count >= 0",
            name="ck_outbox_entries_nonnegative_attempts",
        ),
        CheckConstraint(
            "(status = 'dispatched') = (dispatched_at IS NOT NULL)",
            name="ck_outbox_entries_dispatched_at",
        ),
        Index(
            "ix_outbox_entries_pending",
            "status",
            "environment",
            "created_at",
        ),
        Index(
            "ix_outbox_entries_receipt_env",
            "receipt_id",
            "environment",
        ),
    )

    outbox_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    receipt_id: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    topic: Mapped[str] = mapped_column(String(128), nullable=False)
    dedup_key: Mapped[str] = mapped_column(String(128), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    payload_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    attempt_count: Mapped[int] = mapped_column(Integer(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    dispatched_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(String(512), nullable=True)


class ExecutionLease(Base):
    __tablename__ = "execution_leases"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_execution_leases_environment",
        ),
        CheckConstraint(
            "fencing_token >= 1", name="ck_execution_leases_positive_token"
        ),
        CheckConstraint(
            "execution_state IN ('leased', 'submitted_unknown', 'reconciling', "
            "'completed', 'released')",
            name="ck_execution_leases_state",
        ),
        CheckConstraint(
            "lease_expires_at > lease_acquired_at",
            name="ck_execution_leases_expiry_after_acquire",
        ),
    )

    environment: Mapped[str] = mapped_column(String(32), primary_key=True)
    scope_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    fencing_token: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    owner_id: Mapped[str] = mapped_column(String(128), nullable=False)
    plan_id: Mapped[str] = mapped_column(String(128), nullable=False)
    execution_state: Mapped[str] = mapped_column(String(32), nullable=False)
    lease_acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    lease_expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    heartbeat_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ExecutionReservation(Base):
    __tablename__ = "execution_reservations"
    __table_args__: tuple[
        ForeignKeyConstraint | UniqueConstraint | CheckConstraint | Index, ...
    ] = (
        UniqueConstraint(
            "environment",
            "reservation_key",
            name="uq_execution_reservations_env_key",
        ),
        ForeignKeyConstraint(
            ["receipt_id", "environment"],
            ["effect_receipts.receipt_id", "effect_receipts.environment"],
            name="fk_execution_reservations_receipt_id",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_execution_reservations_environment",
        ),
        CheckConstraint(
            "fencing_token >= 1", name="ck_execution_reservations_positive_token"
        ),
        CheckConstraint(
            "status IN ('held', 'consumed', 'released')",
            name="ck_execution_reservations_status",
        ),
        CheckConstraint(
            "(status = 'consumed') = (receipt_id IS NOT NULL)",
            name="ck_execution_reservations_consumed_receipt",
        ),
        Index(
            "ix_execution_reservations_env_scope_status",
            "environment",
            "scope_key",
            "status",
        ),
        Index(
            "ix_execution_reservations_receipt_env",
            "receipt_id",
            "environment",
        ),
    )

    reservation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    reservation_key: Mapped[str] = mapped_column(String(128), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(128), nullable=False)
    plan_id: Mapped[str] = mapped_column(String(128), nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    resource_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    resource_key: Mapped[str] = mapped_column(String(128), nullable=False)
    amount_str: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    receipt_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ExecutionLeaseEvent(Base):
    __tablename__ = "execution_lease_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_execution_lease_events_environment",
        ),
        CheckConstraint(
            "fencing_token >= 1", name="ck_execution_lease_events_positive_token"
        ),
        CheckConstraint(
            "event_type IN ('lease_acquired', 'lease_renewed', 'lease_recovered', "
            "'submission_unknown', 'lease_reconciled', 'lease_completed', "
            "'lease_released', 'write_rejected')",
            name="ck_execution_lease_events_event_type",
        ),
        Index(
            "ix_execution_lease_events_env_scope_recorded",
            "environment",
            "scope_key",
            "recorded_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    scope_key: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    worker_id: Mapped[str] = mapped_column(String(128), nullable=False)
    plan_id: Mapped[str] = mapped_column(String(128), nullable=False)
    prior_owner_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    prior_fencing_token: Mapped[int | None] = mapped_column(BigInteger(), nullable=True)
    detail: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class SchedulePolicy(Base):
    __tablename__ = "schedule_policies"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_schedule_policies_environment",
        ),
        CheckConstraint(
            "policy_version >= 1", name="ck_schedule_policies_positive_version"
        ),
        CheckConstraint(
            "task_kind IN ('data_backfill', 'research', 'order_execution', "
            "'recovery_check', 'analytics')",
            name="ck_schedule_policies_task_kind",
        ),
        CheckConstraint(
            "trigger_kind IN ('interval', 'calendar', 'event_trigger', 'dependency')",
            name="ck_schedule_policies_trigger_kind",
        ),
        CheckConstraint(
            "ingestion_mode IN ('polling', 'streaming', 'recovery_check')",
            name="ck_schedule_policies_ingestion_mode",
        ),
        CheckConstraint(
            "missed_run_policy IN ('backfill_all', 'coalesce_latest', "
            "'reassess_fresh', 'skip')",
            name="ck_schedule_policies_missed_run_policy",
        ),
        CheckConstraint(
            "priority IN ('critical', 'high', 'normal', 'research')",
            name="ck_schedule_policies_priority",
        ),
        CheckConstraint(
            "interval_seconds IS NULL OR interval_seconds >= 1",
            name="ck_schedule_policies_interval_positive",
        ),
        CheckConstraint(
            "max_backfill_runs >= 1 AND max_backfill_runs <= 10000",
            name="ck_schedule_policies_backfill_bounds",
        ),
        CheckConstraint(
            "max_clock_drift_seconds >= 0",
            name="ck_schedule_policies_drift_nonnegative",
        ),
        CheckConstraint(
            "max_staleness_seconds IS NULL OR max_staleness_seconds >= 0",
            name="ck_schedule_policies_staleness_nonnegative",
        ),
        CheckConstraint(
            "rate_limit_per_window IS NULL OR rate_limit_per_window >= 1",
            name="ck_schedule_policies_rate_limit_positive",
        ),
        CheckConstraint(
            "rate_limit_window_seconds IS NULL OR rate_limit_window_seconds >= 1",
            name="ck_schedule_policies_rate_window_positive",
        ),
        CheckConstraint(
            "(rate_limit_bucket IS NULL) = (rate_limit_per_window IS NULL) AND "
            "(rate_limit_bucket IS NULL) = (rate_limit_window_seconds IS NULL)",
            name="ck_schedule_policies_rate_limit_symmetric",
        ),
    )

    environment: Mapped[str] = mapped_column(String(32), primary_key=True)
    task_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    policy_version: Mapped[int] = mapped_column(Integer(), nullable=False)
    task_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    trigger_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    ingestion_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    missed_run_policy: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    interval_seconds: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    calendar_times_utc: Mapped[list[str]] = mapped_column(JSONB(), nullable=False)
    depends_on_tasks: Mapped[list[str]] = mapped_column(JSONB(), nullable=False)
    source_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decision_type: Mapped[str | None] = mapped_column(String(64), nullable=True)
    max_staleness_seconds: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    max_backfill_runs: Mapped[int] = mapped_column(Integer(), nullable=False)
    max_clock_drift_seconds: Mapped[int] = mapped_column(Integer(), nullable=False)
    rate_limit_bucket: Mapped[str | None] = mapped_column(String(128), nullable=True)
    rate_limit_per_window: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    rate_limit_window_seconds: Mapped[int | None] = mapped_column(
        Integer(), nullable=True
    )
    enabled: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class SourceHealthState(Base):
    __tablename__ = "source_health_states"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_source_health_states_environment",
        ),
        CheckConstraint(
            "health_state IN ('healthy', 'degraded', 'outage')",
            name="ck_source_health_states_state",
        ),
    )

    environment: Mapped[str] = mapped_column(String(32), primary_key=True)
    source_key: Mapped[str] = mapped_column(String(128), primary_key=True)
    health_state: Mapped[str] = mapped_column(String(16), nullable=False)
    last_success_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_error: Mapped[str | None] = mapped_column(String(256), nullable=True)
    stale_analytics_marked: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ScheduledRun(Base):
    __tablename__ = "scheduled_runs"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        UniqueConstraint(
            "environment",
            "task_key",
            "slot_key",
            name="uq_scheduled_runs_env_task_slot",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_scheduled_runs_environment",
        ),
        CheckConstraint(
            "policy_version >= 1", name="ck_scheduled_runs_positive_version"
        ),
        CheckConstraint(
            "task_kind IN ('data_backfill', 'research', 'order_execution', "
            "'recovery_check', 'analytics')",
            name="ck_scheduled_runs_task_kind",
        ),
        CheckConstraint(
            "missed_run_policy IN ('backfill_all', 'coalesce_latest', "
            "'reassess_fresh', 'skip')",
            name="ck_scheduled_runs_missed_run_policy",
        ),
        CheckConstraint(
            "priority IN ('critical', 'high', 'normal', 'research')",
            name="ck_scheduled_runs_priority",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'completed', 'skipped_unchanged', "
            "'skipped_missed', 'coalesced', 'awaiting_reassessment', "
            "'blocked_outage', 'rate_limited', 'failed')",
            name="ck_scheduled_runs_status",
        ),
        Index(
            "ix_scheduled_runs_env_task_status",
            "environment",
            "task_key",
            "status",
            "scheduled_for",
        ),
        Index(
            "ix_scheduled_runs_env_priority_status",
            "environment",
            "priority",
            "status",
        ),
    )

    run_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    task_key: Mapped[str] = mapped_column(String(128), nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer(), nullable=False)
    slot_key: Mapped[str] = mapped_column(String(128), nullable=False)
    scheduled_for: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    task_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    missed_run_policy: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    input_fingerprint: Mapped[str | None] = mapped_column(String(64), nullable=True)
    approval_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    coalesced_slots: Mapped[list[str]] = mapped_column(JSONB(), nullable=False)
    stale_analytics: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default=text("false")
    )
    stale_approval_rejected: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default=text("false")
    )
    detail: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ScheduleEvent(Base):
    __tablename__ = "schedule_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_schedule_events_environment",
        ),
        CheckConstraint(
            "event_type IN ('policy_upserted', 'run_materialized', 'run_coalesced', "
            "'run_skipped_unchanged', 'run_skipped_missed', "
            "'run_reassessment_required', 'run_blocked_outage', 'run_rate_limited', "
            "'run_started', 'run_completed', 'run_failed', 'clock_drift_blocked', "
            "'approval_rejected', 'source_health_changed')",
            name="ck_schedule_events_event_type",
        ),
        Index(
            "ix_schedule_events_env_task_recorded",
            "environment",
            "task_key",
            "recorded_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    task_key: Mapped[str] = mapped_column(String(128), nullable=False)
    run_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    detail: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class PortfolioConfigRecord(Base):
    __tablename__ = "portfolio_configs"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "length(content_hash) = 64", name="ck_portfolio_configs_hash_len"
        ),
        CheckConstraint(
            "length(base_currency) = 3", name="ck_portfolio_configs_currency_len"
        ),
    )

    portfolio_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    owner_id: Mapped[str] = mapped_column(String(128), nullable=False)
    base_currency: Mapped[str] = mapped_column(String(3), nullable=False)
    hidden_default_mode: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    config_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class RulePackRecord(Base):
    __tablename__ = "rule_packs"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint("length(content_hash) = 64", name="ck_rule_packs_hash_len"),
        CheckConstraint(
            "kind IN ('tax_jurisdiction', 'compliance_policy', 'strategy_template', "
            "'provider_capabilities', 'stress_scenario', 'planning_preset')",
            name="ck_rule_packs_kind",
        ),
        CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="ck_rule_packs_effective_range",
        ),
        Index("ix_rule_packs_pack_kind", "pack_id", "kind"),
    )

    pack_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    kind: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    effective_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    provenance_source: Mapped[str] = mapped_column(String(256), nullable=False)
    is_synthetic_template: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    pack_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class StrategyDslRecord(Base):
    __tablename__ = "strategy_dsl_documents"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint("length(content_hash) = 64", name="ck_strategy_dsl_hash_len"),
        CheckConstraint(
            "dsl_format IN ('toml', 'json')", name="ck_strategy_dsl_format"
        ),
    )

    strategy_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    content_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    dsl_format: Mapped[str] = mapped_column(String(16), nullable=False)
    ir_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DecisionEnvelopeRecord(Base):
    __tablename__ = "decision_envelopes"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "execution_mode IN ('disabled', 'backtest', 'replay', 'research', "
            "'local_simulation', 'broker_paper', 'live_shadow', "
            "'recommendation_only', 'approval_live', 'automated_live')",
            name="ck_decision_envelopes_execution_mode",
        ),
        CheckConstraint(
            "decision_kind IN ('do_nothing', 'proposed_rebalance')",
            name="ck_decision_envelopes_decision_kind",
        ),
        CheckConstraint(
            "length(content_hash) = 64", name="ck_decision_envelopes_hash_len"
        ),
        CheckConstraint(
            "length(input_snapshot_hash) = 64",
            name="ck_decision_envelopes_snapshot_hash_len",
        ),
        CheckConstraint(
            "length(strategy_dsl_hash) = 64",
            name="ck_decision_envelopes_dsl_hash_len",
        ),
        Index(
            "ix_decision_envelopes_portfolio_sleeve",
            "portfolio_id",
            "sleeve_id",
        ),
    )

    decision_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    execution_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    portfolio_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sleeve_id: Mapped[str] = mapped_column(String(128), nullable=False)
    instance_id: Mapped[str] = mapped_column(String(128), nullable=False)
    strategy_id: Mapped[str] = mapped_column(String(128), nullable=False)
    input_snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    input_snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    strategy_dsl_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    decision_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    envelope_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    capability_manifest_version: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    compliance_policy_version: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    compliance_policy_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    gate_refusal_codes_json: Mapped[list[str] | None] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class LedgerAccountRecord(Base):
    __tablename__ = "ledger_accounts"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_ledger_accounts_environment",
        ),
        CheckConstraint(
            "account_type IN ('asset', 'liability', 'equity', 'income', 'expense', 'clearing')",
            name="ck_ledger_accounts_account_type",
        ),
        CheckConstraint("length(currency) = 3", name="ck_ledger_accounts_currency_len"),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class JournalEntryRecord(Base):
    __tablename__ = "journal_entries"
    __table_args__: tuple[
        UniqueConstraint | ForeignKeyConstraint | CheckConstraint | Index, ...
    ] = (
        UniqueConstraint(
            "environment", "idempotency_key", name="uq_journal_entries_idempotency"
        ),
        ForeignKeyConstraint(
            ["environment", "reverses_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_journal_entries_reverses_entry",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_journal_entries_environment",
        ),
        CheckConstraint(
            "reverses_entry_id IS NULL OR reverses_entry_id <> entry_id",
            name="ck_journal_entries_no_self_reversal",
        ),
        CheckConstraint(
            "length(content_hash) = 64", name="ck_journal_entries_hash_len"
        ),
        Index(
            "uq_journal_entries_single_reversal",
            "environment",
            "reverses_entry_id",
            unique=True,
            postgresql_where=text("reverses_entry_id IS NOT NULL"),
        ),
        Index(
            "ix_journal_entries_external_event",
            "environment",
            "external_event_id",
            postgresql_where=text("external_event_id IS NOT NULL"),
        ),
        Index(
            "ix_journal_entries_effective_recorded",
            "environment",
            "effective_at",
            "recorded_at",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    entry_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    external_event_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    reverses_entry_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    description: Mapped[str] = mapped_column(String(512), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class JournalLineRecord(Base):
    __tablename__ = "journal_lines"
    __table_args__: tuple[ForeignKeyConstraint | CheckConstraint | Index, ...] = (
        ForeignKeyConstraint(
            ["environment", "entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_journal_lines_entry",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["environment", "ledger_account_id"],
            ["ledger_accounts.environment", "ledger_accounts.ledger_account_id"],
            name="fk_journal_lines_account",
            ondelete="RESTRICT",
        ),
        CheckConstraint("side IN ('debit', 'credit')", name="ck_journal_lines_side"),
        CheckConstraint("length(currency) = 3", name="ck_journal_lines_currency_len"),
        CheckConstraint("scale >= 0 AND scale <= 12", name="ck_journal_lines_scale"),
        CheckConstraint("line_index >= 0", name="ck_journal_lines_index_nonneg"),
        Index(
            "ix_journal_lines_account_currency",
            "environment",
            "ledger_account_id",
            "currency",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    entry_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    line_index: Mapped[int] = mapped_column(Integer(), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    amount_str: Mapped[str] = mapped_column(String(64), nullable=False)
    scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    memo: Mapped[str | None] = mapped_column(String(256), nullable=True)


class JournalQuantityRecord(Base):
    __tablename__ = "journal_quantities"
    __table_args__: tuple[ForeignKeyConstraint | CheckConstraint | Index, ...] = (
        ForeignKeyConstraint(
            ["environment", "entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_journal_quantities_entry",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["environment", "ledger_account_id"],
            ["ledger_accounts.environment", "ledger_accounts.ledger_account_id"],
            name="fk_journal_quantities_account",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "scale >= 0 AND scale <= 12", name="ck_journal_quantities_scale"
        ),
        CheckConstraint(
            "movement_index >= 0", name="ck_journal_quantities_index_nonneg"
        ),
        Index(
            "ix_journal_quantities_account",
            "environment",
            "ledger_account_id",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    entry_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    movement_index: Mapped[int] = mapped_column(Integer(), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    instrument_id: Mapped[str] = mapped_column(String(128), nullable=False)
    quantity_str: Mapped[str] = mapped_column(String(64), nullable=False)
    scale: Mapped[int] = mapped_column(Integer(), nullable=False)


class CashBalanceProjectionRecord(Base):
    __tablename__ = "cash_balances"
    __table_args__: tuple[ForeignKeyConstraint | CheckConstraint | Index, ...] = (
        ForeignKeyConstraint(
            ["environment", "ledger_account_id"],
            ["ledger_accounts.environment", "ledger_accounts.ledger_account_id"],
            name="fk_cash_balances_account",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["environment", "last_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_cash_balances_last_entry",
            ondelete="RESTRICT",
        ),
        CheckConstraint("length(currency) = 3", name="ck_cash_balances_currency_len"),
        CheckConstraint("scale >= 0 AND scale <= 12", name="ck_cash_balances_scale"),
        Index(
            "ix_cash_balances_last_entry",
            "environment",
            "last_entry_id",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    debit_total_str: Mapped[str] = mapped_column(String(64), nullable=False)
    credit_total_str: Mapped[str] = mapped_column(String(64), nullable=False)
    net_balance_str: Mapped[str] = mapped_column(String(64), nullable=False)
    scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    last_entry_id: Mapped[str] = mapped_column(String(128), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PositionEventRecord(Base):
    __tablename__ = "position_events"
    __table_args__: tuple[
        UniqueConstraint | ForeignKeyConstraint | CheckConstraint | Index, ...
    ] = (
        UniqueConstraint(
            "environment", "idempotency_key", name="uq_position_events_idempotency"
        ),
        ForeignKeyConstraint(
            ["environment", "linked_journal_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_position_events_journal_entry",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_position_events_environment",
        ),
        CheckConstraint(
            "event_kind IN ('buy_fill', 'sell_fill', 'split', 'distribution', "
            "'transfer_out', 'transfer_in', 'set_lot_hold')",
            name="ck_position_events_kind",
        ),
        CheckConstraint("sequence_no >= 0", name="ck_position_events_seq_nonneg"),
        CheckConstraint("length(currency) = 3", name="ck_position_events_currency_len"),
        CheckConstraint(
            "length(content_hash) = 64", name="ck_position_events_hash_len"
        ),
        Index(
            "ix_position_events_replay_order",
            "environment",
            "effective_at",
            "recorded_at",
            "sequence_no",
            "event_id",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    sequence_no: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    event_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    ledger_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    instrument_id: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    settlement_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    linked_journal_entry_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    event_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PositionProjectionRecord(Base):
    __tablename__ = "position_projections"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_position_projections_env",
        ),
        CheckConstraint(
            "length(currency) = 3", name="ck_position_projections_currency_len"
        ),
        CheckConstraint(
            "quantity_scale >= 0 AND quantity_scale <= 12",
            name="ck_position_projections_qty_scale",
        ),
        CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_position_projections_money_scale",
        ),
        CheckConstraint(
            "length(replay_hash) = 64", name="ck_position_projections_hash_len"
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    quantity_str: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    cost_basis_str: Mapped[str] = mapped_column(String(64), nullable=False)
    money_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    has_unknown_basis: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    has_discrepancy_hold: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    open_lot_count: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    closed_lot_count: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class TaxLotRecord(Base):
    __tablename__ = "tax_lots"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_tax_lots_env",
        ),
        CheckConstraint("status IN ('open', 'closed')", name="ck_tax_lots_status"),
        CheckConstraint(
            "hold_flag IN ('none', 'unknown_basis', 'discrepancy_hold')",
            name="ck_tax_lots_hold_flag",
        ),
        CheckConstraint("length(currency) = 3", name="ck_tax_lots_currency_len"),
        CheckConstraint(
            "quantity_scale >= 0 AND quantity_scale <= 12",
            name="ck_tax_lots_qty_scale",
        ),
        CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_tax_lots_money_scale",
        ),
        CheckConstraint("length(replay_hash) = 64", name="ck_tax_lots_hash_len"),
        Index(
            "ix_tax_lots_account_instrument_status",
            "environment",
            "ledger_account_id",
            "instrument_id",
            "status",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    lot_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    instrument_id: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    source_event_id: Mapped[str] = mapped_column(String(128), nullable=False)
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    quantity_open_str: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_closed_str: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    cost_basis_remaining_str: Mapped[str] = mapped_column(String(64), nullable=False)
    cost_basis_closed_str: Mapped[str] = mapped_column(String(64), nullable=False)
    money_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    hold_flag: Mapped[str] = mapped_column(String(32), nullable=False)
    transferred_from_lot_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    adjustment_chain_json: Mapped[list[str]] = mapped_column(JSONB(), nullable=False)
    replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ResidualCashBalanceRecord(Base):
    __tablename__ = "residual_cash_balances"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_residual_cash_env",
        ),
        CheckConstraint("length(currency) = 3", name="ck_residual_cash_currency_len"),
        CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_residual_cash_money_scale",
        ),
        CheckConstraint("length(replay_hash) = 64", name="ck_residual_cash_hash_len"),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    balance_str: Mapped[str] = mapped_column(String(64), nullable=False)
    money_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VirtualOwnershipEventRecord(Base):
    __tablename__ = "virtual_ownership_events"
    __table_args__: tuple[
        ForeignKeyConstraint | UniqueConstraint | CheckConstraint | Index, ...
    ] = (
        UniqueConstraint(
            "environment",
            "idempotency_key",
            name="uq_virtual_ownership_events_idempotency",
        ),
        ForeignKeyConstraint(
            ["environment", "linked_journal_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_virtual_ownership_events_journal_entry",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_virtual_ownership_events_env",
        ),
        CheckConstraint(
            "event_kind IN ('external_cash_flow', 'capital_transfer', "
            "'position_transfer', 'netted_fill_allocation', 'fee_allocation', "
            "'distribution_attribution', 'interest_margin_attribution', "
            "'corporate_action_attribution', 'reserve_funds', 'release_reservation')",
            name="ck_virtual_ownership_events_kind",
        ),
        CheckConstraint(
            "sequence_no >= 0", name="ck_virtual_ownership_events_seq_nonneg"
        ),
        CheckConstraint(
            "length(currency) = 3", name="ck_virtual_ownership_events_currency_len"
        ),
        CheckConstraint(
            "length(content_hash) = 64", name="ck_virtual_ownership_events_hash_len"
        ),
        Index(
            "ix_virtual_ownership_events_replay_order",
            "environment",
            "effective_at",
            "recorded_at",
            "sequence_no",
            "event_id",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    sequence_no: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    event_kind: Mapped[str] = mapped_column(String(40), nullable=False)
    ledger_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    linked_journal_entry_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    event_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VirtualSleeveCashRecord(Base):
    __tablename__ = "virtual_sleeve_cash"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_virtual_sleeve_cash_env",
        ),
        CheckConstraint(
            "residual_mode IN ('largest_remainder', 'last_sleeve', 'residual_bucket')",
            name="ck_virtual_sleeve_cash_residual_mode",
        ),
        CheckConstraint(
            "length(currency) = 3", name="ck_virtual_sleeve_cash_currency_len"
        ),
        CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_sleeve_cash_money_scale",
        ),
        CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_sleeve_cash_hash_len"
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    sleeve_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    balance_str: Mapped[str] = mapped_column(String(64), nullable=False)
    reserved_str: Mapped[str] = mapped_column(String(64), nullable=False)
    borrowed_str: Mapped[str] = mapped_column(String(64), nullable=False)
    money_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    residual_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VirtualSleevePositionRecord(Base):
    __tablename__ = "virtual_sleeve_positions"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_virtual_sleeve_positions_env",
        ),
        CheckConstraint(
            "length(currency) = 3", name="ck_virtual_sleeve_positions_currency_len"
        ),
        CheckConstraint(
            "quantity_scale >= 0 AND quantity_scale <= 12",
            name="ck_virtual_sleeve_positions_qty_scale",
        ),
        CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_sleeve_positions_money_scale",
        ),
        CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_sleeve_positions_hash_len"
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    sleeve_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    quantity_str: Mapped[str] = mapped_column(String(64), nullable=False)
    quantity_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    cost_basis_str: Mapped[str] = mapped_column(String(64), nullable=False)
    money_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VirtualReservationRecord(Base):
    __tablename__ = "virtual_reservations"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_virtual_reservations_env",
        ),
        CheckConstraint(
            "length(currency) = 3", name="ck_virtual_reservations_currency_len"
        ),
        CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_reservations_money_scale",
        ),
        CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_reservations_hash_len"
        ),
        Index(
            "ix_virtual_reservations_acct_sleeve_active",
            "environment",
            "ledger_account_id",
            "sleeve_id",
            "is_active",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    reservation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sleeve_id: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    amount_str: Mapped[str] = mapped_column(String(64), nullable=False)
    money_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VirtualRoundingResidualRecord(Base):
    __tablename__ = "virtual_rounding_residuals"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_virtual_rounding_residuals_env",
        ),
        CheckConstraint(
            "length(currency) = 3", name="ck_virtual_rounding_residuals_currency_len"
        ),
        CheckConstraint(
            "money_scale >= 0 AND money_scale <= 12",
            name="ck_virtual_rounding_residuals_money_scale",
        ),
        CheckConstraint(
            "length(replay_hash) = 64", name="ck_virtual_rounding_residuals_hash_len"
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), primary_key=True)
    amount_str: Mapped[str] = mapped_column(String(64), nullable=False)
    money_scale: Mapped[int] = mapped_column(Integer(), nullable=False)
    replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ReconciliationRunRecord(Base):
    __tablename__ = "reconciliation_runs"
    __table_args__: tuple[CheckConstraint | UniqueConstraint, ...] = (
        UniqueConstraint(
            "environment", "idempotency_key", name="uq_reconciliation_runs_idempotency"
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_reconciliation_runs_env",
        ),
        CheckConstraint(
            "mode IN ('incremental', 'daily', 'startup', 'pretrade')",
            name="ck_reconciliation_runs_mode",
        ),
        CheckConstraint(
            "completeness_flag IN ('complete', 'partial', 'missing_gap', 'unverified')",
            name="ck_reconciliation_runs_completeness",
        ),
        CheckConstraint(
            "length(snapshot_hash) = 64", name="ck_reconciliation_runs_snap_hash_len"
        ),
        CheckConstraint(
            "length(run_hash) = 64", name="ck_reconciliation_runs_run_hash_len"
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    run_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False)
    mode: Mapped[str] = mapped_column(String(24), nullable=False)
    source_id: Mapped[str] = mapped_column(String(128), nullable=False)
    completeness_flag: Mapped[str] = mapped_column(String(24), nullable=False)
    analytics_stale: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    blocks_all_execution: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    as_of_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    discrepancy_count: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    resolved_count: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    invariant_failures: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    snapshot_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    run_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    request_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    result_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ReconciliationDiscrepancyRecord(Base):
    __tablename__ = "reconciliation_discrepancies"
    __table_args__: tuple[CheckConstraint | ForeignKeyConstraint | Index, ...] = (
        ForeignKeyConstraint(
            ["environment", "detected_run_id"],
            ["reconciliation_runs.environment", "reconciliation_runs.run_id"],
            name="fk_recon_disc_detected_run",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["environment", "verified_run_id"],
            ["reconciliation_runs.environment", "reconciliation_runs.run_id"],
            name="fk_recon_disc_verified_run",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_recon_disc_env",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'high', 'critical')",
            name="ck_recon_disc_severity",
        ),
        CheckConstraint(
            "impact_scope IN ('position', 'cash', 'lot', 'sleeve', 'account', 'environment')",
            name="ck_recon_disc_impact_scope",
        ),
        CheckConstraint(
            "status IN ('open', 'evidence_recorded', 'acknowledged', 'verified_resolved')",
            name="ck_recon_disc_status",
        ),
        CheckConstraint("length(content_hash) = 64", name="ck_recon_disc_hash_len"),
        Index("ix_recon_disc_scope_status", "environment", "scope_key", "status"),
        Index("ix_recon_disc_detected_run", "environment", "detected_run_id"),
        Index("ix_recon_disc_verified_run", "environment", "verified_run_id"),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    discrepancy_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    scope_key: Mapped[str] = mapped_column(String(256), nullable=False)
    ledger_account_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    instrument_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    lot_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    sleeve_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(3), nullable=True)
    kind: Mapped[str] = mapped_column(String(48), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    impact_scope: Mapped[str] = mapped_column(String(24), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    blocks_operations: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    expected_value_str: Mapped[str] = mapped_column(String(128), nullable=False)
    actual_value_str: Mapped[str] = mapped_column(String(128), nullable=False)
    delta_value_str: Mapped[str] = mapped_column(String(256), nullable=False)
    detected_run_id: Mapped[str] = mapped_column(String(128), nullable=False)
    verified_run_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ReconciliationEventRecord(Base):
    __tablename__ = "reconciliation_events"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_recon_events_env",
        ),
        CheckConstraint(
            "event_type IN ('run_started', 'run_completed', 'discrepancy_opened', "
            "'evidence_recorded', 'discrepancy_acknowledged', 'discrepancy_verified_resolved', "
            "'plan_invalidated', 'designation_set', 'outage_isolated', "
            "'analytics_marked_stale', 'freshness_blocked')",
            name="ck_recon_events_type",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    discrepancy_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    run_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    event_type: Mapped[str] = mapped_column(String(40), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    note: Mapped[str] = mapped_column(String(512), nullable=False)
    evidence_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    event_json: Mapped[dict[str, object]] = mapped_column(JSONB(), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PositionDesignationRecord(Base):
    __tablename__ = "position_designations"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_pos_designations_env",
        ),
        CheckConstraint(
            "designation_kind IN ('managed', 'protected', 'unmanaged')",
            name="ck_pos_designations_kind",
        ),
        CheckConstraint(
            "length(content_hash) = 64", name="ck_pos_designations_hash_len"
        ),
        Index(
            "ix_pos_designations_lookup",
            "environment",
            "ledger_account_id",
            "instrument_id",
            "effective_at",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    designation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    ledger_account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    instrument_id: Mapped[str] = mapped_column(String(128), nullable=False)
    lot_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    designation_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    protected_quantity_str: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    reason: Mapped[str] = mapped_column(String(256), nullable=False)
    set_by: Mapped[str] = mapped_column(String(128), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PlanInvalidationRecord(Base):
    __tablename__ = "plan_invalidations"
    __table_args__: tuple[CheckConstraint | ForeignKeyConstraint | Index, ...] = (
        ForeignKeyConstraint(
            ["decision_id"],
            ["decision_envelopes.decision_id"],
            name="fk_plan_invalidations_decision",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_plan_invalidations_env",
        ),
        CheckConstraint(
            "length(content_hash) = 64", name="ck_plan_invalidations_hash_len"
        ),
        Index("ix_plan_invalidations_decision", "decision_id"),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    invalidation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    decision_id: Mapped[str] = mapped_column(String(128), nullable=False)
    triggering_discrepancy_id: Mapped[str] = mapped_column(String(128), nullable=False)
    external_trade_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    invalidated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class OperationBlockRecord(Base):
    __tablename__ = "operation_blocks"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_operation_blocks_env",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'high', 'critical')",
            name="ck_operation_blocks_severity",
        ),
        CheckConstraint(
            "impact_scope IN ('position', 'cash', 'lot', 'sleeve', 'account', 'environment')",
            name="ck_operation_blocks_scope",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    scope_key: Mapped[str] = mapped_column(String(256), primary_key=True)
    discrepancy_id: Mapped[str] = mapped_column(String(128), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    impact_scope: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    blocked_since_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ReconciliationFreshnessPolicyRecord(Base):
    __tablename__ = "reconciliation_freshness_policies"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_recon_freshness_env",
        ),
        CheckConstraint(
            "decision_type IN ('order_execution', 'rebalance', 'risk_report', 'analytics', 'research')",
            name="ck_recon_freshness_decision_type",
        ),
        CheckConstraint("max_age_seconds > 0", name="ck_recon_freshness_max_age_pos"),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    decision_type: Mapped[str] = mapped_column(String(32), primary_key=True)
    max_age_seconds: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class WorkflowCheckpointRecord(Base):
    __tablename__ = "workflow_checkpoints"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_wf_checkpoint_env",
        ),
        CheckConstraint("step_index >= 0", name="ck_wf_checkpoint_step_nonneg"),
        CheckConstraint("fencing_token >= 0", name="ck_wf_checkpoint_fence_nonneg"),
        CheckConstraint(
            "status IN ('running', 'drained', 'paused', 'completed', 'failed')",
            name="ck_wf_checkpoint_status",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    workflow_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    step_index: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    cursor_key: Mapped[str] = mapped_column(String(128), nullable=False)
    completed_steps: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    drain_requested: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    fencing_token: Mapped[int] = mapped_column(
        BigInteger(), nullable=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class UnresolvedFailureRecord(Base):
    __tablename__ = "unresolved_failures"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_unresolved_failure_env",
        ),
        CheckConstraint(
            "operation_kind IN ('read_only', 'idempotent_write', 'checkpoint', "
            "'side_effect', 'reconciliation', 'research')",
            name="ck_unresolved_failure_op_kind",
        ),
        CheckConstraint(
            "classification IN ('transient_exhausted', 'persistence_loss', "
            "'resource_pressure', 'clock_drift', 'unknown_effect', "
            "'external_dependency', 'policy_blocked', 'manual_intervention')",
            name="ck_unresolved_failure_class",
        ),
        CheckConstraint(
            "retry_attempts >= 0", name="ck_unresolved_failure_retries_nonneg"
        ),
        Index(
            "ix_unresolved_failures_env_resolved",
            "environment",
            "resolved",
            "occurred_at",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    failure_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    workflow_id: Mapped[str] = mapped_column(String(128), nullable=False)
    operation_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    classification: Mapped[str] = mapped_column(String(32), nullable=False)
    retry_attempts: Mapped[int] = mapped_column(
        BigInteger(), nullable=False, server_default="0"
    )
    sanitized_reason: Mapped[str] = mapped_column(String(256), nullable=False)
    resolved: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    resolution_note: Mapped[str | None] = mapped_column(String(256), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class CapabilityHealthStateRecord(Base):
    __tablename__ = "capability_health_states"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_cap_health_env",
        ),
        CheckConstraint(
            "state IN ('healthy', 'degraded', 'unavailable', 'paused')",
            name="ck_cap_health_state",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    capability_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    state: Mapped[str] = mapped_column(String(16), nullable=False)
    optional: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    blocks_execution: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    reason_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_checked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class DegradationEventRecord(Base):
    __tablename__ = "degradation_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_degradation_event_env",
        ),
        CheckConstraint(
            "event_type IN ('checkpoint_saved', 'drain_requested', 'workflow_drained', "
            "'failure_classified', 'failure_resolved', 'storage_loss_blocked', "
            "'disk_headroom_blocked', 'memory_pressure_paused', 'clock_drift_blocked', "
            "'capability_health_changed')",
            name="ck_degradation_event_type",
        ),
        Index(
            "ix_degradation_events_env_recorded",
            "environment",
            "recorded_at",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    capability_key: Mapped[str | None] = mapped_column(String(64), nullable=True)
    workflow_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    detail: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class StrategyExecutionConfigRecord(Base):
    __tablename__ = "strategy_execution_configs"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_strat_exec_cfg_env",
        ),
        CheckConstraint(
            "execution_mode IN ('disabled', 'backtest', 'replay', 'research', "
            "'local_simulation', 'broker_paper', 'live_shadow', "
            "'recommendation_only', 'approval_live', 'automated_live')",
            name="ck_strat_exec_cfg_mode",
        ),
        CheckConstraint(
            "(execution_mode = 'disabled') OR "
            "(environment = 'research' AND execution_mode IN ('backtest', 'replay', 'research')) OR "
            "(environment = 'simulated' AND execution_mode IN ('local_simulation', 'broker_paper')) OR "
            "(environment = 'shadow' AND execution_mode = 'live_shadow') OR "
            "(environment = 'live' AND execution_mode IN ('recommendation_only', 'approval_live', 'automated_live'))",
            name="ck_strat_exec_cfg_env_mode_align",
        ),
        CheckConstraint(
            "(execution_mode NOT IN ('backtest', 'replay', 'research', 'local_simulation')) OR "
            "(partition_ref IS NOT NULL AND length(trim(partition_ref)) > 0)",
            name="ck_strat_exec_cfg_partition_req",
        ),
        CheckConstraint(
            "(execution_mode NOT IN ('approval_live', 'automated_live')) OR "
            "(authorization_ref IS NOT NULL AND length(trim(authorization_ref)) > 0 "
            "AND promotion_evidence_hash IS NOT NULL AND length(promotion_evidence_hash) = 64)",
            name="ck_strat_exec_cfg_live_auth_req",
        ),
        CheckConstraint(
            "length(config_hash) = 64",
            name="ck_strat_exec_cfg_hash_len",
        ),
        CheckConstraint(
            "promotion_evidence_hash IS NULL OR length(promotion_evidence_hash) = 64",
            name="ck_strat_exec_cfg_evidence_hash_len",
        ),
        CheckConstraint(
            "NOT intraday_enabled OR intraday_min_interval_seconds >= 60",
            name="ck_strat_exec_cfg_intraday_floor",
        ),
        CheckConstraint(
            "max_concurrency >= 1 AND memory_budget_mb >= 64",
            name="ck_strat_exec_cfg_budget_bounds",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instance_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    execution_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    config_snapshot_id: Mapped[str] = mapped_column(String(128), nullable=False)
    config_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    partition_ref: Mapped[str | None] = mapped_column(String(256), nullable=True)
    intraday_enabled: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    intraday_min_interval_seconds: Mapped[int] = mapped_column(
        Integer(), nullable=False, server_default="0"
    )
    max_concurrency: Mapped[int] = mapped_column(
        Integer(), nullable=False, server_default="1"
    )
    memory_budget_mb: Mapped[int] = mapped_column(
        Integer(), nullable=False, server_default="256"
    )
    authorization_ref: Mapped[str | None] = mapped_column(String(128), nullable=True)
    promotion_evidence_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ExecutionModeAuditEventRecord(Base):
    __tablename__ = "execution_mode_audit_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_exec_mode_audit_env",
        ),
        CheckConstraint(
            "event_type IN ('mode_configured', 'mode_transitioned', 'transition_denied', "
            "'port_access_denied', 'admission_accepted', 'admission_deferred', "
            "'cache_hit', 'cache_miss')",
            name="ck_exec_mode_audit_event_type",
        ),
        CheckConstraint(
            "from_mode IS NULL OR from_mode IN ('disabled', 'backtest', 'replay', 'research', "
            "'local_simulation', 'broker_paper', 'live_shadow', "
            "'recommendation_only', 'approval_live', 'automated_live')",
            name="ck_exec_mode_audit_from_mode",
        ),
        CheckConstraint(
            "to_mode IS NULL OR to_mode IN ('disabled', 'backtest', 'replay', 'research', "
            "'local_simulation', 'broker_paper', 'live_shadow', "
            "'recommendation_only', 'approval_live', 'automated_live')",
            name="ck_exec_mode_audit_to_mode",
        ),
        Index(
            "ix_exec_mode_audit_env_strat_time",
            "environment",
            "strategy_id",
            "occurred_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    strategy_id: Mapped[str] = mapped_column(String(128), nullable=False)
    instance_id: Mapped[str] = mapped_column(String(128), nullable=False)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    from_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    to_mode: Mapped[str | None] = mapped_column(String(32), nullable=True)
    reason: Mapped[str] = mapped_column(String(256), nullable=False)
    config_snapshot_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class ExperimentCacheEntryRecord(Base):
    __tablename__ = "experiment_cache_entries"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated')",
            name="ck_exp_cache_env_nonlive",
        ),
        CheckConstraint(
            "length(cache_key) = 64 AND length(params_hash) = 64 AND length(result_hash) = 64",
            name="ck_exp_cache_hash_lens",
        ),
        CheckConstraint(
            "hit_count >= 0",
            name="ck_exp_cache_hits_nonneg",
        ),
        Index(
            "ix_exp_cache_env_strategy",
            "environment",
            "strategy_id",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    cache_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    strategy_id: Mapped[str] = mapped_column(String(128), nullable=False)
    partition_ref: Mapped[str] = mapped_column(String(256), nullable=False)
    params_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    result_payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    hit_count: Mapped[int] = mapped_column(
        BigInteger(), nullable=False, server_default="0"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_accessed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EmergencyStopRecord(Base):
    __tablename__ = "emergency_stops"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "scope IN ('global', 'research', 'simulated', 'shadow', 'live')",
            name="ck_emergency_stop_scope",
        ),
        CheckConstraint(
            "version >= 0",
            name="ck_emergency_stop_version_nonneg",
        ),
        CheckConstraint(
            "NOT active OR (reason IS NOT NULL AND length(trim(reason)) > 0)",
            name="ck_emergency_stop_active_reason",
        ),
    )

    scope: Mapped[str] = mapped_column(String(16), primary_key=True)
    active: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    triggered_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resumed_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    resumed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resume_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    version: Mapped[int] = mapped_column(
        BigInteger(), nullable=False, server_default="0"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class EmergencyStopEventRecord(Base):
    __tablename__ = "emergency_stop_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "scope IN ('global', 'research', 'simulated', 'shadow', 'live')",
            name="ck_emergency_stop_event_scope",
        ),
        CheckConstraint(
            "action IN ('triggered', 'resumed', 'resume_denied')",
            name="ck_emergency_stop_event_action",
        ),
        Index(
            "ix_emergency_stop_events_scope_created",
            "scope",
            "created_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    scope: Mapped[str] = mapped_column(String(16), nullable=False)
    action: Mapped[str] = mapped_column(String(24), nullable=False)
    reason: Mapped[str] = mapped_column(String(256), nullable=False)
    actor: Mapped[str] = mapped_column(String(128), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class IncidentRecord(Base):
    __tablename__ = "incidents"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_incident_env",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_incident_severity",
        ),
        CheckConstraint(
            "status IN ('open', 'acknowledged', 'resolved')",
            name="ck_incident_status",
        ),
        CheckConstraint(
            "remediation_action IN ('none', 'pause_research_queue', "
            "'mark_capability_degraded', 'request_worker_drain', "
            "'trigger_environment_stop')",
            name="ck_incident_remediation",
        ),
        CheckConstraint(
            "escalation_level >= 0",
            name="ck_incident_escalation_nonneg",
        ),
        CheckConstraint(
            "occurrence_count >= 1",
            name="ck_incident_occurrences_pos",
        ),
        Index(
            "ix_incidents_env_status_fp",
            "environment",
            "status",
            "fingerprint",
        ),
        Index(
            "uq_incidents_env_fp_active",
            "environment",
            "fingerprint",
            unique=True,
            sqlite_where=text("status IN ('open', 'acknowledged')"),
            postgresql_where=text("status IN ('open', 'acknowledged')"),
        ),
    )

    incident_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    category: Mapped[str] = mapped_column(String(64), nullable=False)
    component: Mapped[str] = mapped_column(String(64), nullable=False)
    error_code: Mapped[str] = mapped_column(String(64), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    impact: Mapped[str] = mapped_column(String(256), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    escalation_level: Mapped[int] = mapped_column(
        Integer(), nullable=False, server_default="0"
    )
    occurrence_count: Mapped[int] = mapped_column(
        BigInteger(), nullable=False, server_default="1"
    )
    sanitized_message: Mapped[str] = mapped_column(String(256), nullable=False)
    actionable_hint: Mapped[str] = mapped_column(String(256), nullable=False)
    remediation_action: Mapped[str] = mapped_column(
        String(32), nullable=False, server_default="none"
    )
    deep_link: Mapped[str] = mapped_column(String(256), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    alert_suppressed: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    suppression_reason: Mapped[str | None] = mapped_column(String(64), nullable=True)
    last_alerted_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    first_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    resolution_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)


class AlertPolicyRecord(Base):
    __tablename__ = "alert_policies"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_alert_policy_env",
        ),
        CheckConstraint(
            "dedupe_window_seconds >= 0 AND dedupe_window_seconds <= 86400",
            name="ck_alert_policy_dedupe_bounds",
        ),
        CheckConstraint(
            "quiet_hours_start_utc >= 0 AND quiet_hours_start_utc <= 23 "
            "AND quiet_hours_end_utc >= 0 AND quiet_hours_end_utc <= 23",
            name="ck_alert_policy_quiet_hours_bounds",
        ),
        CheckConstraint(
            "escalation_threshold_count >= 1",
            name="ck_alert_policy_escalation_pos",
        ),
        CheckConstraint(
            "heartbeat_timeout_seconds >= 10",
            name="ck_alert_policy_heartbeat_floor",
        ),
        CheckConstraint(
            "length(content_hash) = 64",
            name="ck_alert_policy_hash_len",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    dedupe_window_seconds: Mapped[int] = mapped_column(Integer(), nullable=False)
    quiet_hours_start_utc: Mapped[int] = mapped_column(Integer(), nullable=False)
    quiet_hours_end_utc: Mapped[int] = mapped_column(Integer(), nullable=False)
    escalation_threshold_count: Mapped[int] = mapped_column(Integer(), nullable=False)
    heartbeat_timeout_seconds: Mapped[int] = mapped_column(Integer(), nullable=False)
    allow_critical_during_quiet_hours: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="true"
    )
    email_enabled: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    posthog_enabled: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class HeartbeatRecord(Base):
    __tablename__ = "heartbeats"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_heartbeat_env",
        ),
        CheckConstraint(
            "expected_interval_seconds >= 5",
            name="ck_heartbeat_interval_floor",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    service_name: Mapped[str] = mapped_column(String(64), primary_key=True)
    expected_interval_seconds: Mapped[int] = mapped_column(Integer(), nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    missed_alert_sent: Mapped[bool] = mapped_column(
        Boolean(), nullable=False, server_default="false"
    )
    correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class OperationalEventRecord(Base):
    __tablename__ = "operational_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_operational_event_env",
        ),
        CheckConstraint(
            "severity IN ('info', 'warning', 'error', 'critical')",
            name="ck_operational_event_severity",
        ),
        Index(
            "ix_operational_events_env_created",
            "environment",
            "created_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False)
    severity: Mapped[str] = mapped_column(String(16), nullable=False)
    component: Mapped[str] = mapped_column(String(64), nullable=False)
    correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    summary: Mapped[str] = mapped_column(String(256), nullable=False)
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MarketDataProvider(Base):
    __tablename__ = "market_data_providers"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "tier IN ('free_baseline', 'costed_upgrade')",
            name="ck_market_data_providers_tier",
        ),
        CheckConstraint(
            "enrichment_stage IN ('discovery', 'core_reference', 'enrichment', 'research_only')",
            name="ck_market_data_providers_enrichment_stage",
        ),
        CheckConstraint(
            "priority >= 0",
            name="ck_market_data_providers_priority_nonneg",
        ),
        CheckConstraint(
            "retention_limit_days IS NULL OR retention_limit_days > 0",
            name="ck_market_data_providers_retention_pos",
        ),
    )

    provider_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    tier: Mapped[str] = mapped_column(String(32), nullable=False)
    priority: Mapped[int] = mapped_column(Integer, nullable=False)
    enrichment_stage: Mapped[str] = mapped_column(String(32), nullable=False)
    supported_classes: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    licensing_note: Mapped[str] = mapped_column(String(512), nullable=False)
    retention_limit_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    enabled: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("true")
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class Instrument(Base):
    __tablename__ = "instruments"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "instrument_class IN ('etf', 'equity', 'cash_equivalent', 'fixed_income', "
            "'mutual_fund', 'option', 'future', 'other_approved')",
            name="ck_instruments_class",
        ),
    )

    instrument_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_class: Mapped[str] = mapped_column(String(32), nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False)
    is_research_only: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default=text("false")
    )
    primary_venue_mic: Mapped[str] = mapped_column(String(4), nullable=False)
    description: Mapped[str] = mapped_column(String(512), nullable=False)
    provenance_provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class InstrumentSymbolMapping(Base):
    __tablename__ = "instrument_symbol_mappings"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="ck_instrument_symbol_mappings_range",
        ),
        CheckConstraint(
            "revision >= 1",
            name="ck_instrument_symbol_mappings_revision_pos",
        ),
        Index(
            "ix_instrument_symbol_mappings_lookup",
            "symbol",
            "venue_mic",
            "effective_from",
            "known_at",
        ),
    )

    mapping_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    venue_mic: Mapped[str] = mapped_column(String(4), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    effective_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    source_provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    revision: Mapped[int] = mapped_column(
        Integer, nullable=False, server_default=text("1")
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class InstrumentCalendarBinding(Base):
    __tablename__ = "instrument_calendar_bindings"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "settlement_cycle_days >= 0 AND settlement_cycle_days <= 10",
            name="ck_instrument_calendar_bindings_cycle",
        ),
        CheckConstraint(
            "effective_until IS NULL OR effective_until > effective_from",
            name="ck_instrument_calendar_bindings_range",
        ),
        Index(
            "ix_instrument_calendar_bindings_lookup",
            "instrument_id",
            "effective_from",
            "known_at",
        ),
    )

    binding_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    trading_calendar_id: Mapped[str] = mapped_column(String(64), nullable=False)
    settlement_calendar_id: Mapped[str] = mapped_column(String(64), nullable=False)
    bank_calendar_id: Mapped[str] = mapped_column(String(64), nullable=False)
    settlement_cycle_days: Mapped[int] = mapped_column(Integer, nullable=False)
    default_settlement_cutoff_local: Mapped[str | None] = mapped_column(
        String(5), nullable=True
    )
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    effective_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)


class CalendarSnapshot(Base):
    __tablename__ = "calendar_snapshots"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        UniqueConstraint("content_hash", name="uq_calendar_snapshots_content_hash"),
        CheckConstraint(
            "calendar_kind IN ('trading', 'settlement', 'bank', 'exceptional_override')",
            name="ck_calendar_snapshots_kind",
        ),
        CheckConstraint(
            "tier IN ('exceptional_override', 'declarative_pack', 'python_adapter')",
            name="ck_calendar_snapshots_tier",
        ),
        CheckConstraint(
            "effective_until >= effective_from",
            name="ck_calendar_snapshots_range",
        ),
        Index(
            "ix_calendar_snapshots_lookup",
            "calendar_id",
            "calendar_kind",
            "effective_from",
            "effective_until",
        ),
    )

    snapshot_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    calendar_id: Mapped[str] = mapped_column(String(64), nullable=False)
    calendar_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    tier: Mapped[str] = mapped_column(String(32), nullable=False)
    tier_id: Mapped[str] = mapped_column(String(128), nullable=False)
    timezone: Mapped[str] = mapped_column(String(64), nullable=False)
    effective_from: Mapped[date] = mapped_column(Date, nullable=False)
    effective_until: Mapped[date] = mapped_column(Date, nullable=False)
    provenance_source: Mapped[str] = mapped_column(String(256), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MarketEventCalendar(Base):
    __tablename__ = "market_event_calendar"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "event_kind IN ('macro_release', 'dividend_ex_date', 'dividend_pay_date', "
            "'corporate_action', 'rebalance_window', 'trading_halt', "
            "'exchange_early_close', 'settlement_holiday', 'bank_holiday', 'custom')",
            name="ck_market_event_calendar_kind",
        ),
        Index(
            "ix_market_event_calendar_lookup",
            "local_date",
            "event_kind",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    title: Mapped[str] = mapped_column(String(256), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    local_date: Mapped[date] = mapped_column(Date, nullable=False)
    instrument_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=True,
    )
    calendar_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    source_provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    provenance_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    metadata_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )


class PriceRetentionPolicy(Base):
    __tablename__ = "price_retention_policies"
    __table_args__: tuple[Index, ...] = (
        Index(
            "ix_price_retention_policies_lookup",
            "provider_id",
            "effective_from",
            "known_at",
        ),
    )

    policy_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    retention_limit_days: Mapped[int | None] = mapped_column(Integer, nullable=True)
    export_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    redistribution_allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    effective_from: Mapped[str] = mapped_column(String(10), nullable=False)
    effective_until: Mapped[str | None] = mapped_column(String(10), nullable=True)
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PriceDataset(Base):
    __tablename__ = "price_datasets"

    dataset_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    intraday_justification: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    min_session_date: Mapped[str] = mapped_column(String(10), nullable=False)
    max_session_date: Mapped[str] = mapped_column(String(10), nullable=False)
    partition_key: Mapped[str] = mapped_column(String(16), nullable=False)
    parquet_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PriceBar(Base):
    __tablename__ = "price_bars"
    __table_args__: tuple[UniqueConstraint | Index, ...] = (
        UniqueConstraint(
            "dataset_id",
            "instrument_id",
            "granularity",
            "session_date",
            "venue_mic",
            name="uq_price_bars_dataset_key",
        ),
        Index(
            "ix_price_bars_lookup",
            "instrument_id",
            "granularity",
            "session_date",
            "known_at",
        ),
        Index(
            "ix_price_bars_partition_year",
            "partition_year",
            "instrument_id",
        ),
    )

    bar_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    dataset_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("price_datasets.dataset_id", ondelete="RESTRICT"),
        nullable=False,
    )
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    venue_mic: Mapped[str] = mapped_column(String(4), nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    session_date: Mapped[str] = mapped_column(String(10), nullable=False)
    open_str: Mapped[str] = mapped_column(String(48), nullable=False)
    high_str: Mapped[str] = mapped_column(String(48), nullable=False)
    low_str: Mapped[str] = mapped_column(String(48), nullable=False)
    close_str: Mapped[str] = mapped_column(String(48), nullable=False)
    volume_str: Mapped[str] = mapped_column(String(48), nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False)
    bar_timestamp_utc: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    is_synthetic: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    partition_year: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PriceCorporateAction(Base):
    __tablename__ = "price_corporate_actions"

    action_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    action_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    ex_date: Mapped[str] = mapped_column(String(10), nullable=False)
    ratio_num_str: Mapped[str | None] = mapped_column(String(48), nullable=True)
    ratio_den_str: Mapped[str | None] = mapped_column(String(48), nullable=True)
    cash_amount_str: Mapped[str | None] = mapped_column(String(48), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    content_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PriceAdjustmentFactor(Base):
    __tablename__ = "price_adjustment_factors"
    __table_args__: tuple[UniqueConstraint, ...] = (
        UniqueConstraint(
            "instrument_id",
            "adjustment_version",
            "session_date",
            name="uq_price_adjustment_factors_key",
        ),
    )

    factor_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    adjustment_version: Mapped[str] = mapped_column(String(64), nullable=False)
    session_date: Mapped[str] = mapped_column(String(10), nullable=False)
    basis_date: Mapped[str] = mapped_column(String(10), nullable=False)
    split_factor_str: Mapped[str] = mapped_column(String(48), nullable=False)
    total_return_factor_str: Mapped[str] = mapped_column(String(48), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PriceProxyLink(Base):
    __tablename__ = "price_proxy_links"

    proxy_link_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    proxy_instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    effective_from: Mapped[str] = mapped_column(String(10), nullable=False)
    effective_until: Mapped[str] = mapped_column(String(10), nullable=False)
    scale_factor_str: Mapped[str] = mapped_column(String(48), nullable=False)
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PriceConflict(Base):
    __tablename__ = "price_conflicts"
    __table_args__: tuple[UniqueConstraint | Index, ...] = (
        UniqueConstraint(
            "existing_bar_id",
            "candidate_bar_id",
            name="uq_price_conflicts_pair",
        ),
        Index(
            "ix_price_conflicts_instrument_id",
            "instrument_id",
            "session_date",
        ),
        Index(
            "ix_price_conflicts_candidate_bar_id",
            "candidate_bar_id",
        ),
    )

    conflict_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    existing_bar_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("price_bars.bar_id", ondelete="RESTRICT"),
        nullable=False,
    )
    candidate_bar_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("price_bars.bar_id", ondelete="RESTRICT"),
        nullable=False,
    )
    session_date: Mapped[str] = mapped_column(String(10), nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    venue_mic: Mapped[str] = mapped_column(String(4), nullable=False)
    diff_json: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    detected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    resolution_status: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        default="unresolved",
        server_default=text("'unresolved'"),
    )


class PriceOverride(Base):
    __tablename__ = "price_overrides"
    __table_args__: tuple[Index, ...] = (
        Index("ix_price_overrides_target_bar_id", "target_bar_id"),
        Index("ix_price_overrides_target_conflict_id", "target_conflict_id"),
        Index("ix_price_overrides_reverses_override_id", "reverses_override_id"),
    )

    override_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        nullable=False,
    )
    target_bar_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("price_bars.bar_id", ondelete="RESTRICT"),
        nullable=True,
    )
    target_conflict_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("price_conflicts.conflict_id", ondelete="RESTRICT"),
        nullable=True,
    )
    reverses_override_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("price_overrides.override_id", ondelete="RESTRICT"),
        nullable=True,
    )
    override_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    replacement_payload_json: Mapped[dict[str, object] | None] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=True
    )
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    author: Mapped[str] = mapped_column(String(128), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class PriceQuarantineRecord(Base):
    __tablename__ = "price_quarantine_records"

    quarantine_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    detail: Mapped[str] = mapped_column(String(1024), nullable=False)
    payload_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    quarantined_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class PriceIngestionRun(Base):
    __tablename__ = "price_ingestion_runs"

    run_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    idempotency_key: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False
    )
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("market_data_providers.provider_id", ondelete="RESTRICT"),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey("data_manifests.manifest_hash", ondelete="RESTRICT"),
        nullable=False,
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    granularity: Mapped[str] = mapped_column(String(16), nullable=False)
    start_date: Mapped[str] = mapped_column(String(10), nullable=False)
    end_date: Mapped[str] = mapped_column(String(10), nullable=False)
    chunks_total: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    chunks_completed: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    bars_ingested: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    conflicts_detected: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    quarantined_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class PriceIngestionCheckpoint(Base):
    __tablename__ = "price_ingestion_checkpoints"

    run_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("price_ingestion_runs.run_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("instruments.instrument_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    chunk_key: Mapped[str] = mapped_column(String(64), primary_key=True)
    chunk_start_date: Mapped[str] = mapped_column(String(10), nullable=False)
    chunk_end_date: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    dataset_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("price_datasets.dataset_id", ondelete="RESTRICT"),
        nullable=True,
    )
    bars_written: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    content_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class HoldingsSnapshot(Base):
    __tablename__ = "holdings_snapshots"
    __table_args__: tuple[CheckConstraint | UniqueConstraint | Index, ...] = (
        CheckConstraint("entry_count >= 0", name="ck_holdings_snapshots_entry_count"),
        UniqueConstraint(
            "parent_instrument_id",
            "provider_id",
            "as_of_date",
            "content_hash",
            name="uq_holdings_snapshots_natural_key",
        ),
        Index(
            "ix_holdings_snapshots_lookup",
            "parent_instrument_id",
            "as_of_date",
            "known_at",
        ),
    )

    snapshot_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    parent_instrument_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "instruments.instrument_id",
            name="fk_holdings_snapshots_parent_instrument_id",
        ),
        nullable=False,
    )
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "market_data_providers.provider_id",
            name="fk_holdings_snapshots_provider_id",
        ),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "data_manifests.manifest_hash",
            name="fk_holdings_snapshots_manifest_hash",
        ),
        nullable=False,
    )
    as_of_date: Mapped[str] = mapped_column(String(10), nullable=False)
    disclosure_source: Mapped[str] = mapped_column(String(128), nullable=False)
    reported_total_weight_str: Mapped[str] = mapped_column(String(64), nullable=False)
    disclosed_weight_str: Mapped[str] = mapped_column(String(64), nullable=False)
    unknown_weight_str: Mapped[str] = mapped_column(String(64), nullable=False)
    entry_count: Mapped[int] = mapped_column(Integer, nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class HoldingsEntry(Base):
    __tablename__ = "holdings_entries"
    __table_args__: tuple[UniqueConstraint | Index, ...] = (
        UniqueConstraint(
            "snapshot_id",
            "child_instrument_id",
            name="uq_holdings_entries_snapshot_child",
        ),
        Index("ix_holdings_entries_child", "child_instrument_id"),
    )

    entry_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    snapshot_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "holdings_snapshots.snapshot_id",
            name="fk_holdings_entries_snapshot_id",
        ),
        nullable=False,
    )
    child_instrument_id: Mapped[str] = mapped_column(String(128), nullable=False)
    child_is_registered: Mapped[bool] = mapped_column(Boolean, nullable=False)
    weight_str: Mapped[str] = mapped_column(String(64), nullable=False)
    asset_class: Mapped[str | None] = mapped_column(String(64), nullable=True)
    sector: Mapped[str | None] = mapped_column(String(64), nullable=True)
    region: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MacroSeriesDefinition(Base):
    __tablename__ = "macro_series_definitions"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "series_kind IN ('economic_indicator', 'yield_curve_point', 'credit_spread', 'financing_rate')",
            name="ck_macro_series_definitions_kind",
        ),
        CheckConstraint(
            "frequency IN ('daily', 'weekly', 'monthly', 'quarterly', 'annual', 'event_driven')",
            name="ck_macro_series_definitions_frequency",
        ),
        CheckConstraint(
            "tenor_months IS NULL OR tenor_months > 0",
            name="ck_macro_series_definitions_tenor_positive",
        ),
        CheckConstraint(
            "series_kind <> 'yield_curve_point' OR tenor_months IS NOT NULL",
            name="ck_macro_series_definitions_yc_requires_tenor",
        ),
        Index("ix_macro_series_definitions_kind", "series_kind"),
    )

    series_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    series_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    unit: Mapped[str] = mapped_column(String(64), nullable=False)
    frequency: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "market_data_providers.provider_id",
            name="fk_macro_series_definitions_provider_id",
        ),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "data_manifests.manifest_hash",
            name="fk_macro_series_definitions_manifest_hash",
        ),
        nullable=False,
    )
    tenor_months: Mapped[int | None] = mapped_column(Integer, nullable=True)
    reference_series_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    currency: Mapped[str | None] = mapped_column(String(16), nullable=True)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MacroObservation(Base):
    __tablename__ = "macro_observations"
    __table_args__: tuple[CheckConstraint | UniqueConstraint | Index, ...] = (
        CheckConstraint(
            "revision_number >= 1",
            name="ck_macro_observations_revision_positive",
        ),
        CheckConstraint(
            "release_kind IN ('first_release', 'revised')",
            name="ck_macro_observations_release_kind",
        ),
        UniqueConstraint(
            "series_id",
            "observation_period",
            "revision_number",
            "provider_id",
            "content_hash",
            name="uq_macro_observations_natural_key",
        ),
        Index(
            "ix_macro_observations_lookup",
            "series_id",
            "observation_period",
            "known_at",
        ),
        Index("ix_macro_observations_partition_year", "partition_year"),
    )

    observation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    series_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "macro_series_definitions.series_id",
            name="fk_macro_observations_series_id",
        ),
        nullable=False,
    )
    provider_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "market_data_providers.provider_id",
            name="fk_macro_observations_provider_id",
        ),
        nullable=False,
    )
    manifest_hash: Mapped[str] = mapped_column(
        String(64),
        ForeignKey(
            "data_manifests.manifest_hash",
            name="fk_macro_observations_manifest_hash",
        ),
        nullable=False,
    )
    observation_period: Mapped[str] = mapped_column(String(32), nullable=False)
    value_str: Mapped[str] = mapped_column(String(64), nullable=False)
    revision_number: Mapped[int] = mapped_column(Integer, nullable=False)
    release_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    effective_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    published_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    known_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    is_synthetic: Mapped[bool] = mapped_column(Boolean, nullable=False)
    partition_year: Mapped[int] = mapped_column(Integer, nullable=False)
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class OwnerAccountRecord(Base):
    __tablename__ = "owner_accounts"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "singleton_key = 'owner'",
            name="ck_owner_accounts_singleton",
        ),
        CheckConstraint(
            "reauth_window_seconds >= 30 AND reauth_window_seconds <= 3600",
            name="ck_owner_accounts_reauth_window",
        ),
        CheckConstraint(
            "failed_attempts >= 0",
            name="ck_owner_accounts_failed_attempts_nonneg",
        ),
    )

    singleton_key: Mapped[str] = mapped_column(String(16), primary_key=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    auth_required: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    reauth_window_seconds: Mapped[int] = mapped_column(
        Integer, nullable=False, default=300
    )
    failed_attempts: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    locked_until: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    bootstrap_completed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class OwnerRecoveryCodeRecord(Base):
    __tablename__ = "owner_recovery_codes"

    code_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    code_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class AuthSessionRecord(Base):
    __tablename__ = "auth_sessions"
    __table_args__: tuple[Index, ...] = (
        Index("ix_auth_sessions_active", "revoked_at", "expires_at"),
    )

    session_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    client_label: Mapped[str] = mapped_column(String(128), nullable=False)
    is_remote: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reauthenticated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class MachineIdentityRecord(Base):
    __tablename__ = "machine_identities"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_machine_identities_env",
        ),
        Index("ix_machine_identities_env_revoked", "environment", "revoked_at"),
    )

    identity_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    token_hash: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    scopes_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    last_used_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class VaultSecretRecord(Base):
    __tablename__ = "vault_secrets"
    __table_args__: tuple[CheckConstraint | UniqueConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_vault_secrets_env",
        ),
        CheckConstraint(
            "status IN ('active', 'rotated', 'revoked')",
            name="ck_vault_secrets_status",
        ),
        CheckConstraint(
            "key_version >= 1",
            name="ck_vault_secrets_key_version_pos",
        ),
        UniqueConstraint(
            "name",
            "environment",
            "key_version",
            name="uq_vault_secrets_name_env_version",
        ),
        Index("ix_vault_secrets_env_status", "environment", "status"),
    )

    secret_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    purpose: Mapped[str] = mapped_column(String(64), nullable=False)
    key_version: Mapped[int] = mapped_column(Integer, nullable=False)
    nonce_b64: Mapped[str] = mapped_column(String(64), nullable=False)
    ciphertext_b64: Mapped[str] = mapped_column(String(4096), nullable=False)
    aad_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    rotated_from_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    revoked_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SecurityLockdownRecord(Base):
    __tablename__ = "security_lockdowns"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "lockdown_key = 'global'",
            name="ck_security_lockdowns_key",
        ),
    )

    lockdown_key: Mapped[str] = mapped_column(String(16), primary_key=True)
    active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    reason: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    triggered_by: Mapped[str] = mapped_column(String(128), nullable=False, default="")
    triggered_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cleared_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    cleared_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SecurityAuditEventRecord(Base):
    __tablename__ = "security_audit_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_security_audit_events_env",
        ),
        CheckConstraint(
            "outcome IN ('allowed', 'denied', 'recorded')",
            name="ck_security_audit_events_outcome",
        ),
        Index(
            "ix_security_audit_events_type_created",
            "event_type",
            "created_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    redacted_metadata_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    correlation_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BackupPolicyRecord(Base):
    __tablename__ = "backup_policies"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_backup_policies_env",
        ),
        CheckConstraint(
            "cipher_suite IN ('aes-256-gcm', 'chacha20-poly1305')",
            name="ck_backup_policies_cipher",
        ),
        CheckConstraint(
            "chunk_size_bytes >= 1024 AND chunk_size_bytes <= 16777216",
            name="ck_backup_policies_chunk_size",
        ),
        CheckConstraint(
            "retention_days >= 1 AND retention_days <= 3650",
            name="ck_backup_policies_retention",
        ),
        CheckConstraint(
            "rpo_tier IN ('standard', 'enhanced', 'pitr')",
            name="ck_backup_policies_rpo_tier",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    cipher_suite: Mapped[str] = mapped_column(String(32), nullable=False)
    chunk_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False)
    rpo_tier: Mapped[str] = mapped_column(String(16), nullable=False)
    wal_enabled: Mapped[bool] = mapped_column(Boolean, nullable=False)
    file_mounts_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    destinations_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class BackupRecord(Base):
    __tablename__ = "backup_records"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_backup_records_env",
        ),
        CheckConstraint(
            "status IN ('created', 'verified', 'failed', 'rotated')",
            name="ck_backup_records_status",
        ),
        CheckConstraint(
            "cipher_suite IN ('aes-256-gcm', 'chacha20-poly1305')",
            name="ck_backup_records_cipher",
        ),
        CheckConstraint(
            "rpo_tier IN ('standard', 'enhanced', 'pitr')",
            name="ck_backup_records_rpo_tier",
        ),
        CheckConstraint(
            "chunk_count >= 1",
            name="ck_backup_records_chunk_count_pos",
        ),
        Index("ix_backup_records_env_created", "environment", "created_at"),
    )

    backup_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    cipher_suite: Mapped[str] = mapped_column(String(32), nullable=False)
    kek_id: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_revision: Mapped[str] = mapped_column(String(32), nullable=False)
    content_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    ciphertext_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, nullable=False)
    chunk_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    manifest_hmac: Mapped[str] = mapped_column(String(64), nullable=False)
    wrapped_dek_b64: Mapped[str] = mapped_column(String(512), nullable=False)
    wrap_nonce_b64: Mapped[str] = mapped_column(String(64), nullable=False)
    nonce_prefix_b64: Mapped[str] = mapped_column(String(32), nullable=False)
    rpo_tier: Mapped[str] = mapped_column(String(16), nullable=False)
    wal_lsn: Mapped[str | None] = mapped_column(String(64), nullable=True)
    wal_segment: Mapped[str | None] = mapped_column(String(128), nullable=True)
    components_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    destination_statuses_json: Mapped[list[dict[str, object]]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    source_host: Mapped[str] = mapped_column(String(128), nullable=False)
    bundle_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    verified_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class RestoreDrillRecord(Base):
    __tablename__ = "restore_drills"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "source_environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_restore_drills_source_env",
        ),
        CheckConstraint(
            "target_environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_restore_drills_target_env",
        ),
        CheckConstraint(
            "status IN ('completed', 'failed', 'reconciled')",
            name="ck_restore_drills_status",
        ),
        Index(
            "ix_restore_drills_target_started",
            "target_environment",
            "started_at",
        ),
        Index(
            "ix_restore_drills_backup_id",
            "backup_id",
        ),
    )

    drill_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    backup_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("backup_records.backup_id", ondelete="RESTRICT"),
        nullable=False,
    )
    source_environment: Mapped[str] = mapped_column(String(16), nullable=False)
    target_environment: Mapped[str] = mapped_column(String(16), nullable=False)
    isolated_target: Mapped[bool] = mapped_column(Boolean, nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    manifest_verified: Mapped[bool] = mapped_column(Boolean, nullable=False)
    integrity_passed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    analytics_deferred_until_verified: Mapped[bool] = mapped_column(
        Boolean, nullable=False
    )
    reconciliation_required: Mapped[bool] = mapped_column(Boolean, nullable=False)
    safe_workflows_resumed_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    unsafe_workflows_held_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    failure_reason: Mapped[str | None] = mapped_column(String(256), nullable=True)
    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    completed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    reconciled_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class RecoveryGateRecord(Base):
    __tablename__ = "recovery_gates"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_recovery_gates_env",
        ),
        CheckConstraint(
            "status IN ('open', 'reconciliation_required', 'draining', 'migrating')",
            name="ck_recovery_gates_status",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    reason: Mapped[str] = mapped_column(String(256), nullable=False)
    backup_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    drill_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    updated_by: Mapped[str] = mapped_column(String(128), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class HostOwnershipLeaseRecord(Base):
    __tablename__ = "host_ownership_leases"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_host_ownership_leases_env",
        ),
        CheckConstraint(
            "lease_status IN ('active', 'handed_over', 'released')",
            name="ck_host_ownership_leases_status",
        ),
        CheckConstraint(
            "fencing_token >= 1",
            name="ck_host_ownership_leases_token_pos",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    owner_host_id: Mapped[str] = mapped_column(String(128), nullable=False)
    fencing_token: Mapped[int] = mapped_column(Integer, nullable=False)
    lease_status: Mapped[str] = mapped_column(String(16), nullable=False)
    handover_approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    acquired_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class DeploymentGateRecord(Base):
    __tablename__ = "deployment_gates"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_deployment_gates_env",
        ),
        CheckConstraint(
            "status IN ('pending', 'drained', 'approved', 'rejected')",
            name="ck_deployment_gates_status",
        ),
        Index("ix_deployment_gates_env_created", "environment", "created_at"),
    )

    gate_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    image_version: Mapped[str] = mapped_column(String(64), nullable=False)
    architectures_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    schema_revision: Mapped[str] = mapped_column(String(32), nullable=False)
    drain_completed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    rollback_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    rollback_backup_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approval_phrase: Mapped[str | None] = mapped_column(String(128), nullable=True)
    approved_by: Mapped[str | None] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    approved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class RecoveryAuditEventRecord(Base):
    __tablename__ = "recovery_audit_events"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live', 'system')",
            name="ck_recovery_audit_events_env",
        ),
        CheckConstraint(
            "outcome IN ('allowed', 'denied', 'recorded')",
            name="ck_recovery_audit_events_outcome",
        ),
        Index(
            "ix_recovery_audit_events_env_created",
            "environment",
            "created_at",
        ),
    )

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_id: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    outcome: Mapped[str] = mapped_column(String(16), nullable=False)
    reason_code: Mapped[str] = mapped_column(String(64), nullable=False)
    redacted_metadata_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SimBrokerAccountRecord(Base):
    __tablename__ = "sim_broker_accounts"

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    cash_balance: Mapped[str] = mapped_column(String(64), nullable=False)
    seed: Mapped[int] = mapped_column(BigInteger, nullable=False)
    checkpoint_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    sequence_no: Mapped[int] = mapped_column(
        BigInteger, nullable=False, server_default="0"
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SimOrderRecord(Base):
    __tablename__ = "sim_orders"
    __table_args__: tuple[UniqueConstraint, ...] = (
        UniqueConstraint(
            "environment",
            "client_order_id",
            name="uq_sim_orders_env_client_order_id",
        ),
    )

    order_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sleeve_id: Mapped[str] = mapped_column(String(128), nullable=False)
    decision_id: Mapped[str] = mapped_column(String(128), nullable=False)
    client_order_id: Mapped[str] = mapped_column(String(128), nullable=False)
    instrument_id: Mapped[str] = mapped_column(String(128), nullable=False)
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    side: Mapped[str] = mapped_column(String(8), nullable=False)
    order_type: Mapped[str] = mapped_column(String(16), nullable=False)
    time_in_force: Mapped[str] = mapped_column(String(8), nullable=False)
    ordered_qty: Mapped[str] = mapped_column(String(64), nullable=False)
    filled_qty: Mapped[str] = mapped_column(String(64), nullable=False)
    remaining_qty: Mapped[str] = mapped_column(String(64), nullable=False)
    limit_price: Mapped[str | None] = mapped_column(String(64), nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    provider_template_id: Mapped[str] = mapped_column(String(64), nullable=False)
    predicted_cost_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    realized_cost_json: Mapped[dict[str, object] | None] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=True
    )
    depends_on_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    lease_scope_key: Mapped[str | None] = mapped_column(String(128), nullable=True)
    fencing_token: Mapped[int | None] = mapped_column(BigInteger, nullable=True)
    submission_unknown: Mapped[bool] = mapped_column(
        Boolean, nullable=False, server_default="false"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SimFillRecord(Base):
    __tablename__ = "sim_fills"
    __table_args__: tuple[UniqueConstraint | Index, ...] = (
        UniqueConstraint(
            "environment",
            "idempotency_key",
            name="uq_sim_fills_env_idempotency_key",
        ),
        Index("ix_sim_fills_order_id", "order_id"),
    )

    fill_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("sim_orders.order_id", ondelete="RESTRICT"),
        nullable=False,
    )
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    sequence_no: Mapped[int] = mapped_column(BigInteger, nullable=False)
    quantity: Mapped[str] = mapped_column(String(64), nullable=False)
    price: Mapped[str] = mapped_column(String(64), nullable=False)
    fee: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    executed_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    idempotency_key: Mapped[str] = mapped_column(String(256), nullable=False)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )


class SimCancelRequestRecord(Base):
    __tablename__ = "sim_cancel_requests"
    __table_args__: tuple[Index, ...] = (
        Index("ix_sim_cancel_requests_order_id", "order_id"),
    )

    cancel_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    order_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("sim_orders.order_id", ondelete="RESTRICT"),
        nullable=False,
    )
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    confirmed_filled_qty: Mapped[str] = mapped_column(String(64), nullable=False)
    canceled_remainder_qty: Mapped[str] = mapped_column(String(64), nullable=False)
    detail_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    requested_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    resolved_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class SimEventRecord(Base):
    __tablename__ = "sim_events"

    event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    order_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    event_type: Mapped[str] = mapped_column(String(64), nullable=False)
    sequence_no: Mapped[int] = mapped_column(BigInteger, nullable=False)
    detail_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class HouseholdOwnerRecord(Base):
    __tablename__ = "household_owners"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        CheckConstraint(
            "visibility IN ('visible', 'masked', 'hidden')",
            name="ck_household_owners_visibility",
        ),
    )

    owner_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    display_label: Mapped[str] = mapped_column(String(128), nullable=False)
    relationship: Mapped[str] = mapped_column(String(64), nullable=False)
    visibility: Mapped[str] = mapped_column(String(16), nullable=False)
    is_primary: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class AccountGroupRecord(Base):
    __tablename__ = "account_groups"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        CheckConstraint(
            "default_environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_account_groups_environment",
        ),
    )

    group_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    read_only_constraint: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    default_environment: Mapped[str] = mapped_column(String(16), nullable=False)
    description: Mapped[str] = mapped_column(
        String(512), nullable=False, default="", server_default=text("''")
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class AccountRecord(Base):
    __tablename__ = "accounts"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        CheckConstraint(
            "permission_level IN ('read_only', 'observation_only', 'paper_simulation')",
            name="ck_accounts_permission_level",
        ),
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_accounts_environment",
        ),
        CheckConstraint(
            "history_completeness IN ('complete', 'partial', 'missing_gap', 'unverified')",
            name="ck_accounts_history_completeness",
        ),
        CheckConstraint(
            "(permission_level = 'read_only' AND read_only = true) "
            "OR (permission_level = 'observation_only' AND read_only = true) "
            "OR (permission_level = 'paper_simulation')",
            name="ck_accounts_readonly_invariant",
        ),
        Index("ix_accounts_owner_id", "owner_id"),
        Index("ix_accounts_group_id", "group_id"),
    )

    account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    owner_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("household_owners.owner_id", ondelete="RESTRICT"),
        nullable=False,
    )
    group_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("account_groups.group_id", ondelete="SET NULL"),
        nullable=True,
    )
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    label: Mapped[str] = mapped_column(String(128), nullable=False)
    tax_type_id: Mapped[str] = mapped_column(String(64), nullable=False)
    permission_level: Mapped[str] = mapped_column(String(32), nullable=False)
    read_only: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=True, server_default=text("true")
    )
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    base_currency: Mapped[str] = mapped_column(String(8), nullable=False)
    history_completeness: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="unverified",
        server_default=text("'unverified'"),
    )
    last_synced_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class OnboardingDraftRecord(Base):
    __tablename__ = "onboarding_drafts"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        CheckConstraint(
            "status IN ('in_progress', 'completed', 'discarded')",
            name="ck_onboarding_drafts_status",
        ),
    )

    draft_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    schema_id: Mapped[str] = mapped_column(String(64), nullable=False)
    schema_version: Mapped[str] = mapped_column(String(32), nullable=False)
    schema_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    current_step_id: Mapped[str] = mapped_column(String(64), nullable=False)
    completed_step_ids_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    draft_values_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class AccountImportBatchRecord(Base):
    __tablename__ = "account_import_batches"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        CheckConstraint(
            "format IN ('csv', 'xlsx', 'json', 'ofx')",
            name="ck_account_import_batches_format",
        ),
        CheckConstraint(
            "status IN ('previewed', 'committed', 'discarded')",
            name="ck_account_import_batches_status",
        ),
        Index("ix_account_import_batches_account_id", "account_id"),
    )

    import_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("accounts.account_id", ondelete="RESTRICT"),
        nullable=False,
    )
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    filename: Mapped[str] = mapped_column(String(256), nullable=False)
    file_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    total_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    new_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicate_in_batch_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    duplicate_existing_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    invalid_rows: Mapped[int] = mapped_column(Integer, nullable=False)
    preview_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    committed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )


class AccountPositionRecord(Base):
    __tablename__ = "account_positions"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        UniqueConstraint("account_id", "symbol", name="uq_account_positions_acct_sym"),
        Index("ix_account_positions_account_id", "account_id"),
        Index("ix_account_positions_source_import_id", "source_import_id"),
    )

    position_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("accounts.account_id", ondelete="RESTRICT"),
        nullable=False,
    )
    symbol: Mapped[str] = mapped_column(String(32), nullable=False)
    quantity: Mapped[str] = mapped_column(String(64), nullable=False)
    cost_basis: Mapped[str | None] = mapped_column(String(64), nullable=True)
    market_value: Mapped[str | None] = mapped_column(String(64), nullable=True)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    as_of_date: Mapped[str] = mapped_column(String(32), nullable=False)
    source_import_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("account_import_batches.import_id", ondelete="SET NULL"),
        nullable=True,
    )
    freshness_status: Mapped[str] = mapped_column(String(24), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class AccountTransactionRecord(Base):
    __tablename__ = "account_transactions"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        UniqueConstraint(
            "account_id", "fingerprint", name="uq_account_transactions_acct_fp"
        ),
        CheckConstraint(
            "tx_kind IN ('buy', 'sell', 'dividend', 'deposit', 'withdrawal', 'fee', 'adjustment')",
            name="ck_account_transactions_kind",
        ),
        CheckConstraint(
            "completeness_flag IN ('complete', 'partial', 'missing_gap', 'unverified')",
            name="ck_account_transactions_completeness",
        ),
        Index("ix_account_transactions_account_id", "account_id"),
        Index("ix_account_transactions_source_import_id", "source_import_id"),
    )

    transaction_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("accounts.account_id", ondelete="RESTRICT"),
        nullable=False,
    )
    fingerprint: Mapped[str] = mapped_column(String(64), nullable=False)
    tx_kind: Mapped[str] = mapped_column(String(24), nullable=False)
    symbol: Mapped[str | None] = mapped_column(String(32), nullable=True)
    quantity: Mapped[str] = mapped_column(String(64), nullable=False)
    price: Mapped[str | None] = mapped_column(String(64), nullable=True)
    amount: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), nullable=False)
    trade_date: Mapped[str] = mapped_column(String(32), nullable=False)
    external_tx_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    source_import_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("account_import_batches.import_id", ondelete="SET NULL"),
        nullable=True,
    )
    completeness_flag: Mapped[str] = mapped_column(
        String(24),
        nullable=False,
        default="unverified",
        server_default=text("'unverified'"),
    )
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ProviderAdapterPinRecord(Base):
    __tablename__ = "provider_adapter_pins"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        UniqueConstraint(
            "account_id", "provider_id", name="uq_provider_adapter_pins_acct_prov"
        ),
        Index("ix_provider_adapter_pins_account_id", "account_id"),
    )

    pin_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("accounts.account_id", ondelete="RESTRICT"),
        nullable=False,
    )
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    pinned_version: Mapped[str] = mapped_column(String(32), nullable=False)
    template_pack_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    pinned_by: Mapped[str] = mapped_column(
        String(128),
        nullable=False,
        default="operator",
        server_default=text("'operator'"),
    )
    fixture_replay_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    pinned_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class ProviderAccountHealthRecord(Base):
    __tablename__ = "provider_account_health"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        CheckConstraint(
            "rate_limit_used >= 0", name="ck_provider_account_health_rate_used_nonneg"
        ),
    )

    account_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("accounts.account_id", ondelete="RESTRICT"),
        primary_key=True,
    )
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    outage_active: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    outage_reason: Mapped[str | None] = mapped_column(String(512), nullable=True)
    last_lots_as_of: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    stale_analytics: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    revoked_operations_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    rate_limit_used: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default=text("0")
    )
    rate_limit_window_start: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class ProviderPolicyEvaluationRecord(Base):
    __tablename__ = "provider_policy_evaluations"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        CheckConstraint(
            "operation IN ('read_positions', 'read_lots', 'read_balances', 'submit_order', "
            "'cancel_order', 'liquidate', 'bank_transfer', 'deposit', 'withdraw', 'margin_borrow')",
            name="ck_provider_policy_eval_operation",
        ),
        CheckConstraint(
            "decision_type IN ('rebalance', 'tax_lot_selection', 'reporting', 'risk_check')",
            name="ck_provider_policy_eval_decision_type",
        ),
        Index("ix_provider_policy_evaluations_account_id", "account_id"),
        Index("ix_provider_policy_evaluations_evaluated_at", "evaluated_at"),
    )

    evaluation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    account_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("accounts.account_id", ondelete="RESTRICT"),
        nullable=False,
    )
    provider_id: Mapped[str] = mapped_column(String(64), nullable=False)
    template_version: Mapped[str] = mapped_column(String(32), nullable=False)
    pinned_version: Mapped[str | None] = mapped_column(String(32), nullable=True)
    operation: Mapped[str] = mapped_column(String(32), nullable=False)
    decision_type: Mapped[str] = mapped_column(String(32), nullable=False)
    allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    stale_analytics: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default=text("false")
    )
    refusal_codes_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    reasons_json: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    manual_fallback_guidance: Mapped[str | None] = mapped_column(
        String(512), nullable=True
    )
    sanitized_payload_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class CapabilityGateEvaluationRecord(Base):
    __tablename__ = "capability_gate_evaluations"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "execution_mode IN ('disabled', 'backtest', 'replay', 'research', "
            "'local_simulation', 'broker_paper', 'live_shadow', "
            "'recommendation_only', 'approval_live', 'automated_live')",
            name="ck_capability_gate_eval_execution_mode",
        ),
        Index("ix_capability_gate_evaluations_decision_id", "decision_id"),
        Index("ix_capability_gate_evaluations_evaluated_at", "evaluated_at"),
    )

    evaluation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    decision_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    execution_mode: Mapped[str] = mapped_column(String(32), nullable=False)
    manifest_version: Mapped[str] = mapped_column(String(64), nullable=False)
    compliance_policy_version: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    compliance_policy_hash: Mapped[str | None] = mapped_column(
        String(64), nullable=True
    )
    allowed: Mapped[bool] = mapped_column(Boolean, nullable=False)
    refusal_codes_json: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    reasons_json: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
        default=list,
        server_default=text("'[]'"),
    )
    evaluated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class AllocationTemplateRecord(Base):
    __tablename__ = "allocation_templates"
    __table_args__: tuple[CheckConstraint | UniqueConstraint | Index, ...] = (
        CheckConstraint(
            "format IN ('toml', 'json', 'yaml')",
            name="ck_allocation_templates_format",
        ),
        UniqueConstraint(
            "template_id",
            "version",
            name="uq_allocation_templates_template_version",
        ),
        Index("ix_allocation_templates_template_id", "template_id"),
        Index("ix_allocation_templates_content_hash", "content_hash"),
    )

    id: Mapped[str] = mapped_column(String(128), primary_key=True)
    template_id: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(256), nullable=False)
    format: Mapped[str] = mapped_column(String(16), nullable=False)
    raw_source: Mapped[str] = mapped_column(Text, nullable=False)
    compiled_json: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    cloned_from_template_id: Mapped[str | None] = mapped_column(
        String(128), nullable=True
    )
    cloned_from_version: Mapped[str | None] = mapped_column(String(64), nullable=True)
    cloned_from_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
    is_synthetic_template: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        default=True,
        server_default=text("true"),
    )
    provenance_source: Mapped[str] = mapped_column(String(256), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class IntentionConsolidationRunRecord(Base):
    """Append-only intention consolidation run record (M09b)."""

    __tablename__ = "intention_consolidation_runs"
    __table_args__: tuple[Index, ...] = (
        Index("ix_intention_consolidation_runs_environment", "environment"),
        Index("ix_intention_consolidation_runs_account_id", "account_id"),
        Index("ix_intention_consolidation_runs_input_hash", "input_hash"),
        Index("ix_intention_consolidation_runs_plan_hash", "plan_hash"),
    )

    consolidation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    selected_candidate: Mapped[str] = mapped_column(String(64), nullable=False)
    input_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    plan_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    request_payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    result_payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class PlanApprovalRecord(Base):
    """Append-only immutable plan approval record (M10a, Q162, Q169, Q172)."""

    __tablename__ = "plan_approvals"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_plan_approvals_environment",
        ),
        CheckConstraint(
            "approval_kind IN ('manual_plan', 'paper_auto', 'live_explicit', 'research_promotion')",
            name="ck_plan_approvals_kind",
        ),
        CheckConstraint(
            "expires_at > approved_at",
            name="ck_plan_approvals_expiry_after_approved",
        ),
        Index("ix_plan_approvals_plan_hash", "plan_hash"),
        Index("ix_plan_approvals_account_id", "account_id"),
        Index("ix_plan_approvals_environment", "environment"),
    )

    approval_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    plan_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    approved_by: Mapped[str] = mapped_column(String(128), nullable=False)
    approval_kind: Mapped[str] = mapped_column(String(32), nullable=False)
    approved_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class PlanApprovalRevocationRecord(Base):
    """Append-only revocation event linked to an immutable plan approval (M10a)."""

    __tablename__ = "plan_approval_revocations"
    __table_args__: tuple[UniqueConstraint | Index, ...] = (
        UniqueConstraint(
            "approval_id",
            name="uq_plan_approval_revocations_approval_id",
        ),
        Index("ix_plan_approval_revocations_approval_id", "approval_id"),
    )

    revocation_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    approval_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("plan_approvals.approval_id", ondelete="RESTRICT"),
        nullable=False,
    )
    revoked_by: Mapped[str] = mapped_column(String(128), nullable=False)
    reason: Mapped[str] = mapped_column(String(512), nullable=False)
    revoked_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class PlanAuthorizationEvaluationRecord(Base):
    """Append-only audit record of every plan authorization evaluation (M10a)."""

    __tablename__ = "plan_authorization_evaluations"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_plan_auth_eval_environment",
        ),
        Index("ix_plan_auth_eval_plan_hash", "plan_hash"),
        Index("ix_plan_auth_eval_consolidation_id", "consolidation_id"),
        Index("ix_plan_auth_eval_account_id", "account_id"),
        Index("ix_plan_auth_eval_environment", "environment"),
    )

    authorization_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    consolidation_id: Mapped[str] = mapped_column(String(128), nullable=False)
    plan_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    approval_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    policy_version: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    authorized: Mapped[bool] = mapped_column(Boolean, nullable=False)
    refusal_codes: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    request_payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    verdict_payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    export_manifest: Mapped[dict[str, object] | None] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class OrderGraphRecord(Base):
    """Durable multi-order execution graph state (M10b)."""

    __tablename__ = "order_graphs"
    __table_args__: tuple[CheckConstraint | Index, ...] = (
        CheckConstraint(
            "environment IN ('research', 'simulated', 'shadow', 'live')",
            name="ck_order_graphs_environment",
        ),
        CheckConstraint(
            "status IN ('pending', 'running', 'blocked_unknown', 'partially_complete', 'reconciled', 'completed')",
            name="ck_order_graphs_status",
        ),
        CheckConstraint(
            "plan_version >= 1",
            name="ck_order_graphs_plan_version_pos",
        ),
        CheckConstraint(
            "fencing_token >= 1",
            name="ck_order_graphs_fencing_token_pos",
        ),
        Index("ix_order_graphs_account_id", "account_id"),
        Index("ix_order_graphs_environment", "environment"),
        Index("ix_order_graphs_plan_hash", "plan_hash"),
        Index("ix_order_graphs_plan_authorization_id", "plan_authorization_id"),
    )

    graph_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    parent_graph_id: Mapped[str | None] = mapped_column(
        String(128),
        ForeignKey("order_graphs.graph_id", ondelete="RESTRICT"),
        nullable=True,
    )
    plan_authorization_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey(
            "plan_authorization_evaluations.authorization_id",
            ondelete="RESTRICT",
        ),
        nullable=False,
    )
    plan_hash: Mapped[str] = mapped_column(String(128), nullable=False)
    plan_version: Mapped[int] = mapped_column(BigInteger, nullable=False)
    environment: Mapped[str] = mapped_column(String(32), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    fencing_token: Mapped[int] = mapped_column(BigInteger, nullable=False)
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    state_payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    replan_proposal: Mapped[dict[str, object] | None] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class OrderGraphEventRecord(Base):
    """Append-only deduplicated event log for durable order graphs (M10b)."""

    __tablename__ = "order_graph_events"
    __table_args__: tuple[UniqueConstraint | Index, ...] = (
        UniqueConstraint(
            "graph_id",
            "idempotency_key",
            name="uq_order_graph_events_graph_idem",
        ),
        UniqueConstraint(
            "graph_id",
            "seq",
            name="uq_order_graph_events_graph_seq",
        ),
        Index("ix_order_graph_events_graph_id", "graph_id"),
    )

    event_id: Mapped[str] = mapped_column(String(192), primary_key=True)
    graph_id: Mapped[str] = mapped_column(
        String(128),
        ForeignKey("order_graphs.graph_id", ondelete="RESTRICT"),
        nullable=False,
    )
    seq: Mapped[int] = mapped_column(BigInteger, nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(192), nullable=False)
    event_kind: Mapped[str] = mapped_column(String(64), nullable=False)
    client_order_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"),
        nullable=False,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class DepositInvestmentPolicyRecord(Base):
    """Current simulated deposit-investment policy for one physical account (M11a)."""

    __tablename__ = "deposit_investment_policies"
    __table_args__: tuple[CheckConstraint, ...] = (
        CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_investment_policies_environment",
        ),
        CheckConstraint(
            "session_kind IN ('regular', 'pre_market', 'after_hours', 'auction', 'extended')",
            name="ck_deposit_investment_policies_session_kind",
        ),
        CheckConstraint(
            "cancellation_lead_seconds >= 0 AND cancellation_lead_seconds <= 604800",
            name="ck_deposit_investment_policies_cancellation_lead",
        ),
        CheckConstraint(
            "policy_version >= 1",
            name="ck_deposit_investment_policies_positive_version",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    account_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    consolidation_template_id: Mapped[str] = mapped_column(String(128), nullable=False)
    authorization_template_id: Mapped[str] = mapped_column(String(128), nullable=False)
    calendar_id: Mapped[str] = mapped_column(String(64), nullable=False)
    session_kind: Mapped[str] = mapped_column(String(16), nullable=False)
    cancellation_lead_seconds: Mapped[int] = mapped_column(Integer(), nullable=False)
    cancellation_enabled: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean(), nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class DepositInvestmentBatchRecord(Base):
    """Mutable batch projection; append-only events retain its full lifecycle (M11a)."""

    __tablename__ = "deposit_investment_batches"
    __table_args__: tuple[UniqueConstraint | CheckConstraint | Index, ...] = (
        UniqueConstraint(
            "environment",
            "batch_id",
            name="uq_deposit_investment_batches_env_id",
        ),
        Index(
            "uq_deposit_investment_batch_account_window",
            "environment",
            "account_id",
            "currency",
            "scheduled_for",
            unique=True,
            postgresql_where=text("status IN ('scheduled', 'awaiting_reassessment')"),
            sqlite_where=text("status IN ('scheduled', 'awaiting_reassessment')"),
        ),
        Index(
            "uq_deposit_investment_batch_account_pending_reassessment",
            "environment",
            "account_id",
            "currency",
            unique=True,
            postgresql_where=text(
                "status = 'awaiting_reassessment' AND scheduled_for IS NULL"
            ),
            sqlite_where=text(
                "status = 'awaiting_reassessment' AND scheduled_for IS NULL"
            ),
        ),
        CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_investment_batches_environment",
        ),
        CheckConstraint(
            "length(currency) = 3",
            name="ck_deposit_investment_batches_currency_len",
        ),
        CheckConstraint(
            "status IN ('scheduled', 'cancelled', 'awaiting_reassessment', 'graph_created', 'no_op')",
            name="ck_deposit_investment_batches_status",
        ),
        CheckConstraint(
            "policy_version >= 1",
            name="ck_deposit_investment_batches_policy_version",
        ),
        Index(
            "ix_deposit_investment_batches_account_status_window",
            "environment",
            "account_id",
            "status",
            "scheduled_for",
        ),
    )

    batch_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    account_id: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    calendar_id: Mapped[str] = mapped_column(String(64), nullable=False)
    calendar_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    policy_version: Mapped[int] = mapped_column(Integer(), nullable=False)
    policy_snapshot: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    queued_amount_str: Mapped[str] = mapped_column(String(64), nullable=False)
    scheduled_for: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    cancellation_cutoff: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    status: Mapped[str] = mapped_column(String(32), nullable=False)
    order_graph_id: Mapped[str | None] = mapped_column(String(128), nullable=True)
    last_refusal_codes: Mapped[list[str]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class DepositInvestmentBatchDepositRecord(Base):
    """Append-only membership linking each deposit event to exactly one batch (M11a)."""

    __tablename__ = "deposit_investment_batch_deposits"
    __table_args__: tuple[ForeignKeyConstraint | CheckConstraint | Index, ...] = (
        ForeignKeyConstraint(
            ["environment", "batch_id"],
            [
                "deposit_investment_batches.environment",
                "deposit_investment_batches.batch_id",
            ],
            name="fk_deposit_batch_deposits_batch",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["environment", "source_event_id"],
            [
                "virtual_ownership_events.environment",
                "virtual_ownership_events.event_id",
            ],
            name="fk_deposit_batch_deposits_source_event",
            ondelete="RESTRICT",
        ),
        ForeignKeyConstraint(
            ["environment", "linked_journal_entry_id"],
            ["journal_entries.environment", "journal_entries.entry_id"],
            name="fk_deposit_batch_deposits_journal_entry",
            ondelete="RESTRICT",
        ),
        CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_batch_deposits_environment",
        ),
        Index("ix_deposit_batch_deposits_batch", "environment", "batch_id"),
        Index(
            "ix_deposit_batch_deposits_journal",
            "environment",
            "linked_journal_entry_id",
        ),
    )

    environment: Mapped[str] = mapped_column(String(16), primary_key=True)
    source_event_id: Mapped[str] = mapped_column(String(128), primary_key=True)
    batch_id: Mapped[str] = mapped_column(String(128), nullable=False)
    linked_journal_entry_id: Mapped[str] = mapped_column(String(128), nullable=False)
    sleeve_id: Mapped[str] = mapped_column(String(128), nullable=False)
    amount_str: Mapped[str] = mapped_column(String(64), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), nullable=False)
    source_content_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False
    )


class DepositInvestmentBatchEventRecord(Base):
    """Append-only idempotent audit events for deposit batch transitions (M11a)."""

    __tablename__ = "deposit_investment_batch_events"
    __table_args__: tuple[
        ForeignKeyConstraint | UniqueConstraint | CheckConstraint | Index, ...
    ] = (
        ForeignKeyConstraint(
            ["environment", "batch_id"],
            [
                "deposit_investment_batches.environment",
                "deposit_investment_batches.batch_id",
            ],
            name="fk_deposit_batch_events_batch",
            ondelete="RESTRICT",
        ),
        UniqueConstraint(
            "environment",
            "batch_id",
            "idempotency_key",
            name="uq_deposit_batch_events_idem",
        ),
        UniqueConstraint(
            "environment",
            "batch_id",
            "seq",
            name="uq_deposit_batch_events_seq",
        ),
        CheckConstraint(
            "environment = 'simulated'",
            name="ck_deposit_batch_events_environment",
        ),
        Index("ix_deposit_batch_events_batch", "environment", "batch_id", "seq"),
    )

    event_id: Mapped[str] = mapped_column(String(192), primary_key=True)
    environment: Mapped[str] = mapped_column(String(16), nullable=False)
    batch_id: Mapped[str] = mapped_column(String(128), nullable=False)
    seq: Mapped[int] = mapped_column(BigInteger(), nullable=False)
    idempotency_key: Mapped[str] = mapped_column(String(192), nullable=False)
    event_kind: Mapped[str] = mapped_column(String(48), nullable=False)
    payload: Mapped[dict[str, object]] = mapped_column(
        JSONB().with_variant(JSON(), "sqlite"), nullable=False
    )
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
