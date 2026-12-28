"""Encrypted backups, authenticated manifests, isolated restore drills, recovery gates, host migration fencing, and deployment gates (M23b).

Cryptographic design:
- Envelope encryption: fresh 256-bit CSPRNG DEK per backup bundle.
- DEK wrapped by external KEK (`MAXFOLIO_BACKUP_KEY`, strictly distinct from
  `MAXFOLIO_VAULT_MASTER_KEY`) using AES-256-GCM with header AAD.
- Fixed AEAD cipher suite recorded in manifest (no downgrade negotiation):
  `aes-256-gcm` (default, hardware AES-NI) or `chacha20-poly1305` (software-only).
- Chunked AEAD streaming (`STREAM`-style framing): HKDF-SHA256 derives the
  stream subkey and manifest HMAC key from the DEK. Each chunk uses a
  deterministic 96-bit nonce (`nonce_prefix[4] || uint64_be(chunk_index)`) and
  AAD binding `(format_version, cipher_suite, backup_id, environment,
  chunk_index, is_final)` to prevent reordering, truncation, or splicing while
  keeping chunk ciphertexts immutable across KEK rotation (`kek_id` is bound in
  DEK-wrap AAD and the manifest HMAC).
- Fail-closed verification: manifest HMAC -> KEK ID -> ciphertext SHA-256 ->
  every chunk AEAD tag & order -> final sentinel -> plaintext SHA-256.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import struct
import uuid
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Literal, Protocol, cast

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM, ChaCha20Poly1305
from cryptography.hazmat.primitives.kdf.hkdf import HKDF
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import desc, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import (
    BackupPolicyRecord,
    BackupRecord,
    DeploymentGateRecord,
    HostOwnershipLeaseRecord,
    RecoveryAuditEventRecord,
    RecoveryGateRecord,
    RestoreDrillRecord,
)

_SAFE_BACKUP_ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,127}$")


def validate_backup_id(backup_id: str) -> str:
    """Reject path separators, traversal sequences, or empty/oversized backup IDs."""
    if (
        not backup_id
        or ".." in backup_id
        or not _SAFE_BACKUP_ID_RE.fullmatch(backup_id)
    ):
        raise BackupDestinationError(f"invalid backup_id path segment: {backup_id!r}")
    return backup_id


FORMAT_VERSION = "maxfolio-backup-v1"
DEFAULT_BACKUP_ENV_VAR = "MAXFOLIO_BACKUP_KEY"
VAULT_ENV_VAR = "MAXFOLIO_VAULT_MASTER_KEY"
REQUIRED_ARCHITECTURES: frozenset[str] = frozenset({"amd64", "arm64"})

RecoveryEnvironment = Literal["research", "simulated", "shadow", "live", "system"]
CipherSuite = Literal["aes-256-gcm", "chacha20-poly1305"]
RpoTier = Literal["standard", "enhanced", "pitr"]
BackupStatus = Literal["created", "verified", "failed", "rotated"]
DrillStatus = Literal["completed", "failed", "reconciled"]
GateStatus = Literal["open", "reconciliation_required", "draining", "migrating"]
LeaseStatus = Literal["active", "handed_over", "released"]
DeployStatus = Literal["pending", "drained", "approved", "rejected"]
AuditOutcome = Literal["allowed", "denied", "recorded"]
DestinationKind = Literal["local", "simulated_offsite", "simulated_gdrive"]

_VALID_ENVS: frozenset[str] = frozenset(
    {"research", "simulated", "shadow", "live", "system"}
)
_VALID_CIPHERS: frozenset[str] = frozenset({"aes-256-gcm", "chacha20-poly1305"})
_VALID_RPO_TIERS: frozenset[str] = frozenset({"standard", "enhanced", "pitr"})
_VALID_BACKUP_STATUSES: frozenset[str] = frozenset(
    {"created", "verified", "failed", "rotated"}
)
_VALID_DRILL_STATUSES: frozenset[str] = frozenset({"completed", "failed", "reconciled"})
_VALID_GATE_STATUSES: frozenset[str] = frozenset(
    {"open", "reconciliation_required", "draining", "migrating"}
)
_VALID_LEASE_STATUSES: frozenset[str] = frozenset({"active", "handed_over", "released"})
_VALID_DEPLOY_STATUSES: frozenset[str] = frozenset(
    {"pending", "drained", "approved", "rejected"}
)
_VALID_OUTCOMES: frozenset[str] = frozenset({"allowed", "denied", "recorded"})

_FORBIDDEN_AUDIT_KEYS: frozenset[str] = frozenset(
    {
        "key",
        "kek",
        "dek",
        "master_key",
        "secret",
        "password",
        "token",
        "authorization",
        "credential",
        "balance",
        "cash",
        "notional",
        "price",
        "shares",
        "pnl",
    }
)


class BackupError(RuntimeError):
    """Base error for M23b backup and recovery operations."""


class BackupKeyConfigError(BackupError):
    """Raised when backup encryption key material is missing, invalid, or reused."""


class BackupCryptoError(BackupError):
    """Raised when manifest verification, unwrapping, or AEAD decryption fails."""


class BackupDestinationError(BackupError):
    """Raised when writing or reading an encrypted backup destination fails."""


class RecoveryGateError(BackupError):
    """Raised when an isolated restore or reconciliation gate check fails closed."""


class HostOwnershipError(BackupError):
    """Raised when single-owner host migration fencing is violated."""


class DeploymentGateError(BackupError):
    """Raised when drain, multiarch, rollback, or explicit deploy approval checks fail."""


# ---------------------------------------------------------------------------
# DTOs
# ---------------------------------------------------------------------------


class BackupManifest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    format_version: str = FORMAT_VERSION
    backup_id: str
    environment: RecoveryEnvironment
    schema_revision: str
    cipher_suite: CipherSuite
    kek_id: str
    wrapped_dek_b64: str
    wrap_nonce_b64: str
    nonce_prefix_b64: str
    chunk_size_bytes: int
    chunk_count: int
    plaintext_size_bytes: int
    content_sha256: str
    ciphertext_sha256: str
    rpo_tier: RpoTier
    wal_lsn: str | None = None
    wal_segment: str | None = None
    components: list[str]
    source_host: str
    created_at: str
    manifest_hmac: str = ""


class EncryptedBackupBundle(BaseModel):
    model_config = ConfigDict(extra="forbid")

    manifest: BackupManifest
    chunks: list[bytes]


class DestinationConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: DestinationKind
    name: str
    enabled: bool = True
    path: str | None = None


class DestinationWriteResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: DestinationKind
    name: str
    status: Literal["stored", "skipped", "failed"]
    location: str
    simulated: bool
    detail: str = ""


class BackupPolicyInput(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    cipher_suite: CipherSuite = "aes-256-gcm"
    chunk_size_bytes: int = Field(default=65536, ge=1024, le=16777216)
    retention_days: int = Field(default=30, ge=1, le=3650)
    rpo_tier: RpoTier = "standard"
    wal_enabled: bool = False
    file_mounts: list[str] = Field(default_factory=list)
    destinations: list[dict[str, object]] = Field(default_factory=list)


class BackupPolicyDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    cipher_suite: CipherSuite
    chunk_size_bytes: int
    retention_days: int
    rpo_tier: RpoTier
    wal_enabled: bool
    file_mounts: list[str]
    destinations: list[dict[str, object]]
    updated_at: str


class BackupRecordDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backup_id: str
    environment: RecoveryEnvironment
    status: BackupStatus
    cipher_suite: CipherSuite
    kek_id: str
    schema_revision: str
    content_sha256: str
    ciphertext_sha256: str
    chunk_count: int
    chunk_size_bytes: int
    manifest_hmac: str
    rpo_tier: RpoTier
    wal_lsn: str | None
    wal_segment: str | None
    components: list[str]
    destination_statuses: list[dict[str, object]]
    source_host: str
    bundle_path: str | None
    created_at: str
    verified_at: str | None


class WorkflowResumeCandidate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    workflow_id: str
    kind: str
    side_effecting: bool
    unknown_lease: bool


class RestoreDrillDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    drill_id: str
    backup_id: str
    source_environment: RecoveryEnvironment
    target_environment: RecoveryEnvironment
    isolated_target: bool
    status: DrillStatus
    manifest_verified: bool
    integrity_passed: bool
    analytics_deferred_until_verified: bool
    reconciliation_required: bool
    safe_workflows_resumed: list[str]
    unsafe_workflows_held: list[str]
    failure_reason: str | None
    started_at: str
    completed_at: str | None
    reconciled_at: str | None


class RecoveryGateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    status: GateStatus
    reason: str
    backup_id: str | None
    drill_id: str | None
    updated_by: str
    updated_at: str


class StartupValidationDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    schema_matches: bool
    backup_key_configured: bool
    backup_key_distinct_from_vault: bool
    gate_status: GateStatus
    ready_for_side_effects: bool
    blockers: list[str]
    checked_at: str


class HostOwnershipLeaseDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    owner_host_id: str
    fencing_token: int
    lease_status: LeaseStatus
    handover_approved_by: str | None
    acquired_at: str
    expires_at: str


class DeploymentGateDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    gate_id: str
    environment: RecoveryEnvironment
    image_version: str
    architectures: list[str]
    schema_revision: str
    drain_completed: bool
    rollback_version: str | None
    rollback_backup_id: str | None
    approval_phrase: str | None
    approved_by: str | None
    status: DeployStatus
    created_at: str
    approved_at: str | None


class RecoveryAuditEventDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    event_type: str
    actor_id: str
    environment: RecoveryEnvironment
    outcome: AuditOutcome
    reason_code: str
    redacted_metadata: dict[str, object]
    created_at: str


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=UTC)
    return dt.astimezone(UTC)


def _format_utc(dt: datetime) -> str:
    return _ensure_utc(dt).isoformat().replace("+00:00", "Z")


def _new_id(prefix: str) -> str:
    return f"{prefix}-{uuid.uuid4().hex[:16]}"


def _sha256_hex(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def _narrow_env(value: str) -> RecoveryEnvironment:
    if value not in _VALID_ENVS:
        raise RecoveryGateError(f"unsupported environment: {value!r}")
    return cast(RecoveryEnvironment, value)


def _narrow_cipher(value: str) -> CipherSuite:
    if value not in _VALID_CIPHERS:
        raise BackupCryptoError(f"unsupported cipher_suite: {value!r}")
    return cast(CipherSuite, value)


def _narrow_rpo(value: str) -> RpoTier:
    if value not in _VALID_RPO_TIERS:
        raise RecoveryGateError(f"unsupported rpo_tier: {value!r}")
    return cast(RpoTier, value)


def _narrow_backup_status(value: str) -> BackupStatus:
    if value not in _VALID_BACKUP_STATUSES:
        raise RecoveryGateError(f"unsupported backup status: {value!r}")
    return cast(BackupStatus, value)


def _narrow_drill_status(value: str) -> DrillStatus:
    if value not in _VALID_DRILL_STATUSES:
        raise RecoveryGateError(f"unsupported drill status: {value!r}")
    return cast(DrillStatus, value)


def _narrow_gate_status(value: str) -> GateStatus:
    if value not in _VALID_GATE_STATUSES:
        raise RecoveryGateError(f"unsupported recovery gate status: {value!r}")
    return cast(GateStatus, value)


def _narrow_lease_status(value: str) -> LeaseStatus:
    if value not in _VALID_LEASE_STATUSES:
        raise HostOwnershipError(f"unsupported lease status: {value!r}")
    return cast(LeaseStatus, value)


def _narrow_deploy_status(value: str) -> DeployStatus:
    if value not in _VALID_DEPLOY_STATUSES:
        raise DeploymentGateError(f"unsupported deployment status: {value!r}")
    return cast(DeployStatus, value)


def _narrow_outcome(value: str) -> AuditOutcome:
    if value not in _VALID_OUTCOMES:
        raise RecoveryGateError(f"unsupported audit outcome: {value!r}")
    return cast(AuditOutcome, value)


def _redact_metadata(metadata: dict[str, object]) -> dict[str, object]:
    sanitized: dict[str, object] = {}
    for k, v in metadata.items():
        lowered = k.lower()
        if any(bad in lowered for bad in _FORBIDDEN_AUDIT_KEYS):
            sanitized[k] = "[REDACTED]"
        elif isinstance(v, (str, int, float, bool)) or v is None:
            sanitized[k] = v
        elif isinstance(v, list):
            sanitized[k] = [
                item
                for item in cast(list[object], v)
                if isinstance(item, (str, int, float, bool)) or item is None
            ]
        else:
            sanitized[k] = str(type(v).__name__)
    return sanitized


def append_recovery_audit_event(
    session: Session,
    *,
    event_type: str,
    actor_id: str,
    environment: RecoveryEnvironment,
    outcome: AuditOutcome,
    reason_code: str,
    metadata: dict[str, object] | None = None,
    now: datetime | None = None,
) -> RecoveryAuditEventDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = RecoveryAuditEventRecord(
        event_id=_new_id("raud"),
        event_type=event_type,
        actor_id=actor_id,
        environment=environment,
        outcome=outcome,
        reason_code=reason_code,
        redacted_metadata_json=_redact_metadata(metadata or {}),
        created_at=ts,
    )
    session.add(row)
    session.flush()
    return _audit_to_dto(row)


def _audit_to_dto(row: RecoveryAuditEventRecord) -> RecoveryAuditEventDTO:
    return RecoveryAuditEventDTO(
        event_id=row.event_id,
        event_type=row.event_type,
        actor_id=row.actor_id,
        environment=_narrow_env(row.environment),
        outcome=_narrow_outcome(row.outcome),
        reason_code=row.reason_code,
        redacted_metadata=row.redacted_metadata_json,
        created_at=_format_utc(row.created_at),
    )


def list_recovery_audit_events(
    session: Session,
    *,
    environment: RecoveryEnvironment | None = None,
    limit: int = 100,
) -> list[RecoveryAuditEventDTO]:
    stmt = select(RecoveryAuditEventRecord).order_by(
        desc(RecoveryAuditEventRecord.created_at),
        desc(RecoveryAuditEventRecord.event_id),
    )
    if environment is not None:
        stmt = stmt.where(RecoveryAuditEventRecord.environment == environment)
    stmt = stmt.limit(max(1, min(limit, 500)))
    rows = session.execute(stmt).scalars().all()
    return [_audit_to_dto(r) for r in rows]


# ---------------------------------------------------------------------------
# Key providers & KEK/DEK envelope crypto (Q386, Q398)
# ---------------------------------------------------------------------------


class BackupKeyProvider(Protocol):
    def get_master_key(self) -> bytes: ...
    def get_kek_id(self) -> str: ...


def compute_kek_id(key: bytes) -> str:
    return hashlib.sha256(b"maxfolio-backup-kek-id-v1:" + key).hexdigest()[:16]


def _decode_b64_key(raw_b64: str, env_var: str) -> bytes:
    try:
        decoded = base64.b64decode(raw_b64.strip(), validate=True)
    except ValueError as exc:
        raise BackupKeyConfigError(f"{env_var} is not valid base64") from exc
    if len(decoded) != 32:
        raise BackupKeyConfigError(
            f"{env_var} must decode to exactly 32 bytes (got {len(decoded)})"
        )
    return decoded


class EnvBackupKeyProvider:
    def __init__(
        self,
        env_var: str = DEFAULT_BACKUP_ENV_VAR,
        vault_env_var: str = VAULT_ENV_VAR,
    ) -> None:
        self._env_var: str = env_var
        self._vault_env_var: str = vault_env_var

    def get_master_key(self) -> bytes:
        raw_b64 = os.environ.get(self._env_var, "")
        if not raw_b64:
            raise BackupKeyConfigError(f"{self._env_var} is not configured")
        key = _decode_b64_key(raw_b64, self._env_var)
        vault_b64 = os.environ.get(self._vault_env_var, "")
        if vault_b64:
            vault_key = _decode_b64_key(vault_b64, self._vault_env_var)
            if hmac.compare_digest(key, vault_key):
                raise BackupKeyConfigError(
                    f"{self._env_var} must be distinct from {self._vault_env_var}"
                )
        return key

    def get_kek_id(self) -> str:
        return compute_kek_id(self.get_master_key())


class StaticBackupKeyProvider:
    def __init__(self, key: bytes) -> None:
        if len(key) != 32:
            raise BackupKeyConfigError(
                f"backup master key must be exactly 32 bytes (got {len(key)})"
            )
        self._key: bytes = key

    def get_master_key(self) -> bytes:
        return self._key

    def get_kek_id(self) -> str:
        return compute_kek_id(self._key)


def _hkdf_derive(dek: bytes, info: bytes, length: int = 32) -> bytes:
    hkdf = HKDF(
        algorithm=hashes.SHA256(),
        length=length,
        salt=None,
        info=info,
    )
    return hkdf.derive(dek)


def _wrap_aad(backup_id: str, environment: str, kek_id: str) -> bytes:
    return f"{FORMAT_VERSION}|wrap|{backup_id}|{environment}|{kek_id}".encode()


def _chunk_nonce(nonce_prefix: bytes, chunk_index: int) -> bytes:
    return nonce_prefix + struct.pack(">Q", chunk_index)


def _chunk_aad(
    *,
    cipher_suite: CipherSuite,
    backup_id: str,
    environment: str,
    chunk_index: int,
    is_final: bool,
) -> bytes:
    final_flag = "1" if is_final else "0"
    return (
        f"{FORMAT_VERSION}|{cipher_suite}|{backup_id}|{environment}|"
        f"{chunk_index}|{final_flag}"
    ).encode()


def _make_aead(cipher_suite: CipherSuite, subkey: bytes) -> AESGCM | ChaCha20Poly1305:
    if cipher_suite == "aes-256-gcm":
        return AESGCM(subkey)
    return ChaCha20Poly1305(subkey)


def _canonical_manifest_bytes(manifest: BackupManifest) -> bytes:
    payload = manifest.model_dump(exclude={"manifest_hmac"})
    return json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")


def _compute_manifest_hmac(dek: bytes, manifest: BackupManifest) -> str:
    mac_key = _hkdf_derive(
        dek, f"maxfolio-backup-manifest-v1:{manifest.backup_id}".encode()
    )
    return hmac.new(
        mac_key, _canonical_manifest_bytes(manifest), hashlib.sha256
    ).hexdigest()


def _wrap_dek(
    *,
    kek: bytes,
    dek: bytes,
    backup_id: str,
    environment: str,
    kek_id: str,
) -> tuple[str, str]:
    nonce = secrets.token_bytes(12)
    aad = _wrap_aad(backup_id, environment, kek_id)
    wrapped = AESGCM(kek).encrypt(nonce, dek, aad)
    return (
        base64.b64encode(wrapped).decode("ascii"),
        base64.b64encode(nonce).decode("ascii"),
    )


def _unwrap_dek(
    *,
    kek: bytes,
    manifest: BackupManifest,
) -> bytes:
    try:
        wrapped = base64.b64decode(manifest.wrapped_dek_b64, validate=True)
        nonce = base64.b64decode(manifest.wrap_nonce_b64, validate=True)
        aad = _wrap_aad(manifest.backup_id, manifest.environment, manifest.kek_id)
        return AESGCM(kek).decrypt(nonce, wrapped, aad)
    except (ValueError, InvalidTag) as exc:
        raise BackupCryptoError(
            "failed to unwrap backup DEK (wrong key or tampered header)"
        ) from exc


def encrypt_backup_bundle(
    *,
    payload: bytes,
    backup_id: str,
    environment: RecoveryEnvironment,
    schema_revision: str,
    key_provider: BackupKeyProvider,
    cipher_suite: CipherSuite = "aes-256-gcm",
    chunk_size_bytes: int = 65536,
    rpo_tier: RpoTier = "standard",
    wal_lsn: str | None = None,
    wal_segment: str | None = None,
    components: list[str] | None = None,
    source_host: str = "local",
    now: datetime | None = None,
) -> EncryptedBackupBundle:
    if cipher_suite not in _VALID_CIPHERS:
        raise BackupCryptoError(f"unsupported cipher_suite: {cipher_suite!r}")
    if chunk_size_bytes < 1024 or chunk_size_bytes > 16777216:
        raise BackupCryptoError("chunk_size_bytes must be between 1024 and 16777216")

    kek = key_provider.get_master_key()
    kek_id = compute_kek_id(kek)
    dek = secrets.token_bytes(32)
    nonce_prefix = secrets.token_bytes(4)
    stream_key = _hkdf_derive(dek, f"maxfolio-backup-stream-v1:{backup_id}".encode())
    aead = _make_aead(cipher_suite, stream_key)

    wrapped_dek_b64, wrap_nonce_b64 = _wrap_dek(
        kek=kek,
        dek=dek,
        backup_id=backup_id,
        environment=environment,
        kek_id=kek_id,
    )

    chunks: list[bytes] = []
    ct_hasher = hashlib.sha256()
    if len(payload) == 0:
        raw_slices = [b""]
    else:
        raw_slices = [
            payload[i : i + chunk_size_bytes]
            for i in range(0, len(payload), chunk_size_bytes)
        ]

    total = len(raw_slices)
    for idx, chunk_pt in enumerate(raw_slices):
        is_final = idx == total - 1
        nonce = _chunk_nonce(nonce_prefix, idx)
        aad = _chunk_aad(
            cipher_suite=cipher_suite,
            backup_id=backup_id,
            environment=environment,
            chunk_index=idx,
            is_final=is_final,
        )
        ct = aead.encrypt(nonce, chunk_pt, aad)
        chunks.append(ct)
        ct_hasher.update(ct)

    ts = _ensure_utc(now or datetime.now(UTC))
    unsigned_manifest = BackupManifest(
        format_version=FORMAT_VERSION,
        backup_id=backup_id,
        environment=environment,
        schema_revision=schema_revision,
        cipher_suite=cipher_suite,
        kek_id=kek_id,
        wrapped_dek_b64=wrapped_dek_b64,
        wrap_nonce_b64=wrap_nonce_b64,
        nonce_prefix_b64=base64.b64encode(nonce_prefix).decode("ascii"),
        chunk_size_bytes=chunk_size_bytes,
        chunk_count=total,
        plaintext_size_bytes=len(payload),
        content_sha256=_sha256_hex(payload),
        ciphertext_sha256=ct_hasher.hexdigest(),
        rpo_tier=rpo_tier,
        wal_lsn=wal_lsn,
        wal_segment=wal_segment,
        components=components or ["database"],
        source_host=source_host,
        created_at=_format_utc(ts),
    )
    mac = _compute_manifest_hmac(dek, unsigned_manifest)
    manifest = unsigned_manifest.model_copy(update={"manifest_hmac": mac})
    return EncryptedBackupBundle(manifest=manifest, chunks=chunks)


def decrypt_backup_bundle(
    *,
    bundle: EncryptedBackupBundle,
    key_provider: BackupKeyProvider,
) -> bytes:
    manifest = bundle.manifest
    if manifest.format_version != FORMAT_VERSION:
        raise BackupCryptoError(
            f"unsupported backup format_version: {manifest.format_version!r}"
        )
    if manifest.cipher_suite not in _VALID_CIPHERS:
        raise BackupCryptoError(f"unsupported cipher_suite: {manifest.cipher_suite!r}")
    kek = key_provider.get_master_key()
    kek_id = compute_kek_id(kek)
    if not hmac.compare_digest(kek_id, manifest.kek_id):
        raise BackupCryptoError(
            f"KEK mismatch: manifest requires {manifest.kek_id}, got {kek_id}"
        )

    dek = _unwrap_dek(kek=kek, manifest=manifest)
    expected_mac = _compute_manifest_hmac(dek, manifest)
    if not hmac.compare_digest(expected_mac, manifest.manifest_hmac):
        raise BackupCryptoError("manifest HMAC verification failed")

    if len(bundle.chunks) != manifest.chunk_count:
        raise BackupCryptoError(
            f"chunk count mismatch: expected {manifest.chunk_count}, got {len(bundle.chunks)}"
        )

    ct_hasher = hashlib.sha256()
    for chunk in bundle.chunks:
        ct_hasher.update(chunk)
    if not hmac.compare_digest(ct_hasher.hexdigest(), manifest.ciphertext_sha256):
        raise BackupCryptoError("ciphertext SHA-256 mismatch")

    try:
        nonce_prefix = base64.b64decode(manifest.nonce_prefix_b64, validate=True)
    except ValueError as exc:
        raise BackupCryptoError("invalid nonce_prefix_b64") from exc
    if len(nonce_prefix) != 4:
        raise BackupCryptoError("nonce_prefix must be 4 bytes")

    stream_key = _hkdf_derive(
        dek, f"maxfolio-backup-stream-v1:{manifest.backup_id}".encode()
    )
    aead = _make_aead(manifest.cipher_suite, stream_key)
    out = bytearray()
    total = len(bundle.chunks)
    for idx, ct in enumerate(bundle.chunks):
        is_final = idx == total - 1
        nonce = _chunk_nonce(nonce_prefix, idx)
        aad = _chunk_aad(
            cipher_suite=manifest.cipher_suite,
            backup_id=manifest.backup_id,
            environment=manifest.environment,
            chunk_index=idx,
            is_final=is_final,
        )
        try:
            pt = aead.decrypt(nonce, ct, aad)
        except InvalidTag as exc:
            raise BackupCryptoError(
                f"AEAD tag verification failed on chunk {idx}"
            ) from exc
        out.extend(pt)

    plaintext = bytes(out)
    if len(plaintext) != manifest.plaintext_size_bytes:
        raise BackupCryptoError("plaintext size mismatch")
    if not hmac.compare_digest(_sha256_hex(plaintext), manifest.content_sha256):
        raise BackupCryptoError("plaintext SHA-256 mismatch")
    return plaintext


def rewrap_backup_dek(
    *,
    bundle: EncryptedBackupBundle,
    old_key_provider: BackupKeyProvider,
    new_key_provider: BackupKeyProvider,
) -> EncryptedBackupBundle:
    """Rotate KEK by re-wrapping only the 256-bit DEK and re-signing the manifest.

    Chunk ciphertexts remain untouched and immutable because chunk AAD excludes
    `kek_id` (while `kek_id` remains cryptographically bound in DEK-wrap AAD
    and the HKDF-derived manifest HMAC).
    """
    m = bundle.manifest
    if m.format_version != FORMAT_VERSION:
        raise BackupCryptoError(
            f"unsupported backup format_version: {m.format_version!r}"
        )
    if m.cipher_suite not in _VALID_CIPHERS:
        raise BackupCryptoError(f"unsupported cipher_suite: {m.cipher_suite!r}")
    old_kek = old_key_provider.get_master_key()
    old_kek_id = compute_kek_id(old_kek)
    if not hmac.compare_digest(old_kek_id, m.kek_id):
        raise BackupCryptoError(
            f"old KEK mismatch: manifest requires {m.kek_id}, got {old_kek_id}"
        )
    dek = _unwrap_dek(kek=old_kek, manifest=m)
    expected_mac = _compute_manifest_hmac(dek, m)
    if not hmac.compare_digest(expected_mac, m.manifest_hmac):
        raise BackupCryptoError("manifest HMAC verification failed before rewrap")

    new_kek = new_key_provider.get_master_key()
    new_kek_id = compute_kek_id(new_kek)
    new_wrapped_b64, new_wrap_nonce_b64 = _wrap_dek(
        kek=new_kek,
        dek=dek,
        backup_id=m.backup_id,
        environment=m.environment,
        kek_id=new_kek_id,
    )
    updated_unsigned = m.model_copy(
        update={
            "kek_id": new_kek_id,
            "wrapped_dek_b64": new_wrapped_b64,
            "wrap_nonce_b64": new_wrap_nonce_b64,
        }
    )
    new_mac = _compute_manifest_hmac(dek, updated_unsigned)
    updated_manifest = updated_unsigned.model_copy(update={"manifest_hmac": new_mac})
    return EncryptedBackupBundle(manifest=updated_manifest, chunks=list(bundle.chunks))


# ---------------------------------------------------------------------------
# Independent Destinations (Q387)
# ---------------------------------------------------------------------------


class BackupDestination(Protocol):
    def write_bundle(self, bundle: EncryptedBackupBundle) -> DestinationWriteResult: ...


class LocalFilesystemDestination:
    """Atomic local directory destination storing manifest.json and chunk files."""

    def __init__(self, base_dir: Path, name: str = "local-primary") -> None:
        self._base_dir: Path = base_dir
        self._name: str = name

    def _safe_bundle_dir(self, backup_id: str) -> Path:
        safe_id = validate_backup_id(backup_id)
        base_resolved = self._base_dir.resolve()
        target_dir = (self._base_dir / safe_id).resolve()
        if target_dir.parent != base_resolved:
            raise BackupDestinationError(
                f"backup path escapes base directory: {backup_id!r}"
            )
        return target_dir

    def write_bundle(self, bundle: EncryptedBackupBundle) -> DestinationWriteResult:
        backup_id = validate_backup_id(bundle.manifest.backup_id)
        self._base_dir.mkdir(parents=True, exist_ok=True)
        target_dir = self._safe_bundle_dir(backup_id)
        tmp_dir = self._base_dir / f".tmp-{backup_id}-{secrets.token_hex(4)}"
        old_dir: Path | None = None
        try:
            tmp_dir.mkdir(parents=True, exist_ok=True)
            manifest_path = tmp_dir / "manifest.json"
            manifest_path.write_text(
                bundle.manifest.model_dump_json(indent=2), encoding="utf-8"
            )
            for idx, chunk in enumerate(bundle.chunks):
                (tmp_dir / f"chunk-{idx:06d}.bin").write_bytes(chunk)
            if target_dir.exists():
                old_dir = self._base_dir / f".old-{backup_id}-{secrets.token_hex(4)}"
                target_dir.rename(old_dir)
            tmp_dir.rename(target_dir)
            if old_dir is not None and old_dir.exists():
                shutil.rmtree(old_dir, ignore_errors=True)
        except OSError as exc:
            if old_dir is not None and old_dir.exists() and not target_dir.exists():
                old_dir.rename(target_dir)
            if tmp_dir.exists():
                shutil.rmtree(tmp_dir, ignore_errors=True)
            raise BackupDestinationError(
                f"failed writing local backup destination {target_dir}: {exc}"
            ) from exc
        return DestinationWriteResult(
            kind="local",
            name=self._name,
            status="stored",
            location=str(target_dir),
            simulated=False,
        )

    def read_bundle(self, backup_id: str) -> EncryptedBackupBundle:
        target_dir = self._safe_bundle_dir(backup_id)
        manifest_path = target_dir / "manifest.json"
        if not manifest_path.is_file():
            raise BackupDestinationError(f"backup manifest not found: {manifest_path}")
        manifest = BackupManifest.model_validate_json(
            manifest_path.read_text(encoding="utf-8")
        )
        chunks: list[bytes] = []
        for idx in range(manifest.chunk_count):
            chunk_path = target_dir / f"chunk-{idx:06d}.bin"
            if not chunk_path.is_file():
                raise BackupDestinationError(f"missing backup chunk: {chunk_path}")
            chunks.append(chunk_path.read_bytes())
        return EncryptedBackupBundle(manifest=manifest, chunks=chunks)


class SimulatedOffsiteDestination:
    """Offline simulated offsite object-store destination (no network or credentials)."""

    def __init__(self, name: str = "offsite-sim") -> None:
        self._name: str = name
        self._objects: dict[str, EncryptedBackupBundle] = {}

    def write_bundle(self, bundle: EncryptedBackupBundle) -> DestinationWriteResult:
        bid = bundle.manifest.backup_id
        self._objects[bid] = bundle
        return DestinationWriteResult(
            kind="simulated_offsite",
            name=self._name,
            status="stored",
            location=f"sim-offsite://{self._name}/{bid}",
            simulated=True,
        )


class SimulatedGoogleDriveDestination:
    """Optional offline simulated Google Drive destination (Q387)."""

    def __init__(self, *, enabled: bool = False, name: str = "gdrive-opt") -> None:
        self._enabled: bool = enabled
        self._name: str = name
        self._objects: dict[str, EncryptedBackupBundle] = {}

    def write_bundle(self, bundle: EncryptedBackupBundle) -> DestinationWriteResult:
        if not self._enabled:
            raise BackupDestinationError(
                f"optional Google Drive destination {self._name!r} is disabled"
            )
        bid = bundle.manifest.backup_id
        self._objects[bid] = bundle
        return DestinationWriteResult(
            kind="simulated_gdrive",
            name=self._name,
            status="stored",
            location=f"sim-gdrive://{self._name}/{bid}",
            simulated=True,
        )


# ---------------------------------------------------------------------------
# Policies & DTO mappers
# ---------------------------------------------------------------------------


def _policy_to_dto(row: BackupPolicyRecord) -> BackupPolicyDTO:
    return BackupPolicyDTO(
        environment=_narrow_env(row.environment),
        cipher_suite=_narrow_cipher(row.cipher_suite),
        chunk_size_bytes=row.chunk_size_bytes,
        retention_days=row.retention_days,
        rpo_tier=_narrow_rpo(row.rpo_tier),
        wal_enabled=row.wal_enabled,
        file_mounts=row.file_mounts_json,
        destinations=row.destinations_json,
        updated_at=_format_utc(row.updated_at),
    )


def _backup_to_dto(row: BackupRecord) -> BackupRecordDTO:
    return BackupRecordDTO(
        backup_id=row.backup_id,
        environment=_narrow_env(row.environment),
        status=_narrow_backup_status(row.status),
        cipher_suite=_narrow_cipher(row.cipher_suite),
        kek_id=row.kek_id,
        schema_revision=row.schema_revision,
        content_sha256=row.content_sha256,
        ciphertext_sha256=row.ciphertext_sha256,
        chunk_count=row.chunk_count,
        chunk_size_bytes=row.chunk_size_bytes,
        manifest_hmac=row.manifest_hmac,
        rpo_tier=_narrow_rpo(row.rpo_tier),
        wal_lsn=row.wal_lsn,
        wal_segment=row.wal_segment,
        components=row.components_json,
        destination_statuses=row.destination_statuses_json,
        source_host=row.source_host,
        bundle_path=row.bundle_path,
        created_at=_format_utc(row.created_at),
        verified_at=_format_utc(row.verified_at) if row.verified_at else None,
    )


def _drill_to_dto(row: RestoreDrillRecord) -> RestoreDrillDTO:
    return RestoreDrillDTO(
        drill_id=row.drill_id,
        backup_id=row.backup_id,
        source_environment=_narrow_env(row.source_environment),
        target_environment=_narrow_env(row.target_environment),
        isolated_target=row.isolated_target,
        status=_narrow_drill_status(row.status),
        manifest_verified=row.manifest_verified,
        integrity_passed=row.integrity_passed,
        analytics_deferred_until_verified=row.analytics_deferred_until_verified,
        reconciliation_required=row.reconciliation_required,
        safe_workflows_resumed=row.safe_workflows_resumed_json,
        unsafe_workflows_held=row.unsafe_workflows_held_json,
        failure_reason=row.failure_reason,
        started_at=_format_utc(row.started_at),
        completed_at=_format_utc(row.completed_at) if row.completed_at else None,
        reconciled_at=_format_utc(row.reconciled_at) if row.reconciled_at else None,
    )


def _gate_to_dto(row: RecoveryGateRecord) -> RecoveryGateDTO:
    return RecoveryGateDTO(
        environment=_narrow_env(row.environment),
        status=_narrow_gate_status(row.status),
        reason=row.reason,
        backup_id=row.backup_id,
        drill_id=row.drill_id,
        updated_by=row.updated_by,
        updated_at=_format_utc(row.updated_at),
    )


def _lease_to_dto(row: HostOwnershipLeaseRecord) -> HostOwnershipLeaseDTO:
    return HostOwnershipLeaseDTO(
        environment=_narrow_env(row.environment),
        owner_host_id=row.owner_host_id,
        fencing_token=row.fencing_token,
        lease_status=_narrow_lease_status(row.lease_status),
        handover_approved_by=row.handover_approved_by,
        acquired_at=_format_utc(row.acquired_at),
        expires_at=_format_utc(row.expires_at),
    )


def _deploy_to_dto(row: DeploymentGateRecord) -> DeploymentGateDTO:
    return DeploymentGateDTO(
        gate_id=row.gate_id,
        environment=_narrow_env(row.environment),
        image_version=row.image_version,
        architectures=row.architectures_json,
        schema_revision=row.schema_revision,
        drain_completed=row.drain_completed,
        rollback_version=row.rollback_version,
        rollback_backup_id=row.rollback_backup_id,
        approval_phrase=row.approval_phrase,
        approved_by=row.approved_by,
        status=_narrow_deploy_status(row.status),
        created_at=_format_utc(row.created_at),
        approved_at=_format_utc(row.approved_at) if row.approved_at else None,
    )


def get_backup_policy(
    session: Session, environment: RecoveryEnvironment
) -> BackupPolicyDTO:
    row = session.get(BackupPolicyRecord, environment)
    if row is None:
        return BackupPolicyDTO(
            environment=environment,
            cipher_suite="aes-256-gcm",
            chunk_size_bytes=65536,
            retention_days=30,
            rpo_tier="standard",
            wal_enabled=False,
            file_mounts=[],
            destinations=[
                {"kind": "local", "name": "local-primary", "enabled": True},
                {"kind": "simulated_offsite", "name": "offsite-sim", "enabled": True},
                {"kind": "simulated_gdrive", "name": "gdrive-opt", "enabled": False},
            ],
            updated_at=_format_utc(datetime.now(UTC)),
        )
    return _policy_to_dto(row)


def upsert_backup_policy(
    session: Session,
    policy: BackupPolicyInput,
    *,
    actor_id: str,
    now: datetime | None = None,
) -> BackupPolicyDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(BackupPolicyRecord, policy.environment)
    if row is None:
        row = BackupPolicyRecord(
            environment=policy.environment,
            cipher_suite=policy.cipher_suite,
            chunk_size_bytes=policy.chunk_size_bytes,
            retention_days=policy.retention_days,
            rpo_tier=policy.rpo_tier,
            wal_enabled=policy.wal_enabled,
            file_mounts_json=policy.file_mounts,
            destinations_json=policy.destinations,
            updated_at=ts,
        )
        session.add(row)
    else:
        row.cipher_suite = policy.cipher_suite
        row.chunk_size_bytes = policy.chunk_size_bytes
        row.retention_days = policy.retention_days
        row.rpo_tier = policy.rpo_tier
        row.wal_enabled = policy.wal_enabled
        row.file_mounts_json = policy.file_mounts
        row.destinations_json = policy.destinations
        row.updated_at = ts
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="backup_policy_updated",
        actor_id=actor_id,
        environment=policy.environment,
        outcome="recorded",
        reason_code="policy_saved",
        metadata={
            "cipher_suite": policy.cipher_suite,
            "rpo_tier": policy.rpo_tier,
            "wal_enabled": policy.wal_enabled,
            "file_mount_count": len(policy.file_mounts),
            "destination_count": len(policy.destinations),
        },
        now=ts,
    )
    session.commit()
    return _policy_to_dto(row)


# ---------------------------------------------------------------------------
# Logical Backup, Verification, Isolated Restore Drill & Reconciliation
# ---------------------------------------------------------------------------


_MAX_MOUNT_FILES = 200
_MAX_FILE_HASH_BYTES = 16 * 1024 * 1024


def _collect_file_mount_inventory(mounts: list[str]) -> list[dict[str, object]]:
    entries: list[dict[str, object]] = []
    for mount in mounts:
        p = Path(mount)
        if not p.exists():
            entries.append({"path": mount, "exists": False, "file_count": 0})
            continue
        if p.is_file():
            if p.stat().st_size > _MAX_FILE_HASH_BYTES:
                entries.append(
                    {
                        "path": mount,
                        "exists": True,
                        "file_count": 1,
                        "hashed_count": 0,
                        "skipped_oversize": 1,
                    }
                )
            else:
                entries.append(
                    {
                        "path": mount,
                        "exists": True,
                        "file_count": 1,
                        "hashed_count": 1,
                        "sha256": _sha256_hex(p.read_bytes()),
                    }
                )
            continue
        files: list[Path] = []
        truncated = False
        for candidate in p.rglob("*"):
            if candidate.is_symlink() or not candidate.is_file():
                continue
            if len(files) >= _MAX_MOUNT_FILES:
                truncated = True
                break
            files.append(candidate)
        file_hashes: dict[str, str] = {}
        skipped_oversize = 0
        for f in sorted(files):
            if f.stat().st_size > _MAX_FILE_HASH_BYTES:
                skipped_oversize += 1
                continue
            rel = str(f.relative_to(p))
            file_hashes[rel] = _sha256_hex(f.read_bytes())
        entries.append(
            {
                "path": mount,
                "exists": True,
                "file_count": len(files),
                "hashed_count": len(file_hashes),
                "skipped_oversize": skipped_oversize,
                "truncated": truncated,
                "hashes": file_hashes,
            }
        )
    return entries


def classify_workflow_resume(
    candidates: list[WorkflowResumeCandidate],
) -> tuple[list[str], list[str]]:
    """Q367: Auto-resume only read-only, non-side-effecting work with known lease state."""
    resumed: list[str] = []
    held: list[str] = []
    for item in candidates:
        if not item.side_effecting and not item.unknown_lease:
            resumed.append(item.workflow_id)
        else:
            held.append(item.workflow_id)
    return resumed, held


def create_encrypted_backup(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    key_provider: BackupKeyProvider,
    local_backup_dir: Path,
    workflow_states: list[dict[str, object]] | None = None,
    schema_revision: str = "0018",
    wal_lsn: str | None = None,
    wal_segment: str | None = None,
    source_host: str = "local",
    actor_id: str = "operator",
    now: datetime | None = None,
) -> BackupRecordDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    policy = get_backup_policy(session, environment)
    backup_id = _new_id(f"bkp-{environment}")

    mount_inventory = _collect_file_mount_inventory(policy.file_mounts)
    snapshot: dict[str, object] = {
        "snapshot_version": FORMAT_VERSION,
        "backup_id": backup_id,
        "environment": environment,
        "schema_revision": schema_revision,
        "rpo_tier": policy.rpo_tier,
        "wal_enabled": policy.wal_enabled,
        "wal_lsn": wal_lsn,
        "wal_segment": wal_segment,
        "workflow_states": workflow_states or [],
        "file_mounts": mount_inventory,
        "captured_at": _format_utc(ts),
    }
    payload = json.dumps(snapshot, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    components = ["database", "workflow_state"]
    if policy.file_mounts:
        components.append("file_mounts")
    if policy.wal_enabled or wal_lsn:
        components.append("wal_metadata")

    bundle = encrypt_backup_bundle(
        payload=payload,
        backup_id=backup_id,
        environment=environment,
        schema_revision=schema_revision,
        key_provider=key_provider,
        cipher_suite=policy.cipher_suite,
        chunk_size_bytes=policy.chunk_size_bytes,
        rpo_tier=policy.rpo_tier,
        wal_lsn=wal_lsn,
        wal_segment=wal_segment,
        components=components,
        source_host=source_host,
        now=ts,
    )

    dest_results: list[dict[str, object]] = []
    primary_bundle_path: str | None = None
    for dcfg in policy.destinations:
        kind = str(dcfg.get("kind", "local"))
        name = str(dcfg.get("name", kind))
        enabled = bool(dcfg.get("enabled", True))
        if not enabled:
            dest_results.append(
                DestinationWriteResult(
                    kind=cast(DestinationKind, kind),
                    name=name,
                    status="skipped",
                    location="",
                    simulated=kind != "local",
                    detail="disabled_by_policy",
                ).model_dump()
            )
            continue
        if kind == "local":
            res = LocalFilesystemDestination(local_backup_dir, name=name).write_bundle(
                bundle
            )
            primary_bundle_path = res.location
            dest_results.append(res.model_dump())
        elif kind == "simulated_offsite":
            res = SimulatedOffsiteDestination(name=name).write_bundle(bundle)
            dest_results.append(res.model_dump())
        elif kind == "simulated_gdrive":
            res = SimulatedGoogleDriveDestination(enabled=True, name=name).write_bundle(
                bundle
            )
            dest_results.append(res.model_dump())
        else:
            raise BackupDestinationError(f"unsupported destination kind: {kind!r}")

    m = bundle.manifest
    row = BackupRecord(
        backup_id=m.backup_id,
        environment=m.environment,
        status="created",
        cipher_suite=m.cipher_suite,
        kek_id=m.kek_id,
        schema_revision=m.schema_revision,
        content_sha256=m.content_sha256,
        ciphertext_sha256=m.ciphertext_sha256,
        chunk_count=m.chunk_count,
        chunk_size_bytes=m.chunk_size_bytes,
        manifest_hmac=m.manifest_hmac,
        wrapped_dek_b64=m.wrapped_dek_b64,
        wrap_nonce_b64=m.wrap_nonce_b64,
        nonce_prefix_b64=m.nonce_prefix_b64,
        rpo_tier=m.rpo_tier,
        wal_lsn=m.wal_lsn,
        wal_segment=m.wal_segment,
        components_json=m.components,
        destination_statuses_json=dest_results,
        source_host=m.source_host,
        bundle_path=primary_bundle_path,
        created_at=ts,
    )
    session.add(row)
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="backup_created",
        actor_id=actor_id,
        environment=environment,
        outcome="allowed",
        reason_code="encrypted_bundle_stored",
        metadata={
            "backup_id": backup_id,
            "cipher_suite": m.cipher_suite,
            "kek_id": m.kek_id,
            "chunk_count": m.chunk_count,
            "rpo_tier": m.rpo_tier,
        },
        now=ts,
    )
    session.commit()
    return _backup_to_dto(row)


def list_backups(
    session: Session,
    *,
    environment: RecoveryEnvironment | None = None,
    limit: int = 50,
) -> list[BackupRecordDTO]:
    stmt = select(BackupRecord).order_by(desc(BackupRecord.created_at))
    if environment is not None:
        stmt = stmt.where(BackupRecord.environment == environment)
    stmt = stmt.limit(max(1, min(limit, 200)))
    return [_backup_to_dto(r) for r in session.execute(stmt).scalars().all()]


def _load_bundle_for_record(row: BackupRecord) -> EncryptedBackupBundle:
    if not row.bundle_path:
        raise BackupDestinationError(
            f"backup {row.backup_id} has no local bundle_path stored"
        )
    bundle_dir = Path(row.bundle_path)
    return LocalFilesystemDestination(bundle_dir.parent).read_bundle(bundle_dir.name)


def verify_backup_manifest(
    session: Session,
    *,
    backup_id: str,
    key_provider: BackupKeyProvider,
    actor_id: str = "operator",
    now: datetime | None = None,
) -> BackupRecordDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(BackupRecord, backup_id)
    if row is None:
        raise RecoveryGateError(f"backup not found: {backup_id}")
    bundle = _load_bundle_for_record(row)
    _ = decrypt_backup_bundle(bundle=bundle, key_provider=key_provider)
    row.status = "verified"
    row.verified_at = ts
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="backup_verified",
        actor_id=actor_id,
        environment=_narrow_env(row.environment),
        outcome="allowed",
        reason_code="manifest_and_chunks_valid",
        metadata={"backup_id": backup_id, "kek_id": row.kek_id},
        now=ts,
    )
    session.commit()
    return _backup_to_dto(row)


def rotate_backup_record_dek(
    session: Session,
    *,
    backup_id: str,
    old_key_provider: BackupKeyProvider,
    new_key_provider: BackupKeyProvider,
    actor_id: str = "operator",
    now: datetime | None = None,
) -> BackupRecordDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(BackupRecord, backup_id)
    if row is None:
        raise RecoveryGateError(f"backup not found: {backup_id}")
    bundle = _load_bundle_for_record(row)
    rotated = rewrap_backup_dek(
        bundle=bundle,
        old_key_provider=old_key_provider,
        new_key_provider=new_key_provider,
    )
    if row.bundle_path:
        bundle_dir = Path(row.bundle_path)
        _ = LocalFilesystemDestination(bundle_dir.parent).write_bundle(rotated)
    m = rotated.manifest
    row.kek_id = m.kek_id
    row.wrapped_dek_b64 = m.wrapped_dek_b64
    row.wrap_nonce_b64 = m.wrap_nonce_b64
    row.manifest_hmac = m.manifest_hmac
    row.ciphertext_sha256 = m.ciphertext_sha256
    row.status = "rotated"
    row.verified_at = ts
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="backup_kek_rotated",
        actor_id=actor_id,
        environment=_narrow_env(row.environment),
        outcome="allowed",
        reason_code="dek_rewrapped",
        metadata={"backup_id": backup_id, "new_kek_id": m.kek_id},
        now=ts,
    )
    session.commit()
    return _backup_to_dto(row)


def _set_recovery_gate(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    status: GateStatus,
    reason: str,
    updated_by: str,
    backup_id: str | None = None,
    drill_id: str | None = None,
    now: datetime,
) -> RecoveryGateDTO:
    row = session.get(RecoveryGateRecord, environment)
    if row is None:
        row = RecoveryGateRecord(
            environment=environment,
            status=status,
            reason=reason,
            backup_id=backup_id,
            drill_id=drill_id,
            updated_by=updated_by,
            updated_at=now,
        )
        session.add(row)
    else:
        row.status = status
        row.reason = reason
        row.backup_id = backup_id
        row.drill_id = drill_id
        row.updated_by = updated_by
        row.updated_at = now
    session.flush()
    return _gate_to_dto(row)


def get_recovery_gate(
    session: Session, environment: RecoveryEnvironment
) -> RecoveryGateDTO:
    row = session.get(RecoveryGateRecord, environment)
    if row is None:
        return RecoveryGateDTO(
            environment=environment,
            status="open",
            reason="no_active_recovery_gate",
            backup_id=None,
            drill_id=None,
            updated_by="system",
            updated_at=_format_utc(datetime.now(UTC)),
        )
    return _gate_to_dto(row)


def check_recovery_gate_allows_side_effects(
    session: Session, environment: RecoveryEnvironment
) -> bool:
    return get_recovery_gate(session, environment).status == "open"


def run_isolated_restore_drill(
    session: Session,
    *,
    backup_id: str,
    target_environment: RecoveryEnvironment,
    isolated_target: bool,
    key_provider: BackupKeyProvider,
    actor_id: str = "operator",
    now: datetime | None = None,
) -> RestoreDrillDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    if not isolated_target:
        raise RecoveryGateError(
            "restore drills must execute against an isolated target (isolated_target=True)"
        )
    backup = session.get(BackupRecord, backup_id)
    if backup is None:
        raise RecoveryGateError(f"backup not found: {backup_id}")

    drill_id = _new_id("drill")
    bundle = _load_bundle_for_record(backup)
    plaintext = decrypt_backup_bundle(bundle=bundle, key_provider=key_provider)
    try:
        decoded_obj = cast(object, json.loads(plaintext.decode("utf-8")))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RecoveryGateError("backup payload is not valid JSON") from exc
    if not isinstance(decoded_obj, dict):
        raise RecoveryGateError("backup payload must be a JSON object")
    snapshot = cast(dict[str, object], decoded_obj)

    # Q389: verify core snapshot integrity before analytics or downstream resume
    integrity_passed = (
        snapshot.get("backup_id") == backup.backup_id
        and snapshot.get("schema_revision") == backup.schema_revision
        and snapshot.get("environment") == backup.environment
    )
    if not integrity_passed:
        raise RecoveryGateError("core snapshot integrity verification failed")

    raw_workflows = snapshot.get("workflow_states")
    candidates: list[WorkflowResumeCandidate] = []
    if isinstance(raw_workflows, list):
        for wf in cast(list[object], raw_workflows):
            if isinstance(wf, dict):
                wfd = cast(dict[str, object], wf)
                candidates.append(
                    WorkflowResumeCandidate(
                        workflow_id=str(wfd.get("workflow_id", "")),
                        kind=str(wfd.get("kind", "unknown")),
                        side_effecting=bool(wfd.get("side_effecting", True)),
                        unknown_lease=bool(wfd.get("unknown_lease", True)),
                    )
                )
    resumed, held = classify_workflow_resume(candidates)

    drill = RestoreDrillRecord(
        drill_id=drill_id,
        backup_id=backup.backup_id,
        source_environment=backup.environment,
        target_environment=target_environment,
        isolated_target=True,
        status="completed",
        manifest_verified=True,
        integrity_passed=True,
        analytics_deferred_until_verified=True,
        reconciliation_required=True,
        safe_workflows_resumed_json=resumed,
        unsafe_workflows_held_json=held,
        failure_reason=None,
        started_at=ts,
        completed_at=ts,
        reconciled_at=None,
    )
    session.add(drill)
    _ = _set_recovery_gate(
        session,
        environment=target_environment,
        status="reconciliation_required",
        reason=f"post_restore_drill:{drill_id}",
        updated_by=actor_id,
        backup_id=backup.backup_id,
        drill_id=drill_id,
        now=ts,
    )
    append_recovery_audit_event(
        session,
        event_type="restore_drill_completed",
        actor_id=actor_id,
        environment=target_environment,
        outcome="allowed",
        reason_code="reconciliation_required",
        metadata={
            "drill_id": drill_id,
            "backup_id": backup.backup_id,
            "safe_resumed_count": len(resumed),
            "unsafe_held_count": len(held),
        },
        now=ts,
    )
    session.commit()
    return _drill_to_dto(drill)


def list_restore_drills(
    session: Session,
    *,
    environment: RecoveryEnvironment | None = None,
    limit: int = 50,
) -> list[RestoreDrillDTO]:
    stmt = select(RestoreDrillRecord).order_by(desc(RestoreDrillRecord.started_at))
    if environment is not None:
        stmt = stmt.where(RestoreDrillRecord.target_environment == environment)
    stmt = stmt.limit(max(1, min(limit, 200)))
    return [_drill_to_dto(r) for r in session.execute(stmt).scalars().all()]


def complete_post_restore_reconciliation(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    drill_id: str,
    confirmation_phrase: str,
    reason: str,
    actor_id: str,
    now: datetime | None = None,
) -> RecoveryGateDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    expected_phrase = f"REACTIVATE {environment.upper()}"
    if confirmation_phrase.strip() != expected_phrase:
        raise RecoveryGateError(
            f"exact confirmation phrase required: {expected_phrase}"
        )
    if not reason.strip():
        raise RecoveryGateError("non-empty reconciliation reason is required")
    drill = session.get(RestoreDrillRecord, drill_id)
    if drill is None or drill.target_environment != environment:
        raise RecoveryGateError(
            f"restore drill not found for {environment}: {drill_id}"
        )
    if drill.status != "completed":
        raise RecoveryGateError(
            f"restore drill {drill_id} is in state {drill.status!r} and cannot be reconciled"
        )
    current_gate = session.get(RecoveryGateRecord, environment)
    if current_gate is None or current_gate.status != "reconciliation_required":
        raise RecoveryGateError(
            f"environment {environment} is not in reconciliation_required state"
        )
    if not drill.integrity_passed or not drill.manifest_verified:
        raise RecoveryGateError("cannot reactivate from unverified restore drill")

    drill.status = "reconciled"
    drill.reconciliation_required = False
    drill.reconciled_at = ts
    gate = _set_recovery_gate(
        session,
        environment=environment,
        status="open",
        reason=reason.strip(),
        updated_by=actor_id,
        backup_id=drill.backup_id,
        drill_id=drill.drill_id,
        now=ts,
    )
    append_recovery_audit_event(
        session,
        event_type="recovery_gate_reconciled",
        actor_id=actor_id,
        environment=environment,
        outcome="allowed",
        reason_code="reactivated_after_reconciliation",
        metadata={"drill_id": drill_id, "backup_id": drill.backup_id},
        now=ts,
    )
    session.commit()
    return gate


def validate_startup_state(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    expected_schema_revision: str,
    backup_key_provider: BackupKeyProvider,
    vault_key_bytes: bytes | None = None,
    latest_schema_revision: str = "0018",
    now: datetime | None = None,
) -> StartupValidationDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    blockers: list[str] = []
    schema_matches = latest_schema_revision == expected_schema_revision
    if not schema_matches:
        blockers.append(
            f"schema_mismatch:{latest_schema_revision}!={expected_schema_revision}"
        )
    key_configured = False
    key_distinct = True
    try:
        bkey = backup_key_provider.get_master_key()
        key_configured = True
        if vault_key_bytes is not None and hmac.compare_digest(bkey, vault_key_bytes):
            key_distinct = False
            blockers.append("backup_key_reuses_vault_key")
    except BackupKeyConfigError as exc:
        blockers.append(f"backup_key_invalid:{exc}")

    gate = get_recovery_gate(session, environment)
    if gate.status != "open":
        blockers.append(f"recovery_gate_{gate.status}")

    return StartupValidationDTO(
        environment=environment,
        schema_matches=schema_matches,
        backup_key_configured=key_configured,
        backup_key_distinct_from_vault=key_distinct,
        gate_status=gate.status,
        ready_for_side_effects=len(blockers) == 0,
        blockers=blockers,
        checked_at=_format_utc(ts),
    )


# ---------------------------------------------------------------------------
# Single-owner host migration fencing (Q393)
# ---------------------------------------------------------------------------


def acquire_host_ownership(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    owner_host_id: str,
    ttl_seconds: int = 300,
    actor_id: str = "operator",
    now: datetime | None = None,
) -> HostOwnershipLeaseDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.execute(
        select(HostOwnershipLeaseRecord)
        .where(HostOwnershipLeaseRecord.environment == environment)
        .with_for_update()
    ).scalar_one_or_none()
    if row is not None and row.lease_status == "active":
        expires = _ensure_utc(row.expires_at)
        if expires > ts and row.owner_host_id != owner_host_id:
            raise HostOwnershipError(
                f"environment {environment} is already owned by {row.owner_host_id}"
            )
    if row is None:
        try:
            with session.begin_nested():
                row = HostOwnershipLeaseRecord(
                    environment=environment,
                    owner_host_id=owner_host_id,
                    fencing_token=1,
                    lease_status="active",
                    handover_approved_by=None,
                    acquired_at=ts,
                    expires_at=ts + timedelta(seconds=max(30, ttl_seconds)),
                )
                session.add(row)
                session.flush()
        except IntegrityError as exc:
            raise HostOwnershipError(
                f"concurrent ownership acquisition conflict for {environment}"
            ) from exc
    else:
        row.owner_host_id = owner_host_id
        row.fencing_token += 1
        row.lease_status = "active"
        row.acquired_at = ts
        row.expires_at = ts + timedelta(seconds=max(30, ttl_seconds))
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="host_ownership_acquired",
        actor_id=actor_id,
        environment=environment,
        outcome="allowed",
        reason_code="lease_active",
        metadata={"owner_host_id": owner_host_id, "fencing_token": row.fencing_token},
        now=ts,
    )
    session.commit()
    return _lease_to_dto(row)


def handover_host_ownership(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    current_host_id: str,
    new_host_id: str,
    expected_fencing_token: int,
    ttl_seconds: int = 300,
    actor_id: str = "operator",
    now: datetime | None = None,
) -> HostOwnershipLeaseDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.execute(
        select(HostOwnershipLeaseRecord)
        .where(HostOwnershipLeaseRecord.environment == environment)
        .with_for_update()
    ).scalar_one_or_none()
    if row is None or row.owner_host_id != current_host_id:
        raise HostOwnershipError(
            f"host {current_host_id!r} does not hold active ownership of {environment}"
        )
    if row.lease_status != "active" or _ensure_utc(row.expires_at) <= ts:
        raise HostOwnershipError(
            f"lease for {environment} is not active or has expired"
        )
    if row.fencing_token != expected_fencing_token:
        raise HostOwnershipError(
            f"stale fencing token: expected {row.fencing_token}, got {expected_fencing_token}"
        )
    row.owner_host_id = new_host_id
    row.fencing_token += 1
    row.lease_status = "active"
    row.handover_approved_by = actor_id
    row.acquired_at = ts
    row.expires_at = ts + timedelta(seconds=max(30, ttl_seconds))
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="host_ownership_handed_over",
        actor_id=actor_id,
        environment=environment,
        outcome="allowed",
        reason_code="single_owner_transferred",
        metadata={
            "previous_host_id": current_host_id,
            "new_host_id": new_host_id,
            "fencing_token": row.fencing_token,
        },
        now=ts,
    )
    session.commit()
    return _lease_to_dto(row)


# ---------------------------------------------------------------------------
# Drain, multiarch, rollback & explicit deploy gates (Q394-Q397, Q400)
# ---------------------------------------------------------------------------


def request_schema_upgrade_drain(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    actor_id: str = "operator",
    now: datetime | None = None,
) -> RecoveryGateDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    gate = _set_recovery_gate(
        session,
        environment=environment,
        status="draining",
        reason="schema_upgrade_drain_requested",
        updated_by=actor_id,
        now=ts,
    )
    append_recovery_audit_event(
        session,
        event_type="schema_upgrade_drain_requested",
        actor_id=actor_id,
        environment=environment,
        outcome="recorded",
        reason_code="draining_before_upgrade",
        metadata={},
        now=ts,
    )
    session.commit()
    return gate


def create_deployment_gate(
    session: Session,
    *,
    environment: RecoveryEnvironment,
    image_version: str,
    architectures: list[str],
    schema_revision: str,
    rollback_version: str | None,
    rollback_backup_id: str | None,
    actor_id: str = "operator",
    now: datetime | None = None,
) -> DeploymentGateDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    clean_version = image_version.strip()
    if not clean_version:
        raise DeploymentGateError("image_version must be non-empty")
    arch_set = {
        a.strip().lower().replace("linux/", "") for a in architectures if a.strip()
    }
    missing_arches = sorted(REQUIRED_ARCHITECTURES - arch_set)
    if missing_arches:
        raise DeploymentGateError(
            f"multiarch build required (missing {', '.join(missing_arches)})"
        )

    has_rollback_version = bool(rollback_version and rollback_version.strip())
    has_verified_backup = False
    if rollback_backup_id:
        bkp = session.get(BackupRecord, rollback_backup_id)
        has_verified_backup = (
            bkp is not None
            and bkp.environment == environment
            and bkp.status in ("verified", "rotated")
        )

    if not has_rollback_version and not has_verified_backup:
        raise DeploymentGateError(
            "deployment requires either a compatible rollback_version or a verified rollback_backup_id"
        )

    row = DeploymentGateRecord(
        gate_id=_new_id("deploy"),
        environment=environment,
        image_version=clean_version,
        architectures_json=sorted(arch_set),
        schema_revision=schema_revision,
        drain_completed=False,
        rollback_version=rollback_version,
        rollback_backup_id=rollback_backup_id,
        approval_phrase=None,
        approved_by=None,
        status="pending",
        created_at=ts,
        approved_at=None,
    )
    session.add(row)
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="deployment_gate_created",
        actor_id=actor_id,
        environment=environment,
        outcome="recorded",
        reason_code="awaiting_drain_and_approval",
        metadata={
            "gate_id": row.gate_id,
            "image_version": row.image_version,
            "architectures": row.architectures_json,
        },
        now=ts,
    )
    session.commit()
    return _deploy_to_dto(row)


def mark_deployment_drained(
    session: Session,
    *,
    gate_id: str,
    actor_id: str = "operator",
    set_recovery_gate_draining: bool = False,
    now: datetime | None = None,
) -> DeploymentGateDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(DeploymentGateRecord, gate_id)
    if row is None:
        raise DeploymentGateError(f"deployment gate not found: {gate_id}")
    if row.status != "pending":
        raise DeploymentGateError(
            f"deployment gate {gate_id} is in state {row.status!r} and cannot be drained"
        )
    row.drain_completed = True
    row.status = "drained"
    env = _narrow_env(row.environment)
    if set_recovery_gate_draining:
        _ = _set_recovery_gate(
            session,
            environment=env,
            status="draining",
            reason=f"schema_upgrade_drain:{gate_id}",
            updated_by=actor_id,
            now=ts,
        )
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="deployment_drain_completed",
        actor_id=actor_id,
        environment=env,
        outcome="allowed",
        reason_code="drain_verified",
        metadata={"gate_id": gate_id},
        now=ts,
    )
    session.commit()
    return _deploy_to_dto(row)


def approve_deployment_gate(
    session: Session,
    *,
    gate_id: str,
    confirmation_phrase: str,
    actor_id: str,
    now: datetime | None = None,
) -> DeploymentGateDTO:
    ts = _ensure_utc(now or datetime.now(UTC))
    row = session.get(DeploymentGateRecord, gate_id)
    if row is None:
        raise DeploymentGateError(f"deployment gate not found: {gate_id}")
    if not row.drain_completed:
        raise DeploymentGateError(
            "deployment cannot be approved before drain completes"
        )
    if row.status != "drained":
        raise DeploymentGateError(
            f"deployment gate {gate_id} is in state {row.status!r} and cannot be approved"
        )
    expected_phrase = f"DEPLOY {row.environment.upper()} {row.image_version}"
    if confirmation_phrase.strip() != expected_phrase:
        raise DeploymentGateError(
            f"exact confirmation phrase required: {expected_phrase}"
        )
    row.approval_phrase = expected_phrase
    row.approved_by = actor_id
    row.status = "approved"
    row.approved_at = ts
    session.flush()
    append_recovery_audit_event(
        session,
        event_type="deployment_gate_approved",
        actor_id=actor_id,
        environment=_narrow_env(row.environment),
        outcome="allowed",
        reason_code="explicit_owner_approval",
        metadata={"gate_id": gate_id, "image_version": row.image_version},
        now=ts,
    )
    session.commit()
    return _deploy_to_dto(row)


def list_deployment_gates(
    session: Session,
    *,
    environment: RecoveryEnvironment | None = None,
    limit: int = 50,
) -> list[DeploymentGateDTO]:
    stmt = select(DeploymentGateRecord).order_by(desc(DeploymentGateRecord.created_at))
    if environment is not None:
        stmt = stmt.where(DeploymentGateRecord.environment == environment)
    stmt = stmt.limit(max(1, min(limit, 200)))
    return [_deploy_to_dto(r) for r in session.execute(stmt).scalars().all()]
