"""Public API contract tests for M11a irregular deposit investment scheduling."""

from __future__ import annotations

from typing import cast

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
