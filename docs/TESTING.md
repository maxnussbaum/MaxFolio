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
