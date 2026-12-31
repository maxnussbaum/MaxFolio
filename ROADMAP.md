# Maxfolio · Delivery plan

0.1.0 · Local development only. Each row is a testable slice. Verified-local covers the listed evidence only. Planned rows include acceptance work for partially scaffolded components.

P0 protects correctness, domain foundations and security readiness. P1 delivers the single-sleeve passive paper loop. P2 expands into multi-strategy accounting, lifecycle, attribution, tax, risk, replay, simulation and live gating. P3 adds planning, dynamic inter-strategy allocation and systematic strategy families. P4 covers research-only volatility derivatives and exploratory extensions. S, M and L are relative effort.

## Delivery order

Start with M01a and M02a in parallel with shell and deployment work, followed by M01d and M04d so the single-sleeve passive baseline builds directly on the multi-strategy sleeve, capability and execution-mode contracts without a rewrite. The paper milestone requires M12a and M13b. M22a has a security prerequisite (M23a). Live remains disabled until M24a and separate owner approval. A complete GUI spans all feature milestones.

## Parent epics

| Epic | Initiative | Priority | Issue | Features |
|---|---|---|---|---|
| E01 | Multi-strategy portfolio domain architecture | P0 | #89 | M01a, M01b, M01c, M01d |
| E02 | Virtual portfolio and sleeve accounting | P0 | #90 | M02a, M02b, M02c, M03a, M03b, M03c, M03d |
| E03 | Centralized portfolio construction and order aggregation | P1 | #91 | M06a, M06b, M09b, M10a, M10b, M11a, M11b, M27b |
| E04 | Hierarchical risk budgeting and enforcement | P2 | #92 | M16a, M17a, M21a, M29b |
| E05 | Strategy lifecycle and environment isolation | P0 | #93 | M04a, M04b, M04c, M04d, M12a, M20a, M22a, M23a, M23b, M23c, M24a, M27a |
| E06 | Passive reference portfolio and benchmark | P1 | #94 | M09a, M13a, M13b, M25a, M25b |
| E07 | Multi-strategy backtesting and research | P2 | #95 | M07a, M07b, M07c, M18a, M18b, M19a, M19b, M26b |
| E08 | Strategy-level performance and risk attribution | P2 | #96 | M13a, M29a, M29b |
| E09 | Dynamic capital allocation between strategies | P3 | #97 | M31a |
| E10 | Advanced systematic strategy library | P3 | #98 | M32a, M32b |
| E11 | Volatility modeling and arbitrage research | P4 | #99 | M33a |
| E12 | Instrument capabilities and compliance restrictions | P1 | #100 | M08a, M08b, M08c, M26c, M28a |
| E13 | Multi-strategy frontend and visualization | P2 | #101 | M05a, M05b, M05c, M13b, M30a |
| E14 | Resource-aware parallel research execution | P2 | #102 | M04b, M04d, M19a, M26a |
| E15 | Cross-strategy tax and transaction optimization | P2 | #103 | M14a, M14b, M14c, M15a, M15b, M27b, M29b |

### M00a · Rebuild the local contract

Foundation · P0 · S · **verified-local** · Issue #14

Regenerate Orval from the API twice with identical bytes. Reject schema drift and compile the SPA.

Requires no predecessor. Decisions 469-500 525-526 546-549 574-578 580-599.

Evidence frontend/src/Shell.test.tsx · scripts/openapi.py · frontend/src/generated/api.ts

### M00b · Prove nonfinancial connectivity

Foundation · P0 · S · **verified-local** · Issue #15

Build the native version binding and persist one check per UUID across repeated workflow requests.

Requires no predecessor. Decisions 550-554 360-365 369.

Evidence native/src/lib.rs · tests/test_system.py

### M00c · Verify clean Compose startup

Foundation · P0 · M · **complete** · Issue #16

On each architecture start with empty volumes, repeat one receipt after restart, check the UI and assert only loopback is exposed.

Requires no predecessor. Decisions 364-368 400 546 13 14 15 284.

Evidence scripts/verify_compose.py · tests/test_compose_verify.py · .github/workflows/main.yml · docs/VALIDATION.md

### M01a · Enforce units and precision

Domain · P0 · M · **complete** · Issue #19 · Epics E01

Reject cross-currency addition and invalid scales. Round at explicit boundaries and prove decimal string round trips through Python and TS.

Requires M00a. Decisions 21 39 187-188 475-476 491.

Evidence crates/domain/src/units.rs · crates/domain/tests/units_test.rs · native/src/lib.rs · backend/maxfolio/units.py · tests/test_units.py · frontend/src/domain/units.ts · frontend/src/domain/units.test.ts · tests/fixtures/decimal_roundtrip.json · docs/VALIDATION.md

### M01b · Version clocks and identities

Domain · P0 · S · **complete** · Issue #20 · Epics E01

Replay with injected event, availability and processing clocks. Reject ambiguous times and disallow wall-clock imports inside the core.

Requires M01a. Decisions 181 489-490 517.

Evidence crates/domain/src/clock.rs · crates/domain/src/identity.rs · crates/domain/tests/clocks_and_ids_test.rs · scripts/architecture.py · tests/test_architecture.py · native/src/lib.rs · backend/maxfolio/clocks.py · tests/test_clocks.py · frontend/src/domain/clocks.ts · frontend/src/domain/clocks.test.ts · tests/fixtures/clocks_and_ids.json · docs/VALIDATION.md

### M01c · Model immutable portfolio snapshots

Domain · P0 · M · **complete** · Issue #21 · Epics E01

Validate weights and quantity signs. Reject a snapshot with inconsistent currencies or future evidence before evaluation.

Requires M01a. Decisions 22 34 47 75 184.

Evidence crates/domain/src/snapshot.rs · crates/domain/src/units.rs · crates/domain/src/identity.rs · crates/domain/tests/snapshot_test.rs · native/src/lib.rs · native/maxfolio_native.pyi · backend/maxfolio/snapshot.py · tests/test_snapshot.py · frontend/src/domain/snapshot.ts · frontend/src/domain/snapshot.test.ts · tests/fixtures/portfolio_snapshot.json · docs/VALIDATION.md

### M02a · Protect migration history

Persistence · P0 · S · **complete** · Issue #22 · Epics E02

Reject altered checksums and multiple migration heads. Exercise two concurrent upgrades on disposable PostgreSQL.

Requires M00a. Decisions 179 204 481 519.

Evidence backend/maxfolio/migration_guard.py · migrations/env.py · Makefile · tests/test_migrations.py · docs/VALIDATION.md

### M02b · Version observations and corrections

Persistence · P0 · M · **complete** · Issue #23 · Epics E02

A correction recorded in March changes the corrected January view while preserving the original January view.

Requires M02a, M01b. Decisions 181-186 192 205.

Evidence migrations/versions/0002_observations_and_corrections.py · migrations/checksums.sha256 · backend/maxfolio/db.py · backend/maxfolio/observations.py · tests/test_observations.py · tests/test_migrations.py · docs/VALIDATION.md

### M02c · Commit outcomes and outbox atomically

Persistence · P0 · M · **verified-local** · Issue #24 · Epics E02

Crash before and after commit. Redelivery yields one logical effect, a stable receipt and an auditable retry.

Requires M02b. Decisions 158 161 482 668.

Evidence migrations/versions/0003_outcomes_and_outbox.py · backend/maxfolio/db.py · backend/maxfolio/outcomes.py · tests/test_outcomes.py · tests/test_migrations.py · docs/VALIDATION.md

### M03a · Post balanced journal entries

Accounting · P0 · L · **verified-local** · Issue #25 · Epics E02

A repeated deposit changes cash once. Reject unbalanced journals and reverse errors with linked entries.

Requires M02b, M01c. Decisions 17 176-178 182-183 199 667 669-671.

Evidence crates/domain/src/identity.rs · crates/domain/src/units.rs · crates/accounting/src/types.rs · crates/accounting/src/journal.rs · crates/accounting/src/fx.rs · crates/accounting/src/kani_proofs.rs · crates/accounting/tests/ledger_test.rs · native/src/lib.rs · native/maxfolio_native.pyi · migrations/versions/0007_accounting_ledger.py · backend/maxfolio/db.py · backend/maxfolio/ledger.py · backend/maxfolio/api.py · tests/test_ledger.py · docs/DATA_MODEL.md

### M03b · Rebuild position and lot projections

Accounting · P0 · L · **verified-local** · Issue #26 · Epics E02

Partial fills, splits, distributions and transfers replay to identical holdings, basis and residual cash.

Requires M03a. Decisions 82-85 187-188 193-196 200 667 671.

Evidence crates/accounting/src/projections.rs · crates/accounting/src/kani_proofs.rs · crates/accounting/tests/projections_test.rs · native/src/lib.rs · migrations/versions/0008_position_lot_projections.py · backend/maxfolio/projections.py · backend/maxfolio/api.py · tests/test_projections.py · tests/test_migrations.py · docs/DATA_MODEL.md

### M03c · Allocate virtual ownership

Accounting · P0 · M · **verified-local** · Issue #27 · Epics E02

Virtual cash and shares sum to physical balances after internal netting. No synthetic taxable trade appears.

Requires M03b. Decisions 7 48 126-127 191 617-620 623 667 669 671.

Evidence crates/accounting/src/virtual_ownership.rs · crates/accounting/src/kernels.rs · crates/accounting/src/kani_proofs.rs · crates/accounting/tests/virtual_ownership_test.rs · crates/accounting/tests/kernels_test.rs · native/src/lib.rs · migrations/versions/0009_virtual_ownership.py · backend/maxfolio/virtual_ownership.py · tests/test_virtual_ownership.py · docs/DATA_MODEL.md

### M03d · Reconcile externally initiated changes

Accounting · P0 · M · **verified-local** · Issue #28 · Epics E02

Retain discrepancies and their severity, block affected operations and resume after verified correction.

Requires M03b. Decisions 119-125 197-199.

Evidence crates/accounting/src/reconciliation.rs · crates/accounting/src/kernels.rs · crates/accounting/src/kani_proofs.rs · crates/accounting/tests/reconciliation_test.rs · native/src/lib.rs · native/maxfolio_native.pyi · migrations/versions/0010_reconciliation.py · backend/maxfolio/reconciliation.py · backend/maxfolio/api.py · backend/maxfolio/workflow.py · backend/maxfolio/activities.py · backend/maxfolio/runtime.py · tests/test_reconciliation.py · tests/test_migrations.py · docs/DATA_MODEL.md

### M04a · Recover execution ownership

Workflows · P0 · M · **verified-local** · Issue #29 · Epics E05

Expire a lease during a retry, reject stale writes, preserve reservations and replay a prior workflow history.

Requires M02c. Decisions 12 16 158-161 369-377 522 668 673.

Evidence migrations/versions/0004_execution_leases.py · backend/maxfolio/leases.py · backend/maxfolio/workflow.py · backend/maxfolio/activities.py · backend/maxfolio/runtime.py · formal/lease_recovery.qnt · tests/fixtures/recoverable_execution_history.json · tests/test_leases.py · tests/test_workflows.py · docs/VALIDATION.md

### M04b · Schedule work by policy

Workflows · P0 · M · **verified-local** · Issue #30 · Epics E05, E14

Backfill data after downtime, coalesce redundant research and reassess missed orders without replaying stale approvals.

Requires M04a. Decisions 120-123 370-377 385.

Evidence migrations/versions/0005_scheduled_work_policy.py · migrations/checksums.sha256 · backend/maxfolio/db.py · backend/maxfolio/scheduler.py · backend/maxfolio/activities.py · backend/maxfolio/workflow.py · backend/maxfolio/runtime.py · formal/scheduler_policy.qnt · tests/fixtures/scheduled_work_history.json · tests/test_scheduler.py · tests/test_workflows.py · tests/test_migrations.py · docs/VALIDATION.md

### M04c · Handle degraded service

Workflows · P0 · M · **verified-local** · Issue #31 · Epics E05

Inject outage and resource pressure. Stop side effects on storage loss, checkpoint jobs and expose health per capability.

Requires M04a. Decisions 378-385 439.

Evidence backend/maxfolio/degradation.py · backend/maxfolio/workflow.py · backend/maxfolio/activities.py · backend/maxfolio/runtime.py · backend/maxfolio/api.py · migrations/versions/0011_degraded_service.py · tests/test_degradation.py · tests/test_workflows.py

### M05a · Build shared component primitives

Interface · P1 · M · **verified-local** · Issue #32 · Epics E13

Exercise keyboard navigation, themes, privacy masking and responsive table layouts with synthetic fixtures.

Requires M00a. Decisions 316-326 346-357 527-529.

Evidence frontend/src/styles/tokens.css · frontend/src/styles/tokens.test.ts · frontend/src/domain/preferences.ts · frontend/src/domain/format.ts · frontend/src/domain/search.ts · frontend/src/components/ui/data-table.tsx · frontend/src/components/CommandPalette.tsx · frontend/src/OverviewPanel.tsx · frontend/src/Shell.tsx · frontend/src/a11y.test.tsx · scripts/browser_smoke.py · scripts/visual_regression.py · tests/visual/baselines/overview-light-desktop.png · tests/visual/baselines/overview-dark-desktop.png · tests/visual/baselines/overview-contrast-desktop.png · tests/visual/baselines/overview-light-mobile.png

### M05b · Build configuration and explanation controls

Interface · P1 · M · **verified-local** · Issue #33 · Epics E13

Generate forms from typed schemas. Show validation, defaults, technical formulas and revision diffs.

Requires M05a. Decisions 257 313-314 332-337.

Evidence backend/maxfolio/config_catalog.py · tests/test_config_catalog.py · frontend/src/domain/configSchema.ts · frontend/src/domain/configSchema.test.ts · frontend/src/domain/configDiff.ts · frontend/src/domain/configDiff.test.ts · frontend/src/domain/configWizard.ts · frontend/src/domain/configWizard.test.ts · frontend/src/components/config/ConfigSchemaForm.tsx · frontend/src/components/config/ExplanationDisclosure.tsx · frontend/src/components/config/GlossaryTerm.tsx · frontend/src/components/config/RevisionDiffViewer.tsx · frontend/src/components/config/RiskExampleExplorer.tsx · frontend/src/components/config/TemplatePicker.tsx · frontend/src/components/config/ConfigWizard.tsx · frontend/src/components/config/ConfigShowcaseCard.tsx · frontend/src/components/config/config-controls.test.tsx · frontend/src/OverviewPanel.tsx · frontend/src/a11y.test.tsx

### M05c · Add shared charts and saved workspaces

Interface · P1 · M · **verified-local** · Issue #34 · Epics E13

Drill into dated evidence with synchronized ranges. Historical mode cannot invoke execution.

Requires M05a. Decisions 323-331 338-345 358-359.

Evidence docs/DECISIONS.md · frontend/src/domain/timeSeriesFixtures.ts · frontend/src/domain/chartSync.ts · frontend/src/domain/chartSync.test.ts · frontend/src/domain/workspace.ts · frontend/src/domain/workspace.test.ts · frontend/src/domain/chartCatalog.ts · frontend/src/components/charts/ChartSyncProvider.tsx · frontend/src/components/charts/WorkspaceProvider.tsx · frontend/src/components/charts/HistoricalModeGuard.tsx · frontend/src/components/charts/AccessibleChartFrame.tsx · frontend/src/components/charts/PortfolioValueChart.tsx · frontend/src/components/charts/DailyReturnChart.tsx · frontend/src/components/charts/AllocationDriftChart.tsx · frontend/src/components/charts/EvidenceDrilldownDialog.tsx · frontend/src/components/charts/WorkspaceGrid.tsx · frontend/src/components/charts/WorkspaceToolbar.tsx · frontend/src/components/charts/WorkspaceShowcaseCard.tsx · frontend/src/components/charts/charts-workspace.test.tsx · frontend/src/a11y.test.tsx · frontend/src/OverviewPanel.tsx

### M06a · Simulate a brokerage locally

Simulator · P1 · L · **verified-local** · Issue #35 · Epics E03

Submit a synthetic order, cancel the remainder after a partial fill and reconcile after process interruption.

Requires M03b, M04a. Decisions 107-110 134-135 149-157 173.

Evidence crates/engine/tests/engine_test.rs · crates/simulation/tests/simulator_test.rs · formal/order_lifecycle.qnt · tests/test_simulator.py · frontend/src/SimulatorPanel.test.tsx · migrations/versions/0019_local_broker_simulator.py

### M06b · Exercise failures at every boundary

Simulator · P1 · M · **verified-local** · Issue #36 · Epics E03

Reorder and repeat fills, drop responses and restart immediately after acceptance. Rebuilt balances remain identical.

Requires M06a. Decisions 158-162 173 523-524 673.

Evidence crates/engine/src/approval.rs · crates/engine/tests/engine_test.rs · crates/simulation/src/dst.rs · crates/simulation/src/broker.rs · crates/simulation/src/kani_proofs.rs · crates/simulation/tests/dst_test.rs · formal/order_lifecycle.qnt · native/src/lib.rs · backend/maxfolio/simulator.py · backend/maxfolio/api.py · tests/test_simulator.py · frontend/src/SimulatorPanel.tsx · frontend/src/SimulatorPanel.test.tsx

### M07a · Build instrument master and calendars

Data · P1 · M · **verified-local** · Issue #37 · Epics E07

Resolve a reused symbol at two dates. Verify early closures and distinct settlement holidays against fixtures.

Requires M02b. Decisions 136 206-210 229-230.

Evidence config/calendars/xnys_2024_fixture.toml · config/calendars/us_settlement_2024_fixture.toml · config/calendars/sifma_us_2024_fixture.toml · config/calendars/xnys_exceptional_fixture.toml · crates/domain/src/instrument.rs · crates/domain/src/calendar.rs · native/src/lib.rs · migrations/versions/0014_instrument_master_and_calendars.py · backend/maxfolio/calendars.py · backend/maxfolio/instruments.py · tests/test_instruments_and_calendars.py

### M07b · Ingest versioned price histories

Data · P1 · L · **verified-local** · Issue #38 · Epics E07

Resume interrupted imports without duplicates. Preserve publication cutoffs, raw prices, splits, proxy status and permitted retention.

Requires M07a. Decisions 180-181 211-217 231-238.

Evidence crates/domain/src/price_history.rs · migrations/versions/0015_price_histories.py · backend/maxfolio/price_store.py · backend/maxfolio/price_ingestion.py · config/prices/synthetic_daily_bars_v1.toml · frontend/src/MarketsPanel.tsx · tests/test_price_histories.py

### M07c · Load holdings and macro vintages

Data · P1 · M · **verified-local** · Issue #39 · Epics E07

Resolve nested funds without cycles. Disclose unknown exposure and distinguish revised macro values from first release.

Requires M07b. Decisions 218-219 226-228 240.

Evidence crates/domain/src/holdings_macro.rs · migrations/versions/0016_holdings_and_macro_vintages.py · backend/maxfolio/holdings_macro.py · backend/maxfolio/holdings_macro_store.py · config/holdings/synthetic_holdings_v1.toml · config/macro/synthetic_macro_vintages_v1.toml · frontend/src/MarketsPanel.tsx · tests/test_holdings_macro.py

### M08a · Onboard manual and direct accounts

Accounts · P1 · L · **verified-local** · Issue #40 · Epics E12

Resume a plain-language wizard, preview duplicate imports and aggregate a read-only account without generating orders for it.

Requires M03d, M05b, M07a. Decisions 2 5 36 45 107-119 332-337 407-408.

Evidence config/accounts/account_types_v1.toml · crates/engine/src/account.rs · crates/engine/src/kani_proofs.rs · crates/engine/tests/account_test.rs · migrations/versions/0020_accounts_and_onboarding.py · backend/maxfolio/account_imports.py · backend/maxfolio/accounts.py · backend/maxfolio/providers/alpaca.py · backend/maxfolio/providers/public.py · backend/maxfolio/providers/manual.py · tests/test_accounts.py · tests/test_account_imports.py · tests/test_providers.py · frontend/src/AccountsPanel.tsx · frontend/src/AccountsPanel.test.tsx

### M08b · Validate provider policies

Accounts · P1 · M · **verified-local** · Issue #41 · Epics E12

Repeat contract fixtures with revoked permissions, stale lots and rate limits. Refuse unsupported capabilities explicitly.

Requires M08a. Decisions 108-110 115 120-125 129-136.

Evidence config/providers/provider_templates_v1.toml · crates/engine/src/provider_policy.rs · crates/engine/src/kani_proofs.rs · crates/engine/tests/provider_policy_test.rs · native/src/lib.rs · migrations/versions/0021_provider_policies.py · backend/maxfolio/providers/policy.py · backend/maxfolio/api.py · tests/fixtures/providers/contract_fixtures_v1.json · tests/test_provider_policies.py · frontend/src/ProviderPoliciesSection.tsx · frontend/src/AccountsPanel.test.tsx · docs/DECISIONS.md

### M08c · Migrate historical accounts

Accounts · P1 · M · **planned** · Issue #42 · Epics E12

Preserve performance and identify missing basis after transfers. Keep protected holdings visible but untradeable.

Requires M08a. Decisions 125 128-130 201-203 672.

### M09a · Compile allocation trees

Strategies · P1 · M · **verified-local** · Issue #43 · Epics E06

Clone and version a three-fund template. Validate child weights and calculate target exposure without hardcoded accounts.

Requires M01c, M05b, M07a, M01d. Decisions 1-4 9-10 22-31 39-45 605 610 630-631 663-666.

Evidence config/allocation_templates/three_fund_passive_v1.toml · crates/domain/src/allocation_tree.rs · crates/domain/src/strategy_dsl.rs · crates/engine/src/allocation_compiler.rs · crates/engine/src/kani_proofs.rs · native/src/lib.rs · migrations/versions/0023_allocation_templates.py · backend/maxfolio/allocation_templates.py · tests/test_allocation_trees.py · frontend/src/PortfolioPanel.tsx · frontend/src/PortfolioPanel.test.tsx

### M09b · Consolidate intentions

Strategies · P1 · L · **verified-local** · Issue #44 · Epics E03

Compare feasible after-cost rebalances, explain rejected choices and net compatible virtual orders without breaking limits.

Requires M09a, M03c. Decisions 32-38 56-59 66-71 137 611-616 621 667.

Evidence formal/conflict_precedence.qnt · crates/engine/src/intent_consolidation.rs · crates/engine/src/kani_proofs.rs · crates/engine/tests/intent_consolidation_test.rs · native/src/lib.rs · migrations/versions/0024_intention_consolidation.py · backend/maxfolio/intent_consolidation.py · backend/maxfolio/api.py · frontend/src/IntentConsolidationSection.tsx · frontend/src/IntentConsolidationSection.test.tsx · tests/test_intent_consolidation.py

### M10a · Authorize immutable plans

Execution · P1 · L · **verified-local** · Issue #45 · Epics E03

Reject changed approvals and expired prices. Enforce cash-only mode, protected assets, preclearance and global stop on restart.

Requires M06b, M08b, M09b, M28a. Decisions 6 138-139 149-154 162-172 613 616 639 667 669.

Evidence crates/engine/src/approval.rs · crates/engine/src/plan_authorization.rs · crates/engine/tests/plan_authorization_test.rs · crates/engine/src/kani_proofs.rs · migrations/versions/0025_plan_authorization.py · backend/maxfolio/plan_authorization.py · backend/tests/test_plan_authorization.py · frontend/src/PlanAuthorizationSection.tsx

### M10b · Coordinate durable order graphs

Execution · P1 · L · **verified-local** · Issue #46 · Epics E03

Unknown responses preserve cash and lot reservations. Never blindly retry. Reconcile partial plans before rescheduling.

Requires M10a. Decisions 155-161 173-174 667-668 673.

Evidence crates/engine/src/order_graph.rs · crates/engine/tests/order_graph_test.rs · crates/engine/src/kani_proofs.rs · formal/order_graph.qnt · crates/simulation/src/order_graph_dst.rs · crates/simulation/tests/order_graph_dst_test.rs · migrations/versions/0026_order_graphs.py · backend/maxfolio/order_graphs.py · backend/tests/test_order_graphs.py · tests/fixtures/order_graph_workflow_history.json · frontend/src/OrderGraphSection.tsx · frontend/src/OrderGraphSection.test.tsx

### M11a · Invest an irregular deposit

Cash · P1 · M · **verified-local** · Issue #47 · Epics E03

Replay the same deposit twice. Invest eligible funds once at the next window with configurable cancellation and reserve exclusions.

Requires M10b. Decisions 31-35 131-132 140-143 175 296.

Evidence backend/maxfolio/deposit_investments.py · backend/maxfolio/order_graphs.py · backend/maxfolio/virtual_ownership.py · backend/maxfolio/workflow.py · backend/maxfolio/activities.py · backend/maxfolio/runtime.py · backend/maxfolio/api.py · backend/tests/test_m11a_deposit_investments.py · backend/tests/test_order_graphs.py · tests/test_deposit_investments.py · tests/test_workflows.py · crates/engine/src/intent_consolidation.rs · crates/engine/tests/intent_consolidation_test.rs · formal/deposit_investment.qnt · migrations/versions/0027_deposit_investments.py · migrations/versions/0028_journal_external_event_index.py · tests/test_migrations.py · scripts/run_mutmut.py · tests/test_run_mutmut.py · frontend/src/InvestingPanel.tsx · frontend/src/InvestingPanel.test.tsx · frontend/src/Shell.tsx · docs/DECISIONS.md · docs/OPERATIONS.md

### M11b · Raise and protect cash

Cash · P1 · M · **planned** · Issue #48 · Epics E03

Target settled cash by a deadline. Preserve unmatched reservations through restart and release only matched amounts after withdrawal.

Requires M11a. Decisions 131 144-148 340.

### M12a · Validate isolated paper execution

Paper · P1 · M · **planned** · Issue #49 · Epics E05

Exercise the shared contract and opt-in paper lifecycle. Reject real credentials and specific-lot instructions on unsupported routes.

Requires M11b. Decisions 19 107 134-135 174 521 555.

### M13a · Explain returns and benchmarks

Analytics · P1 · M · **planned** · Issue #50 · Epics E06, E08

Reconcile contributions, fees and growth. Compare identical cash flows and show assumptions behind attribution.

Requires M03c, M05c, M07b. Decisions 40 189-192 285-290 315.

### M13b · Deliver usable paper dashboard

Analytics · P1 · M · **planned** · Issue #51 · Epics E06, E13

Complete the cash workflow through the UI. Restart and show balances, benchmark, open actions and reservation state.

Requires M13a, M11b. Decisions 324 338-340 344-345 555-557.

### M14a · Evaluate dated tax lots

Tax · P2 · L · **planned** · Issue #55 · Epics E15

Reconcile confirmed lot selection and holding periods. Flag missing basis. Replay rules with dated sources.

Requires M03d, M07b. Decisions 76-85 95-96 102 106 659-661 667 671-672.

### M14b · Coordinate loss restrictions

Tax · P2 · L · **planned** · Issue #56 · Epics E15

Test both 30-day boundaries, partial matching, retirement activity and scheduled purchases. Block stale affected plans.

Requires M14a. Decisions 89-97 667 670.

### M14c · Forecast tax impacts

Tax · P2 · L · **planned** · Issue #57 · Epics E15

Separate deferred liability, estimated savings and after-liquidation results. Produce clearly labeled preparation aids.

Requires M14b, M13a. Decisions 86-90 98-106.

### M15a · Rank daily ETF substitutions

ETF · P2 · L · **planned** · Issue #58 · Epics E15

Reuse unchanged pair statistics, rerank directionally and exclude unreviewed substitutions even at perfect correlation.

Requires M07c, M14b. Decisions 25-28 92-93 220-225 239-240.

### M15b · Evaluate harvesting plans

ETF · P2 · M · **planned** · Issue #59 · Epics E15

Compare doing nothing with replacements after costs. Reject unavailable lots and recheck pending intents before execution.

Requires M15a, M14c. Decisions 86-98 110.

### M16a · Calculate exposures and loss tails

Risk · P2 · L · **planned** · Issue #60 · Epics E04

Validate volatility and expected shortfall against independent fixtures. Show plain-language consequences and typed outputs.

Requires M07c, M09a. Decisions 24-25 56-60 64-65 72-75 667 670 674.

### M17a · Apply and reverse shocks

Stress · P2 · L · **planned** · Issue #61 · Epics E04

Run historical, correlated and custom shocks, relevant Greeks and reverse tests. Report which constraint fails first.

Requires M16a. Decisions 60-65 341 659-661.

### M18a · Prove point-in-time isolation

Replay · P2 · L · **planned** · Issue #62 · Epics E07

Poison all future inputs. Earlier decisions must be identical. Reject unseen publication vintages and same-close leaks.

Requires M06b, M07b, M09a. Decisions 11 181 185-186 241-250 517 629 644.

### M18b · Compare strategy branches

Replay · P2 · M · **planned** · Issue #63 · Epics E07

Replay matched deposits and withdrawals with execution costs and explain differences against unchanged-control runs.

Requires M18a, M13a. Decisions 245-250 270 289-290.

### M19a · Run deterministic parallel paths

Simulation · P2 · L · **planned** · Issue #64 · Epics E07, E14

Vary worker count and interruption point. Recover identical seeded partitions, paired outcomes and bounded numerical errors.

Requires M18b, M17a. Decisions 72-73 251-256 272-283.

### M19b · Search and validate strategies

Simulation · P2 · L · **planned** · Issue #65 · Epics E07

Register parameters and input versions. Validate on unseen periods with complexity penalties and multiple-testing safeguards.

Requires M19a. Decisions 257-266 280-282.

### M20a · Compare active challengers

Models · P2 · L · **planned** · Issue #66 · Epics E05

Keep comparable virtual twins, record ranking uncertainty and require explicit live promotion even when a challenger wins.

Requires M19b. Decisions 43 70 168-169 267-271.

### M21a · Simulate financing and collateral

Margin · P2 · L · **planned** · Issue #67 · Epics E04

Run local and eligible paper margin stress, including rising rates, declining collateral and debt-first deposits. No live borrowing.

Requires M16a, M12a. Decisions 46-55.

### M22a · Run shadow evaluation

Public · P2 · L · **planned** · Issue #68 · Epics E05

After secrets isolation, ingest confirmed data and propose plans without execution access. Reconcile stale and partial lots.

Requires M08b, M10b, M23a. Decisions 107 134-135 171 416.

### M23a · Harden owner access

Readiness · P0 · L · **verified-local** · Issue #52 · Epics E05

Require authentication for remote access. Deny research credentials, redact logs and verify persistent lockdown.

Requires M04c, M05a. Decisions 401-438.

Evidence backend/maxfolio/security.py · backend/maxfolio/api.py · migrations/versions/0017_owner_access_security.py · tests/test_security.py · tests/test_security_api.py · infra/postgres-init/01-roles.sh · compose.yaml · infra/site.conf · scripts/verify_compose.py · tests/test_compose_verify.py · formal/owner_access_lockdown.qnt · frontend/src/SettingsPanel.tsx · frontend/src/SettingsPanel.test.tsx · docs/THREAT_MODEL.md · docs/OPERATIONS.md · SECURITY.md

### M23b · Restore encrypted backups

Readiness · P0 · L · **verified-local** · Issue #53 · Epics E05

Restore isolated PostgreSQL and workflow state, verify manifests and require reconciliation before side effects.

Requires M23a. Decisions 365-368 386-400.

Evidence backend/maxfolio/recovery.py · backend/maxfolio/api.py · backend/maxfolio/db.py · migrations/versions/0018_backup_restore_recovery.py · tests/test_recovery.py · tests/test_recovery_api.py · scripts/backup_restore.py · compose.yaml · formal/backup_restore_recovery.qnt · frontend/src/MaintenancePanel.tsx · frontend/src/MaintenancePanel.test.tsx · frontend/src/OperationsPanel.tsx · docs/OPERATIONS.md · docs/DECISIONS.md

### M23c · Report health and incidents

Readiness · P0 · M · **verified-local** · Issue #54 · Epics E05

Capture only allowlisted metadata. Simulate offline PostHog and missing heartbeat. Expose emergency stop and local diagnostics.

Requires M04c. Decisions 380 440-468.

Evidence backend/maxfolio/observability.py · backend/maxfolio/api.py · backend/maxfolio/db.py · migrations/versions/0013_health_and_incidents.py · formal/emergency_stop.qnt · frontend/src/OperationsPanel.tsx · frontend/src/Shell.tsx · tests/test_observability.py · frontend/src/OperationsPanel.test.tsx

### M24a · Gate live capabilities independently

Live · P2 · L · **planned** · Issue #69 · Epics E05

Require operator authorization, provider evidence and recovery rehearsal. Enable recommendations before purchases and gate every additional power.

Requires M12a, M13b, M15b, M17a, M20a, M21a, M22a, M23b, M23c, M27a, M27b, M28a. Decisions 18 166-175 565-568 628 639 668.

### M25a · Plan time-limited goals

Planning · P3 · L · **planned** · Issue #70 · Epics E06

Model five-year after-tax cash needs, no recurring contributions, and staged liquidation. Compare flexible deadlines and currencies.

Requires M13a, M19a, M14c. Decisions 37-38 74-75 291-306.

### M25b · Explain and export scenarios

Planning · P3 · M · **planned** · Issue #71 · Epics E06

Compare retirement and relocation cases, show sensitivity and goal shortfall, retain rejected advice and export reproducible reports.

Requires M25a. Decisions 307-315.

### M26a · Evaluate additional compute only on evidence

Extensions · P4 · L · **planned** · Issue #72 · Epics E14

Measure accelerated jobs against CPU baseline and demonstrate remote worker loss without secrets or duplicate partitions.

Requires M19b. Decisions 272-283 428-430.

### M26b · Propose bounded AI hypotheses

Extensions · P4 · M · **planned** · Issue #73 · Epics E07

Accept only declarative candidates in isolation. Reject code, financial calculations, credentials and live promotion.

Requires M20a. Decisions 269 431 666.

### M26c · Revisit optional aggregation

Extensions · P4 · S · **planned** · Issue #74 · Epics E12

Proceed only with documented coverage or cost advantage and a fully functional direct-only path.

Requires M08b. Decisions 118.

### M00d · Enforce engineering gates

Foundation · P0 · M · **verified-local** · Issue #17

Run contract, privacy, financial, architecture, browser and recovery jobs by tier. Require evidence for finished work.

Requires M00a. Decisions 8 20 501-545 558-564 569-573 579 667-674.

Evidence Makefile · deny.toml · config/coverage_targets.toml · scripts/architecture.py · scripts/check_coverage.py · scripts/browser_smoke.py · tests/test_architecture.py · tests/test_coverage_gate.py · tests/test_browser_smoke.py · tests/test_roadmap.py · .github/actions/ci-audit/action.yml · .github/actions/ci-formal/action.yml · .github/actions/ci-rust/action.yml · .github/actions/ci-python/action.yml · .github/actions/ci-typescript/action.yml · .github/workflows/pr.yml · .github/workflows/main.yml · .github/workflows/nightly.yml · docs/TESTING.md · docs/OPERATIONS.md · docs/VALIDATION.md

### M00e · Maintain contributor-facing documentation

Foundation · P0 · S · **verified-local** · Issue #18

Refresh generated references, verify clean exports and test entry commands against a clean checkout.

Requires M00a. Decisions 574-599.

Evidence tests/test_docs.py · README.md · PROJECT_CONTEXT.md · CONTRIBUTING.md · SECURITY.md · docs/PROMPTS.md · docs/ARCHITECTURE.md · docs/DATA_MODEL.md · docs/VALIDATION.md

### M00f · Wire cargo-fuzz and mutmut verification gates

Foundation · P1 · M · **verified-local** · Issue #119

Add bounded cargo-fuzz targets for declarative rule-pack and Strategy DSL parsers plus Hypothesis boundary fuzzing, and wire mutmut alongside cargo-mutants in nightly.yml with uploaded survivor artifacts.

Requires M00d, M01d. Decisions 670 672.

Evidence crates/domain/fuzz/Cargo.toml · crates/domain/fuzz/fuzz_targets/parse_rule_pack.rs · crates/domain/fuzz/fuzz_targets/compile_strategy_dsl.rs · tests/test_api_fuzz.py · scripts/run_mutmut.py · tests/test_run_mutmut.py · tests/test_sleeves_and_decisions.py · .github/workflows/nightly.yml · docs/TESTING.md

### M00g · Prove critical Rust invariants with Verus

Foundation · P2 · L · **planned** · Issue #120

After stabilization, prove double-entry conservation, virtual-to-physical sleeve allocation conservation, and fail-closed authorization/capability gates over arbitrary lengths using pinned Verus in CI.

Requires M03a, M03c, M10a, M28a. Decisions 669.

### M00h · Verify Kani nightly proofs and expand harnesses

Foundation · P1 · M · **complete** · Issue #121

Confirm nightly.yml cargo kani passes on M03a harnesses with zero timeouts, tune bounds if needed, and expand #[kani::proof] harnesses across M03b, M03c, M09b, M10a, and M28a.

Requires M00d, M03a. Decisions 667.

Evidence crates/domain/src/units.rs · crates/domain/tests/units_test.rs · crates/accounting/src/journal.rs · crates/accounting/src/kernels.rs · crates/accounting/tests/kernels_test.rs · crates/accounting/src/kani_proofs.rs · Makefile · .github/workflows/pr.yml · .github/workflows/nightly.yml

### M01d · Model strategy sleeves, capabilities and decisions

Domain · P0 · M · **verified-local** · Issue #78 · Epics E01

Model Owner -> Portfolio -> Strategy Sleeve -> Strategy Instance with a hidden 100% single-sleeve default, separate capital vs. risk budgets, capability declarations, provider-agnostic proposed decisions and explicit reproducible do-nothing decisions.

Requires M01c. Decisions 600-602 604-611 637-638 659-666.

Evidence crates/domain/src/capability.rs · crates/domain/src/sleeve.rs · crates/domain/src/rule_pack.rs · crates/domain/src/strategy_dsl.rs · crates/domain/src/decision.rs · crates/domain/tests/sleeves_and_decisions_test.rs · native/src/lib.rs · native/maxfolio_native.pyi · backend/maxfolio/sleeves.py · backend/maxfolio/sleeve_store.py · backend/maxfolio/api.py · migrations/versions/0006_sleeves_and_decisions.py · frontend/src/domain/sleeve.ts · frontend/src/domain/sleeve.test.ts · tests/fixtures/sleeves_and_decisions.json · tests/test_sleeves_and_decisions.py · docs/DATA_MODEL.md · docs/VALIDATION.md

### M04d · Isolate strategy execution modes and compute

Workflows · P0 · M · **verified-local** · Issue #79 · Epics E05, E14

Run strategies concurrently across 10 independent execution modes. Prove research and simulation cannot touch live state, reservations or permissions and cannot starve live operational workloads.

Requires M04c, M01d. Decisions 603 624-625 653 668.

Evidence crates/domain/src/execution_mode.rs · crates/domain/tests/execution_mode_test.rs · formal/execution_mode_isolation.qnt · migrations/versions/0012_execution_mode_isolation.py · backend/maxfolio/execution_modes.py · tests/test_execution_modes.py · docs/ARCHITECTURE.md · docs/OPERATIONS.md

### M28a · Enforce capability-driven instrument and compliance gates

Compliance · P1 · M · **verified-local** · Issue #80 · Epics E12

Validate strategy capability declarations against broker, account permissions, user config, employer compliance, market data, risk models and execution environment. Fail closed on mismatch and reject unverified ETF wrappers.

Requires M01d, M08b. Decisions 635-639 659-662 667 669-670 672.

Evidence crates/domain/src/capability.rs · crates/domain/src/rule_pack.rs · crates/engine/src/capability_gate.rs · crates/engine/src/kani_proofs.rs · crates/engine/tests/capability_gate_test.rs · crates/domain/fuzz/corpus/parse_rule_pack/compliance_policy_v1.toml · config/compliance/synthetic_compliance_policy_v1.toml · native/src/lib.rs · backend/maxfolio/compliance.py · migrations/versions/0022_capability_compliance_gate.py · tests/test_capability_gate.py · docs/INVESTMENT_POLICY.md · docs/DECISIONS.md

### M27a · Version strategy lifecycle and promotion gates

Lifecycle · P2 · L · **planned** · Issue #81 · Epics E05

Version definitions, immutable config snapshots, approvals and deployments. Exercise promotion, demotion, rollback, emergency suspension, retirement and controlled capital ramps while reproducing historical decisions exactly.

Requires M04d, M10a, M20a. Decisions 626-629 652 668 673.

### M27b · Resolve multi-strategy conflicts and netting policies

Execution · P2 · L · **planned** · Issue #82 · Epics E03, E15

Exercise all 11 conflict scenarios (opposing orders, cash and margin contention, cross-strategy wash sales, withdrawal precedence, sleeve disablement, model replacement, partial netted fills and manual trades) with deterministic precedence and centralized risk veto.

Requires M03c, M09b, M10b, M14b, M01d. Decisions 612-623 667-668.

### M29a · Deliver multi-level performance and risk attribution

Analytics · P2 · L · **planned** · Issue #83 · Epics E08

Reconcile attribution across all 9 hierarchy levels (total portfolio through individual decision) and configurable Sharpe, Sortino, Calmar, IR, VaR, ES, drag, MCTR and MCAR metrics against the passive reference baseline with plain-language explanations.

Requires M13a, M16a, M03c, M01d. Decisions 630 645-648 674.

### M29b · Deliver consolidated risk, tax and exposure report

Analytics · P2 · M · **planned** · Issue #105 · Epics E04, E08, E15

Produce one reconciled top-level report and UI summary from a single immutable snapshot combining look-through exposures across sleeves and read-only accounts, market/tail risk, embedded tax/wash-sale/lock-in risk, liquidity/margin headroom and cross-domain conflict drill-down, with reproducible structured and printable exports.

Requires M14c, M17a, M21a, M29a. Decisions 654-658.

### M30a · Build multi-strategy UI and progressive workspaces

Interface · P2 · L · **planned** · Issue #84 · Epics E13

Keep simple passive dashboards uncluttered while progressively disclosing strategy library, sleeve capital and risk-budget editors, correlation heatmaps, order-conflict visualization, live-vs-simulated comparisons and emergency suspension controls.

Requires M05c, M13b, M27a, M27b, M29a. Decisions 605 649-652.

### M31a · Optimize inter-strategy capital allocation

Allocation · P3 · L · **planned** · Issue #85 · Epics E09

Support static, rules-based and opt-in dynamic capital allocation across strategies with bounds, turnover limits, minimum evaluation windows and uncertainty penalties. Prove naive recent-winner chasing is rejected.

Requires M19b, M20a, M27a, M29a. Decisions 640-643 674.

### M32a · Add pluggable risk-based allocation strategies

Strategies · P3 · L · **planned** · Issue #86 · Epics E10

Implement and backtest pluggable volatility-targeting, inverse-volatility, risk-parity, ERC, min-variance, max-diversification, HRP, expected-shortfall and drawdown-aware strategies against the three-fund passive baseline.

Requires M09a, M16a, M19b, M28a. Decisions 631-632 648 663-665.

### M32b · Add systematic and tactical strategy families

Strategies · P3 · L · **planned** · Issue #87 · Epics E10

Implement and walk-forward validate pluggable time-series and cross-sectional momentum, trend, mean-reversion, factor and sector rotation, regime-dependent, statistical relative value and ensemble strategies with overfitting and point-in-time controls.

Requires M32a, M18b, M28a. Decisions 633 644 648 663-665.

### M33a · Research volatility modeling and derivatives strategies

Volatility · P4 · L · **planned** · Issue #88 · Epics E11

Build research-only realized-vol forecasting, vol-regime, VRP, term-structure, carry, ETF-vol, IV-vs-RV, delta-hedged, dispersion and vol-arbitrage models. Fail closed against paper or live execution until derivatives capabilities and risk models pass explicit gates.

Requires M17a, M21a, M32b, M28a. Decisions 634-636 644.

