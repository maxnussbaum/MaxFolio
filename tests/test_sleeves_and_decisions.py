from __future__ import annotations

import json
import os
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
            manifest_version="1.0.0",
            required=required,
            target_symbols=["VTI_SYNTH"],
            etf_wrappers=[
                {
                    "symbol": "VTI_SYNTH",
                    "wrapper_traits": [],
                    "compliance_verified": True,
                    "suitability_verified": True,
                    "liquidity_verified": True,
                    "risk_equivalence_verified": True,
                }
            ],
            broker=granted,
            broker_template_version="1.0.0",
            account_permissions=granted,
            user_config=granted,
            compliance_policy={
                "policy_version": "1.0.0",
                "policy_hash": "a" * 64,
                "blocked_symbols": [],
                "blocked_instrument_classes": ["option", "future"],
                "restricted_wrapper_traits": ["leveraged", "inverse", "volatility"],
                "preclearance_required": True,
                "attestation_max_age_s": 86400,
                "require_verified_etf_wrappers": True,
            },
            compliance_attestation={
                "policy_version": "1.0.0",
                "policy_hash": "a" * 64,
                "age_s": 60,
                "preclearance_granted": True,
                "effective_active": True,
            },
            market_data=["end_of_day_prices"],
            risk_models=["basic_exposure"],
            execution_mode="backtest",
            environment_allowed_modes=["backtest"],
        )
    )
    assert ok_res.allowed is True
    assert ok_res.refusal_codes == []
    assert ok_res.execution_mode == "backtest"

    blocked_res = check_capabilities_payload(
        CapabilityCheckRequest(
            manifest_version="1.0.0",
            required=required,
            target_symbols=["VTI_SYNTH"],
            broker=granted,
            broker_template_version="1.0.0",
            account_permissions=granted,
            user_config=granted,
            market_data=["end_of_day_prices"],
            risk_models=["basic_exposure"],
            execution_mode="automated_live",
            environment_allowed_modes=["backtest"],
        )
    )
    assert blocked_res.allowed is False
    assert "environment_mode_disallowed" in blocked_res.refusal_codes
    assert "compliance_policy_missing" in blocked_res.refusal_codes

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
    assert rp.effective_from == "2026-01-01T00:00:00Z"
    assert rp.effective_until == "2027-01-01T00:00:00Z"
    assert rp.provenance_source == "synthetic-fixture"
    assert rp.is_synthetic_template is True
    assert len(rp.content_hash) == 64

    open_ended = "\n".join(
        line
        for line in toml_pack.splitlines()
        if not line.startswith("effective_until")
    )
    rp_open = parse_rule_pack_payload(
        RulePackSubmitRequest(raw=open_ended, format="toml")
    )
    assert rp_open.effective_until is None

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
    assert ir.version == "0.1.0"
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
    assert validated.decision_id == "dec-fixture-001"
    assert validated.portfolio_id == "pf-synth-1"
    assert validated.sleeve_id == "slv-default"
    assert validated.instance_id == "inst-default"
    assert validated.strategy_id == "strat-three-fund-synth"
    assert validated.input_snapshot_id == "snap-synth-1"
    assert validated.input_snapshot_hash == "b" * 64
    assert validated.strategy_dsl_hash == "a" * 64
    assert validated.decision_kind == "do_nothing"
    assert validated.execution_mode == envelope["execution_mode"]
    assert validated.content_hash == envelope["content_hash"]
    assert validated.envelope == envelope

    tampered = _load_json_dict(canonical)
    decision_obj = cast(dict[str, object], tampered["decision"])
    decision_obj["explanation"] = "tampered explanation"
    with pytest.raises(ValueError, match="hash mismatch"):
        validate_decision_payload(tampered)


def test_api_mutation_and_lookup_routes_return_200_404_and_409(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import maxfolio.api as api_mod
    from maxfolio.sleeve_store import ConflictError
    from maxfolio.sleeves import (
        CanonicalPortfolioResponse,
        CompiledStrategyIrResponse,
        DecisionEnvelopeResponse,
        ValidatedRulePackResponse,
    )

    client = TestClient(app)

    # Build valid payloads using native Rust
    dsl_hash = _fixture_str("dsl_hash")
    pf = build_passive_default_portfolio(PassiveDefaultRequest(dsl_hash=dsl_hash))
    pf_dict = _load_json_dict(pf.canonical_json)
    rp_toml = _fixture_str("rule_pack_toml")
    dsl_toml = _fixture_str("strategy_dsl_toml")
    env_fixture = _fixture_dict("do_nothing_envelope")
    draft = {
        k: v
        for k, v in env_fixture.items()
        if k not in ("schema_version", "content_hash")
    }
    dec_dict = _load_json_dict(
        maxfolio_native.build_decision_envelope_json(json.dumps(draft))
    )

    # 1. Success (200) paths
    def _save_pf(res: CanonicalPortfolioResponse) -> CanonicalPortfolioResponse:
        return res

    def _save_rp(res: ValidatedRulePackResponse) -> ValidatedRulePackResponse:
        return res

    def _save_dsl(
        res: CompiledStrategyIrResponse, _fmt: str
    ) -> CompiledStrategyIrResponse:
        return res

    def _save_dec(res: DecisionEnvelopeResponse) -> DecisionEnvelopeResponse:
        return res

    monkeypatch.setattr(api_mod, "store_portfolio_config", _save_pf)
    monkeypatch.setattr(api_mod, "store_rule_pack", _save_rp)
    monkeypatch.setattr(api_mod, "store_strategy_dsl", _save_dsl)
    monkeypatch.setattr(api_mod, "store_decision_envelope", _save_dec)

    assert client.post("/api/v1/sleeves", json={"config": pf_dict}).status_code == 200
    assert (
        client.post(
            "/api/v1/rule-packs", json={"raw": rp_toml, "format": "toml"}
        ).status_code
        == 200
    )
    assert (
        client.post(
            "/api/v1/strategy-dsl/compile", json={"raw": dsl_toml, "format": "toml"}
        ).status_code
        == 200
    )
    assert (
        client.post("/api/v1/decisions", json={"envelope": dec_dict}).status_code == 200
    )

    # 2. Not-found (404) paths
    def _missing(*_args: object) -> None:
        return None

    monkeypatch.setattr(api_mod, "get_portfolio_config", _missing)
    monkeypatch.setattr(api_mod, "get_rule_pack", _missing)
    monkeypatch.setattr(api_mod, "get_decision_envelope", _missing)

    assert client.get(f"/api/v1/sleeves/pf-missing/{'0' * 64}").status_code == 404
    assert client.get(f"/api/v1/rule-packs/rp-missing/{'0' * 64}").status_code == 404
    assert client.get("/api/v1/decisions/dec-missing").status_code == 404

    # 3. Conflict (409) paths
    def _conflict(*_args: object, **_kwargs: object) -> object:
        raise ConflictError("conflicting immutable record")

    monkeypatch.setattr(api_mod, "store_portfolio_config", _conflict)
    monkeypatch.setattr(api_mod, "store_rule_pack", _conflict)
    monkeypatch.setattr(api_mod, "store_strategy_dsl", _conflict)
    monkeypatch.setattr(api_mod, "store_decision_envelope", _conflict)

    assert client.post("/api/v1/sleeves", json={"config": pf_dict}).status_code == 409
    assert (
        client.post(
            "/api/v1/rule-packs", json={"raw": rp_toml, "format": "toml"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            "/api/v1/strategy-dsl/compile", json={"raw": dsl_toml, "format": "toml"}
        ).status_code
        == 409
    )
    assert (
        client.post("/api/v1/decisions", json={"envelope": dec_dict}).status_code == 409
    )


@pytest.mark.skipif(
    not os.getenv("MAXFOLIO_INTEGRATION"),
    reason="requires disposable PostgreSQL",
)
def test_sleeve_store_idempotency_conflict_and_immutability_triggers() -> None:
    from maxfolio import db as db_mod
    from maxfolio.sleeve_store import (
        ConflictError,
        get_decision_envelope,
        get_portfolio_config,
        get_rule_pack,
        store_decision_envelope,
        store_portfolio_config,
        store_rule_pack,
        store_strategy_dsl,
    )
    from sqlalchemy import text
    from sqlalchemy.exc import DBAPIError

    assert os.environ.get("MAXFOLIO_DATABASE_URL")
    db_mod.engine.cache_clear()

    dsl_hash = _fixture_str("dsl_hash")
    pf = build_passive_default_portfolio(
        PassiveDefaultRequest(
            owner_id="owner-int-1",
            portfolio_id="pf-int-1",
            dsl_hash=dsl_hash,
        )
    )
    stored_pf = store_portfolio_config(pf)
    assert store_portfolio_config(pf).content_hash == stored_pf.content_hash
    fetched_pf = get_portfolio_config("pf-int-1", pf.content_hash)
    assert fetched_pf is not None
    assert fetched_pf.content_hash == pf.content_hash

    rp = parse_rule_pack_payload(
        RulePackSubmitRequest(raw=_fixture_str("rule_pack_toml"), format="toml")
    )
    store_rule_pack(rp)
    assert store_rule_pack(rp).content_hash == rp.content_hash
    assert get_rule_pack(rp.pack_id, rp.content_hash) is not None
    bad_rp = rp.model_copy(update={"provenance_source": "mutated-source"})
    with pytest.raises(ConflictError):
        store_rule_pack(bad_rp)

    ir = compile_strategy_dsl_payload(
        StrategyDslCompileRequest(raw=_fixture_str("strategy_dsl_toml"), format="toml")
    )
    store_strategy_dsl(ir, "toml")
    assert store_strategy_dsl(ir, "toml").content_hash == ir.content_hash
    with pytest.raises(ConflictError):
        store_strategy_dsl(ir, "json")

    env_fixture = _fixture_dict("do_nothing_envelope")
    draft = {
        k: v
        for k, v in env_fixture.items()
        if k not in ("schema_version", "content_hash")
    }
    draft["decision_id"] = "dec-int-001"
    dec = validate_decision_payload(
        _load_json_dict(maxfolio_native.build_decision_envelope_json(json.dumps(draft)))
    )
    store_decision_envelope(dec)
    assert store_decision_envelope(dec).content_hash == dec.content_hash
    assert get_decision_envelope("dec-int-001") is not None
    bad_dec = dec.model_copy(update={"content_hash": "d" * 64})
    with pytest.raises(ConflictError):
        store_decision_envelope(bad_dec)

    # Verify DB-layer append-only trigger blocks UPDATE and DELETE
    with pytest.raises(DBAPIError, match="append-only"):
        with db_mod.engine().begin() as conn:
            conn.execute(
                text(
                    "UPDATE decision_envelopes SET decision_kind = 'proposed_rebalance' "
                    "WHERE decision_id = 'dec-int-001'"
                )
            )
    with pytest.raises(DBAPIError, match="append-only"):
        with db_mod.engine().begin() as conn:
            conn.execute(
                text("DELETE FROM decision_envelopes WHERE decision_id = 'dec-int-001'")
            )
