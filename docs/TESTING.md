# Verification

Follow README for pinned prerequisites. Run `make setup` then `make verify build`. Write a failing test first, implement the smallest behavior, refactor and rerun. For API changes run `make api-generate` and review both the schema and client diff. The drift check regenerates the contract. Use synthetic data throughout.

## Integration

Create an empty disposable PostgreSQL database and start a local Temporal development server with the default namespace. Export `MAXFOLIO_DATABASE_URL` using a SQLAlchemy `postgresql+psycopg` URL and `MAXFOLIO_TEMPORAL=127.0.0.1:7233` in both terminals. Run `make db-migrate db-check`. In one terminal run

```sh
PYTHONPATH=backend .venv/bin/python -m maxfolio.runtime worker
```

In the other run `make test-integration`. Stop the worker before testing rollback. On a throwaway database only, run `.venv/bin/alembic downgrade base` then `make db-migrate db-check`. Downgrading destroys receipts. Never rewrite an applied migration. Append a revision and update `migrations/checksums.sha256`.

## Future gates

Proposed line and branch percentages for handwritten logic follow. These are targets for future CI enforcement.

| Area | Lines | Branches |
|---|---:|---:|
| Arithmetic | 100 | 100 |
| Ledger, virtual accounting, execution and risk | 98 | 95 |
| Portfolio construction and optimization | 95 | 90 |
| Backend and provider adapters | 90 | 85 |
| Frontend business rules | 95 | 90 |
| UI components | 85 | 80 |

Exclude generated code from coverage and test its contract. Before any economic effect, require:

- **Crash recovery & idempotency:** interrupted submissions, duplicate fills, concurrent reservations and restart at external-effect boundaries.
- **Reproducibility & point-in-time isolation:** fixed-seed parallel replay, exact historical decision reproduction (including explicit **do-nothing** decisions) and future-data perturbation tests proving later observations cannot alter prior decisions.
- **Multi-strategy conservation & conflict tests (property-based + integration):** virtual cash/positions/lots sum strictly to physical brokerage balances across internal transfers, netted orders and partial fills with zero fabricated cash or synthetic taxable events; deterministic precedence across all 11 conflict scenarios; consolidated top-level Risk, Tax & Exposure reports reconcile identically to underlying sleeve, account, look-through and lot projections from one immutable snapshot.
- **Capability & environment isolation negative tests:** fail-closed rejection of unsupported instruments, unverified ETF wrappers, missing risk models or compliance violations; proof that research/simulation/shadow modes cannot mutate live state, cash reservations or execution permissions.
- **Roadmap & registry integrity (`tests/test_roadmap.py`):** contiguous Q numbering, acyclic dependency DAG, parent-epic coverage and unique GitHub issue mappings.

## Formal Verification & Robustness Methods

Treat the following protections as first-class design and review considerations (`Q667`–`Q674`). Apply the subset matching each slice rather than waiting for late-stage hardening:

| Method | Tooling | Primary Scope | Status |
|---|---|---|---|
| **Bounded model checking** | Kani (`cargo kani`) | Panic-freedom, overflow-freedom, accounting conservation, reservation math, fail-closed guards (`crates/accounting`, `crates/domain`, `crates/engine`, `crates/risk`) | Wired in `pr.yml` (8-shard full suite on Rust/verification changes) and `nightly.yml` (8-shard); first harnesses added in `M03a` (#25); verification & expansion tracked in **`M00h` (#121)** (`Q667`) |
| **Protocol / state-machine checking** | TLA+ / Quint | Atomic outbox commit/redelivery (`formal/outbox_commit.qnt`), ledger posting/reversal/rebuild (`formal/ledger_protocol.qnt`), lease recovery/fencing (`formal/lease_recovery.qnt`), scheduling (`formal/scheduler_policy.qnt`), 10-mode isolation, promotion & independent live gates, 11-scenario conflict protocol | **Blocking in PR & main CI** (`make formal-check` via `.github/actions/ci-formal`) (`M00d`, `Q668`) |
| **Unbounded deductive proofs** | Verus (`cargo verus verify`) | Post-stabilization escalation for 1–3 tiny, rarely-changed critical Rust modules (`M03a`, `M03c`, `M10a`, `M28a`); not upfront scope | Tracked in **`M00g` (#120)** (`Q669`) |
| **Mutation testing** | `cargo-mutants`, `mutmut` | Arithmetic, double-entry ledger, wash-sale boundaries, hard risk vetoes, capability/compliance gates | `cargo-mutants` wired in `pr.yml` (12-shard full workspace on Rust/verification changes, advisory) and `nightly.yml` (12-shard via `MUTANTS_SHARD`, `.cargo/mutants.toml`, advisory summary + `mutants-out-shard-*`); `mutmut` wired in `nightly.yml` with PostgreSQL 17 service container (11-job sharded 8-module matrix via `make mutate-python` / `scripts/run_mutmut.py`; `sleeves` blocking at 167/167, remaining 7 modules advisory pending survivor triage) (`M00f` #119, `Q670`) |
| **Differential oracle** | Naive pure-Python `decimal.Decimal` | Cross-check `native/` Rust accounting, projection replay, virtual allocation, and tax-lot selection for shared spec bugs and precision preservation | Active for `M03a` (`tests/test_ledger.py`); expands with `M03b`/`M03c`/`M14a` (`Q671`) |
| **Coverage-guided fuzzing** | `cargo-fuzz`, Hypothesis | Declarative rule packs, Strategy DSL compiler, broker payloads, historical account imports | `cargo-fuzz` targets `parse_rule_pack` & `compile_strategy_dsl` wired (`crates/domain/fuzz/`, `make fuzz-check`, blocking 2-target matrix in `nightly.yml`; awaits first nightly run) + Hypothesis FastAPI/direct boundary fuzzing active (`tests/test_api_fuzz.py`) (`M00f` #119, `Q672`) |
| **Seeded DST & replay** | Deterministic simulation runner + Temporal history replay | Fault-injected broker/workflow boundaries (partial fills, dropped acks, crashes, clock skew) and CI replay of serialized workflow histories | Active in `crates/simulation/src/dst.rs`, `crates/simulation/tests/dst_test.rs`, `tests/test_simulator.py`, `tests/test_workflows.py` & `tests/test_leases.py` (`M00d`, `M06b`, `Q673`) |
| **Supply-chain & unsafe-dep audits** | `cargo-deny`, `cargo-audit`, `pip-audit`, `pnpm audit` | Third-party dependencies alongside `gitleaks` (`unsafe_code = "forbid"` applies to first-party Rust only) | **Blocking in PR, main & nightly CI** (`make audit` via `.github/actions/ci-audit`) (`M00d`, `Q673`) |
| **Metamorphic tests** | `proptest` / Hypothesis | Scaling, permutation, conservation, and zero-weight-sleeve invariance for risk tails, attribution, and optimization | Target gate (`M00d`, `Q674`) |

## Verification tiers (`M00d`)

| Tier | Trigger | Make Targets / Checks | Enforcement |
|---|---|---|---|
| **Local hooks** | `pre-commit` / `pre-push` (`make hooks`) | `privacy-check`, `gitleaks`, `ruff`, `governance-check`, `lint-python`, `cargo fmt --all --check` | Blocking locally |
| **Fast inner loop** | Developer local run | `make verify-fast` (`roadmap-check lint typecheck test`) | Local |
| **PR Checks** (`pr.yml`) | Pull request to `main` | `governance`, `rust` + `coverage-rust`, `python` + `coverage-python`, `typescript` + `coverage-web`, `openapi`, `audit`, `formal-quint`, 8-shard `kani` (on Rust/verification changes), 8-shard `mutation` (on Rust/verification changes, advisory), `docker-build`, `integration` | **Blocking** (`mutation` results advisory) |
| **Main & Release** (`main.yml`) | Push/merge to `main`, `workflow_dispatch` | All PR checks + rollback drill (`run_rollback_drill=true`), multi-arch Compose `smoke` + `make browser-smoke` (uploads failure evidence artifact), `performance` wheel build | **Blocking** |
| **Deep Verification** (`nightly.yml`) | Merge to `main`, weekly Sunday `04:00 UTC`, `workflow_dispatch` | Fresh CVE `audit`, 8-shard `kani` (when harnesses exist), 12-shard `make mutate-check` via `MUTANTS_SHARD` (uploads `mutants-out-shard-*`), 2-target `make fuzz-check` (`crates/domain/fuzz/`, blocking, uploads `fuzz-artifacts-*` on failure), 11-job sharded 8-module `make mutate-python` (`scripts/run_mutmut.py`, `sleeves` blocking + 7 untriaged modules advisory, uploads `mutmut-out-*`) | Scheduled / post-merge |

Enforced coverage floors and long-term targets live declaratively in `config/coverage_targets.toml` and are checked by `scripts/check_coverage.py`. External/CI-only tools respect `CI_REQUIRE_TOOLS=1` (failing hard in CI when missing and printing a clear `SKIP` message locally). Run `make doctor` to inspect installed required and optional tools.


