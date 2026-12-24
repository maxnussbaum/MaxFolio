# Financial state

The only current application table is verification(id UUID primary key, created_at timestamptz default now()). A receipt records the successful database write. Its timestamp never changes on duplicate delivery. Temporal history is separate.

## Planned records and controls

| Aggregate | Keys and invariants |
|---|---|
| Instruments | Permanent ID, dated symbol mappings, original source, availability time, revision. One symbol can refer to different assets over time. |
| Events | Unique provider, account and external event identity with source fingerprint. Corrections link to prior records. |
| Ledger | Immutable journal, currency, decimal amount and entries. Balance per currency with explicit FX clearing. Quantities tracked separately. |
| Cash | Settled, unsettled, reserved, borrowed and pending. Capture release authority and each partial match. |
| Positions | Physical holdings reconcile to protected and virtual ownership. No synthetic taxable trades from virtual transfers. |
| Lots | Source identity, open date, basis, quantity, adjustment chain, term, pending selections and broker confirmation. No invented basis. |
| Orders | Immutable intent and attempt IDs, client UUID, provider ID, fills, reservation, approval hash and uncertainty state. |
| Research | Snapshot and strategy versions, code, dataset references, seed, solver, constraints, outputs and tolerances. |
| Calendar | Event, effective, publication, observation and processing times in UTC with relevant local trading dates. |

Write financial events, projection effects and outbox entries in one transaction. Reject duplicate effects with durable uniqueness. Rebuild projections independently. Retain original and corrected views. Keep authoritative inputs even if caches are evicted. No actual accounts may be imported until security controls exist.
