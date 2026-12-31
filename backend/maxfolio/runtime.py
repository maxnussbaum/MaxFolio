import asyncio
import logging
import os
import signal
import sys
from collections.abc import Callable, Sequence
from concurrent.futures import ThreadPoolExecutor
from typing import Literal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session
from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.worker import Worker

from .activities import (
    acquire_execution_lease,
    check_degradation_guard_activity,
    commit_execution_outcome,
    enforce_port_isolation_activity,
    evaluate_capability_health_activity,
    evaluate_freshness_activity,
    evaluate_mode_admission_activity,
    get_deposit_batch_schedule_activity,
    ingest_price_chunk_activity,
    isolate_source_outage_activity,
    load_checkpoint_activity,
    mark_execution_unknown,
    materialize_scheduled_work,
    process_deposit_batch_activity,
    reconcile_execution_lease,
    record_check,
    record_mode_audit_event_activity,
    record_unresolved_failure_activity,
    renew_execution_lease,
    resolve_experiment_cache_activity,
    run_reconciliation_activity,
    save_checkpoint_activity,
    store_experiment_cache_activity,
    transition_scheduled_run_activity,
)
from .db import DepositInvestmentBatchRecord, engine
from .degradation import ResilientWorkflowInputDTO, ResilientWorkflowOutcomeDTO
from .execution_modes import (
    DEFAULT_WORKER_POOL_BUDGETS,
    ExecutionModeDispatchInputDTO,
    ExecutionModeDispatchOutcomeDTO,
    get_mode_policy,
)
from .leases import OwnershipInputDTO, OwnershipOutcomeDTO
from .reconciliation import (
    ReconciliationRecoveryInputDTO,
    ReconciliationRecoveryOutcomeDTO,
)
from .scheduler import ScheduleCycleInputDTO, ScheduleCycleOutcomeDTO
from .workflow import (
    CheckpointableResilientWorkflow,
    DepositInvestmentWorkflow,
    IsolatedStrategyExecutionWorkflow,
    PriceBackfillWorkflow,
    ReconciliationRecoveryWorkflow,
    RecoverableExecutionWorkflow,
    ScheduledPolicyWorkflow,
    SystemCheck,
)

QUEUE: str = "maxfolio-system-v1"


async def connect() -> Client:
    return await Client.connect(
        os.getenv("MAXFOLIO_TEMPORAL", "127.0.0.1:7233"),
        data_converter=pydantic_data_converter,
    )


async def run_check(key: str) -> str:
    key = str(UUID(key))
    client = await connect()
    ident = f"verify-{key}"
    try:
        return await client.execute_workflow(
            SystemCheck.run,
            key,
            id=ident,
            task_queue=QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return await client.get_workflow_handle_for(SystemCheck.run, ident).result()


async def run_recoverable_execution(payload: OwnershipInputDTO) -> OwnershipOutcomeDTO:
    client = await connect()
    ident = f"recover-{payload.environment}-{payload.idempotency_key}"
    try:
        return await client.execute_workflow(
            RecoverableExecutionWorkflow.run,
            payload,
            id=ident,
            task_queue=QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return await client.get_workflow_handle_for(
            RecoverableExecutionWorkflow.run, ident
        ).result()


async def run_scheduled_policy_cycle(
    payload: ScheduleCycleInputDTO,
) -> ScheduleCycleOutcomeDTO:
    client = await connect()
    ident = f"schedule-{payload.environment}-{payload.cycle_id}"
    try:
        return await client.execute_workflow(
            ScheduledPolicyWorkflow.run,
            payload,
            id=ident,
            task_queue=QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return await client.get_workflow_handle_for(
            ScheduledPolicyWorkflow.run, ident
        ).result()


async def run_reconciliation_recovery(
    payload: ReconciliationRecoveryInputDTO,
) -> ReconciliationRecoveryOutcomeDTO:
    client = await connect()
    ident = f"recon-{payload.environment}-{payload.workflow_run_id}"
    try:
        return await client.execute_workflow(
            ReconciliationRecoveryWorkflow.run,
            payload,
            id=ident,
            task_queue=QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return await client.get_workflow_handle_for(
            ReconciliationRecoveryWorkflow.run, ident
        ).result()


async def run_resilient_workflow(
    payload: ResilientWorkflowInputDTO,
) -> ResilientWorkflowOutcomeDTO:
    client = await connect()
    ident = f"resilient-{payload.environment}-{payload.workflow_id}"
    try:
        return await client.execute_workflow(
            CheckpointableResilientWorkflow.run,
            payload,
            id=ident,
            task_queue=QUEUE,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return await client.get_workflow_handle_for(
            CheckpointableResilientWorkflow.run, ident
        ).result()


async def run_isolated_strategy(
    payload: ExecutionModeDispatchInputDTO,
) -> ExecutionModeDispatchOutcomeDTO:
    policy = get_mode_policy(payload.execution_mode)
    if policy.task_queue is None:
        raise ValueError(
            f"cannot dispatch strategy in mode {payload.execution_mode!r} (no task queue)"
        )
    if policy.environment != payload.environment:
        raise ValueError(
            f"mode {payload.execution_mode!r} belongs to environment "
            f"{policy.environment!r}, not {payload.environment!r}"
        )
    client = await connect()
    ident = f"iso-{payload.environment}-{payload.execution_mode}-{payload.workflow_id}"
    try:
        return await client.execute_workflow(
            IsolatedStrategyExecutionWorkflow.run,
            payload,
            id=ident,
            task_queue=policy.task_queue,
            id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE_FAILED_ONLY,
        )
    except WorkflowAlreadyStartedError:
        return await client.get_workflow_handle_for(
            IsolatedStrategyExecutionWorkflow.run, ident
        ).result()


async def dispatch_deposit_investment_workflows(
    client: Client, stop_event: asyncio.Event
) -> None:
    """Recover durable scheduled batches into stable Temporal workflow IDs."""
    logger = logging.getLogger(__name__)
    page_size = 500
    while not stop_event.is_set():
        last_batch_id: str | None = None
        while not stop_event.is_set():
            try:
                with Session(engine()) as session:
                    statement = (
                        select(DepositInvestmentBatchRecord)
                        .where(
                            DepositInvestmentBatchRecord.status.in_(
                                ["scheduled", "awaiting_reassessment"]
                            ),
                        )
                        .order_by(DepositInvestmentBatchRecord.batch_id)
                        .limit(page_size)
                    )
                    if last_batch_id is not None:
                        statement = statement.where(
                            DepositInvestmentBatchRecord.batch_id > last_batch_id
                        )
                    rows = session.scalars(statement).all()
                    batch_ids = [row.batch_id for row in rows]
            except Exception:
                logger.exception("failed to read scheduled deposit investment batches")
                break
            if not batch_ids:
                break
            for batch_id in batch_ids:
                try:
                    await client.start_workflow(
                        DepositInvestmentWorkflow.run,
                        {"batch_id": batch_id},
                        id=f"deposit-batch-{batch_id}",
                        task_queue=QUEUE,
                        id_reuse_policy=WorkflowIDReusePolicy.ALLOW_DUPLICATE,
                    )
                except WorkflowAlreadyStartedError:
                    continue
                except Exception:
                    logger.exception(
                        "failed to dispatch deposit investment batch %s", batch_id
                    )
            if len(batch_ids) < page_size:
                break
            last_batch_id = batch_ids[-1]
        try:
            await asyncio.wait_for(stop_event.wait(), timeout=5)
        except TimeoutError:
            pass


async def serve() -> None:
    stop_event = asyncio.Event()
    loop = asyncio.get_running_loop()
    for sig in (signal.SIGTERM, signal.SIGINT):
        try:
            loop.add_signal_handler(sig, stop_event.set)
        except (NotImplementedError, RuntimeError):
            logging.getLogger(__name__).debug(
                "signal handler registration unsupported for %s", sig
            )

    client = await connect()
    base_isolated_activities = [
        evaluate_mode_admission_activity,
        enforce_port_isolation_activity,
        load_checkpoint_activity,
        save_checkpoint_activity,
        record_mode_audit_event_activity,
    ]
    non_live_cache_activities = [
        resolve_experiment_cache_activity,
        store_experiment_cache_activity,
    ]

    with (
        ThreadPoolExecutor(max_workers=2) as sys_pool,
        ThreadPoolExecutor(
            max_workers=DEFAULT_WORKER_POOL_BUDGETS["live"].max_concurrent_activities
        ) as live_pool,
        ThreadPoolExecutor(
            max_workers=DEFAULT_WORKER_POOL_BUDGETS["shadow"].max_concurrent_activities
        ) as shadow_pool,
        ThreadPoolExecutor(
            max_workers=DEFAULT_WORKER_POOL_BUDGETS[
                "simulated"
            ].max_concurrent_activities
        ) as sim_pool,
        ThreadPoolExecutor(
            max_workers=DEFAULT_WORKER_POOL_BUDGETS[
                "research"
            ].max_concurrent_activities
        ) as res_pool,
    ):
        pools: dict[
            Literal["live", "shadow", "simulated", "research"],
            tuple[ThreadPoolExecutor, Sequence[Callable[..., object]]],
        ] = {
            "live": (live_pool, base_isolated_activities),
            "shadow": (shadow_pool, base_isolated_activities),
            "simulated": (
                sim_pool,
                base_isolated_activities + non_live_cache_activities,
            ),
            "research": (
                res_pool,
                base_isolated_activities + non_live_cache_activities,
            ),
        }
        workers = [
            Worker(
                client,
                task_queue=QUEUE,
                workflows=[
                    SystemCheck,
                    RecoverableExecutionWorkflow,
                    ScheduledPolicyWorkflow,
                    ReconciliationRecoveryWorkflow,
                    CheckpointableResilientWorkflow,
                    PriceBackfillWorkflow,
                    DepositInvestmentWorkflow,
                ],
                activities=[
                    record_check,
                    acquire_execution_lease,
                    renew_execution_lease,
                    mark_execution_unknown,
                    reconcile_execution_lease,
                    commit_execution_outcome,
                    materialize_scheduled_work,
                    transition_scheduled_run_activity,
                    run_reconciliation_activity,
                    isolate_source_outage_activity,
                    evaluate_freshness_activity,
                    check_degradation_guard_activity,
                    load_checkpoint_activity,
                    save_checkpoint_activity,
                    record_unresolved_failure_activity,
                    evaluate_capability_health_activity,
                    ingest_price_chunk_activity,
                    get_deposit_batch_schedule_activity,
                    process_deposit_batch_activity,
                ],
                activity_executor=sys_pool,
            )
        ]
        for env_name, (pool, acts) in pools.items():
            budget = DEFAULT_WORKER_POOL_BUDGETS[env_name]
            workers.append(
                Worker(
                    client,
                    task_queue=budget.task_queue,
                    workflows=[IsolatedStrategyExecutionWorkflow],
                    activities=acts,
                    activity_executor=pool,
                    max_concurrent_activities=budget.max_concurrent_activities,
                    max_concurrent_workflow_tasks=budget.max_concurrent_workflow_tasks,
                )
            )

        run_tasks = [asyncio.create_task(w.run()) for w in workers]
        dispatcher_task = asyncio.create_task(
            dispatch_deposit_investment_workflows(client, stop_event)
        )
        wait_task = asyncio.create_task(stop_event.wait())
        done, pending = await asyncio.wait(
            {*run_tasks, dispatcher_task, wait_task},
            return_when=asyncio.FIRST_COMPLETED,
        )
        worker_exc: BaseException | None = None
        for t in done:
            if t is wait_task or t is dispatcher_task:
                continue
            exc = t.exception()
            if exc is not None:
                if worker_exc is None:
                    worker_exc = exc
                else:
                    logging.getLogger(__name__).error(
                        "additional worker task failed during shutdown",
                        exc_info=exc,
                    )
        await asyncio.gather(*(w.shutdown() for w in workers), return_exceptions=True)
        dispatcher_ended = dispatcher_task.done()
        if not dispatcher_ended:
            dispatcher_task.cancel()
        for task in pending:
            if not task.done():
                task.cancel()
        await asyncio.gather(dispatcher_task, return_exceptions=True)
        await asyncio.gather(*run_tasks, return_exceptions=True)
        dispatcher_exc: BaseException | None = None
        if dispatcher_ended:
            if dispatcher_task.cancelled():
                dispatcher_exc = RuntimeError(
                    "deposit investment dispatcher was cancelled unexpectedly"
                )
            else:
                dispatcher_exc = dispatcher_task.exception()
                if dispatcher_exc is None and not stop_event.is_set():
                    dispatcher_exc = RuntimeError(
                        "deposit investment dispatcher exited unexpectedly"
                    )
        if worker_exc is not None:
            raise worker_exc
        if dispatcher_exc is not None:
            raise dispatcher_exc


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        asyncio.run(serve())
    elif len(sys.argv) == 3 and sys.argv[1] == "check":
        print(asyncio.run(run_check(sys.argv[2])))
    else:
        raise SystemExit("Expected worker or check UUID")
