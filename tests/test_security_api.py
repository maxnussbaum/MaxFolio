"""API integration tests for M23a security middleware and /api/v1/security/* routes."""

from __future__ import annotations

import os
from collections.abc import Generator
from typing import cast

import pytest
from fastapi.testclient import TestClient
from maxfolio import api as api_mod
from maxfolio.db import Base, engine
from maxfolio.security import SESSION_COOKIE_NAME, UNLOCK_CONFIRMATION_PHRASE
from sqlalchemy import create_engine
from sqlalchemy.pool import StaticPool


@pytest.fixture()
def isolated_api_client(
    monkeypatch: pytest.MonkeyPatch,
) -> Generator[TestClient, None, None]:
    db_engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(db_engine)
    monkeypatch.setattr(api_mod, "engine", lambda: db_engine)
    monkeypatch.setenv("MAXFOLIO_AUTH_MODE", "local_optional")
    with TestClient(api_mod.app) as client:
        yield client
    engine.cache_clear()


def test_public_status_and_no_store_header(isolated_api_client: TestClient) -> None:
    resp = isolated_api_client.get("/api/v1/status")
    assert resp.status_code == 200
    assert resp.headers.get("cache-control") == "no-store"
    assert resp.json()["execution"] == "disabled"


def test_remote_request_requires_auth_fail_closed(
    isolated_api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # Auth required mode blocks unauthenticated loopback protected endpoints too
    monkeypatch.setenv("MAXFOLIO_AUTH_MODE", "required")
    resp = isolated_api_client.get("/api/v1/security/sessions")
    assert resp.status_code == 401
    assert resp.headers.get("cache-control") == "no-store"

    # Security status remains readable
    status_resp = isolated_api_client.get("/api/v1/security/status")
    assert status_resp.status_code == 200
    assert status_resp.json()["remote_access_requires_auth"] is True
    assert status_resp.json()["auth_required"] is True


def test_bootstrap_login_lockdown_and_logout_flow(
    isolated_api_client: TestClient,
) -> None:
    # Bootstrap owner
    boot = isolated_api_client.post(
        "/api/v1/security/bootstrap",
        json={"password": "strong-owner-password-42!", "require_auth": True},
    )
    assert boot.status_code == 200
    boot_data = cast(dict[str, object], boot.json())
    codes = cast(list[str], boot_data["recovery_codes"])
    assert len(codes) == 8

    # Now protected endpoint requires auth
    denied = isolated_api_client.get("/api/v1/security/sessions")
    assert denied.status_code == 401

    # Login sets HttpOnly cookie
    login = isolated_api_client.post(
        "/api/v1/security/login",
        json={"password": "strong-owner-password-42!", "client_label": "pytest"},
    )
    assert login.status_code == 200
    set_cookie = login.headers.get("set-cookie", "").lower()
    assert SESSION_COOKIE_NAME in set_cookie
    assert "httponly" in set_cookie
    assert "samesite=strict" in set_cookie

    # Authenticated session lists sessions
    sessions = isolated_api_client.get("/api/v1/security/sessions")
    assert sessions.status_code == 200
    assert len(cast(list[object], sessions.json())) == 1

    # Remote bootstrap is rejected fail-closed with 403
    remote_boot = isolated_api_client.post(
        "/api/v1/security/bootstrap",
        headers={"host": "10.0.0.5:8080"},
        json={"password": "attacker-password-1234!", "require_auth": True},
    )
    assert remote_boot.status_code in (400, 403)

    # Trigger persistent lockdown (must revoke all active sessions)
    locked = isolated_api_client.post(
        "/api/v1/security/lockdown/trigger",
        json={"reason": "operator test lockdown"},
    )
    assert locked.status_code == 200
    assert locked.json()["active"] is True

    # Pre-lockdown session is revoked immediately
    revoked_check = isolated_api_client.get("/api/v1/security/sessions")
    assert revoked_check.status_code == 401

    # Re-login (lockdown-exempt) so owner can reauth and clear lockdown
    relogin = isolated_api_client.post(
        "/api/v1/security/login",
        json={"password": "strong-owner-password-42!", "client_label": "pytest-unlock"},
    )
    assert relogin.status_code == 200

    # Mutating non-exempt route is blocked with 423 Locked
    blocked = isolated_api_client.post(
        "/api/v1/security/machine-identities",
        json={
            "name": "research-bot",
            "environment": "research",
            "scopes": ["research_read"],
        },
    )
    assert blocked.status_code == 423

    # Clear lockdown rejects wrong phrase
    bad_clear = isolated_api_client.post(
        "/api/v1/security/lockdown/clear",
        json={"confirmation_phrase": "nope", "reason": "trying"},
    )
    assert bad_clear.status_code == 422

    # Reauth + clear lockdown succeeds
    reauth = isolated_api_client.post(
        "/api/v1/security/reauth",
        json={"password": "strong-owner-password-42!"},
    )
    assert reauth.status_code == 200
    cleared = isolated_api_client.post(
        "/api/v1/security/lockdown/clear",
        json={
            "confirmation_phrase": UNLOCK_CONFIRMATION_PHRASE,
            "reason": "verified safe",
        },
    )
    assert cleared.status_code == 200
    assert cleared.json()["active"] is False
    assert "verified safe" in cleared.json()["reason"]

    # Create a research machine identity and confirm it gets 403 on owner-only endpoints
    mid_resp = isolated_api_client.post(
        "/api/v1/security/machine-identities",
        json={
            "name": "research-bot",
            "environment": "research",
            "scopes": ["research_read"],
        },
    )
    assert mid_resp.status_code == 200
    mid_token = cast(str, cast(dict[str, object], mid_resp.json())["token"])
    # Send machine bearer token without owner cookie
    isolated_api_client.cookies.clear()
    owner_only_denied = isolated_api_client.get(
        "/api/v1/security/sessions",
        headers={"Authorization": f"Bearer {mid_token}"},
    )
    assert owner_only_denied.status_code == 403
    audit_denied = isolated_api_client.get(
        "/api/v1/security/audit-events",
        headers={"Authorization": f"Bearer {mid_token}"},
    )
    assert audit_denied.status_code == 403
    lockdown_denied = isolated_api_client.post(
        "/api/v1/security/lockdown/trigger",
        headers={"Authorization": f"Bearer {mid_token}"},
        json={"reason": "should be denied"},
    )
    assert lockdown_denied.status_code == 403

    # Log back in as owner for remaining checks
    login2 = isolated_api_client.post(
        "/api/v1/security/login",
        json={"password": "strong-owner-password-42!", "client_label": "pytest-final"},
    )
    assert login2.status_code == 200

    # Diagnostic check denies research reading broker_live
    cred_check = isolated_api_client.post(
        "/api/v1/security/check-credential-access",
        json={
            "caller_environment": "research",
            "caller_role": "research_worker",
            "secret_environment": "live",
            "secret_purpose": "broker_live",
        },
    )
    assert cred_check.status_code == 200
    assert cred_check.json()["allowed"] is False

    # Audit events recorded without secrets
    audit = isolated_api_client.get("/api/v1/security/audit-events")
    assert audit.status_code == 200
    assert "strong-owner-password-42!" not in audit.text

    # Logout revokes session
    logout = isolated_api_client.post("/api/v1/security/logout")
    assert logout.status_code == 200
    after_logout = isolated_api_client.get("/api/v1/security/sessions")
    assert after_logout.status_code == 401
    assert os.environ.get("MAXFOLIO_PROFILE", "local") in ("local", "test")
