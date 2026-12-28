import os
from datetime import UTC, datetime
from pathlib import Path as FilePath
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Path, Query
from pydantic import BaseModel, ConfigDict, field_validator
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .calendars import (
    CalendarConflictError,
    CalendarError,
    CalendarEventDTO,
    CalendarEventInputDTO,
    CalendarKind,
    CalendarLayerInputDTO,
    CalendarSnapshotRecordDTO,
    InstrumentDayContextDTO,
    ResolvedDayDTO,
    SettlementDateResultDTO,
    UnifiedEventKind,
    compute_settlement_date,
    list_calendar_events,
    load_calendar_layers,
    persist_calendar_snapshot,
    record_calendar_event,
    resolve_day,
    validate_and_hash_layer,
)
from .db import PriceConflict, PriceQuarantineRecord, engine, lookup
from .degradation import (
    CheckpointDTO,
    Environment,
    LayeredHealthResponseDTO,
    ResourceThresholdsDTO,
    SystemResourceProbe,
    UnresolvedFailureDTO,
    build_layered_health,
    evaluate_resource_pressure,
    list_unresolved_failures,
    load_latest_checkpoint,
    load_persisted_capabilities,
)
from .execution_modes import (
    DEFAULT_WORKER_POOL_BUDGETS,
    ModeAuditEventDTO,
    ModePolicyDTO,
    StrategyExecutionConfigDTO,
    WorkerPoolBudgetDTO,
    list_execution_mode_audit_events,
    list_mode_policies,
    list_strategy_execution_configs,
)
from .holdings_macro import (
    HoldingsCoverageResponse,
    HoldingsCycleError,
    HoldingsMacroConflictError,
    HoldingsMacroNotFoundError,
    HoldingsMacroServiceError,
    HoldingsSnapshotCreate,
    HoldingsSnapshotView,
    LookThroughResponse,
    MacroObservationCreate,
    MacroSeriesCreate,
    MacroSeriesKind,
    MacroSeriesView,
    MacroVintageView,
    VintageMode,
    YieldCurveResponse,
    check_holdings_export_allowed,
    check_macro_export_allowed,
    get_holdings_coverage,
    get_macro_vintages,
    get_yield_curve,
    ingest_holdings_snapshot,
    ingest_macro_observation,
    list_holdings_snapshots,
    list_macro_series,
    register_macro_series,
    resolve_holdings_look_through,
)
from .holdings_macro_store import export_holdings_to_parquet, export_macro_to_parquet
from .instruments import (
    CalendarBindingDTO,
    CalendarBindingInputDTO,
    InstrumentClass,
    InstrumentConflictError,
    InstrumentDTO,
    InstrumentError,
    InstrumentInputDTO,
    InstrumentNotFoundError,
    MarketDataProviderDTO,
    MarketDataProviderInputDTO,
    MarketDataTier,
    SymbolMappingDTO,
    SymbolMappingInputDTO,
    bind_instrument_calendar,
    get_instrument,
    list_instruments,
    list_providers,
    register_instrument,
    register_provider,
    register_symbol_mapping,
    resolve_instrument_behavior,
    resolve_symbol,
)
from .ledger import (
    CashBalanceResponse,
    FxQuoteRequest,
    FxQuoteResponse,
    JournalEntryResponse,
    LedgerAccountDTO,
    LedgerConflictError,
    LedgerEnvironment,
    LedgerNotFoundError,
    PostJournalRequest,
    ReverseJournalRequest,
    create_ledger_account,
    get_journal_entry,
    list_cash_balances,
    post_journal_entry,
    quote_fx,
    rebuild_cash_balances,
    reverse_journal_entry,
)
from .observability import (
    AlertPolicyDTO,
    AlertPolicyInputDTO,
    BoundedDeliveryQueue,
    EmergencyStopDTO,
    EmergencyStopError,
    EmergencyStopEventDTO,
    HealthDigestDTO,
    HeartbeatInputDTO,
    HeartbeatStatusDTO,
    IncidentDTO,
    IncidentNotFoundError,
    IncidentReportInputDTO,
    IncidentStatus,
    LocalDiagnosticsDTO,
    OperationalEventDTO,
    ResumeEmergencyStopRequest,
    SimulatedPostHogSink,
    SimulateTelemetryRequest,
    SimulateTelemetryResponse,
    TelemetryEventDTO,
    TriggerEmergencyStopRequest,
    build_health_digest,
    build_local_diagnostics,
    evaluate_heartbeats,
    get_alert_policy,
    list_emergency_stop_events,
    list_emergency_stops,
    list_incidents,
    list_operational_events,
    record_heartbeat,
    record_incident,
    redact_metadata,
    resolve_incident,
    resume_emergency_stop,
    trigger_emergency_stop,
    upsert_alert_policy,
)
from .price_ingestion import (
    BackfillInputDTO,
    BackfillRunDTO,
    CorporateActionInputDTO,
    CoverageReportDTO,
    FixturePriceBarSource,
    Granularity,
    PriceBarViewDTO,
    PriceConflictValidationError,
    PriceHistoryServiceError,
    PriceNotFoundError,
    PriceOverrideInputDTO,
    ProxyLinkInputDTO,
    RetentionDeniedError,
    RetentionPolicyDTO,
    RetentionPolicyInputDTO,
    compute_coverage_report,
    export_dataset_parquet_enforced,
    get_ingestion_run,
    list_retention_policies,
    query_bitemporal_bars,
    record_corporate_action,
    record_price_override,
    record_price_proxy_link,
    record_retention_policy,
    reverse_price_override,
    run_backfill,
)
from .price_store import default_parquet_root
from .projections import (
    AppendPositionEventRequest,
    LotStatus,
    PositionEventResponse,
    PositionProjectionResponse,
    ProjectionConflictError,
    ProjectionNotFoundError,
    RebuildProjectionsRequest,
    RebuildProjectionsResponse,
    ResidualCashResponse,
    TaxLotResponse,
    append_position_event,
    list_positions,
    list_residual_cash,
    list_tax_lots,
    rebuild_position_projections,
)
from .reconciliation import (
    DiscrepancyNotFoundError,
    DiscrepancyResponse,
    DiscrepancyStatus,
    FreshnessPolicyResponse,
    InvariantCheckResponse,
    OperationBlockResponse,
    OperationGateRequest,
    OperationGateResponse,
    PlanInvalidationResponse,
    PositionDesignationResponse,
    ReconciliationConflictError,
    ReconciliationError,
    ReconciliationRunResponse,
    RecordEvidenceRequest,
    RunReconciliationRequest,
    SetPositionDesignationRequest,
    UpsertFreshnessPolicyRequest,
    check_operation_gate,
    list_discrepancies,
    list_operation_blocks,
    list_plan_invalidations,
    list_position_designations,
    list_reconciliation_runs,
    record_discrepancy_evidence,
    run_continuous_invariants,
    run_reconciliation,
    set_position_designation,
    upsert_freshness_policy,
)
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
from .virtual_ownership import (
    AppendVirtualOwnershipEventRequest,
    RebuildVirtualOwnershipRequest,
    RebuildVirtualOwnershipResponse,
    ReconcileVirtualOwnershipResponse,
    ResidualDistributionMode,
    VirtualAllocationPolicyDTO,
    VirtualOwnershipConflictError,
    VirtualOwnershipEventResponse,
    VirtualOwnershipNotFoundError,
    VirtualReservationResponse,
    VirtualRoundingResidualResponse,
    VirtualSleeveCashResponse,
    VirtualSleevePositionResponse,
    append_virtual_ownership_event,
    list_virtual_reservations,
    list_virtual_rounding_residuals,
    list_virtual_sleeve_cash,
    list_virtual_sleeve_positions,
    rebuild_virtual_ownership_projections,
    reconcile_virtual_ownership,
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


@app.post(
    "/api/v1/ledger/accounts",
    operation_id="createLedgerAccount",
    responses={409: {"description": "Ledger account conflict"}},
)
def register_ledger_account(req: LedgerAccountDTO) -> LedgerAccountDTO:
    try:
        return create_ledger_account(req)
    except LedgerConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/api/v1/ledger/journals",
    operation_id="postJournalEntry",
    responses={
        404: {"description": "Unknown ledger account"},
        409: {"description": "Idempotency or reversal conflict"},
    },
)
def submit_journal_entry(req: PostJournalRequest) -> JournalEntryResponse:
    try:
        return post_journal_entry(req)
    except LedgerNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except LedgerConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/ledger/journals/{environment}/{entry_id}",
    operation_id="getJournalEntry",
    responses={404: {"description": "Journal entry not found"}},
)
def fetch_journal_entry(
    environment: LedgerEnvironment, entry_id: str
) -> JournalEntryResponse:
    found = get_journal_entry(environment, entry_id)
    if found is None:
        raise HTTPException(404, "Unknown journal entry")
    return found


@app.post(
    "/api/v1/ledger/journals/{environment}/{entry_id}/reverse",
    operation_id="reverseJournalEntry",
    responses={
        404: {"description": "Original journal entry not found"},
        409: {"description": "Reversal or idempotency conflict"},
    },
)
def submit_journal_reversal(
    environment: LedgerEnvironment, entry_id: str, req: ReverseJournalRequest
) -> JournalEntryResponse:
    try:
        return reverse_journal_entry(environment, entry_id, req)
    except LedgerNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except LedgerConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/ledger/balances/{environment}",
    operation_id="listCashBalances",
)
def fetch_cash_balances(
    environment: LedgerEnvironment, ledger_account_id: str | None = None
) -> list[CashBalanceResponse]:
    return list_cash_balances(environment, ledger_account_id=ledger_account_id)


@app.post(
    "/api/v1/ledger/balances/{environment}/rebuild",
    operation_id="rebuildCashBalances",
)
def rebuild_environment_cash_balances(
    environment: LedgerEnvironment,
) -> list[CashBalanceResponse]:
    return rebuild_cash_balances(environment)


@app.post(
    "/api/v1/ledger/fx/quote",
    operation_id="quoteFxConversion",
)
def compute_fx_quote(req: FxQuoteRequest) -> FxQuoteResponse:
    try:
        return quote_fx(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/api/v1/ledger/events",
    operation_id="appendPositionEvent",
    responses={
        404: {"description": "Referenced record not found"},
        409: {"description": "Event id or idempotency conflict"},
    },
)
def submit_position_event(req: AppendPositionEventRequest) -> PositionEventResponse:
    # Keep specific subclasses before the generic ValueError handler so 404/409 are never demoted to 422.
    try:
        return append_position_event(req)
    except ProjectionNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ProjectionConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/ledger/positions/{environment}",
    operation_id="listPositions",
)
def fetch_positions(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
    instrument_id: str | None = None,
) -> list[PositionProjectionResponse]:
    return list_positions(
        environment,
        ledger_account_id=ledger_account_id,
        instrument_id=instrument_id,
    )


@app.get(
    "/api/v1/ledger/lots/{environment}",
    operation_id="listTaxLots",
)
def fetch_tax_lots(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
    instrument_id: str | None = None,
    status: LotStatus | None = None,
) -> list[TaxLotResponse]:
    return list_tax_lots(
        environment,
        ledger_account_id=ledger_account_id,
        instrument_id=instrument_id,
        status=status,
    )


@app.get(
    "/api/v1/ledger/residual-cash/{environment}",
    operation_id="listResidualCash",
)
def fetch_residual_cash(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
) -> list[ResidualCashResponse]:
    return list_residual_cash(environment, ledger_account_id=ledger_account_id)


@app.post(
    "/api/v1/ledger/projections/{environment}/rebuild",
    operation_id="rebuildPositionProjections",
)
def rebuild_environment_position_projections(
    environment: LedgerEnvironment,
    req: RebuildProjectionsRequest | None = None,
) -> RebuildProjectionsResponse:
    try:
        return rebuild_position_projections(environment, req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/api/v1/ledger/virtual/events",
    operation_id="appendVirtualOwnershipEvent",
    responses={
        404: {"description": "Referenced record not found"},
        409: {"description": "Event id or idempotency conflict"},
    },
)
def submit_virtual_ownership_event(
    req: AppendVirtualOwnershipEventRequest,
) -> VirtualOwnershipEventResponse:
    # Keep specific subclasses before generic ValueError so 404/409 are never demoted to 422.
    try:
        return append_virtual_ownership_event(req)
    except VirtualOwnershipNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except VirtualOwnershipConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/ledger/virtual/cash/{environment}",
    operation_id="listVirtualSleeveCash",
)
def fetch_virtual_sleeve_cash(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
    sleeve_id: str | None = None,
) -> list[VirtualSleeveCashResponse]:
    return list_virtual_sleeve_cash(
        environment,
        ledger_account_id=ledger_account_id,
        sleeve_id=sleeve_id,
    )


@app.get(
    "/api/v1/ledger/virtual/positions/{environment}",
    operation_id="listVirtualSleevePositions",
)
def fetch_virtual_sleeve_positions(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
    sleeve_id: str | None = None,
    instrument_id: str | None = None,
) -> list[VirtualSleevePositionResponse]:
    return list_virtual_sleeve_positions(
        environment,
        ledger_account_id=ledger_account_id,
        sleeve_id=sleeve_id,
        instrument_id=instrument_id,
    )


@app.get(
    "/api/v1/ledger/virtual/reservations/{environment}",
    operation_id="listVirtualReservations",
)
def fetch_virtual_reservations(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
    sleeve_id: str | None = None,
) -> list[VirtualReservationResponse]:
    return list_virtual_reservations(
        environment,
        ledger_account_id=ledger_account_id,
        sleeve_id=sleeve_id,
    )


@app.get(
    "/api/v1/ledger/virtual/residuals/{environment}",
    operation_id="listVirtualRoundingResiduals",
)
def fetch_virtual_rounding_residuals(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
) -> list[VirtualRoundingResidualResponse]:
    return list_virtual_rounding_residuals(
        environment,
        ledger_account_id=ledger_account_id,
    )


@app.post(
    "/api/v1/ledger/virtual/{environment}/rebuild",
    operation_id="rebuildVirtualOwnershipProjections",
)
def rebuild_environment_virtual_ownership(
    environment: LedgerEnvironment,
    req: RebuildVirtualOwnershipRequest | None = None,
) -> RebuildVirtualOwnershipResponse:
    try:
        return rebuild_virtual_ownership_projections(environment, req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/ledger/virtual/{environment}/reconcile",
    operation_id="reconcileVirtualOwnership",
)
def reconcile_environment_virtual_ownership(
    environment: LedgerEnvironment,
    ledger_account_id: str | None = None,
    policy_version: str = Query(default="1", min_length=1, max_length=64),
    residual_mode: Annotated[ResidualDistributionMode, Query()] = "largest_remainder",
    money_scale: int = Query(default=2, ge=0, le=12),
    quantity_scale: int = Query(default=6, ge=0, le=12),
) -> ReconcileVirtualOwnershipResponse:
    try:
        policy = VirtualAllocationPolicyDTO(
            policy_version=policy_version,
            residual_mode=residual_mode,
            money_scale=money_scale,
            quantity_scale=quantity_scale,
        )
        return reconcile_virtual_ownership(
            environment,
            ledger_account_id=ledger_account_id,
            policy=policy,
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/api/v1/reconciliation/{environment}/run",
    operation_id="runReconciliation",
    responses={409: {"description": "Idempotency key conflict"}},
)
def run_environment_reconciliation(
    environment: LedgerEnvironment,
    req: RunReconciliationRequest,
) -> ReconciliationRunResponse:
    try:
        return run_reconciliation(environment, req)
    except ReconciliationConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (ReconciliationError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/reconciliation/{environment}/runs",
    operation_id="listReconciliationRuns",
)
def fetch_reconciliation_runs(
    environment: LedgerEnvironment,
) -> list[ReconciliationRunResponse]:
    return list_reconciliation_runs(environment)


@app.get(
    "/api/v1/reconciliation/{environment}/discrepancies",
    operation_id="listDiscrepancies",
)
def fetch_discrepancies(
    environment: LedgerEnvironment,
    status: Annotated[DiscrepancyStatus | None, Query()] = None,
    scope_key: Annotated[str | None, Query(min_length=1, max_length=256)] = None,
) -> list[DiscrepancyResponse]:
    return list_discrepancies(environment, status=status, scope_key=scope_key)


@app.post(
    "/api/v1/reconciliation/{environment}/discrepancies/{discrepancy_id}/evidence",
    operation_id="recordDiscrepancyEvidence",
    responses={
        404: {"description": "Discrepancy not found"},
        409: {"description": "Conflicting evidence event"},
    },
)
def record_environment_discrepancy_evidence(
    environment: LedgerEnvironment,
    discrepancy_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: RecordEvidenceRequest,
) -> DiscrepancyResponse:
    try:
        return record_discrepancy_evidence(environment, discrepancy_id, req)
    except DiscrepancyNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ReconciliationConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/reconciliation/{environment}/blocks",
    operation_id="listOperationBlocks",
)
def fetch_operation_blocks(
    environment: LedgerEnvironment,
) -> list[OperationBlockResponse]:
    return list_operation_blocks(environment)


@app.post(
    "/api/v1/reconciliation/{environment}/gate",
    operation_id="checkOperationGate",
)
def check_environment_operation_gate(
    environment: LedgerEnvironment,
    req: OperationGateRequest,
) -> OperationGateResponse:
    try:
        return check_operation_gate(environment, req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.post(
    "/api/v1/reconciliation/{environment}/designations",
    operation_id="setPositionDesignation",
    responses={409: {"description": "Designation already exists"}},
)
def set_environment_position_designation(
    environment: LedgerEnvironment,
    req: SetPositionDesignationRequest,
) -> PositionDesignationResponse:
    try:
        return set_position_designation(environment, req)
    except ReconciliationConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/reconciliation/{environment}/designations",
    operation_id="listPositionDesignations",
)
def fetch_position_designations(
    environment: LedgerEnvironment,
) -> list[PositionDesignationResponse]:
    return list_position_designations(environment)


@app.get(
    "/api/v1/reconciliation/{environment}/invalidations",
    operation_id="listPlanInvalidations",
)
def fetch_plan_invalidations(
    environment: LedgerEnvironment,
) -> list[PlanInvalidationResponse]:
    return list_plan_invalidations(environment)


@app.put(
    "/api/v1/reconciliation/{environment}/freshness-policies",
    operation_id="upsertFreshnessPolicy",
)
def upsert_environment_freshness_policy(
    environment: LedgerEnvironment,
    req: UpsertFreshnessPolicyRequest,
) -> FreshnessPolicyResponse:
    try:
        return upsert_freshness_policy(environment, req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/reconciliation/{environment}/invariants",
    operation_id="checkFinancialInvariants",
)
def check_environment_invariants(
    environment: LedgerEnvironment,
    now: Annotated[str, Query(min_length=1, max_length=64)],
    ledger_balanced: Annotated[bool, Query()] = True,
) -> list[InvariantCheckResponse]:
    try:
        return run_continuous_invariants(
            environment, now, ledger_balanced=ledger_balanced
        )
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/health/capabilities",
    operation_id="getCapabilityHealth",
)
def get_capability_health(
    environment: Annotated[Environment, Query()] = "simulated",
) -> LayeredHealthResponseDTO:
    checked_at = datetime.now(tz=UTC).isoformat().replace("+00:00", "Z")
    thresholds = ResourceThresholdsDTO()
    extra_caps = ()
    try:
        with Session(engine()) as session:
            snapshot = SystemResourceProbe(session=session).snapshot()
            extra_caps = load_persisted_capabilities(session, environment=environment)
    except (KeyError, SQLAlchemyError):
        raw = SystemResourceProbe(session=None).snapshot()
        snapshot = raw.model_copy(update={"persistence_writable": False})

    decision = evaluate_resource_pressure(snapshot, thresholds)
    return build_layered_health(
        environment=environment,
        resource_decision=decision,
        checked_at=checked_at,
        execution_enabled=False,
        extra_capabilities=extra_caps,
    )


@app.get(
    "/api/v1/health/failures",
    operation_id="listUnresolvedFailures",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_unresolved_failures(
    environment: Annotated[Environment, Query()] = "simulated",
    include_resolved: Annotated[bool, Query()] = False,
) -> list[UnresolvedFailureDTO]:
    try:
        with Session(engine()) as session:
            return list(
                list_unresolved_failures(
                    session,
                    environment=environment,
                    include_resolved=include_resolved,
                )
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/health/checkpoints/{workflow_id}",
    operation_id="getWorkflowCheckpoint",
    responses={
        404: {"description": "Checkpoint not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_workflow_checkpoint(
    workflow_id: Annotated[str, Path(min_length=1, max_length=128)],
    environment: Annotated[Environment, Query()] = "simulated",
) -> CheckpointDTO:
    try:
        with Session(engine()) as session:
            cp = load_latest_checkpoint(
                session,
                environment=environment,
                workflow_id=workflow_id,
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc
    if cp is None:
        raise HTTPException(404, "Checkpoint not found")
    return cp


@app.get(
    "/api/v1/execution-modes/policies",
    operation_id="listExecutionModePolicies",
)
def get_execution_mode_policies() -> list[ModePolicyDTO]:
    return list_mode_policies()


@app.get(
    "/api/v1/execution-modes/queues",
    operation_id="listWorkerQueueBudgets",
)
def get_worker_queue_budgets() -> list[WorkerPoolBudgetDTO]:
    return [
        DEFAULT_WORKER_POOL_BUDGETS[env]
        for env in ("live", "shadow", "simulated", "research")
    ]


@app.get(
    "/api/v1/execution-modes/configs",
    operation_id="listStrategyExecutionConfigs",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_strategy_execution_configs(
    environment: Annotated[Environment, Query()] = "research",
) -> list[StrategyExecutionConfigDTO]:
    try:
        with Session(engine()) as session:
            return list_strategy_execution_configs(session, environment=environment)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/execution-modes/audit-events",
    operation_id="listExecutionModeAuditEvents",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_execution_mode_audit_events(
    environment: Annotated[Environment, Query()] = "research",
    strategy_id: Annotated[str | None, Query(max_length=128)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[ModeAuditEventDTO]:
    try:
        with Session(engine()) as session:
            return list_execution_mode_audit_events(
                session,
                environment=environment,
                strategy_id=strategy_id,
                limit=limit,
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


class ResolveIncidentRequest(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")
    reason: str

    @field_validator("reason")
    @classmethod
    def _validate_reason(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned or len(cleaned) > 256:
            raise ValueError("reason must be non-blank and at most 256 characters")
        return cleaned


class EmergencyStopsResponseDTO(BaseModel):
    model_config = ConfigDict(frozen=True)
    stops: list[EmergencyStopDTO]
    events: list[EmergencyStopEventDTO]


@app.get(
    "/api/v1/operations/diagnostics",
    operation_id="getLocalDiagnostics",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_local_diagnostics(
    environment: Annotated[Environment, Query()] = "simulated",
) -> LocalDiagnosticsDTO:
    try:
        with Session(engine()) as session:
            return build_local_diagnostics(session, environment=environment)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/operations/stops",
    operation_id="listEmergencyStops",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_emergency_stops() -> EmergencyStopsResponseDTO:
    try:
        with Session(engine()) as session:
            return EmergencyStopsResponseDTO(
                stops=list_emergency_stops(session),
                events=list_emergency_stop_events(session, limit=50),
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/operations/stops/trigger",
    operation_id="triggerEmergencyStop",
    responses={503: {"description": "Persistence unavailable"}},
)
def post_trigger_emergency_stop(
    req: TriggerEmergencyStopRequest,
) -> EmergencyStopDTO:
    try:
        with Session(engine()) as session:
            return trigger_emergency_stop(session, req)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/operations/stops/resume",
    operation_id="resumeEmergencyStop",
    responses={
        409: {"description": "Resume confirmation failed"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_resume_emergency_stop(
    req: ResumeEmergencyStopRequest,
) -> EmergencyStopDTO:
    try:
        with Session(engine()) as session:
            return resume_emergency_stop(session, req)
    except EmergencyStopError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/operations/incidents",
    operation_id="listIncidents",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_incidents(
    environment: Annotated[Environment | None, Query()] = None,
    status: Annotated[IncidentStatus | None, Query()] = None,
) -> list[IncidentDTO]:
    try:
        with Session(engine()) as session:
            return list_incidents(session, environment=environment, status=status)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/operations/incidents",
    operation_id="reportIncident",
    responses={503: {"description": "Persistence unavailable"}},
)
def post_report_incident(req: IncidentReportInputDTO) -> IncidentDTO:
    try:
        with Session(engine()) as session:
            return record_incident(session, req)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/operations/incidents/{incident_id}/resolve",
    operation_id="resolveIncident",
    responses={
        404: {"description": "Incident not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_resolve_incident(
    incident_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: ResolveIncidentRequest,
) -> IncidentDTO:
    try:
        with Session(engine()) as session:
            return resolve_incident(session, incident_id, req.reason)
    except IncidentNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/operations/heartbeats",
    operation_id="listHeartbeats",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_heartbeats(
    environment: Annotated[Environment, Query()] = "simulated",
) -> list[HeartbeatStatusDTO]:
    try:
        with Session(engine()) as session:
            return evaluate_heartbeats(session, environment=environment, read_only=True)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/operations/heartbeats",
    operation_id="recordHeartbeat",
    responses={503: {"description": "Persistence unavailable"}},
)
def post_record_heartbeat(req: HeartbeatInputDTO) -> HeartbeatStatusDTO:
    try:
        with Session(engine()) as session:
            return record_heartbeat(session, req)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/operations/alert-policy",
    operation_id="getAlertPolicy",
    responses={503: {"description": "Persistence unavailable"}},
)
def fetch_alert_policy(
    environment: Annotated[Environment, Query()] = "simulated",
) -> AlertPolicyDTO:
    try:
        with Session(engine()) as session:
            return get_alert_policy(session, environment=environment)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.put(
    "/api/v1/operations/alert-policy",
    operation_id="upsertAlertPolicy",
    responses={503: {"description": "Persistence unavailable"}},
)
def put_alert_policy(req: AlertPolicyInputDTO) -> AlertPolicyDTO:
    try:
        with Session(engine()) as session:
            return upsert_alert_policy(session, req)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/operations/history",
    operation_id="listOperationalHistory",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_operational_history(
    environment: Annotated[Environment, Query()] = "simulated",
    limit: Annotated[int, Query(ge=1, le=500)] = 50,
) -> list[OperationalEventDTO]:
    try:
        with Session(engine()) as session:
            return list_operational_events(
                session, environment=environment, limit=limit
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/operations/digest",
    operation_id="getHealthDigest",
    responses={503: {"description": "Persistence unavailable"}},
)
def fetch_health_digest(
    environment: Annotated[Environment, Query()] = "simulated",
    template_name: Annotated[str, Query(min_length=1, max_length=64)] = "daily_health",
) -> HealthDigestDTO:
    try:
        with Session(engine()) as session:
            return build_health_digest(
                session, environment=environment, template_name=template_name
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/operations/telemetry/simulate",
    operation_id="simulateTelemetryEvent",
)
def post_simulate_telemetry(
    req: SimulateTelemetryRequest,
) -> SimulateTelemetryResponse:
    sanitized = redact_metadata(req.metadata)
    event = TelemetryEventDTO(
        event_name=req.event_name,
        environment=req.environment,
        component=req.component,
        replay_enabled=False,
    )
    # Per-request queue exercises the real BoundedDeliveryQueue -> Sink path for a single simulated event.
    queue: BoundedDeliveryQueue[TelemetryEventDTO] = BoundedDeliveryQueue(max_size=16)
    accepted = queue.enqueue(event)
    sink = SimulatedPostHogSink(online=req.posthog_online)
    queue.flush(sink.deliver)
    return SimulateTelemetryResponse(
        accepted=accepted,
        replay_enabled=False,
        sanitized_metadata=sanitized,
        posthog_delivered=sink.delivered_count,
        posthog_offline_failures=sink.offline_failures,
        queue_dropped=queue.dropped_count,
    )


# ---------------------------------------------------------------------------
# M07a: Instrument Master, Provider Registry & Tiered Calendars
# ---------------------------------------------------------------------------


@app.post(
    "/api/v1/market-data/providers",
    operation_id="registerMarketDataProvider",
    responses={
        409: {"description": "Conflicting provider record"},
        422: {"description": "Invalid provider input or reference"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_register_market_data_provider(
    req: MarketDataProviderInputDTO,
) -> MarketDataProviderDTO:
    try:
        with Session(engine()) as session:
            result = register_provider(session, req)
            session.commit()
            return result
    except InstrumentConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except InstrumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/market-data/providers",
    operation_id="listMarketDataProviders",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_market_data_providers(
    tier: Annotated[MarketDataTier | None, Query()] = None,
    enabled_only: Annotated[bool, Query()] = False,
) -> list[MarketDataProviderDTO]:
    try:
        with Session(engine()) as session:
            return list_providers(session, tier=tier, enabled_only=enabled_only)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/instruments",
    operation_id="registerInstrument",
    responses={
        409: {"description": "Conflicting instrument record"},
        422: {"description": "Invalid instrument input or reference"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_register_instrument(req: InstrumentInputDTO) -> InstrumentDTO:
    try:
        with Session(engine()) as session:
            result = register_instrument(session, req)
            session.commit()
            return result
    except InstrumentConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except InstrumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/instruments",
    operation_id="listInstruments",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_instruments(
    is_research_only: Annotated[bool | None, Query()] = None,
    instrument_class: Annotated[InstrumentClass | None, Query()] = None,
) -> list[InstrumentDTO]:
    try:
        with Session(engine()) as session:
            return list_instruments(
                session,
                is_research_only=is_research_only,
                instrument_class=instrument_class,
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/instruments/resolve",
    operation_id="resolveSymbol",
    responses={
        404: {"description": "No matching symbol mapping"},
        422: {"description": "Invalid or ambiguous symbol query"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_resolve_symbol(
    symbol: Annotated[str, Query(min_length=1, max_length=32)],
    venue_mic: Annotated[str, Query(min_length=4, max_length=4)],
    effective_at: Annotated[str, Query(min_length=1)],
    as_of_known_at: Annotated[str, Query(min_length=1)],
) -> SymbolMappingDTO:
    try:
        with Session(engine()) as session:
            resolved = resolve_symbol(
                session, symbol, venue_mic, effective_at, as_of_known_at
            )
    except InstrumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc
    if resolved is None:
        raise HTTPException(404, f"No mapping for {symbol}@{venue_mic}")
    return resolved


@app.get(
    "/api/v1/instruments/{instrument_id}",
    operation_id="getInstrument",
    responses={
        404: {"description": "Instrument not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_instrument_by_id(
    instrument_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> InstrumentDTO:
    try:
        with Session(engine()) as session:
            return get_instrument(session, instrument_id)
    except InstrumentNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/instruments/{instrument_id}/symbols",
    operation_id="registerSymbolMapping",
    responses={
        404: {"description": "Instrument not found"},
        409: {"description": "Overlapping symbol mapping"},
        422: {"description": "Invalid symbol mapping input or reference"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_register_symbol_mapping(
    instrument_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: SymbolMappingInputDTO,
) -> SymbolMappingDTO:
    try:
        with Session(engine()) as session:
            result = register_symbol_mapping(session, instrument_id, req)
            session.commit()
            return result
    except InstrumentNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except InstrumentConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except InstrumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/instruments/{instrument_id}/calendars",
    operation_id="bindInstrumentCalendar",
    responses={
        404: {"description": "Instrument not found"},
        409: {"description": "Overlapping calendar binding"},
        422: {"description": "Invalid calendar binding input or reference"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_bind_instrument_calendar(
    instrument_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: CalendarBindingInputDTO,
) -> CalendarBindingDTO:
    try:
        with Session(engine()) as session:
            result = bind_instrument_calendar(session, instrument_id, req)
            session.commit()
            return result
    except InstrumentNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except InstrumentConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except InstrumentError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/instruments/{instrument_id}/calendar-day",
    operation_id="resolveInstrumentDay",
    responses={
        404: {"description": "Instrument or binding not found"},
        422: {"description": "Calendar coverage missing or invalid"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_resolve_instrument_day(
    instrument_id: Annotated[str, Path(min_length=1, max_length=128)],
    target_date: Annotated[str, Query(min_length=10, max_length=10)],
    as_of_known_at: Annotated[str | None, Query()] = None,
) -> InstrumentDayContextDTO:
    try:
        with Session(engine()) as session:
            return resolve_instrument_behavior(
                session,
                instrument_id,
                target_date,
                as_of_known_at=as_of_known_at,
            )
    except InstrumentNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (InstrumentError, CalendarError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/calendars/snapshots",
    operation_id="persistCalendarSnapshot",
    responses={
        409: {"description": "Conflicting calendar snapshot"},
        422: {"description": "Invalid calendar layer"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_persist_calendar_snapshot(
    req: CalendarLayerInputDTO,
) -> CalendarSnapshotRecordDTO:
    try:
        validated = validate_and_hash_layer(req.model_dump(mode="json"))
        with Session(engine()) as session:
            result = persist_calendar_snapshot(session, validated)
            session.commit()
            return result
    except CalendarConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except CalendarError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/calendars/resolve",
    operation_id="resolveCalendarDay",
    responses={
        422: {"description": "No calendar tier covers date"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_resolve_calendar_day(
    calendar_id: Annotated[str, Query(min_length=1, max_length=64)],
    calendar_kind: Annotated[CalendarKind, Query()],
    target_date: Annotated[str, Query(min_length=10, max_length=10)],
) -> ResolvedDayDTO:
    try:
        with Session(engine()) as session:
            layers = load_calendar_layers(session, calendar_ids=[calendar_id])
        return resolve_day(layers, calendar_id, calendar_kind, target_date)
    except CalendarError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/calendars/settlement",
    operation_id="computeSettlementDate",
    responses={
        422: {"description": "Invalid cycle or missing settlement coverage"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_compute_settlement_date(
    trade_date: Annotated[str, Query(min_length=10, max_length=10)],
    cycle_days: Annotated[int, Query(ge=0, le=10)],
    settlement_calendar_id: Annotated[str, Query(min_length=1, max_length=64)],
) -> SettlementDateResultDTO:
    try:
        with Session(engine()) as session:
            layers = load_calendar_layers(
                session, calendar_ids=[settlement_calendar_id]
            )
        return compute_settlement_date(
            trade_date, cycle_days, layers, settlement_calendar_id
        )
    except CalendarError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/calendars/events",
    operation_id="recordCalendarEvent",
    responses={
        409: {"description": "Conflicting calendar event"},
        422: {"description": "Invalid calendar event"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_record_calendar_event(req: CalendarEventInputDTO) -> CalendarEventDTO:
    try:
        with Session(engine()) as session:
            result = record_calendar_event(session, req)
            session.commit()
            return result
    except CalendarConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except CalendarError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/calendars/events",
    operation_id="listCalendarEvents",
    responses={
        422: {"description": "Invalid date filter"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_calendar_events(
    start_date: Annotated[str | None, Query()] = None,
    end_date: Annotated[str | None, Query()] = None,
    event_kind: Annotated[UnifiedEventKind | None, Query()] = None,
    instrument_id: Annotated[str | None, Query()] = None,
    calendar_id: Annotated[str | None, Query()] = None,
) -> list[CalendarEventDTO]:
    try:
        with Session(engine()) as session:
            return list_calendar_events(
                session,
                start_date=start_date,
                end_date=end_date,
                event_kind=event_kind,
                instrument_id=instrument_id,
                calendar_id=calendar_id,
            )
    except CalendarError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


class ReverseOverrideRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reversal_id: str
    reason: str
    author: str
    known_at: str


class ExportParquetResponseDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    dataset_id: str
    written_paths: list[str]


class PriceConflictDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    conflict_id: str
    instrument_id: str
    existing_bar_id: str
    candidate_bar_id: str
    session_date: str
    granularity: str
    venue_mic: str
    diff_json: list[dict[str, str]]
    detected_at: str
    resolution_status: str


class PriceQuarantineDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    quarantine_id: str
    provider_id: str
    schema_version: str
    reason_code: str
    detail: str
    quarantined_at: str


@app.post(
    "/api/v1/prices/retention-policies",
    operation_id="createPriceRetentionPolicy",
    responses={
        409: {"description": "Conflicting policy_id"},
        422: {"description": "Invalid retention policy"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_price_retention_policy(
    payload: RetentionPolicyInputDTO,
) -> RetentionPolicyDTO:
    try:
        with Session(engine()) as session:
            res = record_retention_policy(session, payload)
            session.commit()
            return res
    except PriceConflictValidationError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/prices/retention-policies",
    operation_id="listPriceRetentionPolicies",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_price_retention_policies(
    provider_id: Annotated[str | None, Query()] = None,
) -> list[RetentionPolicyDTO]:
    try:
        with Session(engine()) as session:
            return list_retention_policies(session, provider_id=provider_id)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/prices/ingest/backfill",
    operation_id="runPriceBackfill",
    responses={
        409: {"description": "Conflicting idempotency_key"},
        422: {"description": "Invalid backfill request"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_price_backfill(payload: BackfillInputDTO) -> BackfillRunDTO:
    default_fixture = (
        FilePath(__file__).resolve().parents[2]
        / "config/prices/synthetic_daily_bars_v1.toml"
    )
    fixture = FilePath(os.environ.get("MAXFOLIO_PRICE_FIXTURE", str(default_fixture)))
    try:
        source = FixturePriceBarSource(fixture)
        with Session(engine()) as session:
            res = run_backfill(session, payload, source)
            session.commit()
            return res
    except PriceConflictValidationError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except OSError as exc:
        raise HTTPException(422, f"Fixture file unavailable: {exc}") from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/prices/ingestion-runs/{run_id}",
    operation_id="getPriceIngestionRun",
    responses={
        404: {"description": "Ingestion run not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def fetch_price_ingestion_run(run_id: str) -> BackfillRunDTO:
    try:
        with Session(engine()) as session:
            return get_ingestion_run(session, run_id)
    except PriceNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/prices/bars",
    operation_id="listPriceBars",
    responses={
        422: {"description": "Invalid query"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_price_bars(
    instrument_id: Annotated[str, Query()],
    start_date: Annotated[str | None, Query()] = None,
    end_date: Annotated[str | None, Query()] = None,
    as_of_known_at: Annotated[str | None, Query()] = None,
    as_of_date: Annotated[str | None, Query()] = None,
    require_as_of: Annotated[bool, Query()] = False,
    granularity: Annotated[Granularity, Query()] = "daily",
    include_adjusted: Annotated[bool, Query()] = False,
    adjustment_version: Annotated[str | None, Query()] = None,
    include_proxy: Annotated[bool, Query()] = False,
    backend: Annotated[Literal["postgres", "duckdb"], Query()] = "postgres",
) -> list[PriceBarViewDTO]:
    try:
        with Session(engine()) as session:
            return query_bitemporal_bars(
                session,
                instrument_id=instrument_id,
                start_date=start_date,
                end_date=end_date,
                as_of_known_at=as_of_known_at,
                as_of_date=as_of_date,
                require_as_of=require_as_of,
                granularity=granularity,
                include_adjusted=include_adjusted,
                adjustment_version=adjustment_version,
                include_proxy=include_proxy,
                backend=backend,
            )
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/prices/datasets/{dataset_id}/export-parquet",
    operation_id="exportPriceDatasetParquet",
    responses={
        403: {"description": "Export disallowed by retention policy"},
        404: {"description": "Dataset not found"},
        422: {"description": "Invalid date or timestamp"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_export_price_dataset_parquet(
    dataset_id: str,
    as_of_date: Annotated[str, Query(min_length=10, max_length=10)],
    as_of_known_at: Annotated[str | None, Query()] = None,
) -> ExportParquetResponseDTO:
    try:
        with Session(engine()) as session:
            paths = export_dataset_parquet_enforced(
                session,
                dataset_id,
                as_of_date=as_of_date,
                as_of_known_at=as_of_known_at,
            )
            return ExportParquetResponseDTO(dataset_id=dataset_id, written_paths=paths)
    except RetentionDeniedError as exc:
        raise HTTPException(403, str(exc)) from exc
    except PriceNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/prices/coverage/{instrument_id}",
    operation_id="getPriceCoverage",
    responses={
        404: {"description": "Instrument not found"},
        422: {"description": "Invalid date or timestamp"},
        503: {"description": "Persistence unavailable"},
    },
)
def fetch_price_coverage(
    instrument_id: str,
    start_date: Annotated[str, Query()] = "2024-05-20",
    end_date: Annotated[str, Query()] = "2024-05-31",
    as_of_known_at: Annotated[str | None, Query()] = None,
) -> CoverageReportDTO:
    try:
        with Session(engine()) as session:
            return compute_coverage_report(
                session,
                instrument_id=instrument_id,
                start_date=start_date,
                end_date=end_date,
                as_of_known_at=as_of_known_at,
            )
    except PriceNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/prices/conflicts",
    operation_id="listPriceConflicts",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_price_conflicts(
    instrument_id: Annotated[str | None, Query()] = None,
) -> list[PriceConflictDTO]:
    try:
        with Session(engine()) as session:
            stmt = select(PriceConflict).order_by(PriceConflict.detected_at.desc())
            if instrument_id is not None:
                stmt = stmt.where(PriceConflict.instrument_id == instrument_id)
            rows = session.scalars(stmt).all()
            return [
                PriceConflictDTO(
                    conflict_id=r.conflict_id,
                    instrument_id=r.instrument_id,
                    existing_bar_id=r.existing_bar_id,
                    candidate_bar_id=r.candidate_bar_id,
                    session_date=r.session_date,
                    granularity=r.granularity,
                    venue_mic=r.venue_mic,
                    diff_json=r.diff_json,
                    detected_at=(
                        r.detected_at.astimezone(UTC)
                        if r.detected_at.tzinfo is not None
                        else r.detected_at.replace(tzinfo=UTC)
                    )
                    .isoformat()
                    .replace("+00:00", "Z"),
                    resolution_status=r.resolution_status,
                )
                for r in rows
            ]
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/prices/quarantine",
    operation_id="listPriceQuarantine",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_price_quarantine() -> list[PriceQuarantineDTO]:
    try:
        with Session(engine()) as session:
            rows = session.scalars(
                select(PriceQuarantineRecord).order_by(
                    PriceQuarantineRecord.quarantined_at.desc()
                )
            ).all()
            return [
                PriceQuarantineDTO(
                    quarantine_id=r.quarantine_id,
                    provider_id=r.provider_id,
                    schema_version=r.schema_version,
                    reason_code=r.reason_code,
                    detail=r.detail,
                    quarantined_at=(
                        r.quarantined_at.astimezone(UTC)
                        if r.quarantined_at.tzinfo is not None
                        else r.quarantined_at.replace(tzinfo=UTC)
                    )
                    .isoformat()
                    .replace("+00:00", "Z"),
                )
                for r in rows
            ]
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/prices/corporate-actions",
    operation_id="createPriceCorporateAction",
    responses={
        409: {"description": "Conflicting action_id"},
        422: {"description": "Invalid corporate action"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_price_corporate_action(
    payload: CorporateActionInputDTO,
) -> dict[str, object]:
    try:
        with Session(engine()) as session:
            res = record_corporate_action(session, payload)
            session.commit()
            return res
    except PriceConflictValidationError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/prices/proxy-links",
    operation_id="createPriceProxyLink",
    responses={
        409: {"description": "Overlapping or cyclic proxy link"},
        422: {"description": "Invalid proxy link or timestamp"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_price_proxy_link(payload: ProxyLinkInputDTO) -> dict[str, object]:
    try:
        with Session(engine()) as session:
            res = record_price_proxy_link(session, payload)
            session.commit()
            return res
    except PriceConflictValidationError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/prices/overrides",
    operation_id="createPriceOverride",
    responses={
        409: {"description": "Conflicting override_id"},
        422: {"description": "Invalid override"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_price_override(payload: PriceOverrideInputDTO) -> dict[str, object]:
    try:
        with Session(engine()) as session:
            res = record_price_override(session, payload)
            session.commit()
            return res
    except PriceConflictValidationError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/prices/overrides/{override_id}/reverse",
    operation_id="reversePriceOverride",
    responses={
        404: {"description": "Override not found"},
        409: {"description": "Conflicting reversal_id"},
        422: {"description": "Invalid reversal"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_reverse_price_override(
    override_id: str, payload: ReverseOverrideRequestDTO
) -> dict[str, object]:
    try:
        with Session(engine()) as session:
            res = reverse_price_override(
                session,
                override_id,
                reversal_id=payload.reversal_id,
                reason=payload.reason,
                author=payload.author,
                known_at=payload.known_at,
            )
            session.commit()
            return res
    except PriceNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PriceConflictValidationError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (PriceHistoryServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


class ExportHoldingsParquetRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parent_instrument_id: str | None = None


class ExportMacroParquetRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    series_id: str | None = None


class ParquetExportResultDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    files_written: list[str]
    file_count: int


@app.post(
    "/api/v1/holdings/snapshots",
    operation_id="ingestHoldingsSnapshot",
    status_code=201,
    responses={
        404: {"description": "Instrument or provider not found"},
        409: {"description": "Conflicting snapshot identifier"},
        422: {"description": "Invalid holdings snapshot payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_holdings_snapshot(payload: HoldingsSnapshotCreate) -> HoldingsSnapshotView:
    try:
        with Session(engine()) as session:
            result = ingest_holdings_snapshot(session, payload)
            session.commit()
            return result
    except HoldingsMacroNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except HoldingsMacroConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/holdings/snapshots",
    operation_id="listHoldingsSnapshots",
    responses={
        422: {"description": "Invalid query parameter"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_holdings_snapshots(
    parent_instrument_id: str | None = Query(default=None),
    as_of_known_at: str | None = Query(default=None),
) -> list[HoldingsSnapshotView]:
    try:
        with Session(engine()) as session:
            return list_holdings_snapshots(
                session,
                parent_instrument_id=parent_instrument_id,
                as_of_known_at=as_of_known_at,
            )
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/holdings/{instrument_id}/look-through",
    operation_id="resolveHoldingsLookThrough",
    responses={
        422: {"description": "Cycle detected or invalid parameters"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_holdings_look_through(
    instrument_id: Annotated[str, Path(min_length=1, max_length=128)],
    as_of_known_at: str | None = Query(default=None),
    max_depth: int = Query(default=16, ge=1, le=64),
) -> LookThroughResponse:
    try:
        with Session(engine()) as session:
            return resolve_holdings_look_through(
                session,
                root_instrument_id=instrument_id,
                as_of_known_at=as_of_known_at,
                max_depth=max_depth,
            )
    except (HoldingsCycleError, HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/holdings/coverage",
    operation_id="getHoldingsCoverage",
    responses={
        422: {"description": "Invalid query parameter"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_holdings_coverage_route(
    instrument_ids: Annotated[list[str] | None, Query()] = None,
    as_of_known_at: Annotated[str | None, Query()] = None,
) -> HoldingsCoverageResponse:
    try:
        with Session(engine()) as session:
            return get_holdings_coverage(
                session,
                instrument_ids=instrument_ids or [],
                as_of_known_at=as_of_known_at,
            )
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/holdings/export-parquet",
    operation_id="exportHoldingsParquet",
    responses={
        403: {"description": "Export denied by retention policy"},
        422: {"description": "Invalid export parameters"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_export_holdings_parquet(
    payload: ExportHoldingsParquetRequestDTO,
) -> ParquetExportResultDTO:
    try:
        with Session(engine()) as session:
            check_holdings_export_allowed(
                session, parent_instrument_id=payload.parent_instrument_id
            )
            out_dir = default_parquet_root() / "holdings"
            paths = export_holdings_to_parquet(
                session,
                out_dir,
                parent_instrument_id=payload.parent_instrument_id,
            )
            return ParquetExportResultDTO(
                files_written=[str(p) for p in paths], file_count=len(paths)
            )
    except RetentionDeniedError as exc:
        raise HTTPException(403, str(exc)) from exc
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/macro/series",
    operation_id="registerMacroSeries",
    status_code=201,
    responses={
        404: {"description": "Provider not found"},
        409: {"description": "Conflicting macro series definition"},
        422: {"description": "Invalid macro series payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_macro_series(payload: MacroSeriesCreate) -> MacroSeriesView:
    try:
        with Session(engine()) as session:
            result = register_macro_series(session, payload)
            session.commit()
            return result
    except HoldingsMacroNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except HoldingsMacroConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/macro/series",
    operation_id="listMacroSeries",
    responses={
        503: {"description": "Persistence unavailable"},
    },
)
def get_macro_series_route(
    series_kind: Annotated[MacroSeriesKind | None, Query()] = None,
) -> list[MacroSeriesView]:
    try:
        with Session(engine()) as session:
            return list_macro_series(session, series_kind=series_kind)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/macro/observations",
    operation_id="ingestMacroObservation",
    status_code=201,
    responses={
        404: {"description": "Series or provider not found"},
        409: {"description": "Conflicting observation identifier"},
        422: {"description": "Invalid macro observation payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_macro_observation(payload: MacroObservationCreate) -> MacroVintageView:
    try:
        with Session(engine()) as session:
            result = ingest_macro_observation(session, payload)
            session.commit()
            return result
    except HoldingsMacroNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except HoldingsMacroConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/macro/series/{series_id}/vintages",
    operation_id="getMacroVintages",
    responses={
        404: {"description": "Macro series not found"},
        422: {"description": "Invalid vintage query parameters"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_macro_vintages_route(
    series_id: Annotated[str, Path(min_length=1, max_length=128)],
    as_of_known_at: Annotated[str | None, Query()] = None,
    mode: Annotated[VintageMode, Query()] = "latest_as_of",
) -> list[MacroVintageView]:
    try:
        with Session(engine()) as session:
            return get_macro_vintages(
                session,
                series_id=series_id,
                as_of_known_at=as_of_known_at,
                mode=mode,
            )
    except HoldingsMacroNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/macro/yield-curves/{curve_date}",
    operation_id="getYieldCurve",
    responses={
        422: {"description": "Invalid curve date or timestamp"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_yield_curve_route(
    curve_date: Annotated[str, Path(min_length=10, max_length=10)],
    as_of_known_at: str | None = Query(default=None),
) -> YieldCurveResponse:
    try:
        with Session(engine()) as session:
            return get_yield_curve(
                session,
                curve_date=curve_date,
                as_of_known_at=as_of_known_at,
            )
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/macro/export-parquet",
    operation_id="exportMacroParquet",
    responses={
        403: {"description": "Export denied by retention policy"},
        422: {"description": "Invalid export parameters"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_export_macro_parquet(
    payload: ExportMacroParquetRequestDTO,
) -> ParquetExportResultDTO:
    try:
        with Session(engine()) as session:
            check_macro_export_allowed(session, series_id=payload.series_id)
            out_dir = default_parquet_root() / "macro"
            paths = export_macro_to_parquet(
                session,
                out_dir,
                series_id=payload.series_id,
            )
            return ParquetExportResultDTO(
                files_written=[str(p) for p in paths], file_count=len(paths)
            )
    except RetentionDeniedError as exc:
        raise HTTPException(403, str(exc)) from exc
    except (HoldingsMacroServiceError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc
