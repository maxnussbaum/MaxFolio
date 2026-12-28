"""Tests for M23b encrypted backups, manifests, restore drills, reconciliation gate, host fencing, and deploy gates."""

from __future__ import annotations

import base64
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import cast

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st
from maxfolio.db import Base
from maxfolio.recovery import (
    BackupCryptoError,
    BackupDestinationError,
    BackupKeyConfigError,
    BackupPolicyInput,
    CipherSuite,
    DeploymentGateError,
    EnvBackupKeyProvider,
    HostOwnershipError,
    LocalFilesystemDestination,
    RecoveryGateError,
    SimulatedGoogleDriveDestination,
    SimulatedOffsiteDestination,
    StaticBackupKeyProvider,
    WorkflowResumeCandidate,
    acquire_host_ownership,
    approve_deployment_gate,
    check_recovery_gate_allows_side_effects,
    classify_workflow_resume,
    complete_post_restore_reconciliation,
    create_deployment_gate,
    create_encrypted_backup,
    decrypt_backup_bundle,
    encrypt_backup_bundle,
    get_backup_policy,
    handover_host_ownership,
    list_recovery_audit_events,
    mark_deployment_drained,
    request_schema_upgrade_drain,
    rewrap_backup_dek,
    run_isolated_restore_drill,
    upsert_backup_policy,
    validate_startup_state,
    verify_backup_manifest,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session, sessionmaker

_NOW = datetime(2026, 12, 28, 12, 0, 0, tzinfo=UTC)


def _new_key_provider(seed: int = 1) -> StaticBackupKeyProvider:
    raw = bytes([(seed * 37 + idx * 13) % 256 for idx in range(32)])
    return StaticBackupKeyProvider(raw)


def _session_factory() -> sessionmaker[Session]:
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    return sessionmaker(bind=engine, expire_on_commit=False)


# ---------------------------------------------------------------------------
# Key separation & provider validation (Q386, Q398)
# ---------------------------------------------------------------------------


def test_env_backup_key_rejects_vault_key_reuse(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    shared_b64 = base64.b64encode(os.urandom(32)).decode("ascii")
    monkeypatch.setenv("MAXFOLIO_BACKUP_KEY", shared_b64)
    monkeypatch.setenv("MAXFOLIO_VAULT_MASTER_KEY", shared_b64)
    provider = EnvBackupKeyProvider()
    with pytest.raises(BackupKeyConfigError, match="distinct"):
        provider.get_master_key()


def test_env_backup_key_rejects_wrong_length(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(
        "MAXFOLIO_BACKUP_KEY", base64.b64encode(b"short").decode("ascii")
    )
    monkeypatch.delenv("MAXFOLIO_VAULT_MASTER_KEY", raising=False)
    provider = EnvBackupKeyProvider()
    with pytest.raises(BackupKeyConfigError, match="32 bytes"):
        provider.get_master_key()


# ---------------------------------------------------------------------------
# Envelope + chunked AEAD encryption & tamper rejection (Q386)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("cipher_suite", ["aes-256-gcm", "chacha20-poly1305"])
@pytest.mark.parametrize("payload_len", [0, 1, 1023, 1024, 1025, 4096])
def test_encrypt_decrypt_roundtrip_both_ciphers(
    cipher_suite: str, payload_len: int
) -> None:
    provider = _new_key_provider(1)
    payload = bytes([i % 251 for i in range(payload_len)])
    bundle = encrypt_backup_bundle(
        payload=payload,
        backup_id="bkp-test-001",
        environment="simulated",
        schema_revision="0018",
        key_provider=provider,
        cipher_suite=cast(CipherSuite, cipher_suite),
        chunk_size_bytes=1024,
        rpo_tier="enhanced",
        wal_lsn="0/16B6A20",
        wal_segment="000000010000000000000016",
        components=["database", "workflow_state", "file_mounts"],
        source_host="host-a",
        now=_NOW,
    )
    assert bundle.manifest.cipher_suite == cipher_suite
    assert bundle.manifest.kek_id == provider.get_kek_id()
    assert bundle.manifest.chunk_count >= 1
    assert len(bundle.chunks) == bundle.manifest.chunk_count
    decrypted = decrypt_backup_bundle(bundle=bundle, key_provider=provider)
    assert decrypted == payload


@given(
    payload=st.binary(min_size=0, max_size=5000),
    chunk_size=st.integers(min_value=1024, max_value=2048),
    cipher_suite=st.sampled_from(["aes-256-gcm", "chacha20-poly1305"]),
)
@settings(max_examples=25, deadline=None)
def test_hypothesis_chunked_aead_roundtrip(
    payload: bytes, chunk_size: int, cipher_suite: str
) -> None:
    provider = _new_key_provider(7)
    bundle = encrypt_backup_bundle(
        payload=payload,
        backup_id="bkp-prop-001",
        environment="research",
        schema_revision="0018",
        key_provider=provider,
        cipher_suite=cast(CipherSuite, cipher_suite),
        chunk_size_bytes=chunk_size,
        rpo_tier="standard",
        wal_lsn=None,
        wal_segment=None,
        components=["database"],
        source_host="prop-host",
        now=_NOW,
    )
    assert decrypt_backup_bundle(bundle=bundle, key_provider=provider) == payload


def test_tamper_ciphertext_rejected() -> None:
    provider = _new_key_provider(2)
    bundle = encrypt_backup_bundle(
        payload=b"sensitive-synthetic-ledger-state" * 80,
        backup_id="bkp-tamper-ct",
        environment="simulated",
        schema_revision="0018",
        key_provider=provider,
        cipher_suite="aes-256-gcm",
        chunk_size_bytes=1024,
        rpo_tier="standard",
        wal_lsn=None,
        wal_segment=None,
        components=["database"],
        source_host="host-a",
        now=_NOW,
    )
    corrupted = bytearray(bundle.chunks[0])
    corrupted[-1] ^= 0xFF
    bundle.chunks[0] = bytes(corrupted)
    with pytest.raises(BackupCryptoError):
        decrypt_backup_bundle(bundle=bundle, key_provider=provider)


def test_tamper_chunk_reorder_and_truncation_rejected() -> None:
    provider = _new_key_provider(3)
    bundle = encrypt_backup_bundle(
        payload=b"chunk-order-matter" * 200,
        backup_id="bkp-tamper-order",
        environment="simulated",
        schema_revision="0018",
        key_provider=provider,
        cipher_suite="aes-256-gcm",
        chunk_size_bytes=1024,
        rpo_tier="standard",
        wal_lsn=None,
        wal_segment=None,
        components=["database"],
        source_host="host-a",
        now=_NOW,
    )
    assert len(bundle.chunks) >= 2
    swapped = bundle.model_copy(
        update={"chunks": [bundle.chunks[1], bundle.chunks[0], *bundle.chunks[2:]]}
    )
    with pytest.raises(BackupCryptoError):
        decrypt_backup_bundle(bundle=swapped, key_provider=provider)

    truncated = bundle.model_copy(update={"chunks": bundle.chunks[:-1]})
    with pytest.raises(BackupCryptoError):
        decrypt_backup_bundle(bundle=truncated, key_provider=provider)


def test_tamper_manifest_environment_downgrade_rejected() -> None:
    provider = _new_key_provider(4)
    bundle = encrypt_backup_bundle(
        payload=b"synthetic-state",
        backup_id="bkp-tamper-manifest",
        environment="live",
        schema_revision="0018",
        key_provider=provider,
        cipher_suite="aes-256-gcm",
        chunk_size_bytes=1024,
        rpo_tier="pitr",
        wal_lsn="0/2000000",
        wal_segment="000000010000000000000020",
        components=["database"],
        source_host="prod-a",
        now=_NOW,
    )
    forged_manifest = bundle.manifest.model_copy(update={"environment": "simulated"})
    forged = bundle.model_copy(update={"manifest": forged_manifest})
    with pytest.raises(BackupCryptoError, match="tampered|manifest"):
        decrypt_backup_bundle(bundle=forged, key_provider=provider)


def test_wrong_kek_and_dek_rewrap_rotation() -> None:
    old_kek = _new_key_provider(10)
    new_kek = _new_key_provider(20)
    payload = b"rotate-me-without-rewriting-chunks" * 50
    bundle = encrypt_backup_bundle(
        payload=payload,
        backup_id="bkp-rotate-001",
        environment="simulated",
        schema_revision="0018",
        key_provider=old_kek,
        cipher_suite="chacha20-poly1305",
        chunk_size_bytes=1024,
        rpo_tier="enhanced",
        wal_lsn=None,
        wal_segment=None,
        components=["database", "workflow_state"],
        source_host="host-a",
        now=_NOW,
    )
    with pytest.raises(BackupCryptoError):
        decrypt_backup_bundle(bundle=bundle, key_provider=new_kek)

    rotated = rewrap_backup_dek(
        bundle=bundle,
        old_key_provider=old_kek,
        new_key_provider=new_kek,
    )
    assert rotated.chunks == bundle.chunks
    assert rotated.manifest.kek_id == new_kek.get_kek_id()
    assert decrypt_backup_bundle(bundle=rotated, key_provider=new_kek) == payload


# ---------------------------------------------------------------------------
# Independent Destinations (Q387)
# ---------------------------------------------------------------------------


def test_independent_destinations_local_offsite_and_optional_gdrive(
    tmp_path: Path,
) -> None:
    provider = _new_key_provider(5)
    bundle = encrypt_backup_bundle(
        payload=b"multi-dest-payload",
        backup_id="bkp-dest-001",
        environment="simulated",
        schema_revision="0018",
        key_provider=provider,
        cipher_suite="aes-256-gcm",
        chunk_size_bytes=1024,
        rpo_tier="standard",
        wal_lsn=None,
        wal_segment=None,
        components=["database", "file_mounts"],
        source_host="host-a",
        now=_NOW,
    )

    local_dest = LocalFilesystemDestination(base_dir=tmp_path / "backups")
    local_result = local_dest.write_bundle(bundle)
    assert local_result.status == "stored"
    loaded = local_dest.read_bundle(bundle.manifest.backup_id)
    assert (
        decrypt_backup_bundle(bundle=loaded, key_provider=provider)
        == b"multi-dest-payload"
    )

    offsite = SimulatedOffsiteDestination(name="offsite-s3-sim")
    assert offsite.write_bundle(bundle).status == "stored"

    disabled_gdrive = SimulatedGoogleDriveDestination(enabled=False)
    with pytest.raises(BackupDestinationError, match="disabled"):
        disabled_gdrive.write_bundle(bundle)

    enabled_gdrive = SimulatedGoogleDriveDestination(enabled=True)
    gdrive_result = enabled_gdrive.write_bundle(bundle)
    assert gdrive_result.status == "stored"
    assert gdrive_result.simulated is True


# ---------------------------------------------------------------------------
# Full DB lifecycle: backup, verify, isolated drill, reconciliation gate,
# startup validation, safe-only resume (Q365-Q367, Q388-Q392, Q400)
# ---------------------------------------------------------------------------


def test_full_backup_drill_and_reconciliation_lifecycle(tmp_path: Path) -> None:
    sf = _session_factory()
    provider = _new_key_provider(11)
    backup_dir = tmp_path / "bkp"
    mount_dir = tmp_path / "mounts"
    mount_dir.mkdir()
    (mount_dir / "settings.toml").write_text("mode = 'synthetic'\n", encoding="utf-8")

    with sf() as session:
        policy = upsert_backup_policy(
            session,
            BackupPolicyInput(
                environment="simulated",
                cipher_suite="aes-256-gcm",
                chunk_size_bytes=2048,
                retention_days=30,
                rpo_tier="pitr",
                wal_enabled=True,
                file_mounts=[str(mount_dir)],
                destinations=[
                    {"kind": "local", "name": "local-primary", "enabled": True},
                    {
                        "kind": "simulated_offsite",
                        "name": "offsite-sim",
                        "enabled": True,
                    },
                    {
                        "kind": "simulated_gdrive",
                        "name": "gdrive-opt",
                        "enabled": False,
                    },
                ],
            ),
            actor_id="operator",
            now=_NOW,
        )
        assert policy.rpo_tier == "pitr"
        assert policy.wal_enabled is True
        assert get_backup_policy(session, "simulated").cipher_suite == "aes-256-gcm"

        backup = create_encrypted_backup(
            session,
            environment="simulated",
            key_provider=provider,
            local_backup_dir=backup_dir,
            workflow_states=[
                {
                    "workflow_id": "wf-read-1",
                    "kind": "research_read",
                    "side_effecting": False,
                    "unknown_lease": False,
                },
                {
                    "workflow_id": "wf-order-1",
                    "kind": "order_submit",
                    "side_effecting": True,
                    "unknown_lease": False,
                },
            ],
            schema_revision="0018",
            wal_lsn="0/3000000",
            wal_segment="000000010000000000000030",
            source_host="host-a",
            actor_id="operator",
            now=_NOW,
        )
        assert backup.status == "created"
        assert backup.bundle_path is not None
        assert len(backup.destination_statuses) == 3

        verified = verify_backup_manifest(
            session,
            backup_id=backup.backup_id,
            key_provider=provider,
            actor_id="operator",
            now=_NOW,
        )
        assert verified.status == "verified"

        # Non-isolated target must fail closed
        with pytest.raises(RecoveryGateError, match="isolated"):
            run_isolated_restore_drill(
                session,
                backup_id=backup.backup_id,
                target_environment="live",
                isolated_target=False,
                key_provider=provider,
                actor_id="operator",
                now=_NOW,
            )

        # Isolated restore drill succeeds, verifies core before analytics, gates target
        drill = run_isolated_restore_drill(
            session,
            backup_id=backup.backup_id,
            target_environment="simulated",
            isolated_target=True,
            key_provider=provider,
            actor_id="operator",
            now=_NOW,
        )
        assert drill.status == "completed"
        assert drill.manifest_verified is True
        assert drill.integrity_passed is True
        assert drill.analytics_deferred_until_verified is True
        assert drill.reconciliation_required is True
        assert "wf-read-1" in drill.safe_workflows_resumed
        assert "wf-order-1" in drill.unsafe_workflows_held

        # Side effects must be blocked while reconciliation_required
        assert check_recovery_gate_allows_side_effects(session, "simulated") is False

        # Wrong confirmation phrase rejected
        with pytest.raises(RecoveryGateError, match="REACTIVATE SIMULATED"):
            complete_post_restore_reconciliation(
                session,
                environment="simulated",
                drill_id=drill.drill_id,
                confirmation_phrase="YES",
                reason="Operator check",
                actor_id="operator",
                now=_NOW,
            )

        # Correct phrase clears gate
        gate = complete_post_restore_reconciliation(
            session,
            environment="simulated",
            drill_id=drill.drill_id,
            confirmation_phrase="REACTIVATE SIMULATED",
            reason="Verified synthetic rows and workflow state",
            actor_id="operator",
            now=_NOW + timedelta(minutes=5),
        )
        assert gate.status == "open"
        assert check_recovery_gate_allows_side_effects(session, "simulated") is True

        # Startup validation passes when gate open & schema matches
        startup = validate_startup_state(
            session,
            environment="simulated",
            expected_schema_revision="0018",
            backup_key_provider=provider,
            vault_key_bytes=os.urandom(32),
            now=_NOW + timedelta(minutes=6),
        )
        assert startup.ready_for_side_effects is True
        assert startup.schema_matches is True

        # Safe-only resume classification
        resumed, held = classify_workflow_resume(
            [
                WorkflowResumeCandidate(
                    workflow_id="w1",
                    kind="research_read",
                    side_effecting=False,
                    unknown_lease=False,
                ),
                WorkflowResumeCandidate(
                    workflow_id="w2",
                    kind="price_refresh",
                    side_effecting=False,
                    unknown_lease=True,
                ),
                WorkflowResumeCandidate(
                    workflow_id="w3",
                    kind="order_submit",
                    side_effecting=True,
                    unknown_lease=False,
                ),
            ]
        )
        assert resumed == ["w1"]
        assert held == ["w2", "w3"]

        # Audit trail contains zero key bytes or secret phrases
        events = list_recovery_audit_events(session, environment="simulated")
        assert len(events) >= 4
        raw_audit = json.dumps([e.model_dump() for e in events])
        key_b64 = base64.b64encode(provider.get_master_key()).decode("ascii")
        assert key_b64 not in raw_audit


# ---------------------------------------------------------------------------
# Host migration single-owner fencing (Q393) & deploy/drain/rollback gates
# (Q394-Q397, Q400)
# ---------------------------------------------------------------------------


def test_host_ownership_single_owner_fencing() -> None:
    sf = _session_factory()
    with sf() as session:
        lease1 = acquire_host_ownership(
            session,
            environment="live",
            owner_host_id="host-old",
            ttl_seconds=300,
            actor_id="operator",
            now=_NOW,
        )
        assert lease1.fencing_token == 1

        # Second competing host cannot acquire active lease without handover
        with pytest.raises(HostOwnershipError, match="already owned"):
            acquire_host_ownership(
                session,
                environment="live",
                owner_host_id="host-new",
                ttl_seconds=300,
                actor_id="operator",
                now=_NOW + timedelta(seconds=10),
            )

        # Stale fencing token rejected on handover
        with pytest.raises(HostOwnershipError, match="fencing"):
            handover_host_ownership(
                session,
                environment="live",
                current_host_id="host-old",
                new_host_id="host-new",
                expected_fencing_token=99,
                ttl_seconds=300,
                actor_id="operator",
                now=_NOW + timedelta(seconds=20),
            )

        lease2 = handover_host_ownership(
            session,
            environment="live",
            current_host_id="host-old",
            new_host_id="host-new",
            expected_fencing_token=1,
            ttl_seconds=300,
            actor_id="operator",
            now=_NOW + timedelta(seconds=20),
        )
        assert lease2.owner_host_id == "host-new"
        assert lease2.fencing_token == 2


def test_deployment_gate_requires_drain_multiarch_rollback_and_approval(
    tmp_path: Path,
) -> None:
    sf = _session_factory()
    provider = _new_key_provider(15)
    with sf() as session:
        # Must include both amd64 and arm64
        with pytest.raises(DeploymentGateError, match="arm64"):
            create_deployment_gate(
                session,
                environment="live",
                image_version="0.2.0",
                architectures=["amd64"],
                schema_revision="0018",
                rollback_version="0.1.0",
                rollback_backup_id=None,
                actor_id="operator",
                now=_NOW,
            )

        gate = create_deployment_gate(
            session,
            environment="live",
            image_version="0.2.0",
            architectures=["amd64", "arm64"],
            schema_revision="0018",
            rollback_version="0.1.0",
            rollback_backup_id=None,
            actor_id="operator",
            now=_NOW,
        )
        assert gate.drain_completed is False
        assert gate.status == "pending"

        # Approval blocked before drain
        with pytest.raises(DeploymentGateError, match="drain"):
            approve_deployment_gate(
                session,
                gate_id=gate.gate_id,
                confirmation_phrase="DEPLOY LIVE 0.2.0",
                actor_id="operator",
                now=_NOW,
            )

        request_schema_upgrade_drain(
            session, environment="live", actor_id="operator", now=_NOW
        )
        assert check_recovery_gate_allows_side_effects(session, "live") is False

        drained = mark_deployment_drained(
            session, gate_id=gate.gate_id, actor_id="operator", now=_NOW
        )
        assert drained.drain_completed is True
        assert drained.status == "drained"

        # Wrong phrase rejected
        with pytest.raises(DeploymentGateError, match="DEPLOY LIVE 0.2.0"):
            approve_deployment_gate(
                session,
                gate_id=gate.gate_id,
                confirmation_phrase="SHIP IT",
                actor_id="operator",
                now=_NOW,
            )

        approved = approve_deployment_gate(
            session,
            gate_id=gate.gate_id,
            confirmation_phrase="DEPLOY LIVE 0.2.0",
            actor_id="operator",
            now=_NOW,
        )
        assert approved.status == "approved"

        # Without rollback_version or verified backup, creation fails closed
        backup = create_encrypted_backup(
            session,
            environment="live",
            key_provider=provider,
            local_backup_dir=tmp_path / "live_bkp",
            workflow_states=[],
            schema_revision="0018",
            wal_lsn=None,
            wal_segment=None,
            source_host="host-new",
            actor_id="operator",
            now=_NOW,
        )
        with pytest.raises(DeploymentGateError, match="rollback"):
            create_deployment_gate(
                session,
                environment="live",
                image_version="0.3.0",
                architectures=["amd64", "arm64"],
                schema_revision="0019",
                rollback_version=None,
                rollback_backup_id=backup.backup_id,  # unverified!
                actor_id="operator",
                now=_NOW,
            )

        # Empty image version rejected
        with pytest.raises(DeploymentGateError, match="non-empty"):
            create_deployment_gate(
                session,
                environment="live",
                image_version="   ",
                architectures=["amd64", "arm64"],
                schema_revision="0019",
                rollback_version="0.1.0",
                rollback_backup_id=None,
                actor_id="operator",
                now=_NOW,
            )

        # Verified backup from a different environment cannot satisfy live rollback
        research_bkp = create_encrypted_backup(
            session,
            environment="research",
            key_provider=provider,
            local_backup_dir=tmp_path / "res_bkp",
            workflow_states=[],
            schema_revision="0018",
            wal_lsn=None,
            wal_segment=None,
            source_host="host-res",
            actor_id="operator",
            now=_NOW,
        )
        verify_backup_manifest(
            session,
            backup_id=research_bkp.backup_id,
            key_provider=provider,
            actor_id="operator",
            now=_NOW,
        )
        with pytest.raises(DeploymentGateError, match="rollback"):
            create_deployment_gate(
                session,
                environment="live",
                image_version="0.3.1",
                architectures=["amd64", "arm64"],
                schema_revision="0019",
                rollback_version=None,
                rollback_backup_id=research_bkp.backup_id,
                actor_id="operator",
                now=_NOW,
            )

        # Approved deployment gate cannot be re-drained or re-approved
        with pytest.raises(DeploymentGateError, match="cannot be drained"):
            mark_deployment_drained(
                session, gate_id=approved.gate_id, actor_id="operator", now=_NOW
            )
        with pytest.raises(DeploymentGateError, match="cannot be approved"):
            approve_deployment_gate(
                session,
                gate_id=approved.gate_id,
                confirmation_phrase="DEPLOY LIVE 0.2.0",
                actor_id="operator",
                now=_NOW,
            )


def test_path_traversal_rejected_in_local_destination(tmp_path: Path) -> None:
    dest = LocalFilesystemDestination(base_dir=tmp_path / "backups")
    with pytest.raises(BackupDestinationError, match="invalid backup_id"):
        dest.read_bundle("../escape")
    with pytest.raises(BackupDestinationError, match="invalid backup_id"):
        dest.read_bundle("a/b")


def test_expired_lease_cannot_be_handed_over() -> None:
    sf = _session_factory()
    with sf() as session:
        lease = acquire_host_ownership(
            session,
            environment="simulated",
            owner_host_id="host-a",
            ttl_seconds=60,
            actor_id="operator",
            now=_NOW,
        )
        with pytest.raises(HostOwnershipError, match="expired"):
            handover_host_ownership(
                session,
                environment="simulated",
                current_host_id="host-a",
                new_host_id="host-b",
                expected_fencing_token=lease.fencing_token,
                ttl_seconds=60,
                actor_id="operator",
                now=_NOW + timedelta(seconds=120),
            )


def test_env_backup_key_fails_closed_on_malformed_vault_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv(
        "MAXFOLIO_BACKUP_KEY", base64.b64encode(os.urandom(32)).decode("ascii")
    )
    monkeypatch.setenv("MAXFOLIO_VAULT_MASTER_KEY", "not-valid-base64!!!")
    with pytest.raises(BackupKeyConfigError):
        EnvBackupKeyProvider().get_master_key()
