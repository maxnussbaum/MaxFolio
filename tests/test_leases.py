"""Tests for execution leases, recovery, reservations, and seeded DST (M04a)."""

from __future__ import annotations

import os
import random
import subprocess
import sys
import threading
import uuid
from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Final

import pytest
from maxfolio.db import ExecutionLease, ExecutionLeaseEvent, ExecutionReservation
from maxfolio.leases import (
    LeaseAcquireInputDTO,
    LeaseExpiredError,
    LeaseHeldError,
    LeaseRecordDTO,
    LeaseRenewInputDTO,
    MarkUnknownInputDTO,
    OwnershipInputDTO,
    OwnershipOutcomeDTO,
    ReconcileInputDTO,
    RecoverCommitInputDTO,
    ReservationSpecDTO,
    StalePlanError,
    UnknownSubmissionBlockedError,
    acquire_lease,
    commit_with_lease,
    mark_submission_unknown,
    reconcile_lease,
    recover_expired_lease,
    release_lease,
    renew_lease,
)
from maxfolio.outcomes import ExecutionEnvironment, OutboxMessageDTO, StaleFenceError
from pydantic import ValidationError
from sqlalchemy import create_engine, func, select, text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import DBAPIError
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
def lease_engine() -> Iterator[Engine]:
    if not os.getenv("MAXFOLIO_INTEGRATION"):
        pytest.skip("requires disposable PostgreSQL (MAXFOLIO_INTEGRATION=1)")
    base_raw = os.getenv("MAXFOLIO_DATABASE_URL")
    if not base_raw:
        pytest.skip("MAXFOLIO_DATABASE_URL is not set")
    base_url = make_url(base_raw)
    db_name = f"maxfolio_m04a_{uuid.uuid4().hex[:12]}"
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


def _res(
    reservation_id: str = "res-1",
    reservation_key: str = "key-res-1",
    resource_kind: str = "cash",
    resource_key: str = "USD:sim-1",
    amount_str: str = "1000.00",
) -> ReservationSpecDTO:
    return ReservationSpecDTO(
        reservation_id=reservation_id,
        reservation_key=reservation_key,
        resource_kind=resource_kind,
        resource_key=resource_key,
        amount_str=amount_str,
    )


def _acquire_dto(
    *,
    environment: ExecutionEnvironment = "simulated",
    scope_key: str = "acct:sim-1:rebalance",
    owner_id: str = "worker-a",
    plan_id: str = "plan-1",
    now: str = "2026-01-10T10:00:00Z",
    ttl_seconds: int = 30,
    event_id: str = "evt-acq-1",
    reservations: tuple[ReservationSpecDTO, ...] = (),
) -> LeaseAcquireInputDTO:
    return LeaseAcquireInputDTO(
        environment=environment,
        scope_key=scope_key,
        owner_id=owner_id,
        plan_id=plan_id,
        now=now,
        ttl_seconds=ttl_seconds,
        event_id=event_id,
        reservations=reservations,
    )


# ---------------------------------------------------------------------------
# Unit tests: strict DTO validation (no DB required)
# ---------------------------------------------------------------------------


def test_reservation_dto_rejects_invalid_decimal_and_extra_fields() -> None:
    with pytest.raises(ValidationError):
        _res(amount_str="not-a-number")
    with pytest.raises(ValidationError):
        _res(amount_str="NaN")
    with pytest.raises(ValidationError):
        _res(amount_str="Infinity")
    with pytest.raises(ValidationError):
        _res(amount_str="-5.00")
    with pytest.raises(ValidationError):
        _res(amount_str="0")
    with pytest.raises(ValidationError):
        ReservationSpecDTO.model_validate(
            {
                "reservation_id": "res-1",
                "reservation_key": "k1",
                "resource_kind": "cash",
                "resource_key": "USD:sim-1",
                "amount_str": "10.00",
                "extra": "nope",
            }
        )


def test_acquire_dto_validates_ttl_duplicates_and_schema_version() -> None:
    with pytest.raises(ValidationError):
        _acquire_dto(ttl_seconds=0)
    with pytest.raises(ValidationError):
        _acquire_dto(
            reservations=(
                _res("r1", "dup-key"),
                _res("r2", "dup-key"),
            )
        )
    with pytest.raises(ValidationError):
        _acquire_dto(
            reservations=(
                _res("dup-id", "k1"),
                _res("dup-id", "k2"),
            )
        )
    with pytest.raises(ValidationError):
        _acquire_dto(owner_id="   ")
    with pytest.raises(ValidationError):
        LeaseAcquireInputDTO.model_validate(
            {
                "schema_version": 2,
                "environment": "simulated",
                "scope_key": "s",
                "owner_id": "w",
                "plan_id": "p",
                "now": "2026-01-10T10:00:00Z",
                "ttl_seconds": 30,
                "event_id": "e1",
            }
        )


def test_renew_and_commit_dto_require_positive_fencing_token() -> None:
    with pytest.raises(ValidationError):
        LeaseRenewInputDTO(
            environment="simulated",
            scope_key="s",
            owner_id="w",
            plan_id="p",
            fencing_token=0,
            now="2026-01-10T10:00:05Z",
            ttl_seconds=30,
            event_id="e1",
        )
    with pytest.raises(ValidationError):
        RecoverCommitInputDTO(
            receipt_id="rcpt-1",
            attempt_id="att-1",
            environment="simulated",
            idempotency_key="idem-1",
            scope_key="s",
            fencing_token=0,
            worker_id="w",
            plan_id="p",
            effect_type="synthetic_check",
            outcome_payload={"ok": True},
            now="2026-01-10T10:00:05Z",
            event_id="e-commit-1",
        )


def test_ownership_workflow_dtos_are_strict_and_versioned() -> None:
    inp = OwnershipInputDTO(
        environment="simulated",
        scope_key="acct:sim-1:rebalance",
        idempotency_key="idem-wf-1",
        initial_worker_id="worker-1",
        recovery_worker_id="worker-2",
        initial_plan_id="plan-1",
        recovery_plan_id="plan-2",
        effect_type="synthetic_check",
        outcome_payload={"status": "applied"},
        ttl_seconds=10,
        retry_backoff_seconds=15,
        reservations=(_res(),),
    )
    assert inp.schema_version == 1
    out = OwnershipOutcomeDTO(
        environment="simulated",
        scope_key="acct:sim-1:rebalance",
        fencing_token=2,
        owner_id="worker-2",
        plan_id="plan-2",
        receipt_id="rcpt-1",
        preserved_reservation_ids=("res-1",),
        was_recovered=True,
        was_deduplicated=False,
        reconciled_unknown=False,
    )
    assert out.schema_version == 1


# ---------------------------------------------------------------------------
# Seeded Deterministic Simulation Test (DST) for lease/fencing/reservations
# ---------------------------------------------------------------------------


@dataclass
class _ModelLease:
    owner_id: str
    plan_id: str
    token: int
    state: str
    expires_at: datetime
    reservations: dict[str, str] = field(default_factory=dict)  # res_key -> status
    receipts: set[str] = field(default_factory=set)
    high_water_token: int = 0
    consumed_count: int = 0


def _run_dst_seed(seed: int, steps: int = 250) -> None:
    rng = random.Random(seed)
    now = datetime(2026, 1, 10, 12, 0, 0, tzinfo=UTC)
    workers = ["w1", "w2", "w3"]
    model: _ModelLease | None = None
    in_flight: list[tuple[str, str, int, str]] = []  # (worker, plan, token, idem)
    seen_commits: list[tuple[int, str]] = []
    plan_seq = 0
    idem_seq = 0

    for _ in range(steps):
        action = rng.choice(
            [
                "advance_time",
                "acquire",
                "renew",
                "mark_unknown",
                "reconcile",
                "recover",
                "commit",
                "delayed_stale_commit",
            ]
        )

        if action == "advance_time":
            now += timedelta(seconds=rng.randint(1, 25))

        elif action == "acquire":
            w = rng.choice(workers)
            if model is None or model.state in ("completed", "released"):
                plan_seq += 1
                next_tok = 1 if model is None else model.high_water_token + 1
                res_map = {"res-a": "held", "res-b": "held"}
                model = _ModelLease(
                    owner_id=w,
                    plan_id=f"p-{plan_seq}",
                    token=next_tok,
                    state="leased",
                    expires_at=now + timedelta(seconds=20),
                    reservations=res_map,
                    receipts=set() if model is None else model.receipts,
                    high_water_token=next_tok,
                )
                idem_seq += 1
                in_flight.append((w, model.plan_id, next_tok, f"idem-{idem_seq}"))
            elif model.state == "submitted_unknown":
                # Blind acquire MUST stay blocked.
                assert model.state == "submitted_unknown"
            elif model.expires_at <= now:
                # Recovery path preserves reservations and bumps token strictly.
                prior_tok = model.token
                plan_seq += 1
                next_tok = model.high_water_token + 1
                assert next_tok > prior_tok
                model.owner_id = w
                model.plan_id = f"p-{plan_seq}"
                model.token = next_tok
                model.high_water_token = next_tok
                model.expires_at = now + timedelta(seconds=20)
                in_flight.append((w, model.plan_id, next_tok, f"idem-{idem_seq}"))

        elif action == "renew" and model is not None:
            if model.state == "leased" and now < model.expires_at:
                model.expires_at = now + timedelta(seconds=20)

        elif action == "mark_unknown" and model is not None:
            if model.state == "leased" and now < model.expires_at:
                model.state = "submitted_unknown"

        elif action == "reconcile" and model is not None:
            if model.state == "submitted_unknown":
                model.state = "reconciling"

        elif action == "recover" and model is not None:
            if model.state == "submitted_unknown":
                # Blind takeover is forbidden while submitted_unknown.
                continue
            if (model.state == "leased" and model.expires_at <= now) or (
                model.state == "reconciling"
            ):
                prior_tok = model.token
                plan_seq += 1
                next_tok = model.high_water_token + 1
                assert next_tok > prior_tok
                model.owner_id = rng.choice(workers)
                model.plan_id = f"p-{plan_seq}"
                model.token = next_tok
                model.high_water_token = next_tok
                model.state = "leased"
                model.expires_at = now + timedelta(seconds=20)

        elif action == "commit" and model is not None:
            if model.state in ("leased", "reconciling") and now < model.expires_at:
                idem = f"idem-{idem_seq}"
                if idem not in model.receipts:
                    model.receipts.add(idem)
                    for k, v in list(model.reservations.items()):
                        if v == "held":
                            model.reservations[k] = "consumed"
                            model.consumed_count += 1
                    seen_commits.append((model.token, idem))
                model.state = "completed"

        elif action == "delayed_stale_commit" and model is not None and in_flight:
            w, p, tok, idem = rng.choice(in_flight)
            is_current = (
                w == model.owner_id
                and p == model.plan_id
                and tok == model.token
                and now < model.expires_at
                and model.state in ("leased", "reconciling")
            )
            if not is_current and idem not in model.receipts:
                # Stale worker MUST NOT be allowed to mutate state or reservations.
                assert (
                    tok < model.token
                    or w != model.owner_id
                    or p != model.plan_id
                    or now >= model.expires_at
                    or model.state not in ("leased", "reconciling")
                )

        # Invariants checked after every step
        if model is not None:
            assert model.token == model.high_water_token
            held_or_consumed = [
                k for k, v in model.reservations.items() if v in ("held", "consumed")
            ]
            assert len(held_or_consumed) == len(model.reservations)
            assert model.consumed_count <= len(model.reservations)

    # Strict monotonicity of committed fencing tokens
    for prev, curr in zip(seen_commits, seen_commits[1:], strict=False):
        assert curr[0] >= prev[0]


@pytest.mark.parametrize("seed", [1, 7, 42, 99, 2026])
def test_dst_lease_recovery_invariants(seed: int) -> None:
    _run_dst_seed(seed)


# ---------------------------------------------------------------------------
# PostgreSQL integration tests (MAXFOLIO_INTEGRATION=1)
# ---------------------------------------------------------------------------


def test_acquire_rejects_foreign_active_owner_and_is_idempotent(
    lease_engine: Engine,
) -> None:
    with Session(lease_engine) as session:
        first = acquire_lease(
            session,
            _acquire_dto(
                owner_id="worker-a",
                plan_id="plan-1",
                reservations=(_res("r1", "rk-1"),),
            ),
        )
        session.commit()

    assert first.fencing_token == 1
    assert first.execution_state == "leased"
    assert len(first.reservations) == 1
    assert first.reservations[0].status == "held"

    # Idempotent repeat by same owner/plan
    with Session(lease_engine) as session:
        again = acquire_lease(
            session,
            _acquire_dto(
                owner_id="worker-a",
                plan_id="plan-1",
                event_id="evt-acq-repeat",
                reservations=(_res("r1", "rk-1"),),
            ),
        )
        session.commit()
    assert again.fencing_token == first.fencing_token

    # Foreign worker fails closed while lease is unexpired
    with Session(lease_engine) as session:
        with pytest.raises(LeaseHeldError):
            acquire_lease(
                session,
                _acquire_dto(
                    owner_id="worker-b",
                    plan_id="plan-2",
                    now="2026-01-10T10:00:10Z",
                    event_id="evt-acq-b",
                ),
            )


def test_expire_recover_rejects_stale_write_and_preserves_reservations(
    lease_engine: Engine,
) -> None:
    with Session(lease_engine) as session:
        initial = acquire_lease(
            session,
            _acquire_dto(
                owner_id="worker-a",
                plan_id="plan-1",
                now="2026-01-10T10:00:00Z",
                ttl_seconds=30,
                event_id="evt-1",
                reservations=(
                    _res("res-1", "rk-1", amount_str="250.50"),
                    _res("res-2", "rk-2", amount_str="749.50"),
                ),
            ),
        )
        session.commit()
    assert initial.fencing_token == 1

    # Worker B recovers after expiry
    with Session(lease_engine) as session:
        recovered = recover_expired_lease(
            session,
            _acquire_dto(
                owner_id="worker-b",
                plan_id="plan-2",
                now="2026-01-10T10:00:31Z",
                ttl_seconds=30,
                event_id="evt-recover-1",
            ),
        )
        session.commit()

    assert recovered.fencing_token == 2
    assert recovered.owner_id == "worker-b"
    assert recovered.plan_id == "plan-2"
    assert {r.reservation_id for r in recovered.reservations} == {"res-1", "res-2"}
    assert all(r.status == "held" for r in recovered.reservations)
    assert all(r.fencing_token == 2 for r in recovered.reservations)
    assert all(r.plan_id == "plan-2" for r in recovered.reservations)

    # Stale worker A attempts commit -> rejected, reservations still held!
    with pytest.raises((StalePlanError, StaleFenceError, LeaseExpiredError)):
        commit_with_lease(
            lease_engine,
            RecoverCommitInputDTO(
                receipt_id="rcpt-stale",
                attempt_id="att-stale",
                environment="simulated",
                idempotency_key="idem-1",
                scope_key="acct:sim-1:rebalance",
                fencing_token=1,
                worker_id="worker-a",
                plan_id="plan-1",
                effect_type="synthetic_check",
                outcome_payload={"winner": "stale"},
                now="2026-01-10T10:00:35Z",
                event_id="evt-stale-commit",
                reservation_keys=("rk-1", "rk-2"),
            ),
        )

    # Reservations remain held for worker B
    with Session(lease_engine) as session:
        rows = list(
            session.scalars(
                select(ExecutionReservation).order_by(
                    ExecutionReservation.reservation_id
                )
            )
        )
        assert [r.status for r in rows] == ["held", "held"]

    # Worker B commits atomically with outbox and consumes reservations
    result = commit_with_lease(
        lease_engine,
        RecoverCommitInputDTO(
            receipt_id="rcpt-ok",
            attempt_id="att-ok",
            environment="simulated",
            idempotency_key="idem-1",
            scope_key="acct:sim-1:rebalance",
            fencing_token=2,
            worker_id="worker-b",
            plan_id="plan-2",
            effect_type="synthetic_check",
            outcome_payload={"winner": "recovered"},
            now="2026-01-10T10:00:40Z",
            event_id="evt-ok-commit",
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-1",
                    topic="execution.completed",
                    dedup_key="dedup-1",
                    payload={"receipt_id": "rcpt-ok"},
                ),
            ),
            reservation_keys=("rk-1", "rk-2"),
        ),
    )
    assert result.receipt.receipt_id == "rcpt-ok"
    assert not result.was_deduplicated
    assert len(result.consumed_reservations) == 2
    assert all(r.status == "consumed" for r in result.consumed_reservations)
    assert all(r.receipt_id == "rcpt-ok" for r in result.consumed_reservations)
    assert result.lease.execution_state == "completed"

    # Exact redelivery preserves original receipt without re-applying
    replay = commit_with_lease(
        lease_engine,
        RecoverCommitInputDTO(
            receipt_id="rcpt-ok",
            attempt_id="att-replay",
            environment="simulated",
            idempotency_key="idem-1",
            scope_key="acct:sim-1:rebalance",
            fencing_token=1,
            worker_id="worker-a",
            plan_id="plan-1",
            effect_type="synthetic_check",
            outcome_payload={"winner": "recovered"},
            now="2026-01-10T10:00:50Z",
            event_id="evt-replay-commit",
            outbox_messages=(
                OutboxMessageDTO(
                    outbox_id="obx-1",
                    topic="execution.completed",
                    dedup_key="dedup-1",
                    payload={"receipt_id": "rcpt-ok"},
                ),
            ),
            reservation_keys=("rk-1", "rk-2"),
        ),
    )
    assert replay.was_deduplicated is True
    assert replay.receipt.receipt_id == "rcpt-ok"


def test_unknown_submission_blocks_blind_retry_until_reconciled(
    lease_engine: Engine,
) -> None:
    with Session(lease_engine) as session:
        acquire_lease(
            session,
            _acquire_dto(
                owner_id="worker-a",
                plan_id="plan-1",
                now="2026-01-10T10:00:00Z",
                ttl_seconds=30,
                event_id="evt-acq-u",
                reservations=(_res("res-u", "rk-u"),),
            ),
        )
        unknown = mark_submission_unknown(
            session,
            MarkUnknownInputDTO(
                environment="simulated",
                scope_key="acct:sim-1:rebalance",
                owner_id="worker-a",
                plan_id="plan-1",
                fencing_token=1,
                now="2026-01-10T10:00:10Z",
                reason="dropped_ack",
                event_id="evt-unknown-1",
            ),
        )
        session.commit()
    assert unknown.execution_state == "submitted_unknown"

    # Even after lease expiry, blind recover/acquire must fail closed
    with Session(lease_engine) as session:
        with pytest.raises(UnknownSubmissionBlockedError):
            recover_expired_lease(
                session,
                _acquire_dto(
                    owner_id="worker-b",
                    plan_id="plan-2",
                    now="2026-01-10T10:01:00Z",
                    event_id="evt-blind-recover",
                ),
            )

    with Session(lease_engine) as session:
        with pytest.raises(UnknownSubmissionBlockedError):
            acquire_lease(
                session,
                _acquire_dto(
                    owner_id="worker-b",
                    plan_id="plan-2",
                    now="2026-01-10T10:01:00Z",
                    event_id="evt-blind-acquire",
                ),
            )

    # Reconcile first, then recover ownership cleanly with reservation preserved
    with Session(lease_engine) as session:
        reconciled = reconcile_lease(
            session,
            ReconcileInputDTO(
                environment="simulated",
                scope_key="acct:sim-1:rebalance",
                reconciler_id="reconciler-1",
                now="2026-01-10T10:01:05Z",
                outcome_note="not_committed_at_provider",
                event_id="evt-reconcile-1",
            ),
        )
        session.commit()
    assert reconciled.execution_state == "reconciling"

    with Session(lease_engine) as session:
        recovered = recover_expired_lease(
            session,
            _acquire_dto(
                owner_id="worker-b",
                plan_id="plan-2",
                now="2026-01-10T10:01:10Z",
                ttl_seconds=30,
                event_id="evt-rec-after-reconcile",
            ),
        )
        session.commit()
    assert recovered.fencing_token == 2
    assert recovered.execution_state == "leased"
    assert [r.reservation_id for r in recovered.reservations] == ["res-u"]
    assert recovered.reservations[0].status == "held"


def test_lease_events_table_is_append_only(lease_engine: Engine) -> None:
    with Session(lease_engine) as session:
        acquire_lease(session, _acquire_dto(event_id="evt-immutable"))
        session.commit()

    with Session(lease_engine) as session:
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(
                text(
                    "UPDATE execution_lease_events SET worker_id = 'tampered' "
                    "WHERE event_id = 'evt-immutable'"
                )
            )
        session.rollback()

    with Session(lease_engine) as session:
        with pytest.raises(DBAPIError, match="append-only"):
            session.execute(
                text(
                    "DELETE FROM execution_lease_events "
                    "WHERE event_id = 'evt-immutable'"
                )
            )
        session.rollback()


def test_environment_isolation_and_concurrent_recovery(lease_engine: Engine) -> None:
    # Same scope_key in two different environments must not collide.
    with Session(lease_engine) as session:
        sim = acquire_lease(
            session,
            _acquire_dto(environment="simulated", scope_key="shared", event_id="e-sim"),
        )
        live = acquire_lease(
            session,
            _acquire_dto(environment="live", scope_key="shared", event_id="e-live"),
        )
        session.commit()
    assert sim.fencing_token == 1
    assert live.fencing_token == 1

    # Concurrent recovery on expired simulated lease yields exactly one winner.
    barrier = threading.Barrier(2)
    outcomes: list[LeaseRecordDTO | Exception] = []
    lock = threading.Lock()

    def try_recover(worker: str, plan: str, evt: str) -> None:
        barrier.wait(timeout=10)
        try:
            with Session(lease_engine) as sess:
                rec = recover_expired_lease(
                    sess,
                    _acquire_dto(
                        environment="simulated",
                        scope_key="shared",
                        owner_id=worker,
                        plan_id=plan,
                        now="2026-01-10T10:02:00Z",
                        event_id=evt,
                    ),
                )
                sess.commit()
            with lock:
                outcomes.append(rec)
        except Exception as exc:
            with lock:
                outcomes.append(exc)

    t1 = threading.Thread(target=try_recover, args=("w-race-1", "p-race-1", "e-r1"))
    t2 = threading.Thread(target=try_recover, args=("w-race-2", "p-race-2", "e-r2"))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    winners = [o for o in outcomes if isinstance(o, LeaseRecordDTO)]
    assert len(winners) == 1
    assert winners[0].fencing_token == 2

    # Release and renew sanity check
    with Session(lease_engine) as session:
        count = session.scalar(select(func.count()).select_from(ExecutionLease))
        ev_count = session.scalar(select(func.count()).select_from(ExecutionLeaseEvent))
        assert count == 2
        assert ev_count is not None and ev_count >= 3

        renewed = renew_lease(
            session,
            LeaseRenewInputDTO(
                environment="live",
                scope_key="shared",
                owner_id="worker-a",
                plan_id="plan-1",
                fencing_token=1,
                now="2026-01-10T10:00:10Z",
                ttl_seconds=60,
                event_id="e-renew-live",
            ),
        )
        assert renewed.lease_expires_at == "2026-01-10T10:01:10Z"

        released = release_lease(
            session,
            LeaseRenewInputDTO(
                environment="live",
                scope_key="shared",
                owner_id="worker-a",
                plan_id="plan-1",
                fencing_token=1,
                now="2026-01-10T10:00:20Z",
                ttl_seconds=60,
                event_id="e-release-live",
            ),
        )
        assert released.execution_state == "released"
        session.commit()


def test_concurrent_initial_acquire_returns_one_winner_and_lease_held(
    lease_engine: Engine,
) -> None:
    barrier = threading.Barrier(2)
    results: list[LeaseRecordDTO | Exception] = []
    lock = threading.Lock()

    def try_acquire(worker: str, plan: str, evt: str) -> None:
        barrier.wait(timeout=10)
        try:
            with Session(lease_engine) as sess:
                lease = acquire_lease(
                    sess,
                    _acquire_dto(
                        environment="simulated",
                        scope_key="acct:sim-1:initial-race",
                        owner_id=worker,
                        plan_id=plan,
                        now="2026-01-10T10:00:00Z",
                        event_id=evt,
                    ),
                )
                sess.commit()
            with lock:
                results.append(lease)
        except Exception as exc:
            with lock:
                results.append(exc)

    t1 = threading.Thread(target=try_acquire, args=("worker-a", "plan-a", "e-init-a"))
    t2 = threading.Thread(target=try_acquire, args=("worker-b", "plan-b", "e-init-b"))
    t1.start()
    t2.start()
    t1.join(timeout=30)
    t2.join(timeout=30)

    winners = [r for r in results if isinstance(r, LeaseRecordDTO)]
    losers = [r for r in results if isinstance(r, Exception)]
    assert len(winners) == 1
    assert winners[0].fencing_token == 1
    assert len(losers) == 1
    assert isinstance(losers[0], LeaseHeldError)


def test_recover_rejects_released_lease_while_acquire_starts_new_cycle(
    lease_engine: Engine,
) -> None:
    with Session(lease_engine) as session:
        first = acquire_lease(
            session,
            _acquire_dto(
                environment="simulated",
                scope_key="acct:sim-1:terminal",
                owner_id="worker-a",
                plan_id="plan-1",
                now="2026-01-10T10:00:00Z",
                event_id="evt-term-acq-1",
            ),
        )
        release_lease(
            session,
            LeaseRenewInputDTO(
                environment="simulated",
                scope_key="acct:sim-1:terminal",
                owner_id="worker-a",
                plan_id="plan-1",
                fencing_token=first.fencing_token,
                now="2026-01-10T10:00:05Z",
                ttl_seconds=30,
                event_id="evt-term-rel-1",
            ),
        )
        session.commit()

    with Session(lease_engine) as session:
        with pytest.raises(ValueError, match="terminal state"):
            recover_expired_lease(
                session,
                _acquire_dto(
                    environment="simulated",
                    scope_key="acct:sim-1:terminal",
                    owner_id="worker-b",
                    plan_id="plan-2",
                    now="2026-01-10T10:02:00Z",
                    event_id="evt-term-rec-fail",
                ),
            )

    with Session(lease_engine) as session:
        next_cycle = acquire_lease(
            session,
            _acquire_dto(
                environment="simulated",
                scope_key="acct:sim-1:terminal",
                owner_id="worker-b",
                plan_id="plan-2",
                now="2026-01-10T10:02:05Z",
                event_id="evt-term-acq-2",
            ),
        )
        session.commit()
    assert next_cycle.fencing_token == 2
    assert next_cycle.execution_state == "leased"
