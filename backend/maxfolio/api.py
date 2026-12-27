import os
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .db import lookup
from .sleeve_store import (
    ConflictError,
    get_decision_envelope,
    get_portfolio_config,
    get_rule_pack,
    store_decision_envelope,
    store_portfolio_config,
    store_rule_pack,
    store_strategy_dsl,
)
from .sleeves import (
    CanonicalPortfolioResponse,
    CapabilityCheckRequest,
    CapabilityCheckResponse,
    CompiledStrategyIrResponse,
    DecisionEnvelopeResponse,
    DecisionSubmitRequest,
    PassiveDefaultRequest,
    PortfolioValidateRequest,
    RulePackSubmitRequest,
    StrategyDslCompileRequest,
    ValidatedRulePackResponse,
    build_passive_default_portfolio,
    check_capabilities_payload,
    compile_strategy_dsl_payload,
    parse_rule_pack_payload,
    validate_decision_payload,
    validate_portfolio_payload,
)


def validate_profile(value: str) -> None:
    if value not in ("local", "test"):
        raise ValueError("Only local and test profiles are available")


validate_profile(os.getenv("MAXFOLIO_PROFILE", "local"))
app: FastAPI = FastAPI(title="Maxfolio", version="0.1.0")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


class Status(BaseModel):
    model_config = ConfigDict(frozen=True)
    version: str
    execution: Literal["disabled"]


class Check(BaseModel):
    id: UUID
    created_at: datetime


@app.get("/api/v1/status", operation_id="getStatus")
def status() -> Status:
    return Status(version=app.version, execution="disabled")


@app.get("/api/v1/checks/{key}", operation_id="getVerification")
def verification(key: UUID) -> Check:
    created = lookup(key)
    if created is None:
        raise HTTPException(404, "Unknown verification")
    return Check(id=key, created_at=created)


@app.post(
    "/api/v1/sleeves/default-template", operation_id="getPassiveDefaultSleeveTemplate"
)
def passive_default_template(
    req: PassiveDefaultRequest,
) -> CanonicalPortfolioResponse:
    try:
        return build_passive_default_portfolio(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post("/api/v1/sleeves/validate", operation_id="validatePortfolioConfig")
def validate_sleeve_config(
    req: PortfolioValidateRequest,
) -> CanonicalPortfolioResponse:
    try:
        return validate_portfolio_payload(req.config)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/api/v1/sleeves",
    operation_id="createPortfolioConfig",
    responses={409: {"description": "Conflict with existing immutable record"}},
)
def create_sleeve_config(req: PortfolioValidateRequest) -> CanonicalPortfolioResponse:
    try:
        result = validate_portfolio_payload(req.config)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        return store_portfolio_config(result)
    except ConflictError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get(
    "/api/v1/sleeves/{portfolio_id}/{content_hash}",
    operation_id="getPortfolioConfig",
    responses={404: {"description": "Portfolio config not found"}},
)
def fetch_sleeve_config(
    portfolio_id: str, content_hash: str
) -> CanonicalPortfolioResponse:
    found = get_portfolio_config(portfolio_id, content_hash)
    if found is None:
        raise HTTPException(404, "Unknown portfolio config")
    return found


@app.post("/api/v1/capabilities/check", operation_id="checkCapabilities")
def check_capabilities(req: CapabilityCheckRequest) -> CapabilityCheckResponse:
    try:
        return check_capabilities_payload(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/api/v1/rule-packs",
    operation_id="registerRulePack",
    responses={409: {"description": "Conflict with existing immutable record"}},
)
def register_rule_pack(req: RulePackSubmitRequest) -> ValidatedRulePackResponse:
    try:
        parsed = parse_rule_pack_payload(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        return store_rule_pack(parsed)
    except ConflictError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get(
    "/api/v1/rule-packs/{pack_id}/{content_hash}",
    operation_id="getRulePack",
    responses={404: {"description": "Rule pack not found"}},
)
def fetch_rule_pack(pack_id: str, content_hash: str) -> ValidatedRulePackResponse:
    found = get_rule_pack(pack_id, content_hash)
    if found is None:
        raise HTTPException(404, "Unknown rule pack")
    return found


@app.post(
    "/api/v1/strategy-dsl/compile",
    operation_id="compileStrategyDsl",
    responses={409: {"description": "Conflict with existing immutable record"}},
)
def compile_strategy_dsl_route(
    req: StrategyDslCompileRequest,
) -> CompiledStrategyIrResponse:
    try:
        compiled = compile_strategy_dsl_payload(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        return store_strategy_dsl(compiled, req.format)
    except ConflictError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.post(
    "/api/v1/decisions",
    operation_id="recordDecisionEnvelope",
    responses={409: {"description": "Conflict with existing immutable record"}},
)
def record_decision_envelope(req: DecisionSubmitRequest) -> DecisionEnvelopeResponse:
    try:
        validated = validate_decision_payload(req.envelope)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    try:
        return store_decision_envelope(validated)
    except ConflictError as exc:
        raise HTTPException(409, str(exc)) from exc


@app.get(
    "/api/v1/decisions/{decision_id}",
    operation_id="getDecisionEnvelope",
    responses={404: {"description": "Decision envelope not found"}},
)
def fetch_decision_envelope(decision_id: str) -> DecisionEnvelopeResponse:
    found = get_decision_envelope(decision_id)
    if found is None:
        raise HTTPException(404, "Unknown decision envelope")
    return found
