# Maxfolio · Feature index

See ROADMAP.md for acceptance tests. Dependencies govern eligibility.

| ID | Work | Priority | State | Depends on |
|---|---|---|---|---|
| M00a | Rebuild the local contract | P0 | verified-local | — |
| M00b | Prove nonfinancial connectivity | P0 | verified-local | — |
| M00c | Verify clean Compose startup | P0 | planned | — |
| M00d | Enforce engineering gates | P0 | planned | M00a |
| M00e | Maintain contributor-facing documentation | P0 | planned | M00a |
| M01a | Enforce units and precision | P0 | planned | M00a |
| M01b | Version clocks and identities | P0 | planned | M01a |
| M01c | Model immutable portfolio snapshots | P0 | planned | M01a |
| M02a | Protect migration history | P0 | planned | M00a |
| M02b | Version observations and corrections | P0 | planned | M02a, M01b |
| M02c | Commit outcomes and outbox atomically | P0 | planned | M02b |
| M03a | Post balanced journal entries | P0 | planned | M02b, M01c |
| M03b | Rebuild position and lot projections | P0 | planned | M03a |
| M03c | Allocate virtual ownership | P0 | planned | M03b |
| M03d | Reconcile externally initiated changes | P0 | planned | M03b |
| M04a | Recover execution ownership | P0 | planned | M02c |
| M04b | Schedule work by policy | P0 | planned | M04a |
| M04c | Handle degraded service | P0 | planned | M04a |
| M05a | Build shared component primitives | P1 | planned | M00a |
| M05b | Build configuration and explanation controls | P1 | planned | M05a |
| M05c | Add shared charts and saved workspaces | P1 | planned | M05a |
| M06a | Simulate a brokerage locally | P1 | planned | M03b, M04a |
| M06b | Exercise failures at every boundary | P1 | planned | M06a |
| M07a | Build instrument master and calendars | P1 | planned | M02b |
| M07b | Ingest versioned price histories | P1 | planned | M07a |
| M07c | Load holdings and macro vintages | P1 | planned | M07b |
| M08a | Onboard manual and direct accounts | P1 | planned | M03d, M05b, M07a |
| M08b | Validate provider policies | P1 | planned | M08a |
| M08c | Migrate historical accounts | P1 | planned | M08a |
| M09a | Compile allocation trees | P1 | planned | M01c, M05b, M07a |
| M09b | Consolidate intentions | P1 | planned | M09a, M03c |
| M10a | Authorize immutable plans | P1 | planned | M06b, M08b, M09b |
| M10b | Coordinate durable order graphs | P1 | planned | M10a |
| M11a | Invest an irregular deposit | P1 | planned | M10b |
| M11b | Raise and protect cash | P1 | planned | M11a |
| M12a | Validate isolated paper execution | P1 | planned | M11b |
| M13a | Explain returns and benchmarks | P1 | planned | M03c, M05c, M07b |
| M13b | Deliver usable paper dashboard | P1 | planned | M13a, M11b |
| M14a | Evaluate dated tax lots | P2 | planned | M03d, M07b |
| M14b | Coordinate loss restrictions | P2 | planned | M14a |
| M14c | Forecast tax impacts | P2 | planned | M14b, M13a |
| M15a | Rank daily ETF substitutions | P2 | planned | M07c, M14b |
| M15b | Evaluate harvesting plans | P2 | planned | M15a, M14c |
| M16a | Calculate exposures and loss tails | P2 | planned | M07c, M09a |
| M17a | Apply and reverse shocks | P2 | planned | M16a |
| M18a | Prove point-in-time isolation | P2 | planned | M06b, M07b, M09a |
| M18b | Compare strategy branches | P2 | planned | M18a, M13a |
| M19a | Run deterministic parallel paths | P2 | planned | M18b, M17a |
| M19b | Search and validate strategies | P2 | planned | M19a |
| M20a | Compare active challengers | P2 | planned | M19b |
| M21a | Simulate financing and collateral | P2 | planned | M16a, M12a |
| M22a | Run shadow evaluation | P2 | planned | M08b, M10b, M23a |
| M23a | Harden owner access | P0 | planned | M04c, M05a |
| M23b | Restore encrypted backups | P0 | planned | M23a |
| M23c | Report health and incidents | P0 | planned | M04c |
| M24a | Gate live capabilities independently | P2 | planned | M12a, M13b, M15b, M17a, M20a, M21a, M22a, M23b, M23c |
| M25a | Plan time-limited goals | P3 | planned | M13a, M19a, M14c |
| M25b | Explain and export scenarios | P3 | planned | M25a |
| M26a | Evaluate additional compute only on evidence | P4 | planned | M19b |
| M26b | Propose bounded AI hypotheses | P4 | planned | M20a |
| M26c | Revisit optional aggregation | P4 | planned | M08b |
