"""API integration tests for M23b /api/v1/recovery/* endpoints."""

from __future__ import annotations

import base64
import os
from pathlib import Path
from typing import cast

import pytest
from fastapi.testclient import TestClient
from maxfolio import api as api_module
from maxfolio.db import Base
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool


def _client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> TestClient:
    test_engine = create_engine(
        "sqlite://",
        future=True,
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(test_engine)
    monkeypatch.setattr(api_module, "engine", lambda: test_engine)
    monkeypatch.setenv("MAXFOLIO_AUTH_MODE", "local_optional")
    monkeypatch.setenv(
        "MAXFOLIO_BACKUP_KEY",
        base64.b64encode(os.urandom(32)).decode("ascii"),
    )
    monkeypatch.setenv(
        "MAXFOLIO_VAULT_MASTER_KEY",
        base64.b64encode(os.urandom(32)).decode("ascii"),
    )
    monkeypatch.setenv("MAXFOLIO_BACKUP_DIR", str(tmp_path / "backups"))
    return TestClient(api_module.app, base_url="http://127.0.0.1")


def test_recovery_api_full_lifecycle(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    client = _client(tmp_path, monkeypatch)

    status = client.get("/api/v1/recovery/status?environment=simulated")
    assert status.status_code == 200
    assert status.json()["gate"]["status"] == "open"
    assert status.json()["startup_validation"]["ready_for_side_effects"] is True

    # Save policy with ChaCha20-Poly1305 & enhanced RPO
    pol = client.put(
        "/api/v1/recovery/policies",
        json={
            "environment": "simulated",
            "cipher_suite": "chacha20-poly1305",
            "chunk_size_bytes": 4096,
            "retention_days": 14,
            "rpo_tier": "enhanced",
            "wal_enabled": True,
            "file_mounts": [],
            "destinations": [
                {"kind": "local", "name": "local-primary", "enabled": True},
                {"kind": "simulated_offsite", "name": "offsite-sim", "enabled": True},
            ],
        },
    )
    assert pol.status_code == 200
    assert pol.json()["cipher_suite"] == "chacha20-poly1305"

    # Create encrypted backup
    created = client.post(
        "/api/v1/recovery/backups",
        json={
            "environment": "simulated",
            "schema_revision": "0018",
            "workflow_states": [
                {
                    "workflow_id": "wf-ro-1",
                    "kind": "research",
                    "side_effecting": False,
                    "unknown_lease": False,
                },
                {
                    "workflow_id": "wf-ord-1",
                    "kind": "order_submit",
                    "side_effecting": True,
                    "unknown_lease": False,
                },
            ],
        },
    )
    assert created.status_code == 200
    created_body = cast(dict[str, object], created.json())
    backup_id = str(created_body["backup_id"])
    assert created_body["cipher_suite"] == "chacha20-poly1305"

    # Verify manifest
    verified = client.post(f"/api/v1/recovery/backups/{backup_id}/verify")
    assert verified.status_code == 200
    assert cast(dict[str, object], verified.json())["status"] == "verified"

    # Non-isolated restore drill rejected
    bad_drill = client.post(
        "/api/v1/recovery/drills",
        json={
            "backup_id": backup_id,
            "target_environment": "simulated",
            "isolated_target": False,
        },
    )
    assert bad_drill.status_code == 422

    # Isolated restore drill succeeds & gates environment
    drill = client.post(
        "/api/v1/recovery/drills",
        json={
            "backup_id": backup_id,
            "target_environment": "simulated",
            "isolated_target": True,
        },
    )
    assert drill.status_code == 200
    drill_body = cast(dict[str, object], drill.json())
    drill_id = str(drill_body["drill_id"])
    assert drill_body["analytics_deferred_until_verified"] is True
    assert drill_body["reconciliation_required"] is True

    # Reconcile gate
    rec = client.post(
        "/api/v1/recovery/reconcile",
        json={
            "environment": "simulated",
            "drill_id": drill_id,
            "confirmation_phrase": "REACTIVATE SIMULATED",
            "reason": "API integration verification",
        },
    )
    assert rec.status_code == 200
    assert cast(dict[str, object], rec.json())["status"] == "open"

    # Host ownership acquire & handover
    lease1 = client.post(
        "/api/v1/recovery/host-ownership/acquire",
        json={
            "environment": "simulated",
            "owner_host_id": "host-a",
            "ttl_seconds": 300,
        },
    )
    assert lease1.status_code == 200
    token = cast(int, cast(dict[str, object], lease1.json())["fencing_token"])

    lease2 = client.post(
        "/api/v1/recovery/host-ownership/handover",
        json={
            "environment": "simulated",
            "current_host_id": "host-a",
            "new_host_id": "host-b",
            "expected_fencing_token": token,
            "ttl_seconds": 300,
        },
    )
    assert lease2.status_code == 200
    assert cast(dict[str, object], lease2.json())["fencing_token"] == token + 1

    # Deployment gate create -> drain -> approve
    gate = client.post(
        "/api/v1/recovery/deployment-gates",
        json={
            "environment": "simulated",
            "image_version": "0.2.0",
            "architectures": ["amd64", "arm64"],
            "schema_revision": "0018",
            "rollback_version": "0.1.0",
        },
    )
    assert gate.status_code == 200
    gate_id = str(cast(dict[str, object], gate.json())["gate_id"])

    assert (
        client.post(
            f"/api/v1/recovery/deployment-gates/{gate_id}/approve",
            json={"confirmation_phrase": "DEPLOY SIMULATED 0.2.0"},
        ).status_code
        == 422
    )
    assert (
        client.post(f"/api/v1/recovery/deployment-gates/{gate_id}/drain").status_code
        == 200
    )
    approved = client.post(
        f"/api/v1/recovery/deployment-gates/{gate_id}/approve",
        json={"confirmation_phrase": "DEPLOY SIMULATED 0.2.0"},
    )
    assert approved.status_code == 200
    assert cast(dict[str, object], approved.json())["status"] == "approved"

    audits = client.get("/api/v1/recovery/audit-events?environment=simulated")
    assert audits.status_code == 200
    assert len(cast(list[object], audits.json())) >= 5
