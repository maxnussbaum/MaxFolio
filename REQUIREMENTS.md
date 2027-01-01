# Maxfolio · Decision register

These are normalized design requirements, not an implementation claim. Later decisions refine earlier ones. The solo-owner scope overrides multi-user ambitions. Q380 and Q439 are provisional. One line can map to multiple features.

| ID | Effective requirement | Delivery |
|---|---|---|
| Q1 | ETF-first extensible investment platform | M09a |
| Q2 | One owner with household modeling, no user administration | M08a, M09a |
| Q3 | Passive default plus optional research | M09a |
| Q4 | Per-strategy after-tax goals within limits | M09a |
| Q5 | Aggregate external accounts, advice optional | M08a |
| Q6 | Granular opt-in automation | M10a |
| Q7 | Virtual portfolios share a broker account | M03c |
| Q8 | Experiments precede controlled promotion | M00d |
| Q9 | Modular, configurable templates | M09a |
| Q10 | Correct finance, simple deployment | M09a |
| Q11 | Replay historical decisions | M18a |
| Q12 | Isolate failures and reconcile before recovery | M04a |
| Q13 | Compose app and workers | M00c |
| Q14 | Portable local to private server | M00c |
| Q15 | Free baseline, paid sources optional | M00c |
| Q16 | Restart with missed-task policies | M04a |
| Q17 | Independent exportable records | M03a |
| Q18 | Promotion gates proportional to risk | M24a |
| Q19 | First usable paper investing loop | M12a |
| Q20 | Traceable roadmap | M00d |
| Q21 | Rust authoritative core, Python adapters and research | M01a |
| Q22 | Nested allocations with weights per parent | M01c, M09a |
| Q23 | Versioned cloneable passive and custom templates | M09a |
| Q24 | Direct weights, risk preferences and budgets | M09a, M16a |
| Q25 | Look through overlapping holdings | M09a, M15a, M16a |
| Q26 | Compare broad, size and sector replication | M09a, M15a |
| Q27 | Score eligible ETFs and allow manual overrides | M09a, M15a |
| Q28 | Precompute daily alternatives, preserve manual rules | M09a, M15a |
| Q29 | Regional, country and currency exposure | M09a |
| Q30 | Duration, credit, yield and ladder research | M09a |
| Q31 | Cash reserves and equivalents | M09a, M11a |
| Q32 | Allocate irregular deposits without a schedule | M09b, M11a |
| Q33 | Forecast uncertain inflows, never spend forecasts | M09b, M11a |
| Q34 | Calendar, event and drift triggers | M01c, M09b, M11a |
| Q35 | Minimize drift, taxes, turnover and costs | M09b, M11a |
| Q36 | Account groups with read-only constraints | M08a, M09b |
| Q37 | Multiple goal portfolios with deadlines | M09b, M25a |
| Q38 | Compare tax-aware transition paths | M09b, M25a |
| Q39 | Generic instrument types, ETF-only initial execution | M01a, M09a |
| Q40 | Benchmarks with identical cash flows | M09a, M13a |
| Q41 | Research factor tilts | M09a |
| Q42 | Static default, pluggable dynamic allocations | M09a |
| Q43 | Validate and automatically backtest declarative strategies | M09a, M20a |
| Q44 | Explain recommendations with alternatives | M09a |
| Q45 | Resumable one-question-at-a-time onboarding | M08a, M09a |
| Q46 | Borrowing disabled unless separately enabled | M21a |
| Q47 | Lower of dynamic and hard limits | M01c, M21a |
| Q48 | Central approval of virtual borrowing | M03c, M21a |
| Q49 | Accrue tiered financing and stress rates | M21a |
| Q50 | Prefer debt repayment on deposit | M21a |
| Q51 | Escalate warnings and separately authorize deleveraging | M21a |
| Q52 | Replay historical financing and liquidation | M21a |
| Q53 | No borrowing against expected income | M21a |
| Q54 | Separate embedded leverage | M21a |
| Q55 | Simulate in local and eligible paper accounts | M21a |
| Q56 | Modular risk metrics including expected shortfall | M09b, M16a |
| Q57 | Separate limits, objectives and warnings | M09b, M16a |
| Q58 | Resolve constraints in declared priority order | M09b, M16a |
| Q59 | Compare covariance models and fallbacks | M09b, M16a |
| Q60 | Parallel dynamic shocks, Greeks where applicable, plain-language and typed results | M16a, M17a |
| Q61 | Reverse stress configurable failures | M17a |
| Q62 | Predefined crisis policies | M17a |
| Q63 | Alerts default for passive drawdowns | M17a |
| Q64 | Optional employment interruption scenarios | M16a, M17a |
| Q65 | Multicurrency liability exposure | M16a, M17a |
| Q66 | Minimize implementation costs within desired exposure | M09b |
| Q67 | Heuristics and pluggable solvers | M09b |
| Q68 | Never relax hard constraints | M09b |
| Q69 | Optional forecasts with uncertainty | M09b |
| Q70 | Always compare eligible models in parallel within budget | M09b, M20a |
| Q71 | Explain rejected choices and compromises | M09b |
| Q72 | Exact ledger, deterministic ordering, seeded runs and declared tolerances | M16a, M19a |
| Q73 | Cross-language benchmark suite | M16a, M19a |
| Q74 | Multiple coordinated horizons | M16a, M25a |
| Q75 | Optional holistic household optimization | M01c, M16a, M25a |
| Q76 | Versioned tax calculations and simulation | M14a |
| Q77 | US federal and modular state/local rules with NY and NYC examples | M14a |
| Q78 | Review sourced rules by effective dates | M14a |
| Q79 | Progressive income and deduction profile | M14a |
| Q80 | Future tax and residency scenarios | M14a |
| Q81 | Investment income, gains, withholding, fund distributions and credits | M14a |
| Q82 | Independent lot lifecycle with broker reconciliation | M03b, M14a |
| Q83 | Preserve discrepancy evidence and block uncertain affected sales | M03b, M14a |
| Q84 | Provider-aware selection including FIFO, LIFO, HIFO and specific ID | M03b, M14a |
| Q85 | Unknown basis restricted until verified | M03b, M14a |
| Q86 | Scheduled and event-driven harvest evaluation | M14c, M15b |
| Q87 | Net benefit after future costs | M14c, M15b |
| Q88 | Separate deferral from permanent benefit in discounted scenarios | M14c, M15b |
| Q89 | Track loss carryforwards by term | M14b, M14c, M15b |
| Q90 | Include confirmed and projected external gains separately | M14b, M14c, M15b |
| Q91 | Monitor relevant cross-account and household activity | M14b, M15b |
| Q92 | Version instrument identity groups | M14b, M15a, M15b |
| Q93 | Persist reviewed substitution eligibility separately from similarity | M14b, M15a, M15b |
| Q94 | Require fresh external activity or applicable attestation | M14b, M15b |
| Q95 | Central dividend allocation and DRIP visibility | M14a, M14b, M15b |
| Q96 | Partial wash matches, basis, holding period and exceptions | M14a, M14b, M15b |
| Q97 | Coordinate pending intents across strategies | M14b, M15b |
| Q98 | Tax-aware asset location with read-only advice | M14c, M15b |
| Q99 | Gain realization plans with independent permissions | M14c |
| Q100 | Compare waiting for holding-period transitions | M14c |
| Q101 | Optional appreciated donation planning | M14c |
| Q102 | Model interest deductibility conservatively | M14a, M14c |
| Q103 | Export reconciliation and tax worksheets | M14c |
| Q104 | Optional payment forecasts and reserves | M14c |
| Q105 | Pretax, after-tax and liquidation benchmarks | M14c |
| Q106 | Initial lot engine and harvesting recommendations before execution | M14a, M14c |
| Q107 | Local and Alpaca Paper, Public shadow first | M06a, M08a, M12a, M22a |
| Q108 | Capability-specific provider templates | M06a, M08a, M08b |
| Q109 | Versioned runtime eligibility checks | M06a, M08a, M08b |
| Q110 | Reject unsafe fallback and offer manual path | M06a, M08a, M08b, M15b |
| Q111 | Multiple providers and account groups | M08a |
| Q112 | Explicit ownership independent of app users | M08a |
| Q113 | Extensible tax and account types | M08a |
| Q114 | Resumable broker onboarding | M08a |
| Q115 | Operation and account permissions | M08a, M08b |
| Q116 | Manual positions, transactions, freshness | M08a |
| Q117 | Preview and deduplicate CSV, XLSX, JSON and OFX imports | M08a |
| Q118 | Direct only. Backlog optional aggregator if coverage and cost justify it | M08a, M26c |
| Q119 | Available history with completeness flags | M03d, M08a |
| Q120 | Polling with streaming and recovery checks | M03d, M04b, M08b |
| Q121 | Priority-aware rate limits | M03d, M04b, M08b |
| Q122 | Isolate outages and mark stale analytics | M03d, M04b, M08b |
| Q123 | Freshness per decision type | M03d, M04b, M08b |
| Q124 | Reconcile manual trades and invalidate plans | M03d, M08b |
| Q125 | Protected and unmanaged positions | M03d, M08b, M08c |
| Q126 | Virtual ledger attribution with shared capital | M03c |
| Q127 | Net compatible orders without fabricating taxable trades | M03c |
| Q128 | Broker migration continuity | M08c |
| Q129 | Sanitize and version permitted source records | M08b, M08c |
| Q130 | Pin adapters and replay fixtures on upgrades | M08b, M08c |
| Q131 | No bank transfers. Liquidate on request and reserve cash | M08b, M11a, M11b |
| Q132 | Separate settled funds, open orders, debt and reserves | M08b, M11a |
| Q133 | Native balances with historical FX | M08b |
| Q134 | Contract tests with failures and provider fixtures | M06a, M08b, M12a, M22a |
| Q135 | Isolate simultaneous paper, research, shadow and live | M06a, M08b, M12a, M22a |
| Q136 | Independent market data registry | M07a, M08b |
| Q137 | Consolidate strategy intentions before provider translation | M09b |
| Q138 | Limits per action, instrument and risk change | M10a |
| Q139 | Read-only default and guided activation | M10a |
| Q140 | Invest explicitly recorded settled deposits once at the next configured exchange session, capped to those deposits after current reservations and cash buffers | M11a |
| Q141 | Lump sum and staged large deposits | M11a |
| Q142 | Classify proceeds before investing | M11a |
| Q143 | Keep irregular deposit event identities idempotent, group by account, currency and session, and allow cancellation until the configured cutoff | M11a |
| Q144 | Liquidation by amount, shares, percent or deadline | M11b |
| Q145 | Compare tax and exposure impact of sales | M11b |
| Q146 | Preserve unmatched cash reservations across restarts | M11b |
| Q147 | Reserve present or future cash | M11b |
| Q148 | Forecast withdrawals and settlement | M11b |
| Q149 | Market and limit initially | M06a, M10a |
| Q150 | Liquidity-aware bounded execution | M06a, M10a |
| Q151 | Exchange schedules and early closes | M06a, M10a |
| Q152 | Fractional precision, minimums and residuals | M06a, M10a |
| Q153 | Compare predicted and realized costs | M06a, M10a |
| Q154 | Slice only for measured benefit or restrictions | M06a, M10a |
| Q155 | Persist partial fills and replan remainder | M06a, M10b |
| Q156 | Dependent orders with parallel independent branches | M06a, M10b |
| Q157 | No pretend rollback of confirmed fills | M06a, M10b |
| Q158 | Deduplicate every financial effect | M02c, M04a, M06b, M10b |
| Q159 | Unknown submission state blocks blind retries | M04a, M06b, M10b |
| Q160 | Recover ownership and invalidate stale plans | M04a, M06b, M10b |
| Q161 | Fence concurrent workers and reserve transactionally | M02c, M04a, M06b, M10b |
| Q162 | Bind approvals to plan and expiry | M06b, M10a |
| Q163 | Revalidate edited plans | M10a |
| Q164 | Emergency controls by scope | M10a |
| Q165 | Persist stops through restart | M10a |
| Q166 | Hierarchical turnover, tax and borrowing budgets | M10a, M24a |
| Q167 | Deterministic anomaly checks | M10a, M24a |
| Q168 | Separate champion, challenger and veto roles | M10a, M20a, M24a |
| Q169 | Automate research promotion only, explicitly approve live | M10a, M20a, M24a |
| Q170 | Configurable employer compliance and preclearance | M10a, M24a |
| Q171 | Export manual plans and reconcile execution | M10a, M22a, M24a |
| Q172 | Version policies and invalidate affected approvals | M10a, M24a |
| Q173 | Deterministic failure simulator | M06a, M06b, M10b, M24a |
| Q174 | Paper lifecycle plus shadow validation | M10b, M12a, M24a |
| Q175 | Schedule by a versioned exchange calendar with a configurable cancellation lead and reassess with fresh M10a authorization when a window is missed or blocked | M11a, M24a |
| Q176 | Append-only financial ledger and projections | M03a |
| Q177 | Balanced journals plus independent quantities | M03a |
| Q178 | Reconcile confirmed broker records against ledger | M03a |
| Q179 | PostgreSQL plus optional analytical files | M02a |
| Q180 | Partition large histories when useful | M07b |
| Q181 | Effective time and known time for all decision data | M01b, M02b, M07b, M18a |
| Q182 | Linked corrections without rewriting history | M02b, M03a |
| Q183 | Transactional rebuildable projections | M02b, M03a |
| Q184 | Deduplicated event and decision snapshots | M01c, M02b |
| Q185 | Replay original or compare corrected views | M02b, M18a |
| Q186 | Pin release, dependency and data manifests | M02b, M18a |
| Q187 | Fixed point accounting with statistical tolerances | M01a, M03b |
| Q188 | Version rounding and residual policy | M01a, M03b |
| Q189 | TWR, MWR and after-tax returns | M13a |
| Q190 | Reconciled hierarchical attribution | M13a |
| Q191 | Virtual ledgers reconcile to physical accounts | M03c, M13a |
| Q192 | Separate transfers, income and external flows | M02b, M13a |
| Q193 | Extensible corporate action events | M03b |
| Q194 | Entitlement through settlement and tax classification | M03b |
| Q195 | Separate adjusted research and raw event replay | M03b |
| Q196 | Preserve closed fund history | M03b |
| Q197 | Classify discrepancies by severity and impact | M03d |
| Q198 | Incremental plus daily, startup and pretrade reconciliation | M03d |
| Q199 | Verify financial invariants continuously | M03a, M03d |
| Q200 | Rebuild and independently verify projections | M03b |
| Q201 | Tiered retention protecting evidence | M08c |
| Q202 | Portable state export without credentials | M08c |
| Q203 | Offline research with data timestamps | M08c |
| Q204 | Alembic checksums, locks, drift, up/down and restore tests | M02a |
| Q205 | Deduplicate immutable inputs and regenerate disposable results | M02b |
| Q206 | Market provider priorities, coverage and lineage | M07a |
| Q207 | Free baseline, optional costed upgrades | M07a |
| Q208 | Tiered discovery and enrichment | M07a |
| Q209 | Underlying stocks for research only | M07a |
| Q210 | Stable IDs and dated symbol mappings | M07a |
| Q211 | Progressive eligible daily backfill | M07b |
| Q212 | Daily default, justified intraday granularity | M07b |
| Q213 | Adaptive streams and polling | M07b |
| Q214 | Compare timestamps and venue coverage | M07b |
| Q215 | Raw prices and versioned adjustments | M07b |
| Q216 | Classify gaps and flag synthetic data | M07b |
| Q217 | Explicit historical proxies | M07b |
| Q218 | Dated holdings and disclosure coverage | M07c |
| Q219 | Recursive exposure with cycle detection | M07c |
| Q220 | Generate candidates by exposure and eligibility | M15a |
| Q221 | Reusable scores across liquidity, overlap and risk | M15a |
| Q222 | Symmetric metrics plus directional suitability | M15a |
| Q223 | Daily incremental refresh and full checks | M15a |
| Q224 | Separate discovery from activation | M15a |
| Q225 | Portfolio-specific ranking | M15a |
| Q226 | Configurable economic series | M07c |
| Q227 | Historical vintages and latest revisions | M07c |
| Q228 | Yield curves, spreads and financing data | M07c |
| Q229 | Use maintained exchange libraries, separate settlement, bank and exceptional dates | M07a |
| Q230 | Unified configurable event calendar | M07a |
| Q231 | Reusable ingestion pipelines | M07b |
| Q232 | Preserve conflicting observations | M07b |
| Q233 | Explain coverage and downstream impact | M07b |
| Q234 | Idempotent checkpointed fetching | M07b |
| Q235 | Immutable datasets with content hashes | M07b |
| Q236 | Reversible overrides with reasons | M07b |
| Q237 | Quarantine incompatible schema changes | M07b |
| Q238 | Enforce data retention and export rights | M07b |
| Q239 | Searchable ETF explorer | M15a |
| Q240 | Initial daily prices, selected holdings and comparison coverage | M07c, M15a |
| Q241 | Share production engine with historical replay | M18a |
| Q242 | Evaluate libraries, retain accounting semantics | M18a |
| Q243 | Rolling and walk-forward validation | M18a |
| Q244 | Start from arbitrary portfolio snapshots | M18a |
| Q245 | Irregular and probabilistic cash flows | M18a, M18b |
| Q246 | Compare matched contributions | M18a, M18b |
| Q247 | Fidelity profiles from screening to fault injection | M18a, M18b |
| Q248 | Enforce point-in-time access, reject future data | M18a, M18b |
| Q249 | Track survivorship coverage | M18a, M18b |
| Q250 | Replay altered decisions | M18a, M18b |
| Q251 | Bootstrap, fat tails and stochastic models | M19a |
| Q252 | Integrated personal and market simulation | M19a |
| Q253 | Convergence, budgets and incremental runs | M19a |
| Q254 | Seeds independent of threads and worker allocation | M19a |
| Q255 | Paired paths with independent validation | M19a |
| Q256 | Wealth, goal, tail and funding distributions | M19a |
| Q257 | Typed strategy schemas generate controls | M05b, M19b |
| Q258 | Pluggable grid, random and adaptive search | M19b |
| Q259 | Pareto and weighted objectives | M19b |
| Q260 | Out-of-sample robustness and selection bias controls | M19b |
| Q261 | Paired significance and economic thresholds | M19b |
| Q262 | Rank after costs, robustness and complexity | M19b |
| Q263 | Prefer simple equivalent results | M19b |
| Q264 | Declarative strategies, native core and isolated Python research | M19b |
| Q265 | Automatically validate changed decision inputs | M19b |
| Q266 | Immutable experiment registry | M19b |
| Q267 | Incremental competing evaluations | M20a |
| Q268 | Resource-aware candidate pools | M20a |
| Q269 | Bounded exploration. Future AI may propose declarative hypotheses only, never compute financial results | M20a, M26b |
| Q270 | Continuous virtual alternatives | M18b, M20a |
| Q271 | Detect degradation without live replacement | M20a |
| Q272 | Local Rust parallel jobs, pluggable distribution later | M19a, M26a |
| Q273 | Adaptive CPU, memory and disk budgets | M19a, M26a |
| Q274 | Reduce research under pressure | M19a, M26a |
| Q275 | Partition reproducibly | M19a, M26a |
| Q276 | Resume incomplete work, deduplicate results | M19a, M26a |
| Q277 | Cache by relevant inputs and versions | M19a, M26a |
| Q278 | Profile before GPU work | M19a, M26a |
| Q279 | Single host first, remote optional and low priority | M19a, M26a |
| Q280 | Progress, pause, cancel and estimates | M19a, M19b, M26a |
| Q281 | Benchmark regression thresholds | M19a, M19b, M26a |
| Q282 | Initial replay, Monte Carlo, sweeps and restart | M19a, M19b, M26a |
| Q283 | Calibrate to detected container quotas, assume intermittent workers | M19a, M26a |
| Q284 | Primary host specifications deferred | M00c |
| Q285 | Configurable wealth and operational dashboards | M13a |
| Q286 | Evaluate after-tax goal progress and decision effectiveness | M13a |
| Q287 | Modular metrics with formulas | M13a |
| Q288 | Deterministic narrative and drill-down | M13a |
| Q289 | Compare feature-disabled twins | M13a, M18b |
| Q290 | Decision counterfactuals and uncertainty | M13a, M18b |
| Q291 | Arbitrary projection horizons | M25a |
| Q292 | Retirement accumulation and withdrawals | M25a |
| Q293 | Financial independence scenarios | M25a |
| Q294 | Category-based future spending | M25a |
| Q295 | Salary, variable pay and contribution forecasts | M25a |
| Q296 | Uncertain income, no compulsory deposits | M11a, M25a |
| Q297 | Optional take-home projections | M25a |
| Q298 | Account contribution planning | M25a |
| Q299 | Finite goals such as a five-year purchase, optimize spendable cash at deadline | M25a |
| Q300 | Optional property equity and debt | M25a |
| Q301 | Geographic comparisons | M25a |
| Q302 | Real purchasing power by currency | M25a |
| Q303 | Inflation scenarios | M25a |
| Q304 | Goal priorities and flexible deadlines | M25a |
| Q305 | Trade-offs between goals | M25a |
| Q306 | Solve for savings or retirement age | M25a |
| Q307 | Rank explainable recommendations | M25b |
| Q308 | Track deferred advice and outcomes | M25b |
| Q309 | Branch saved scenarios | M25b |
| Q310 | Net worth timeline and attribution | M25b |
| Q311 | Scheduled reports | M25b |
| Q312 | Structured and printable exports | M25b |
| Q313 | Progressive technical explanations | M05b, M25b |
| Q314 | Contextual education and glossary | M05b, M25b |
| Q315 | Initial returns, benchmarks, cash flows, risk and goals | M13a, M25b |
| Q316 | React strict TypeScript SPA | M05a |
| Q317 | Vite, Orval, TanStack and reusable templates | M05a |
| Q318 | Adjustable consumer and professional density | M05a |
| Q319 | Light, dark, system and contrast | M05a |
| Q320 | Slate palette with centralized tokens | M05a |
| Q321 | Sidebar, breadcrumbs, command palette | M05a |
| Q322 | Progressive disclosure | M05a |
| Q323 | Reusable resizable dashboards | M05a, M05c |
| Q324 | Accessible default overview | M05a, M05c, M13b |
| Q325 | Self-describing widgets | M05a, M05c |
| Q326 | Persist workspaces | M05a, M05c |
| Q327 | Synchronized interactive charts | M05c |
| Q328 | Primary chart library, exceptions justified | M05c |
| Q329 | Extensible chart catalog | M05c |
| Q330 | Drill into evidence | M05c |
| Q331 | Historical mode cannot submit | M05c |
| Q332 | Resumable plain-language onboarding | M05b, M08a |
| Q333 | Explain defaults and uncertainty | M05b, M08a |
| Q334 | Interactive risk examples | M05b, M08a |
| Q335 | Versioned templates and previews | M05b, M08a |
| Q336 | Schema-driven forms and config editing | M05b, M08a |
| Q337 | Revisit onboarding sections | M05b, M08a |
| Q338 | Investment plans with before/after costs | M05c, M13b |
| Q339 | Edit or cancel and revalidate | M05c, M13b |
| Q340 | Cash withdrawal wizard without transfers | M05c, M11b, M13b |
| Q341 | Scenario builder | M05c, M17a |
| Q342 | Research workspaces | M05c |
| Q343 | Composable rules, visual editor later | M05c |
| Q344 | Operations console | M05c, M13b |
| Q345 | Environment separation | M05c, M13b |
| Q346 | Responsive and future PWA | M05a |
| Q347 | Mobile parity where practical | M05a |
| Q348 | Target WCAG 2.2 AA | M05a |
| Q349 | Mask personal data | M05a |
| Q350 | Scoped global search | M05a |
| Q351 | Keyboard operation | M05a |
| Q352 | US English with localization support | M05a |
| Q353 | Portable preferences | M05a |
| Q354 | Polling and invalidation first, streaming later | M05a |
| Q355 | Isolated demo environment later | M05a |
| Q356 | Component, browser, accessibility and visual tests | M05a |
| Q357 | OpenAPI to Orval with CI drift checks | M05a |
| Q358 | Full research, tax and planning UI eventually, delivered in slices | M05c |
| Q359 | Original design | M05c |
| Q360 | Compose with shared backend image | M00b |
| Q361 | Runnable services for API, workers, scheduling, migrations and UI | M00b |
| Q362 | Typed deployment profiles | M00b |
| Q363 | Dependency-aware Compose profiles | M00b |
| Q364 | Linux AMD64 and ARM64 build targets | M00b, M00c |
| Q365 | Database volume plus configurable file mounts | M00b, M00c, M23b |
| Q366 | Startup validation and reconciliation | M00c, M23b |
| Q367 | Auto-resume only safe work | M00c, M23b |
| Q368 | Responsive web first | M00c, M23b |
| Q369 | Self-hosted Temporal | M00b, M04a |
| Q370 | Calendar, trigger and dependency schedules | M04a, M04b |
| Q371 | Per-task missed-run rules | M04a, M04b |
| Q372 | Reserve capacity for critical work | M04a, M04b |
| Q373 | Typed versioned durable payloads | M04a, M04b |
| Q374 | Dependency graphs | M04a, M04b |
| Q375 | Skip unchanged work | M04a, M04b |
| Q376 | Schedule previews and edits | M04a, M04b |
| Q377 | Persistent state machines | M04a, M04b |
| Q378 | Bounded retry by operation | M04c |
| Q379 | Classify unresolved failures | M04c |
| Q380 | Layered health and execution readiness assumed | M04c, M23c |
| Q381 | Block effects when persistence fails | M04c |
| Q382 | Protect disk headroom | M04c |
| Q383 | Pause research under memory pressure | M04c |
| Q384 | Graceful draining and checkpoints | M04c |
| Q385 | Clock drift protection | M04b, M04c |
| Q386 | Encrypted configurable backups | M23b |
| Q387 | Independent destinations including optional Google Drive | M23b |
| Q388 | Tiered recovery point targets and optional WAL | M23b |
| Q389 | Restore integrity before analytics | M23b |
| Q390 | Isolated automated restore drills | M23b |
| Q391 | PostgreSQL point-in-time option | M23b |
| Q392 | Reconcile before reactivation | M23b |
| Q393 | Single production owner during host migration | M23b |
| Q394 | Versioned local multiarch builds | M23b |
| Q395 | Explicit production deployment approval | M23b |
| Q396 | Drain before schema upgrades | M23b |
| Q397 | Compatible rollback or verified restore | M23b |
| Q398 | Isolated environment data and credentials | M23b |
| Q399 | Maintenance workspace | M23b |
| Q400 | Validated restart and recovery release gate | M00c, M23b |
| Q401 | Private network remote access | M23a |
| Q402 | Localhost then private network | M23a |
| Q403 | Local-only unauthenticated initially, optional admin password | M23a |
| Q404 | Passkeys and TOTP later | M23a |
| Q405 | No external identity dependency | M23a |
| Q406 | Secure initial administrator bootstrap when enabled | M23a |
| Q407 | One owner, no role administration | M08a, M23a |
| Q408 | Household ownership relations with visibility controls | M08a, M23a |
| Q409 | Reauthenticate sensitive actions | M23a |
| Q410 | Revocable sessions | M23a |
| Q411 | Offline recovery | M23a |
| Q412 | Encrypted vault with external key | M23a |
| Q413 | Independent host key recovery | M23a |
| Q414 | Only authorized services access secrets | M23a |
| Q415 | Validate rotation and revocation | M23a |
| Q416 | Separate credentials by environment | M22a, M23a |
| Q417 | Pluggable secrets, local first | M23a |
| Q418 | Allowlisted logs | M23a |
| Q419 | Opaque workflow references | M23a |
| Q420 | Layered protection | M23a |
| Q421 | Default exclude credentials, explicit separate encryption optional | M23a |
| Q422 | PostHog sole external telemetry | M23a |
| Q423 | Synthetic development data | M23a |
| Q424 | Controlled exports | M23a |
| Q425 | Cache static assets only | M23a |
| Q426 | Private internal services | M23a |
| Q427 | Administrative UI private and optional | M23a |
| Q428 | Restricted remote workers | M23a, M26a |
| Q429 | Revocable machine identities | M23a, M26a |
| Q430 | Isolate research and execution | M23a, M26a |
| Q431 | Isolated reviewed plugins | M23a, M26b |
| Q432 | CI supply-chain and privacy checks | M23a |
| Q433 | GitHub Dependabot upgrades | M23a |
| Q434 | Append-only security audit | M23a |
| Q435 | Periodic security checks | M23a |
| Q436 | Persistent lockdown | M23a |
| Q437 | Threat model and runbooks | M23a |
| Q438 | Security gate before real data | M23a |
| Q439 | Optional integrations, no required subscriptions (assumed) | M04c |
| Q440 | Sanitized workflow and usage metadata | M23c |
| Q441 | PostHog Cloud optional | M23c |
| Q442 | No financial values in telemetry | M23c |
| Q443 | Replay off, demo-only future option | M23c |
| Q444 | Bounded delivery without blocking | M23c |
| Q445 | Structured redacted logs | M23c |
| Q446 | Correlation across decisions and records | M23c |
| Q447 | Local operational history | M23c |
| Q448 | Expandable diagnostics | M23c |
| Q449 | Worker throughput and memory metrics | M23c |
| Q450 | Inspect formulas and versions | M23c |
| Q451 | Actionable errors | M23c |
| Q452 | Dashboard and optional notifications | M23c |
| Q453 | Email first, future push and webhooks | M23c |
| Q454 | Configurable alerts | M23c |
| Q455 | Privacy-safe deep links | M23c |
| Q456 | Deduplicate alerts and respect quiet hours | M23c |
| Q457 | Interactive external actions very low priority, emergency stop in dashboard | M23c |
| Q458 | Repeatable scheduled report templates | M23c |
| Q459 | Routine digest with unresolved issues | M23c |
| Q460 | Severity, impact and escalation | M23c |
| Q461 | Safe bounded remediation | M23c |
| Q462 | Group recurring incidents | M23c |
| Q463 | Optional PostHog missing-heartbeat email | M23c |
| Q464 | Simple sanitized solo-user diagnostics | M23c |
| Q465 | Reproducible anomaly detection | M23c |
| Q466 | Scheduled health summaries | M23c |
| Q467 | Foundational health and privacy checks | M23c |
| Q468 | Optional Bitwarden machine secrets, GitHub and Tailscale | M23c |
| Q469 | Monorepo, stable Make commands, benchmark before Bazel | M00a |
| Q470 | Cargo workspace by meaningful boundaries | M00a |
| Q471 | Modular Python package | M00a |
| Q472 | Pragmatic domain ports and adapters | M00a |
| Q473 | Constructor injection | M00a |
| Q474 | PyO3, batch heavy workloads | M00a |
| Q475 | Typed binding contract tests | M00a, M01a |
| Q476 | Validated types and explicit transitions | M00a, M01a |
| Q477 | Stable error codes and remediation | M00a |
| Q478 | Versioned REST commands | M00a |
| Q479 | Synchronous reads, durable jobs for long work | M00a |
| Q480 | Controlled API compatibility | M00a |
| Q481 | Domain repositories and transactions | M00a, M02a |
| Q482 | Outbox for reliable consequential dispatch | M00a, M02c |
| Q483 | Targeted caches, no mandatory Redis | M00a |
| Q484 | Layered typed settings | M00a |
| Q485 | TOML templates | M00a |
| Q486 | Reload by impact | M00a |
| Q487 | No feature flags, isolated environments | M00a |
| Q488 | Same engine for production and simulation | M00a |
| Q489 | Injected clocks | M00a, M01b |
| Q490 | Typed internal IDs, stable deduplication | M00a, M01b |
| Q491 | Decimal strings with currency and precision | M00a, M01a |
| Q492 | Library selection criteria | M00a |
| Q493 | Replay SDK fixtures before upgrades | M00a |
| Q494 | pnpm | M00a |
| Q495 | Make entrypoints | M00a |
| Q496 | Lifecycle automation | M00a |
| Q497 | Native and container development | M00a |
| Q498 | Incremental builds and timing | M00a |
| Q499 | Minimal infrastructure | M00a |
| Q500 | Lightweight ADRs | M00a |
| Q501 | Red, green, refactor behavioral changes | M00d |
| Q502 | Reproduce defects and retain regression | M00d |
| Q503 | Layered independently runnable suites | M00d |
| Q504 | Risk-weighted line and branch coverage | M00d |
| Q505 | Check changed lines and regressions | M00d |
| Q506 | Block actionable first-party warnings | M00d |
| Q507 | Explicit boundaries and no uncontrolled Any | M00d |
| Q508 | Strict TypeScript and exhaustive narrowing | M00d |
| Q509 | Strict Rust, checked arithmetic and no uncontrolled panics | M00d |
| Q510 | Forbid unsafe in financial crates | M00d |
| Q511 | Enforce imports and contracts | M00d |
| Q512 | Reuse shared implementations without premature abstraction | M00d |
| Q513 | Scheduled mutation tests | M00d |
| Q514 | Property tests for invariants | M00d |
| Q515 | Independent financial reference datasets | M00d |
| Q516 | Adversarial numerical and ledger cases | M00d |
| Q517 | Mandatory future perturbation and availability tests | M01b, M18a, M00d |
| Q518 | Shared typed cross-language fixtures | M00d |
| Q519 | Real migration and restoration tests | M02a, M00d |
| Q520 | Isolated units plus real infrastructure | M00d |
| Q521 | External credentials excluded from ordinary CI | M12a, M00d |
| Q522 | Workflow replay, time control and failure tests | M04a, M00d |
| Q523 | Deterministic fault injection | M06b, M00d |
| Q524 | Restart at external-effect boundaries | M06b, M00d |
| Q525 | Regenerate OpenAPI and Orval, fail on drift | M00a, M00d |
| Q526 | Commit schema and generated clients | M00a, M00d |
| Q527 | Behavior, accessibility and visual regression | M05a, M00d |
| Q528 | Chromium first, broader scheduled matrix | M05a, M00d |
| Q529 | Design token and theme checks | M05a, M00d |
| Q530 | Tiered fast and full verification | M00d |
| Q531 | Affected checks on push and full release validation | M00d |
| Q532 | GitHub workflows invoke Make | M00d |
| Q533 | Fast local hooks and authoritative CI | M00d |
| Q534 | Preserve flaky failure evidence | M00d |
| Q535 | Controlled benchmark gates | M00d |
| Q536 | Authoritative agent instructions | M00d |
| Q537 | Focused nested instructions | M00d |
| Q538 | Keep feature evidence current | M00d |
| Q539 | Investigate existing code first | M00d |
| Q540 | Scope discipline and unrelated backlog | M00d |
| Q541 | Diagnose failures before changing tests | M00d |
| Q542 | Narrow justified exceptions only | M00d |
| Q543 | Acceptance, evidence, review and limitations | M00d |
| Q544 | Structured progress registry | M00d |
| Q545 | Canonical TOML generates roadmap | M00d |
| Q546 | Executable nonfinancial scaffold and roadmap | M00a, M00c |
| Q547 | No investment calculation at scaffold stage | M00a |
| Q548 | Empty UI shell | M00a |
| Q549 | Visible disabled planned modules | M00a |
| Q550 | Real persistence and representative migration | M00b |
| Q551 | Durable idempotent system check | M00b |
| Q552 | Pinned SDKs and placeholders only | M00b |
| Q553 | Loopback boundary | M00b |
| Q554 | PostHog configuration only | M00b |
| Q555 | Usable end-to-end local and paper first release | M12a, M13b |
| Q556 | Correctness and simulation before advanced research | M13b |
| Q557 | Vertical slices | M13b |
| Q558 | Milestones with independently testable features | M00d |
| Q559 | Complete long-term coverage | M00d |
| Q560 | Explicit deferred backlog | M00d |
| Q561 | Dependency graph and eligible tasks | M00d |
| Q562 | Prioritize prerequisites and user value | M00d |
| Q563 | P0 to P4 | M00d |
| Q564 | Relative complexity only | M00d |
| Q565 | Explicit release gates | M24a |
| Q566 | Authorization and evidence before live | M24a |
| Q567 | Configurable validation evidence | M24a |
| Q568 | Activate live capabilities progressively | M24a |
| Q569 | Parallel development tracks | M00d |
| Q570 | Generated progress and dependency reports | M00d |
| Q571 | Agents can continue eligible work | M00d |
| Q572 | Prevent drift with requirements and gates | M00d |
| Q573 | Templates and reference implementations | M00d |
| Q574 | Development version 0.1.0 | M00a, M00e |
| Q575 | Archive plus documentation and handoff | M00a, M00e |
| Q576 | Public-compatible, strategies and secrets excluded | M00a, M00e |
| Q577 | No commercial platform features | M00a, M00e |
| Q578 | Layered documentation | M00a, M00e |
| Q579 | Sanitized decision register | M00d, M00e |
| Q580 | Personal finance identity | M00a, M00e |
| Q581 | Maxfolio | M00a, M00e |
| Q582 | Descriptive subtitle | M00a, M00e |
| Q583 | PolyForm Noncommercial 1.0.0 | M00a, M00e |
| Q584 | External private storage | M00a, M00e |
| Q585 | Independent optional strategy Git directory | M00a, M00e |
| Q586 | Separate private companion | M00a, M00e |
| Q587 | Public README | M00a, M00e |
| Q588 | Lightweight contribution policy | M00a, M00e |
| Q589 | GitHub issue and PR templates | M00a, M00e |
| Q590 | Attribution superseded by Q599 | M00a, M00e |
| Q591 | Consistent Maxfolio identifiers | M00a, M00e |
| Q592 | Owner initializes Git, no history | M00a, M00e |
| Q593 | Reusable agent prompts | M00a, M00e |
| Q594 | Project context index | M00a, M00e |
| Q595 | Check naming overlap, internal packages only | M00a, M00e |
| Q596 | Maxfolio confirmed | M00a, M00e |
| Q597 | Standard license permits noncommercial derivatives | M00a, M00e |
| Q598 | Issues first, code requires terms | M00a, M00e |
| Q599 | Max Nussbaum as original copyright holder | M00a, M00e |
| Q600 | Independently configure strategy, portfolio, analytics, risk, research, signal and execution cadence, automation, capital, instruments, leverage and compute | M01d |
| Q601 | Support institutional-style analytics on low-turnover portfolios without operational bloat | M01d |
| Q602 | Treat doing nothing as a first-class, explainable, auditable and reproducible decision | M01d |
| Q603 | Support configurable intraday systematic investing where permitted; never target latency-sensitive HFT | M04d |
| Q604 | Model Owner -> Portfolio -> Strategy Sleeve -> Strategy Instance hierarchy separately from physical brokerage accounts | M01d |
| Q605 | Default to a single hidden 100%-capital sleeve so simple passive users need not configure sleeves | M09a, M01d, M30a |
| Q606 | Allow multiple strategy sleeves in one physical brokerage account and future cross-account sleeves | M01d |
| Q607 | Separate sleeve capital allocation from sleeve risk budget; small capital never confers unbounded risk or borrowing | M01d |
| Q608 | Independently configure sleeve risk, exposure, concentration, liquidity, leverage, shorting, cash, schedule, drift, cost, tax and benchmark parameters | M01d |
| Q609 | Independently configure sleeve model version, data requirements, compute budget, emergency shutdown, approvals and execution mode | M01d |
| Q610 | Keep personal ETF tickers, allocations and employer policies outside the public repository | M09a, M01d |
| Q611 | Require all strategy instances to emit proposed decisions through a single provider-agnostic interface; strategies never submit broker orders directly | M09b, M01d |
| Q612 | Execute the 17-stage centralized decision pipeline from state snapshot through sleeve/portfolio construction, conflict resolution, netting, tax lot selection, compliance/risk veto, approval, execution, reconciliation and attribution | M09b, M27b |
| Q613 | Grant the centralized portfolio risk engine ultimate veto authority across sleeve and aggregate portfolio risk | M09b, M10a, M27b |
| Q614 | Validate aggregate correlated exposures, overlapping ETF look-through holdings, liquidity, margin and concentration before execution | M09b, M27b |
| Q615 | Maintain consistent financial state across partial fills, rejections, cancellations, restarts and concurrent strategy evaluations | M09b, M27b |
| Q616 | Persist deterministic conflict-resolution precedence: risk, compliance, cash reservations and explicit withdrawals override discretionary strategy objectives | M09b, M10a, M27b |
| Q617 | Maintain virtual sleeve positions, cash, capital transfers, shared reservations and cost, fee, dividend, interest, margin and corporate-action attribution | M03c, M27b |
| Q618 | Distinguish internal sleeve transfers from economic P&L, external cash flows and actual brokerage transactions | M03c, M27b |
| Q619 | Ensure virtual accounting never fabricates spendable cash, duplicate positions, fictitious tax lots or synthetic taxable events | M03c, M27b |
| Q620 | Define deterministic allocation policies before execution for netted orders, partial fills and shared cash or margin contention | M03c, M27b |
| Q621 | Handle opposing buy/sell intentions, overlapping instrument requests and cross-strategy wash-sale conflicts deterministically | M09b, M27b |
| Q622 | Handle sleeve disablement with open holdings, model replacement with open orders and external manual trades without corrupting state | M27b |
| Q623 | Support historical virtual ownership reconstruction reconciled against authoritative physical brokerage balances | M03c, M27b |
| Q624 | Support 10 independent per-strategy execution modes: disabled, backtest, replay, research, local simulation, broker paper, live shadow, recommendation-only, approval-live and automated-live | M04d |
| Q625 | Run multiple strategies concurrently in distinct environments with zero bleed from research or simulation into live state, reservations or permissions | M04d |
| Q626 | Version strategy definitions, templates, instances, immutable config snapshots, model versions, experiments, validation reports, approvals and deployments | M27a |
| Q627 | Support deterministic promotion, demotion, rollback, retirement, emergency suspension and controlled capital ramp-up and ramp-down | M27a |
| Q628 | Require explicit operator authorization and documented validation evidence before live promotion or capital expansion | M24a, M27a |
| Q629 | Reproduce any historical decision from exact strategy version, parameters, data availability vintage, configuration and execution assumptions | M18a, M27a |
| Q630 | Establish a generic configurable three-fund passive portfolio as canonical reference strategy and permanent baseline benchmark | M09a, M29a |
| Q631 | Support strategic passive family: fixed-weight, three-fund, target-date, glide paths, goal-based, liability-aware, tax-aware and ETF direct-indexing approximations | M09a, M32a |
| Q632 | Support risk-based allocation family: volatility targeting, inverse volatility, risk parity, ERC, min-variance, max diversification, HRP, expected-shortfall, drawdown-aware and robust optimization | M32a |
| Q633 | Support systematic and tactical family: time-series and cross-sectional momentum, trend following, mean reversion, factor/sector rotation, regime-dependent, statistical relative value, multi-factor and ensembles | M32b |
| Q634 | Support volatility research family: realized vol forecasting, vol regimes, VRP, term structure, vol carry, ETF vol exposure, vol relative value, IV vs RV, delta-hedged vol, dispersion and vol arbitrage | M33a |
| Q635 | Distinguish ETF-compatible strategies from strategies requiring options, futures, short selling or leverage; keep advanced derivatives research-only initially | M28a, M33a |
| Q636 | Never assume an ETF wrapper guarantees compliance, suitability, liquidity or risk equivalence | M28a, M33a |
| Q637 | Keep instrument architecture capability-driven across ETFs, equities, cash equivalents, fixed income, mutual funds, options, futures and other approved instruments without speculative derivatives code | M01d, M28a |
| Q638 | Require every strategy to declare required capabilities, instrument types, market data, execution features and risk models | M01d, M28a |
| Q639 | Validate strategy capabilities against broker, account permissions, user config, employer compliance, data, risk models and environment; fail closed on mismatch | M10a, M24a, M28a |
| Q640 | Support static, rules-based and optional dynamic capital allocation across strategies | M31a |
| Q641 | Optimize inter-strategy weights over configurable return, after-tax, risk, tail dependence, stress correlation, liquidity, margin, cost, tax, uncertainty, goal and capacity criteria | M31a |
| Q642 | Prevent naive performance chasing with allocation bounds, turnover limits, minimum evaluation periods, uncertainty treatment and promotion controls | M31a |
| Q643 | Keep dynamic strategy allocation optional, independently gated and off by default | M31a |
| Q644 | Extend research engine with nested validation, parameter stability, delisted and point-in-time universes, slippage and market impact, forced-liquidation simulation and overfitting controls | M18a, M32b, M33a |
| Q645 | Support 9-level attribution across total portfolio, physical account, sleeve, strategy instance, model version, asset class, instrument, factor exposure and individual decision | M29a |
| Q646 | Provide configurable risk, return and drag metrics (TWR, MWR, CAGR, vol, Sharpe, Sortino, Calmar, IR, tracking error, max DD, ES, VaR, beta, alpha, turnover, tax/tx/financing drag, MCTR, MCAR) | M29a |
| Q647 | Document metric conventions, assumptions and limitations while surfacing both technical outputs and plain-language explanations | M29a |
| Q648 | Compare all active and research strategies against the passive reference baseline under identical cash flows and assumptions | M29a, M32a, M32b |
| Q649 | Provide progressively disclosed Simple and Advanced portfolio dashboards so passive users never face unnecessary quantitative complexity | M30a |
| Q650 | Provide strategy library, configuration wizard, sleeve, capital and risk-budget editors, strategy comparison, correlation heatmaps and stress-testing dashboards | M30a |
| Q651 | Provide research explorer, champion/challenger views, lifecycle controls, live-vs-simulated comparisons, decision explanations and order-conflict visualization | M30a |
| Q652 | Provide per-strategy emergency suspension alongside global emergency shutdown controls | M27a, M30a |
| Q653 | Enforce live-workload isolation, research prioritization, checkpointing, incremental recalculation and experiment caching on modest self-hosted hardware | M04d |
| Q654 | Produce a single consolidated top-level portfolio risk, tax-risk and look-through exposure report from one immutable point-in-time snapshot across all sleeves and accounts including authorized read-only external and household accounts | M29b |
| Q655 | Unify look-through exposures (asset class, sector, geography, currency, factor and single-issuer concentration across overlapping ETFs) with market and tail risk (volatility, VaR, ES, drawdown, stress correlation, reverse-stress first failure and sleeve MCTR) | M29b |
| Q656 | Unify consolidated tax-risk indicators (embedded ST/LT unrealized gains, deferred tax liability, after-liquidation wealth, tax lock-in and transition cost, active cross-sleeve/household 30-day wash-sale windows, missing-basis exposure and tax drag) with liquidity, cash-reserve and financing headroom | M29b |
| Q657 | Surface cross-domain conflicts such as concentrated high-gain positions or de-risking trades constrained by active wash-sale windows with drill-down to exact sleeve, physical account and tax lot | M29b |
| Q658 | Expose the consolidated report in both Simple and Advanced UI views and as a reproducible, versioned, scheduled and exportable artifact with plain-language summaries and technical drill-down | M29b |
| Q659 | Define extensible domain rules and catalogs (tax jurisdictions/brackets/rates, compliance/preclearance policies, strategy templates, provider capability templates, stress scenarios and planning presets) as declarative, versioned, schema-validated data files (TOML preferred, JSON/YAML where appropriate) rather than hardcoded logic | M14a, M17a, M01d, M28a |
| Q660 | Require every declarative rule pack to declare schema version, effective date range, source/provenance metadata and content hash, and fail closed on unknown fields, overlapping or ambiguous effective dates or schema errors | M14a, M17a, M01d, M28a |
| Q661 | Keep declarative rule packs strictly data-only (never arbitrary executable code or untrusted evaluation); execute all financial calculations deterministically inside the typed Rust core with pinned rule-pack hashes recorded on every decision and report | M14a, M17a, M01d, M28a |
| Q662 | Separate public generic and synthetic rule templates inside this repository from private personal rule packs (employer policies, personal allocations, tax profiles) stored outside Git | M01d, M28a |
| Q663 | Define investment strategies themselves in a declarative, versioned, schema-validated Strategy DSL (TOML preferred; JSON/YAML supported) composing universe selectors, capability declarations, typed signal operators, weighting/construction blocks, sleeve risk/capital budgets, rebalance triggers and tax/cost preferences | M09a, M01d, M32a, M32b |
| Q664 | Keep the Strategy DSL strictly data-only (never embedded scripts or arbitrary code evaluation); compile DSL definitions into a typed deterministic IR/AST executed inside the Rust core with fail-closed schema, type and capability validation | M09a, M01d, M32a, M32b |
| Q665 | Expose reviewed, deterministic Rust mathematical primitives and signal/weighting operators to the Strategy DSL so new passive, risk-based, systematic, tactical and ensemble strategies are authored as declarative files rather than custom orchestration code | M09a, M01d, M32a, M32b |
| Q666 | Use Strategy DSL documents with pinned content hashes as the canonical interchange format for UI form/visual-editor generation, parameter sweeps, immutable experiment manifests, isolated AI hypothesis proposals and external private strategy repositories | M09a, M26b, M01d |
| Q667 | Apply bounded model checking (Kani) to critical pure Rust accounting, rounding, reservation, risk and fail-closed authorization and capability guards to verify panic-freedom, overflow-freedom and invariants | M03a, M03b, M03c, M09b, M10a, M10b, M14a, M14b, M16a, M00d, M00h, M28a, M27b |
| Q668 | Model high-stakes protocols and state machines (atomic outbox commit/redelivery, lease recovery/fencing, durable order graphs, execution-mode isolation, strategy promotion/live gates and multi-strategy conflict resolution) in TLA+ or Quint | M02c, M04a, M10b, M24a, M00d, M04d, M27a, M27b |
| Q669 | Evaluate optional post-stabilization unbounded deductive verification (Verus) for small, rarely-changed critical Rust modules such as double-entry ledger conservation, virtual-to-physical allocation and fail-closed authorization/capability gates | M03a, M03c, M10a, M00d, M00g, M28a |
| Q670 | Apply mutation testing (cargo-mutants and mutmut) to critical arithmetic, accounting, wash-sale, risk-veto and compliance-gate logic to verify test suite fault detection beyond line and branch coverage | M03a, M14b, M16a, M00d, M00f, M28a |
| Q671 | Maintain differential tests comparing native Rust accounting, projection replay, virtual allocation and tax-lot outputs against an independent pure-Python decimal.Decimal reference oracle to catch shared specification bugs and precision loss | M03a, M03b, M03c, M14a, M00d |
| Q672 | Run coverage-guided fuzzing (cargo-fuzz and Hypothesis) on untrusted and declarative parsing boundaries including versioned rule packs, Strategy DSL inputs, broker payloads and historical account imports | M08c, M14a, M00d, M00f, M28a |
| Q673 | Use seeded deterministic simulation testing (DST) for fault-injected broker and workflow boundaries, verify serialized Temporal workflow history replay in CI, and audit dependencies with cargo-deny, cargo-audit, pip-audit and pnpm audit | M04a, M06b, M10b, M00d, M27a |
| Q674 | Use metamorphic and invariant-only tests (scaling, permutation, conservation and zero-allocation invariance) for analytics, risk tails, attribution and optimization where closed-form expected outputs are unavailable | M16a, M00d, M29a, M31a |
