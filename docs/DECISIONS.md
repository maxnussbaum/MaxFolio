# Architecture decisions

| ADR | Decision | Alternative and reconsideration trigger |
|---|---|---|
| 001 | Make coordinates a Cargo workspace, uv and pnpm | Measure no-op and single-component edits before considering Bazel. Adopt only with net benefits. |
| 002 | Rust engine plus Python orchestration, typed PyO3 boundary | Keep research libraries in Python. Port numerical kernels after profiling. |
| 003 | PostgreSQL, Alembic and derived views | Add Parquet and DuckDB for expensive long histories. Avoid general event sourcing for preferences. |
| 004 | Temporal coordinates durable operations | Prefer one worker initially. Add remote workers on measured need. Review history exposure and service costs before live use. |
| 005 | Vite SPA, OpenAPI, Orval and TanStack | One client contract. No additional server-side rendering runtime. |
| 006 | Local single owner and separate environments | No tenant system or remote feature flags. Require owner authentication before remote deployment. |
| 007 | Public source with private data outside Git | PolyForm Noncommercial. No registries. Recheck publication rights and third-party terms before sharing. |
| 008 | Central technical libraries | Evaluate calendar libraries, comparison coverage, licensing, deterministic versions and alternatives before custom code. |
| 009 | PostHog optional | No telemetry dependency in core. No financial fields. Keep operational evidence locally. |
| 010 | Development-only Compose role | Separate application, migration and Temporal credentials and test credential rotation before real data. |
