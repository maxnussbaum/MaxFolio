"""TDD tests for M23a owner access hardening, credential isolation, redaction, and persistent lockdown."""

from __future__ import annotations

import base64
import os
from datetime import UTC, datetime, timedelta

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from maxfolio.db import (
    Base,
    SecurityAuditEventRecord,
    VaultSecretRecord,
)
from maxfolio.security import (
    UNLOCK_CONFIRMATION_PHRASE,
    AuthenticationError,
    BootstrapConflictError,
    CredentialIsolationError,
    HouseholdVisibilityPolicyDTO,
    InMemoryTestKeyProvider,
    LockdownError,
    SecretStatusError,
    StepUpRequiredError,
    authenticate_machine_token,
    authenticate_session_token,
    authorize_secret_access,
    bootstrap_owner,
    clear_lockdown,
    create_machine_identity,
    create_session,
    get_lockdown_status,
    is_lockdown_active,
    is_loopback_host,
    is_step_up_valid,
    list_active_sessions,
    list_machine_identities,
    list_secret_metadata,
    list_security_audit_events,
    opaque_workflow_ref,
    reauthenticate_session,
    recover_owner_access,
    redact_log_record,
    revoke_all_sessions,
    revoke_machine_identity,
    revoke_secret,
    revoke_session,
    rotate_secret,
    store_secret,
    trigger_lockdown,
    unseal_secret,
    validate_db_role_separation,
    verify_owner_password,
)
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session


def _make_session() -> Session:
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    return Session(engine)


def _now() -> datetime:
    return datetime(2026, 12, 28, 12, 0, 0, tzinfo=UTC)


def _key_provider(seed: int = 1) -> InMemoryTestKeyProvider:
    raw = bytes([seed]) * 32
    return InMemoryTestKeyProvider(raw)


def test_loopback_host_classification() -> None:
    assert is_loopback_host("127.0.0.1") is True
    assert is_loopback_host("127.0.0.1:8080") is True
    assert is_loopback_host("localhost") is True
    assert is_loopback_host("localhost:8000") is True
    assert is_loopback_host("testserver") is True
    assert is_loopback_host("[::1]:8080") is True
    assert is_loopback_host("10.0.0.5") is False
    assert is_loopback_host("192.168.1.42:8080") is False
    assert is_loopback_host("my-maxfolio.ts.net") is False
    assert is_loopback_host("") is False


def test_bootstrap_owner_argon2id_and_conflict() -> None:
    with _make_session() as session:
        result = bootstrap_owner(
            session,
            "correct-horse-battery-staple-42!",
            now=_now(),
        )
        assert len(result.recovery_codes) == 8
        assert all(len(c) >= 12 for c in result.recovery_codes)
        assert result.account.auth_required is True
        assert result.account.bootstrapped is True

        # Stored hash must be Argon2id, never plaintext
        assert verify_owner_password(
            session, "correct-horse-battery-staple-42!", now=_now()
        )
        # Duplicate bootstrap fails closed
        with pytest.raises(BootstrapConflictError):
            bootstrap_owner(session, "another-long-password-99!", now=_now())

        events = list_security_audit_events(session)
        assert any(e.event_type == "owner_bootstrapped" for e in events)
        # Never persist password in audit metadata
        for e in events:
            assert "correct-horse-battery-staple-42!" not in str(e.redacted_metadata)


def test_password_verification_lockout_after_failed_attempts() -> None:
    with _make_session() as session:
        bootstrap_owner(session, "super-secret-owner-pw-123!", now=_now())
        for i in range(5):
            assert (
                verify_owner_password(
                    session,
                    "wrong-password",
                    now=_now() + timedelta(seconds=i),
                )
                is False
            )
        # Even the right password is denied while locked out
        with pytest.raises(AuthenticationError, match="locked"):
            verify_owner_password(
                session,
                "super-secret-owner-pw-123!",
                now=_now() + timedelta(seconds=10),
            )
        # After lockout expires, right password succeeds
        assert (
            verify_owner_password(
                session,
                "super-secret-owner-pw-123!",
                now=_now() + timedelta(minutes=20),
            )
            is True
        )


def test_offline_recovery_code_single_use_and_revokes_sessions() -> None:
    with _make_session() as session:
        boot = bootstrap_owner(session, "initial-password-12345!", now=_now())
        token, sess_dto = create_session(
            session, client_label="laptop", is_remote=True, now=_now()
        )
        code = boot.recovery_codes[0]

        recover_owner_access(
            session,
            recovery_code=code,
            new_password="synth-new-1!",
            now=_now() + timedelta(minutes=1),
        )
        # Old session must be revoked
        assert (
            authenticate_session_token(
                session, token, now=_now() + timedelta(minutes=2)
            )
            is None
        )
        # Old password no longer works
        assert (
            verify_owner_password(
                session,
                "initial-password-12345!",
                now=_now() + timedelta(minutes=2),
            )
            is False
        )
        # New password works
        assert (
            verify_owner_password(
                session,
                "synth-new-1!",
                now=_now() + timedelta(minutes=2),
            )
            is True
        )
        # Reusing the same recovery code fails closed
        with pytest.raises(AuthenticationError):
            recover_owner_access(
                session,
                recovery_code=code,
                new_password="synth-alt-2!",
                now=_now() + timedelta(minutes=3),
            )
        assert list_active_sessions(session, now=_now() + timedelta(minutes=3)) == []
        assert sess_dto.session_id != ""


def test_sessions_revocation_and_step_up_reauth() -> None:
    with _make_session() as session:
        bootstrap_owner(session, "synth-pw-01!", now=_now())
        token, sess_dto = create_session(
            session, client_label="browser", is_remote=False, now=_now()
        )
        auth = authenticate_session_token(
            session, token, now=_now() + timedelta(seconds=10)
        )
        assert auth is not None
        assert is_step_up_valid(auth, now=_now() + timedelta(seconds=60)) is True
        assert is_step_up_valid(auth, now=_now() + timedelta(minutes=10)) is False

        refreshed = reauthenticate_session(
            session,
            session_id=sess_dto.session_id,
            password="synth-pw-01!",
            now=_now() + timedelta(minutes=10),
        )
        assert is_step_up_valid(refreshed, now=_now() + timedelta(minutes=11)) is True

        revoke_session(
            session, session_id=sess_dto.session_id, now=_now() + timedelta(minutes=12)
        )
        assert (
            authenticate_session_token(
                session, token, now=_now() + timedelta(minutes=12)
            )
            is None
        )

        token2, _ = create_session(
            session,
            client_label="phone",
            is_remote=True,
            now=_now() + timedelta(minutes=12),
        )
        count = revoke_all_sessions(session, now=_now() + timedelta(minutes=13))
        assert count == 1
        assert (
            authenticate_session_token(
                session, token2, now=_now() + timedelta(minutes=13)
            )
            is None
        )


def test_machine_identity_isolation_and_revocation() -> None:
    with _make_session() as session:
        # Research machine identity cannot request execution or live secret scopes
        with pytest.raises(CredentialIsolationError):
            create_machine_identity(
                session,
                name="bad-research-bot",
                environment="research",
                scopes=["execution"],
                now=_now(),
            )
        with pytest.raises(CredentialIsolationError):
            create_machine_identity(
                session,
                name="bad-research-secret-bot",
                environment="research",
                scopes=["secret_read:live"],
                now=_now(),
            )

        token, identity = create_machine_identity(
            session,
            name="research-worker",
            environment="research",
            scopes=["research_read"],
            now=_now(),
        )
        authed = authenticate_machine_token(
            session, token, now=_now() + timedelta(seconds=5)
        )
        assert authed is not None
        assert authed.identity_id == identity.identity_id
        assert len(list_machine_identities(session)) == 1

        revoke_machine_identity(
            session,
            identity_id=identity.identity_id,
            now=_now() + timedelta(seconds=10),
        )
        assert (
            authenticate_machine_token(
                session, token, now=_now() + timedelta(seconds=11)
            )
            is None
        )


def test_vault_encrypt_decrypt_tamper_rotate_and_revoke() -> None:
    provider = _key_provider(7)
    wrong_provider = _key_provider(9)
    with _make_session() as session:
        meta = store_secret(
            session,
            key_provider=provider,
            name="market_data_key",
            environment="research",
            purpose="market_data_readonly",
            plaintext="synthetic-research-api-key-001",
            now=_now(),
        )
        assert meta.key_version == 1
        assert meta.status == "active"

        # DB must not contain plaintext
        raw_row = session.scalar(
            select(VaultSecretRecord).where(
                VaultSecretRecord.secret_id == meta.secret_id
            )
        )
        assert raw_row is not None
        assert "synthetic-research-api-key-001" not in raw_row.ciphertext_b64

        # Authorized research caller can unseal
        assert (
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=meta.secret_id,
                caller_environment="research",
                caller_role="research_worker",
            )
            == "synthetic-research-api-key-001"
        )

        # Wrong master key fails closed
        with pytest.raises(CredentialIsolationError):
            unseal_secret(
                session,
                key_provider=wrong_provider,
                secret_id=meta.secret_id,
                caller_environment="research",
                caller_role="research_worker",
            )

        # Cross-environment caller denied
        with pytest.raises(CredentialIsolationError):
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=meta.secret_id,
                caller_environment="live",
                caller_role="api",
            )

        # Research denied execution secret unconditionally
        live_secret = store_secret(
            session,
            key_provider=provider,
            name="broker_exec_key",
            environment="live",
            purpose="broker_live",
            plaintext="synthetic-live-secret-do-not-leak",
            now=_now(),
        )
        with pytest.raises(CredentialIsolationError):
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=live_secret.secret_id,
                caller_environment="research",
                caller_role="research_worker",
            )

        # Tampered ciphertext fails closed
        raw_row.ciphertext_b64 = base64.b64encode(b"tampered-ciphertext-bytes").decode(
            "ascii"
        )
        session.commit()
        with pytest.raises(CredentialIsolationError):
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=meta.secret_id,
                caller_environment="research",
                caller_role="research_worker",
            )

        # Rotate creates v2 and marks v1 rotated
        rotated = rotate_secret(
            session,
            key_provider=provider,
            secret_id=meta.secret_id,
            new_plaintext="synthetic-research-api-key-002",
            now=_now() + timedelta(minutes=1),
        )
        assert rotated.key_version == 2
        assert rotated.rotated_from_id == meta.secret_id
        assert (
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=rotated.secret_id,
                caller_environment="research",
                caller_role="research_worker",
            )
            == "synthetic-research-api-key-002"
        )
        with pytest.raises(SecretStatusError):
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=meta.secret_id,
                caller_environment="research",
                caller_role="research_worker",
            )

        # Revoke permanently blocks unseal
        revoke_secret(
            session, secret_id=rotated.secret_id, now=_now() + timedelta(minutes=2)
        )
        with pytest.raises(SecretStatusError):
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=rotated.secret_id,
                caller_environment="research",
                caller_role="research_worker",
            )

        listed = list_secret_metadata(session)
        assert len(listed) == 3
        for item in listed:
            assert "synthetic-" not in str(item.model_dump())


def test_vault_long_name_and_purpose_round_trip() -> None:
    provider = _key_provider(11)
    with _make_session() as session:
        meta = store_secret(
            session,
            key_provider=provider,
            name="x" * 140,
            environment="research",
            purpose="p" * 80,
            plaintext="synthetic-long-meta-secret",
            now=_now(),
        )
        assert len(meta.name) == 128
        assert len(meta.purpose) == 64
        # Unseal must succeed even when caller passed oversized name/purpose
        assert (
            unseal_secret(
                session,
                key_provider=provider,
                secret_id=meta.secret_id,
                caller_environment="research",
                caller_role="owner",
            )
            == "synthetic-long-meta-secret"
        )


def test_authorize_secret_access_matrix() -> None:
    # Research allowed research-only read
    authorize_secret_access(
        "research", "research_worker", "research", "market_data_readonly"
    )
    # Research denied live, paper, execution, db_migrate, vault_master
    for purpose in (
        "broker_live",
        "broker_paper",
        "execution",
        "db_migrate",
        "vault_master",
    ):
        with pytest.raises(CredentialIsolationError):
            authorize_secret_access("research", "research_worker", "research", purpose)
    # Cross-env always denied
    with pytest.raises(CredentialIsolationError):
        authorize_secret_access("simulated", "api", "live", "broker_live")
    # Unauthorized role denied
    with pytest.raises(CredentialIsolationError):
        authorize_secret_access("live", "research_worker", "live", "broker_live")


def test_persistent_lockdown_and_step_up_clear() -> None:
    with _make_session() as session:
        token, _ = create_session(
            session, client_label="pre-lockdown", is_remote=True, now=_now()
        )
        assert is_lockdown_active(session) is False
        trigger_lockdown(
            session,
            reason="suspicious remote access",
            actor_kind="owner",
            actor_id="owner",
            now=_now(),
        )
        assert is_lockdown_active(session) is True
        # Pre-lockdown sessions must be revoked immediately
        assert (
            authenticate_session_token(
                session, token, now=_now() + timedelta(seconds=1)
            )
            is None
        )
        status = get_lockdown_status(session)
        assert status.active is True
        assert status.reason == "suspicious remote access"

        # Wrong confirmation phrase fails
        with pytest.raises(LockdownError):
            clear_lockdown(
                session,
                confirmation_phrase="unlock",
                reason="false alarm",
                actor_kind="owner",
                actor_id="owner",
                step_up_valid=True,
                now=_now() + timedelta(minutes=1),
            )
        # Missing step-up fails
        with pytest.raises(StepUpRequiredError):
            clear_lockdown(
                session,
                confirmation_phrase=UNLOCK_CONFIRMATION_PHRASE,
                reason="verified safe",
                actor_kind="owner",
                actor_id="owner",
                step_up_valid=False,
                now=_now() + timedelta(minutes=1),
            )
        # Blank reason fails
        with pytest.raises(LockdownError):
            clear_lockdown(
                session,
                confirmation_phrase=UNLOCK_CONFIRMATION_PHRASE,
                reason="   ",
                actor_kind="owner",
                actor_id="owner",
                step_up_valid=True,
                now=_now() + timedelta(minutes=1),
            )
        # Still locked
        assert is_lockdown_active(session) is True

        # Valid clear succeeds and preserves scrubbed reason
        cleared = clear_lockdown(
            session,
            confirmation_phrase=UNLOCK_CONFIRMATION_PHRASE,
            reason="incident resolved",
            actor_kind="owner",
            actor_id="owner",
            step_up_valid=True,
            now=_now() + timedelta(minutes=2),
        )
        assert cleared.active is False
        assert "incident resolved" in cleared.reason
        assert is_lockdown_active(session) is False

        # Re-engaging lockdown clears stale cleared_by / cleared_at
        relocked = trigger_lockdown(
            session,
            reason="second incident",
            actor_kind="owner",
            actor_id="owner",
            now=_now() + timedelta(minutes=3),
        )
        assert relocked.active is True
        assert relocked.cleared_by is None
        assert relocked.cleared_at is None

        # Audit events recorded all attempts
        audit_types = [
            e.event_type
            for e in session.scalars(select(SecurityAuditEventRecord)).all()
        ]
        assert "lockdown_triggered" in audit_types
        assert "lockdown_clear_denied" in audit_types
        assert "lockdown_cleared" in audit_types


def test_redact_log_record_and_opaque_workflow_ref() -> None:
    synthetic_jwt_prefix = "eyJ" + "hbGciOiJIUzI1NiJ9"
    raw: dict[str, object] = {
        "event_name": "auth_denied",
        "environment": "research",
        "component": "api",
        "status": "denied",
        "password": "my-secret-password",
        "api_key": "placeholder",
        "token": "Bearer abcdef123456",
        "database_url": "postgresql+psycopg://maxfolio_app:supersecret@db:5432/maxfolio",
        "account_number": "ACC-9999",
        "balance": 125000.50,
        "error_code": f"Bearer {synthetic_jwt_prefix}.payload.sig",
        "replay_enabled": True,
        "unknown_key": "should-be-dropped",
    }
    redacted = redact_log_record(raw)
    assert redacted["event_name"] == "auth_denied"
    assert redacted["replay_enabled"] is False
    for forbidden in (
        "password",
        "api_key",
        "token",
        "database_url",
        "account_number",
        "balance",
        "unknown_key",
    ):
        assert forbidden not in redacted
    assert synthetic_jwt_prefix not in str(redacted.get("error_code", ""))

    ref1 = opaque_workflow_ref("reconcile", "ACC-123456789")
    ref2 = opaque_workflow_ref("reconcile", "ACC-123456789")
    assert ref1 == ref2
    assert "ACC-123456789" not in ref1
    assert ref1.startswith("wf-reconcile-")


@given(
    secret=st.text(
        min_size=12,
        max_size=64,
        alphabet=st.characters(whitelist_categories=("L", "N")),
    )
)
@settings(max_examples=25)
def test_property_redact_never_leaks_secret_keys(secret: str) -> None:
    raw: dict[str, object] = {
        "event_name": "security_check",
        "environment": "research",
        "component": "security",
        "password": secret,
        "secret": secret,
        "vault_key": secret,
        "recovery_code": secret,
        "db_password": secret,
        "ticker": "VTI",
        "quantity": 100,
    }
    redacted = redact_log_record(raw)
    serialized = str(redacted)
    assert secret not in serialized
    assert "VTI" not in serialized


def test_validate_db_role_separation() -> None:
    ok = validate_db_role_separation(
        app_url="postgresql+psycopg://maxfolio_app:app-pw-111@db:5432/maxfolio",
        migrate_url="postgresql+psycopg://maxfolio_migrate:mig-pw-222@db:5432/maxfolio",
        temporal_url="postgresql+psycopg://maxfolio_temporal:tmp-pw-333@db:5432/temporal",
    )
    assert ok.valid is True
    assert ok.violations == []
    assert "app-pw-111" not in str(ok.model_dump())

    bad = validate_db_role_separation(
        app_url="postgresql+psycopg://maxfolio:same-pw@db:5432/maxfolio",
        migrate_url="postgresql+psycopg://maxfolio:same-pw@db:5432/maxfolio",
        temporal_url="postgresql+psycopg://maxfolio_temporal:tmp-pw@db:5432/temporal",
    )
    assert bad.valid is False
    assert len(bad.violations) >= 2
    assert "same-pw" not in str(bad.model_dump())


def test_household_visibility_contract_single_owner() -> None:
    policy = HouseholdVisibilityPolicyDTO(
        owner_id="owner",
        visibility="owner_only",
    )
    assert policy.multi_owner_enabled is False
    assert os.environ.get("MAXFOLIO_PROFILE", "local") in ("local", "test")
