# Financial state

The `0.1.0` verification table is `verification(id UUID primary key, created_at timestamptz default now())`. A receipt records the successful database write. Its timestamp never changes on duplicate delivery. Temporal history is separate. M02b adds append-only bitemporal persistence tables: `data_manifests`, `observations`, `observation_projections`, and `observation_snapshots`.

## Planned records and controls

| Aggregate | Keys and invariants |
|---|---|
| Instruments | Permanent ID, dated symbol mappings, instrument class (ETF, equity, cash equivalent, fixed income, mutual fund, future options/futures), original source, availability time, revision. One symbol can refer to different assets over time. |
| Sleeves & Instances | Owner, portfolio, logical strategy sleeve (hidden 100% single-sleeve default), strategy definition/template/instance version, immutable config snapshot, separate capital allocation and risk budget, 26 independent sleeve parameters, execution mode. Decoupled from physical brokerage accounts. |
| Capabilities & Compliance | Declared strategy requirements (instruments, market data, execution features, risk models) validated fail-closed against broker capabilities, account permissions, user config, employer compliance rules and execution environment. |
| Rule Packs & Strategy DSL | Versioned, schema-validated declarative data definitions (TOML/JSON/YAML) for tax jurisdictions/brackets/rates, compliance policies, provider templates, stress shocks, planning presets (ADR 016) and Strategy DSL documents (ADR 017) compiling to a typed deterministic Rust IR/AST. Every document records schema version, effective date range, provenance source and content hash; strictly data-only (no executable code) and fail-closed on validation or date-overlap errors. |
| Lifecycle & Decisions | Immutable decision records (including explicit **do-nothing** decisions), experiment manifests, validation reports, approval history, deployment/promotion/demotion/rollback/suspension events and controlled capital ramp records. |
| Events | Unique provider, account and external event identity with source fingerprint. Corrections link to prior records without rewriting history. |
| Ledger | Immutable double-entry journal, currency, decimal amount and entries. Balance per currency with explicit FX clearing. Quantities tracked separately. |
| Cash | Settled, unsettled, reserved, borrowed and pending balances at physical and virtual sleeve levels. Capture release authority, shared reservations and each partial match. Virtual cash must sum to physical cash without creating spendable funds. |
| Positions & Virtual Ownership | Authoritative physical brokerage holdings reconcile exactly to protected and virtual sleeve ownership. Track sleeve capital transfers, dividends, distributions, interest, margin expense, transaction fees, corporate actions and partial netted fill allocation. Internal sleeve transfers are distinct from economic P&L, external flows and taxable events. |
| Lots | Source identity, open date, basis, quantity, adjustment chain, term, sleeve attribution, pending selections and broker confirmation. No invented basis or fictitious tax lots. |
| Orders & Conflicts | Immutable intent and attempt IDs, client UUID, provider ID, fills, netted parent/child links, deterministic conflict-resolution log, reservation, approval hash and uncertainty state. |
| Research & Attribution | Snapshot and strategy versions, code, dataset references, seed, solver, constraints, outputs, tolerances, 9-level attribution records (total portfolio, physical account, sleeve, strategy instance, model version, asset class, instrument, factor exposure, individual decision), and consolidated top-level Risk, Tax & Exposure report snapshots reconciling look-through holdings, market/tail risk, embedded tax/wash-sale/lock-in risk, liquidity/margin headroom and cross-domain conflicts to one immutable timestamp. |
| Calendar | Event, effective, publication, observation and processing times in UTC with relevant local trading dates. |

Write financial events, projection effects and outbox entries in one transaction. Reject duplicate effects with durable uniqueness. Rebuild physical and virtual projections independently from authoritative history. Retain original and corrected views. Keep authoritative inputs even if caches are evicted. No actual accounts or personal allocations may be imported until security controls (`M23a`) exist.
