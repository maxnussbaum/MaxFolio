# Local runbook

Run make start from the root. Check make status and docker compose logs --tail=50. A completed migration job should exit successfully. Wait for Temporal and the worker before running make smoke twice. Both calls should retrieve the same receipt. Open http://127.0.0.1:8080 and check API status and theme switching.

Run make verify-compose to verify loopback-only port bindings across all services, execution: "disabled" status from the API, and repeat-receipt durability across a worker restart.

Run make hooks to enable local pre-commit and pre-push git hooks (requires gitleaks to be installed).

If startup fails, inspect docker compose config -q, free disk space, port 8080 and service logs. Do not share expanded Compose output containing credentials. If namespace registration is delayed, wait and restart the worker with docker compose restart worker. Preserve .env alongside the existing volumes. Changing its password alone cannot change the existing database role.

Run make stop to retain data. Restart with make start and repeat the smoke test. Never delete volumes as a first troubleshooting step. No backup or recovery automation exists. Keep this installation disposable. Before introducing private data, require isolated credentials, tested restore, access controls, retention limits and reconciliation on startup. Keep external telemetry off.

For execution ownership recovery (`M04a`), inspect `execution_leases`, `execution_reservations`, and append-only `execution_lease_events` in PostgreSQL before manually intervening. Any lease in `submitted_unknown` blocks blind retries and takeover until explicitly reconciled (`reconcile_lease`). Verify workflow determinism locally with `pytest tests/test_workflows.py -v` (replays `tests/fixtures/recoverable_execution_history.json` via Temporal's `Replayer` without requiring a running Temporal server).

For policy-driven scheduling (`M04b`), inspect `schedule_policies`, `source_health_states`, `scheduled_runs`, and append-only `schedule_events` in PostgreSQL. Missed order runs in `awaiting_reassessment` intentionally drop prior approval hashes and require fresh reassessment before dispatch. Any `clock_drift_blocked` event indicates `processing_time` drifted beyond `max_clock_drift_seconds` from `reference_time`; resolve clock skew before re-running the cycle. Verify scheduler replay determinism locally with `pytest tests/test_workflows.py -v` (replays `tests/fixtures/scheduled_work_history.json`).

For tiered engineering gates (`M00d`), run `make doctor` to see installed required and optional verification tools. Use `make verify-fast` during inner-loop edits, `make verify build` before opening a PR, and `make audit`, `make coverage`, or `make formal-check` to mirror CI jobs locally (optional tools skip with an explicit message unless `CI_REQUIRE_TOOLS=1`). On `main.yml` browser smoke failures, inspect the uploaded `browser-smoke-<runner>` artifact containing `failure.png` and `console.txt`. On `pr.yml` or `nightly.yml` mutation failures, inspect the uploaded `mutants-out-shard-*` artifacts.

For degraded-service handling (`M04c`), inspect layered readiness via `GET /api/v1/health/capabilities?environment=simulated` (`GET /api/v1/status` remains unchanged with `execution: "disabled"`). Optional integrations (`optional: true`, Q439) surface in `degraded_capabilities` without failing `core_readiness`. Unresolved classified failures are exposed via `GET /api/v1/health/failures?environment=simulated`, and durable workflow checkpoints via `GET /api/v1/health/checkpoints/{workflow_id}?environment=simulated`. Storage loss (`persistence_unwritable`), low disk headroom (`disk_headroom_low`), and clock drift (`clock_drift_exceeded`) fail closed to block side effects; memory pressure (`memory_pressure`) pauses research workloads while preserving checkpoints for resume. Temporal workers handle `SIGTERM`/`SIGINT` via graceful `worker.shutdown()`, and `CheckpointableResilientWorkflow` accepts the `request_drain` signal to exit cleanly with status `drained`.


