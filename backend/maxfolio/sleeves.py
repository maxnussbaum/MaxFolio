from __future__ import annotations

import json
from typing import Literal, cast

from pydantic import BaseModel, ConfigDict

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
DslFormat = Literal["toml", "json"]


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


class CapabilityCheckRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    required: dict[str, object]
    granted: dict[str, object]
    execution_mode: ExecutionMode


class CapabilityCheckResponse(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    valid: bool
    execution_mode: ExecutionMode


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

    raw = maxfolio_native.validate_capabilities_json(
        json.dumps(req.required, sort_keys=True),  # pragma: no mutate
        json.dumps(req.granted, sort_keys=True),  # pragma: no mutate
        req.execution_mode,
    )
    data = cast(dict[str, object], json.loads(raw))  # pragma: no mutate
    return CapabilityCheckResponse(
        valid=bool(data["valid"]),
        execution_mode=cast(ExecutionMode, data["execution_mode"]),  # pragma: no mutate
    )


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
