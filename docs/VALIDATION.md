# 0.1.0 verification record

The local Linux build passed make verify build, including Rust format, Clippy, one Rust unit test, native extension import, Ruff, basedpyright, schema and generated client checks, TypeScript, frontend lint, one UI test, production SPA build and roadmap validation. The default Python suite passed ten tests and skipped two service-dependent tests.

A separate run using PostgreSQL 17.5 and a Temporal development server passed all twelve Python tests, including duplicate handling and workflow receipt readback. Migration upgrade, downgrade to base, reapplication and schema comparison passed on a disposable database.

Compose configuration parsed with a test password. The Docker daemon was unavailable. Image builds, container startup, platform compatibility on the target machines, browser smoke checks and GitHub-hosted workflows remain unverified. Start with M00c. This evidence covers development behavior only. There are no financial models, brokerage calls or real funds in this release.

## M00c Compose verification

Prior `Main CI & Release Gate` run `51680946939` (`https://github.com/maxnussbaum/MaxFolio/actions/runs/51680946939`) passed both `Compose Smoke (ubuntu-24.04)` (AMD64) and `Compose Smoke (ubuntu-24.04-arm)` (ARM64).

This change adds `scripts/verify_compose.py`, `tests/test_compose_verify.py`, `make verify-compose`, full-stack loopback-only port verification, and a Playwright/Chromium headless UI smoke check in `.github/workflows/main.yml`.

The local Docker daemon was unavailable in the development workspace during this update, so live multi-arch verification of the upgraded check runs in GitHub Actions `Main CI & Release Gate`.

## M01a Units and precision verification

Implemented pure deterministic fixed-point domain types (`FixedDecimal`, `CurrencyCode`, `RoundingMode`, `RoundingPolicy`, `Money`, `RoundedMoney`, `Quantity`, `RoundedQuantity`, `DomainError`) in `crates/domain/src/units.rs` backed by `rust_decimal` (`default-features = false, features = ["std"]`, `MAX_SCALE = 12`), bound through PyO3 in `native/src/lib.rs` and `native/maxfolio_native.pyi`, validated in Python via frozen strict Pydantic v2 DTOs in `backend/maxfolio/units.py`, and proven lossless in TypeScript via pure string helpers in `frontend/src/domain/units.ts` sharing `tests/fixtures/decimal_roundtrip.json`.

Verified locally:
- Rust: `cargo fmt --all --check && PYO3_PYTHON=/home/max/coding/MaxFolio/.venv/bin/python cargo clippy --workspace --all-targets --locked -- -D warnings && PYO3_PYTHON=/home/max/coding/MaxFolio/.venv/bin/python cargo test --workspace --locked` -> **20 passed** (including 4 `proptest` property suites covering decimal round-trip, commutativity/inverse, cross-currency rejection, and rounding residual conservation across all 5 modes).
- Native + Python: `make native-build && make lint-python typecheck-python test-python` -> `ruff` clean (23 files), `basedpyright` 0 errors, `pytest` **121 passed, 2 skipped** (including `hypothesis` round-trip tests and golden fixture verification).
- TypeScript: `pnpm --dir frontend lint && pnpm --dir frontend exec tsc --noEmit && pnpm --dir frontend test && pnpm --dir frontend build` -> `eslint` clean, `tsc` clean, Vitest **31 passed** (2 files, verifying exact string round-trip including values exceeding `Number.MAX_SAFE_INTEGER`), production build succeeded.

## M01b Version clocks and identities verification

Implemented deterministic UTC `Timestamp` (wrapping `chrono v0.4.46` with `default-features = false, features = ["std"]` so `clock`/`now()` APIs are excluded at compile time), injected `Clock`/`FixedClock`, tri-clock `ReplayClocks`, `BiTemporalStamp`, `VersionedRecord`, and Q517 `select_available` in `crates/domain/src/clock.rs`, plus typed internal IDs (`AccountId`, `SleeveId`, `StrategyId`, `EventId`, `ObservationId`, `SnapshotId`) and stable `BTreeSet`-backed `deduplicate_by_id` in `crates/domain/src/identity.rs`. Added wall-clock import and `chrono` `clock`-feature governance checks to `scripts/architecture.py` (with regression tests in `tests/test_architecture.py`), PyO3 bindings in `native/src/lib.rs` and `native/maxfolio_native.pyi`, frozen strict Pydantic v2 DTOs in `backend/maxfolio/clocks.py`, and pure TypeScript RFC 3339/ID parity helpers in `frontend/src/domain/clocks.ts` sharing `tests/fixtures/clocks_and_ids.json`.

Verified locally:
- Rust: `cargo fmt --all --check && PYO3_PYTHON=/home/max/coding/MaxFolio/.venv/bin/python cargo clippy --workspace --all-targets --locked -- -D warnings && PYO3_PYTHON=/home/max/coding/MaxFolio/.venv/bin/python cargo test --workspace --locked` -> **35 passed** (1 lib + 15 `clocks_and_ids_test` incl. `proptest` round-trip, Q490 dedup, and Q517 future perturbation + 19 `units_test`), 0 warnings.
- Native + Python: `make native-build && make lint-python typecheck-python test-python` -> `ruff` clean (26 files), `basedpyright` 0 errors, `pytest` **285 passed, 2 skipped** (including `tests/test_clocks.py` `hypothesis` future-perturbation test and `tests/test_architecture.py`).
- TypeScript: `pnpm --dir frontend lint && pnpm --dir frontend exec tsc --noEmit && pnpm --dir frontend test && pnpm --dir frontend build` -> `eslint` clean, `tsc` clean, Vitest **37 passed** (3 files), production build succeeded (`214ms`).

## M01c Immutable portfolio snapshots verification

Implemented immutable, fail-closed portfolio snapshots in `crates/domain/src/snapshot.rs` (`Weight`, `PositionSignPolicy`, `Position`, `AccountSnapshot`, `AllocationEntry`, `AllocationGroup`, `EvidenceRef`, `PortfolioSnapshot`, `SnapshotError`), minimal exact `FixedDecimal` helpers (`one`, `is_zero`, `is_negative`, `checked_cmp`) in `crates/domain/src/units.rs`, and `InstrumentId`/`AllocationNodeId` in `crates/domain/src/identity.rs`. Exposed frozen PyO3 wrappers in `native/src/lib.rs` and `native/maxfolio_native.pyi`, frozen strict Pydantic v2 DTOs in `backend/maxfolio/snapshot.py`, and pure `BigInt`-backed TypeScript parity validators in `frontend/src/domain/snapshot.ts` sharing `tests/fixtures/portfolio_snapshot.json`.

Also fixed `.github/workflows/main.yml` (`Integration & Migration Rollback` job) to install the pinned Rust toolchain (`1.90.0`) and run `make native-build` before `make test-integration` (matching `.github/workflows/pr.yml`).

Verified locally:
- Rust: `cargo fmt --all --check && PYO3_PYTHON=/home/max/coding/MaxFolio/.venv/bin/python cargo clippy --workspace --all-targets --locked -- -D warnings && PYO3_PYTHON=/home/max/coding/MaxFolio/.venv/bin/python cargo test --workspace --locked` -> **58 passed** (1 lib + 15 `clocks_and_ids_test` + 23 `snapshot_test` incl. 3 `proptest` suites + 19 `units_test`), 0 warnings.
- Native + Python: `make native-build && make lint-python typecheck-python test-python` -> `ruff` clean (28 files), `basedpyright` 0 errors, `pytest` **327 passed, 2 skipped** (including `tests/test_snapshot.py` `hypothesis` future-evidence test).
- TypeScript: `pnpm --dir frontend lint && pnpm --dir frontend exec tsc --noEmit && pnpm --dir frontend test && pnpm --dir frontend build` -> `eslint` clean, `tsc` clean, Vitest **43 passed** (4 files), production build succeeded (`249ms`).

## M02a Protect migration history verification

Implemented fail-closed Alembic migration history validation in `backend/maxfolio/migration_guard.py` (`MIGRATION_LOCK_ID = 589307`, `MigrationIntegrityError`, `parse_checksums`, `verify_checksums`, `verify_single_head`, `verify_migrations`, and `python -m maxfolio.migration_guard --root`). Checks SHA-256 digests against `migrations/checksums.sha256`, rejects missing/unlisted migration files and malformed/duplicate manifest entries, and rejects zero or multiple Alembic heads without requiring a live database connection. Wired `verify_migrations(Path(__file__).resolve().parent.parent)` into `migrations/env.py` before opening a database connection (reusing `MIGRATION_LOCK_ID` in `pg_advisory_xact_lock`) and added `python -m maxfolio.migration_guard` to `make db-check` (keeping `make governance-check` dependency-free for `ci-governance`).

Verified locally:
- Unit + lint + typecheck: `make lint-python typecheck-python test-python` -> `scripts/architecture.py` clean, `ruff check` clean, `ruff format --check` clean (30 files), `basedpyright` 0 errors, `pytest` **344 passed, 5 skipped** (17 new unit tests in `tests/test_migrations.py` covering real repo migrations, valid linear chain, altered checksum, missing file, unlisted file, malformed/duplicate manifest entries, branch and multi-root heads, zero heads, CLI exit code, and `migrations/env.py` fail-closed before DB access).
- Disposable PostgreSQL 17 (`postgres:17-bookworm`): `make db-migrate db-check` -> `alembic upgrade head`, `sha256sum -c` OK, `migration guard ok (head=0001)`, `alembic check` (`No new upgrade operations detected.`); `MAXFOLIO_INTEGRATION=1 pytest tests/test_migrations.py -v` -> **20 passed** (`test_concurrent_upgrades_succeed_cleanly`, `test_upgrade_blocks_on_advisory_lock`, `test_downgrade_and_reupgrade_roundtrip`).

## M02b Version observations and corrections verification

Implemented append-only Alembic migration `migrations/versions/0002_observations_and_corrections.py` (`revision = "0002"`, `down_revision = "0001"`, appended to `migrations/checksums.sha256` without modifying `0001_verification.py`) creating `data_manifests`, `observations` (with PostgreSQL `BEFORE UPDATE OR DELETE` immutability trigger `trg_observations_immutable`, `event_class` CHECK constraint, source uniqueness, and linear-chain partial unique index on `corrects_observation_id`), `observation_projections`, and `observation_snapshots`. Added matching strictly typed SQLAlchemy 2.0 ORM models to `backend/maxfolio/db.py` and the bitemporal service module `backend/maxfolio/observations.py` reusing `M01b` Rust/PyO3 primitives (`ObservationId`, `EventId`, `AccountId`, `SnapshotId`, `Timestamp`, `BiTemporalStampDTO`).

Verified locally:
- Unit + lint + typecheck: `make lint-python typecheck-python` -> `scripts/architecture.py` clean, `ruff check` clean, `ruff format --check` clean (33 files), `basedpyright` **0 errors, 0 warnings, 0 notes**.
- Disposable PostgreSQL 17 (`postgres:17-bookworm`) at `dc7ca78`: `make db-migrate db-check` -> `alembic upgrade head`, `sha256sum -c` OK (`0001` & `0002`), `migration guard ok (head=0002)`, `alembic check` (`No new upgrade operations detected.`); `MAXFOLIO_INTEGRATION=1 uv run pytest tests/test_observations.py tests/test_migrations.py -v` -> **35 passed** (8 unit + 4 PostgreSQL integration tests in `tests/test_observations.py`, 20 unit + 3 PostgreSQL integration tests in `tests/test_migrations.py`).
- Follow-up at `f355e98` (added `test_select_chain_heads_rejects_forked_chain` and `_constraint_name`): `uv run pytest tests/test_observations.py -v` -> **9 passed, 4 skipped** (DB integration covered by CI `Integration Tests`).

## M02c Commit outcomes and outbox atomically verification

Implemented append-only Alembic migration `migrations/versions/0003_outcomes_and_outbox.py` (`revision = "0003"`, `down_revision = "0002"`, appended to `migrations/checksums.sha256` without modifying `0001_verification.py` or `0002_observations_and_corrections.py`) creating environment-isolated persistence tables: `effect_fences` (composite PK `(environment, scope_key)`, positive `fencing_token` check), `effect_receipts` (`UNIQUE (environment, idempotency_key)`, `UNIQUE (receipt_id, environment)`, PostgreSQL `BEFORE UPDATE OR DELETE` trigger `trg_effect_receipts_immutable`), `effect_attempts` (composite FK `(receipt_id, environment)` -> `effect_receipts`, nullable `receipt_id` for pre-commit rejections, PostgreSQL `BEFORE UPDATE OR DELETE` trigger `trg_effect_attempts_immutable`), and `outbox_entries` (composite FK `(receipt_id, environment)` -> `effect_receipts`, `UNIQUE (environment, dedup_key)`, `dispatched_at` status invariant check). Added matching strictly typed SQLAlchemy 2.0 ORM models to `backend/maxfolio/db.py` and the atomic outcome/fencing/outbox service `backend/maxfolio/outcomes.py` using explicit RFC 3339 clocks via `maxfolio_native.Timestamp`, nested savepoints, `SELECT ... FOR UPDATE`, and structured `psycopg` `diag.constraint_name` inspection.

Verified locally:
- Unit + lint + typecheck + roadmap: `make roadmap && make roadmap-check lint-python typecheck-python test-python` -> `scripts/roadmap.py` clean, `scripts/architecture.py` clean, `ruff check` clean, `ruff format --check` clean, `basedpyright` **0 errors, 0 warnings, 0 notes**, unit tests passed (DB/Temporal/Compose integration tests skipped without env flags).
- Disposable PostgreSQL 17 (`postgres:17-bookworm`): `make db-migrate db-check` -> `alembic upgrade head`, `sha256sum -c` OK (`0001`, `0002`, `0003`), `migration guard ok (head=0003)`, `alembic check` (`No new upgrade operations detected.`); `MAXFOLIO_INTEGRATION=1 pytest tests/test_outcomes.py tests/test_migrations.py tests/test_observations.py -q` passed.
- Independent fresh-context PR review (`pr-review` skill): **APPROVE** (zero remaining `HIGH`/`MEDIUM` findings).

## M04a Recover execution ownership verification

Implemented linear Alembic migration `migrations/versions/0004_execution_leases.py` (`revision = "0004"`, `down_revision = "0003"`, appended to `migrations/checksums.sha256` without modifying `0001`–`0003`) creating `execution_leases`, `execution_reservations` (minimal columns: `resource_kind`, `resource_key`, `amount_str`, composite FK `(receipt_id, environment)` -> `effect_receipts`), and append-only `execution_lease_events` (with PostgreSQL `BEFORE UPDATE OR DELETE` trigger `trg_execution_lease_events_immutable`). Added matching SQLAlchemy ORM models to `backend/maxfolio/db.py`, exposed `record_rejection_audit` in `backend/maxfolio/outcomes.py`, implemented `backend/maxfolio/leases.py` (strict versioned Pydantic v2 DTOs, explicit injected clocks, M02c fencing sync, `submitted_unknown` blind-retry block, reservation preservation across recovery), and added deterministic `RecoverableExecutionWorkflow`, idempotent activities, and `pydantic_data_converter` wiring in `backend/maxfolio/workflow.py`, `backend/maxfolio/activities.py`, and `backend/maxfolio/runtime.py`.

Added formal verification & replay artifacts:
- Quint protocol specification: `formal/lease_recovery.qnt` (`Q668`, not executed locally because `quint` / `apalache` are not installed in this VM).
- Serialized known-good Temporal workflow history fixture: `tests/fixtures/recoverable_execution_history.json` (`Q673`), replayed in CI via `temporalio.worker.Replayer` in `tests/test_workflows.py` without requiring a running Temporal server.
- Seeded deterministic simulation tests (DST) and strict DTO validation tests in `tests/test_leases.py`; deterministic time-skipping tests in `tests/test_workflows.py`.

Verified locally:
- `make roadmap` and `make verify build` passed.
- PostgreSQL integration tests in `tests/test_leases.py` and `tests/test_migrations.py` are skipped locally when `MAXFOLIO_INTEGRATION` / disposable PostgreSQL is not configured (covered by CI `Integration Tests`).
- `quint` / `apalache` formal model checker is not installed in this VM, so `formal/lease_recovery.qnt` is committed for review and CI execution once tooling is installed.

## M04b Schedule work by policy verification

Implemented linear Alembic migration `migrations/versions/0005_scheduled_work_policy.py` (`revision = "0005"`, `down_revision = "0004"`, appended to `migrations/checksums.sha256` without modifying `0001`–`0004`) creating `schedule_policies`, `source_health_states`, `scheduled_runs` (unique `(environment, task_key, slot_key)`), and append-only `schedule_events` (with PostgreSQL `BEFORE UPDATE OR DELETE` trigger `trg_schedule_events_immutable`). Added matching strictly typed SQLAlchemy ORM models to `backend/maxfolio/db.py`, implemented `backend/maxfolio/scheduler.py` (strict versioned Pydantic v2 DTOs, explicit injected clocks, DAG acyclicity validation, interval/calendar slot generation, missed-run policies `backfill_all`/`coalesce_latest`/`reassess_fresh`/`skip`, stale-approval non-replay, unchanged-fingerprint skip, outage isolation with `stale_analytics`, freshness SLA per decision type, priority-aware rate limits, reserved critical capacity, read-only schedule preview, clock-drift guard, and persistent state transitions), and wired `ScheduledPolicyWorkflow` and idempotent activities into `backend/maxfolio/workflow.py`, `backend/maxfolio/activities.py`, and `backend/maxfolio/runtime.py`.

Added formal verification & replay artifacts:
- Quint protocol specification: `formal/scheduler_policy.qnt` (`Q668`, not executed locally because `quint` / `apalache` are not installed in this VM).
- Serialized known-good Temporal workflow history fixture: `tests/fixtures/scheduled_work_history.json` (`Q673`), replayed via `temporalio.worker.Replayer` in `tests/test_workflows.py` without requiring a running Temporal server.
- Pure unit tests, Hypothesis property-based tests, and PostgreSQL integration tests in `tests/test_scheduler.py`.

Verified locally:
- `make roadmap` and `make verify build` passed (exact outcomes recorded in PR verification notes).
- PostgreSQL integration tests in `tests/test_scheduler.py` and `tests/test_migrations.py` are skipped locally when `MAXFOLIO_INTEGRATION` / disposable PostgreSQL is not configured (covered by CI `Integration Tests`).


## M00d Enforce engineering gates verification

Hardened tiered verification gates across local hooks, PR checks (`pr.yml`), main/release checks (`main.yml`), and post-merge/weekly deep checks (`nightly.yml`):
- **Architecture & roadmap evidence guards:** Extended `scripts/architecture.py` to enforce `[lints] workspace = true` on every `crates/*/Cargo.toml` and reject `allow(unsafe_code)` / `allow(clippy::unwrap_used|expect_used|panic)` overrides outside comments/strings. Added regression tests for finished-feature evidence and dependency enforcement in `tests/test_roadmap.py`.
- **Blocking supply-chain audits (`Q673`):** Added `deny.toml`, `.github/actions/ci-audit/action.yml`, and `make audit` (`audit-rust`, `audit-python`, `audit-web`), wired as a blocking job on `pr.yml`, `main.yml`, and `nightly.yml`.
- **Declarative coverage gates (`Q504`, `Q505`):** Added `config/coverage_targets.toml` encoding `docs/TESTING.md` targets and calibrated enforced floors (`python` unit-only `60.0%` lines / `35.0%` branches; `rust` `75.0%` lines; `web` `85.0%` lines / `80.0%` branches), `scripts/check_coverage.py`, `@vitest/coverage-v8`, and wired blocking coverage enforcement into `ci-rust`, `ci-python`, and `ci-typescript`.
- **Blocking Quint formal checks (`Q668`):** Added `.github/actions/ci-formal/action.yml` and `make formal-check` running `quint typecheck` and bounded `quint run` across `formal/*.qnt` on `pr.yml` and `main.yml`.
- **Reusable browser smoke & failure artifacts (`Q527`–`Q529`, `Q532`, `Q534`):** Extracted Playwright Chromium smoke checks into `scripts/browser_smoke.py` invoked via `make browser-smoke`, uploading `browser-smoke-<runner>` (`failure.png`, `console.txt`) on failure.
- **Deep verification (`nightly.yml`):** Triggered on merges to `main`, weekly Sunday `04:00 UTC`, and `workflow_dispatch` for fresh CVE re-audits, conditional `make kani-check` (once `#[kani::proof]` harnesses exist), and bounded `make mutate-check`. **Verus (`Q669`)** remains deferred post-stabilization.

Measured locally:
- Python unit-only coverage (34 DB/Temporal integration tests skipped without services): `63.6%` lines / `37.2%` branches (`PASS` against `60.0%` / `35.0%` floors).
- Web coverage (`vitest run --coverage`): `90.7%` lines / `86.3%` branches (`PASS` against `85.0%` / `80.0%` floors).
- External tools not installed in this VM (`gitleaks`, `cargo-deny`, `cargo-audit`, `cargo-llvm-cov`, `pip-audit`, `quint`, `cargo-kani`, `cargo-mutants`) cleanly skip locally and fail hard in CI under `CI_REQUIRE_TOOLS=1`.
- First CI run of `cargo-deny 0.21.0` flagged pre-existing `RUSTSEC-2026-0543` (`chrono` marked unmaintained upstream; recommended alternatives: `jiff` or `time`). Narrowly ignored in `deny.toml` for follow-up migration outside `M00d` scope.


## M01d — Strategy Sleeves, Capabilities, Rule Packs, Strategy DSL & Decision Envelopes (`verified-local`)

- **Rust domain core (`crates/domain/`)**: Added `capability.rs` (10 execution modes, instrument classes, fail-closed `validate_capabilities`), `sleeve.rs` (`Owner -> Portfolio -> StrategySleeve -> StrategyInstance`, hidden 100% single-sleeve passive default, independent `CapitalBudget` vs. `RiskBudget`, 26 grouped parameters in `SleeveConfig`), `rule_pack.rs` (ADR 016 in-memory TOML/JSON parser, SHA-256 hash verification, non-overlapping effective date validation), `strategy_dsl.rs` (ADR 017 data-only TOML/JSON Strategy DSL compiler to typed deterministic IR/AST), and `decision.rs` (provider-agnostic `ProposedDecisionEnvelope` and explicit reproducible `DoNothing` decisions). Added `serde`, `serde_json`, `sha2`, and `toml` dependencies (`crates/domain/Cargo.toml`) while keeping `crates/domain` strictly I/O-free and wall-clock-free.
- **PyO3 bridge (`native/`)**: Added canonical JSON validation/build helpers and Python type stubs (`native/src/lib.rs`, `native/maxfolio_native.pyi`).
- **Backend & persistence (`backend/maxfolio/`, `migrations/`)**: Added frozen strict Pydantic v2 DTOs (`sleeves.py`), append-only Alembic migration `0006_sleeves_and_decisions.py` with matching SQLAlchemy ORM models and SHA-256 checksum, `sleeve_store.py`, and FastAPI routes in `api.py` (keeping `/api/v1/status` permanently `execution = "disabled"`).
- **Frontend & OpenAPI (`frontend/`)**: Added strict TypeScript validators (`src/domain/sleeve.ts`, `src/domain/sleeve.test.ts`), shared synthetic fixture (`tests/fixtures/sleeves_and_decisions.json`), and regenerated `openapi.json` / Orval client (`make api-generate && make api-check`).
- **Verification**:
  - `make verify build` — PASS (exit 0)
  - `cargo test -p maxfolio-domain` — 69 passed (including 12 tests + proptests in `sleeves_and_decisions_test.rs`)
  - `pnpm --dir frontend test` — 5 files, 46 tests passed
  - `python -m pytest -q` — 438 passed, 34 skipped (Docker/PostgreSQL integration tests skipped when local Postgres is not started)
  - `sha256sum -c migrations/checksums.sha256` — 0001–0006 OK
  - `make api-check` — PASS (deterministic OpenAPI/Orval regeneration)

## M00e — Maintain contributor-facing documentation (`verified-local`)

- **Guard tests (`tests/test_docs.py`):** Added TDD checks covering required `Q574`–`Q599` public-boundary/governance files, `PolyForm Noncommercial 1.0.0` license and `Copyright 2026 Max Nussbaum` notice invariants, `0.1.0` version parity across `Cargo.toml`/`pyproject.toml`/`frontend/package.json`, internal relative markdown links, documented `make <target>` references against `Makefile`, PR template issue-link/contributor-terms requirement, and stale-claim regression guards.
- **Doc refresh:** Updated `README.md`, `PROJECT_CONTEXT.md`, `docs/PROMPTS.md`, `CONTRIBUTING.md`, `SECURITY.md`, `docs/ARCHITECTURE.md`, and `docs/DATA_MODEL.md` (adding migrations `0011`–`0013` tables) to reflect current `0.1.0` repository state while keeping `execution: "disabled"` and loopback-only local scope explicit.
- **Generated references:** Updated `M00e` in `roadmap/features.toml` to `verified-local` with evidence paths and regenerated `ROADMAP.md`, `REQUIREMENTS.md`, and `FEATURES.md` via `make roadmap`.
- **Clean-export & local verification:**
  - `pytest tests/test_docs.py tests/test_guards.py tests/test_roadmap.py tests/test_architecture.py -v` — 57 passed.
  - `ruff check tests/test_docs.py && ruff format --check tests/test_docs.py` — PASS.
  - `make roadmap-check && make privacy-check` — PASS.
  - `python3 scripts/architecture.py && sha256sum -c migrations/checksums.sha256` — 0001–0013 OK.
  - Clean `git archive HEAD` export verified with `make doctor`, `make roadmap-check`, `python3 scripts/privacy.py --tree`, and `pytest tests/test_docs.py` (PASS).
  - Environmental skips in this VM: `gitleaks` (required locally for `make secrets-check` / `make public-release-check`; enforced by CI `ci-governance` with pinned `v8.28.0`), `.venv` / `basedpyright` (not pre-built in this VM; full `make verify build` and strict `basedpyright` run in PR CI), and live Docker Compose startup (`M00c` already verified in `main.yml`).

