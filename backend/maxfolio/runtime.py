import asyncio
import os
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
    commit_execution_outcome,
    evaluate_freshness_activity,
    isolate_source_outage_activity,
    mark_execution_unknown,
    materialize_scheduled_work,
    reconcile_execution_lease,
    record_check,
    renew_execution_lease,
    run_reconciliation_activity,
    transition_scheduled_run_activity,
)
from .leases import OwnershipInputDTO, OwnershipOutcomeDTO
from .reconciliation import (
    ReconciliationRecoveryInputDTO,
    ReconciliationRecoveryOutcomeDTO,
)
from .scheduler import ScheduleCycleInputDTO, ScheduleCycleOutcomeDTO
from .workflow import (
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


async def serve() -> None:
    with ThreadPoolExecutor(max_workers=2) as pool:
        await Worker(
            await connect(),
            task_queue=QUEUE,
            workflows=[
                SystemCheck,
                RecoverableExecutionWorkflow,
                ScheduledPolicyWorkflow,
                ReconciliationRecoveryWorkflow,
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
            ],
            activity_executor=pool,
        ).run()


if __name__ == "__main__":
    if sys.argv[1:] == ["worker"]:
        asyncio.run(serve())
    elif len(sys.argv) == 3 and sys.argv[1] == "check":
        print(asyncio.run(run_check(sys.argv[2])))
    else:
        raise SystemExit("Expected worker or check UUID")
