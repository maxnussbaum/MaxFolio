"""Encrypted backups, manifests, isolated restore drills, recovery gates, host migration fencing, and deploy gates (M23b)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0018"
down_revision = "0017"

_ENVS = "('research', 'simulated', 'shadow', 'live', 'system')"
_CIPHER_SUITES = "('aes-256-gcm', 'chacha20-poly1305')"
_RPO_TIERS = "('standard', 'enhanced', 'pitr')"
_BACKUP_STATUSES = "('created', 'verified', 'failed', 'rotated')"
_DRILL_STATUSES = "('completed', 'failed', 'reconciled')"
_GATE_STATUSES = "('open', 'reconciliation_required', 'draining', 'migrating')"
_LEASE_STATUSES = "('active', 'handed_over', 'released')"
_DEPLOY_STATUSES = "('pending', 'drained', 'approved', 'rejected')"
_AUDIT_OUTCOMES = "('allowed', 'denied', 'recorded')"
_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "backup_policies",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("cipher_suite", sa.String(length=32), nullable=False),
        sa.Column("chunk_size_bytes", sa.Integer(), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("rpo_tier", sa.String(length=16), nullable=False),
        sa.Column("wal_enabled", sa.Boolean(), nullable=False),
        sa.Column("file_mounts_json", _JSONB, nullable=False),
        sa.Column("destinations_json", _JSONB, nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_backup_policies_env",
        ),
        sa.CheckConstraint(
            f"cipher_suite IN {_CIPHER_SUITES}",
            name="ck_backup_policies_cipher",
        ),
        sa.CheckConstraint(
            "chunk_size_bytes >= 1024 AND chunk_size_bytes <= 16777216",
            name="ck_backup_policies_chunk_size",
        ),
        sa.CheckConstraint(
            "retention_days >= 1 AND retention_days <= 3650",
            name="ck_backup_policies_retention",
        ),
        sa.CheckConstraint(
            f"rpo_tier IN {_RPO_TIERS}",
            name="ck_backup_policies_rpo_tier",
        ),
    )

    op.create_table(
        "backup_records",
        sa.Column("backup_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("cipher_suite", sa.String(length=32), nullable=False),
        sa.Column("kek_id", sa.String(length=64), nullable=False),
        sa.Column("schema_revision", sa.String(length=32), nullable=False),
        sa.Column("content_sha256", sa.String(length=64), nullable=False),
        sa.Column("ciphertext_sha256", sa.String(length=64), nullable=False),
        sa.Column("chunk_count", sa.Integer(), nullable=False),
        sa.Column("chunk_size_bytes", sa.Integer(), nullable=False),
        sa.Column("manifest_hmac", sa.String(length=64), nullable=False),
        sa.Column("wrapped_dek_b64", sa.String(length=512), nullable=False),
        sa.Column("wrap_nonce_b64", sa.String(length=64), nullable=False),
        sa.Column("nonce_prefix_b64", sa.String(length=32), nullable=False),
        sa.Column("rpo_tier", sa.String(length=16), nullable=False),
        sa.Column("wal_lsn", sa.String(length=64), nullable=True),
        sa.Column("wal_segment", sa.String(length=128), nullable=True),
        sa.Column("components_json", _JSONB, nullable=False),
        sa.Column("destination_statuses_json", _JSONB, nullable=False),
        sa.Column("source_host", sa.String(length=128), nullable=False),
        sa.Column("bundle_path", sa.String(length=512), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("verified_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_backup_records_env",
        ),
        sa.CheckConstraint(
            f"status IN {_BACKUP_STATUSES}",
            name="ck_backup_records_status",
        ),
        sa.CheckConstraint(
            f"cipher_suite IN {_CIPHER_SUITES}",
            name="ck_backup_records_cipher",
        ),
        sa.CheckConstraint(
            f"rpo_tier IN {_RPO_TIERS}",
            name="ck_backup_records_rpo_tier",
        ),
        sa.CheckConstraint(
            "chunk_count >= 1",
            name="ck_backup_records_chunk_count_pos",
        ),
    )
    op.create_index(
        "ix_backup_records_env_created",
        "backup_records",
        ["environment", "created_at"],
    )

    op.create_table(
        "restore_drills",
        sa.Column("drill_id", sa.String(length=128), primary_key=True),
        sa.Column(
            "backup_id",
            sa.String(length=128),
            sa.ForeignKey("backup_records.backup_id", ondelete="RESTRICT"),
            nullable=False,
        ),
        sa.Column("source_environment", sa.String(length=16), nullable=False),
        sa.Column("target_environment", sa.String(length=16), nullable=False),
        sa.Column("isolated_target", sa.Boolean(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("manifest_verified", sa.Boolean(), nullable=False),
        sa.Column("integrity_passed", sa.Boolean(), nullable=False),
        sa.Column(
            "analytics_deferred_until_verified", sa.Boolean(), nullable=False
        ),
        sa.Column("reconciliation_required", sa.Boolean(), nullable=False),
        sa.Column("safe_workflows_resumed_json", _JSONB, nullable=False),
        sa.Column("unsafe_workflows_held_json", _JSONB, nullable=False),
        sa.Column("failure_reason", sa.String(length=256), nullable=True),
        sa.Column(
            "started_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("reconciled_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"source_environment IN {_ENVS}",
            name="ck_restore_drills_source_env",
        ),
        sa.CheckConstraint(
            f"target_environment IN {_ENVS}",
            name="ck_restore_drills_target_env",
        ),
        sa.CheckConstraint(
            f"status IN {_DRILL_STATUSES}",
            name="ck_restore_drills_status",
        ),
    )
    op.create_index(
        "ix_restore_drills_target_started",
        "restore_drills",
        ["target_environment", "started_at"],
    )
    op.create_index(
        "ix_restore_drills_backup_id",
        "restore_drills",
        ["backup_id"],
    )

    op.create_table(
        "recovery_gates",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("status", sa.String(length=32), nullable=False),
        sa.Column("reason", sa.String(length=256), nullable=False),
        sa.Column("backup_id", sa.String(length=128), nullable=True),
        sa.Column("drill_id", sa.String(length=128), nullable=True),
        sa.Column("updated_by", sa.String(length=128), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_recovery_gates_env",
        ),
        sa.CheckConstraint(
            f"status IN {_GATE_STATUSES}",
            name="ck_recovery_gates_status",
        ),
    )

    op.create_table(
        "host_ownership_leases",
        sa.Column("environment", sa.String(length=16), primary_key=True),
        sa.Column("owner_host_id", sa.String(length=128), nullable=False),
        sa.Column("fencing_token", sa.Integer(), nullable=False),
        sa.Column("lease_status", sa.String(length=16), nullable=False),
        sa.Column("handover_approved_by", sa.String(length=128), nullable=True),
        sa.Column(
            "acquired_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_host_ownership_leases_env",
        ),
        sa.CheckConstraint(
            f"lease_status IN {_LEASE_STATUSES}",
            name="ck_host_ownership_leases_status",
        ),
        sa.CheckConstraint(
            "fencing_token >= 1",
            name="ck_host_ownership_leases_token_pos",
        ),
    )

    op.create_table(
        "deployment_gates",
        sa.Column("gate_id", sa.String(length=128), primary_key=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("image_version", sa.String(length=64), nullable=False),
        sa.Column("architectures_json", _JSONB, nullable=False),
        sa.Column("schema_revision", sa.String(length=32), nullable=False),
        sa.Column("drain_completed", sa.Boolean(), nullable=False),
        sa.Column("rollback_version", sa.String(length=64), nullable=True),
        sa.Column("rollback_backup_id", sa.String(length=128), nullable=True),
        sa.Column("approval_phrase", sa.String(length=128), nullable=True),
        sa.Column("approved_by", sa.String(length=128), nullable=True),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("approved_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_deployment_gates_env",
        ),
        sa.CheckConstraint(
            f"status IN {_DEPLOY_STATUSES}",
            name="ck_deployment_gates_status",
        ),
    )
    op.create_index(
        "ix_deployment_gates_env_created",
        "deployment_gates",
        ["environment", "created_at"],
    )

    op.create_table(
        "recovery_audit_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("redacted_metadata_json", _JSONB, nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_recovery_audit_events_env",
        ),
        sa.CheckConstraint(
            f"outcome IN {_AUDIT_OUTCOMES}",
            name="ck_recovery_audit_events_outcome",
        ),
    )
    op.create_index(
        "ix_recovery_audit_events_env_created",
        "recovery_audit_events",
        ["environment", "created_at"],
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m23b_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'append-only M23b table % forbids %', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_recovery_audit_events_immutable
        BEFORE UPDATE OR DELETE ON recovery_audit_events
        FOR EACH ROW EXECUTE FUNCTION prevent_m23b_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_recovery_audit_events_immutable ON recovery_audit_events;"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_m23b_mutation();")
    op.drop_index(
        "ix_recovery_audit_events_env_created", table_name="recovery_audit_events"
    )
    op.drop_table("recovery_audit_events")
    op.drop_index(
        "ix_deployment_gates_env_created", table_name="deployment_gates"
    )
    op.drop_table("deployment_gates")
    op.drop_table("host_ownership_leases")
    op.drop_table("recovery_gates")
    op.drop_index(
        "ix_restore_drills_backup_id", table_name="restore_drills"
    )
    op.drop_index(
        "ix_restore_drills_target_started", table_name="restore_drills"
    )
    op.drop_table("restore_drills")
    op.drop_index(
        "ix_backup_records_env_created", table_name="backup_records"
    )
    op.drop_table("backup_records")
    op.drop_table("backup_policies")
