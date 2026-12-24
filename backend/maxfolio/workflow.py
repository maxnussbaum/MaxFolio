from datetime import timedelta

from temporalio import workflow
from temporalio.common import RetryPolicy

with workflow.unsafe.imports_passed_through():
    from .activities import record_check


@workflow.defn
class SystemCheck:
    @workflow.run
    async def run(self, key: str) -> str:
        result = await workflow.execute_activity(
            record_check,
            key,
            start_to_close_timeout=timedelta(seconds=10),
            retry_policy=RetryPolicy(maximum_attempts=4),
        )
        if result != key:
            raise ValueError("Mismatched receipt")
        return result
