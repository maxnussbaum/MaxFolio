# Maxfolio development contract

Build for a single operator. Treat money and records as sensitive. Never read personal files, load live credentials, initiate real financial actions, publish packages, deploy externally, send messages or change hosted settings as part of ordinary development. Synthetic data only.

## Start

1. Read PROJECT_CONTEXT.md, the applicable nested AGENTS.md and relevant ADRs. Inspect the worktree and preserve unrelated edits.
2. Use `make roadmap-next` and `make feature FEATURE=M01a`. Respect user direction and dependencies. Choose a narrow testable slice. Read the matching Q IDs, tests and existing components before adding dependencies.
3. Practice Test-Driven Development (TDD): red-green-refactor is mandatory before writing production code. Capture a failing test for the intended behavior, verify it fails for the expected reason, implement the smallest correct change, then refactor. Document a specific reason when test-first is inapplicable. Reproduce every defect before fixing and retain the regression.
4. Test boundaries and failure cases. Run affected checks, then `make verify build`. Run integration, recovery or presentation checks when affected. Report exact commands, outcomes, skips and environmental blockers. Never weaken assertions, omit failing tests, silence warnings broadly or fabricate evidence.
5. Update TOML (`roadmap/requirements.toml`, `roadmap/features.toml`, `roadmap/epics.toml`) and run `make roadmap`. A complete feature has evidence paths, passing acceptance tests, updated operational instructions, no unresolved affected safety issue and verified dependencies. Record significant choices as ADRs. Leave unrelated work in the backlog. Give the operator a concise handoff.

## Workflow

- **Subagent-Driven Development**: Decompose multi-slice or independent work into bounded subagent assignments with explicit, non-overlapping file ownership and clear acceptance criteria. The coordinating agent reviews diffs, runs integrated verification (`make verify build`), and owns final handoff.
- **Independent Fresh Review**: After implementing a change, always kick off an independent, fresh reviewer subagent with clean context (no shared implementation conversation history) to inspect the diff, tests, and invariants for bugs, edge cases, and regressions. If the reviewer reports valid findings, address them with TDD/verification and kick off another fresh reviewer subagent, iterating until a reviewer signs off before handoff or merge.
- **PR issue linking**: Every pull request associated with a GitHub issue MUST include `Closes #<issue>` (e.g., `Closes #16`) in the PR description.
- **Robin review loop**: Automated PR reviews run via `.github/workflows/robin.yml` (`antongulin/robin` with OpenRouter `nvidia/nemotron-3.5-super-vl:free`, `agent-mode: "off"`, and `reasoning-effort: "medium"`, gated on the `OPENROUTER_API_KEY` repo secret). When enabled, read its inline comments and summary, address valid findings with TDD/verification, and re-trigger `/robin` after fixes until resolved.
- **Local git hooks**: Enable with `make hooks` (sets `core.hooksPath` to `.githooks`) and ensure `gitleaks` is installed (version pinned in `.github/actions/ci-governance/action.yml`).

## Invariants

- Correctness, security, authorization, recovery and reproducibility precede speed. Use explicit input versions and clocks. Personal strategies, tickers, allocations and employer policies live outside this tree. No hidden online fallback.
- Model extensible domain rules and catalogs (tax jurisdictions/brackets/rates, compliance policies, strategy/provider templates, stress scenarios) as declarative, versioned, schema-validated data packs (TOML/JSON/YAML; strictly data-only, never embedded scripts) with effective dates, provenance citations and pinned content hashes. Author investment strategies in a declarative, data-only Strategy DSL (TOML/JSON/YAML, ADR 017) compiled into a typed deterministic Rust IR/AST over reviewed primitives.
- Strategies never submit brokerage orders directly. All strategies emit provider-agnostic proposed decisions into the centralized 17-stage pipeline where the portfolio risk engine retains ultimate veto authority. Doing nothing must be an explicit, auditable, reproducible decision.
- Model logical strategy sleeves separately from physical brokerage accounts, with a hidden 100% single-sleeve default for simple passive portfolios. Separate capital allocation from risk budgets. Validate strategy capability declarations fail-closed across broker, account, compliance, data, risk model and execution environment.
- Simulated, research, shadow and live environments must never share execution permissions, reservations or identifiers. Read-only holdings never confer authority. No automatic production promotion, money transfers or implicit borrowing. Never retry unknown external effects blindly.
- No history rewrites of applied migrations or financial events. Virtual accounting must never fabricate spendable cash, duplicate positions, fictitious tax lots or synthetic taxable events. Avoid speculative abstractions and derivatives code until a feature requires it. Evaluate maintained libraries first. Preserve precision in every binding. AI may propose isolated declarative research hypotheses only, never compute or authorize financial actions.
- Update API models once, regenerate via Orval and review both schema and client. Never edit generated files. Use strict typed boundaries and documented narrow exceptions only. Never infer that placeholder files make functionality available.
- Before sharing inspect tracked paths, staged diff, history and artifacts. Git hooks and scanners reduce risk without guaranteeing confidentiality.
