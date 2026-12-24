import os
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from maxfolio.api import Check, Status, app, validate_profile
from maxfolio.db import record
from maxfolio.runtime import run_check


def test_boundaries() -> None:
    with pytest.raises(ValueError):
        validate_profile("live")
    client = TestClient(app)
    response = client.get("/api/v1/status")
    assert Status.model_validate_json(response.content).execution == "disabled"
    assert client.post("/api/v1/orders").status_code == 404
    assert client.get("/api/v1/checks/not-a-uuid").status_code == 422
    assert (
        client.get("/api/v1/status", headers={"host": "example.org"}).status_code == 400
    )


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"), reason="requires disposable PostgreSQL"
)
def test_repeated_insert() -> None:
    key = str(uuid4())
    assert record(key) == record(key) == key
    assert (
        str(
            Check.model_validate_json(
                TestClient(app).get("/api/v1/checks/" + key).content
            ).id
        )
        == key
    )


@pytest.mark.asyncio
@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_TEMPORAL_TEST"),
    reason="requires dedicated Temporal and PostgreSQL",
)
async def test_repeated_workflow() -> None:
    key = str(uuid4())
    assert await run_check(key) == await run_check(key) == key
    assert TestClient(app).get("/api/v1/checks/" + key).status_code == 200
