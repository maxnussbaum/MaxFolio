"""Integration tests for M28a: 7-dimension Capability & Compliance Gate,
external private compliance policy loading, ETF wrapper rejection, and
reproducibility persistence on decision records.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import pytest
from maxfolio.compliance import (
    COMPLIANCE_POLICY_ENV_VAR,
    SYNTHETIC_COMPLIANCE_POLICY_PATH,
    CompliancePolicyLoadError,
    load_external_compliance_policy_from_env,
    parse_compliance_rule_pack,
    record_capability_gate_evaluation,
)
from maxfolio.db import (
    Base,
    CapabilityGateEvaluationRecord,
    engine,
)
from maxfolio.sleeves import CapabilityCheckRequest, check_capabilities_payload
from sqlalchemy import select
from sqlalchemy.orm import Session


def _base_caps() -> dict[str, object]:
    return {
        "instruments": ["etf", "equity", "cash_equivalent"],
        "market_data": ["end_of_day_prices"],
        "execution_features": ["market_orders", "limit_orders"],
        "risk_models": ["basic_exposure"],
        "allowed_execution_modes": ["backtest", "broker_paper"],
    }


def _base_required() -> dict[str, object]:
    return {
        "required_instruments": ["etf"],
        "required_market_data": ["end_of_day_prices"],
        "required_execution_features": ["market_orders"],
        "required_risk_models": ["basic_exposure"],
        "allowed_execution_modes": ["backtest", "broker_paper"],
    }


def _verified_etf(symbol: str = "VTI_SYNTH") -> dict[str, object]:
    return {
        "symbol": symbol,
        "wrapper_traits": [],
        "compliance_verified": True,
        "suitability_verified": True,
        "liquidity_verified": True,
        "risk_equivalence_verified": True,
    }


def _policy() -> dict[str, object]:
    loaded = parse_compliance_rule_pack(
        SYNTHETIC_COMPLIANCE_POLICY_PATH.read_text(encoding="utf-8"),
        "toml",
    )
    return {
        "policy_version": loaded.policy_version,
        "policy_hash": loaded.policy_hash,
        "blocked_symbols": loaded.blocked_symbols,
        "blocked_instrument_classes": loaded.blocked_instrument_classes,
        "restricted_wrapper_traits": loaded.restricted_wrapper_traits,
        "preclearance_required": loaded.preclearance_required,
        "attestation_max_age_s": loaded.attestation_max_age_s,
        "require_verified_etf_wrappers": loaded.require_verified_etf_wrappers,
    }


def _attestation(policy: dict[str, object], **overrides: object) -> dict[str, object]:
    att: dict[str, object] = {
        "policy_version": policy["policy_version"],
        "policy_hash": policy["policy_hash"],
        "age_s": 300,
        "preclearance_granted": True,
        "effective_active": True,
    }
    att.update(overrides)
    return att


def test_synthetic_compliance_template_parses_strictly() -> None:
    loaded = parse_compliance_rule_pack(
        SYNTHETIC_COMPLIANCE_POLICY_PATH.read_text(encoding="utf-8"),
        "toml",
    )
    assert loaded.is_synthetic_template is True
    assert loaded.require_verified_etf_wrappers is True
    assert "RESTRICTED_SYNTH" in loaded.blocked_symbols
    assert "leveraged" in loaded.restricted_wrapper_traits
    assert len(loaded.policy_hash) == 64


def test_external_compliance_policy_env_var_loading_and_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv(COMPLIANCE_POLICY_ENV_VAR, raising=False)
    assert load_external_compliance_policy_from_env() is None

    missing = tmp_path / "does_not_exist.toml"
    monkeypatch.setenv(COMPLIANCE_POLICY_ENV_VAR, str(missing))
    with pytest.raises(CompliancePolicyLoadError, match="missing file"):
        load_external_compliance_policy_from_env()

    bad_ext = tmp_path / "policy.yaml"
    bad_ext.write_text("schema_version: 1.0.0\n", encoding="utf-8")
    monkeypatch.setenv(COMPLIANCE_POLICY_ENV_VAR, str(bad_ext))
    with pytest.raises(CompliancePolicyLoadError, match="extension"):
        load_external_compliance_policy_from_env()

    bad_utf8 = tmp_path / "corrupt.toml"
    bad_utf8.write_bytes(b"\xff\xfe\x00\x01")
    monkeypatch.setenv(COMPLIANCE_POLICY_ENV_VAR, str(bad_utf8))
    with pytest.raises(CompliancePolicyLoadError, match="failed to read"):
        load_external_compliance_policy_from_env()

    bad_toml = tmp_path / "invalid.toml"
    bad_toml.write_text("not = [valid toml", encoding="utf-8")
    monkeypatch.setenv(COMPLIANCE_POLICY_ENV_VAR, str(bad_toml))
    with pytest.raises(CompliancePolicyLoadError, match="invalid compliance rule pack"):
        load_external_compliance_policy_from_env()

    oversized = tmp_path / "huge.toml"
    oversized.write_bytes(b"a" * (1_048_576 + 1))
    monkeypatch.setenv(COMPLIANCE_POLICY_ENV_VAR, str(oversized))
    with pytest.raises(CompliancePolicyLoadError, match="exceeds max size"):
        load_external_compliance_policy_from_env()

    valid_copy = tmp_path / "private_compliance.toml"
    valid_copy.write_text(
        SYNTHETIC_COMPLIANCE_POLICY_PATH.read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    monkeypatch.setenv(COMPLIANCE_POLICY_ENV_VAR, str(valid_copy))
    loaded = load_external_compliance_policy_from_env()
    assert loaded is not None
    assert loaded.pack_id == "compliance-synthetic-v1"

    # When request omits compliance_policy, env-configured policy is loaded automatically
    res = check_capabilities_payload(
        CapabilityCheckRequest(
            manifest_version="1.0.0",
            required=_base_required(),
            target_symbols=["RESTRICTED_SYNTH"],
            etf_wrappers=[_verified_etf("RESTRICTED_SYNTH")],
            broker=_base_caps(),
            broker_template_version="1.0.0",
            account_permissions=_base_caps(),
            user_config=_base_caps(),
            compliance_policy=None,
            compliance_attestation={
                "policy_version": loaded.policy_version,
                "policy_hash": loaded.policy_hash,
                "age_s": 120,
                "preclearance_granted": True,
                "effective_active": True,
            },
            market_data=["end_of_day_prices"],
            risk_models=["basic_exposure"],
            execution_mode="broker_paper",
            environment_allowed_modes=["broker_paper"],
        )
    )
    assert res.allowed is False
    assert "compliance_symbol_blocked" in res.refusal_codes
    assert res.compliance_policy_hash == loaded.policy_hash


def test_unverified_etf_wrapper_and_revoked_account_permission_refuse() -> None:
    policy = _policy()
    res = check_capabilities_payload(
        CapabilityCheckRequest(
            manifest_version="1.0.0",
            required=_base_required(),
            target_symbols=["LEV_ETF_SYNTH"],
            etf_wrappers=[
                {
                    "symbol": "LEV_ETF_SYNTH",
                    "wrapper_traits": ["leveraged", "volatility"],
                    "compliance_verified": False,
                    "suitability_verified": True,
                    "liquidity_verified": False,
                    "risk_equivalence_verified": False,
                }
            ],
            broker=_base_caps(),
            broker_template_version="1.0.0",
            account_permissions=_base_caps(),
            revoked_instruments=["etf"],
            user_config=_base_caps(),
            compliance_policy=policy,
            compliance_attestation=_attestation(policy, age_s=999_999),
            market_data=["end_of_day_prices"],
            risk_models=["basic_exposure"],
            execution_mode="broker_paper",
            environment_allowed_modes=["broker_paper"],
        )
    )
    assert res.allowed is False
    for expected in (
        "account_permission_revoked",
        "compliance_attestation_stale",
        "etf_wrapper_compliance_unverified",
        "etf_wrapper_liquidity_unverified",
        "etf_wrapper_risk_equivalence_unverified",
        "etf_wrapper_restricted_trait",
    ):
        assert expected in res.refusal_codes


def test_capability_gate_audit_row_and_api_round_trip(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "m28a_gate.sqlite"
    monkeypatch.setenv("MAXFOLIO_DATABASE_URL", f"sqlite:///{db_file}")
    engine.cache_clear()
    try:
        db_engine = engine()
        Base.metadata.create_all(
            db_engine,
            tables=[
                Base.metadata.tables["capability_gate_evaluations"],
                Base.metadata.tables["decision_envelopes"],
            ],
        )

        from maxfolio.api import check_capabilities

        policy = _policy()
        req = CapabilityCheckRequest(
            manifest_version="1.0.0",
            required=_base_required(),
            target_symbols=["VTI_SYNTH"],
            etf_wrappers=[_verified_etf("VTI_SYNTH")],
            broker=_base_caps(),
            broker_template_version="1.0.0",
            account_permissions=_base_caps(),
            user_config=_base_caps(),
            compliance_policy=policy,
            compliance_attestation=_attestation(policy),
            market_data=["end_of_day_prices"],
            risk_models=["basic_exposure"],
            execution_mode="broker_paper",
            environment_allowed_modes=["broker_paper"],
            decision_id="dec-m28a-synth-1",
        )
        body = check_capabilities(req)
        assert body.allowed is True
        assert body.evaluation_id is not None
        assert body.compliance_policy_hash == policy["policy_hash"]

        # Verify malformed payload fails closed at Pydantic strict schema layer
        from pydantic import ValidationError

        with pytest.raises(ValidationError):
            CapabilityCheckRequest.model_validate({"invalid": True})

        with Session(db_engine) as session:
            rows = session.scalars(select(CapabilityGateEvaluationRecord)).all()
            assert len(rows) == 1
            assert rows[0].decision_id == "dec-m28a-synth-1"
            assert rows[0].allowed is True
            assert rows[0].manifest_version == "1.0.0"

            # Direct helper persistence check for refused evaluation
            refused_id = record_capability_gate_evaluation(
                session,
                verdict={
                    "execution_mode": "broker_paper",
                    "manifest_version": "1.0.0",
                    "compliance_policy_version": "1.0.0",
                    "compliance_policy_hash": policy["policy_hash"],
                    "allowed": False,
                    "refusal_codes": ["compliance_symbol_blocked"],
                    "reasons": [
                        {
                            "dimension": "employer_compliance",
                            "code": "compliance_symbol_blocked",
                            "message": "blocked",
                            "requirement_id": "Q639",
                        }
                    ],
                },
                evaluated_at=datetime(2026, 12, 29, 0, 0, 0, tzinfo=UTC),
                decision_id="dec-m28a-synth-refused",
            )
            assert refused_id.startswith("cge-")
    finally:
        engine.cache_clear()


def test_check_capabilities_payload_forwards_every_env_and_gate_field_exactly(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Kill surviving mutmut mutants on env policy & gate payload mapping in sleeves.py."""
    import json
    from types import SimpleNamespace

    import maxfolio_native

    fake_loaded = SimpleNamespace(
        policy_version="2.3.4",
        policy_hash="ab" * 32,
        blocked_symbols=["SYNTH_BLK"],
        blocked_instrument_classes=["option"],
        restricted_wrapper_traits=["leveraged"],
        preclearance_required=True,
        attestation_max_age_s=7200,
        require_verified_etf_wrappers=True,
    )
    monkeypatch.setattr(
        "maxfolio.sleeves.load_external_compliance_policy_from_env",
        lambda: fake_loaded,
    )

    captured_payloads: list[dict[str, object]] = []

    from typing import cast

    def _fake_eval(raw_json: str) -> str:
        payload = cast(dict[str, object], json.loads(raw_json))
        captured_payloads.append(payload)
        return json.dumps(
            {
                "allowed": False,
                "manifest_version": "9.9.9",
                "compliance_policy_version": "2.3.4",
                "compliance_policy_hash": "ab" * 32,
                "execution_mode": "broker_paper",
                "refusal_codes": ["compliance_symbol_blocked"],
                "reasons": [
                    {
                        "dimension": "employer_compliance",
                        "code": "compliance_symbol_blocked",
                        "message": "blocked symbol",
                        "requirement_id": "Q639",
                    }
                ],
            }
        )

    monkeypatch.setattr(maxfolio_native, "evaluate_capability_gate_json", _fake_eval)

    req = CapabilityCheckRequest(
        manifest_version="1.2.3",
        required=_base_required(),
        target_symbols=["SYNT_A"],
        etf_wrappers=[_verified_etf("SYNT_A")],
        broker=_base_caps(),
        broker_template_version="4.5.6",
        account_permissions=_base_caps(),
        account_read_only=True,
        revoked_instruments=["future"],
        revoked_execution_features=["margin_borrowing"],
        user_config=_base_caps(),
        user_allows_derivatives=True,
        user_allows_leverage_or_shorting=True,
        compliance_policy=None,
        compliance_attestation={"policy_version": "2.3.4", "age_s": 10},
        market_data=["end_of_day_prices"],
        risk_models=["basic_exposure"],
        execution_mode="broker_paper",
        environment_allowed_modes=["broker_paper"],
        is_mutating=False,
        decision_id="dec-exact-1",
    )
    res = check_capabilities_payload(req)

    assert len(captured_payloads) == 1
    sent = captured_payloads[0]
    assert sent["manifest_version"] == "1.2.3"
    assert sent["required"] == _base_required()
    assert sent["target_symbols"] == ["SYNT_A"]
    assert sent["etf_wrappers"] == [_verified_etf("SYNT_A")]
    assert sent["broker"] == _base_caps()
    assert sent["broker_template_version"] == "4.5.6"
    assert sent["account_permissions"] == _base_caps()
    assert sent["account_read_only"] is True
    assert sent["revoked_instruments"] == ["future"]
    assert sent["revoked_execution_features"] == ["margin_borrowing"]
    assert sent["user_config"] == _base_caps()
    assert sent["user_allows_derivatives"] is True
    assert sent["user_allows_leverage_or_shorting"] is True
    assert sent["compliance_policy"] == {
        "policy_version": "2.3.4",
        "policy_hash": "ab" * 32,
        "blocked_symbols": ["SYNTH_BLK"],
        "blocked_instrument_classes": ["option"],
        "restricted_wrapper_traits": ["leveraged"],
        "preclearance_required": True,
        "attestation_max_age_s": 7200,
        "require_verified_etf_wrappers": True,
    }
    assert sent["compliance_attestation"] == {"policy_version": "2.3.4", "age_s": 10}
    assert sent["market_data"] == ["end_of_day_prices"]
    assert sent["risk_models"] == ["basic_exposure"]
    assert sent["execution_mode"] == "broker_paper"
    assert sent["environment_allowed_modes"] == ["broker_paper"]
    assert sent["is_mutating"] is False

    assert res.allowed is False
    assert res.manifest_version == "9.9.9"
    assert res.compliance_policy_version == "2.3.4"
    assert res.compliance_policy_hash == "ab" * 32
    assert res.execution_mode == "broker_paper"
    assert res.refusal_codes == ["compliance_symbol_blocked"]
    assert len(res.reasons) == 1
    assert res.reasons[0].dimension == "employer_compliance"
    assert res.reasons[0].code == "compliance_symbol_blocked"
    assert res.reasons[0].message == "blocked symbol"
    assert res.reasons[0].requirement_id == "Q639"
    assert res.decision_id == "dec-exact-1"

    # Also verify None env policy path leaves compliance_policy None.
    monkeypatch.setattr(
        "maxfolio.sleeves.load_external_compliance_policy_from_env",
        lambda: None,
    )
    check_capabilities_payload(req)
    assert captured_payloads[1]["compliance_policy"] is None


def test_check_capabilities_payload_preserves_missing_policy_provenance(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    import maxfolio_native

    monkeypatch.setattr(
        "maxfolio.sleeves.load_external_compliance_policy_from_env", lambda: None
    )

    def evaluate(_raw: str) -> str:
        return json.dumps(
            {
                "allowed": True,
                "manifest_version": "1.0.0",
                "compliance_policy_version": None,
                "compliance_policy_hash": None,
                "execution_mode": "broker_paper",
                "refusal_codes": [],
                "reasons": [],
            }
        )

    monkeypatch.setattr(maxfolio_native, "evaluate_capability_gate_json", evaluate)

    response = check_capabilities_payload(
        CapabilityCheckRequest(
            required=_base_required(),
            broker=_base_caps(),
            account_permissions=_base_caps(),
            user_config=_base_caps(),
            execution_mode="broker_paper",
        )
    )

    assert response.compliance_policy_version is None
    assert response.compliance_policy_hash is None


def test_check_capabilities_payload_rejects_non_array_refusal_codes(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import json

    import maxfolio_native

    monkeypatch.setattr(
        "maxfolio.sleeves.load_external_compliance_policy_from_env", lambda: None
    )

    def evaluate(_raw: str) -> str:
        return json.dumps(
            {
                "allowed": True,
                "manifest_version": "1.0.0",
                "compliance_policy_version": None,
                "compliance_policy_hash": None,
                "execution_mode": "broker_paper",
                "refusal_codes": "not-an-array",
                "reasons": [],
            }
        )

    monkeypatch.setattr(maxfolio_native, "evaluate_capability_gate_json", evaluate)

    with pytest.raises(
        ValueError,
        match="^native capability gate refusal_codes must be an array of strings$",
    ):
        check_capabilities_payload(
            CapabilityCheckRequest(
                required=_base_required(),
                broker=_base_caps(),
                account_permissions=_base_caps(),
                user_config=_base_caps(),
                execution_mode="broker_paper",
            )
        )
