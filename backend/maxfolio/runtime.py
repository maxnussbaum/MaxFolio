import asyncio
import logging
import os
import signal
import sys
from concurrent.futures import ThreadPoolExecutor
from uuid import UUID

from temporalio.client import Client
from temporalio.common import WorkflowIDReusePolicy
from temporalio.contrib.pydantic import pydantic_data_converter
from temporalio.exceptions import WorkflowAlreadyStartedError
from temporalio.worker import Worker

from .activities import (
    acquire_execution_lease,
    check_degradation_guard_activity,
    commit_execution_outcome,
    evaluate_capability_health_activity,
    evaluate_freshness_activity,
    isolate_source_outage_activity,
    load_checkpoint_activity,
    mark_execution_unknown,
    materialize_scheduled_work,
    reconcile_execution_lease,
    record_check,
    record_unresolved_failure_activity,
    renew_execution_lease,
    run_reconciliation_activity,
    save_checkpoint_activity,
    transition_scheduled_run_activity,
)
from .degradation import ResilientWorkflowInputDTO, ResilientWorkflowOutcomeDTO
from .leases import OwnershipInputDTO, OwnershipOutcomeDTO
from .reconciliation import (
    ReconciliationRecoveryInputDTO,
    ReconciliationRecoveryOutcomeDTO,
)
from .scheduler import ScheduleCycleInputDTO, ScheduleCycleOutcomeDTO
from .workflow import (
    CheckpointableResilientWorkflow,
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

    with ThreadPoolExecutor(max_workers=2) as pool:
        worker = Worker(
            await connect(),
            task_queue=QUEUE,
            workflows=[
                SystemCheck,
                RecoverableExecutionWorkflow,
                ScheduledPolicyWorkflow,
                ReconciliationRecoveryWorkflow,
                CheckpointableResilientWorkflow,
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
            ],
            activity_executor=pool,
        )
        run_task = asyncio.create_task(worker.run())
        wait_task = asyncio.create_task(stop_event.wait())
        done, pending = await asyncio.wait(
            {run_task, wait_task}, return_when=asyncio.FIRST_COMPLETED
        )
        if wait_task in done and not run_task.done():
            await worker.shutdown()
            await run_task
        for task in pending:
            task.cancel()


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        asyncio.run(serve())
    elif len(sys.argv) == 3 and sys.argv[1] == "check":
        print(asyncio.run(run_check(sys.argv[2])))
    else:
        raise SystemExit("Expected worker or check UUID")
