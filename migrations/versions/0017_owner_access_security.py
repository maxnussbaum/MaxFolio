"""Owner access, revocable sessions, machine identities, encrypted vault, persistent lockdown, and security audit (M23a)."""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0017"
down_revision = "0016"

_ENVS = "('research', 'simulated', 'shadow', 'live', 'system')"
_SECRET_STATUSES = "('active', 'rotated', 'revoked')"
_AUDIT_OUTCOMES = "('allowed', 'denied', 'recorded')"
_JSONB = postgresql.JSONB().with_variant(sa.JSON(), "sqlite")


def upgrade() -> None:
    op.create_table(
        "owner_accounts",
        sa.Column("singleton_key", sa.String(length=16), primary_key=True),
        sa.Column("password_hash", sa.String(length=256), nullable=False),
        sa.Column("auth_required", sa.Boolean(), nullable=False),
        sa.Column("reauth_window_seconds", sa.Integer(), nullable=False),
        sa.Column("failed_attempts", sa.Integer(), nullable=False),
        sa.Column("locked_until", sa.DateTime(timezone=True), nullable=True),
        sa.Column("bootstrap_completed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "singleton_key = 'owner'",
            name="ck_owner_accounts_singleton",
        ),
        sa.CheckConstraint(
            "reauth_window_seconds >= 30 AND reauth_window_seconds <= 3600",
            name="ck_owner_accounts_reauth_window",
        ),
        sa.CheckConstraint(
            "failed_attempts >= 0",
            name="ck_owner_accounts_failed_attempts_nonneg",
        ),
    )

    op.create_table(
        "owner_recovery_codes",
        sa.Column("code_id", sa.String(length=128), primary_key=True),
        sa.Column("code_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_table(
        "auth_sessions",
        sa.Column("session_id", sa.String(length=128), primary_key=True),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("client_label", sa.String(length=128), nullable=False),
        sa.Column("is_remote", sa.Boolean(), nullable=False),
        sa.Column("reauthenticated_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_auth_sessions_active",
        "auth_sessions",
        ["revoked_at", "expires_at"],
    )

    op.create_table(
        "machine_identities",
        sa.Column("identity_id", sa.String(length=128), primary_key=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("token_hash", sa.String(length=64), nullable=False, unique=True),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("scopes_json", _JSONB, nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("last_used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_machine_identities_env",
        ),
    )
    op.create_index(
        "ix_machine_identities_env_revoked",
        "machine_identities",
        ["environment", "revoked_at"],
    )

    op.create_table(
        "vault_secrets",
        sa.Column("secret_id", sa.String(length=128), primary_key=True),
        sa.Column("name", sa.String(length=128), nullable=False),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("purpose", sa.String(length=64), nullable=False),
        sa.Column("key_version", sa.Integer(), nullable=False),
        sa.Column("nonce_b64", sa.String(length=64), nullable=False),
        sa.Column("ciphertext_b64", sa.String(length=4096), nullable=False),
        sa.Column("aad_hash", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("rotated_from_id", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_vault_secrets_env",
        ),
        sa.CheckConstraint(
            f"status IN {_SECRET_STATUSES}",
            name="ck_vault_secrets_status",
        ),
        sa.CheckConstraint(
            "key_version >= 1",
            name="ck_vault_secrets_key_version_pos",
        ),
        sa.UniqueConstraint(
            "name",
            "environment",
            "key_version",
            name="uq_vault_secrets_name_env_version",
        ),
    )
    op.create_index(
        "ix_vault_secrets_env_status",
        "vault_secrets",
        ["environment", "status"],
    )

    op.create_table(
        "security_lockdowns",
        sa.Column("lockdown_key", sa.String(length=16), primary_key=True),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("reason", sa.String(length=256), nullable=False),
        sa.Column("triggered_by", sa.String(length=128), nullable=False),
        sa.Column("triggered_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("cleared_by", sa.String(length=128), nullable=True),
        sa.Column("cleared_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "lockdown_key = 'global'",
            name="ck_security_lockdowns_key",
        ),
    )

    op.create_table(
        "security_audit_events",
        sa.Column("event_id", sa.String(length=128), primary_key=True),
        sa.Column("event_type", sa.String(length=64), nullable=False),
        sa.Column("actor_kind", sa.String(length=32), nullable=False),
        sa.Column("actor_id", sa.String(length=128), nullable=False),
        sa.Column("environment", sa.String(length=16), nullable=False),
        sa.Column("outcome", sa.String(length=16), nullable=False),
        sa.Column("reason_code", sa.String(length=64), nullable=False),
        sa.Column("redacted_metadata_json", _JSONB, nullable=False),
        sa.Column("correlation_id", sa.String(length=128), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            f"environment IN {_ENVS}",
            name="ck_security_audit_events_env",
        ),
        sa.CheckConstraint(
            f"outcome IN {_AUDIT_OUTCOMES}",
            name="ck_security_audit_events_outcome",
        ),
    )
    op.create_index(
        "ix_security_audit_events_type_created",
        "security_audit_events",
        ["event_type", "created_at"],
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION prevent_m23a_mutation() RETURNS trigger AS $$
        BEGIN
            RAISE EXCEPTION 'append-only M23a table % forbids %', TG_TABLE_NAME, TG_OP;
        END;
        $$ LANGUAGE plpgsql;
        """
    )
    op.execute(
        """
        CREATE TRIGGER trg_security_audit_events_immutable
        BEFORE UPDATE OR DELETE ON security_audit_events
        FOR EACH ROW EXECUTE FUNCTION prevent_m23a_mutation();
        """
    )


def downgrade() -> None:
    op.execute(
        "DROP TRIGGER IF EXISTS trg_security_audit_events_immutable ON security_audit_events;"
    )
    op.execute("DROP FUNCTION IF EXISTS prevent_m23a_mutation();")
    op.drop_index(
        "ix_security_audit_events_type_created", table_name="security_audit_events"
    )
    op.drop_table("security_audit_events")
    op.drop_table("security_lockdowns")
    op.drop_index("ix_vault_secrets_env_status", table_name="vault_secrets")
    op.drop_table("vault_secrets")
    op.drop_index("ix_machine_identities_env_revoked", table_name="machine_identities")
    op.drop_table("machine_identities")
    op.drop_index("ix_auth_sessions_active", table_name="auth_sessions")
    op.drop_table("auth_sessions")
    op.drop_table("owner_recovery_codes")
    op.drop_table("owner_accounts")
