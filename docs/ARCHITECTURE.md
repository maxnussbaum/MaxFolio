# Boundaries and failure semantics

## Current implementation

React uses Orval hooks over two FastAPI GET routes. Status reports the application version and permanently disabled execution. The verification endpoint reads a PostgreSQL row. A local CLI starts a Temporal workflow using a caller-supplied UUID. Its only activity inserts the UUID with conflict suppression. Duplicate completed workflows reuse the prior result. PostgreSQL enforces uniqueness even after workflow history expires. There are no broker calls. The PyO3 extension exposes only the Rust release version.

## Target architecture

Python orchestrates scheduling, I/O, policy administration, research libraries and provider adapters. Rust owns deterministic financial decisions and replay. Batch opaque computations across PyO3 rather than calling Python per asset-day. No provider credentials, network, filesystem, system clock or external AI in financial crates. Inject clocks and immutable snapshots. Validate external solver proposals again inside Rust.

1. Normalize observed data with effective and availability times and retain licensed provenance.
2. Freeze portfolio, cash, exposures, lot, restriction and version snapshots.
3. Compare candidate strategies with identical inputs, random paths and time budgets.
4. Consolidate compatible intentions. Enforce hard constraints before optimizing cost or tax.
5. Store immutable plan, expected effects, alternatives, expiry and approvals.
6. Reserve resources atomically and commit an outbox entry. A fenced owner dispatches the request. Preserve identity on retries.
7. Reconcile broker evidence, ledger and virtual accounts. Halt affected operations on uncertainty.

A research worker can receive immutable partition references only. Use independent local and broker paper, shadow and live ledgers. Shadow has no execution port. Keep external side effects in activities and reference sensitive records by opaque IDs. Simulations run batched in Rust. The scheduler caps nested concurrency, checkpoints work and reserves capacity for operational recovery.
