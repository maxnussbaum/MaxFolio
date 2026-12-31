from __future__ import annotations

import json
from typing import Literal, TypeGuard, cast

from pydantic import BaseModel, ConfigDict

from .compliance import load_external_compliance_policy_from_env

ExecutionMode = Literal[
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
]
RulePackFormat = Literal["toml", "json"]
DslFormat = Literal["toml", "json", "yaml"]


class CanonicalPortfolioResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    canonical_json: str
    content_hash: str


class PortfolioValidateRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    config: dict[str, object]


class PassiveDefaultRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    owner_id: str = "owner-default-synth"
    portfolio_id: str = "pf-default-synth"
    base_currency: str = "USD"
    sleeve_id: str = "slv-default"
    instance_id: str = "inst-default"
    strategy_id: str = "strat-passive-synth"
    dsl_hash: str = "0" * 64


class CapabilityGateRefusalResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    dimension: str
    code: str
    message: str
    requirement_id: str


class CapabilityCheckRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    manifest_version: str = "1.0.0"
    required: dict[str, object]
    target_symbols: list[str] = []
    etf_wrappers: list[dict[str, object]] = []
    broker: dict[str, object]
    broker_template_version: str | None = None
    account_permissions: dict[str, object]
    account_read_only: bool = False
    revoked_instruments: list[str] = []
    revoked_execution_features: list[str] = []
    user_config: dict[str, object]
    user_allows_derivatives: bool = False
    user_allows_leverage_or_shorting: bool = False
    compliance_policy: dict[str, object] | None = None
    compliance_attestation: dict[str, object] | None = None
    market_data: list[str] = []
    risk_models: list[str] = []
    execution_mode: ExecutionMode
    environment_allowed_modes: list[ExecutionMode] = []
    is_mutating: bool = True
    decision_id: str | None = None


class CapabilityCheckResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    allowed: bool
    manifest_version: str
    compliance_policy_version: str | None = None
    compliance_policy_hash: str | None = None
    execution_mode: ExecutionMode
    refusal_codes: list[str]
    reasons: list[CapabilityGateRefusalResponse]
    evaluation_id: str | None = None
    decision_id: str | None = None


class RulePackSubmitRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    raw: str
    format: RulePackFormat = "toml"


class ValidatedRulePackResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    pack_id: str
    kind: str
    content_hash: str
    effective_from: str
    effective_until: str | None
    provenance_source: str
    is_synthetic_template: bool
    pack: dict[str, object]


class StrategyDslCompileRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    raw: str
    format: DslFormat = "toml"
    granted_capabilities: dict[str, object] | None = None
    execution_mode: ExecutionMode | None = None


class CompiledStrategyIrResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    strategy_id: str
    version: str
    content_hash: str
    ir: dict[str, object]


class DecisionSubmitRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    envelope: dict[str, object]
    capability_manifest_version: str | None = None
    compliance_policy_version: str | None = None
    compliance_policy_hash: str | None = None
    gate_refusal_codes: list[str] | None = None


class DecisionEnvelopeResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    decision_id: str
    execution_mode: ExecutionMode
    portfolio_id: str
    sleeve_id: str
    instance_id: str
    strategy_id: str
    input_snapshot_id: str
    input_snapshot_hash: str
    strategy_dsl_hash: str
    decision_kind: str
    content_hash: str
    envelope: dict[str, object]
    capability_manifest_version: str | None = None
    compliance_policy_version: str | None = None
    compliance_policy_hash: str | None = None
    gate_refusal_codes: list[str] | None = None


def validate_portfolio_payload(config: dict[str, object]) -> CanonicalPortfolioResponse:
    import maxfolio_native

    raw = maxfolio_native.validate_portfolio_json(
        json.dumps(config, sort_keys=True)  # pragma: no mutate
    )
    data = cast(dict[str, str], json.loads(raw))  # pragma: no mutate
    return CanonicalPortfolioResponse(
        canonical_json=data["canonical_json"],
        content_hash=data["content_hash"],
    )


def build_passive_default_portfolio(
    req: PassiveDefaultRequest,
) -> CanonicalPortfolioResponse:
    import maxfolio_native

    raw = maxfolio_native.passive_default_portfolio_json(
        req.owner_id,
        req.portfolio_id,
        req.base_currency,
        req.sleeve_id,
        req.instance_id,
        req.strategy_id,
        req.dsl_hash,
    )
    data = cast(dict[str, str], json.loads(raw))  # pragma: no mutate
    return CanonicalPortfolioResponse(
        canonical_json=data["canonical_json"],
        content_hash=data["content_hash"],
    )


def check_capabilities_payload(
    req: CapabilityCheckRequest,
) -> CapabilityCheckResponse:
    import maxfolio_native

    compliance_policy = req.compliance_policy
    if compliance_policy is None:
        loaded = load_external_compliance_policy_from_env()
        if loaded is not None:
            compliance_policy = {
                "policy_version": loaded.policy_version,
                "policy_hash": loaded.policy_hash,
                "blocked_symbols": loaded.blocked_symbols,
                "blocked_instrument_classes": loaded.blocked_instrument_classes,
                "restricted_wrapper_traits": loaded.restricted_wrapper_traits,
                "preclearance_required": loaded.preclearance_required,
                "attestation_max_age_s": loaded.attestation_max_age_s,
                "require_verified_etf_wrappers": loaded.require_verified_etf_wrappers,
            }

    gate_payload: dict[str, object] = {
        "manifest_version": req.manifest_version,
        "required": req.required,
        "target_symbols": req.target_symbols,
        "etf_wrappers": req.etf_wrappers,
        "broker": req.broker,
        "broker_template_version": req.broker_template_version,
        "account_permissions": req.account_permissions,
        "account_read_only": req.account_read_only,
        "revoked_instruments": req.revoked_instruments,
        "revoked_execution_features": req.revoked_execution_features,
        "user_config": req.user_config,
        "user_allows_derivatives": req.user_allows_derivatives,
        "user_allows_leverage_or_shorting": req.user_allows_leverage_or_shorting,
        "compliance_policy": compliance_policy,
        "compliance_attestation": req.compliance_attestation,
        "market_data": req.market_data,
        "risk_models": req.risk_models,
        "execution_mode": req.execution_mode,
        "environment_allowed_modes": req.environment_allowed_modes,
        "is_mutating": req.is_mutating,
    }
    raw = maxfolio_native.evaluate_capability_gate_json(
        json.dumps(gate_payload, sort_keys=True)  # pragma: no mutate
    )
    data = cast(dict[str, object], json.loads(raw))  # pragma: no mutate
    raw_reasons = cast(list[dict[str, str]], data["reasons"])  # pragma: no mutate
    raw_refusal_codes = data.get("refusal_codes")
    if not _is_string_list(raw_refusal_codes):
        raise ValueError(
            "native capability gate refusal_codes must be an array of strings"
        )
    refusal_codes = raw_refusal_codes
    raw_policy_version = data.get("compliance_policy_version")
    raw_policy_hash = data.get("compliance_policy_hash")
    return CapabilityCheckResponse(
        allowed=bool(data["allowed"]),
        manifest_version=str(data["manifest_version"]),
        compliance_policy_version=(
            str(raw_policy_version) if raw_policy_version is not None else None
        ),
        compliance_policy_hash=(
            str(raw_policy_hash) if raw_policy_hash is not None else None
        ),
        execution_mode=cast(ExecutionMode, data["execution_mode"]),  # pragma: no mutate
        refusal_codes=refusal_codes,
        reasons=[
            CapabilityGateRefusalResponse(
                dimension=str(r["dimension"]),
                code=str(r["code"]),
                message=str(r["message"]),
                requirement_id=str(r["requirement_id"]),
            )
            for r in raw_reasons
        ],
        decision_id=req.decision_id,
    )


def _is_string_list(value: object) -> TypeGuard[list[str]]:
    if not isinstance(value, list):
        return False
    items = cast(list[object], value)  # pragma: no mutate
    return all(isinstance(item, str) for item in items)


def parse_rule_pack_payload(req: RulePackSubmitRequest) -> ValidatedRulePackResponse:
    import maxfolio_native

    raw = maxfolio_native.parse_rule_pack(req.raw, req.format)
    pack = cast(dict[str, object], json.loads(raw))  # pragma: no mutate
    env = cast(dict[str, object], pack["envelope"])  # pragma: no mutate
    effective_until = env.get("effective_until")
    return ValidatedRulePackResponse(
        pack_id=str(env["pack_id"]),
        kind=str(env["kind"]),
        content_hash=str(pack["content_hash"]),
        effective_from=str(env["effective_from"]),
        effective_until=str(effective_until) if effective_until is not None else None,
        provenance_source=str(env["provenance_source"]),
        is_synthetic_template=bool(env["is_synthetic_template"]),
        pack=pack,
    )


def compile_strategy_dsl_payload(
    req: StrategyDslCompileRequest,
) -> CompiledStrategyIrResponse:
    import maxfolio_native

    granted_json = (
        json.dumps(req.granted_capabilities, sort_keys=True)  # pragma: no mutate
        if req.granted_capabilities is not None
        else None
    )
    raw = maxfolio_native.compile_strategy_dsl(
        req.raw, req.format, granted_json, req.execution_mode
    )
    ir = cast(dict[str, object], json.loads(raw))  # pragma: no mutate
    return CompiledStrategyIrResponse(
        strategy_id=str(ir["strategy_id"]),
        version=str(ir["version"]),
        content_hash=str(ir["content_hash"]),
        ir=ir,
    )


def validate_decision_payload(
    envelope: dict[str, object],
) -> DecisionEnvelopeResponse:
    import maxfolio_native

    canonical = maxfolio_native.validate_decision_envelope_json(
        json.dumps(envelope, sort_keys=True)  # pragma: no mutate
    )
    parsed = cast(dict[str, object], json.loads(canonical))  # pragma: no mutate
    decision = cast(dict[str, object], parsed["decision"])  # pragma: no mutate
    return DecisionEnvelopeResponse(
        decision_id=str(parsed["decision_id"]),
        execution_mode=cast(
            ExecutionMode,  # pragma: no mutate
            parsed["execution_mode"],
        ),
        portfolio_id=str(parsed["portfolio_id"]),
        sleeve_id=str(parsed["sleeve_id"]),
        instance_id=str(parsed["instance_id"]),
        strategy_id=str(parsed["strategy_id"]),
        input_snapshot_id=str(parsed["input_snapshot_id"]),
        input_snapshot_hash=str(parsed["input_snapshot_hash"]),
        strategy_dsl_hash=str(parsed["strategy_dsl_hash"]),
        decision_kind=str(decision["kind"]),
        content_hash=str(parsed["content_hash"]),
        envelope=parsed,
    )
