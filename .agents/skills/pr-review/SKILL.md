---
name: pr-review
description: Independent, clean-context code review procedure for MaxFolio PRs and diffs, with a living self-improvement loop fed by missed findings from Robin, humans, or regressions. Use whenever launching a fresh reviewer subagent after implementing a change or updating review lessons after a PR review.
---

# Independent PR Review (MaxFolio)

Use this skill when running a **fresh, clean-context reviewer subagent** after implementing a change, or when updating the checklist after an external review catches a miss.

## Operating Rules

1. **Clean context, full diff:** Assume no prior implementation history. Always inspect the full branch diff against `origin/main` (not just the latest fix commit) so cross-file and cross-function interactions remain visible.
2. **Read-only inspection:** Read files directly and run read-only verification commands when helpful. Do not edit code during a review pass.
3. **Evidence first:** Cite exact `path:line` locations and give a concrete reproduction scenario for every bug or edge case.
4. **No rubber-stamping:** MaxFolio favors correctness, security, recovery, and reproducibility over speed. Cheap fail-closed or contract fixes should be fixed now, not deferred.

## Review Checklist

### 1. Correctness & Fail-Closed Domain Logic
- Do pure/in-memory helpers reject invalid, forked, cyclic, dangling, or ambiguous inputs with typed errors instead of silently overwriting, truncating, or picking an arbitrary winner? Never excuse an unguarded pure helper because a DB constraint protects persistence.
- Do ordering/head-selection algorithms depend on topology/semantics rather than brittle tie-breakers like equal timestamps + lexicographic ID sort?
- Are boundary conditions (empty sets, `None`, window edges, equal timestamps, precision limits) handled explicitly?
- Enforce execution limits against the final graph after any per-sleeve expansion; one authorized netted order must not expand into more executable nodes than `max_order_count`.
- For coupled configuration fields (e.g., `bucket` + `limit` + `window`), verify validation is symmetric (setting any one requires the whole group so no field is silently ignored).
- When parsing external tool/report JSON arrays (e.g., `cargo-llvm-cov` `data[]`), aggregate across all entries instead of reading only `items[0]` and default optional sections safely while failing closed on zero measured totals.
- For paired outflow/inflow events (e.g., transfers, allocations, settlements), verify item-level provenance IDs (not just aggregate quantity/amount conservation) and chain the source event ID into the destination provenance log.
- Verify health/resource probes fail closed when a dependency/session is omitted (`None` -> unhealthy/False) or when host OS calls (`shutil.disk_usage`, `/proc`) raise `OSError`.
- Keep consumed order cash unavailable after completion or reconciliation until a non-reversed journal entry scoped to graph, order, and fill identity proves the exact net cash effect; unrelated projection changes must not release the reservation.
- Scope retention, export, or permission checks to the exact owning provider(s)/entit(ies) of the rows being accessed rather than scanning all global policies when a narrowing parameter exists.
- Bound recursive directory scans (`rglob`) and enforce per-file byte caps before calling `read_bytes()` when hashing or archiving external mounts, and wrap `json.loads` / UTF-8 decode / `model_validate` on decrypted, native, or external payloads in explicit domain errors (verifying top-level type and required keys instead of direct dict indexing) so malformed payloads fail closed instead of raising `500`.
- For bounded list endpoints, batch-load related collections and guard against per-row relationship queries that grow linearly with the page size.

### 2. Concurrency, Atomicity & Idempotency
- Check every check-then-insert / check-then-update path for races. Require row locks (`SELECT ... FOR UPDATE`), advisory locks, or nested savepoints (`session.begin_nested()`) plus `IntegrityError` handling where appropriate.
- Distinguish SQLAlchemy's logical transaction from the driver's physical transaction: every helper that opens a savepoint on SQLite legacy mode must establish or explicitly require an outer DBAPI transaction so a later caller rollback cannot leave inserted rows or projections committed.
- Does every idempotency check compare **all** semantic and optional metadata fields (not just primary IDs or payload hash)?
- Do concurrent duplicate writes honor the documented retry contract (returning idempotently vs. raising a domain conflict error) without leaking raw DB errors?
- For durable scheduled workflows, trace each source event, policy/calendar version, exchange window, and fresh balance/risk value through authorization and execution; ensure retries and competing recovery transitions cannot drop, duplicate, reassign, or stale these inputs.
- A helper called under a caller-owned lifecycle lock must not commit that transaction early; graph creation and lifecycle finalization must be atomic, and retry paths must emit the same semantic payload for an idempotency key.
- When a caller-owned transaction converts a flush conflict into a domain error, isolate the insert/flush in a savepoint so the caller can continue or reschedule without a failed outer transaction.
- Verify budget-restricted workflows constrain the candidate actually selected and executed, then cover a successful due-run through its final durable effect; a solver flag or budget field alone does not prove the selected candidate respects it.
- Keep deposit budgets scoped to each contributing sleeve through final order expansion; an account-level total may cap combined spend but cannot let one sleeve spend another sleeve's queued cash.
- When per-sleeve budgets are optional, preserve uncapped sleeves at their documented fallback cash budget while fitting only capped sleeves.
- Every nonterminal durable workflow state must be selected by dispatcher recovery and have a workflow retry path, including null due times; revisit it with bounded backoff instead of returning it as terminal.
- Deterministic policy/template refusals must enter a durable operator-reassessable state with a policy-version update path; do not reschedule an unchanged pinned snapshot forever.
- A capped durable-work dispatcher must page through the complete active set using a stable keyset or equivalent cursor; repeatedly querying the same first page can starve later rows indefinitely.
- Serialize first-time policy setup/backfill with event ingestion using the same account-scoped transaction lock, and check durable idempotent membership before mutable journal validity.
- Verify durable lifecycle locking on every supported database and bind persisted derived-run IDs to immutable attempt scope: SQLite needs write intent before the first read, sequence uniqueness conflicts need savepoint/reload handling, and refreshed due-window inputs need a new batch/window/policy-scoped ID.
- In batch ingestion loops, deduplicate intra-batch logical keys before flushing to UNIQUE-constrained tables (quarantining/recording conflicts instead of crashing the whole chunk), and increment outcome counters (`quarantined_count`, `bars_written`, etc.) only inside the deduplication guard so retries never double-count.

### 3. Error Translation & Driver Fragility
- Flag raw substring matching on DB/driver error messages when structured error metadata exists (e.g., `psycopg` `diag.constraint_name` or SQLSTATE codes). Fall back to message matching only when structured metadata is `None`.
- Trace endpoint exception translation through inherited domain-error hierarchies; translate dependency errors such as calendar resolver subclasses to the documented HTTP status and cover that boundary with a regression test.
- Check that unexpected exceptions are re-raised rather than swallowed or misclassified — except secondary best-effort audit/cleanup writes inside an `except` handler, which must roll back, log, and never mask the primary domain error.
- Translate expected typed operational failures at durable-work boundaries to stable refusal codes (including order-graph conflicts), while unexpected exceptions still propagate; map HTTP statuses from domain exception types, never message text.
- Trace every durable lifecycle state mutation across all success, refusal, and recovery branches; append the matching lifecycle event whenever a projection changes state, and include transition context in idempotency so a repeated payload after an intervening transition is recorded again.
- Serialize competing lifecycle writers on the same durable record before changing its projection or allocating an append-only event sequence; replay/backfill paths must use the worker path's row lock.
- Verify cross-boundary error-type strings (e.g., Temporal `ApplicationError.type`, RPC/HTTP error codes) share a single constant between emitters, handlers, and test stubs so mismatched literals cannot hide broken recovery paths, and ensure code state-transition guards match any companion formal spec (TLA+/Quint).
- When supervising multiple concurrent tasks with `asyncio.wait(..., return_when=FIRST_COMPLETED)`, always inspect completed non-sentinel tasks via `.exception()`, shut down sibling tasks cleanly, and re-raise unexpected failures rather than silently swallowing them.
- Preserve the completed-task snapshot when initiating supervisor shutdown; normal sibling exits must not look unexpected, and pre-shutdown failures must remain primary over later worker or dispatcher cleanup failures.
- Only call worker shutdown for run tasks that were still pending in the supervisor's shutdown snapshot; completed or failed workers are already outside the managed shutdown set.
- Bound event history for indefinitely waiting Temporal workflows and use Continue-As-New before a long-lived retry loop reaches server history limits.
- Cross-check operational instructions against policy flags and fail-closed guards for actions in normal and recovery states.
- In paged dispatch loops, check the shutdown signal before every side-effecting start so a completed page does not keep dispatching after drain begins.
- Trace explicit evaluation clocks through nested persistence helpers so audit timestamps use the workflow clock across retries.
- Make integration tests against persistent databases use isolated per-run identities, scope assertions to owned rows or before/after snapshots, and verify repeated execution without assuming an empty database.
- Inspect every result from `gather(..., return_exceptions=True)` during shutdown or cleanup; log secondary failures and propagate an unmasked cleanup failure instead of discarding it.
- Flag `assert ... is not None` used for type narrowing or control flow in production code; replace with explicit `None` checks raising an appropriate error.

### 4. Migrations, Schema Parity & Append-Only Guarantees
- Applied migrations are untouched; `migrations/checksums.sha256` matches every file in `migrations/versions/`.
- New migration DDL matches ORM models exactly: column types/lengths, nullability, PK/FK names, `ON DELETE`, CHECK/UNIQUE constraints, partial indexes, supporting indexes on FK child columns (including composite FKs), triggers, and clean reverse `downgrade()`.
- Verify append-only tables enforce immutability at the database layer (triggers/constraints).

### 5. Clocks, Precision, Typing & Boundaries
- No ambient wall-clock access (`datetime.now`, `utcnow`, `date.today`, `time.time`, `std::time`, `Utc::now`) inside core/domain logic.
- Application boundaries may originate a server timestamp, but inject it as an explicit clock value into domain services so core behavior remains replayable and testable.
- Describe API clock comments accurately: the boundary may originate wall-clock time, then passes that value explicitly to the service.
- When replaying historical events during a new policy/configuration update, preserve event time for initial ingestion and inject the current assessment time for recovery or rescheduling of existing work.
- Pass the workflow's deterministic execution clock (`workflow.now()`) as `now` for activity audit timestamps (`completed_at`, `detected_at`) rather than reusing an external input's `as_of_at` timestamp.
- Exact fixed-point decimal precision preserved across Rust, Python, SQL, and TypeScript (no floats for money/quantities).
- Recompute compliance effective-date status from the current policy at authorization time, and round elapsed age upward so integer freshness never understates fractional elapsed time.
- Strict typing with no `Any`, `cast`, or `# type: ignore` escapes unless narrowly justified and documented.
- Keep React render paths and `useMemo` callbacks pure: read browser storage (`localStorage`/`sessionStorage`) only inside lazy `useState` initializers or `useEffect` (keyed on stable scalar identity strings, not object references).
- API schema edits regenerated via `make api-generate` (never hand-edit generated files), apply explicit `Query()`/`Path()` and `Field(ge=..., le=...)` integer bounds matching PyO3 `u8`/`u16`/etc. signatures consistently on endpoint parameters/models, include a deterministic unique tiebreaker (e.g., primary key) when ordering paginated list queries by timestamp, document all explicit HTTP error responses (e.g., `409`/`404`/`422`), and keep `scripts/openapi.py` importable without compiling `maxfolio_native`.
- At native authorization boundaries, pass the canonical netted-order DTO shape, not per-sleeve graph requests; tests that mock authorization must still validate the exact request payload against the native input DTO.

### 6. Tests & Documentation Accuracy
- Do regression tests actually reproduce the defect (fail before fix, pass after) rather than only asserting happy paths?
- When test tools stage nested workspaces or mutant copies, verify required fixtures and data packs exist in the final execution directory, not just the outer staging directory.
- Are doc claims (`docs/DATA_MODEL.md`, `docs/VALIDATION.md`, docstrings, roadmap status) accurate, including exact test counts and edge-case contracts?
- For critical arithmetic, accounting, risk, compliance, parsing, or state-machine changes, were the applicable verification and robustness methods from `docs/TESTING.md` considered (property tests, Kani, TLA+/Quint, optional future Verus, mutation testing, differential `Decimal` oracle, fuzzing, seeded DST, Temporal replay, metamorphic tests, and dependency audits)? Verify `#[cfg(kani)]` harness imports compile and avoid `PartialEq` (`assert_eq!`) on error enums containing `String` fields in CBMC proofs.
- Check that CLI filter flags on verification tools (e.g., `cargo mutants --exclude`) do not silently override config-file exclusions (`.cargo/mutants.toml` `exclude_globs`), and distinguish blocking CI execution from advisory result reporting in docs.
- Review `.gitleaksignore` entries against their exact historical file and test context; keep commit-specific suppressions only for verified synthetic fixtures, document the reason, and confirm the current tree has no unsuppressed leaks.

## Severity & Verdict

- **`HIGH`**: Correctness bug, data loss/corruption, security/auth bypass, migration rewrite, ambient wall clock in core, or broken invariant.
- **`MEDIUM`**: Fail-closed gap, concurrency race, missing savepoint/error translation, incomplete idempotency check, or stale/inaccurate docs or test counts.
- **`LOW`**: Maintainability/clarity issue with low runtime risk or missing unit test for a secondary error branch.
- **`NIT`**: Minor naming or style suggestion.

**Verdict rules:**
- Return **`REQUEST_CHANGES`** for any valid `HIGH` or `MEDIUM` finding, or any cheap (≤10 line) fail-closed/correctness fix.
- Return **`APPROVE`** only when zero blocking findings remain.

## Output Format

Return:
1. Brief checklist summary (what passed).
2. Severity-tagged findings with `path:line` and concrete reproduction scenarios.
3. Explicit verdict: **`APPROVE`** or **`REQUEST_CHANGES`**.

## Self-Improvement Protocol

This skill is a **living checklist**. Every active rule lives **inline above** so every fresh reviewer covers all learned checks automatically on every pass.

After any PR review where **Robin** (`.github/workflows/robin.yml`), another reviewer, a human operator, or a subsequent regression catches a valid finding that a fresh reviewer subagent missed or under-rated:

1. Distill the gap into **one concise, generalized active rule** under the matching checklist section above (avoid PR-specific trivia).
2. Append a one-line provenance row to [`references/lessons-log.md`](references/lessons-log.md) (`Date | Source | Miss / Under-rating | Rule Added`). Reviewers may read it for concrete historical examples when needed.
3. Keep `SKILL.md` compact (target ≤150 lines) by merging overlapping bullets and pruning obsolete ones.
4. Never weaken security, fail-closed checks, typing, or test requirements.
