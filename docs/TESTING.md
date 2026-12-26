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
| **Bounded model checking** | Kani (`cargo kani`) | Panic-freedom, overflow-freedom, accounting conservation, reservation math, fail-closed guards (`crates/accounting`, `crates/domain`, `crates/engine`, `crates/risk`) | Target gate (`M00d`, `Q667`) |
| **Protocol / state-machine checking** | TLA+ / Quint | Atomic outbox commit/redelivery, lease recovery/fencing, durable order graphs, 10-mode isolation, promotion & independent live gates, 11-scenario conflict protocol | Target gate (`M00d`, `Q668`) |
| **Unbounded deductive proofs** | Verus (`cargo verus verify`) | Optional post-stabilization escalation for 1–3 tiny, rarely-changed critical Rust modules (`M03a`, `M03c`, `M10a`, `M28a`); not upfront scope | Future optional (`Q669`) |
| **Mutation testing** | `cargo-mutants`, `mutmut` | Arithmetic, double-entry ledger, wash-sale boundaries, hard risk vetoes, capability/compliance gates | Target gate (`M00d`, `Q670`) |
| **Differential oracle** | Naive pure-Python `decimal.Decimal` | Cross-check `native/` Rust accounting, projection replay, virtual allocation, and tax-lot selection for shared spec bugs and precision preservation | Target gate (`M00d`, `Q671`) |
| **Coverage-guided fuzzing** | `cargo-fuzz`, Hypothesis | Declarative rule packs, Strategy DSL compiler, broker payloads, historical account imports | Target gate (`M00d`, `Q672`) |
| **Seeded DST & replay** | Deterministic simulation runner + Temporal history replay | Fault-injected broker/workflow boundaries (partial fills, dropped acks, crashes, clock skew) and CI replay of serialized workflow histories | Target gate (`M00d`, `M06b`, `Q673`) |
| **Supply-chain & unsafe-dep audits** | `cargo-deny`, `cargo-audit`, `pip-audit`, `pnpm audit` | Third-party dependencies alongside `gitleaks` (`unsafe_code = "forbid"` applies to first-party Rust only) | Target gate (`M00d`, `Q673`) |
| **Metamorphic tests** | `proptest` / Hypothesis | Scaling, permutation, conservation, and zero-weight-sleeve invariance for risk tails, attribution, and optimization | Target gate (`M00d`, `Q674`) |

