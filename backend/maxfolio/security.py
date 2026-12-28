"""Owner access hardening, revocable sessions, encrypted secret vault, redaction, and persistent lockdown (M23a).

Satisfies Q401-Q438 and ADR 006 / ADR 010:
- Remote access requires authentication; loopback local-optional mode only before bootstrap (Q401-Q403).
- Single-owner Argon2id password auth with lockout, offline recovery codes, and Q408 visibility contract (Q405-Q411).
- Revocable opaque sessions and step-up re-authentication for sensitive actions (Q409, Q410).
- Revocable environment-scoped machine identities with fail-closed research isolation (Q428-Q430).
- Pluggable local AES-256-GCM encrypted secret vault with rotation/revocation and external master key (Q412-Q417).
- Allowlisted log redaction stripping secret and financial fields, plus opaque workflow references (Q418-Q420).
- Persistent global lockdown latch requiring explicit phrase + reason + step-up reauth to clear (Q436).
- Append-only redacted security audit trail (Q434).
- ADR 010 database role separation validator.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import os
import re
import secrets
import uuid
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime, timedelta
from typing import Final, Literal, Protocol
from urllib.parse import urlsplit

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .db import (
    AuthSessionRecord,
    MachineIdentityRecord,
    OwnerAccountRecord,
    OwnerRecoveryCodeRecord,
    SecurityAuditEventRecord,
    SecurityLockdownRecord,
    VaultSecretRecord,
)
from .degradation import sanitize_failure_reason
from .observability import (
    ALLOWED_TELEMETRY_KEYS,
    FORBIDDEN_FINANCIAL_KEYS,
    redact_metadata,
)

# ---------------------------------------------------------------------------
# Types & Constants
# ---------------------------------------------------------------------------

SecurityEnvironment = Literal["research", "simulated", "shadow", "live", "system"]
SecretStatus = Literal["active", "rotated", "revoked"]
AuditOutcome = Literal["allowed", "denied", "recorded"]
AuthMode = Literal["local_optional", "required"]

UNLOCK_CONFIRMATION_PHRASE: Final[str] = "UNLOCK SYSTEM"
SESSION_COOKIE_NAME: Final[str] = "maxfolio_session"
OWNER_SINGLETON_KEY: Final[str] = "owner"
LOCKDOWN_KEY: Final[str] = "global"
MAX_FAILED_ATTEMPTS: Final[int] = 5
LOCKOUT_DURATION_SECONDS: Final[int] = 900
DEFAULT_SESSION_TTL_SECONDS: Final[int] = 8 * 3600
DEFAULT_REAUTH_WINDOW_SECONDS: Final[int] = 300
MIN_PASSWORD_LENGTH: Final[int] = 12
RECOVERY_CODE_COUNT: Final[int] = 8

_LOOPBACK_HOSTS: Final[frozenset[str]] = frozenset(
    {"localhost", "127.0.0.1", "::1", "testserver"}
)

FORBIDDEN_SECRET_KEYS: Final[frozenset[str]] = frozenset(
    {
        "api_key",
        "authorization",
        "bearer",
        "client_secret",
        "cookie",
        "database_url",
        "db_password",
        "dsn",
        "master_key",
        "passphrase",
        "password",
        "password_hash",
        "private_key",
        "recovery_code",
        "secret",
        "session_token",
        "set-cookie",
        "token",
        "token_hash",
        "vault_key",
    }
)

_RESEARCH_DENIED_PURPOSES: Final[frozenset[str]] = frozenset(
    {
        "broker_live",
        "broker_paper",
        "execution",
        "db_migrate",
        "vault_master",
    }
)

_RESEARCH_DENIED_SCOPES: Final[frozenset[str]] = frozenset(
    {
        "execution",
        "order_submit",
        "broker_write",
        "secret_read:live",
        "secret_read:shadow",
        "secret_read:simulated",
        "admin",
        "db_migrate",
    }
)

_ALLOWED_ROLES_BY_PURPOSE: Final[dict[str, frozenset[str]]] = {
    "market_data_readonly": frozenset({"api", "worker", "research_worker", "owner"}),
    "broker_paper": frozenset({"api", "worker", "owner"}),
    "broker_live": frozenset({"worker", "owner"}),
    "execution": frozenset({"worker", "owner"}),
    "db_migrate": frozenset({"migrate", "owner"}),
    "vault_master": frozenset({"owner"}),
    "telemetry_optional": frozenset({"api", "worker", "owner"}),
}

_SUPERUSER_ROLE_NAMES: Final[frozenset[str]] = frozenset(
    {"maxfolio", "postgres", "admin", "root", "superuser"}
)

_BEARER_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"(?i)\bBearer\s+[A-Za-z0-9\-._~+/]+=*"
)
_URL_CRED_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"([a-zA-Z][a-zA-Z0-9+.-]*://)([^:@/\s]+):([^@/\s]+)@"
)
_PEM_PATTERN: Final[re.Pattern[str]] = re.compile(
    r"-----BEGIN [A-Z ]+-----.*?-----END [A-Z ]+-----", re.DOTALL
)
_PASSWORD_HASHER: Final[PasswordHasher] = PasswordHasher()


# ---------------------------------------------------------------------------
# Exceptions
# ---------------------------------------------------------------------------


class SecurityError(Exception):
    """Base error for security policy violations."""


class BootstrapConflictError(SecurityError):
    """Raised when owner bootstrap is attempted more than once."""


class AuthenticationError(SecurityError):
    """Raised when credentials are invalid or temporarily locked."""


class StepUpRequiredError(SecurityError):
    """Raised when a sensitive action lacks fresh step-up re-authentication."""


class CredentialIsolationError(SecurityError):
    """Raised when a caller violates environment or role credential isolation."""


class SecretStatusError(SecurityError):
    """Raised when accessing a rotated or revoked secret."""


class LockdownError(SecurityError):
    """Raised when persistent lockdown blocks an action or clear validation fails."""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _format_utc(dt: datetime) -> str:
    return _ensure_utc(dt).isoformat()


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex}"


def _sha256_hex(raw: str) -> str:
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def _strip_host_port(host_header: str) -> str:
    raw = host_header.strip().lower()
    if not raw:
        return ""
    if raw.startswith("["):
        end = raw.find("]")
        if end == -1:
            return ""
        return raw[1:end]
    if raw.count(":") == 1:
        return raw.split(":", 1)[0]
    return raw


def is_loopback_host(host_header: str) -> bool:
    """Return True only when the Host header resolves to an explicit loopback host."""
    return _strip_host_port(host_header) in _LOOPBACK_HOSTS


def get_auth_mode() -> AuthMode:
    raw = os.getenv("MAXFOLIO_AUTH_MODE", "local_optional").strip().lower()
    if raw == "required":
        return "required"
    return "local_optional"


def scrub_secret_text(value: str) -> str:
    """Scrub bearer tokens, URL credentials, and PEM blocks from a string."""
    cleaned = _PEM_PATTERN.sub("[REDACTED_PEM]", value)
    cleaned = _URL_CRED_PATTERN.sub(r"\1[REDACTED]:[REDACTED]@", cleaned)
    cleaned = _BEARER_PATTERN.sub("Bearer [REDACTED]", cleaned)
    return sanitize_failure_reason(cleaned)


def redact_log_record(
    raw: Mapping[str, object],
) -> dict[str, str | int | float | bool]:
    """Return a copy containing only allowlisted non-secret, non-financial scalar fields."""
    pre_filtered: dict[str, object] = {}
    for key, value in raw.items():
        lowered = key.strip().lower()
        if lowered in FORBIDDEN_SECRET_KEYS or lowered in FORBIDDEN_FINANCIAL_KEYS:
            continue
        if key not in ALLOWED_TELEMETRY_KEYS:
            continue
        if isinstance(value, str):
            pre_filtered[key] = scrub_secret_text(value)
        else:
            pre_filtered[key] = value
    return redact_metadata(pre_filtered)


def opaque_workflow_ref(kind: str, raw_id: str) -> str:
    """Return a deterministic opaque reference safe for Temporal IDs and logs (Q419)."""
    safe_kind = re.sub(r"[^a-z0-9_-]+", "-", kind.strip().lower()).strip("-") or "op"
    salt = os.getenv("MAXFOLIO_WORKFLOW_REF_SALT", "maxfolio-opaque-ref-v1")
    digest = hmac.new(
        salt.encode("utf-8"),
        f"{safe_kind}:{raw_id}".encode(),
        hashlib.sha256,
    ).hexdigest()[:16]
    return f"wf-{safe_kind}-{digest}"


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------


class HouseholdVisibilityPolicyDTO(BaseModel):
    """Minimal Q408 visibility contract while keeping single-owner model (Q407)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    owner_id: str = Field(min_length=1, max_length=64)
    visibility: Literal["owner_only", "household_readonly_planned"] = "owner_only"
    multi_owner_enabled: Literal[False] = False


class OwnerAccountStatusDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    bootstrapped: bool
    auth_required: bool
    reauth_window_seconds: int
    locked_until: str | None = None
    bootstrap_completed_at: str | None = None


class BootstrapOwnerResultDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    account: OwnerAccountStatusDTO
    recovery_codes: list[str]


class AuthSessionDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session_id: str
    client_label: str
    is_remote: bool
    reauthenticated_at: str
    expires_at: str
    revoked_at: str | None = None
    created_at: str


class MachineIdentityDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    identity_id: str
    name: str
    environment: SecurityEnvironment
    scopes: list[str]
    expires_at: str
    revoked_at: str | None = None
    last_used_at: str | None = None
    created_at: str


class VaultSecretMetadataDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    secret_id: str
    name: str
    environment: SecurityEnvironment
    purpose: str
    key_version: int
    status: SecretStatus
    rotated_from_id: str | None = None
    created_at: str
    revoked_at: str | None = None


class LockdownStatusDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    active: bool
    reason: str
    triggered_by: str
    triggered_at: str | None = None
    cleared_by: str | None = None
    cleared_at: str | None = None


class SecurityAuditEventDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    event_id: str
    event_type: str
    actor_kind: str
    actor_id: str
    environment: SecurityEnvironment
    outcome: AuditOutcome
    reason_code: str
    redacted_metadata: dict[str, str | int | float | bool]
    correlation_id: str | None = None
    created_at: str


class RoleSeparationReportDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    valid: bool
    app_role: str
    migrate_role: str
    temporal_role: str
    violations: list[str]


class SecurityStatusDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    auth_mode: AuthMode
    bootstrapped: bool
    auth_required: bool
    remote_access_requires_auth: bool
    lockdown: LockdownStatusDTO
    active_session_count: int
    active_machine_identity_count: int
    active_secret_count: int
    household_visibility: HouseholdVisibilityPolicyDTO
    research_credential_isolation: Literal["fail_closed"] = "fail_closed"


# ---------------------------------------------------------------------------
# Audit Logging (Q434)
# ---------------------------------------------------------------------------


def _narrow_env(value: str) -> SecurityEnvironment:
    if value == "research":
        return "research"
    if value == "simulated":
        return "simulated"
    if value == "shadow":
        return "shadow"
    if value == "live":
        return "live"
    return "system"


def _narrow_outcome(value: str) -> AuditOutcome:
    if value == "allowed":
        return "allowed"
    if value == "denied":
        return "denied"
    return "recorded"


def _narrow_secret_status(value: str) -> SecretStatus:
    if value == "active":
        return "active"
    if value == "rotated":
        return "rotated"
    return "revoked"


def append_security_audit_event(
    session: Session,
    *,
    event_type: str,
    actor_kind: str,
    actor_id: str,
    environment: SecurityEnvironment,
    outcome: AuditOutcome,
    reason_code: str,
    metadata: Mapping[str, object] | None = None,
    correlation_id: str | None = None,
    now: datetime | None = None,
) -> SecurityAuditEventDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    safe_meta = redact_log_record(metadata or {})
    record = SecurityAuditEventRecord(
        event_id=_new_id("sec"),
        event_type=event_type[:64],
        actor_kind=actor_kind[:32],
        actor_id=scrub_secret_text(actor_id)[:128],
        environment=environment,
        outcome=outcome,
        reason_code=reason_code[:64],
        redacted_metadata_json=dict(safe_meta),
        correlation_id=correlation_id[:128] if correlation_id else None,
        created_at=ts,
    )
    session.add(record)
    session.commit()
    return _audit_to_dto(record)


def _audit_to_dto(row: SecurityAuditEventRecord) -> SecurityAuditEventDTO:
    meta: dict[str, str | int | float | bool] = {}
    for k, v in row.redacted_metadata_json.items():
        if isinstance(v, (bool, int, float, str)):
            meta[k] = v
    return SecurityAuditEventDTO(
        event_id=row.event_id,
        event_type=row.event_type,
        actor_kind=row.actor_kind,
        actor_id=row.actor_id,
        environment=_narrow_env(row.environment),
        outcome=_narrow_outcome(row.outcome),
        reason_code=row.reason_code,
        redacted_metadata=meta,
        correlation_id=row.correlation_id,
        created_at=_format_utc(row.created_at),
    )


def list_security_audit_events(
    session: Session,
    *,
    limit: int = 100,
) -> list[SecurityAuditEventDTO]:
    bounded = max(1, min(limit, 500))
    rows = session.scalars(
        select(SecurityAuditEventRecord)
        .order_by(SecurityAuditEventRecord.created_at.desc())
        .limit(bounded)
    ).all()
    return [_audit_to_dto(row) for row in rows]


# ---------------------------------------------------------------------------
# Owner Bootstrap, Password Auth & Offline Recovery (Q403-Q411)
# ---------------------------------------------------------------------------


def _account_to_status(row: OwnerAccountRecord | None) -> OwnerAccountStatusDTO:
    if row is None:
        return OwnerAccountStatusDTO(
            bootstrapped=False,
            auth_required=get_auth_mode() == "required",
            reauth_window_seconds=DEFAULT_REAUTH_WINDOW_SECONDS,
            locked_until=None,
            bootstrap_completed_at=None,
        )
    return OwnerAccountStatusDTO(
        bootstrapped=True,
        auth_required=row.auth_required,
        reauth_window_seconds=row.reauth_window_seconds,
        locked_until=_format_utc(row.locked_until) if row.locked_until else None,
        bootstrap_completed_at=_format_utc(row.bootstrap_completed_at),
    )


def get_owner_account_status(session: Session) -> OwnerAccountStatusDTO:
    row = session.get(OwnerAccountRecord, OWNER_SINGLETON_KEY)
    return _account_to_status(row)


def is_owner_bootstrapped(session: Session) -> bool:
    return session.get(OwnerAccountRecord, OWNER_SINGLETON_KEY) is not None


def _validate_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise ValueError(
            f"Password must be at least {MIN_PASSWORD_LENGTH} characters long"
        )


def bootstrap_owner(
    session: Session,
    password: str,
    *,
    require_auth: bool = True,
    reauth_window_seconds: int = DEFAULT_REAUTH_WINDOW_SECONDS,
    now: datetime | None = None,
) -> BootstrapOwnerResultDTO:
    _validate_password(password)
    if reauth_window_seconds < 30 or reauth_window_seconds > 3600:
        raise ValueError("reauth_window_seconds must be between 30 and 3600")
    existing = session.get(OwnerAccountRecord, OWNER_SINGLETON_KEY)
    if existing is not None:
        raise BootstrapConflictError("Owner account is already bootstrapped")

    ts = _ensure_utc(now or datetime.now(UTC))
    pw_hash = _PASSWORD_HASHER.hash(password)
    account = OwnerAccountRecord(
        singleton_key=OWNER_SINGLETON_KEY,
        password_hash=pw_hash,
        auth_required=require_auth,
        reauth_window_seconds=reauth_window_seconds,
        failed_attempts=0,
        locked_until=None,
        bootstrap_completed_at=ts,
        updated_at=ts,
    )
    session.add(account)

    codes: list[str] = []
    for _ in range(RECOVERY_CODE_COUNT):
        code = f"{secrets.token_hex(3)}-{secrets.token_hex(3)}-{secrets.token_hex(3)}"
        codes.append(code)
        session.add(
            OwnerRecoveryCodeRecord(
                code_id=_new_id("rc"),
                code_hash=_sha256_hex(code),
                used_at=None,
                created_at=ts,
            )
        )
    try:
        session.commit()
    except IntegrityError as exc:
        session.rollback()
        raise BootstrapConflictError("Owner account is already bootstrapped") from exc

    append_security_audit_event(
        session,
        event_type="owner_bootstrapped",
        actor_kind="owner",
        actor_id="owner",
        environment="system",
        outcome="recorded",
        reason_code="bootstrap_complete",
        metadata={"event_name": "owner_bootstrapped", "status": "ok"},
        now=ts,
    )
    return BootstrapOwnerResultDTO(
        account=_account_to_status(account),
        recovery_codes=codes,
    )


def verify_owner_password(
    session: Session,
    password: str,
    *,
    now: datetime | None = None,
) -> bool:
    ts = _ensure_utc(now or datetime.now(UTC))
    account = session.get(OwnerAccountRecord, OWNER_SINGLETON_KEY)
    if account is None:
        return False

    if account.locked_until is not None:
        if _ensure_utc(account.locked_until) > ts:
            append_security_audit_event(
                session,
                event_type="auth_denied",
                actor_kind="owner",
                actor_id="owner",
                environment="system",
                outcome="denied",
                reason_code="account_locked",
                now=ts,
            )
            raise AuthenticationError("Owner account is temporarily locked")
        account.failed_attempts = 0
        account.locked_until = None

    try:
        matched = _PASSWORD_HASHER.verify(account.password_hash, password)
    except VerifyMismatchError:
        matched = False

    if not matched:
        account.failed_attempts += 1
        if account.failed_attempts >= MAX_FAILED_ATTEMPTS:
            account.locked_until = ts + timedelta(seconds=LOCKOUT_DURATION_SECONDS)
        account.updated_at = ts
        session.commit()
        append_security_audit_event(
            session,
            event_type="auth_denied",
            actor_kind="owner",
            actor_id="owner",
            environment="system",
            outcome="denied",
            reason_code="invalid_password",
            now=ts,
        )
        return False

    if _PASSWORD_HASHER.check_needs_rehash(account.password_hash):
        account.password_hash = _PASSWORD_HASHER.hash(password)
    account.failed_attempts = 0
    account.locked_until = None
    account.updated_at = ts
    session.commit()
    return True


def recover_owner_access(
    session: Session,
    *,
    recovery_code: str,
    new_password: str,
    now: datetime | None = None,
) -> OwnerAccountStatusDTO:
    _validate_password(new_password)
    ts = _ensure_utc(now or datetime.now(UTC))
    account = session.get(OwnerAccountRecord, OWNER_SINGLETON_KEY)
    if account is None:
        raise AuthenticationError("Owner account is not bootstrapped")

    code_hash = _sha256_hex(recovery_code.strip())
    consumed_id = session.scalar(
        update(OwnerRecoveryCodeRecord)
        .where(
            OwnerRecoveryCodeRecord.code_hash == code_hash,
            OwnerRecoveryCodeRecord.used_at.is_(None),
        )
        .values(used_at=ts)
        .returning(OwnerRecoveryCodeRecord.code_id)
    )
    if consumed_id is None:
        session.rollback()
        append_security_audit_event(
            session,
            event_type="owner_recovery_denied",
            actor_kind="owner",
            actor_id="owner",
            environment="system",
            outcome="denied",
            reason_code="invalid_or_used_recovery_code",
            now=ts,
        )
        raise AuthenticationError("Invalid or already-used recovery code")

    account.password_hash = _PASSWORD_HASHER.hash(new_password)
    account.failed_attempts = 0
    account.locked_until = None
    account.updated_at = ts
    session.commit()
    revoke_all_sessions(session, now=ts)

    append_security_audit_event(
        session,
        event_type="owner_recovered",
        actor_kind="owner",
        actor_id="owner",
        environment="system",
        outcome="allowed",
        reason_code="recovery_code_consumed",
        now=ts,
    )
    return _account_to_status(account)


# ---------------------------------------------------------------------------
# Revocable Sessions & Step-Up Re-authentication (Q409, Q410)
# ---------------------------------------------------------------------------


def _session_to_dto(row: AuthSessionRecord) -> AuthSessionDTO:
    return AuthSessionDTO(
        session_id=row.session_id,
        client_label=row.client_label,
        is_remote=row.is_remote,
        reauthenticated_at=_format_utc(row.reauthenticated_at),
        expires_at=_format_utc(row.expires_at),
        revoked_at=_format_utc(row.revoked_at) if row.revoked_at else None,
        created_at=_format_utc(row.created_at),
    )


def create_session(
    session: Session,
    *,
    client_label: str,
    is_remote: bool,
    ttl_seconds: int = DEFAULT_SESSION_TTL_SECONDS,
    now: datetime | None = None,
) -> tuple[str, AuthSessionDTO]:
    ts = _ensure_utc(now or datetime.now(UTC))
    raw_token = secrets.token_urlsafe(32)
    row = AuthSessionRecord(
        session_id=_new_id("sess"),
        token_hash=_sha256_hex(raw_token),
        client_label=scrub_secret_text(client_label)[:128] or "client",
        is_remote=is_remote,
        reauthenticated_at=ts,
        expires_at=ts + timedelta(seconds=max(60, ttl_seconds)),
        revoked_at=None,
        created_at=ts,
    )
    session.add(row)
    session.commit()
    append_security_audit_event(
        session,
        event_type="session_created",
        actor_kind="owner",
        actor_id=row.session_id,
        environment="system",
        outcome="allowed",
        reason_code="login_success",
        now=ts,
    )
    return raw_token, _session_to_dto(row)


def authenticate_session_token(
    session: Session,
    raw_token: str,
    *,
    now: datetime | None = None,
) -> AuthSessionDTO | None:
    if not raw_token:
        return None
    ts = _ensure_utc(now or datetime.now(UTC))
    token_hash = _sha256_hex(raw_token)
    row = session.scalar(
        select(AuthSessionRecord).where(AuthSessionRecord.token_hash == token_hash)
    )
    if row is None or row.revoked_at is not None:
        return None
    if _ensure_utc(row.expires_at) <= ts:
        return None
    return _session_to_dto(row)


def is_step_up_valid(
    session_dto: AuthSessionDTO,
    *,
    now: datetime | None = None,
    window_seconds: int = DEFAULT_REAUTH_WINDOW_SECONDS,
) -> bool:
    ts = _ensure_utc(now or datetime.now(UTC))
    reauth_dt = _ensure_utc(datetime.fromisoformat(session_dto.reauthenticated_at))
    return (ts - reauth_dt).total_seconds() <= window_seconds


def reauthenticate_session(
    session: Session,
    *,
    session_id: str,
    password: str,
    now: datetime | None = None,
) -> AuthSessionDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(AuthSessionRecord, session_id)
    if row is None or row.revoked_at is not None or _ensure_utc(row.expires_at) <= ts:
        raise AuthenticationError("Active session not found")
    if not verify_owner_password(session, password, now=ts):
        raise AuthenticationError("Invalid password for step-up re-authentication")
    row.reauthenticated_at = ts
    session.commit()
    append_security_audit_event(
        session,
        event_type="session_reauthenticated",
        actor_kind="owner",
        actor_id=row.session_id,
        environment="system",
        outcome="allowed",
        reason_code="step_up_verified",
        now=ts,
    )
    return _session_to_dto(row)


def list_active_sessions(
    session: Session,
    *,
    now: datetime | None = None,
) -> list[AuthSessionDTO]:
    ts = _ensure_utc(now or datetime.now(UTC))
    rows = session.scalars(
        select(AuthSessionRecord)
        .where(
            AuthSessionRecord.revoked_at.is_(None),
            AuthSessionRecord.expires_at > ts,
        )
        .order_by(AuthSessionRecord.created_at.desc())
    ).all()
    return [_session_to_dto(row) for row in rows]


def revoke_session(
    session: Session,
    *,
    session_id: str,
    now: datetime | None = None,
) -> AuthSessionDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(AuthSessionRecord, session_id)
    if row is None:
        raise AuthenticationError("Session not found")
    if row.revoked_at is None:
        row.revoked_at = ts
        session.commit()
        append_security_audit_event(
            session,
            event_type="session_revoked",
            actor_kind="owner",
            actor_id=row.session_id,
            environment="system",
            outcome="recorded",
            reason_code="manual_revoke",
            now=ts,
        )
    return _session_to_dto(row)


def revoke_all_sessions(
    session: Session,
    *,
    now: datetime | None = None,
) -> int:
    ts = _ensure_utc(now or datetime.now(UTC))
    rows = session.scalars(
        select(AuthSessionRecord).where(AuthSessionRecord.revoked_at.is_(None))
    ).all()
    for row in rows:
        row.revoked_at = ts
    if rows:
        session.commit()
    return len(rows)


# ---------------------------------------------------------------------------
# Machine Identities (Q428, Q429, Q430)
# ---------------------------------------------------------------------------


def _identity_to_dto(row: MachineIdentityRecord) -> MachineIdentityDTO:
    return MachineIdentityDTO(
        identity_id=row.identity_id,
        name=row.name,
        environment=_narrow_env(row.environment),
        scopes=list(row.scopes_json),
        expires_at=_format_utc(row.expires_at),
        revoked_at=_format_utc(row.revoked_at) if row.revoked_at else None,
        last_used_at=_format_utc(row.last_used_at) if row.last_used_at else None,
        created_at=_format_utc(row.created_at),
    )


def create_machine_identity(
    session: Session,
    *,
    name: str,
    environment: SecurityEnvironment,
    scopes: Sequence[str],
    ttl_seconds: int = 30 * 24 * 3600,
    now: datetime | None = None,
) -> tuple[str, MachineIdentityDTO]:
    clean_scopes = sorted({s.strip() for s in scopes if s.strip()})
    if not clean_scopes:
        raise ValueError("Machine identity requires at least one scope")
    if environment == "research":
        denied = [s for s in clean_scopes if s in _RESEARCH_DENIED_SCOPES]
        if denied:
            append_security_audit_event(
                session,
                event_type="credential_isolation_denied",
                actor_kind="owner",
                actor_id="owner",
                environment="research",
                outcome="denied",
                reason_code="research_scope_denied",
                now=now,
            )
            raise CredentialIsolationError(
                f"Research machine identity cannot hold privileged scopes: {denied}"
            )
    ts = _ensure_utc(now or datetime.now(UTC))
    raw_token = f"mfm_{secrets.token_urlsafe(32)}"
    row = MachineIdentityRecord(
        identity_id=_new_id("mid"),
        name=scrub_secret_text(name)[:128],
        token_hash=_sha256_hex(raw_token),
        environment=environment,
        scopes_json=clean_scopes,
        expires_at=ts + timedelta(seconds=max(60, ttl_seconds)),
        revoked_at=None,
        last_used_at=None,
        created_at=ts,
    )
    session.add(row)
    session.commit()
    append_security_audit_event(
        session,
        event_type="machine_identity_created",
        actor_kind="owner",
        actor_id=row.identity_id,
        environment=environment,
        outcome="recorded",
        reason_code="identity_issued",
        now=ts,
    )
    return raw_token, _identity_to_dto(row)


def authenticate_machine_token(
    session: Session,
    raw_token: str,
    *,
    now: datetime | None = None,
) -> MachineIdentityDTO | None:
    if not raw_token or not raw_token.startswith("mfm_"):
        return None
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.scalar(
        select(MachineIdentityRecord).where(
            MachineIdentityRecord.token_hash == _sha256_hex(raw_token)
        )
    )
    if row is None or row.revoked_at is not None:
        return None
    if _ensure_utc(row.expires_at) <= ts:
        return None
    row.last_used_at = ts
    session.commit()
    return _identity_to_dto(row)


def list_machine_identities(session: Session) -> list[MachineIdentityDTO]:
    rows = session.scalars(
        select(MachineIdentityRecord).order_by(MachineIdentityRecord.created_at.desc())
    ).all()
    return [_identity_to_dto(row) for row in rows]


def revoke_machine_identity(
    session: Session,
    *,
    identity_id: str,
    now: datetime | None = None,
) -> MachineIdentityDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(MachineIdentityRecord, identity_id)
    if row is None:
        raise AuthenticationError("Machine identity not found")
    if row.revoked_at is None:
        row.revoked_at = ts
        session.commit()
        append_security_audit_event(
            session,
            event_type="machine_identity_revoked",
            actor_kind="owner",
            actor_id=row.identity_id,
            environment=_narrow_env(row.environment),
            outcome="recorded",
            reason_code="identity_revoked",
            now=ts,
        )
    return _identity_to_dto(row)


# ---------------------------------------------------------------------------
# Pluggable Local AES-256-GCM Secret Vault & Isolation (Q412-Q417, Q430)
# ---------------------------------------------------------------------------


class MasterKeyProvider(Protocol):
    def get_master_key(self) -> bytes: ...


class EnvMasterKeyProvider:
    """Loads a 32-byte base64 master key from an environment variable (never DB)."""

    def __init__(self, env_var: str = "MAXFOLIO_VAULT_MASTER_KEY") -> None:
        self._env_var: str = env_var

    def get_master_key(self) -> bytes:
        raw_b64 = os.getenv(self._env_var, "").strip()
        if not raw_b64:
            raise CredentialIsolationError(
                f"Vault master key environment variable {self._env_var} is not configured"
            )
        try:
            key = base64.b64decode(raw_b64, validate=True)
        except ValueError as exc:
            raise CredentialIsolationError("Invalid base64 vault master key") from exc
        if len(key) != 32:
            raise CredentialIsolationError("Vault master key must decode to 32 bytes")
        return key


class InMemoryTestKeyProvider:
    """Synthetic in-memory master key provider for unit tests."""

    def __init__(self, key: bytes) -> None:
        if len(key) != 32:
            raise ValueError("Master key must be exactly 32 bytes")
        self._key: bytes = key

    def get_master_key(self) -> bytes:
        return self._key


def _build_aad(
    secret_id: str,
    name: str,
    environment: SecurityEnvironment,
    purpose: str,
    key_version: int,
) -> bytes:
    return f"{secret_id}|{name}|{environment}|{purpose}|{key_version}".encode()


def _secret_to_meta(row: VaultSecretRecord) -> VaultSecretMetadataDTO:
    return VaultSecretMetadataDTO(
        secret_id=row.secret_id,
        name=row.name,
        environment=_narrow_env(row.environment),
        purpose=row.purpose,
        key_version=row.key_version,
        status=_narrow_secret_status(row.status),
        rotated_from_id=row.rotated_from_id,
        created_at=_format_utc(row.created_at),
        revoked_at=_format_utc(row.revoked_at) if row.revoked_at else None,
    )


def authorize_secret_access(
    caller_environment: SecurityEnvironment,
    caller_role: str,
    secret_environment: SecurityEnvironment,
    secret_purpose: str,
) -> None:
    """Fail-closed authorization check for secret access across env, role, and purpose."""
    if caller_environment == "research":
        if (
            secret_environment != "research"
            or secret_purpose in _RESEARCH_DENIED_PURPOSES
        ):
            raise CredentialIsolationError(
                "Research context is unconditionally denied non-research or execution credentials"
            )
    if caller_environment != secret_environment:
        raise CredentialIsolationError(
            "Cross-environment credential access is forbidden"
        )
    allowed_roles = _ALLOWED_ROLES_BY_PURPOSE.get(secret_purpose, frozenset({"owner"}))
    if caller_role not in allowed_roles:
        raise CredentialIsolationError(
            f"Role '{caller_role}' is not authorized for purpose '{secret_purpose}'"
        )


def store_secret(
    session: Session,
    *,
    key_provider: MasterKeyProvider,
    name: str,
    environment: SecurityEnvironment,
    purpose: str,
    plaintext: str,
    key_version: int = 1,
    rotated_from_id: str | None = None,
    now: datetime | None = None,
) -> VaultSecretMetadataDTO:
    if not plaintext:
        raise ValueError("Secret plaintext must be non-empty")
    ts = _ensure_utc(now or datetime.now(UTC))
    secret_id = _new_id("vsec")
    clean_name = name[:128]
    clean_purpose = purpose[:64]
    aad = _build_aad(secret_id, clean_name, environment, clean_purpose, key_version)
    nonce = secrets.token_bytes(12)
    aesgcm = AESGCM(key_provider.get_master_key())
    ciphertext = aesgcm.encrypt(nonce, plaintext.encode("utf-8"), aad)

    row = VaultSecretRecord(
        secret_id=secret_id,
        name=clean_name,
        environment=environment,
        purpose=clean_purpose,
        key_version=key_version,
        nonce_b64=base64.b64encode(nonce).decode("ascii"),
        ciphertext_b64=base64.b64encode(ciphertext).decode("ascii"),
        aad_hash=hashlib.sha256(aad).hexdigest(),
        status="active",
        rotated_from_id=rotated_from_id,
        created_at=ts,
        revoked_at=None,
    )
    session.add(row)
    session.commit()
    append_security_audit_event(
        session,
        event_type="secret_stored",
        actor_kind="owner",
        actor_id="owner",
        environment=environment,
        outcome="recorded",
        reason_code="vault_encrypt",
        now=ts,
    )
    return _secret_to_meta(row)


def unseal_secret(
    session: Session,
    *,
    key_provider: MasterKeyProvider,
    secret_id: str,
    caller_environment: SecurityEnvironment,
    caller_role: str,
) -> str:
    row = session.get(VaultSecretRecord, secret_id)
    if row is None:
        raise SecretStatusError("Secret not found")
    secret_env = _narrow_env(row.environment)
    try:
        authorize_secret_access(
            caller_environment, caller_role, secret_env, row.purpose
        )
    except CredentialIsolationError:
        append_security_audit_event(
            session,
            event_type="credential_isolation_denied",
            actor_kind="service",
            actor_id=caller_role,
            environment=caller_environment,
            outcome="denied",
            reason_code="secret_access_denied",
        )
        raise
    if row.status != "active":
        raise SecretStatusError(f"Secret is {row.status} and cannot be unsealed")

    aad = _build_aad(row.secret_id, row.name, secret_env, row.purpose, row.key_version)
    if hashlib.sha256(aad).hexdigest() != row.aad_hash:
        raise CredentialIsolationError("Secret AAD integrity check failed")
    try:
        nonce = base64.b64decode(row.nonce_b64, validate=True)
        ciphertext = base64.b64decode(row.ciphertext_b64, validate=True)
        plaintext_bytes = AESGCM(key_provider.get_master_key()).decrypt(
            nonce, ciphertext, aad
        )
        return plaintext_bytes.decode("utf-8")
    except (InvalidTag, ValueError) as exc:
        raise CredentialIsolationError(
            "Secret decryption or integrity verification failed"
        ) from exc


def rotate_secret(
    session: Session,
    *,
    key_provider: MasterKeyProvider,
    secret_id: str,
    new_plaintext: str,
    now: datetime | None = None,
) -> VaultSecretMetadataDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    old_row = session.get(VaultSecretRecord, secret_id)
    if old_row is None:
        raise SecretStatusError("Secret not found")
    if old_row.status == "revoked":
        raise SecretStatusError("Cannot rotate a revoked secret")
    old_row.status = "rotated"
    old_row.revoked_at = ts
    session.commit()

    new_meta = store_secret(
        session,
        key_provider=key_provider,
        name=old_row.name,
        environment=_narrow_env(old_row.environment),
        purpose=old_row.purpose,
        plaintext=new_plaintext,
        key_version=old_row.key_version + 1,
        rotated_from_id=old_row.secret_id,
        now=ts,
    )
    append_security_audit_event(
        session,
        event_type="secret_rotated",
        actor_kind="owner",
        actor_id="owner",
        environment=_narrow_env(old_row.environment),
        outcome="recorded",
        reason_code="key_version_incremented",
        now=ts,
    )
    return new_meta


def revoke_secret(
    session: Session,
    *,
    secret_id: str,
    now: datetime | None = None,
) -> VaultSecretMetadataDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(VaultSecretRecord, secret_id)
    if row is None:
        raise SecretStatusError("Secret not found")
    row.status = "revoked"
    row.revoked_at = ts
    session.commit()
    append_security_audit_event(
        session,
        event_type="secret_revoked",
        actor_kind="owner",
        actor_id="owner",
        environment=_narrow_env(row.environment),
        outcome="recorded",
        reason_code="manual_revoke",
        now=ts,
    )
    return _secret_to_meta(row)


def list_secret_metadata(session: Session) -> list[VaultSecretMetadataDTO]:
    rows = session.scalars(
        select(VaultSecretRecord).order_by(VaultSecretRecord.created_at.desc())
    ).all()
    return [_secret_to_meta(row) for row in rows]


# ---------------------------------------------------------------------------
# Persistent Lockdown (Q436)
# ---------------------------------------------------------------------------


def _lockdown_to_dto(row: SecurityLockdownRecord | None) -> LockdownStatusDTO:
    if row is None:
        return LockdownStatusDTO(
            active=False,
            reason="",
            triggered_by="",
            triggered_at=None,
            cleared_by=None,
            cleared_at=None,
        )
    return LockdownStatusDTO(
        active=row.active,
        reason=row.reason,
        triggered_by=row.triggered_by,
        triggered_at=_format_utc(row.triggered_at) if row.triggered_at else None,
        cleared_by=row.cleared_by,
        cleared_at=_format_utc(row.cleared_at) if row.cleared_at else None,
    )


def get_lockdown_status(session: Session) -> LockdownStatusDTO:
    row = session.get(SecurityLockdownRecord, LOCKDOWN_KEY)
    return _lockdown_to_dto(row)


def is_lockdown_active(session: Session) -> bool:
    row = session.get(SecurityLockdownRecord, LOCKDOWN_KEY)
    return bool(row.active) if row is not None else False


def trigger_lockdown(
    session: Session,
    *,
    reason: str,
    actor_kind: str,
    actor_id: str,
    now: datetime | None = None,
) -> LockdownStatusDTO:
    if not reason.strip():
        raise LockdownError("Lockdown reason must be non-empty")
    clean_reason = scrub_secret_text(reason.strip())[:256]
    clean_actor = scrub_secret_text(actor_id)[:128]
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(SecurityLockdownRecord, LOCKDOWN_KEY)
    if row is None:
        row = SecurityLockdownRecord(
            lockdown_key=LOCKDOWN_KEY,
            active=True,
            reason=clean_reason,
            triggered_by=clean_actor,
            triggered_at=ts,
            cleared_by=None,
            cleared_at=None,
            updated_at=ts,
        )
        session.add(row)
    else:
        row.active = True
        row.reason = clean_reason
        row.triggered_by = clean_actor
        row.triggered_at = ts
        row.cleared_by = None
        row.cleared_at = None
        row.updated_at = ts
    session.commit()
    revoke_all_sessions(session, now=ts)
    append_security_audit_event(
        session,
        event_type="lockdown_triggered",
        actor_kind=actor_kind,
        actor_id=actor_id,
        environment="system",
        outcome="recorded",
        reason_code="lockdown_engaged",
        now=ts,
    )
    return _lockdown_to_dto(row)


def clear_lockdown(
    session: Session,
    *,
    confirmation_phrase: str,
    reason: str,
    actor_kind: str,
    actor_id: str,
    step_up_valid: bool,
    now: datetime | None = None,
) -> LockdownStatusDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    if not step_up_valid:
        append_security_audit_event(
            session,
            event_type="lockdown_clear_denied",
            actor_kind=actor_kind,
            actor_id=actor_id,
            environment="system",
            outcome="denied",
            reason_code="step_up_required",
            now=ts,
        )
        raise StepUpRequiredError(
            "Fresh step-up re-authentication required to clear lockdown"
        )
    if confirmation_phrase != UNLOCK_CONFIRMATION_PHRASE:
        append_security_audit_event(
            session,
            event_type="lockdown_clear_denied",
            actor_kind=actor_kind,
            actor_id=actor_id,
            environment="system",
            outcome="denied",
            reason_code="invalid_confirmation_phrase",
            now=ts,
        )
        raise LockdownError(
            f"Exact confirmation phrase '{UNLOCK_CONFIRMATION_PHRASE}' is required"
        )
    if not reason.strip():
        append_security_audit_event(
            session,
            event_type="lockdown_clear_denied",
            actor_kind=actor_kind,
            actor_id=actor_id,
            environment="system",
            outcome="denied",
            reason_code="blank_reason",
            now=ts,
        )
        raise LockdownError("Clear lockdown reason must be non-empty")
    clean_reason = scrub_secret_text(reason.strip())

    row = session.get(SecurityLockdownRecord, LOCKDOWN_KEY)
    if row is None or not row.active:
        append_security_audit_event(
            session,
            event_type="lockdown_clear_noop",
            actor_kind=actor_kind,
            actor_id=actor_id,
            environment="system",
            outcome="recorded",
            reason_code="lockdown_not_active",
            now=ts,
        )
        return _lockdown_to_dto(row)
    row.active = False
    row.reason = f"cleared: {clean_reason}"[:256]
    row.cleared_by = scrub_secret_text(actor_id)[:128]
    row.cleared_at = ts
    row.updated_at = ts
    session.commit()
    append_security_audit_event(
        session,
        event_type="lockdown_cleared",
        actor_kind=actor_kind,
        actor_id=actor_id,
        environment="system",
        outcome="allowed",
        reason_code="lockdown_released",
        now=ts,
    )
    return _lockdown_to_dto(row)


# ---------------------------------------------------------------------------
# ADR 010 Role Separation Validator & Status Summary
# ---------------------------------------------------------------------------


def _parse_url_creds(url: str) -> tuple[str, str]:
    parts = urlsplit(url)
    return (parts.username or "", parts.password or "")


def validate_db_role_separation(
    *,
    app_url: str,
    migrate_url: str,
    temporal_url: str,
) -> RoleSeparationReportDTO:
    """Validate ADR 010 DB role separation without ever returning passwords."""
    app_user, app_pw = _parse_url_creds(app_url)
    mig_user, mig_pw = _parse_url_creds(migrate_url)
    tmp_user, tmp_pw = _parse_url_creds(temporal_url)

    violations: list[str] = []
    if len({app_user, mig_user, tmp_user}) < 3:
        violations.append(
            "app, migrate, and temporal roles must have distinct usernames"
        )
    if not app_pw or not mig_pw or not tmp_pw:
        violations.append("all database roles must define non-empty passwords")
    elif len({app_pw, mig_pw, tmp_pw}) < 3:
        violations.append(
            "app, migrate, and temporal roles must have distinct passwords"
        )
    if app_user.lower() in _SUPERUSER_ROLE_NAMES:
        violations.append("app role must not use a shared/superuser role name")
    if mig_user.lower() in _SUPERUSER_ROLE_NAMES:
        violations.append("migrate role must not use a shared/superuser role name")
    if tmp_user.lower() in _SUPERUSER_ROLE_NAMES:
        violations.append("temporal role must not use a shared/superuser role name")

    return RoleSeparationReportDTO(
        valid=len(violations) == 0,
        app_role=app_user,
        migrate_role=mig_user,
        temporal_role=tmp_user,
        violations=violations,
    )


def build_security_status(
    session: Session,
    *,
    now: datetime | None = None,
) -> SecurityStatusDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    account = get_owner_account_status(session)
    auth_mode = get_auth_mode()
    active_sessions = list_active_sessions(session, now=ts)
    active_identities = [
        m
        for m in list_machine_identities(session)
        if m.revoked_at is None
        and _ensure_utc(datetime.fromisoformat(m.expires_at)) > ts
    ]
    active_secrets = [s for s in list_secret_metadata(session) if s.status == "active"]
    return SecurityStatusDTO(
        auth_mode=auth_mode,
        bootstrapped=account.bootstrapped,
        auth_required=account.auth_required or auth_mode == "required",
        remote_access_requires_auth=True,
        lockdown=get_lockdown_status(session),
        active_session_count=len(active_sessions),
        active_machine_identity_count=len(active_identities),
        active_secret_count=len(active_secrets),
        household_visibility=HouseholdVisibilityPolicyDTO(
            owner_id="owner",
            visibility="owner_only",
        ),
    )
