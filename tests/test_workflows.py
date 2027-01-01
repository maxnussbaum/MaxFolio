"""Temporal workflow replay, time-skipping, and fault-injection tests (M04a, Q522, Q673)."""

from __future__ import annotations

import asyncio
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace
from typing import Final, cast

import pytest
from maxfolio.db import DepositInvestmentBatchRecord
from maxfolio.degradation import (
    CheckpointDTO,
    CheckpointLookupInputDTO,
    CheckpointWriteInputDTO,
    GuardCheckInputDTO,
    ResilientStepDTO,
    ResilientWorkflowInputDTO,
    ResourceDecisionDTO,
    UnresolvedFailureDTO,
    UnresolvedFailureInputDTO,
)
from maxfolio.leases import (
    LEASE_EXPIRED_ERROR_TYPE,
    UNKNOWN_SUBMISSION_ERROR_TYPE,
    ExecutionState,
    LeaseAcquireInputDTO,
    LeaseRecordDTO,
    MarkUnknownInputDTO,
    OwnershipInputDTO,
    ReconcileInputDTO,
    RecoverCommitInputDTO,
    RecoverCommitResultDTO,
    ReservationRecordDTO,
    ReservationSpecDTO,
)
from maxfolio.outcomes import (
    EffectAttemptDTO,
    EffectReceiptDTO,
)
from maxfolio.scheduler import (
    CLOCK_DRIFT_ERROR_TYPE,
    ScheduleCycleInputDTO,
    ScheduleCycleOutcomeDTO,
)
from maxfolio.workflow import (
    CheckpointableResilientWorkflow,
    DepositInvestmentWorkflow,
    RecoverableExecutionWorkflow,
    ScheduledPolicyWorkflow,
)
from sqlalchemy.sql import Select
from temporalio import activity
from temporalio.api.enums.v1 import EventType
from temporalio.client import Client, WorkflowHistory
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import ApplicationError
from temporalio.testing import WorkflowEnvironment
from temporalio.worker import Replayer, Worker

FIXTURE_PATH: Final[Path] = (
    Path(__file__).resolve().parent / "fixtures" / "recoverable_execution_history.json"
)
SCHEDULE_FIXTURE_PATH: Final[Path] = (
    Path(__file__).resolve().parent / "fixtures" / "scheduled_work_history.json"
)


def test_process_deposit_batch_activity_uses_explicit_evaluation_time(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio import activities as activities_mod
    from sqlalchemy.engine import Engine
    from sqlalchemy.orm import Session as SQLAlchemySession

    class FakeSession:
        def __enter__(self) -> FakeSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def commit(self) -> None:
            return None

        def rollback(self) -> None:
            return None

    fake_session = FakeSession()
    engine = cast(Engine, object())
    monkeypatch.setattr(activities_mod, "engine", lambda: engine)

    def make_session(_engine: Engine) -> SQLAlchemySession:
        return cast(SQLAlchemySession, fake_session)

    monkeypatch.setattr(activities_mod, "Session", make_session)
    observed: list[datetime] = []

    def process_batch(
        _session: SQLAlchemySession, batch_id: str, *, evaluated_at: datetime
    ) -> dict[str, object]:
        assert batch_id == "dib-explicit-time"
        observed.append(evaluated_at)
        return {"status": "graph_created", "scheduled_for": None}

    monkeypatch.setattr(activities_mod, "process_due_batch", process_batch)

    outcome = activities_mod.process_deposit_batch_activity(
        "dib-explicit-time", "2026-07-07T13:31:00Z"
    )

    assert outcome == {"status": "graph_created", "scheduled_for": None}
    assert observed == [datetime(2026, 7, 7, 13, 31, tzinfo=UTC)]


@pytest.mark.asyncio
async def test_deposit_investment_workflow_waits_and_observes_cancellation() -> None:
    calls: list[str] = []
    evaluation_times: list[str] = []
    scheduled_for = (datetime.now(UTC) + timedelta(seconds=10)).isoformat()

    @activity.defn(name="get_deposit_batch_schedule_activity")
    async def get_schedule(batch_id: str) -> dict[str, object]:
        calls.append(f"schedule:{batch_id}")
        return {"status": "scheduled", "scheduled_for": scheduled_for}

    @activity.defn(name="process_deposit_batch_activity")
    async def process_batch(batch_id: str, evaluated_at: str) -> dict[str, object]:
        calls.append(f"process:{batch_id}")
        evaluation_times.append(evaluated_at)
        return {"status": "graph_created", "scheduled_for": None}

    @activity.defn(name="get_deposit_batch_schedule_activity")
    async def get_cancelled_schedule(batch_id: str) -> dict[str, object]:
        calls.append(f"cancelled:{batch_id}")
        return {"status": "cancelled", "scheduled_for": scheduled_for}

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m11a-deposit-test",
            workflows=[DepositInvestmentWorkflow],
            activities=[get_schedule, process_batch],
        ):
            outcome = await env.client.execute_workflow(
                DepositInvestmentWorkflow.run,
                {"batch_id": "dib-test"},
                id="deposit-workflow-test",
                task_queue="m11a-deposit-test",
            )
        async with Worker(
            env.client,
            task_queue="m11a-cancel-test",
            workflows=[DepositInvestmentWorkflow],
            activities=[get_cancelled_schedule, process_batch],
        ):
            cancelled = await env.client.execute_workflow(
                DepositInvestmentWorkflow.run,
                {"batch_id": "dib-cancelled"},
                id="deposit-cancel-workflow-test",
                task_queue="m11a-cancel-test",
            )

    assert outcome == {"batch_id": "dib-test", "status": "graph_created"}
    assert cancelled == {"batch_id": "dib-cancelled", "status": "cancelled"}
    assert calls.count("process:dib-test") == 1
    assert len(evaluation_times) == 1
    assert evaluation_times[0].endswith("Z")
    assert "process:dib-cancelled" not in calls


@pytest.mark.asyncio
async def test_deposit_investment_workflow_retries_awaiting_calendar_batches() -> None:
    processed: list[str] = []

    @activity.defn(name="get_deposit_batch_schedule_activity")
    async def get_awaiting_schedule(batch_id: str) -> dict[str, object]:
        return {"status": "awaiting_reassessment", "scheduled_for": None}

    @activity.defn(name="process_deposit_batch_activity")
    async def reassess_batch(batch_id: str, _evaluated_at: str) -> dict[str, object]:
        processed.append(batch_id)
        return {"status": "graph_created", "scheduled_for": None}

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m11a-awaiting-test",
            workflows=[DepositInvestmentWorkflow],
            activities=[get_awaiting_schedule, reassess_batch],
        ):
            outcome = await env.client.execute_workflow(
                DepositInvestmentWorkflow.run,
                {"batch_id": "dib-awaiting"},
                id="deposit-awaiting-workflow-test",
                task_queue="m11a-awaiting-test",
            )

    assert outcome == {"batch_id": "dib-awaiting", "status": "graph_created"}
    assert processed == ["dib-awaiting"]


@pytest.mark.asyncio
async def test_deposit_investment_workflow_rolls_over_long_reassessment_history() -> (
    None
):
    schedule_calls = 0

    @activity.defn(name="get_deposit_batch_schedule_activity")
    async def get_awaiting_then_completed_schedule(
        _batch_id: str,
    ) -> dict[str, object]:
        nonlocal schedule_calls
        schedule_calls += 1
        if schedule_calls <= 120:
            return {"status": "awaiting_reassessment", "scheduled_for": None}
        return {"status": "graph_created", "scheduled_for": None}

    @activity.defn(name="process_deposit_batch_activity")
    async def keep_waiting(_batch_id: str, _evaluated_at: str) -> dict[str, object]:
        return {"status": "awaiting_reassessment", "scheduled_for": None}

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m11a-history-rollover-test",
            workflows=[DepositInvestmentWorkflow],
            activities=[get_awaiting_then_completed_schedule, keep_waiting],
        ):
            handle = await env.client.start_workflow(
                DepositInvestmentWorkflow.run,
                {"batch_id": "dib-history-rollover"},
                id="deposit-history-rollover-workflow-test",
                task_queue="m11a-history-rollover-test",
            )
            first_run_id = handle.result_run_id
            assert first_run_id is not None
            outcome = await handle.result()
            history = await env.client.get_workflow_handle(
                handle.id, run_id=first_run_id
            ).fetch_history()

    assert outcome == {"batch_id": "dib-history-rollover", "status": "graph_created"}
    assert any(
        event.event_type == EventType.EVENT_TYPE_WORKFLOW_EXECUTION_CONTINUED_AS_NEW
        for event in history.events
    )


@pytest.mark.asyncio
async def test_deposit_investment_workflow_reassesses_scheduled_batch_without_window() -> (
    None
):
    processed: list[str] = []

    @activity.defn(name="get_deposit_batch_schedule_activity")
    async def get_missing_window(batch_id: str) -> dict[str, object]:
        return {"status": "scheduled", "scheduled_for": None}

    @activity.defn(name="process_deposit_batch_activity")
    async def reassess(batch_id: str, _evaluated_at: str) -> dict[str, object]:
        processed.append(batch_id)
        return {"status": "graph_created", "scheduled_for": None}

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m11a-scheduled-missing-window-test",
            workflows=[DepositInvestmentWorkflow],
            activities=[get_missing_window, reassess],
        ):
            outcome = await env.client.execute_workflow(
                DepositInvestmentWorkflow.run,
                {"batch_id": "dib-scheduled-missing-window"},
                id="deposit-scheduled-missing-window-workflow-test",
                task_queue="m11a-scheduled-missing-window-test",
            )

    assert outcome == {
        "batch_id": "dib-scheduled-missing-window",
        "status": "graph_created",
    }
    assert processed == ["dib-scheduled-missing-window"]


@pytest.mark.asyncio
async def test_deposit_dispatcher_recovers_awaiting_calendar_batches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio import runtime

    statements: list[str] = []
    dispatched: list[str] = []
    stop_event = asyncio.Event()

    class FakeSession:
        def __init__(self, _engine: object) -> None:
            return None

        def __enter__(self) -> FakeSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def scalars(
            self, statement: Select[tuple[DepositInvestmentBatchRecord]]
        ) -> object:
            statements.append(
                str(statement.compile(compile_kwargs={"literal_binds": True}))
            )

            class ScalarRows:
                def all(self) -> list[DepositInvestmentBatchRecord]:
                    return [
                        cast(
                            DepositInvestmentBatchRecord,
                            SimpleNamespace(batch_id="dib-awaiting"),
                        ),
                        cast(
                            DepositInvestmentBatchRecord,
                            SimpleNamespace(batch_id="dib-next"),
                        ),
                    ]

            return ScalarRows()

    class FakeClient:
        async def start_workflow(
            self, _workflow: object, payload: dict[str, str], **_kwargs: object
        ) -> None:
            dispatched.append(payload["batch_id"])
            stop_event.set()

    monkeypatch.setattr(runtime, "Session", FakeSession)
    monkeypatch.setattr(runtime, "engine", lambda: object())

    await runtime.dispatch_deposit_investment_workflows(
        cast(Client, FakeClient()), stop_event
    )

    assert "awaiting_reassessment" in statements[0]
    assert dispatched == ["dib-awaiting"]


@pytest.mark.asyncio
async def test_deposit_dispatcher_pages_past_first_500_active_batches(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from maxfolio import runtime

    statements: list[str] = []
    dispatched: list[str] = []
    stop_event = asyncio.Event()
    pages = [
        [f"dib-{index:04}" for index in range(500)],
        ["dib-0500", "dib-0501"],
        [],
    ]
    query_count = 0

    class FakeSession:
        def __init__(self, _engine: object) -> None:
            return None

        def __enter__(self) -> FakeSession:
            return self

        def __exit__(self, *_args: object) -> None:
            return None

        def scalars(
            self, statement: Select[tuple[DepositInvestmentBatchRecord]]
        ) -> object:
            nonlocal query_count
            statements.append(
                str(statement.compile(compile_kwargs={"literal_binds": True}))
            )
            ids = pages[query_count]
            query_count += 1

            class ScalarRows:
                def all(self) -> list[DepositInvestmentBatchRecord]:
                    return [
                        cast(
                            DepositInvestmentBatchRecord,
                            SimpleNamespace(batch_id=batch_id),
                        )
                        for batch_id in ids
                    ]

            return ScalarRows()

    class FakeClient:
        async def start_workflow(
            self, _workflow: object, args: object, **_kwargs: object
        ) -> None:
            assert isinstance(args, dict)
            payload = cast(dict[str, object], args)
            dispatched.append(str(payload["batch_id"]))
            if len(dispatched) == 502:
                stop_event.set()

    monkeypatch.setattr(runtime, "Session", FakeSession)
    monkeypatch.setattr(runtime, "engine", lambda: object())

    await runtime.dispatch_deposit_investment_workflows(
        cast(Client, FakeClient()), stop_event
    )

    assert len(dispatched) == 502
    assert len(set(dispatched)) == 502
    assert len(statements) == 2
    assert "LIMIT 500" in statements[0]
    assert "deposit_investment_batches.batch_id > 'dib-0499'" in statements[1]


@pytest.mark.parametrize(
    (
        "fail_dispatcher",
        "fail_dispatcher_during_shutdown",
        "fail_worker",
        "worker_returns_normally",
        "fail_during_shutdown",
        "fail_shutdown",
        "stop_before_return",
        "fail_shutdown_sibling",
    ),
    [
        (True, False, False, False, False, False, False, False),
        (False, False, False, False, False, False, False, False),
        (False, False, True, False, False, False, False, False),
        (True, False, False, False, False, False, True, False),
        (False, False, False, False, False, False, True, False),
        (True, False, True, False, False, False, False, False),
        (False, False, False, True, False, False, False, False),
        (False, False, False, False, True, False, False, False),
        (False, False, False, False, False, True, True, False),
        (False, False, True, False, False, False, False, True),
        (False, True, True, False, False, False, False, False),
    ],
)
@pytest.mark.asyncio
async def test_runtime_propagates_supervised_task_failures(
    monkeypatch: pytest.MonkeyPatch,
    fail_dispatcher: bool,
    fail_dispatcher_during_shutdown: bool,
    fail_worker: bool,
    worker_returns_normally: bool,
    fail_during_shutdown: bool,
    fail_shutdown: bool,
    stop_before_return: bool,
    fail_shutdown_sibling: bool,
) -> None:
    from maxfolio import runtime

    worker_count = 0
    dispatcher_shutdown_signal = asyncio.Event()
    shutdown_after_completion: list[int] = []

    async def fake_connect() -> object:
        return object()

    class FakeWorker:
        def __init__(self, *_args: object, **_kwargs: object) -> None:
            nonlocal worker_count
            self.worker_index = worker_count
            worker_count += 1
            self.stopping = asyncio.Event()
            self.shutdown_release = asyncio.Event()
            self.run_finished = False

        async def run(self) -> None:
            try:
                if fail_worker and self.worker_index == 4:
                    raise RuntimeError("synthetic worker failure")
                if worker_returns_normally:
                    return
                if fail_during_shutdown:
                    await self.shutdown_release.wait()
                    raise RuntimeError("synthetic worker shutdown failure")
                if fail_shutdown_sibling and self.worker_index == 0:
                    await self.shutdown_release.wait()
                    raise RuntimeError("synthetic worker shutdown failure")
                await self.stopping.wait()
            finally:
                self.run_finished = True

        async def shutdown(self) -> None:
            if self.run_finished:
                shutdown_after_completion.append(self.worker_index)
            self.stopping.set()
            if fail_dispatcher_during_shutdown:
                dispatcher_shutdown_signal.set()
                await asyncio.sleep(0)
            if fail_during_shutdown:
                self.shutdown_release.set()
                await asyncio.sleep(0)
            if fail_shutdown_sibling and self.worker_index == 0:
                self.shutdown_release.set()
            if fail_shutdown:
                raise RuntimeError("synthetic worker shutdown failure")

    async def dispatch(_client: object, _stop_event: asyncio.Event) -> None:
        if fail_dispatcher_during_shutdown:
            await dispatcher_shutdown_signal.wait()
            raise RuntimeError("synthetic deposit dispatcher shutdown failure")
        if fail_during_shutdown:
            _stop_event.set()
            return
        if fail_worker and not fail_dispatcher:
            await _stop_event.wait()
            return
        if worker_returns_normally:
            await _stop_event.wait()
        if stop_before_return:
            _stop_event.set()
        if fail_dispatcher:
            raise RuntimeError("synthetic deposit dispatcher failure")

    monkeypatch.setattr(runtime, "connect", fake_connect)
    monkeypatch.setattr(runtime, "Worker", FakeWorker)
    monkeypatch.setattr(runtime, "dispatch_deposit_investment_workflows", dispatch)

    expected = None
    if fail_dispatcher:
        expected = "synthetic deposit dispatcher failure"
    elif fail_worker:
        expected = "synthetic worker failure"
    elif fail_during_shutdown:
        expected = "synthetic worker shutdown failure"
    elif fail_shutdown:
        expected = "synthetic worker shutdown failure"
    elif fail_shutdown_sibling:
        expected = "synthetic worker failure"
    elif worker_returns_normally:
        expected = "worker exited unexpectedly"
    elif not stop_before_return:
        expected = "dispatcher exited unexpectedly"
    if expected is None:
        await runtime.serve()
    else:
        with pytest.raises(RuntimeError, match=expected):
            await runtime.serve()

    assert shutdown_after_completion == []


def _sample_input(
    *,
    idempotency_key: str = "idem-wf-1",
    scope_key: str = "acct:sim-1:rebalance",
) -> OwnershipInputDTO:
    return OwnershipInputDTO(
        environment="simulated",
        scope_key=scope_key,
        idempotency_key=idempotency_key,
        initial_worker_id="worker-a",
        recovery_worker_id="worker-b",
        initial_plan_id="plan-1",
        recovery_plan_id="plan-2",
        effect_type="synthetic_check",
        outcome_payload={"step": "rebalance", "ok": True},
        ttl_seconds=10,
        retry_backoff_seconds=15,
        reservations=(
            ReservationSpecDTO(
                reservation_id="res-1",
                reservation_key="rk-1",
                resource_kind="cash",
                resource_key="USD:sim-1",
                amount_str="500.00",
            ),
        ),
    )


def _make_lease(
    payload: LeaseAcquireInputDTO,
    *,
    token: int,
    state: ExecutionState = "leased",
) -> LeaseRecordDTO:
    return LeaseRecordDTO(
        environment=payload.environment,
        scope_key=payload.scope_key,
        fencing_token=token,
        owner_id=payload.owner_id,
        plan_id=payload.plan_id,
        execution_state=state,
        lease_acquired_at=payload.now,
        lease_expires_at=payload.now,
        heartbeat_at=payload.now,
        updated_at=payload.now,
        reservations=(
            ReservationRecordDTO(
                reservation_id="res-1",
                environment=payload.environment,
                reservation_key="rk-1",
                scope_key=payload.scope_key,
                plan_id=payload.plan_id,
                fencing_token=token,
                resource_kind="cash",
                resource_key="USD:sim-1",
                amount_str="500.00",
                status="held",
                receipt_id=None,
                created_at=payload.now,
                updated_at=payload.now,
            ),
        ),
    )


def _make_commit_result(
    payload: RecoverCommitInputDTO,
    *,
    was_deduplicated: bool = False,
) -> RecoverCommitResultDTO:
    receipt = EffectReceiptDTO(
        receipt_id=payload.receipt_id,
        environment=payload.environment,
        idempotency_key=payload.idempotency_key,
        scope_key=payload.scope_key,
        fencing_token=payload.fencing_token,
        worker_id=payload.worker_id,
        effect_type=payload.effect_type,
        payload_hash="a" * 64,
        outcome_payload=payload.outcome_payload,
        committed_at=payload.now,
    )
    attempt = EffectAttemptDTO(
        attempt_id=payload.attempt_id,
        environment=payload.environment,
        idempotency_key=payload.idempotency_key,
        scope_key=payload.scope_key,
        receipt_id=payload.receipt_id,
        worker_id=payload.worker_id,
        fencing_token=payload.fencing_token,
        outcome_status="deduplicated_replay" if was_deduplicated else "committed",
        payload_hash="a" * 64,
        detail={},
        recorded_at=payload.now,
    )
    lease = LeaseRecordDTO(
        environment=payload.environment,
        scope_key=payload.scope_key,
        fencing_token=payload.fencing_token,
        owner_id=payload.worker_id,
        plan_id=payload.plan_id,
        execution_state="completed",
        lease_acquired_at=payload.now,
        lease_expires_at=payload.now,
        heartbeat_at=payload.now,
        updated_at=payload.now,
        reservations=(),
    )
    res = ReservationRecordDTO(
        reservation_id="res-1",
        environment=payload.environment,
        reservation_key="rk-1",
        scope_key=payload.scope_key,
        plan_id=payload.plan_id,
        fencing_token=payload.fencing_token,
        resource_kind="cash",
        resource_key="USD:sim-1",
        amount_str="500.00",
        status="consumed",
        receipt_id=payload.receipt_id,
        created_at=payload.now,
        updated_at=payload.now,
    )
    return RecoverCommitResultDTO(
        receipt=receipt,
        outbox_entries=(),
        attempt=attempt,
        was_deduplicated=was_deduplicated,
        lease=lease,
        consumed_reservations=(res,),
    )


@pytest.mark.asyncio
async def test_workflow_recovers_after_lease_expiry_and_preserves_reservations() -> (
    None
):
    acquire_calls: list[tuple[str, str]] = []
    commit_calls: list[tuple[str, str, int]] = []

    @activity.defn(name="acquire_execution_lease")
    async def stub_acquire(payload: LeaseAcquireInputDTO) -> LeaseRecordDTO:
        acquire_calls.append((payload.owner_id, payload.plan_id))
        return _make_lease(payload, token=len(acquire_calls))

    @activity.defn(name="mark_execution_unknown")
    async def stub_mark_unknown(payload: MarkUnknownInputDTO) -> LeaseRecordDTO:
        raise AssertionError(f"unexpected mark_unknown: {payload}")

    @activity.defn(name="reconcile_execution_lease")
    async def stub_reconcile(payload: ReconcileInputDTO) -> LeaseRecordDTO:
        raise AssertionError(f"unexpected reconcile: {payload}")

    @activity.defn(name="commit_execution_outcome")
    async def stub_commit(payload: RecoverCommitInputDTO) -> RecoverCommitResultDTO:
        commit_calls.append((payload.worker_id, payload.plan_id, payload.fencing_token))
        if payload.fencing_token == 1:
            raise ApplicationError(
                "lease expired before commit",
                type=LEASE_EXPIRED_ERROR_TYPE,
                non_retryable=True,
            )
        return _make_commit_result(payload)

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m04a-test",
            workflows=[RecoverableExecutionWorkflow],
            activities=[stub_acquire, stub_mark_unknown, stub_reconcile, stub_commit],
        ):
            outcome = await env.client.execute_workflow(
                RecoverableExecutionWorkflow.run,
                _sample_input(),
                id="wf-recover-1",
                task_queue="m04a-test",
            )

    assert acquire_calls == [("worker-a", "plan-1"), ("worker-b", "plan-2")]
    assert commit_calls == [("worker-a", "plan-1", 1), ("worker-b", "plan-2", 2)]
    assert outcome.fencing_token == 2
    assert outcome.owner_id == "worker-b"
    assert outcome.plan_id == "plan-2"
    assert outcome.preserved_reservation_ids == ("res-1",)
    assert outcome.was_recovered is True
    assert outcome.reconciled_unknown is False
    assert outcome.was_deduplicated is False


@pytest.mark.asyncio
async def test_workflow_reconciles_unknown_submission_before_recovery() -> None:
    events: list[str] = []

    @activity.defn(name="acquire_execution_lease")
    async def stub_acquire(payload: LeaseAcquireInputDTO) -> LeaseRecordDTO:
        events.append(f"acquire:{payload.owner_id}:{payload.plan_id}")
        token = 1 if payload.owner_id == "worker-a" else 2
        return _make_lease(payload, token=token)

    @activity.defn(name="mark_execution_unknown")
    async def stub_mark_unknown(payload: MarkUnknownInputDTO) -> LeaseRecordDTO:
        events.append(f"unknown:{payload.owner_id}:{payload.fencing_token}")
        return LeaseRecordDTO(
            environment=payload.environment,
            scope_key=payload.scope_key,
            fencing_token=payload.fencing_token,
            owner_id=payload.owner_id,
            plan_id=payload.plan_id,
            execution_state="submitted_unknown",
            lease_acquired_at=payload.now,
            lease_expires_at=payload.now,
            heartbeat_at=payload.now,
            updated_at=payload.now,
            reservations=(),
        )

    @activity.defn(name="reconcile_execution_lease")
    async def stub_reconcile(payload: ReconcileInputDTO) -> LeaseRecordDTO:
        events.append(f"reconcile:{payload.reconciler_id}")
        return LeaseRecordDTO(
            environment=payload.environment,
            scope_key=payload.scope_key,
            fencing_token=1,
            owner_id="worker-a",
            plan_id="plan-1",
            execution_state="reconciling",
            lease_acquired_at=payload.now,
            lease_expires_at=payload.now,
            heartbeat_at=payload.now,
            updated_at=payload.now,
            reservations=(),
        )

    @activity.defn(name="commit_execution_outcome")
    async def stub_commit(payload: RecoverCommitInputDTO) -> RecoverCommitResultDTO:
        events.append(f"commit:{payload.worker_id}:{payload.fencing_token}")
        if payload.fencing_token == 1:
            raise ApplicationError(
                "dropped ack after send",
                type=UNKNOWN_SUBMISSION_ERROR_TYPE,
                non_retryable=True,
            )
        return _make_commit_result(payload)

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m04a-unknown",
            workflows=[RecoverableExecutionWorkflow],
            activities=[stub_acquire, stub_mark_unknown, stub_reconcile, stub_commit],
        ):
            outcome = await env.client.execute_workflow(
                RecoverableExecutionWorkflow.run,
                _sample_input(idempotency_key="idem-wf-unk"),
                id="wf-unknown-1",
                task_queue="m04a-unknown",
            )

    assert events == [
        "acquire:worker-a:plan-1",
        "commit:worker-a:1",
        "unknown:worker-a:1",
        "reconcile:worker-b",
        "acquire:worker-b:plan-2",
        "commit:worker-b:2",
    ]
    assert outcome.was_recovered is True
    assert outcome.reconciled_unknown is True
    assert outcome.fencing_token == 2


@pytest.mark.asyncio
async def test_replay_serialized_known_good_workflow_history() -> None:
    assert FIXTURE_PATH.exists(), f"Missing history fixture: {FIXTURE_PATH}"
    history = WorkflowHistory.from_json(
        "wf-recover-fixture",
        FIXTURE_PATH.read_text(encoding="utf-8"),
    )
    assert len(history.events) > 0
    assert history.events[-1].HasField("workflow_execution_completed_event_attributes")
    replayer = Replayer(
        workflows=[RecoverableExecutionWorkflow],
        data_converter=pydantic_data_converter,
    )
    await replayer.replay_workflow(history)


@pytest.mark.asyncio
async def test_workflow_truncates_oversized_unknown_submission_reason() -> None:
    recorded_reasons: list[str] = []

    @activity.defn(name="acquire_execution_lease")
    async def stub_acquire(payload: LeaseAcquireInputDTO) -> LeaseRecordDTO:
        token = 1 if payload.owner_id == "worker-a" else 2
        return _make_lease(payload, token=token)

    @activity.defn(name="mark_execution_unknown")
    async def stub_mark_unknown(payload: MarkUnknownInputDTO) -> LeaseRecordDTO:
        recorded_reasons.append(payload.reason)
        return LeaseRecordDTO(
            environment=payload.environment,
            scope_key=payload.scope_key,
            fencing_token=payload.fencing_token,
            owner_id=payload.owner_id,
            plan_id=payload.plan_id,
            execution_state="submitted_unknown",
            lease_acquired_at=payload.now,
            lease_expires_at=payload.now,
            heartbeat_at=payload.now,
            updated_at=payload.now,
            reservations=(),
        )

    @activity.defn(name="reconcile_execution_lease")
    async def stub_reconcile(payload: ReconcileInputDTO) -> LeaseRecordDTO:
        return LeaseRecordDTO(
            environment=payload.environment,
            scope_key=payload.scope_key,
            fencing_token=1,
            owner_id="worker-a",
            plan_id="plan-1",
            execution_state="reconciling",
            lease_acquired_at=payload.now,
            lease_expires_at=payload.now,
            heartbeat_at=payload.now,
            updated_at=payload.now,
            reservations=(),
        )

    @activity.defn(name="commit_execution_outcome")
    async def stub_commit(payload: RecoverCommitInputDTO) -> RecoverCommitResultDTO:
        if payload.fencing_token == 1:
            raise ApplicationError(
                "x" * 400,
                type=UNKNOWN_SUBMISSION_ERROR_TYPE,
                non_retryable=True,
            )
        return _make_commit_result(payload)

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m04a-unknown-long",
            workflows=[RecoverableExecutionWorkflow],
            activities=[stub_acquire, stub_mark_unknown, stub_reconcile, stub_commit],
        ):
            outcome = await env.client.execute_workflow(
                RecoverableExecutionWorkflow.run,
                _sample_input(idempotency_key="idem-wf-unk-long"),
                id="wf-unknown-long",
                task_queue="m04a-unknown-long",
            )

    assert len(recorded_reasons) == 1
    assert len(recorded_reasons[0]) == 256
    assert outcome.reconciled_unknown is True
    assert outcome.was_recovered is True


@pytest.mark.asyncio
async def test_scheduled_policy_workflow_handles_clock_drift_without_retry() -> None:
    calls = 0

    @activity.defn(name="materialize_scheduled_work")
    async def stub_materialize(
        payload: ScheduleCycleInputDTO,
    ) -> ScheduleCycleOutcomeDTO:
        nonlocal calls
        calls += 1
        raise ApplicationError(
            "clock drift exceeded",
            type=CLOCK_DRIFT_ERROR_TYPE,
            non_retryable=True,
        )

    payload = ScheduleCycleInputDTO(
        environment="simulated",
        window_start="2026-01-02T10:00:00Z",
        window_end="2026-01-02T11:00:00Z",
        processing_time="2026-01-02T11:00:30Z",
        reference_time="2026-01-02T11:00:00Z",
        max_clock_drift_seconds=5,
        cycle_id="wf-drift-1",
    )
    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m04b-drift",
            workflows=[ScheduledPolicyWorkflow],
            activities=[stub_materialize],
        ):
            outcome = await env.client.execute_workflow(
                ScheduledPolicyWorkflow.run,
                payload,
                id="wf-schedule-drift",
                task_queue="m04b-drift",
            )

    assert calls == 1
    assert outcome.clock_drift_blocked is True
    assert outcome.materialized_run_ids == ()


@pytest.mark.asyncio
async def test_replay_serialized_scheduled_work_workflow_history() -> None:
    assert SCHEDULE_FIXTURE_PATH.exists(), (
        f"Missing history fixture: {SCHEDULE_FIXTURE_PATH}"
    )
    history = WorkflowHistory.from_json(
        "wf-schedule-fixture",
        SCHEDULE_FIXTURE_PATH.read_text(encoding="utf-8"),
    )
    assert len(history.events) > 0
    assert history.events[-1].HasField("workflow_execution_completed_event_attributes")
    replayer = Replayer(
        workflows=[ScheduledPolicyWorkflow],
        data_converter=pydantic_data_converter,
    )
    await replayer.replay_workflow(history)


# ---------------------------------------------------------------------------
# M04c: CheckpointableResilientWorkflow (Q378-Q385)
# ---------------------------------------------------------------------------


@pytest.mark.asyncio
async def test_resilient_workflow_blocks_side_effect_on_storage_loss() -> None:
    recorded_failures: list[UnresolvedFailureInputDTO] = []
    saved_checkpoints: list[CheckpointWriteInputDTO] = []

    @activity.defn(name="load_checkpoint_activity")
    async def stub_load(payload: CheckpointLookupInputDTO) -> CheckpointDTO | None:
        return None

    @activity.defn(name="check_degradation_guard_activity")
    async def stub_guard(payload: GuardCheckInputDTO) -> ResourceDecisionDTO:
        return ResourceDecisionDTO(
            allow_effects=False,
            allow_writes=False,
            pause_research=False,
            persistence_state="unavailable",
            disk_state="healthy",
            memory_state="healthy",
            clock_state="healthy",
            reason_codes=("persistence_unwritable",),
        )

    @activity.defn(name="record_unresolved_failure_activity")
    async def stub_fail(payload: UnresolvedFailureInputDTO) -> UnresolvedFailureDTO:
        recorded_failures.append(payload)
        return UnresolvedFailureDTO(
            environment=payload.environment,
            failure_id=payload.failure_id,
            workflow_id=payload.workflow_id,
            operation_kind=payload.operation_kind,
            classification=payload.classification,
            retry_attempts=payload.retry_attempts,
            sanitized_reason=payload.sanitized_reason,
            resolved=False,
            resolution_note=None,
            occurred_at=payload.now,
            resolved_at=None,
        )

    @activity.defn(name="save_checkpoint_activity")
    async def stub_save(payload: CheckpointWriteInputDTO) -> CheckpointDTO:
        saved_checkpoints.append(payload)
        return CheckpointDTO(
            environment=payload.environment,
            workflow_id=payload.workflow_id,
            step_index=payload.step_index,
            cursor_key=payload.cursor_key,
            completed_steps=payload.completed_steps,
            drain_requested=payload.drain_requested,
            status=payload.status,
            fencing_token=payload.fencing_token,
            updated_at=payload.now,
        )

    wf_input = ResilientWorkflowInputDTO(
        environment="simulated",
        workflow_id="wf-storage-loss",
        steps=(
            ResilientStepDTO(step_key="step-1", operation_kind="side_effect"),
            ResilientStepDTO(step_key="step-2", operation_kind="checkpoint"),
        ),
    )

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m04c-storage-loss",
            workflows=[CheckpointableResilientWorkflow],
            activities=[stub_load, stub_guard, stub_fail, stub_save],
        ):
            outcome = await env.client.execute_workflow(
                CheckpointableResilientWorkflow.run,
                wf_input,
                id="wf-storage-loss-run",
                task_queue="m04c-storage-loss",
            )

    assert outcome.status == "paused"
    assert outcome.completed_steps == ()
    assert outcome.blocked_reason == "persistence_unwritable"
    assert recorded_failures == []
    assert saved_checkpoints == []


@pytest.mark.asyncio
async def test_resilient_workflow_pauses_research_under_memory_pressure() -> None:
    saved_checkpoints: list[CheckpointWriteInputDTO] = []

    @activity.defn(name="load_checkpoint_activity")
    async def stub_load(payload: CheckpointLookupInputDTO) -> CheckpointDTO | None:
        return None

    @activity.defn(name="check_degradation_guard_activity")
    async def stub_guard(payload: GuardCheckInputDTO) -> ResourceDecisionDTO:
        return ResourceDecisionDTO(
            allow_effects=True,
            allow_writes=True,
            pause_research=True,
            persistence_state="healthy",
            disk_state="healthy",
            memory_state="paused",
            clock_state="healthy",
            reason_codes=("memory_pressure",),
        )

    @activity.defn(name="record_unresolved_failure_activity")
    async def stub_fail(payload: UnresolvedFailureInputDTO) -> UnresolvedFailureDTO:
        return UnresolvedFailureDTO(
            environment=payload.environment,
            failure_id=payload.failure_id,
            workflow_id=payload.workflow_id,
            operation_kind=payload.operation_kind,
            classification=payload.classification,
            retry_attempts=payload.retry_attempts,
            sanitized_reason=payload.sanitized_reason,
            resolved=False,
            resolution_note=None,
            occurred_at=payload.now,
            resolved_at=None,
        )

    @activity.defn(name="save_checkpoint_activity")
    async def stub_save(payload: CheckpointWriteInputDTO) -> CheckpointDTO:
        saved_checkpoints.append(payload)
        return CheckpointDTO(
            environment=payload.environment,
            workflow_id=payload.workflow_id,
            step_index=payload.step_index,
            cursor_key=payload.cursor_key,
            completed_steps=payload.completed_steps,
            drain_requested=payload.drain_requested,
            status=payload.status,
            fencing_token=payload.fencing_token,
            updated_at=payload.now,
        )

    wf_input = ResilientWorkflowInputDTO(
        environment="research",
        workflow_id="wf-mem-pressure",
        steps=(
            ResilientStepDTO(step_key="read-1", operation_kind="read_only"),
            ResilientStepDTO(step_key="sweep-2", operation_kind="research"),
        ),
    )

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m04c-mem",
            workflows=[CheckpointableResilientWorkflow],
            activities=[stub_load, stub_guard, stub_fail, stub_save],
        ):
            outcome = await env.client.execute_workflow(
                CheckpointableResilientWorkflow.run,
                wf_input,
                id="wf-mem-pressure-run",
                task_queue="m04c-mem",
            )

    assert outcome.status == "paused"
    assert outcome.completed_steps == ("read-1",)
    assert outcome.blocked_reason == "memory_pressure"
    assert saved_checkpoints[-1].step_index == 1


@pytest.mark.asyncio
async def test_resilient_workflow_drains_and_resumes_from_checkpoint() -> None:
    store: dict[str, CheckpointDTO] = {}

    @activity.defn(name="load_checkpoint_activity")
    async def stub_load(payload: CheckpointLookupInputDTO) -> CheckpointDTO | None:
        return store.get(payload.workflow_id)

    @activity.defn(name="check_degradation_guard_activity")
    async def stub_guard(payload: GuardCheckInputDTO) -> ResourceDecisionDTO:
        return ResourceDecisionDTO(
            allow_effects=True,
            allow_writes=True,
            pause_research=False,
            persistence_state="healthy",
            disk_state="healthy",
            memory_state="healthy",
            clock_state="healthy",
            reason_codes=(),
        )

    @activity.defn(name="record_unresolved_failure_activity")
    async def stub_fail(payload: UnresolvedFailureInputDTO) -> UnresolvedFailureDTO:
        raise AssertionError(f"unexpected failure: {payload}")

    @activity.defn(name="save_checkpoint_activity")
    async def stub_save(payload: CheckpointWriteInputDTO) -> CheckpointDTO:
        cp = CheckpointDTO(
            environment=payload.environment,
            workflow_id=payload.workflow_id,
            step_index=payload.step_index,
            cursor_key=payload.cursor_key,
            completed_steps=payload.completed_steps,
            drain_requested=payload.drain_requested,
            status=payload.status,
            fencing_token=payload.fencing_token,
            updated_at=payload.now,
        )
        store[payload.workflow_id] = cp
        return cp

    wf_input = ResilientWorkflowInputDTO(
        environment="simulated",
        workflow_id="wf-drain-1",
        steps=(
            ResilientStepDTO(step_key="s1", operation_kind="read_only"),
            ResilientStepDTO(step_key="s2", operation_kind="idempotent_write"),
            ResilientStepDTO(step_key="s3", operation_kind="checkpoint"),
        ),
    )

    # Simulate prior checkpoint after step 1, then resume cleanly to completion.
    store["wf-drain-1"] = CheckpointDTO(
        environment="simulated",
        workflow_id="wf-drain-1",
        step_index=1,
        cursor_key="s2",
        completed_steps=("s1",),
        drain_requested=True,
        status="drained",
        fencing_token=0,
        updated_at="2026-12-27T20:00:00Z",
    )

    async with await WorkflowEnvironment.start_time_skipping(
        data_converter=pydantic_data_converter
    ) as env:
        async with Worker(
            env.client,
            task_queue="m04c-resume",
            workflows=[CheckpointableResilientWorkflow],
            activities=[stub_load, stub_guard, stub_fail, stub_save],
        ):
            outcome = await env.client.execute_workflow(
                CheckpointableResilientWorkflow.run,
                wf_input,
                id="wf-drain-resume-run",
                task_queue="m04c-resume",
            )

    assert outcome.status == "completed"
    assert outcome.last_step_index == 3
    assert outcome.completed_steps == ("s1", "s2", "s3")
