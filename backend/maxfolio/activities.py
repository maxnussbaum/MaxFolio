from temporalio import activity

from .db import record


@activity.defn
def record_check(key: str) -> str:
    return record(key)
