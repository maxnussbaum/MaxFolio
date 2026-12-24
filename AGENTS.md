# Maxfolio development contract

Build for a single operator. Treat money and records as sensitive. Never read personal files, load live credentials, initiate real financial actions, publish packages, deploy externally, send messages or change hosted settings as part of ordinary development. Synthetic data only.

## Start

1. Read PROJECT_CONTEXT.md, the applicable nested AGENTS.md and relevant ADRs. Inspect the worktree and preserve unrelated edits.
2. Use `make roadmap-next` and `make feature FEATURE=M01a`. Respect user direction and dependencies. Choose a narrow testable slice. Read the matching Q IDs, tests and existing components before adding dependencies.
3. Use red-green-refactor. Capture a failing test for the intended behavior, identify its cause, implement the smallest correct change, then refactor. Document a specific reason when a test-first approach is inapplicable. Reproduce every defect before fixing and retain the regression.
4. Test boundaries and failure cases. Run affected checks, then `make verify build`. Run integration, recovery or presentation checks when affected. Report exact commands, outcomes, skips and environmental blockers. Never weaken assertions, omit failing tests, silence warnings broadly or fabricate evidence.
5. Update TOML and run `make roadmap`. A complete feature has evidence paths, passing acceptance tests, updated operational instructions, no unresolved affected safety issue and verified dependencies. Record significant choices as ADRs. Leave unrelated work in the backlog. Give the operator a concise handoff.

## Invariants

- Correctness, security, authorization, recovery and reproducibility precede speed. Use explicit input versions and clocks. Personal strategies live outside this tree. No hidden online fallback.
- Simulated and real environments must never share execution permissions or identifiers. Read-only holdings never confer authority. No automatic production promotion, money transfers or implicit borrowing. Never retry unknown external effects blindly.
- No history rewrites of applied migrations or financial events. Avoid speculative abstractions. Evaluate maintained libraries first. Preserve precision in every binding. AI may propose structured research hypotheses only, never compute or authorize financial actions.
- Update API models once, regenerate via Orval and review both schema and client. Never edit generated files. Use strict typed boundaries and documented narrow exceptions only. Never infer that placeholder files make functionality available.
- Before sharing inspect tracked paths, staged diff, history and artifacts. Git hooks and scanners reduce risk without guaranteeing confidentiality.
