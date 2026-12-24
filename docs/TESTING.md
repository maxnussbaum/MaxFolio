# Verification

Follow README for pinned prerequisites. Run make setup then make verify build. Write a failing test first, implement the smallest behavior, refactor and rerun. For API changes run make api-generate and review both the schema and client diff. The drift check regenerates the contract. Use synthetic data throughout.

## Integration

Create an empty disposable PostgreSQL database and start a local Temporal development server with the default namespace. Export MAXFOLIO_DATABASE_URL using a SQLAlchemy postgresql+psycopg URL and MAXFOLIO_TEMPORAL=127.0.0.1:7233 in both terminals. Run make db-migrate db-check. In one terminal run

```sh
PYTHONPATH=backend .venv/bin/python -m maxfolio.runtime worker
```

In the other run make test-integration. Stop the worker before testing rollback. On a throwaway database only, run .venv/bin/alembic downgrade base then make db-migrate db-check. Downgrading destroys receipts. Never rewrite an applied migration. Append a revision and update migrations/checksums.sha256.

## Future gates

Proposed line and branch percentages for handwritten logic follow. These are targets for future CI enforcement.

| Area | Lines | Branches |
|---|---:|---:|
| Arithmetic |100|100|
| Ledger, execution and risk |98|95|
| Optimization |95|90|
| Backend and provider adapters |90|85|
| Frontend business rules |95|90|
| UI components |85|80|

Exclude generated code from coverage and test its contract. Include crash recovery, repeated messages, concurrent reservations, fixed-seed replay and future-data perturbation tests before any economic effect. A prior decision must stay identical when only later observations change.
