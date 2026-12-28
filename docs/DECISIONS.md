# Architecture decisions

| ADR | Decision | Alternative and reconsideration trigger |
|---|---|---|
| 001 | Make coordinates a Cargo workspace, uv and pnpm | Measure no-op and single-component edits before considering Bazel. Adopt only with net benefits. |
| 002 | Rust engine plus Python orchestration, typed PyO3 boundary | Keep research libraries in Python. Port numerical kernels after profiling. |
| 003 | PostgreSQL, Alembic and derived views | Add Parquet and DuckDB for expensive long histories. Avoid general event sourcing for preferences. |
| 004 | Temporal coordinates durable operations | Prefer one worker initially. Add remote workers on measured need. Review history exposure and service costs before live use. |
| 005 | Vite SPA, OpenAPI, Orval and TanStack | One client contract. No additional server-side rendering runtime. |
| 006 | Local single owner and separate environments | No tenant system or remote feature flags. Require owner authentication before remote deployment. |
| 007 | Public source with private data outside Git | PolyForm Noncommercial. No registries. Recheck publication rights and third-party terms before sharing. |
| 008 | Central technical libraries | Evaluate calendar libraries, comparison coverage, licensing, deterministic versions and alternatives before custom code. |
| 009 | PostHog optional | No telemetry dependency in core. No financial fields. Keep operational evidence locally. |
| 010 | Development-only Compose role | Separate application, migration and Temporal credentials and test credential rotation before real data. |
| 011 | First-class Strategy Sleeves with hidden 100% single-sleeve default and physical-account separation | Avoid flat account-bound strategies that force a rewrite for multi-strategy portfolios; hide sleeve complexity in Simple UI mode until needed. |
| 012 | Centralized 17-stage provider-agnostic decision pipeline with risk-engine veto and explicit do-nothing decisions | Reject per-strategy direct broker dispatch; reevaluate stage composition only when measured latency or new asset classes require explicit extensions. |
| 013 | 10 independent per-strategy execution modes and versioned lifecycle state machine | Avoid binary paper/live flags; enforce zero bleed from research/simulation into live state and require explicit authorization for live promotion or capital ramps. |
| 014 | Capability-driven fail-closed instrument and compliance validation (ETF-first, derivatives research-only) | Avoid speculative derivatives infrastructure early while preventing ETF-only hardcoding; add non-ETF execution only after risk, data and broker contracts pass. |
| 015 | Virtual sub-portfolio accounting with pre-execution deterministic conflict policies | Authoritative physical brokerage ledger remains source of truth; virtual sleeve transfers never fabricate cash, positions or synthetic taxable events. |
| 016 | Declarative, versioned, schema-validated rule packs (TOML preferred; JSON/YAML where appropriate) for tax rules, compliance policies, templates, capabilities and stress scenarios | Keep rule packs strictly data-only (no embedded scripts or untrusted eval), with effective dates, provenance citations, content hashes and fail-closed schema validation; keep private personal packs outside Git. |
| 017 | Declarative, data-only Strategy DSL (TOML preferred; JSON/YAML supported) compiled into a typed Rust IR/AST | Author strategies as composable data files over reviewed deterministic Rust operators rather than custom orchestration code; serves as canonical schema for UI controls, sweeps, replay manifests, isolated AI hypotheses and external private strategy repos. |
| 018 | Envelope-encrypted chunked AEAD backups (`aes-256-gcm` default, `chacha20-poly1305` option) with dedicated `MAXFOLIO_BACKUP_KEY`, HKDF-SHA256 subkeys, HMAC-authenticated manifests, and mandatory reconcile-before-reactivation gate | Per-backup 256-bit DEKs keep KEK rotation cheap (re-wrap DEK only without rewriting chunks); chunk AAD prevents reordering/truncation; reuse of `MAXFOLIO_VAULT_MASTER_KEY` is forbidden fail-closed. |
