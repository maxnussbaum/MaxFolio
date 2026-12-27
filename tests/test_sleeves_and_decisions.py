from __future__ import annotations

import json
from pathlib import Path
from typing import cast

import maxfolio_native
import pytest
from fastapi.testclient import TestClient
from maxfolio.api import app
from maxfolio.sleeves import (
    CapabilityCheckRequest,
    PassiveDefaultRequest,
    RulePackSubmitRequest,
    StrategyDslCompileRequest,
    build_passive_default_portfolio,
    check_capabilities_payload,
    compile_strategy_dsl_payload,
    parse_rule_pack_payload,
    validate_decision_payload,
    validate_portfolio_payload,
)


def _load_fixture() -> dict[str, object]:
    raw = cast(
        object,
        json.loads(Path("tests/fixtures/sleeves_and_decisions.json").read_text()),
    )
    assert isinstance(raw, dict)
    return cast(dict[str, object], raw)


FIXTURE = _load_fixture()


def _fixture_str(key: str) -> str:
    value = FIXTURE[key]
    assert isinstance(value, str)
    return value


def _fixture_dict(key: str) -> dict[str, object]:
    value = FIXTURE[key]
    assert isinstance(value, dict)
    return cast(dict[str, object], value)


def _load_json_dict(raw: str) -> dict[str, object]:
    parsed = cast(object, json.loads(raw))
    assert isinstance(parsed, dict)
    return cast(dict[str, object], parsed)


def test_passive_default_portfolio_round_trips_through_native_and_api() -> None:
    dsl_hash = _fixture_str("dsl_hash")
    req = PassiveDefaultRequest(dsl_hash=dsl_hash)
    res = build_passive_default_portfolio(req)
    assert len(res.content_hash) == 64

    parsed = _load_json_dict(res.canonical_json)
    assert parsed["hidden_default_mode"] is True
    raw_sleeves = parsed["sleeves"]
    assert isinstance(raw_sleeves, list)
    sleeves = cast(list[object], raw_sleeves)
    assert len(sleeves) == 1
    first_sleeve = cast(dict[str, object], sleeves[0])
    cap_budget = cast(dict[str, object], first_sleeve["capital_budget"])
    risk_budget = cast(dict[str, object], first_sleeve["risk_budget"])
    assert cap_budget["allocation_weight"] == {"value": "1.0000", "scale": 4}
    assert risk_budget["allow_borrowing"] is False

    revalidated = validate_portfolio_payload(parsed)
    assert revalidated.content_hash == res.content_hash
    assert revalidated.canonical_json == res.canonical_json

    client = TestClient(app)
    status_resp = client.get("/api/v1/status")
    assert status_resp.status_code == 200
    status_body = cast(dict[str, object], status_resp.json())
    assert status_body["execution"] == "disabled"

    tpl_resp = client.post(
        "/api/v1/sleeves/default-template",
        json={"dsl_hash": dsl_hash},
    )
    assert tpl_resp.status_code == 200
    tpl_body = cast(dict[str, object], tpl_resp.json())
    assert tpl_body["content_hash"] == res.content_hash

    val_resp = client.post("/api/v1/sleeves/validate", json={"config": parsed})
    assert val_resp.status_code == 200
    val_body = cast(dict[str, object], val_resp.json())
    assert val_body["content_hash"] == res.content_hash


def test_capabilities_validation_fails_closed() -> None:
    required = _fixture_dict("required_capabilities")
    granted = _fixture_dict("granted_capabilities")

    ok_res = check_capabilities_payload(
        CapabilityCheckRequest(
            required=required,
            granted=granted,
            execution_mode="backtest",
        )
    )
    assert ok_res.valid is True
    assert ok_res.execution_mode == "backtest"

    with pytest.raises(ValueError, match="execution mode"):
        check_capabilities_payload(
            CapabilityCheckRequest(
                required=required,
                granted=granted,
                execution_mode="automated_live",
            )
        )

    client = TestClient(app)
    bad = client.post(
        "/api/v1/capabilities/check",
        json={
            "required": required,
            "granted": granted,
            "execution_mode": "automated_live",
        },
    )
    assert bad.status_code == 422


def test_rule_pack_parsing_and_overlap_check() -> None:
    toml_pack = _fixture_str("rule_pack_toml")
    rp = parse_rule_pack_payload(RulePackSubmitRequest(raw=toml_pack, format="toml"))
    assert rp.pack_id == "rp-stress-synth-2026"
    assert rp.kind == "stress_scenario"
    assert len(rp.content_hash) == 64

    with pytest.raises(ValueError, match="overlapping"):
        maxfolio_native.validate_rule_pack_set(json.dumps([rp.pack, rp.pack]))

    with pytest.raises(ValueError):
        parse_rule_pack_payload(
            RulePackSubmitRequest(
                raw=toml_pack + '\nscript = "evil()"\n',
                format="toml",
            )
        )


def test_strategy_dsl_compiles_and_rejects_unknown_fields() -> None:
    dsl_toml = _fixture_str("strategy_dsl_toml")
    granted = _fixture_dict("granted_capabilities")

    ir = compile_strategy_dsl_payload(
        StrategyDslCompileRequest(
            raw=dsl_toml,
            format="toml",
            granted_capabilities=granted,
            execution_mode="backtest",
        )
    )
    assert ir.strategy_id == "strat-three-fund-synth"
    assert len(ir.content_hash) == 64

    with pytest.raises(ValueError, match="execution mode"):
        compile_strategy_dsl_payload(
            StrategyDslCompileRequest(
                raw=dsl_toml,
                format="toml",
                granted_capabilities=granted,
                execution_mode="automated_live",
            )
        )

    with pytest.raises(ValueError):
        compile_strategy_dsl_payload(
            StrategyDslCompileRequest(
                raw=dsl_toml + '\neval_code = "1+1"\n',
                format="toml",
            )
        )


def test_decision_envelope_build_verify_and_tamper_rejection() -> None:
    env_fixture = _fixture_dict("do_nothing_envelope")
    draft = {
        k: v
        for k, v in env_fixture.items()
        if k not in ("schema_version", "content_hash")
    }
    canonical = maxfolio_native.build_decision_envelope_json(json.dumps(draft))
    envelope = _load_json_dict(canonical)
    validated = validate_decision_payload(envelope)
    assert validated.decision_kind == "do_nothing"
    assert validated.content_hash == envelope["content_hash"]

    tampered = _load_json_dict(canonical)
    decision_obj = cast(dict[str, object], tampered["decision"])
    decision_obj["explanation"] = "tampered explanation"
    with pytest.raises(ValueError, match="hash mismatch"):
        validate_decision_payload(tampered)
