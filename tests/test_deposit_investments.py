"""Public API contract tests for M11a irregular deposit investment scheduling."""

from __future__ import annotations

from typing import cast

from fastapi.testclient import TestClient
from maxfolio import api as api_mod


def test_deposit_investment_policy_and_batch_routes_are_exposed() -> None:
    routes = cast(list[object], api_mod.app.routes)
    actual: set[tuple[str, str]] = set()
    for route in routes:
        path = cast(object, getattr(route, "path", ""))
        methods = getattr(route, "methods", set[str]())
        if not isinstance(path, str) or not isinstance(methods, set):
            continue
        for method in cast(set[object], methods):
            if isinstance(method, str):
                actual.add((method, path))
    expected = {
        ("GET", "/api/v1/deposit-investments/policy"),
        ("PUT", "/api/v1/deposit-investments/policy"),
        ("GET", "/api/v1/deposit-investments/batches"),
        ("POST", "/api/v1/deposit-investments/batches/{batch_id}/cancel"),
    }

    assert expected <= actual


def test_policy_list_limit_is_bounded_in_openapi() -> None:
    client = TestClient(api_mod.app)
    schema = cast(dict[str, object], client.get("/openapi.json").json())
    paths = cast(dict[str, object], schema["paths"])
    policy_path = cast(dict[str, object], paths["/api/v1/deposit-investments/policy"])
    get_operation = cast(dict[str, object], policy_path["get"])
    parameters = cast(list[object], get_operation["parameters"])
    limit_parameter = next(
        cast(dict[str, object], parameter)
        for parameter in parameters
        if isinstance(parameter, dict)
        and cast(dict[str, object], parameter).get("name") == "limit"
    )
    limit_schema = cast(dict[str, object], limit_parameter["schema"])

    assert limit_parameter["in"] == "query"
    assert limit_schema["minimum"] == 1
    assert limit_schema["maximum"] == 500
    assert limit_schema["default"] == 100
