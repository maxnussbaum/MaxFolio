# Maxfolio · Feature index

See ROADMAP.md for acceptance tests. Dependencies govern eligibility.

| ID | Work | Priority | State | Issue | Epics | Depends on |
|---|---|---|---|---|---|---|
| M00a | Rebuild the local contract | P0 | verified-local | #14 | — | — |
| M00b | Prove nonfinancial connectivity | P0 | verified-local | #15 | — | — |
| M00c | Verify clean Compose startup | P0 | complete | #16 | — | — |
| M00d | Enforce engineering gates | P0 | verified-local | #17 | — | M00a |
| M00e | Maintain contributor-facing documentation | P0 | verified-local | #18 | — | M00a |
| M00f | Wire cargo-fuzz and mutmut verification gates | P1 | verified-local | #119 | — | M00d, M01d |
| M00g | Prove critical Rust invariants with Verus | P2 | planned | #120 | — | M03a, M03c, M10a, M28a |
| M00h | Verify Kani nightly proofs and expand harnesses | P1 | complete | #121 | — | M00d, M03a |
| M01a | Enforce units and precision | P0 | complete | #19 | E01 | M00a |
| M01b | Version clocks and identities | P0 | complete | #20 | E01 | M01a |
| M01c | Model immutable portfolio snapshots | P0 | complete | #21 | E01 | M01a |
| M01d | Model strategy sleeves, capabilities and decisions | P0 | verified-local | #78 | E01 | M01c |
| M02a | Protect migration history | P0 | complete | #22 | E02 | M00a |
| M02b | Version observations and corrections | P0 | complete | #23 | E02 | M02a, M01b |
| M02c | Commit outcomes and outbox atomically | P0 | verified-local | #24 | E02 | M02b |
| M03a | Post balanced journal entries | P0 | verified-local | #25 | E02 | M02b, M01c |
| M03b | Rebuild position and lot projections | P0 | verified-local | #26 | E02 | M03a |
| M03c | Allocate virtual ownership | P0 | verified-local | #27 | E02 | M03b |
| M03d | Reconcile externally initiated changes | P0 | verified-local | #28 | E02 | M03b |
| M04a | Recover execution ownership | P0 | verified-local | #29 | E05 | M02c |
| M04b | Schedule work by policy | P0 | verified-local | #30 | E05, E14 | M04a |
| M04c | Handle degraded service | P0 | verified-local | #31 | E05 | M04a |
| M04d | Isolate strategy execution modes and compute | P0 | verified-local | #79 | E05, E14 | M04c, M01d |
| M05a | Build shared component primitives | P1 | verified-local | #32 | E13 | M00a |
| M05b | Build configuration and explanation controls | P1 | verified-local | #33 | E13 | M05a |
| M05c | Add shared charts and saved workspaces | P1 | verified-local | #34 | E13 | M05a |
| M06a | Simulate a brokerage locally | P1 | verified-local | #35 | E03 | M03b, M04a |
| M06b | Exercise failures at every boundary | P1 | verified-local | #36 | E03 | M06a |
| M07a | Build instrument master and calendars | P1 | verified-local | #37 | E07 | M02b |
| M07b | Ingest versioned price histories | P1 | verified-local | #38 | E07 | M07a |
| M07c | Load holdings and macro vintages | P1 | verified-local | #39 | E07 | M07b |
| M08a | Onboard manual and direct accounts | P1 | verified-local | #40 | E12 | M03d, M05b, M07a |
| M08b | Validate provider policies | P1 | verified-local | #41 | E12 | M08a |
| M08c | Migrate historical accounts | P1 | planned | #42 | E12 | M08a |
| M09a | Compile allocation trees | P1 | verified-local | #43 | E06 | M01c, M05b, M07a, M01d |
| M09b | Consolidate intentions | P1 | verified-local | #44 | E03 | M09a, M03c |
| M10a | Authorize immutable plans | P1 | verified-local | #45 | E03 | M06b, M08b, M09b, M28a |
| M10b | Coordinate durable order graphs | P1 | verified-local | #46 | E03 | M10a |
| M11a | Invest an irregular deposit | P1 | verified-local | #47 | E03 | M10b |
| M11b | Raise and protect cash | P1 | planned | #48 | E03 | M11a |
| M12a | Validate isolated paper execution | P1 | planned | #49 | E05 | M11b |
| M13a | Explain returns and benchmarks | P1 | planned | #50 | E06, E08 | M03c, M05c, M07b |
| M13b | Deliver usable paper dashboard | P1 | planned | #51 | E06, E13 | M13a, M11b |
| M14a | Evaluate dated tax lots | P2 | planned | #55 | E15 | M03d, M07b |
| M14b | Coordinate loss restrictions | P2 | planned | #56 | E15 | M14a |
| M14c | Forecast tax impacts | P2 | planned | #57 | E15 | M14b, M13a |
| M15a | Rank daily ETF substitutions | P2 | planned | #58 | E15 | M07c, M14b |
| M15b | Evaluate harvesting plans | P2 | planned | #59 | E15 | M15a, M14c |
| M16a | Calculate exposures and loss tails | P2 | planned | #60 | E04 | M07c, M09a |
| M17a | Apply and reverse shocks | P2 | planned | #61 | E04 | M16a |
| M18a | Prove point-in-time isolation | P2 | planned | #62 | E07 | M06b, M07b, M09a |
| M18b | Compare strategy branches | P2 | planned | #63 | E07 | M18a, M13a |
| M19a | Run deterministic parallel paths | P2 | planned | #64 | E07, E14 | M18b, M17a |
| M19b | Search and validate strategies | P2 | planned | #65 | E07 | M19a |
| M20a | Compare active challengers | P2 | planned | #66 | E05 | M19b |
| M21a | Simulate financing and collateral | P2 | planned | #67 | E04 | M16a, M12a |
| M22a | Run shadow evaluation | P2 | planned | #68 | E05 | M08b, M10b, M23a |
| M23a | Harden owner access | P0 | verified-local | #52 | E05 | M04c, M05a |
| M23b | Restore encrypted backups | P0 | verified-local | #53 | E05 | M23a |
| M23c | Report health and incidents | P0 | verified-local | #54 | E05 | M04c |
| M24a | Gate live capabilities independently | P2 | planned | #69 | E05 | M12a, M13b, M15b, M17a, M20a, M21a, M22a, M23b, M23c, M27a, M27b, M28a |
| M25a | Plan time-limited goals | P3 | planned | #70 | E06 | M13a, M19a, M14c |
| M25b | Explain and export scenarios | P3 | planned | #71 | E06 | M25a |
| M26a | Evaluate additional compute only on evidence | P4 | planned | #72 | E14 | M19b |
| M26b | Propose bounded AI hypotheses | P4 | planned | #73 | E07 | M20a |
| M26c | Revisit optional aggregation | P4 | planned | #74 | E12 | M08b |
| M27a | Version strategy lifecycle and promotion gates | P2 | planned | #81 | E05 | M04d, M10a, M20a |
| M27b | Resolve multi-strategy conflicts and netting policies | P2 | planned | #82 | E03, E15 | M03c, M09b, M10b, M14b, M01d |
| M28a | Enforce capability-driven instrument and compliance gates | P1 | verified-local | #80 | E12 | M01d, M08b |
| M29a | Deliver multi-level performance and risk attribution | P2 | planned | #83 | E08 | M13a, M16a, M03c, M01d |
| M29b | Deliver consolidated risk, tax and exposure report | P2 | planned | #105 | E04, E08, E15 | M14c, M17a, M21a, M29a |
| M30a | Build multi-strategy UI and progressive workspaces | P2 | planned | #84 | E13 | M05c, M13b, M27a, M27b, M29a |
| M31a | Optimize inter-strategy capital allocation | P3 | planned | #85 | E09 | M19b, M20a, M27a, M29a |
| M32a | Add pluggable risk-based allocation strategies | P3 | planned | #86 | E10 | M09a, M16a, M19b, M28a |
| M32b | Add systematic and tactical strategy families | P3 | planned | #87 | E10 | M32a, M18b, M28a |
| M33a | Research volatility modeling and derivatives strategies | P4 | planned | #88 | E11 | M17a, M21a, M32b, M28a |
