# Public repository boundary

Run this unauthenticated development stack only on a trusted single-user computer. Other local processes can reach loopback. Use synthetic inputs only. Leave tunnels and LAN forwarding off. No broker credentials, production roles or analytics keys belong in this stack.

Keep strategies, exports, account identifiers, employer policies and backups outside the checkout, for example under ~/.local/share/maxfolio with owner-only access. Bootstrap creates an ignored .env for the disposable local database. Restrict it to the owner. Never put production secrets there.

After initializing Git and running `make setup`, install Gitleaks `v8.28.0` (matching `.github/actions/ci-governance/action.yml`) and run `make hooks`. Check that `.githooks` files are executable. Inspect `git diff --cached` and `git status --ignored` before committing. Run `make public-release-check` after committing and before pushing. Review all history and enable GitHub secret scanning and push protection where available. Give public CI synthetic fixtures only. Never attach a personal machine as a public PR runner.

Ignore patterns, path checks and scanners can miss sensitive values and hooks can be bypassed. Inspect logs, generated clients and image build contexts. If a secret escapes, revoke it immediately, check access records, purge affected artifacts and coordinate history cleanup. Never submit secrets in issues. Use private vulnerability reporting when enabled.

With `M23a`, non-loopback requests always fail closed behind the owner-access authentication boundary (`MAXFOLIO_AUTH_MODE=required` enforces authentication for loopback too, with `MAXFOLIO_ALLOWED_HOSTS` constraining accepted hosts and `MAXFOLIO_COOKIE_SECURE=1` for HTTPS deployments). The Compose stack enforces separate least-privilege PostgreSQL roles per ADR 010 (`maxfolio_migrate`, `maxfolio_app`, `maxfolio_temporal`) with distinct required credentials validated via `scripts/verify_compose.py --check-roles`. Store `MAXFOLIO_VAULT_MASTER_KEY` externally outside Git and database backups; never store plaintext secrets or recovery codes in the repository. See [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md) for trust boundaries, threat-to-control mappings, residual risks, and the pre-real-data security gate (`Q437`, `Q438`).

