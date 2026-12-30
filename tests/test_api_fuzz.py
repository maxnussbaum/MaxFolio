"""Hypothesis boundary fuzz tests for FastAPI JSON endpoints and direct sleeve/rule-pack/DSL validators (M00f, Q672)."""

from __future__ import annotations

import json
from typing import cast

from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from maxfolio.api import app
from maxfolio.sleeves import (
    CapabilityCheckRequest,
    DslFormat,
    ExecutionMode,
    PassiveDefaultRequest,
    RulePackFormat,
    RulePackSubmitRequest,
    StrategyDslCompileRequest,
    build_passive_default_portfolio,
    check_capabilities_payload,
    compile_strategy_dsl_payload,
    parse_rule_pack_payload,
    validate_decision_payload,
    validate_portfolio_payload,
)
from pydantic import ValidationError

client = TestClient(app, raise_server_exceptions=False)

_EXECUTION_MODES: tuple[ExecutionMode, ...] = (
    "disabled",
    "backtest",
    "replay",
    "research",
    "local_simulation",
    "broker_paper",
    "live_shadow",
    "recommendation_only",
    "approval_live",
    "automated_live",
)

_json_scalar = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**18), max_value=10**18),
    st.floats(allow_nan=False, allow_infinity=False),
    st.text(max_size=64),
)

_json_value = st.recursive(
    _json_scalar,
    lambda children: st.one_of(
        st.lists(children, max_size=6),
        st.dictionaries(st.text(max_size=24), children, max_size=6),
    ),
    max_leaves=16,
)

_python_edge_scalar = st.one_of(
    st.none(),
    st.booleans(),
    st.integers(min_value=-(10**30), max_value=10**30),
    st.floats(allow_nan=True, allow_infinity=True),
    st.sampled_from([-0.0, 0.0, float("nan"), float("inf"), float("-inf")]),
    st.text(max_size=64),
)

_python_edge_dict = st.dictionaries(
    st.text(max_size=24),
    st.recursive(
        _python_edge_scalar,
        lambda children: st.one_of(
            st.lists(children, max_size=4),
            st.dictionaries(st.text(max_size=16), children, max_size=4),
        ),
        max_leaves=10,
    ),
    max_size=6,
)


def _assert_fail_closed_response(status_code: int, body: str) -> None:
    """Assert HTTP endpoints never return 5xx and always emit valid JSON bodies."""
    assert status_code < 500, f"unexpected 5xx response ({status_code}): {body!r}"
    assert status_code in {200, 400, 404, 409, 422}, (
        f"unexpected status code {status_code}: {body!r}"
    )
    parsed = cast(object, json.loads(body))
    assert isinstance(parsed, (dict, list))


@settings(max_examples=50, deadline=None)
@given(payload=_json_value)
def test_api_sleeves_default_template_fuzz(payload: object) -> None:
    resp = client.post("/api/v1/sleeves/default-template", json=payload)
    _assert_fail_closed_response(resp.status_code, resp.text)


@settings(max_examples=50, deadline=None)
@given(payload=_json_value)
def test_api_sleeves_validate_fuzz(payload: object) -> None:
    resp = client.post("/api/v1/sleeves/validate", json=payload)
    _assert_fail_closed_response(resp.status_code, resp.text)


@settings(max_examples=50, deadline=None)
@given(payload=_json_value)
def test_api_capabilities_check_fuzz(payload: object) -> None:
    resp = client.post("/api/v1/capabilities/check", json=payload)
    _assert_fail_closed_response(resp.status_code, resp.text)


@settings(max_examples=50, deadline=None)
@given(payload=_json_value)
def test_api_rule_packs_fuzz(payload: object) -> None:
    resp = client.post("/api/v1/rule-packs", json=payload)
    _assert_fail_closed_response(resp.status_code, resp.text)


@settings(max_examples=50, deadline=None)
@given(
    raw_body=st.binary(max_size=256),
    path=st.sampled_from(
        [
            "/api/v1/sleeves/default-template",
            "/api/v1/sleeves/validate",
            "/api/v1/capabilities/check",
            "/api/v1/rule-packs",
        ]
    ),
)
def test_api_malformed_raw_json_bytes_fail_closed(raw_body: bytes, path: str) -> None:
    resp = client.post(
        path,
        content=raw_body,
        headers={"content-type": "application/json"},
    )
    _assert_fail_closed_response(resp.status_code, resp.text)


_RULE_PACK_FORMATS: tuple[RulePackFormat, ...] = ("toml", "json")
_DSL_FORMATS: tuple[DslFormat, ...] = ("toml", "json")


@settings(max_examples=50, deadline=None)
@given(
    raw=st.text(max_size=256),
    fmt=st.sampled_from(_RULE_PACK_FORMATS),
)
def test_direct_parse_rule_pack_fuzz(raw: str, fmt: RulePackFormat) -> None:
    try:
        req = RulePackSubmitRequest(raw=raw, format=fmt)
        res = parse_rule_pack_payload(req)
    except (ValueError, ValidationError):
        return
    # Determinism: re-parsing an accepted payload yields identical hash.
    again = parse_rule_pack_payload(req)
    assert res.content_hash == again.content_hash


@settings(max_examples=50, deadline=None)
@given(
    raw=st.text(max_size=256),
    fmt=st.sampled_from(_DSL_FORMATS),
    granted=st.one_of(st.none(), _python_edge_dict),
    mode=st.one_of(st.none(), st.sampled_from(_EXECUTION_MODES)),
)
def test_direct_compile_strategy_dsl_fuzz(
    raw: str,
    fmt: DslFormat,
    granted: dict[str, object] | None,
    mode: ExecutionMode | None,
) -> None:
    try:
        req = StrategyDslCompileRequest(
            raw=raw,
            format=fmt,
            granted_capabilities=granted,
            execution_mode=mode,
        )
        res = compile_strategy_dsl_payload(req)
    except (ValueError, ValidationError):
        return
    again = compile_strategy_dsl_payload(req)
    assert res.content_hash == again.content_hash


@settings(max_examples=50, deadline=None)
@given(config=_python_edge_dict)
def test_direct_validate_portfolio_payload_fuzz(config: dict[str, object]) -> None:
    try:
        res = validate_portfolio_payload(config)
    except ValueError:
        return
    again = validate_portfolio_payload(config)
    assert res.content_hash == again.content_hash


@settings(max_examples=50, deadline=None)
@given(envelope=_python_edge_dict)
def test_direct_validate_decision_payload_fuzz(envelope: dict[str, object]) -> None:
    try:
        res = validate_decision_payload(envelope)
    except ValueError:
        return
    again = validate_decision_payload(envelope)
    assert res.content_hash == again.content_hash


@settings(max_examples=50, deadline=None)
@given(
    required=_python_edge_dict,
    granted=_python_edge_dict,
    mode=st.sampled_from(_EXECUTION_MODES),
)
def test_direct_check_capabilities_payload_fuzz(
    required: dict[str, object],
    granted: dict[str, object],
    mode: ExecutionMode,
) -> None:
    try:
        req = CapabilityCheckRequest(
            required=required,
            broker=granted,
            account_permissions=granted,
            user_config=granted,
            execution_mode=mode,
        )
        res = check_capabilities_payload(req)
    except (ValueError, ValidationError):
        return
    again = check_capabilities_payload(req)
    assert res == again


@settings(max_examples=50, deadline=None)
@given(
    owner_id=st.text(max_size=40),
    portfolio_id=st.text(max_size=40),
    base_currency=st.text(max_size=8),
    dsl_hash=st.text(max_size=80),
)
def test_direct_passive_default_portfolio_fuzz(
    owner_id: str,
    portfolio_id: str,
    base_currency: str,
    dsl_hash: str,
) -> None:
    try:
        req = PassiveDefaultRequest(
            owner_id=owner_id,
            portfolio_id=portfolio_id,
            base_currency=base_currency,
            dsl_hash=dsl_hash,
        )
        res = build_passive_default_portfolio(req)
    except (ValueError, ValidationError):
        return
    again = build_passive_default_portfolio(req)
    assert res.content_hash
    assert res.content_hash == again.content_hash
