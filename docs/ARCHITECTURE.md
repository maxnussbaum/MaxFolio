# Boundaries and failure semantics

## Current implementation (0.1.0)

React uses Orval hooks generated from the OpenAPI schema over FastAPI routes spanning status (`execution: "disabled"`), verification checks, sleeves/capabilities, accounting/ledger/projections/virtual ownership/reconciliation, degraded-service health, execution-mode isolation, and operations/incidents/emergency stops (`M23c`, with an active `Operations` panel and 11 disabled planned sections). PostgreSQL persists migrations `0001`–`0013`, enforcing append-only audit trails, environment isolation, and uniqueness even after workflow history expires. Temporal coordinates durable workflows and local history replay. The PyO3 native extension exposes JSON boundaries into Rust crates (`domain`, `accounting`, etc.) alongside the release version. There are no live brokerage calls or real financial records.

## Target architecture

Python orchestrates scheduling, I/O, policy administration, research libraries and provider adapters. Rust owns deterministic financial decisions, risk, accounting and replay. Batch opaque computations across PyO3 rather than calling Python per asset-day. No provider credentials, network, filesystem, system clock or external AI in financial crates. Inject clocks and immutable snapshots. Validate external solver proposals again inside Rust. Avoid unnecessary microservices or speculative derivatives infrastructure until a feature requires it.

Extensible domain rules and catalogs—including tax jurisdictions/brackets/rates, compliance/preclearance policies, strategy templates, provider capability manifests, stress scenarios and planning presets—are loaded as **declarative, versioned, schema-validated data packs** (TOML preferred; JSON/YAML where appropriate, ADR 016). Strategies themselves are authored in a **declarative, data-only Strategy DSL** (TOML/JSON/YAML, ADR 017) composing universe selectors, capability declarations, reviewed Rust signal/weighting operators, sleeve budgets and rebalance triggers; DSL files compile into a typed deterministic IR/AST executed inside Rust with fail-closed validation and pinned content hashes, serving as the single interchange format for UI form generation, parameter sweeps, replay manifests, isolated AI hypotheses and private external strategy repos. Rule packs and Strategy DSL files are strictly data-only (never embedded code), carry effective date ranges, provenance and content hashes, and fail closed on unknown fields or schema conflicts. Keep private personal rule packs and strategies outside this repository.

### Logical portfolio hierarchy

Model logical strategy sleeves independently of physical brokerage accounts:

- **Owner** → **Portfolio** → **Strategy Sleeve** → **Strategy Instance** (model configuration, signals, target exposures, proposed orders, attributed positions and performance).
- Multiple sleeves may share one physical brokerage account, and a strategy may span multiple accounts.
- Default configuration is a single hidden sleeve with 100% of investable capital so simple passive portfolios require no sleeve setup.
- Capital allocation and risk budget are distinct controls; a small capital allocation never grants unbounded risk or borrowing capacity.

### Centralized 17-stage decision pipeline

All strategy instances emit provider-agnostic proposed decisions (including explicit, auditable **do-nothing** decisions) through a common interface. Strategies never submit brokerage orders directly.

1. Market and portfolio state snapshot (effective + availability timestamps)
2. Strategy evaluation (capability-checked against environment and account)
3. Signal generation
4. Target exposure generation
5. Sleeve-level portfolio construction
6. Sleeve-level risk validation
7. Cross-strategy aggregation
8. Portfolio-level optimization (including optional inter-strategy capital allocation)
9. Cross-strategy conflict resolution (deterministic precedence)
10. Order netting (preserving virtual attribution without synthetic taxable trades)
11. Tax-aware lot selection (cross-account/cross-strategy wash-sale aware)
12. Global compliance validation (employer rules, preclearance, instrument permissions)
13. Global risk and margin validation (centralized portfolio risk engine retains ultimate veto)
14. Execution approval (immutable plan hash, expiry, scope-level emergency stops)
15. Broker-specific execution (atomic reservation + outbox + fenced worker dispatch)
16. Fill reconciliation (broker evidence, ledger, virtual sleeve attribution, partial-fill handling)
17. Performance and risk attribution (9-level hierarchy from total portfolio to individual decision) and consolidated top-level portfolio reporting (unifying look-through exposures, market/tail risk, embedded tax/wash-sale/lock-in risk, liquidity/margin headroom and cross-domain conflicts from one immutable point-in-time snapshot across all sleeves and authorized read-only accounts)

### Execution environments and compute isolation

Strategies operate concurrently in 10 independent execution modes: `disabled`, `backtest`, `replay`, `research`, `local_simulation`, `broker_paper`, `live_shadow`, `recommendation_only`, `approval_live`, and `automated_live`.

- Research, backtest, replay and simulation receive immutable partition references only and have zero access to live credentials, live cash reservations or live execution ports. Shadow has no execution port.
- Promotion into live trading or capital expansion requires explicit operator authorization, capability validation and documented evidence.
- Keep external side effects in idempotent activities and reference sensitive records by opaque IDs. Simulations run batched in Rust on modest self-hosted hardware with configurable concurrency, CPU/memory budgets, checkpointing, incremental caching and strict live-workload isolation so research never starves operational recovery.
- Canonical 10-mode isolation policy, capability-scoped execution port guards, live-promotion authorization gates, and the non-HFT intraday interval floor (`MIN_INTRADAY_INTERVAL_SECONDS = 60`, Q603) live in `crates/domain/src/execution_mode.rs` and are exposed to Python via PyO3 JSON boundaries.
- Temporal execution is partitioned into 4 environment-aligned task queues (`maxfolio-live-v1`, `maxfolio-shadow-v1`, `maxfolio-simulated-v1`, `maxfolio-research-v1`) alongside `maxfolio-system-v1`, each backed by its own `ThreadPoolExecutor` and concurrency/memory budget (`DEFAULT_WORKER_POOL_BUDGETS`). Content-addressed experiment caching (`experiment_cache_entries`) is strictly restricted to `research` and `simulated` environments via PostgreSQL CHECK constraints.
- Non-interference, promotion-gate, and live-capacity invariants across all 10 modes are modeled in `formal/execution_mode_isolation.qnt` (Q668).
