# PR Review Learned Lessons Log

Append-only provenance log of valid findings missed or under-rated by fresh reviewer subagents and promoted into generalized rules in [`../SKILL.md`](../SKILL.md).

| Date | Source | Miss / Under-rating | Rule Added |
|---|---|---|---|
| 2026-12-26 | PR #112 (Robin + Fresh R1/R2) | Equal-`known_at` multi-hop chain selected stale parent; forked chain in pure helper under-rated as `LOW`; `published_at`/`local_trade_date` missed in idempotency; `str(exc.orig)` used instead of `diag.constraint_name`. | Added fail-closed pure-helper, topological ordering, full-field idempotency, and structured `diag.constraint_name` checks. |
| 2026-12-26 | PR #113 (Robin + Fresh R5) | Secondary audit write in `except` block could mask primary domain exception; `mark_outbox_failed` silently truncated `error_message` (under-rated as `NIT`); composite FK child columns lacked supporting indexes. | Added rule that best-effort audit/cleanup writes inside `except` must never mask the primary domain error. |
| 2026-12-26 | PR #114 (Robin) | `workflow.py` checked `"UnknownSubmissionError"` while `activities.py` emitted `type(exc).__name__` (`"UnknownSubmissionBlockedError"`), masked by matching wrong literal in test stub; `recover_expired_lease` allowed `completed`/`released` recovery beyond `formal/lease_recovery.qnt`. | Added rule requiring shared cross-boundary error-type constants (emitters, handlers, stubs) and state-transition parity with formal specs. |
| 2026-12-26 | PR #114 (Robin R2) | Composite FK child columns `(receipt_id, environment)` on `execution_reservations` lacked a supporting index (previously logged on PR #113 but not inline in `SKILL.md`). | Promoted supporting FK index check directly inline in `SKILL.md` Section 4. |
