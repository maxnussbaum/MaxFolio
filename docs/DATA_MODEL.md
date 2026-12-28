# Financial state

The `0.1.0` verification table is `verification(id UUID primary key, created_at timestamptz default now())`. A receipt records the successful database write. Its timestamp never changes on duplicate delivery. Temporal history is separate. M02b adds append-only bitemporal persistence tables: `data_manifests`, `observations`, `observation_projections`, and `observation_snapshots`. M02c adds environment-isolated outcome, fencing, retry audit, and outbox tables: `effect_fences`, append-only `effect_receipts` and `effect_attempts`, and `outbox_entries` (with composite `(receipt_id, environment)` foreign keys enforcing environment isolation at the database layer). M04a adds time-bounded execution ownership, reservation preservation, and append-only lease audit tables: `execution_leases`, `execution_reservations` (minimal generic `resource_kind`, `resource_key`, `amount_str`, composite `(receipt_id, environment)` FK when consumed), and append-only `execution_lease_events`. M04b adds policy-driven scheduling, source health, persistent run state-machine, and append-only scheduler audit tables: `schedule_policies`, `source_health_states`, `scheduled_runs` (with unique `(environment, task_key, slot_key)`), and append-only `schedule_events`.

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

## Migration 0006: Sleeves, Rule Packs, Strategy DSL & Decision Envelopes (`M01d`)

Migration `0006_sleeves_and_decisions.py` adds append-only immutable tables:

- `portfolio_configs` (`(portfolio_id, content_hash)` PK) — validated logical `Owner -> Portfolio -> Strategy Sleeve -> Strategy Instance` JSON configurations (hidden 100% single-sleeve default supported).
- `rule_packs` (`(pack_id, content_hash)` PK) — schema-validated ADR 016 data-only TOML/JSON rule packs with effective date range check (`effective_until IS NULL OR effective_until > effective_from`), provenance source, and synthetic-template flag.
- `strategy_dsl_documents` (`(strategy_id, content_hash)` PK) — compiled ADR 017 data-only Strategy DSL IR/AST documents (`toml` / `json`).
- `decision_envelopes` (`decision_id` PK) — immutable, SHA-256 hash-pinned, provider-agnostic decision envelopes (`do_nothing` and `proposed_rebalance`) constrained to the 10 execution modes. All four tables enforce append-only immutability via `BEFORE UPDATE OR DELETE` triggers (`prevent_m01d_mutation()`).

## 26 Independent Sleeve Configuration Parameters (`SleeveConfig`)

| # | Group | Field | Type / Constraint | Passive Default |
|---|---|---|---|---|
| 1 | `risk` | `max_volatility_bps` | `u32` | `2000` |
| 2 | `risk` | `max_drawdown_bps` | `u32 <= 10000` | `3500` |
| 3 | `risk` | `max_var_bps` | `u32` | `1500` |
| 4 | `exposure` | `max_gross_exposure_bps` | `u32 <= max_leverage_bps` | `10000` |
| 5 | `exposure` | `max_net_exposure_bps` | `u32 <= max_gross_exposure_bps` | `10000` |
| 6 | `concentration` | `max_single_instrument_bps` | `u32 <= 10000` | `10000` |
| 7 | `concentration` | `max_sector_bps` | `u32 <= 10000` | `10000` |
| 8 | `liquidity` | `min_adv_coverage_bps` | `u32` | `500` |
| 9 | `liquidity` | `max_illiquid_bps` | `u32 <= 10000` | `0` |
| 10 | `leverage_and_shorting` | `max_leverage_bps` | `u32` (`<= 10000` if `!allow_borrowing`) | `10000` |
| 11 | `leverage_and_shorting` | `allow_shorting` | `bool` | `false` |
| 12 | `leverage_and_shorting` | `allow_borrowing` | `bool` | `false` |
| 13 | `cash` | `min_cash_reserve_bps` | `u32 <= 10000` | `0` |
| 14 | `cash` | `cash_sweep_enabled` | `bool` | `false` |
| 15 | `schedule` | `signal_cadence` | `Cadence` | `monthly` |
| 16 | `schedule` | `execution_cadence` | `Cadence` | `monthly` |
| 17 | `schedule` | `rebalance_window_utc_hour` | `u8` (`0..=23`) | `15` |
| 18 | `drift` | `drift_threshold_bps` | `u32 <= 10000` | `500` |
| 19 | `drift` | `min_trade_notional_bps` | `u32` | `25` |
| 20 | `cost_and_tax` | `max_turnover_annual_bps` | `u32` | `2500` |
| 21 | `cost_and_tax` | `cost_model_id` | non-empty `String` | `"default_synth"` |
| 22 | `cost_and_tax` | `tax_awareness_mode` | `TaxAwarenessMode` | `tax_aware` |
| 23 | `benchmark` | `benchmark_id` | non-empty `String` | `"none"` |
| 24 | `governance` | `compute_budget_ms` | `u64 > 0` | `5000` |
| 25 | `governance` | `emergency_shutdown` | `bool` | `false` |
| 26 | `governance` | `approval_policy` | `ApprovalPolicy` | `manual_required` |

## Migration 0007: Double-Entry Accounting Ledger (`M03a`)

Migration `0007_accounting_ledger.py` adds environment-isolated double-entry accounting tables (`environment IN ('research', 'simulated', 'shadow', 'live')`):

- `ledger_accounts` (`(environment, ledger_account_id)` PK) — strictly single-currency chart-of-accounts entries with closed `account_type` (`asset`, `liability`, `equity`, `income`, `expense`, `clearing`).
- `journal_entries` (`(environment, entry_id)` PK; unique `(environment, idempotency_key)`; partial unique `(environment, reverses_entry_id) WHERE reverses_entry_id IS NOT NULL`) — append-only immutable hash-pinned journal entries enforcing idempotent posting and linked reversal chaining (double-reversal blocked; reversal-of-reversal allowed).
- `journal_lines` (`(environment, entry_id, line_index)` PK) — append-only strictly positive `debit`/`credit` monetary lines with fixed scale (`0..=12`).
- `journal_quantities` (`(environment, entry_id, movement_index)` PK) — append-only independent non-zero signed quantity deltas (`Q177`), negated on reversal.
- `cash_balances` (`(environment, ledger_account_id, currency)` PK) — rebuildable running-balance projection updated atomically inside the journal-posting transaction (`Q183`).

`journal_entries`, `journal_lines`, and `journal_quantities` enforce append-only immutability via `BEFORE UPDATE OR DELETE` triggers (`prevent_m03a_mutation()`). Position/lot projection rebuilds are added in `M03b` (`0008_position_lot_projections.py`) and virtual sleeve ownership allocation remains in `M03c`.

## Migration 0008: Position, Tax-Lot & Residual-Cash Projections (`M03b`)

Migration `0008_position_lot_projections.py` adds environment-isolated append-only event storage and rebuildable projection tables (`environment IN ('research', 'simulated', 'shadow', 'live')`):

- `position_events` (`(environment, event_id)` PK; unique `(environment, idempotency_key)`) — append-only immutable hash-pinned events (`buy_fill`, `sell_fill`, `split`, `distribution`, `transfer_out`, `transfer_in`, `set_lot_hold`) with optional composite FK `(environment, linked_journal_entry_id) -> journal_entries`. Protected by `BEFORE UPDATE OR DELETE` trigger (`prevent_m03b_mutation()`).
- `position_projections` (`(environment, ledger_account_id, instrument_id)` PK) — rebuildable position summaries including `has_unknown_basis`, `has_discrepancy_hold`, open/closed lot counts, and deterministic `replay_hash`.
- `tax_lots` (`(environment, lot_id)` PK) — rebuildable open and closed tax lots (`Q196` closed-lot preservation) with `hold_flag`, `transferred_from_lot_id`, and `adjustment_chain_json`.
- `residual_cash_balances` (`(environment, ledger_account_id, currency)` PK) — rebuildable residual cash tracking dividends, cash-in-lieu, net sale proceeds, fees, and rounding remainders (`Q188`).

Virtual sleeve ownership allocation is added in `M03c` (`0009_virtual_ownership.py`), and broker discrepancy reconciliation workflows remain in `M03d`.

## Migration 0009: Virtual Sleeve Ownership Allocation (`M03c`)

Migration `0009_virtual_ownership.py` adds environment-isolated append-only virtual ownership event storage and rebuildable sleeve projection tables (`environment IN ('research', 'simulated', 'shadow', 'live')`):

- `virtual_ownership_events` (`(environment, event_id)` PK; unique `(environment, idempotency_key)`) — append-only immutable hash-pinned events (`external_cash_flow`, `capital_transfer`, `position_transfer`, `netted_fill_allocation`, `fee_allocation`, `distribution_attribution`, `interest_margin_attribution`, `corporate_action_attribution`, `reserve_funds`, `release_reservation`) with optional composite FK `(environment, linked_journal_entry_id) -> journal_entries`. Protected by `BEFORE UPDATE OR DELETE` trigger (`prevent_m03c_mutation()`).
- `virtual_sleeve_cash` (`(environment, ledger_account_id, sleeve_id, currency)` PK) — rebuildable per-sleeve cash balance, reserved amount, approved borrowed deficit, residual distribution mode (`largest_remainder`, `last_sleeve`, `residual_bucket`), and deterministic `replay_hash`.
- `virtual_sleeve_positions` (`(environment, ledger_account_id, sleeve_id, instrument_id)` PK) — rebuildable per-sleeve share quantity and cost basis.
- `virtual_reservations` (`(environment, reservation_id)` PK) — rebuildable active/released shared physical cash reservations preventing over-reservation.
- `virtual_rounding_residuals` (`(environment, ledger_account_id, currency)` PK) — rebuildable rounding residual bucket used when `residual_mode = 'residual_bucket'`.

Internal capital/position transfers are explicitly tagged `is_internal_transfer = true`, `is_external_flow = false`, `is_economic_pnl = false`, `is_taxable_event = false`. Negative virtual cash fails closed unless an unexpired, currency-matched central `BorrowingApproval` covers the deficit (`Q48`, `Q619`). Unbounded Verus proofs (`Q669`) remain a post-stabilization follow-up.

## Migration 0010: External Reconciliation & Discrepancy Blocking (`M03d`)

Migration `0010_reconciliation.py` adds environment-isolated reconciliation, discrepancy, protected/unmanaged designation, plan invalidation, blocking gate, and freshness policy tables (`environment IN ('research', 'simulated', 'shadow', 'live')`):

- `reconciliation_runs` (`(environment, run_id)` PK; unique `(environment, idempotency_key)`) — immutable hash-pinned reconciliation run records (`incremental`, `daily`, `startup`, `pretrade`) with `completeness_flag` (`complete`, `partial`, `missing_gap`, `unverified`), `analytics_stale`, `blocks_all_execution`, and invariant failure counts.
- `reconciliation_discrepancies` (`(environment, discrepancy_id)` PK) — retained 4-tier severity (`info`, `warning`, `high`, `critical`) × impact scope (`position`, `cash`, `lot`, `sleeve`, `account`, `environment`) discrepancies. Blocking discrepancies only transition to `verified_resolved` when a subsequent reconciliation run verifies zero mismatch on that exact scope (`verified_run_id`).
- `reconciliation_events` (`(environment, event_id)` PK) — append-only audit trail protected by `prevent_m03d_mutation()`.
- `position_designations` (`(environment, designation_id)` PK) — append-only versioned `managed` / `protected` / `unmanaged` designations per `(account, instrument)` with optional `lot_id` and `protected_quantity_str`, protected by `prevent_m03d_mutation()`.
- `plan_invalidations` (`(environment, invalidation_id)` PK; FK `decision_id -> decision_envelopes.decision_id`) — append-only invalidation records emitted when unmatched external/manual trades overlap pending plans, protected by `prevent_m03d_mutation()`.
- `operation_blocks` (`(environment, scope_key)` PK) — rebuildable active blocking-gate table derived strictly from unresolved blocking discrepancies.
- `reconciliation_freshness_policies` (`(environment, decision_type)` PK) — per-decision-type max age policies (`order_execution`, `rebalance`, `risk_report`, `analytics`, `research`).

Temporal coordination runs through `ReconciliationRecoveryWorkflow`, which evaluates freshness, isolates unhealthy streaming sources into `outage` state (reusing `M04b` `source_health_states` and marking analytics stale), sleeps deterministic backoff, and escalates to `recovery_check`.

## Migration 0011: Degraded Service & Checkpoints (`M04c`)

Migration `0011_degraded_service.py` adds environment-isolated degraded-service tracking tables:

- `workflow_checkpoints` — durable workflow checkpoints supporting clean drain and resume across `SIGTERM`/`SIGINT` or memory pressure.
- `unresolved_failures` — retained classified failures surfaced via `/api/v1/health/failures`.
- `capability_health_states` — layered capability readiness states distinguishing optional degraded integrations from core readiness.
- `degradation_events` — append-only audit trail of degradation transitions and recovery events.

## Migration 0012: Execution-Mode Isolation & Experiment Cache (`M04d`)

Migration `0012_execution_mode_isolation.py` adds execution-mode isolation and caching tables:

- `strategy_execution_configs` — persisted per-strategy configurations across the 10 canonical execution modes.
- `execution_mode_audit_events` — append-only transition and admission audit trail.
- `experiment_cache_entries` — content-addressed experiment cache entries restricted to `research` and `simulated` environments via PostgreSQL `CHECK` constraints.

## Migration 0013: Health Reporting, Incidents & Emergency Stops (`M23c`)

Migration `0013_health_and_incidents.py` adds operational observability, incident management, and stop-latch tables:

- `emergency_stops` — persisted stop latches across `global`, `research`, `simulated`, `shadow`, and `live` scopes requiring explicit `RESUME <SCOPE>` confirmation and reason to clear.
- `emergency_stop_events` — append-only emergency-stop trigger/resume audit trail.
- `incidents` — operational incident records with resolution tracking.
- `alert_policies` — configurable alert threshold/routing policies for offline simulated sinks.
- `heartbeats` — liveness heartbeat records.
- `operational_events` — append-only operational event log.

## Migration 0014: Instrument Master & Tiered Calendars (`M07a`)

Migration `0014_instrument_master_and_calendars.py` adds the instrument master, market data provider registry, dated symbol mappings, versioned calendar bindings, hash-pinned calendar snapshots, and unified event calendar (`Q136`, `Q206`–`Q210`, `Q229`–`Q230`):

- `market_data_providers` (`provider_id` PK; FK `manifest_hash -> data_manifests`) — independent provider registry with `tier` (`free_baseline` / `costed_upgrade`), `priority`, `enrichment_stage` (`discovery` / `core_reference` / `enrichment` / `research_only`), licensing note, and optional `retention_limit_days`.
- `instruments` (`instrument_id` PK; FK `provenance_provider_id`, `manifest_hash`) — immutable, hash-pinned stable instrument identities carrying `instrument_class`, `currency`, `is_research_only` (`Q209`), and `primary_venue_mic`. Append-only.
- `instrument_symbol_mappings` (`mapping_id` PK; FK `instrument_id`, `source_provider_id`) — dated, bitemporal `(symbol, venue_mic, effective_from, effective_until, known_at, revision)` mappings supporting ticker reuse across distinct instruments with fail-closed overlap rejection in Rust (`crates/domain/src/instrument.rs`). Append-only.
- `instrument_calendar_bindings` (`binding_id` PK; FK `instrument_id`) — versioned bindings coupling every instrument to explicit `trading_calendar_id`, `settlement_calendar_id`, `bank_calendar_id`, `settlement_cycle_days` (`0..=10`), optional `default_settlement_cutoff_local` (`HH:MM`), and `timezone` (supporting historical transitions such as US `T+2` → `T+1` on `2024-05-28`). Append-only.
- `calendar_snapshots` (`snapshot_id` PK; unique `content_hash`) — immutable, SHA-256 hash-pinned normalized `CalendarLayer` payloads (including multi-session `SessionWindow` lists and `settlement_cutoff_utc`) backing the pure Rust tiered resolver (`ExceptionalOverride` > `DeclarativePack` > `PythonAdapter` > fail closed). Append-only.
- `market_event_calendar` (`event_id` PK; FK `source_provider_id`, optional `instrument_id`) — unified configurable event calendar covering macro releases, dividends, corporate actions, rebalance windows, trading halts, early closes, settlement holidays, and bank holidays. Append-only.

`instruments`, `instrument_symbol_mappings`, `instrument_calendar_bindings`, `calendar_snapshots`, and `market_event_calendar` enforce append-only immutability via `BEFORE UPDATE OR DELETE` triggers (`prevent_m07a_mutation()`). Static historical calendar packs live under `config/calendars/` (TOML/JSON).

## Migration 0015: Versioned Price Histories (`M07b`)

Migration `0015_price_histories.py` adds versioned price datasets, raw OHLCV bars, corporate actions, cumulative adjustment factors, historical proxy links, conflicting observation preservation, reversible overrides, schema quarantine, checkpointed ingestion runs, and provider retention/export policies (`Q180`–`Q181`, `Q211`–`Q217`, `Q231`–`Q238`):

- `price_retention_policies` (`policy_id` PK; FK `provider_id -> market_data_providers`) — explicit `retention_limit_days`, `export_allowed`, and `redistribution_allowed` enforced fail-closed on read/export APIs. Append-only.
- `price_datasets` (`dataset_id` PK; unique `content_hash`) — immutable SHA-256 hash-pinned datasets with `schema_version`, `granularity` (`daily` default; intraday requires non-empty `intraday_justification`), `is_synthetic`, and `partition_key`. Append-only.
- `price_bars` (`bar_id` PK; unique `(dataset_id, instrument_id, granularity, session_date, venue_mic)`) — raw OHLCV decimal strings with `bar_timestamp_utc`, `effective_at`, `known_at`, `published_at`, `is_synthetic`, and `partition_year`. Append-only.
- `price_corporate_actions` (`action_id` PK; unique `content_hash`) & `price_adjustment_factors` (`factor_id` PK; unique `(instrument_id, adjustment_version, session_date)`) — immutable split, reverse-split, and cash-dividend records plus versioned cumulative adjustment factors. Append-only.
- `price_proxy_links` (`proxy_link_id` PK) — dated historical proxy links validated fail-closed for non-overlap and cycle freedom in Rust (`crates/domain/src/price_history.rs`). Append-only.
- `price_conflicts` (`conflict_id` PK) — preserves differing raw observations across providers/revisions with field-level `diff_json` and `resolution_status`.
- `price_overrides` (`override_id` PK) — append-only reversible overrides (`reverses_override_id`) requiring non-empty `reason` and `author`.
- `price_quarantine_records` (`quarantine_id` PK) — incompatible schema payloads quarantined without aborting valid bars. Append-only.
- `price_ingestion_runs` & `price_ingestion_checkpoints` (`(run_id, instrument_id, chunk_key)` PK) — idempotent resumable chunked backfills wrapped by Temporal `PriceBackfillWorkflow`.

Hive-partitioned Parquet cache/export (`pyarrow`) and read-only DuckDB analytical queries (`backend/maxfolio/price_store.py`) complement PostgreSQL (`ADR 003`). Synthetic fixture packs live under `config/prices/`.

## Migration 0016: Holdings Look-Through & Macro Vintages (`M07c`)

Migration `0016_holdings_and_macro_vintages.py` adds append-only dated fund holdings disclosures, look-through entries, configurable economic/yield-curve/spread/financing series definitions, and bitemporal macro observations (`Q218`–`Q219`, `Q226`–`Q228`, `Q240`):

- `holdings_snapshots` (`snapshot_id` PK; unique `content_hash`) — dated bitemporal fund disclosure headers recording exact `disclosed_weight_str`, explicit `unknown_weight_str` (never silently renormalized), `effective_at`, `published_at`, `known_at`, and `is_synthetic`. Append-only.
- `holdings_entries` (`entry_id` PK; unique `(snapshot_id, child_instrument_id)`) — per-child decimal weights and optional classification tags (`asset_class`, `sector`, `region`). Supports both registered instruments and uncatalogued leaf constituents. Append-only.
- `macro_series_definitions` (`series_id` PK; unique `content_hash`) — unified configurable definitions across `economic_indicator`, `yield_curve_point` (requires `tenor_months > 0`), `credit_spread`, and `financing_rate`. Append-only.
- `macro_observations` (`observation_id` PK; unique `content_hash`) — append-only bitemporal observations with `revision_number >= 1`, `release_kind` (`first_release` / `revised`), `effective_at`, `published_at`, `known_at`, and `partition_year`. Append-only.

All four tables enforce append-only immutability via `BEFORE UPDATE OR DELETE` triggers (`prevent_m07c_mutation()`). Pure Rust recursive look-through (cycle detection with full path diagnostics, diamond DAG accumulation, explicit `unknown_exposure` residual, and max-depth guard) and bitemporal macro vintage resolution (`first_release`, `latest_as_of`, `full_history`) live in `crates/domain/src/holdings_macro.rs` exposed via PyO3 (`native/src/lib.rs`). Hive-partitioned Parquet export and read-only DuckDB analytical queries live in `backend/maxfolio/holdings_macro_store.py`. Synthetic fixture packs live under `config/holdings/` and `config/macro/`.

