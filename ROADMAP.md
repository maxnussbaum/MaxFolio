# Maxfolio · Delivery plan

0.1.0 · Local development only. Each row is a testable slice. Verified-local covers the listed evidence only. Planned rows include acceptance work for partially scaffolded components.

P0 protects correctness and foundations. P1 delivers the paper loop. P2 expands capability. P3 adds planning. P4 is exploratory. S, M and L are relative effort.

## Delivery order

Start with M01a and M02a in parallel with shell and deployment work. The paper milestone requires M12a and M13b. M22a has a security prerequisite. Live remains disabled until M24a and separate owner approval. A complete GUI spans all feature milestones.

### M00a · Rebuild the local contract

Foundation · P0 · S · **verified-local**

Regenerate Orval from the API twice with identical bytes. Reject schema drift and compile the SPA.

Requires no predecessor. Decisions 469-500 525-526 546-549 574-578 580-599.

Evidence frontend/src/Shell.test.tsx · scripts/openapi.py · frontend/src/generated/api.ts

### M00b · Prove nonfinancial connectivity

Foundation · P0 · S · **verified-local**

Build the native version binding and persist one check per UUID across repeated workflow requests.

Requires no predecessor. Decisions 550-554 360-365 369.

Evidence native/src/lib.rs · tests/test_system.py

### M00c · Verify clean Compose startup

Foundation · P0 · M · **planned**

On each architecture start with empty volumes, repeat one receipt after restart, check the UI and assert only loopback is exposed.

Requires no predecessor. Decisions 364-368 400 546 13 14 15 284.

### M01a · Enforce units and precision

Domain · P0 · M · **planned**

Reject cross-currency addition and invalid scales. Round at explicit boundaries and prove decimal string round trips through Python and TS.

Requires M00a. Decisions 21 39 187-188 475-476 491.

### M01b · Version clocks and identities

Domain · P0 · S · **planned**

Replay with injected event, availability and processing clocks. Reject ambiguous times and disallow wall-clock imports inside the core.

Requires M01a. Decisions 181 489-490 517.

### M01c · Model immutable portfolio snapshots

Domain · P0 · M · **planned**

Validate weights and quantity signs. Reject a snapshot with inconsistent currencies or future evidence before evaluation.

Requires M01a. Decisions 22 34 47 75 184.

### M02a · Protect migration history

Persistence · P0 · S · **planned**

Reject altered checksums and multiple migration heads. Exercise two concurrent upgrades on disposable PostgreSQL.

Requires M00a. Decisions 179 204 481 519.

### M02b · Version observations and corrections

Persistence · P0 · M · **planned**

A correction recorded in March changes the corrected January view while preserving the original January view.

Requires M02a, M01b. Decisions 181-186 192 205.

### M02c · Commit outcomes and outbox atomically

Persistence · P0 · M · **planned**

Crash before and after commit. Redelivery yields one logical effect, a stable receipt and an auditable retry.

Requires M02b. Decisions 158 161 482.

### M03a · Post balanced journal entries

Accounting · P0 · L · **planned**

A repeated deposit changes cash once. Reject unbalanced journals and reverse errors with linked entries.

Requires M02b, M01c. Decisions 17 176-178 182-183 199.

### M03b · Rebuild position and lot projections

Accounting · P0 · L · **planned**

Partial fills, splits, distributions and transfers replay to identical holdings, basis and residual cash.

Requires M03a. Decisions 82-85 187-188 193-196 200.

### M03c · Allocate virtual ownership

Accounting · P0 · M · **planned**

Virtual cash and shares sum to physical balances after internal netting. No synthetic taxable trade appears.

Requires M03b. Decisions 7 48 126-127 191.

### M03d · Reconcile externally initiated changes

Accounting · P0 · M · **planned**

Retain discrepancies and their severity, block affected operations and resume after verified correction.

Requires M03b. Decisions 119-125 197-199.

### M04a · Recover execution ownership

Workflows · P0 · M · **planned**

Expire a lease during a retry, reject stale writes, preserve reservations and replay a prior workflow history.

Requires M02c. Decisions 12 16 158-161 369-377 522.

### M04b · Schedule work by policy

Workflows · P0 · M · **planned**

Backfill data after downtime, coalesce redundant research and reassess missed orders without replaying stale approvals.

Requires M04a. Decisions 120-123 370-377 385.

### M04c · Handle degraded service

Workflows · P0 · M · **planned**

Inject outage and resource pressure. Stop side effects on storage loss, checkpoint jobs and expose health per capability.

Requires M04a. Decisions 378-385 439.

### M05a · Build shared component primitives

Interface · P1 · M · **planned**

Exercise keyboard navigation, themes, privacy masking and responsive table layouts with synthetic fixtures.

Requires M00a. Decisions 316-326 346-357 527-529.

### M05b · Build configuration and explanation controls

Interface · P1 · M · **planned**

Generate forms from typed schemas. Show validation, defaults, technical formulas and revision diffs.

Requires M05a. Decisions 257 313-314 332-337.

### M05c · Add shared charts and saved workspaces

Interface · P1 · M · **planned**

Drill into dated evidence with synchronized ranges. Historical mode cannot invoke execution.

Requires M05a. Decisions 323-331 338-345 358-359.

### M06a · Simulate a brokerage locally

Simulator · P1 · L · **planned**

Submit a synthetic order, cancel the remainder after a partial fill and reconcile after process interruption.

Requires M03b, M04a. Decisions 107-110 134-135 149-157 173.

### M06b · Exercise failures at every boundary

Simulator · P1 · M · **planned**

Reorder and repeat fills, drop responses and restart immediately after acceptance. Rebuilt balances remain identical.

Requires M06a. Decisions 158-162 173 523-524.

### M07a · Build instrument master and calendars

Data · P1 · M · **planned**

Resolve a reused symbol at two dates. Verify early closures and distinct settlement holidays against fixtures.

Requires M02b. Decisions 136 206-210 229-230.

### M07b · Ingest versioned price histories

Data · P1 · L · **planned**

Resume interrupted imports without duplicates. Preserve publication cutoffs, raw prices, splits, proxy status and permitted retention.

Requires M07a. Decisions 180-181 211-217 231-238.

### M07c · Load holdings and macro vintages

Data · P1 · M · **planned**

Resolve nested funds without cycles. Disclose unknown exposure and distinguish revised macro values from first release.

Requires M07b. Decisions 218-219 226-228 240.

### M08a · Onboard manual and direct accounts

Accounts · P1 · L · **planned**

Resume a plain-language wizard, preview duplicate imports and aggregate a read-only account without generating orders for it.

Requires M03d, M05b, M07a. Decisions 2 5 36 45 107-119 332-337 407-408.

### M08b · Validate provider policies

Accounts · P1 · M · **planned**

Repeat contract fixtures with revoked permissions, stale lots and rate limits. Refuse unsupported capabilities explicitly.

Requires M08a. Decisions 108-110 115 120-125 129-136.

### M08c · Migrate historical accounts

Accounts · P1 · M · **planned**

Preserve performance and identify missing basis after transfers. Keep protected holdings visible but untradeable.

Requires M08a. Decisions 125 128-130 201-203.

### M09a · Compile allocation trees

Strategies · P1 · M · **planned**

Clone and version a three-fund template. Validate child weights and calculate target exposure without hardcoded accounts.

Requires M01c, M05b, M07a. Decisions 1-4 9-10 22-31 39-45.

### M09b · Consolidate intentions

Strategies · P1 · L · **planned**

Compare feasible after-cost rebalances, explain rejected choices and net compatible virtual orders without breaking limits.

Requires M09a, M03c. Decisions 32-38 56-59 66-71 137.

### M10a · Authorize immutable plans

Execution · P1 · L · **planned**

Reject changed approvals and expired prices. Enforce cash-only mode, protected assets, preclearance and global stop on restart.

Requires M06b, M08b, M09b. Decisions 6 138-139 149-154 162-172.

### M10b · Coordinate durable order graphs

Execution · P1 · L · **planned**

Unknown responses preserve cash and lot reservations. Never blindly retry. Reconcile partial plans before rescheduling.

Requires M10a. Decisions 155-161 173-174.

### M11a · Invest an irregular deposit

Cash · P1 · M · **planned**

Replay the same deposit twice. Invest eligible funds once at the next window with configurable cancellation and reserve exclusions.

Requires M10b. Decisions 31-35 131-132 140-143 175 296.

### M11b · Raise and protect cash

Cash · P1 · M · **planned**

Target settled cash by a deadline. Preserve unmatched reservations through restart and release only matched amounts after withdrawal.

Requires M11a. Decisions 131 144-148 340.

### M12a · Validate isolated paper execution

Paper · P1 · M · **planned**

Exercise the shared contract and opt-in paper lifecycle. Reject real credentials and specific-lot instructions on unsupported routes.

Requires M11b. Decisions 19 107 134-135 174 521 555.

### M13a · Explain returns and benchmarks

Analytics · P1 · M · **planned**

Reconcile contributions, fees and growth. Compare identical cash flows and show assumptions behind attribution.

Requires M03c, M05c, M07b. Decisions 40 189-192 285-290 315.

### M13b · Deliver usable paper dashboard

Analytics · P1 · M · **planned**

Complete the cash workflow through the UI. Restart and show balances, benchmark, open actions and reservation state.

Requires M13a, M11b. Decisions 324 338-340 344-345 555-557.

### M14a · Evaluate dated tax lots

Tax · P2 · L · **planned**

Reconcile confirmed lot selection and holding periods. Flag missing basis. Replay rules with dated sources.

Requires M03d, M07b. Decisions 76-85 95-96 102 106.

### M14b · Coordinate loss restrictions

Tax · P2 · L · **planned**

Test both 30-day boundaries, partial matching, retirement activity and scheduled purchases. Block stale affected plans.

Requires M14a. Decisions 89-97.

### M14c · Forecast tax impacts

Tax · P2 · L · **planned**

Separate deferred liability, estimated savings and after-liquidation results. Produce clearly labeled preparation aids.

Requires M14b, M13a. Decisions 86-90 98-106.

### M15a · Rank daily ETF substitutions

ETF · P2 · L · **planned**

Reuse unchanged pair statistics, rerank directionally and exclude unreviewed substitutions even at perfect correlation.

Requires M07c, M14b. Decisions 25-28 92-93 220-225 239-240.

### M15b · Evaluate harvesting plans

ETF · P2 · M · **planned**

Compare doing nothing with replacements after costs. Reject unavailable lots and recheck pending intents before execution.

Requires M15a, M14c. Decisions 86-98 110.

### M16a · Calculate exposures and loss tails

Risk · P2 · L · **planned**

Validate volatility and expected shortfall against independent fixtures. Show plain-language consequences and typed outputs.

Requires M07c, M09a. Decisions 24-25 56-60 64-65 72-75.

### M17a · Apply and reverse shocks

Stress · P2 · L · **planned**

Run historical, correlated and custom shocks, relevant Greeks and reverse tests. Report which constraint fails first.

Requires M16a. Decisions 60-65 341.

### M18a · Prove point-in-time isolation

Replay · P2 · L · **planned**

Poison all future inputs. Earlier decisions must be identical. Reject unseen publication vintages and same-close leaks.

Requires M06b, M07b, M09a. Decisions 11 181 185-186 241-250 517.

### M18b · Compare strategy branches

Replay · P2 · M · **planned**

Replay matched deposits and withdrawals with execution costs and explain differences against unchanged-control runs.

Requires M18a, M13a. Decisions 245-250 270 289-290.

### M19a · Run deterministic parallel paths

Simulation · P2 · L · **planned**

Vary worker count and interruption point. Recover identical seeded partitions, paired outcomes and bounded numerical errors.

Requires M18b, M17a. Decisions 72-73 251-256 272-283.

### M19b · Search and validate strategies

Simulation · P2 · L · **planned**

Register parameters and input versions. Validate on unseen periods with complexity penalties and multiple-testing safeguards.

Requires M19a. Decisions 257-266 280-282.

### M20a · Compare active challengers

Models · P2 · L · **planned**

Keep comparable virtual twins, record ranking uncertainty and require explicit live promotion even when a challenger wins.

Requires M19b. Decisions 43 70 168-169 267-271.

### M21a · Simulate financing and collateral

Margin · P2 · L · **planned**

Run local and eligible paper margin stress, including rising rates, declining collateral and debt-first deposits. No live borrowing.

Requires M16a, M12a. Decisions 46-55.

### M22a · Run shadow evaluation

Public · P2 · L · **planned**

After secrets isolation, ingest confirmed data and propose plans without execution access. Reconcile stale and partial lots.

Requires M08b, M10b, M23a. Decisions 107 134-135 171 416.

### M23a · Harden owner access

Readiness · P0 · L · **planned**

Require authentication for remote access. Deny research credentials, redact logs and verify persistent lockdown.

Requires M04c, M05a. Decisions 401-438.

### M23b · Restore encrypted backups

Readiness · P0 · L · **planned**

Restore isolated PostgreSQL and workflow state, verify manifests and require reconciliation before side effects.

Requires M23a. Decisions 365-368 386-400.

### M23c · Report health and incidents

Readiness · P0 · M · **planned**

Capture only allowlisted metadata. Simulate offline PostHog and missing heartbeat. Expose emergency stop and local diagnostics.

Requires M04c. Decisions 380 440-468.

### M24a · Gate live capabilities independently

Live · P2 · L · **planned**

Require operator authorization, provider evidence and recovery rehearsal. Enable recommendations before purchases and gate every additional power.

Requires M12a, M13b, M15b, M17a, M20a, M21a, M22a, M23b, M23c. Decisions 18 166-175 565-568.

### M25a · Plan time-limited goals

Planning · P3 · L · **planned**

Model five-year after-tax cash needs, no recurring contributions, and staged liquidation. Compare flexible deadlines and currencies.

Requires M13a, M19a, M14c. Decisions 37-38 74-75 291-306.

### M25b · Explain and export scenarios

Planning · P3 · M · **planned**

Compare retirement and relocation cases, show sensitivity and goal shortfall, retain rejected advice and export reproducible reports.

Requires M25a. Decisions 307-315.

### M26a · Evaluate additional compute only on evidence

Extensions · P4 · L · **planned**

Measure accelerated jobs against CPU baseline and demonstrate remote worker loss without secrets or duplicate partitions.

Requires M19b. Decisions 272-283 428-430.

### M26b · Propose bounded AI hypotheses

Extensions · P4 · M · **planned**

Accept only declarative candidates in isolation. Reject code, financial calculations, credentials and live promotion.

Requires M20a. Decisions 269 431.

### M26c · Revisit optional aggregation

Extensions · P4 · S · **planned**

Proceed only with documented coverage or cost advantage and a fully functional direct-only path.

Requires M08b. Decisions 118.

### M00d · Enforce engineering gates

Foundation · P0 · M · **planned**

Run contract, privacy, financial, architecture, browser and recovery jobs by tier. Require evidence for finished work.

Requires M00a. Decisions 8 20 501-545 558-564 569-573 579.

### M00e · Maintain contributor-facing documentation

Foundation · P0 · S · **planned**

Refresh generated references, verify clean exports and test entry commands against a clean checkout.

Requires M00a. Decisions 574-599.

