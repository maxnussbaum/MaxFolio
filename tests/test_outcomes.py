"""Tests for atomic outcome receipts, worker fencing, retries, and outbox (M02c)."""

from __future__ import annotations

import os
import subprocess
import sys
import threading
import uuid
from collections.abc import Iterator
from pathlib import Path
from typing import Final

import pytest
from maxfolio.db import EffectAttempt, EffectReceipt, OutboxEntry
from maxfolio.observations import canonical_fingerprint
from maxfolio.outcomes import (
    CommitEffectInputDTO,
    CommitEffectResultDTO,
    FenceClaimDTO,
    IdempotencyConflictError,
    OutboxConflictError,
    OutboxMessageDTO,
    StaleFenceError,
    acquire_fence,
    commit_effect_atomically,
    constraint_name,
    fetch_pending_outbox,
    mark_outbox_dispatched,
    mark_outbox_failed,
)
from pydantic import ValidationError
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.orm import Session

REPO_ROOT: Final[Path] = Path(__file__).resolve().parent.parent


def _run_alembic_upgrade(db_url: str) -> None:
    env = os.environ.copy()
    env["PYTHONPATH"] = str(REPO_ROOT / "backend")
    env["MAXFOLIO_DATABASE_URL"] = db_url
    result = subprocess.run(
        [
            sys.executable,
            "-m",
            "alembic",
            "-c",
            str(REPO_ROOT / "alembic.ini"),
            "upgrade",
            "head",
        ],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, f"stdout: {result.stdout}\nstderr: {result.stderr}"


@pytest.fixture
def outcome_engine() -> Iterator[Engine]:
    if not os.getenv("MAXFOLIO_INTEGRATION"):
        pytest.skip("requires disposable PostgreSQL (MAXFOLIO_INTEGRATION=1)")
    base_raw = os.getenv("MAXFOLIO_DATABASE_URL")
    if not base_raw:
        pytest.skip("MAXFOLIO_DATABASE_URL is not set")
    base_url = make_url(base_raw)
    db_name = f"maxfolio_m02c_{uuid.uuid4().hex[:12]}"
    admin_engine = create_engine(base_url, isolation_level="AUTOCOMMIT")
    db_engine: Engine | None = None
    try:
        with admin_engine.connect() as conn:
            conn.execute(text(f'CREATE DATABASE "{db_name}"'))
        db_url = base_url.set(database=db_name).render_as_string(hide_password=False)
        _run_alembic_upgrade(db_url)
        db_engine = create_engine(db_url)
        yield db_engine
    finally:
        if db_engine is not None:
            db_engine.dispose()
        with admin_engine.connect() as conn:
            conn.execute(
                text(
                    "SELECT pg_terminate_backend(pid) "
                    "FROM pg_stat_activity "
                    "WHERE datname = :db_name AND pid <> pg_backend_pid()"
                ),
                {"db_name": db_name},
            )
            conn.execute(text(f'DROP DATABASE IF EXISTS "{db_name}"'))
        admin_engine.dispose()


def _base_fence(
    *,
    environment: str = "simulated",
    scope_key: str = "acct:sim-1:rebalance",
    fencing_token: int = 1,
    owner_id: str = "worker-a",
    updated_at: str = "2026-01-10T12:00:00Z",
) -> FenceClaimDTO:
    return FenceClaimDTO.model_validate(
        {
            "environment": environment,
            "scope_key": scope_key,
            "fencing_token": fencing_token,
            "owner_id": owner_id,
            "updated_at": updated_at,
        }
    )


def _base_commit(
    *,
    receipt_id: str = "rcpt-001",
    attempt_id: str = "att-001",
    environment: str = "simulated",
    idempotency_key: str = "idem-001",
    scope_key: str = "acct:sim-1:rebalance",
    fencing_token: int = 1,
    worker_id: str = "worker-a",
    effect_type: str = "rebalance_plan",
    outcome_payload: dict[str, object] | None = None,
    recorded_at: str = "2026-01-10T12:00:01Z",
    outbox_messages: tuple[OutboxMessageDTO, ...] | None = None,
) -> CommitEffectInputDTO:
    payload: dict[str, object] = (
        {"decision": "do_nothing", "reason": "within_band"}
        if outcome_payload is None
        else outcome_payload
    )
    messages = (
        (
            OutboxMessageDTO(
                outbox_id=f"obx-{receipt_id}-1",
                topic="decisions.recorded",
                dedup_key=f"dedup-{idempotency_key}-1",
                payload={"receipt_id": receipt_id, "action": "notify"},
            ),
        )
        if outbox_messages is None
        else outbox_messages
    )
    return CommitEffectInputDTO.model_validate(
        {
            "receipt_id": receipt_id,
            "attempt_id": attempt_id,
            "environment": environment,
            "idempotency_key": idempotency_key,
            "scope_key": scope_key,
            "fencing_token": fencing_token,
            "worker_id": worker_id,
            "effect_type": effect_type,
            "outcome_payload": payload,
            "recorded_at": recorded_at,
            "outbox_messages": messages,
        }
    )


# ---------------------------------------------------------------------------
# Unit tests (no database required)
# ---------------------------------------------------------------------------


def test_fence_claim_dto_canonicalizes_and_validates() -> None:
    dto = FenceClaimDTO(
        environment="simulated",
        scope_key="scope-1",
        fencing_token=1,
        owner_id="worker-1",
        updated_at="2026-01-10T07:00:00-05:00",
    )
    assert dto.updated_at == "2026-01-10T12:00:00Z"

    with pytest.raises(ValidationError):
        FenceClaimDTO(
            environment="simulated",
            scope_key="",
            fencing_token=1,
            owner_id="worker-1",
            updated_at="2026-01-10T12:00:00Z",
        )

    with pytest.raises(ValidationError):
        FenceClaimDTO(
            environment="simulated",
            scope_key="scope-1",
            fencing_token=0,
            owner_id="worker-1",
            updated_at="2026-01-10T12:00:00Z",
        )

    with pytest.raises(ValidationError):
        FenceClaimDTO.model_validate(
            {
                "environment": "simulated",
                "scope_key": "scope-1",
                "fencing_token": 1,
                "owner_id": "worker-1",
                "updated_at": "2026-01-10T12:00:00Z",
                "extra_field": "nope",
            }
        )


def test_commit_dto_rejects_invalid_environment_nan_and_duplicate_outbox() -> None:
    with pytest.raises(ValidationError):
        _base_commit(environment="production")

    with pytest.raises(ValueError, match="NaN|JSON"):
        _base_commit(outcome_payload={"bad": float("nan")})

    with pytest.raises(ValidationError, match="duplicate dedup_key"):
        _base_commit(
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-1",
                    topic="t1",
                    dedup_key="same-key",
                    payload={"a": 1},
                ),
                OutboxMessageDTO(
                    outbox_id="obx-2",
                    topic="t2",
                    dedup_key="same-key",
                    payload={"a": 2},
                ),
            )
        )

    with pytest.raises(ValidationError, match="duplicate outbox_id"):
        _base_commit(
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="same-id",
                    topic="t1",
                    dedup_key="k1",
                    payload={"a": 1},
                ),
                OutboxMessageDTO(
                    outbox_id="same-id",
                    topic="t2",
                    dedup_key="k2",
                    payload={"a": 2},
                ),
            )
        )


def test_payload_hash_is_deterministic_across_key_order() -> None:
    h1 = canonical_fingerprint({"b": 2, "a": 1})
    h2 = canonical_fingerprint({"a": 1, "b": 2})
    assert h1 == h2


def test_constraint_name_reads_structured_diag() -> None:
    class _Diag:
        constraint_name: str = "uq_effect_receipts_env_idempotency"

    class _Orig(Exception):
        diag: _Diag = _Diag()

    err = IntegrityError("stmt", {}, _Orig())
    assert constraint_name(err) == "uq_effect_receipts_env_idempotency"

    err_plain = IntegrityError("stmt", {}, Exception("no diag"))
    assert constraint_name(err_plain) is None


# ---------------------------------------------------------------------------
# PostgreSQL integration tests
# ---------------------------------------------------------------------------


def test_crash_before_commit_rolls_back_receipt_attempt_and_outbox(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    def crash_before_commit(_session: Session) -> None:
        raise RuntimeError("simulated worker crash before commit")

    dto = _base_commit()
    with pytest.raises(RuntimeError, match="simulated worker crash"):
        commit_effect_atomically(outcome_engine, dto, on_apply=crash_before_commit)

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 0
        assert session.scalar(select(func.count()).select_from(EffectAttempt)) == 0
        assert session.scalar(select(func.count()).select_from(OutboxEntry)) == 0

    # Retry succeeds atomically with one logical effect.
    result = commit_effect_atomically(outcome_engine, dto)
    assert result.was_deduplicated is False
    assert result.receipt.receipt_id == "rcpt-001"
    assert result.attempt.outcome_status == "committed"
    assert len(result.outbox_entries) == 1
    assert result.outbox_entries[0].status == "pending"

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 1
        assert session.scalar(select(func.count()).select_from(EffectAttempt)) == 1
        assert session.scalar(select(func.count()).select_from(OutboxEntry)) == 1


def test_redelivery_after_commit_is_idempotent_and_auditable(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    first = commit_effect_atomically(
        outcome_engine,
        _base_commit(
            outcome_payload={"a": 1, "b": 2},
            recorded_at="2026-01-10T12:00:01Z",
        ),
    )
    assert first.was_deduplicated is False

    # Redelivery with different attempt_id, later clock, and reordered JSON keys.
    retry = commit_effect_atomically(
        outcome_engine,
        _base_commit(
            attempt_id="att-002",
            outcome_payload={"b": 2, "a": 1},
            recorded_at="2026-01-10T12:05:00Z",
        ),
    )
    assert retry.was_deduplicated is True
    assert retry.receipt.receipt_id == first.receipt.receipt_id
    assert retry.receipt.committed_at == first.receipt.committed_at
    assert retry.attempt.attempt_id == "att-002"
    assert retry.attempt.outcome_status == "deduplicated_replay"
    assert retry.attempt.receipt_id == first.receipt.receipt_id
    assert len(retry.outbox_entries) == 1
    assert retry.outbox_entries[0].outbox_id == first.outbox_entries[0].outbox_id

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 1
        assert session.scalar(select(func.count()).select_from(OutboxEntry)) == 1
        statuses = list(
            session.scalars(
                select(EffectAttempt.outcome_status).order_by(
                    EffectAttempt.recorded_at, EffectAttempt.attempt_id
                )
            )
        )
        assert statuses == ["committed", "deduplicated_replay"]


def test_conflicting_redelivery_raises_and_audits_rejection(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    first = commit_effect_atomically(outcome_engine, _base_commit())

    # Different outcome payload.
    with pytest.raises(IdempotencyConflictError):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                attempt_id="att-conflict-payload",
                outcome_payload={"decision": "buy"},
                recorded_at="2026-01-10T12:02:00Z",
            ),
        )

    # Different effect type.
    with pytest.raises(IdempotencyConflictError):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                attempt_id="att-conflict-type",
                effect_type="other_effect",
                recorded_at="2026-01-10T12:02:01Z",
            ),
        )

    # Different outbox spec.
    with pytest.raises(IdempotencyConflictError):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                attempt_id="att-conflict-outbox",
                outbox_messages=(
                    OutboxMessageDTO(
                        outbox_id="obx-rcpt-001-1",
                        topic="decisions.recorded",
                        dedup_key="dedup-idem-001-1",
                        payload={"receipt_id": "rcpt-001", "action": "different"},
                    ),
                ),
                recorded_at="2026-01-10T12:02:02Z",
            ),
        )

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 1
        attempts = list(
            session.scalars(
                select(EffectAttempt).order_by(
                    EffectAttempt.recorded_at, EffectAttempt.attempt_id
                )
            )
        )
        assert [a.outcome_status for a in attempts] == [
            "committed",
            "rejected_conflict",
            "rejected_conflict",
            "rejected_conflict",
        ]
        for rejected in attempts[1:]:
            assert rejected.receipt_id == first.receipt.receipt_id


def test_environment_isolation(outcome_engine: Engine) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence(environment="simulated"))
        session.commit()

    # A simulated fence must NOT authorize a live commit on the same scope_key.
    with pytest.raises(StaleFenceError, match="fence not found"):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                receipt_id="rcpt-live-blocked",
                attempt_id="att-live-blocked",
                environment="live",
                idempotency_key="shared-key",
            ),
        )

    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence(environment="live"))
        session.commit()

    sim = commit_effect_atomically(
        outcome_engine,
        _base_commit(
            receipt_id="rcpt-sim",
            attempt_id="att-sim",
            environment="simulated",
            idempotency_key="shared-key",
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-sim",
                    topic="decisions.recorded",
                    dedup_key="shared-dedup",
                    payload={"env": "simulated"},
                ),
            ),
        ),
    )
    live = commit_effect_atomically(
        outcome_engine,
        _base_commit(
            receipt_id="rcpt-live",
            attempt_id="att-live",
            environment="live",
            idempotency_key="shared-key",
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-live",
                    topic="decisions.recorded",
                    dedup_key="shared-dedup",
                    payload={"env": "live"},
                ),
            ),
        ),
    )
    assert sim.receipt.receipt_id != live.receipt.receipt_id
    assert sim.was_deduplicated is False
    assert live.was_deduplicated is False

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 2
        assert session.scalar(select(func.count()).select_from(OutboxEntry)) == 2


def test_fencing_rejects_missing_stale_and_wrong_owner(
    outcome_engine: Engine,
) -> None:
    # Missing fence.
    with pytest.raises(StaleFenceError, match="fence not found"):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(attempt_id="att-no-fence"),
        )

    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence(fencing_token=2, owner_id="worker-b"))
        session.commit()

    # Stale token.
    with pytest.raises(StaleFenceError, match="stale fencing_token"):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                attempt_id="att-stale",
                fencing_token=1,
                worker_id="worker-b",
                recorded_at="2026-01-10T12:00:02Z",
            ),
        )

    # Wrong owner with current token.
    with pytest.raises(StaleFenceError, match="owner mismatch"):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                attempt_id="att-wrong-owner",
                fencing_token=2,
                worker_id="worker-a",
                recorded_at="2026-01-10T12:00:03Z",
            ),
        )

    # Current owner with token=2 succeeds.
    ok = commit_effect_atomically(
        outcome_engine,
        _base_commit(
            attempt_id="att-valid",
            fencing_token=2,
            worker_id="worker-b",
            recorded_at="2026-01-10T12:00:04Z",
        ),
    )
    assert ok.attempt.outcome_status == "committed"

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 1
        attempts = list(
            session.scalars(
                select(EffectAttempt).order_by(
                    EffectAttempt.recorded_at, EffectAttempt.attempt_id
                )
            )
        )
        assert [a.outcome_status for a in attempts] == [
            "rejected_stale_fence",
            "rejected_stale_fence",
            "rejected_stale_fence",
            "committed",
        ]
        for rejected in attempts[:3]:
            assert rejected.receipt_id is None


def test_acquire_fence_monotonic_and_idempotent_replay(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        f1 = acquire_fence(session, _base_fence(fencing_token=5, owner_id="w1"))
        session.commit()
    assert f1.fencing_token == 5

    # Exact idempotent replay.
    with Session(outcome_engine) as session:
        f1_replay = acquire_fence(session, _base_fence(fencing_token=5, owner_id="w1"))
        session.commit()
    assert f1_replay == f1

    # Lower token rejected.
    with Session(outcome_engine) as session:
        with pytest.raises(StaleFenceError):
            acquire_fence(session, _base_fence(fencing_token=4, owner_id="w2"))
        session.rollback()

    # Same token with different owner rejected.
    with Session(outcome_engine) as session:
        with pytest.raises(StaleFenceError):
            acquire_fence(session, _base_fence(fencing_token=5, owner_id="w2"))
        session.rollback()

    # Strictly higher token advances.
    with Session(outcome_engine) as session:
        f2 = acquire_fence(
            session,
            _base_fence(
                fencing_token=6,
                owner_id="w2",
                updated_at="2026-01-10T12:01:00Z",
            ),
        )
        session.commit()
    assert f2.fencing_token == 6
    assert f2.owner_id == "w2"


def test_concurrent_redelivery_yields_single_effect_and_auditable_retry(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    barrier = threading.Barrier(2)
    results: list[CommitEffectResultDTO] = []
    errors: list[Exception] = []
    lock = threading.Lock()

    def worker(attempt_id: str, recorded_at: str) -> None:
        try:
            barrier.wait(timeout=10)
            res = commit_effect_atomically(
                outcome_engine,
                _base_commit(attempt_id=attempt_id, recorded_at=recorded_at),
            )
            with lock:
                results.append(res)
        except Exception as exc:
            with lock:
                errors.append(exc)

    t1 = threading.Thread(target=worker, args=("att-race-1", "2026-01-10T12:00:01Z"))
    t2 = threading.Thread(target=worker, args=("att-race-2", "2026-01-10T12:00:01Z"))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    assert not errors, f"unexpected errors: {errors}"
    assert len(results) == 2
    assert {r.was_deduplicated for r in results} == {False, True}
    assert results[0].receipt.receipt_id == results[1].receipt.receipt_id
    assert results[0].receipt.committed_at == results[1].receipt.committed_at

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 1
        assert session.scalar(select(func.count()).select_from(OutboxEntry)) == 1
        statuses = sorted(session.scalars(select(EffectAttempt.outcome_status)))
        assert statuses == ["committed", "deduplicated_replay"]


def test_concurrent_initial_fence_claim_race(outcome_engine: Engine) -> None:
    barrier = threading.Barrier(2)
    outcomes: list[str] = []
    errors: list[Exception] = []
    lock = threading.Lock()

    def worker(owner: str) -> None:
        try:
            barrier.wait(timeout=10)
            with Session(outcome_engine) as session:
                acquire_fence(
                    session,
                    _base_fence(fencing_token=1, owner_id=owner),
                )
                session.commit()
            with lock:
                outcomes.append(owner)
        except StaleFenceError:
            with lock:
                outcomes.append(f"stale:{owner}")
        except Exception as exc:
            with lock:
                errors.append(exc)

    t1 = threading.Thread(target=worker, args=("w1",))
    t2 = threading.Thread(target=worker, args=("w2",))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    assert not errors, f"unexpected errors: {errors}"
    assert len(outcomes) == 2
    winners = [o for o in outcomes if not o.startswith("stale:")]
    losers = [o for o in outcomes if o.startswith("stale:")]
    assert len(winners) == 1
    assert len(losers) == 1


def test_receipts_and_attempts_are_append_only(outcome_engine: Engine) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()
    commit_effect_atomically(outcome_engine, _base_commit())

    with outcome_engine.begin() as conn:
        with pytest.raises(DBAPIError, match="append-only"):
            conn.execute(text("UPDATE effect_receipts SET effect_type = 'tampered'"))
    with outcome_engine.begin() as conn:
        with pytest.raises(DBAPIError, match="append-only"):
            conn.execute(text("DELETE FROM effect_receipts"))
    with outcome_engine.begin() as conn:
        with pytest.raises(DBAPIError, match="append-only"):
            conn.execute(text("UPDATE effect_attempts SET worker_id = 'tampered'"))
    with outcome_engine.begin() as conn:
        with pytest.raises(DBAPIError, match="append-only"):
            conn.execute(text("DELETE FROM effect_attempts"))


def test_outbox_lifecycle_dispatch_idempotency_and_dead_letter(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    commit_effect_atomically(
        outcome_engine,
        _base_commit(
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-a",
                    topic="orders.intent",
                    dedup_key="d-a",
                    payload={"seq": 1},
                ),
                OutboxMessageDTO(
                    outbox_id="obx-b",
                    topic="orders.intent",
                    dedup_key="d-b",
                    payload={"seq": 2},
                ),
            )
        ),
    )

    with Session(outcome_engine) as session:
        assert fetch_pending_outbox(session, environment="live") == []
        pending = fetch_pending_outbox(session, environment="simulated", limit=10)
        assert [e.outbox_id for e in pending] == ["obx-a", "obx-b"]

        dispatched = mark_outbox_dispatched(
            session,
            outbox_id="obx-a",
            environment="simulated",
            dispatched_at="2026-01-10T12:00:10Z",
        )
        session.commit()
    assert dispatched.status == "dispatched"
    assert dispatched.dispatched_at == "2026-01-10T12:00:10Z"

    # Cross-environment dispatch and failure calls fail closed.
    with Session(outcome_engine) as session:
        with pytest.raises(OutboxConflictError, match="does not belong to environment"):
            mark_outbox_dispatched(
                session,
                outbox_id="obx-a",
                environment="live",
                dispatched_at="2026-01-10T12:00:10Z",
            )
    with Session(outcome_engine) as session:
        with pytest.raises(OutboxConflictError, match="does not belong to environment"):
            mark_outbox_failed(
                session,
                outbox_id="obx-b",
                environment="live",
                error_message="wrong env",
            )

    # Idempotent replay with same timestamp.
    with Session(outcome_engine) as session:
        replayed = mark_outbox_dispatched(
            session,
            outbox_id="obx-a",
            environment="simulated",
            dispatched_at="2026-01-10T12:00:10Z",
        )
        session.commit()
    assert replayed == dispatched

    # Conflicting dispatched_at rejected.
    with Session(outcome_engine) as session:
        with pytest.raises(OutboxConflictError, match="already dispatched"):
            mark_outbox_dispatched(
                session,
                outbox_id="obx-a",
                environment="simulated",
                dispatched_at="2026-01-10T12:00:59Z",
            )

    # Failing an already-dispatched entry is rejected.
    with Session(outcome_engine) as session:
        with pytest.raises(OutboxConflictError, match="cannot mark dispatched"):
            mark_outbox_failed(
                session,
                outbox_id="obx-a",
                environment="simulated",
                error_message="late error",
            )

    # Failure increments attempt_count and transitions to dead_letter at max_attempts.
    with Session(outcome_engine) as session:
        f1 = mark_outbox_failed(
            session,
            outbox_id="obx-b",
            environment="simulated",
            error_message="broker timeout",
            max_attempts=2,
        )
        session.commit()
    assert f1.status == "pending"
    assert f1.attempt_count == 1
    assert f1.last_error == "broker timeout"

    with Session(outcome_engine) as session:
        f2 = mark_outbox_failed(
            session,
            outbox_id="obx-b",
            environment="simulated",
            error_message="still down",
            max_attempts=2,
        )
        session.commit()
    assert f2.status == "dead_letter"
    assert f2.attempt_count == 2

    with Session(outcome_engine) as session:
        with pytest.raises(OutboxConflictError, match="dead_letter"):
            mark_outbox_dispatched(
                session,
                outbox_id="obx-b",
                environment="simulated",
                dispatched_at="2026-01-10T12:01:00Z",
            )

    with Session(outcome_engine) as session:
        with pytest.raises(OutboxConflictError, match="dead_letter"):
            mark_outbox_failed(
                session,
                outbox_id="obx-b",
                environment="simulated",
                error_message="extra failure",
                max_attempts=2,
            )


def test_redelivery_reusing_same_attempt_id_is_idempotent(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    dto = _base_commit(attempt_id="att-same")
    first = commit_effect_atomically(outcome_engine, dto)
    assert first.was_deduplicated is False

    # Exact redelivery reusing the same attempt_id must not leak IntegrityError.
    retry = commit_effect_atomically(outcome_engine, dto)
    assert retry.was_deduplicated is True
    assert retry.receipt.receipt_id == first.receipt.receipt_id
    assert retry.receipt.committed_at == first.receipt.committed_at
    assert retry.attempt.attempt_id == "att-same"

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 1
        assert session.scalar(select(func.count()).select_from(EffectAttempt)) == 1
        assert session.scalar(select(func.count()).select_from(OutboxEntry)) == 1


def test_reused_attempt_id_after_rejection_fails_closed(
    outcome_engine: Engine,
) -> None:
    # First call fails with StaleFenceError and records att-reused.
    with pytest.raises(StaleFenceError):
        commit_effect_atomically(outcome_engine, _base_commit(attempt_id="att-reused"))

    # Repeating the exact same rejected attempt preserves StaleFenceError.
    with pytest.raises(StaleFenceError):
        commit_effect_atomically(outcome_engine, _base_commit(attempt_id="att-reused"))

    # After acquiring a valid fence, reusing att-reused raises IdempotencyConflictError
    # rather than leaking a raw IntegrityError.
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    with pytest.raises(IdempotencyConflictError, match="attempt_id"):
        commit_effect_atomically(outcome_engine, _base_commit(attempt_id="att-reused"))


def test_outbox_conflict_is_audited_as_rejected_conflict(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    commit_effect_atomically(
        outcome_engine,
        _base_commit(
            receipt_id="rcpt-obx-1",
            attempt_id="att-obx-1",
            idempotency_key="idem-obx-1",
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-unique-1",
                    topic="decisions.recorded",
                    dedup_key="shared-dedup-key",
                    payload={"seq": 1},
                ),
            ),
        ),
    )

    with pytest.raises(OutboxConflictError, match="uq_outbox_entries_env_dedup_key"):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                receipt_id="rcpt-obx-2",
                attempt_id="att-obx-2",
                idempotency_key="idem-obx-2",
                outbox_messages=(
                    OutboxMessageDTO(
                        outbox_id="obx-unique-2",
                        topic="decisions.recorded",
                        dedup_key="shared-dedup-key",
                        payload={"seq": 2},
                    ),
                ),
                recorded_at="2026-01-10T12:00:05Z",
            ),
        )

    with Session(outcome_engine) as session:
        assert session.scalar(select(func.count()).select_from(EffectReceipt)) == 1
        assert session.scalar(select(func.count()).select_from(OutboxEntry)) == 1
        rejected = session.get(EffectAttempt, "att-obx-2")
        assert rejected is not None
        assert rejected.outcome_status == "rejected_conflict"
        assert rejected.receipt_id is None


def test_receipt_id_collision_across_distinct_idempotency_keys_fails_closed(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    commit_effect_atomically(
        outcome_engine,
        _base_commit(
            receipt_id="rcpt-shared",
            attempt_id="att-rcpt-1",
            idempotency_key="idem-rcpt-1",
        ),
    )

    with pytest.raises(IdempotencyConflictError):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                receipt_id="rcpt-shared",
                attempt_id="att-rcpt-2",
                idempotency_key="idem-rcpt-2",
                recorded_at="2026-01-10T12:00:05Z",
            ),
        )

    # Cross-environment collision must not link the live receipt_id onto a simulated audit row.
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence(environment="live"))
        session.commit()

    with pytest.raises(IdempotencyConflictError, match="across environments"):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(
                receipt_id="rcpt-shared",
                attempt_id="att-rcpt-cross-env",
                environment="live",
                idempotency_key="idem-rcpt-live",
                recorded_at="2026-01-10T12:00:06Z",
            ),
        )

    with Session(outcome_engine) as session:
        same_env = session.get(EffectAttempt, "att-rcpt-2")
        assert same_env is not None
        assert same_env.outcome_status == "rejected_conflict"
        assert same_env.receipt_id == "rcpt-shared"

        cross_env = session.get(EffectAttempt, "att-rcpt-cross-env")
        assert cross_env is not None
        assert cross_env.environment == "live"
        assert cross_env.outcome_status == "rejected_conflict"
        assert cross_env.receipt_id is None

    # DB-layer composite FKs must reject cross-environment references even in raw SQL.
    with outcome_engine.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO effect_attempts "
                    "(attempt_id, environment, idempotency_key, scope_key, receipt_id, "
                    "worker_id, fencing_token, outcome_status, payload_hash, detail, recorded_at) "
                    "VALUES ('att-bad-fk', 'live', 'idem-x', 'scope-x', 'rcpt-shared', "
                    "'w1', 1, 'rejected_conflict', repeat('0', 64), '{}'::jsonb, '2026-01-10T12:00:07Z')"
                )
            )
    with outcome_engine.begin() as conn:
        with pytest.raises(IntegrityError):
            conn.execute(
                text(
                    "INSERT INTO outbox_entries "
                    "(outbox_id, receipt_id, environment, topic, dedup_key, payload, "
                    "payload_hash, status, attempt_count, created_at) "
                    "VALUES ('obx-bad-fk', 'rcpt-shared', 'live', 't', 'dk-bad-fk', "
                    "'{}'::jsonb, repeat('0', 64), 'pending', 0, '2026-01-10T12:00:07Z')"
                )
            )


def test_audit_failure_does_not_mask_primary_rejection_error(
    outcome_engine: Engine,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def broken_audit(*_args: object, **_kwargs: object) -> object:
        raise RuntimeError("audit database unavailable")

    monkeypatch.setattr("maxfolio.outcomes._record_attempt_row", broken_audit)

    # Missing fence triggers StaleFenceError; broken audit must not mask it.
    with pytest.raises(StaleFenceError, match="fence not found"):
        commit_effect_atomically(
            outcome_engine,
            _base_commit(attempt_id="att-audit-fail"),
        )


def test_mark_outbox_failed_rejects_oversized_error_message(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    commit_effect_atomically(
        outcome_engine,
        _base_commit(
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-err-len",
                    topic="orders.intent",
                    dedup_key="dk-err-len",
                    payload={"seq": 1},
                ),
            )
        ),
    )

    with Session(outcome_engine) as session:
        with pytest.raises(ValueError, match="exceeds max length 512"):
            mark_outbox_failed(
                session,
                outbox_id="obx-err-len",
                environment="simulated",
                error_message="x" * 513,
            )

    with Session(outcome_engine) as session:
        exact = mark_outbox_failed(
            session,
            outbox_id="obx-err-len",
            environment="simulated",
            error_message="x" * 512,
        )
        session.commit()
    assert exact.last_error == "x" * 512
    assert exact.attempt_count == 1


def test_fetch_pending_outbox_skips_locked_rows(
    outcome_engine: Engine,
) -> None:
    with Session(outcome_engine) as session:
        acquire_fence(session, _base_fence())
        session.commit()

    commit_effect_atomically(
        outcome_engine,
        _base_commit(
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-lock-1",
                    topic="orders.intent",
                    dedup_key="dk-lock-1",
                    payload={"seq": 1},
                ),
                OutboxMessageDTO(
                    outbox_id="obx-lock-2",
                    topic="orders.intent",
                    dedup_key="dk-lock-2",
                    payload={"seq": 2},
                ),
            )
        ),
    )

    with Session(outcome_engine) as s1, Session(outcome_engine) as s2:
        batch1 = fetch_pending_outbox(s1, environment="simulated", limit=1)
        batch2 = fetch_pending_outbox(s2, environment="simulated", limit=1)
        assert [e.outbox_id for e in batch1] == ["obx-lock-1"]
        assert [e.outbox_id for e in batch2] == ["obx-lock-2"]
        s1.rollback()
        s2.rollback()
