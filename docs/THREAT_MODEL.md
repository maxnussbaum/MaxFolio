# Threat model (`Q437`)

MaxFolio is a single-operator portfolio and research system running in a disposable local development stack with synthetic data only. This document captures the M23a trust boundaries, protected assets, threat-to-control mapping, residual risks, and the pre-real-data security gate (`Q438`).

## Trust boundaries

| Boundary | Description | Enforcement |
| --- | --- | --- |
| **Loopback dev** | Browser and CLI access on `localhost`, `127.0.0.1`, or `::1` via `web` (`127.0.0.1:8080:8080`). | `infra/site.conf` rejects non-loopback `Host` headers (`403`); `MAXFOLIO_AUTH_MODE=local_optional` allows pre-bootstrap loopback setup only and enforces auth once the owner account is bootstrapped or `MAXFOLIO_AUTH_MODE=required` is set. |
| **Private-network remote access** | Any request whose `Host` header is not an explicit loopback host (when intentionally exposed through a trusted private overlay/reverse proxy). | `TrustedHostMiddleware` allowlist via `MAXFOLIO_ALLOWED_HOSTS` and `security_boundary_middleware` in `backend/maxfolio/api.py` always require a valid owner session or scoped machine token (`401` fail-closed, including on DB errors). |
| **Docker `internal: true` network** | Backend services (`db`, `temporal`, `migrate`, `api`, `worker`). | `compose.yaml` isolates all internal services on `internal: true`; only `web` joins both `internal` and `edge` and publishes a single loopback port. |
| **External telemetry & offline sinks** | Optional observability and alert sinks. | Disabled / offline-simulated by default (`replay_enabled: false`); only allowlisted non-secret, non-financial metadata passes through `redact_log_record` and `scrub_secret_text`. |

## Protected assets

- **Owner credentials**: single-owner Argon2id password hash (`OwnerAccountRecord`) and lockout state.
- **Offline recovery codes**: one-time SHA-256-hashed recovery codes (`OwnerRecoveryCodeRecord`) for lost-password recovery.
- **Session & machine tokens**: revocable opaque owner session tokens (`maxfolio_session` cookie or Bearer) and environment-scoped machine tokens (`mfm_` prefix).
- **Encrypted vault secrets**: AES-256-GCM ciphertext (`VaultSecretRecord`) bound with AAD (`secret_id|name|environment|purpose|key_version`); master key stored externally in `MAXFOLIO_VAULT_MASTER_KEY` (never in the DB).
- **Database roles**: distinct least-privilege PostgreSQL roles (`maxfolio_migrate`, `maxfolio_app`, `maxfolio_temporal`) and separate credentials in `.env`.
- **Financial records & logs**: portfolio ledger, execution audit records, append-only security audit events (`SecurityAuditEventRecord`), and persistent lockdown state (`SecurityLockdownRecord`).

## Threats and M23a controls

| Threat | Concrete M23a controls | Code / spec paths |
| --- | --- | --- |
| **Unauthenticated remote access** | Non-loopback requests always require a valid session or machine token (`401`); `Host` allowlist enforced at both Nginx and FastAPI; `Cache-Control: no-store` on all `/api/` responses; `Secure` cookie flag controlled via `MAXFOLIO_COOKIE_SECURE=1` for HTTPS. | `backend/maxfolio/api.py`, `backend/maxfolio/security.py`, `infra/site.conf`, `formal/owner_access_lockdown.qnt` (`RemoteUnauthenticatedDenied`) |
| **Research-to-execution credential bleed** | Environment-scoped machine identities (`research`, `simulated`, `shadow`, `live`, `system`); `research` contexts fail closed against execution/broker/migrate/vault-master purposes and non-research secret scopes (`CredentialIsolationError`). | `backend/maxfolio/security.py`, `formal/owner_access_lockdown.qnt` (`ResearchCredentialIsolation`) |
| **Secret or financial leakage in logs & telemetry** | `redact_log_record` enforces allowlisted scalar keys and strips `FORBIDDEN_SECRET_KEYS` / `FORBIDDEN_FINANCIAL_KEYS`; `scrub_secret_text` redacts PEM blocks, URL credentials, and Bearer tokens. | `backend/maxfolio/security.py`, `backend/maxfolio/observability.py` |
| **Stale or compromised sessions** | Opaque revocable sessions with TTL (default 8h), explicit revocation endpoint, permanent revocation semantics, and 5-minute step-up re-authentication window for sensitive actions; lockdown revokes all active sessions. | `backend/maxfolio/security.py`, `backend/maxfolio/api.py`, `formal/owner_access_lockdown.qnt` (`RevokedSessionNeverAuthenticates`) |
| **Lost password recovery** | Offline one-time recovery codes (8 generated at bootstrap, hashed before storage) allow rotating the owner password without weakening authentication or exposing plaintext codes. | `backend/maxfolio/security.py`, `backend/maxfolio/api.py` (`/api/v1/security/recover`) |
| **Database over-privilege** | ADR 010 separates `maxfolio_migrate` (schema owner/DDL), `maxfolio_app` (DML only, no `CREATE`/superuser), and `maxfolio_temporal` (isolated to `temporal` and `temporal_visibility` DBs) with distinct required passwords validated before startup. | `infra/postgres-init/01-roles.sh`, `compose.yaml`, `scripts/verify_compose.py` (`--check-roles`) |
| **Restart bypass of persistent lockdown** | Global lockdown latch persists in PostgreSQL (`SecurityLockdownRecord`), blocks all mutating API routes (`423`) except lockdown/auth recovery paths, survives restarts, and requires `UNLOCK SYSTEM` + non-empty reason + fresh step-up reauth to clear. | `backend/maxfolio/security.py`, `backend/maxfolio/api.py`, `formal/owner_access_lockdown.qnt` (`LockdownPersistsUntilAuthorizedClear`) |
| **Tampered vault ciphertext** | AES-256-GCM authenticated encryption with per-record AAD binding `secret_id`, `name`, `environment`, `purpose`, and `key_version`; rotated or revoked secrets reject active decryption; 32-byte master key loaded solely from `MAXFOLIO_VAULT_MASTER_KEY`. | `backend/maxfolio/security.py` |

## Residual risks & explicit limitations

- **Passkeys and TOTP deferred (`Q404`)**: current authentication uses single-owner Argon2id passwords with brute-force lockout (5 attempts / 900s) and offline recovery codes; phishing-resistant MFA is planned later.
- **Single-owner model (`Q407`, `Q408`)**: no multi-user role administration or household multi-owner UI is implemented yet.
- **Local environment master key**: `EnvMasterKeyProvider` protects against DB-only disclosure, not a compromised host/container runtime with access to process environment variables.
- **Synthetic dev stack only**: this stack remains disposable and unsuitable for real capital or personal records until encrypted backups and tested restore (`M23b`) and the gate below are verified.
- **Loopback host trust**: on a shared host, other local processes can reach `127.0.0.1:8080`.

## Pre-real-data security gate checklist (`Q438`)

Before storing real financial records, personal identifiers, or live credentials:

1. **Auth boundary**: set `MAXFOLIO_AUTH_MODE=required`, configure explicit `MAXFOLIO_ALLOWED_HOSTS` (no wildcards), terminate TLS at a trusted proxy, and set `MAXFOLIO_COOKIE_SECURE=1`.
2. **Owner bootstrap & recovery**: bootstrap the owner password (≥12 chars), store the 8 offline recovery codes outside the repository and host volume, and test password recovery once on a non-production copy.
3. **External vault key & secrets**: move `MAXFOLIO_VAULT_MASTER_KEY` to owner-only external secret storage (outside git and DB backups), verify key rotation/revocation, and ensure zero live keys exist in `.env` within the checkout.
4. **DB role separation**: run `python3 scripts/verify_compose.py --check-roles` against the deployment env file and confirm `api`/`worker` connect only as `maxfolio_app`, `migrate` as `maxfolio_migrate`, and `temporal` as `maxfolio_temporal`.
5. **Backups & restore (`M23b`)**: enable encrypted backups with separate key custody and complete a verified restore drill before loading real data.
6. **Telemetry & redaction**: keep external telemetry disabled until allowlist redaction and offline sink behavior are verified on real-shaped synthetic fixtures.
7. **Verification gates**: pass `pytest tests/test_security.py tests/test_security_api.py tests/test_compose_verify.py`, `make formal-check` (including `formal/owner_access_lockdown.qnt`), `make verify-compose`, and `make public-release-check`.
