import os
from datetime import UTC, datetime
from pathlib import Path as FilePath
from typing import Annotated, Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.orm import Session
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .account_imports import (
    ImportCommitResponse,
    ImportFormatError,
    ImportNotFoundError,
    ImportPreviewRequest,
    ImportPreviewResponse,
    commit_account_import,
    list_account_imports,
    preview_account_import,
)
from .accounts import (
    AccountCreateRequest,
    AccountDTO,
    AccountEligibilityCheckRequest,
    AccountEligibilityCheckResponse,
    AccountGroupCreateRequest,
    AccountGroupDTO,
    AccountNotFoundError,
    AccountValidationError,
    AggregateAccountsRequest,
    AggregateAccountsResponse,
    HouseholdOwnerCreateRequest,
    HouseholdOwnerDTO,
    OnboardingDraftCreateRequest,
    OnboardingDraftDTO,
    OnboardingDraftUpdateRequest,
    PositionDTO,
    PositionUpsertRequest,
    TaxTypePackResponse,
    TransactionDTO,
    aggregate_accounts,
    check_account_order_eligibility,
    complete_onboarding_draft,
    create_account,
    create_account_group,
    create_household_owner,
    create_onboarding_draft,
    get_account,
    get_account_providers,
    list_account_groups,
    list_accounts,
    list_household_owners,
    list_onboarding_drafts,
    list_transactions,
    load_tax_type_pack,
    update_onboarding_draft,
    upsert_position,
)
from .accounts import list_positions as list_account_positions
from .allocation_templates import (
    AllocationTemplateRecordResponse,
    AllocationTreeCloneRequest,
    AllocationTreeCompileRequest,
    CompiledAllocationTreeResponse,
    clone_allocation_template_payload,
    compile_allocation_tree_payload,
    get_allocation_template,
    list_allocation_templates,
    store_allocation_template,
)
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
from .config_catalog import (
    ConfigSchemaDescriptor,
    ConfigSchemaListResponse,
    ConfigTemplateListResponse,
    get_config_schema,
    list_config_schemas,
    list_config_templates,
)
from .db import (
    OwnerAccountRecord,
    PriceConflict,
    PriceQuarantineRecord,
    engine,
    lookup,
)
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
from .deposit_investments import (
    DepositInvestmentBatchCancelDTO,
    DepositInvestmentBatchDTO,
    DepositInvestmentError,
    DepositInvestmentNotFoundError,
    DepositInvestmentPolicyDTO,
    DepositInvestmentPolicyInputDTO,
    cancel_batch,
)
from .deposit_investments import get_policy as get_deposit_investment_policy
from .deposit_investments import list_batches as list_deposit_investment_batches
from .deposit_investments import upsert_policy as upsert_deposit_investment_policy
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
from .intent_consolidation import (
    ConsolidationConflictError,
    ConsolidationError,
    ConsolidationNotFoundError,
    ConsolidationRequestDTO,
    ConsolidationResultDTO,
    ConsolidationRunSummaryDTO,
    get_consolidation_run,
    list_consolidation_runs,
    run_intention_consolidation,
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
from .order_graphs import (
    OrderGraphCancelRequestDTO,
    OrderGraphConflictError,
    OrderGraphCreateRequestDTO,
    OrderGraphDstRequestDTO,
    OrderGraphDTO,
    OrderGraphError,
    OrderGraphFillRequestDTO,
    OrderGraphNotFoundError,
    OrderGraphReconcileRequestDTO,
    OrderGraphReplanRequestDTO,
    OrderGraphStepResultDTO,
    OrderGraphSubmitAckRequestDTO,
    OrderGraphSubmitAttemptRequestDTO,
    OrderGraphUnauthorizedError,
    create_order_graph,
    get_order_graph,
    list_order_graphs,
    run_order_graph_dst,
)
from .order_graphs import apply_fill as apply_order_graph_fill
from .order_graphs import confirm_cancel as confirm_order_graph_cancel
from .order_graphs import propose_replan as propose_order_graph_replan
from .order_graphs import reconcile_unknown as reconcile_order_graph_unknown
from .order_graphs import record_submit_ack as record_order_graph_submit_ack
from .order_graphs import record_submit_attempt as record_order_graph_submit_attempt
from .order_graphs import request_cancel as request_order_graph_cancel
from .plan_authorization import (
    AuthorizePlanRequestDTO,
    IssuePlanApprovalRequestDTO,
    PlanApprovalConflictError,
    PlanApprovalDTO,
    PlanApprovalNotFoundError,
    PlanAuthorizationError,
    PlanAuthorizationNotFoundError,
    PlanAuthorizationSummaryDTO,
    PlanAuthorizationVerdictDTO,
    RevokePlanApprovalRequestDTO,
    authorize_plan,
    get_plan_authorization,
    issue_plan_approval,
    list_plan_approvals,
    list_plan_authorizations,
    revoke_plan_approval,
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
from .providers.alpaca import ProviderDescriptor
from .providers.policy import (
    AdapterPinDTO,
    AdapterPinRequest,
    ContractReplayReport,
    ProviderHealthDTO,
    ProviderHealthUpdateRequest,
    ProviderPolicyEvaluateRequest,
    ProviderPolicyEvaluationDTO,
    ProviderPolicyNotFoundError,
    ProviderPolicyValidationError,
    ProviderTemplatePackResponse,
    evaluate_account_provider_policy,
    get_account_provider_health,
    get_adapter_pin,
    list_policy_evaluations,
    load_provider_template_pack,
    replay_contract_fixtures,
    set_adapter_pin,
    update_account_provider_health,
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
from .recovery import (
    BackupCryptoError,
    BackupDestinationError,
    BackupKeyConfigError,
    BackupPolicyDTO,
    BackupPolicyInput,
    BackupRecordDTO,
    DeploymentGateDTO,
    DeploymentGateError,
    EnvBackupKeyProvider,
    HostOwnershipError,
    HostOwnershipLeaseDTO,
    RecoveryAuditEventDTO,
    RecoveryEnvironment,
    RecoveryGateDTO,
    RecoveryGateError,
    RestoreDrillDTO,
    StartupValidationDTO,
    acquire_host_ownership,
    approve_deployment_gate,
    complete_post_restore_reconciliation,
    create_deployment_gate,
    create_encrypted_backup,
    get_backup_policy,
    get_recovery_gate,
    handover_host_ownership,
    list_backups,
    list_deployment_gates,
    list_recovery_audit_events,
    list_restore_drills,
    mark_deployment_drained,
    run_isolated_restore_drill,
    upsert_backup_policy,
    validate_startup_state,
    verify_backup_manifest,
)
from .security import (
    SESSION_COOKIE_NAME,
    AuthenticationError,
    AuthSessionDTO,
    BootstrapConflictError,
    BootstrapOwnerResultDTO,
    CredentialIsolationError,
    LockdownError,
    LockdownStatusDTO,
    MachineIdentityDTO,
    OwnerAccountStatusDTO,
    SecretStatusError,
    SecurityAuditEventDTO,
    SecurityEnvironment,
    SecurityStatusDTO,
    StepUpRequiredError,
    VaultSecretMetadataDTO,
    append_security_audit_event,
    authenticate_machine_token,
    authenticate_session_token,
    authorize_secret_access,
    bootstrap_owner,
    build_security_status,
    clear_lockdown,
    create_machine_identity,
    create_session,
    get_auth_mode,
    is_lockdown_active,
    is_loopback_host,
    is_owner_bootstrapped,
    is_step_up_valid,
    list_active_sessions,
    list_machine_identities,
    list_secret_metadata,
    list_security_audit_events,
    reauthenticate_session,
    recover_owner_access,
    revoke_machine_identity,
    revoke_secret,
    revoke_session,
    rotate_secret,
    trigger_lockdown,
    verify_owner_password,
)
from .security import (
    EnvMasterKeyProvider as _EnvMasterKeyProvider,
)
from .simulator import (
    SimAccountCreateDTO,
    SimAccountDTO,
    SimCancelDTO,
    SimCancelInputDTO,
    SimDstReportDTO,
    SimDstRunRequestDTO,
    SimEventDTO,
    SimFillDTO,
    SimFillInputDTO,
    SimOrderDTO,
    SimOrderSubmitDTO,
    SimReconcileInputDTO,
    SimReconcileResultDTO,
    SimulatorConflictError,
    SimulatorError,
    SimulatorNotFoundError,
    apply_sim_fill,
    cancel_sim_order_remainder,
    ensure_sim_account,
    get_sim_account,
    list_provider_templates,
    list_sim_events,
    list_sim_orders,
    reconcile_sim_after_interruption,
    run_sim_dst_scenario,
    submit_sim_order,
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


_PUBLIC_PATHS: frozenset[str] = frozenset(
    {
        "/api/v1/status",
        "/api/v1/health/capabilities",
        "/api/v1/security/status",
        "/api/v1/security/bootstrap",
        "/api/v1/security/login",
        "/api/v1/security/recover",
        "/openapi.json",
        "/docs",
        "/redoc",
    }
)

_LOCKDOWN_EXEMPT_PREFIXES: tuple[str, ...] = (
    "/api/v1/security/lockdown",
    "/api/v1/security/login",
    "/api/v1/security/logout",
    "/api/v1/security/reauth",
    "/api/v1/security/recover",
    "/api/v1/security/bootstrap",
)


def _extract_auth_credentials(request: Request) -> tuple[str | None, str | None]:
    session_token = request.cookies.get(SESSION_COOKIE_NAME)
    auth_header = request.headers.get("authorization", "")
    machine_token: str | None = None
    if auth_header.lower().startswith("bearer "):
        candidate = auth_header[7:].strip()
        if candidate.startswith("mfm_"):
            machine_token = candidate
        elif not session_token:
            session_token = candidate
    return session_token, machine_token


def _resolve_authenticated_session(
    request: Request,
    session: Session,
) -> tuple[AuthSessionDTO | None, MachineIdentityDTO | None]:
    session_token, machine_token = _extract_auth_credentials(request)
    if session_token:
        auth_sess = authenticate_session_token(session, session_token)
        if auth_sess is not None:
            return auth_sess, None
    if machine_token:
        ident = authenticate_machine_token(session, machine_token)
        if ident is not None:
            return None, ident
    return None, None


validate_profile(os.getenv("MAXFOLIO_PROFILE", "local"))
_allowed_hosts_env = os.getenv("MAXFOLIO_ALLOWED_HOSTS", "")
_allowed_hosts = (
    [h.strip() for h in _allowed_hosts_env.split(",") if h.strip()]
    if _allowed_hosts_env.strip()
    else ["localhost", "127.0.0.1", "testserver"]
)
app: FastAPI = FastAPI(title="Maxfolio", version="0.1.0")
app.add_middleware(TrustedHostMiddleware, allowed_hosts=_allowed_hosts)


@app.middleware("http")
async def security_boundary_middleware(
    request: Request, call_next: RequestResponseEndpoint
) -> Response:
    path = request.url.path
    host = request.headers.get("host", "")
    remote_request = not is_loopback_host(host)
    is_api = path.startswith("/api/")

    if is_api and path not in _PUBLIC_PATHS:
        require_auth = remote_request or get_auth_mode() == "required"
        auth_sess: AuthSessionDTO | None = None
        auth_ident: MachineIdentityDTO | None = None
        try:
            with Session(engine()) as db_session:
                bootstrapped = is_owner_bootstrapped(db_session)
                if bootstrapped or require_auth:
                    auth_sess, auth_ident = _resolve_authenticated_session(
                        request, db_session
                    )
                if (require_auth or bootstrapped) and (
                    auth_sess is None and auth_ident is None
                ):
                    append_security_audit_event(
                        db_session,
                        event_type="auth_denied",
                        actor_kind="anonymous",
                        actor_id="remote" if remote_request else "local",
                        environment="system",
                        outcome="denied",
                        reason_code="missing_or_invalid_auth",
                    )
                    resp = JSONResponse(
                        status_code=401,
                        content={"detail": "Authentication required"},
                    )
                    resp.headers["Cache-Control"] = "no-store"
                    return resp

                if (
                    request.method in ("POST", "PUT", "PATCH", "DELETE")
                    and not path.startswith(_LOCKDOWN_EXEMPT_PREFIXES)
                    and is_lockdown_active(db_session)
                ):
                    append_security_audit_event(
                        db_session,
                        event_type="lockdown_blocked_mutation",
                        actor_kind=(
                            "owner"
                            if auth_sess
                            else ("machine" if auth_ident else "anonymous")
                        ),
                        actor_id=(
                            auth_sess.session_id
                            if auth_sess
                            else (auth_ident.identity_id if auth_ident else "local")
                        ),
                        environment="system",
                        outcome="denied",
                        reason_code="persistent_lockdown_active",
                    )
                    resp = JSONResponse(
                        status_code=423,
                        content={"detail": "System is in persistent lockdown"},
                    )
                    resp.headers["Cache-Control"] = "no-store"
                    return resp
        except KeyError:
            if require_auth:
                resp = JSONResponse(
                    status_code=401,
                    content={"detail": "Authentication required"},
                )
                resp.headers["Cache-Control"] = "no-store"
                return resp
        except SQLAlchemyError:
            resp = JSONResponse(
                status_code=401 if require_auth else 503,
                content={
                    "detail": (
                        "Authentication required"
                        if require_auth
                        else "Persistence unavailable"
                    )
                },
            )
            resp.headers["Cache-Control"] = "no-store"
            return resp

    response: Response = await call_next(request)
    if is_api:
        response.headers["Cache-Control"] = "no-store"
    return response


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
    """Evaluate the 7-dimension capability gate and persist an audit record fail-closed.

    Intentionally couples endpoint availability to audit persistence so compliance
    verdicts are never returned without an auditable database record.
    """
    try:
        verdict = check_capabilities_payload(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    from .compliance import record_capability_gate_evaluation
    from .db import engine as db_engine

    with Session(db_engine()) as session:
        evaluation_id = record_capability_gate_evaluation(
            session,
            verdict=verdict.model_dump(),
            evaluated_at=datetime.now(UTC),
            decision_id=req.decision_id,
        )
    return verdict.model_copy(update={"evaluation_id": evaluation_id})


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


@app.get(
    "/api/v1/config-schemas",
    operation_id="listConfigSchemas",
)
def fetch_config_schemas() -> ConfigSchemaListResponse:
    return list_config_schemas()


@app.get(
    "/api/v1/config-schemas/{schema_id}",
    operation_id="getConfigSchema",
    responses={404: {"description": "Config schema not found"}},
)
def fetch_config_schema(
    schema_id: Annotated[str, Path(min_length=1)],
) -> ConfigSchemaDescriptor:
    found = get_config_schema(schema_id)
    if found is None:
        raise HTTPException(404, "Unknown config schema")
    return found


@app.get(
    "/api/v1/config-templates",
    operation_id="listConfigTemplates",
)
def fetch_config_templates(
    schema_id: Annotated[str | None, Query(min_length=1)] = None,
) -> ConfigTemplateListResponse:
    return list_config_templates(schema_id=schema_id)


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
    "/api/v1/allocation-templates/compile",
    operation_id="compileAllocationTemplate",
    responses={
        409: {"description": "Template version already exists"},
        422: {"description": "Validation or precision failure"},
        503: {"description": "Persistence unavailable"},
    },
)
def compile_allocation_template_route(
    req: AllocationTreeCompileRequest,
) -> CompiledAllocationTreeResponse:
    try:
        compiled = compile_allocation_tree_payload(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    if req.persist:
        try:
            with Session(engine()) as session:
                store_allocation_template(
                    session,
                    raw_source=req.raw,
                    fmt=req.format,
                    name=compiled.template_id,
                    provenance_source="api-compile",
                    compiled=compiled,
                )
        except IntegrityError as exc:
            raise HTTPException(409, "Template version already exists") from exc
        except SQLAlchemyError as exc:
            raise HTTPException(503, "Persistence unavailable") from exc
    return compiled


@app.post(
    "/api/v1/allocation-templates/clone",
    operation_id="cloneAllocationTemplate",
    responses={
        409: {"description": "Template version already exists"},
        422: {"description": "Validation or clone lineage failure"},
        503: {"description": "Persistence unavailable"},
    },
)
def clone_allocation_template_route(
    req: AllocationTreeCloneRequest,
) -> AllocationTemplateRecordResponse:
    try:
        if req.persist or req.source_raw is None:
            with Session(engine()) as session:
                return clone_allocation_template_payload(session, req)
        return clone_allocation_template_payload(None, req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(409, "Template version already exists") from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/allocation-templates",
    operation_id="listAllocationTemplates",
    responses={503: {"description": "Persistence unavailable"}},
)
def list_allocation_templates_route() -> list[AllocationTemplateRecordResponse]:
    try:
        with Session(engine()) as session:
            return list_allocation_templates(session)
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/allocation-templates/{template_id}/{version}",
    operation_id="getAllocationTemplate",
    responses={
        404: {"description": "Template version not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_allocation_template_route(
    template_id: Annotated[str, Path(min_length=1, max_length=128)],
    version: Annotated[str, Path(min_length=1, max_length=64)],
) -> AllocationTemplateRecordResponse:
    try:
        with Session(engine()) as session:
            record = get_allocation_template(session, template_id, version)
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Persistence unavailable") from exc
    if record is None:
        raise HTTPException(404, "Allocation template version not found")
    return record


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
    validated = validated.model_copy(
        update={
            "capability_manifest_version": req.capability_manifest_version,
            "compliance_policy_version": req.compliance_policy_version,
            "compliance_policy_hash": req.compliance_policy_hash,
            "gate_refusal_codes": req.gate_refusal_codes,
        }
    )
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
    "/api/v1/deposit-investments/policy",
    operation_id="getDepositInvestmentPolicy",
    response_model=list[DepositInvestmentPolicyDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def fetch_deposit_investment_policy(
    account_id: str | None = Query(default=None, min_length=1, max_length=128),
    limit: Annotated[int, Query(ge=1, le=500)] = 100,
) -> list[DepositInvestmentPolicyDTO]:
    try:
        with Session(engine()) as session:
            return get_deposit_investment_policy(session, account_id, limit=limit)
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.put(
    "/api/v1/deposit-investments/policy",
    operation_id="putDepositInvestmentPolicy",
    response_model=DepositInvestmentPolicyDTO,
    responses={
        422: {"description": "Invalid policy or referenced template"},
        503: {"description": "Persistence or calendar resolver unavailable"},
    },
)
def put_deposit_investment_policy(
    req: DepositInvestmentPolicyInputDTO,
) -> DepositInvestmentPolicyDTO:
    try:
        with Session(engine()) as session, session.begin():
            # The HTTP boundary records update time and injects it into the service.
            return upsert_deposit_investment_policy(session, req, at=datetime.now(UTC))
    except DepositInvestmentError as exc:
        raise HTTPException(422, str(exc)) from exc
    except CalendarError as exc:
        raise HTTPException(
            503, "Persistence or calendar resolver unavailable"
        ) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(
            503, "Persistence or calendar resolver unavailable"
        ) from exc


@app.get(
    "/api/v1/deposit-investments/batches",
    operation_id="listDepositInvestmentBatches",
    response_model=list[DepositInvestmentBatchDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def fetch_deposit_investment_batches(
    account_id: str | None = Query(default=None, min_length=1, max_length=128),
    limit: int = Query(default=100, ge=1, le=500),
) -> list[DepositInvestmentBatchDTO]:
    try:
        with Session(engine()) as session:
            return list_deposit_investment_batches(
                session, account_id=account_id, limit=limit
            )
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/deposit-investments/batches/{batch_id}/cancel",
    operation_id="cancelDepositInvestmentBatch",
    response_model=DepositInvestmentBatchCancelDTO,
    responses={
        404: {"description": "Batch not found"},
        409: {"description": "Cancellation cutoff passed or batch already processed"},
        503: {"description": "Persistence unavailable"},
    },
)
def cancel_deposit_investment_batch(
    batch_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> DepositInvestmentBatchCancelDTO:
    try:
        with Session(engine()) as session, session.begin():
            return cancel_batch(session, batch_id, cancelled_at=datetime.now(UTC))
    except DepositInvestmentNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except DepositInvestmentError as exc:
        raise HTTPException(409, str(exc)) from exc
    except SQLAlchemyError as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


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


# ---------------------------------------------------------------------------
# M23a: Owner Access, Sessions, Machine Identities, Vault, Lockdown & Audit
# ---------------------------------------------------------------------------


class BootstrapOwnerRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    password: str = Field(min_length=12, max_length=256)
    require_auth: bool = True


class LoginOwnerRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    password: str = Field(min_length=1, max_length=256)
    client_label: str = Field(default="web-ui", max_length=128)


class LoginOwnerResponseDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    session: AuthSessionDTO


class ReauthOwnerRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    password: str = Field(min_length=1, max_length=256)


class RecoverOwnerRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    recovery_code: str = Field(min_length=1, max_length=64)
    new_password: str = Field(min_length=12, max_length=256)


class CreateMachineIdentityRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    name: str = Field(min_length=1, max_length=128)
    environment: SecurityEnvironment
    scopes: list[str] = Field(min_length=1, max_length=32)


class CreateMachineIdentityResponseDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    token: str
    identity: MachineIdentityDTO


class RotateSecretRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    new_plaintext: str = Field(min_length=1, max_length=4096)


class TriggerLockdownRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    reason: str = Field(min_length=1, max_length=256)


class ClearLockdownRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    confirmation_phrase: str = Field(min_length=1, max_length=64)
    reason: str = Field(min_length=1, max_length=256)


class CredentialAccessCheckRequestDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    caller_environment: SecurityEnvironment
    caller_role: str = Field(min_length=1, max_length=64)
    secret_environment: SecurityEnvironment
    secret_purpose: str = Field(min_length=1, max_length=64)


class CredentialAccessCheckResponseDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    allowed: bool
    reason: str


def _cookie_secure() -> bool:
    return os.getenv("MAXFOLIO_COOKIE_SECURE", "0") == "1"


def _require_owner_only(request: Request, session: Session) -> None:
    """Reject machine identities on owner-only security management routes."""
    auth_sess, auth_ident = _resolve_authenticated_session(request, session)
    if auth_ident is not None and auth_sess is None:
        raise HTTPException(403, "Owner session required")


def _require_step_up_if_bootstrapped(
    request: Request,
    session: Session,
) -> tuple[str, str, bool]:
    """Return (actor_kind, actor_id, step_up_valid)."""
    auth_sess, auth_ident = _resolve_authenticated_session(request, session)
    if auth_sess is not None:
        account = session.get(OwnerAccountRecord, "owner")
        window = account.reauth_window_seconds if account is not None else 300
        return (
            "owner",
            auth_sess.session_id,
            is_step_up_valid(auth_sess, window_seconds=window),
        )
    if auth_ident is not None:
        return "machine", auth_ident.identity_id, False
    if not is_owner_bootstrapped(session):
        return "owner", "local-unbootstrapped", True
    return "anonymous", "unknown", False


@app.get(
    "/api/v1/security/status",
    operation_id="getSecurityStatus",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_security_status_route() -> SecurityStatusDTO:
    try:
        with Session(engine()) as session:
            return build_security_status(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/bootstrap",
    operation_id="bootstrapOwner",
    responses={
        403: {"description": "Bootstrap is loopback-only"},
        409: {"description": "Owner already bootstrapped"},
        422: {"description": "Invalid password policy"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_bootstrap_owner_route(
    payload: BootstrapOwnerRequestDTO,
    request: Request,
) -> BootstrapOwnerResultDTO:
    if not is_loopback_host(request.headers.get("host", "")):
        raise HTTPException(403, "Initial owner bootstrap is restricted to loopback")
    try:
        with Session(engine()) as session:
            return bootstrap_owner(
                session,
                payload.password,
                require_auth=payload.require_auth,
            )
    except BootstrapConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/login",
    operation_id="loginOwner",
    responses={
        401: {"description": "Invalid credentials or account locked"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_login_owner_route(
    payload: LoginOwnerRequestDTO,
    request: Request,
    response: Response,
) -> LoginOwnerResponseDTO:
    try:
        with Session(engine()) as session:
            if not verify_owner_password(session, payload.password):
                raise HTTPException(401, "Invalid credentials")
            is_remote = not is_loopback_host(request.headers.get("host", ""))
            raw_token, auth_sess = create_session(
                session,
                client_label=payload.client_label,
                is_remote=is_remote,
            )
            response.set_cookie(
                key=SESSION_COOKIE_NAME,
                value=raw_token,
                httponly=True,
                samesite="strict",
                secure=_cookie_secure(),
                path="/",
            )
            return LoginOwnerResponseDTO(session=auth_sess)
    except AuthenticationError as exc:
        raise HTTPException(401, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/logout",
    operation_id="logoutOwner",
    responses={503: {"description": "Persistence unavailable"}},
)
def post_logout_owner_route(
    request: Request,
    response: Response,
) -> dict[str, str]:
    try:
        with Session(engine()) as session:
            auth_sess, _ = _resolve_authenticated_session(request, session)
            if auth_sess is not None:
                revoke_session(session, session_id=auth_sess.session_id)
            response.delete_cookie(key=SESSION_COOKIE_NAME, path="/")
            return {"status": "logged_out"}
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/reauth",
    operation_id="reauthenticateOwner",
    responses={
        401: {"description": "Invalid credentials or missing session"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_reauth_owner_route(
    payload: ReauthOwnerRequestDTO,
    request: Request,
) -> AuthSessionDTO:
    try:
        with Session(engine()) as session:
            auth_sess, _ = _resolve_authenticated_session(request, session)
            if auth_sess is None:
                raise HTTPException(401, "Active owner session required")
            pw = payload.password
            return reauthenticate_session(
                session,
                session_id=auth_sess.session_id,
                password=pw,
            )
    except AuthenticationError as exc:
        raise HTTPException(401, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/recover",
    operation_id="recoverOwnerAccess",
    responses={
        401: {"description": "Invalid or already-used recovery code"},
        422: {"description": "Invalid password policy"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_recover_owner_route(
    payload: RecoverOwnerRequestDTO,
) -> OwnerAccountStatusDTO:
    try:
        with Session(engine()) as session:
            new_pw = payload.new_password
            return recover_owner_access(
                session,
                recovery_code=payload.recovery_code,
                new_password=new_pw,
            )
    except AuthenticationError as exc:
        raise HTTPException(401, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/security/sessions",
    operation_id="listSecuritySessions",
    responses={
        403: {"description": "Owner session required"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_security_sessions_route(request: Request) -> list[AuthSessionDTO]:
    try:
        with Session(engine()) as session:
            _require_owner_only(request, session)
            return list_active_sessions(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/sessions/{session_id}/revoke",
    operation_id="revokeSecuritySession",
    responses={
        403: {"description": "Owner session required"},
        404: {"description": "Session not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_revoke_security_session_route(
    session_id: Annotated[str, Path(min_length=1, max_length=128)],
    request: Request,
) -> AuthSessionDTO:
    try:
        with Session(engine()) as session:
            _require_owner_only(request, session)
            return revoke_session(session, session_id=session_id)
    except AuthenticationError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/security/machine-identities",
    operation_id="listMachineIdentities",
    responses={
        403: {"description": "Owner session required"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_machine_identities_route(request: Request) -> list[MachineIdentityDTO]:
    try:
        with Session(engine()) as session:
            _require_owner_only(request, session)
            return list_machine_identities(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/machine-identities",
    operation_id="createMachineIdentity",
    responses={
        403: {"description": "Credential isolation denied or step-up required"},
        422: {"description": "Invalid scope"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_create_machine_identity_route(
    payload: CreateMachineIdentityRequestDTO,
    request: Request,
) -> CreateMachineIdentityResponseDTO:
    try:
        with Session(engine()) as session:
            _, _, step_up = _require_step_up_if_bootstrapped(request, session)
            if not step_up:
                raise HTTPException(403, "Step-up re-authentication required")
            raw_token, ident = create_machine_identity(
                session,
                name=payload.name,
                environment=payload.environment,
                scopes=payload.scopes,
            )
            return CreateMachineIdentityResponseDTO(token=raw_token, identity=ident)
    except CredentialIsolationError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/machine-identities/{identity_id}/revoke",
    operation_id="revokeMachineIdentity",
    responses={
        403: {"description": "Owner session required"},
        404: {"description": "Machine identity not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_revoke_machine_identity_route(
    identity_id: Annotated[str, Path(min_length=1, max_length=128)],
    request: Request,
) -> MachineIdentityDTO:
    try:
        with Session(engine()) as session:
            _require_owner_only(request, session)
            return revoke_machine_identity(session, identity_id=identity_id)
    except AuthenticationError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/security/secrets",
    operation_id="listVaultSecretsMetadata",
    responses={
        403: {"description": "Owner session required"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_vault_secrets_route(request: Request) -> list[VaultSecretMetadataDTO]:
    try:
        with Session(engine()) as session:
            _require_owner_only(request, session)
            return list_secret_metadata(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/secrets/{secret_id}/rotate",
    operation_id="rotateVaultSecret",
    responses={
        403: {"description": "Step-up required or vault key unavailable"},
        404: {"description": "Secret not found or revoked"},
        422: {"description": "Invalid secret value"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_rotate_vault_secret_route(
    secret_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: RotateSecretRequestDTO,
    request: Request,
) -> VaultSecretMetadataDTO:
    try:
        with Session(engine()) as session:
            _, _, step_up = _require_step_up_if_bootstrapped(request, session)
            if not step_up:
                raise HTTPException(403, "Step-up re-authentication required")
            return rotate_secret(
                session,
                key_provider=_EnvMasterKeyProvider(),
                secret_id=secret_id,
                new_plaintext=payload.new_plaintext,
            )
    except CredentialIsolationError as exc:
        raise HTTPException(403, str(exc)) from exc
    except SecretStatusError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/secrets/{secret_id}/revoke",
    operation_id="revokeVaultSecret",
    responses={
        403: {"description": "Step-up required"},
        404: {"description": "Secret not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_revoke_vault_secret_route(
    secret_id: Annotated[str, Path(min_length=1, max_length=128)],
    request: Request,
) -> VaultSecretMetadataDTO:
    try:
        with Session(engine()) as session:
            _, _, step_up = _require_step_up_if_bootstrapped(request, session)
            if not step_up:
                raise HTTPException(403, "Step-up re-authentication required")
            return revoke_secret(session, secret_id=secret_id)
    except SecretStatusError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/lockdown/trigger",
    operation_id="triggerSecurityLockdown",
    responses={
        403: {"description": "Owner session required"},
        422: {"description": "Invalid reason"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_trigger_lockdown_route(
    payload: TriggerLockdownRequestDTO,
    request: Request,
) -> LockdownStatusDTO:
    try:
        with Session(engine()) as session:
            _require_owner_only(request, session)
            actor_kind, actor_id, _ = _require_step_up_if_bootstrapped(request, session)
            return trigger_lockdown(
                session,
                reason=payload.reason,
                actor_kind=actor_kind,
                actor_id=actor_id,
            )
    except LockdownError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/lockdown/clear",
    operation_id="clearSecurityLockdown",
    responses={
        403: {"description": "Step-up re-authentication required"},
        422: {"description": "Invalid confirmation phrase or reason"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_clear_lockdown_route(
    payload: ClearLockdownRequestDTO,
    request: Request,
) -> LockdownStatusDTO:
    try:
        with Session(engine()) as session:
            actor_kind, actor_id, step_up = _require_step_up_if_bootstrapped(
                request, session
            )
            return clear_lockdown(
                session,
                confirmation_phrase=payload.confirmation_phrase,
                reason=payload.reason,
                actor_kind=actor_kind,
                actor_id=actor_id,
                step_up_valid=step_up,
            )
    except StepUpRequiredError as exc:
        raise HTTPException(403, str(exc)) from exc
    except LockdownError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/security/audit-events",
    operation_id="listSecurityAuditEvents",
    responses={
        403: {"description": "Owner session required"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_security_audit_events_route(
    request: Request,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[SecurityAuditEventDTO]:
    try:
        with Session(engine()) as session:
            _require_owner_only(request, session)
            return list_security_audit_events(session, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/security/check-credential-access",
    operation_id="checkCredentialAccess",
    responses={503: {"description": "Persistence unavailable"}},
)
def post_check_credential_access_route(
    payload: CredentialAccessCheckRequestDTO,
) -> CredentialAccessCheckResponseDTO:
    try:
        authorize_secret_access(
            payload.caller_environment,
            payload.caller_role,
            payload.secret_environment,
            payload.secret_purpose,
        )
        return CredentialAccessCheckResponseDTO(
            allowed=True,
            reason="Authorized under environment and role policy",
        )
    except CredentialIsolationError as exc:
        try:
            with Session(engine()) as session:
                append_security_audit_event(
                    session,
                    event_type="credential_isolation_denied",
                    actor_kind="diagnostic",
                    actor_id=payload.caller_role,
                    environment=payload.caller_environment,
                    outcome="denied",
                    reason_code="policy_check_denied",
                )
        except (KeyError, SQLAlchemyError):
            pass
        return CredentialAccessCheckResponseDTO(allowed=False, reason=str(exc))


# ---------------------------------------------------------------------------
# M23b: Encrypted Backups, Manifests, Restore Drills, Reconciliation & Gates
# ---------------------------------------------------------------------------


class RecoveryStatusDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    gate: RecoveryGateDTO
    policy: BackupPolicyDTO
    latest_backup: BackupRecordDTO | None
    latest_drill: RestoreDrillDTO | None
    startup_validation: StartupValidationDTO


class CreateBackupRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment = "simulated"
    schema_revision: str = "0018"
    wal_lsn: str | None = None
    wal_segment: str | None = None
    source_host: str = "local"
    workflow_states: list[dict[str, object]] = Field(default_factory=list)


class RunRestoreDrillRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    backup_id: str
    target_environment: RecoveryEnvironment = "simulated"
    isolated_target: bool = True


class ReconcileGateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    drill_id: str
    confirmation_phrase: str
    reason: str


class HostOwnershipAcquireRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    owner_host_id: str
    ttl_seconds: int = Field(default=300, ge=30, le=86400)


class HostOwnershipHandoverRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    current_host_id: str
    new_host_id: str
    expected_fencing_token: int = Field(ge=1)
    ttl_seconds: int = Field(default=300, ge=30, le=86400)


class CreateDeploymentGateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    environment: RecoveryEnvironment
    image_version: str
    architectures: list[str]
    schema_revision: str = "0018"
    rollback_version: str | None = None
    rollback_backup_id: str | None = None


class ApproveDeploymentGateRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirmation_phrase: str


def _default_backup_dir() -> FilePath:
    return FilePath(os.environ.get("MAXFOLIO_BACKUP_DIR", ".maxfolio/backups"))


def _recovery_actor_id(request: Request, session: Session) -> str:
    """Resolve authenticated session or machine identity ID for audit attribution."""
    auth_sess, auth_ident = _resolve_authenticated_session(request, session)
    if auth_sess is not None:
        return auth_sess.session_id
    if auth_ident is not None:
        return auth_ident.identity_id
    return "operator"


@app.get(
    "/api/v1/recovery/status",
    operation_id="getRecoveryStatus",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_recovery_status_route(
    environment: Annotated[RecoveryEnvironment, Query()] = "simulated",
) -> RecoveryStatusDTO:
    try:
        with Session(engine()) as session:
            gate = get_recovery_gate(session, environment)
            policy = get_backup_policy(session, environment)
            backups = list_backups(session, environment=environment, limit=1)
            drills = list_restore_drills(session, environment=environment, limit=1)
            startup = validate_startup_state(
                session,
                environment=environment,
                expected_schema_revision="0018",
                backup_key_provider=EnvBackupKeyProvider(),
            )
            return RecoveryStatusDTO(
                environment=environment,
                gate=gate,
                policy=policy,
                latest_backup=backups[0] if backups else None,
                latest_drill=drills[0] if drills else None,
                startup_validation=startup,
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/recovery/policies",
    operation_id="getBackupPolicy",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_backup_policy_route(
    environment: Annotated[RecoveryEnvironment, Query()] = "simulated",
) -> BackupPolicyDTO:
    try:
        with Session(engine()) as session:
            return get_backup_policy(session, environment)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.put(
    "/api/v1/recovery/policies",
    operation_id="upsertBackupPolicy",
    responses={
        422: {"description": "Invalid policy"},
        503: {"description": "Persistence unavailable"},
    },
)
def put_backup_policy_route(
    request: Request, payload: BackupPolicyInput
) -> BackupPolicyDTO:
    try:
        with Session(engine()) as session:
            return upsert_backup_policy(
                session, payload, actor_id=_recovery_actor_id(request, session)
            )
    except (RecoveryGateError, BackupCryptoError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/recovery/backups",
    operation_id="listBackups",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_backups_route(
    environment: Annotated[RecoveryEnvironment | None, Query()] = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[BackupRecordDTO]:
    try:
        with Session(engine()) as session:
            return list_backups(session, environment=environment, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/backups",
    operation_id="createEncryptedBackup",
    responses={
        422: {"description": "Backup configuration or crypto error"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_create_backup_route(
    request: Request, payload: CreateBackupRequestDTO
) -> BackupRecordDTO:
    try:
        with Session(engine()) as session:
            return create_encrypted_backup(
                session,
                environment=payload.environment,
                key_provider=EnvBackupKeyProvider(),
                local_backup_dir=_default_backup_dir(),
                workflow_states=payload.workflow_states,
                schema_revision=payload.schema_revision,
                wal_lsn=payload.wal_lsn,
                wal_segment=payload.wal_segment,
                source_host=payload.source_host,
                actor_id=_recovery_actor_id(request, session),
            )
    except (BackupKeyConfigError, BackupCryptoError, BackupDestinationError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/backups/{backup_id}/verify",
    operation_id="verifyBackupManifest",
    responses={
        404: {"description": "Backup not found"},
        422: {"description": "Manifest or crypto verification failed"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_verify_backup_route(request: Request, backup_id: str) -> BackupRecordDTO:
    try:
        with Session(engine()) as session:
            return verify_backup_manifest(
                session,
                backup_id=backup_id,
                key_provider=EnvBackupKeyProvider(),
                actor_id=_recovery_actor_id(request, session),
            )
    except RecoveryGateError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (BackupKeyConfigError, BackupCryptoError, BackupDestinationError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/recovery/drills",
    operation_id="listRestoreDrills",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_restore_drills_route(
    environment: Annotated[RecoveryEnvironment | None, Query()] = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[RestoreDrillDTO]:
    try:
        with Session(engine()) as session:
            return list_restore_drills(session, environment=environment, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/drills",
    operation_id="runRestoreDrill",
    responses={
        422: {"description": "Restore drill failed closed"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_run_restore_drill_route(
    request: Request, payload: RunRestoreDrillRequestDTO
) -> RestoreDrillDTO:
    try:
        with Session(engine()) as session:
            return run_isolated_restore_drill(
                session,
                backup_id=payload.backup_id,
                target_environment=payload.target_environment,
                isolated_target=payload.isolated_target,
                key_provider=EnvBackupKeyProvider(),
                actor_id=_recovery_actor_id(request, session),
            )
    except (
        RecoveryGateError,
        BackupKeyConfigError,
        BackupCryptoError,
        BackupDestinationError,
        ValueError,
    ) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/reconcile",
    operation_id="reconcileRecoveryGate",
    responses={
        422: {"description": "Reconciliation gate denied"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_reconcile_gate_route(
    request: Request, payload: ReconcileGateRequestDTO
) -> RecoveryGateDTO:
    try:
        with Session(engine()) as session:
            return complete_post_restore_reconciliation(
                session,
                environment=payload.environment,
                drill_id=payload.drill_id,
                confirmation_phrase=payload.confirmation_phrase,
                reason=payload.reason,
                actor_id=_recovery_actor_id(request, session),
            )
    except RecoveryGateError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/host-ownership/acquire",
    operation_id="acquireHostOwnership",
    responses={
        409: {"description": "Environment already owned"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_acquire_host_ownership_route(
    request: Request,
    payload: HostOwnershipAcquireRequestDTO,
) -> HostOwnershipLeaseDTO:
    try:
        with Session(engine()) as session:
            return acquire_host_ownership(
                session,
                environment=payload.environment,
                owner_host_id=payload.owner_host_id,
                ttl_seconds=payload.ttl_seconds,
                actor_id=_recovery_actor_id(request, session),
            )
    except HostOwnershipError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/host-ownership/handover",
    operation_id="handoverHostOwnership",
    responses={
        409: {"description": "Fencing token mismatch or wrong owner"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_handover_host_ownership_route(
    request: Request,
    payload: HostOwnershipHandoverRequestDTO,
) -> HostOwnershipLeaseDTO:
    try:
        with Session(engine()) as session:
            return handover_host_ownership(
                session,
                environment=payload.environment,
                current_host_id=payload.current_host_id,
                new_host_id=payload.new_host_id,
                expected_fencing_token=payload.expected_fencing_token,
                ttl_seconds=payload.ttl_seconds,
                actor_id=_recovery_actor_id(request, session),
            )
    except HostOwnershipError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/recovery/deployment-gates",
    operation_id="listDeploymentGates",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_deployment_gates_route(
    environment: Annotated[RecoveryEnvironment | None, Query()] = None,
    limit: int = Query(default=50, ge=1, le=200),
) -> list[DeploymentGateDTO]:
    try:
        with Session(engine()) as session:
            return list_deployment_gates(session, environment=environment, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/deployment-gates",
    operation_id="createDeploymentGate",
    responses={
        422: {"description": "Deployment gate validation failed"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_create_deployment_gate_route(
    request: Request,
    payload: CreateDeploymentGateRequestDTO,
) -> DeploymentGateDTO:
    try:
        with Session(engine()) as session:
            return create_deployment_gate(
                session,
                environment=payload.environment,
                image_version=payload.image_version,
                architectures=payload.architectures,
                schema_revision=payload.schema_revision,
                rollback_version=payload.rollback_version,
                rollback_backup_id=payload.rollback_backup_id,
                actor_id=_recovery_actor_id(request, session),
            )
    except DeploymentGateError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/deployment-gates/{gate_id}/drain",
    operation_id="markDeploymentDrained",
    responses={
        422: {"description": "Deployment gate not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_drain_deployment_gate_route(
    request: Request, gate_id: str
) -> DeploymentGateDTO:
    try:
        with Session(engine()) as session:
            return mark_deployment_drained(
                session,
                gate_id=gate_id,
                actor_id=_recovery_actor_id(request, session),
                set_recovery_gate_draining=True,
            )
    except DeploymentGateError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/recovery/deployment-gates/{gate_id}/approve",
    operation_id="approveDeploymentGate",
    responses={
        422: {"description": "Approval denied"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_approve_deployment_gate_route(
    request: Request, gate_id: str, payload: ApproveDeploymentGateRequestDTO
) -> DeploymentGateDTO:
    try:
        with Session(engine()) as session:
            return approve_deployment_gate(
                session,
                gate_id=gate_id,
                confirmation_phrase=payload.confirmation_phrase,
                actor_id=_recovery_actor_id(request, session),
            )
    except DeploymentGateError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/recovery/audit-events",
    operation_id="listRecoveryAuditEvents",
    responses={503: {"description": "Persistence unavailable"}},
)
def get_recovery_audit_events_route(
    environment: Annotated[RecoveryEnvironment | None, Query()] = None,
    limit: int = Query(default=100, ge=1, le=500),
) -> list[RecoveryAuditEventDTO]:
    try:
        with Session(engine()) as session:
            return list_recovery_audit_events(
                session, environment=environment, limit=limit
            )
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/simulator/templates",
    operation_id="listSimulatorTemplates",
    response_model=list[dict[str, object]],
    responses={503: {"description": "Simulator unavailable"}},
)
def get_simulator_templates_route() -> list[dict[str, object]]:
    try:
        return list_provider_templates()
    except SimulatorError as exc:
        raise HTTPException(503, str(exc)) from exc


@app.post(
    "/api/v1/simulator/accounts",
    operation_id="initSimulatorAccount",
    response_model=SimAccountDTO,
    responses={
        422: {"description": "Invalid simulator account request"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_simulator_account_route(payload: SimAccountCreateDTO) -> SimAccountDTO:
    try:
        with Session(engine()) as session, session.begin():
            return ensure_sim_account(session, payload)
    except SimulatorError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/simulator/accounts/{account_id}",
    operation_id="getSimulatorAccount",
    response_model=SimAccountDTO,
    responses={
        404: {"description": "Simulated account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_simulator_account_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> SimAccountDTO:
    try:
        with Session(engine()) as session:
            return get_sim_account(session, account_id)
    except SimulatorNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/simulator/orders",
    operation_id="listSimulatorOrders",
    response_model=list[SimOrderDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def get_simulator_orders_route(
    account_id: Annotated[str | None, Query()] = None,
) -> list[SimOrderDTO]:
    try:
        with Session(engine()) as session:
            return list_sim_orders(session, account_id=account_id)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/simulator/orders",
    operation_id="submitSimulatorOrder",
    response_model=SimOrderDTO,
    responses={
        404: {"description": "Simulated account not found"},
        409: {"description": "Conflict or blind retry blocked"},
        422: {"description": "Ineligible or invalid order"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_simulator_order_route(payload: SimOrderSubmitDTO) -> SimOrderDTO:
    try:
        with Session(engine()) as session, session.begin():
            return submit_sim_order(session, payload)
    except SimulatorNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except SimulatorConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except SimulatorError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/simulator/orders/{order_id}/fill",
    operation_id="fillSimulatorOrder",
    response_model=SimFillDTO,
    responses={
        404: {"description": "Simulated order not found"},
        409: {"description": "Conflicting fill or overfill rejected"},
        422: {"description": "Invalid fill payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_simulator_fill_route(
    order_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: SimFillInputDTO,
) -> SimFillDTO:
    try:
        with Session(engine()) as session, session.begin():
            return apply_sim_fill(session, order_id, payload)
    except SimulatorNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except SimulatorConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except SimulatorError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/simulator/orders/{order_id}/cancel",
    operation_id="cancelSimulatorOrder",
    response_model=SimCancelDTO,
    responses={
        404: {"description": "Simulated order not found"},
        409: {"description": "Order cannot be canceled"},
        422: {"description": "Invalid cancel payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_simulator_cancel_route(
    order_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: SimCancelInputDTO,
) -> SimCancelDTO:
    try:
        with Session(engine()) as session, session.begin():
            return cancel_sim_order_remainder(session, order_id, payload)
    except SimulatorNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except SimulatorConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except SimulatorError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/simulator/reconcile",
    operation_id="reconcileSimulatorAccount",
    response_model=SimReconcileResultDTO,
    responses={
        404: {"description": "Simulated account not found"},
        422: {"description": "Invalid reconcile payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def post_simulator_reconcile_route(
    payload: SimReconcileInputDTO,
) -> SimReconcileResultDTO:
    try:
        with Session(engine()) as session, session.begin():
            return reconcile_sim_after_interruption(session, payload)
    except SimulatorNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except SimulatorError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/simulator/events",
    operation_id="listSimulatorEvents",
    response_model=list[SimEventDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def get_simulator_events_route(
    account_id: Annotated[str | None, Query()] = None,
    limit: int = Query(default=50, ge=1, le=500),
) -> list[SimEventDTO]:
    try:
        with Session(engine()) as session:
            return list_sim_events(session, account_id=account_id, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/simulator/dst/run",
    operation_id="runSimulatorDst",
    response_model=SimDstReportDTO,
    responses={
        422: {"description": "Invalid DST configuration"},
    },
)
def post_simulator_dst_run_route(
    payload: SimDstRunRequestDTO,
) -> SimDstReportDTO:
    try:
        return run_sim_dst_scenario(payload)
    except SimulatorError as exc:
        raise HTTPException(422, str(exc)) from exc


# ---------------------------------------------------------------------------
# M08a: Manual and direct accounts, onboarding wizard, imports & read-only guard
# ---------------------------------------------------------------------------


@app.get(
    "/api/v1/accounts/tax-types",
    operation_id="getAccountTaxTypes",
    response_model=TaxTypePackResponse,
)
def get_account_tax_types_route() -> TaxTypePackResponse:
    return load_tax_type_pack()


@app.get(
    "/api/v1/accounts/providers",
    operation_id="listAccountProviders",
    response_model=list[ProviderDescriptor],
)
def list_account_providers_route() -> list[ProviderDescriptor]:
    return get_account_providers()


@app.get(
    "/api/v1/accounts/owners",
    operation_id="listHouseholdOwners",
    response_model=list[HouseholdOwnerDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def list_household_owners_route() -> list[HouseholdOwnerDTO]:
    try:
        with Session(engine()) as session:
            return list_household_owners(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/owners",
    operation_id="createHouseholdOwner",
    response_model=HouseholdOwnerDTO,
    status_code=201,
    responses={
        422: {"description": "Invalid owner request"},
        503: {"description": "Persistence unavailable"},
    },
)
def create_household_owner_route(
    payload: HouseholdOwnerCreateRequest,
) -> HouseholdOwnerDTO:
    try:
        with Session(engine()) as session:
            return create_household_owner(session, payload)
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/groups",
    operation_id="listAccountGroups",
    response_model=list[AccountGroupDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def list_account_groups_route() -> list[AccountGroupDTO]:
    try:
        with Session(engine()) as session:
            return list_account_groups(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/groups",
    operation_id="createAccountGroup",
    response_model=AccountGroupDTO,
    status_code=201,
    responses={
        422: {"description": "Invalid account group request"},
        503: {"description": "Persistence unavailable"},
    },
)
def create_account_group_route(
    payload: AccountGroupCreateRequest,
) -> AccountGroupDTO:
    try:
        with Session(engine()) as session:
            return create_account_group(session, payload)
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/onboarding/drafts",
    operation_id="listOnboardingDrafts",
    response_model=list[OnboardingDraftDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def list_onboarding_drafts_route() -> list[OnboardingDraftDTO]:
    try:
        with Session(engine()) as session:
            return list_onboarding_drafts(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/onboarding/drafts",
    operation_id="createOnboardingDraft",
    response_model=OnboardingDraftDTO,
    status_code=201,
    responses={
        422: {"description": "Invalid onboarding draft request"},
        503: {"description": "Persistence unavailable"},
    },
)
def create_onboarding_draft_route(
    payload: OnboardingDraftCreateRequest,
) -> OnboardingDraftDTO:
    try:
        with Session(engine()) as session:
            return create_onboarding_draft(session, payload)
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.put(
    "/api/v1/accounts/onboarding/drafts/{draft_id}",
    operation_id="updateOnboardingDraft",
    response_model=OnboardingDraftDTO,
    responses={
        404: {"description": "Draft not found"},
        422: {"description": "Schema content hash mismatch or invalid payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def update_onboarding_draft_route(
    draft_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: OnboardingDraftUpdateRequest,
) -> OnboardingDraftDTO:
    try:
        with Session(engine()) as session:
            return update_onboarding_draft(session, draft_id, payload)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/onboarding/drafts/{draft_id}/complete",
    operation_id="completeOnboardingDraft",
    response_model=OnboardingDraftDTO,
    responses={
        404: {"description": "Draft not found"},
        422: {"description": "Draft could not be completed"},
        503: {"description": "Persistence unavailable"},
    },
)
def complete_onboarding_draft_route(
    draft_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> OnboardingDraftDTO:
    try:
        with Session(engine()) as session:
            return complete_onboarding_draft(session, draft_id)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/aggregate",
    operation_id="aggregateAccounts",
    response_model=AggregateAccountsResponse,
    responses={
        422: {"description": "Invalid aggregation request or currency mismatch"},
        503: {"description": "Persistence unavailable"},
    },
)
def aggregate_accounts_route(
    payload: AggregateAccountsRequest,
) -> AggregateAccountsResponse:
    try:
        with Session(engine()) as session:
            return aggregate_accounts(session, payload)
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts",
    operation_id="listAccounts",
    response_model=list[AccountDTO],
    responses={503: {"description": "Persistence unavailable"}},
)
def list_accounts_route() -> list[AccountDTO]:
    try:
        with Session(engine()) as session:
            return list_accounts(session)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts",
    operation_id="createAccount",
    response_model=AccountDTO,
    status_code=201,
    responses={
        404: {"description": "Referenced owner or group not found"},
        422: {"description": "Account configuration violated invariant"},
        503: {"description": "Persistence unavailable"},
    },
)
def create_account_route(payload: AccountCreateRequest) -> AccountDTO:
    try:
        with Session(engine()) as session:
            return create_account(session, payload)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/{account_id}",
    operation_id="getAccount",
    response_model=AccountDTO,
    responses={
        404: {"description": "Account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_account_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> AccountDTO:
    try:
        with Session(engine()) as session:
            return get_account(session, account_id)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/{account_id}/positions",
    operation_id="listAccountPositions",
    response_model=list[PositionDTO],
    responses={
        404: {"description": "Account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def list_account_positions_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> list[PositionDTO]:
    try:
        with Session(engine()) as session:
            return list_account_positions(session, account_id)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/{account_id}/positions",
    operation_id="upsertAccountPosition",
    response_model=PositionDTO,
    responses={
        404: {"description": "Account not found"},
        422: {"description": "Invalid position request"},
        503: {"description": "Persistence unavailable"},
    },
)
def upsert_account_position_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: PositionUpsertRequest,
) -> PositionDTO:
    try:
        with Session(engine()) as session:
            return upsert_position(session, account_id, payload)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (AccountValidationError, ValueError) as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/{account_id}/transactions",
    operation_id="listAccountTransactions",
    response_model=list[TransactionDTO],
    responses={
        404: {"description": "Account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def list_account_transactions_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> list[TransactionDTO]:
    try:
        with Session(engine()) as session:
            return list_transactions(session, account_id)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/{account_id}/imports/preview",
    operation_id="previewAccountImport",
    response_model=ImportPreviewResponse,
    responses={
        404: {"description": "Account not found"},
        422: {"description": "Malformed or oversized import payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def preview_account_import_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: ImportPreviewRequest,
) -> ImportPreviewResponse:
    try:
        with Session(engine()) as session:
            return preview_account_import(session, account_id, payload)
    except ImportNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ImportFormatError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/{account_id}/imports/{import_id}/commit",
    operation_id="commitAccountImport",
    response_model=ImportCommitResponse,
    responses={
        404: {"description": "Account or import batch not found"},
        422: {"description": "Import batch cannot be committed"},
        503: {"description": "Persistence unavailable"},
    },
)
def commit_account_import_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
    import_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> ImportCommitResponse:
    try:
        with Session(engine()) as session:
            return commit_account_import(session, account_id, import_id)
    except ImportNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ImportFormatError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/{account_id}/imports",
    operation_id="listAccountImports",
    response_model=list[ImportPreviewResponse],
    responses={
        404: {"description": "Account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def list_account_imports_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> list[ImportPreviewResponse]:
    try:
        with Session(engine()) as session:
            return list_account_imports(session, account_id)
    except ImportNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/{account_id}/eligibility-check",
    operation_id="checkAccountOrderEligibility",
    response_model=AccountEligibilityCheckResponse,
    responses={
        404: {"description": "Account not found"},
        422: {"description": "Invalid eligibility check request"},
        503: {"description": "Persistence unavailable"},
    },
)
def check_account_order_eligibility_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: AccountEligibilityCheckRequest,
) -> AccountEligibilityCheckResponse:
    try:
        with Session(engine()) as session:
            return check_account_order_eligibility(session, account_id, payload)
    except AccountNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except AccountValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


# ---------------------------------------------------------------------------
# M08b: Provider policies, adapter pinning, health/outage & contract replay
# ---------------------------------------------------------------------------


@app.get(
    "/api/v1/accounts/provider-templates",
    operation_id="listProviderTemplatePack",
    response_model=ProviderTemplatePackResponse,
    responses={500: {"description": "Failed to load provider template pack"}},
)
def list_provider_template_pack_route() -> ProviderTemplatePackResponse:
    try:
        return load_provider_template_pack()
    except (OSError, ProviderPolicyValidationError) as exc:
        raise HTTPException(500, "Failed to load provider template pack") from exc


@app.post(
    "/api/v1/accounts/providers/contract-replay",
    operation_id="runProviderContractReplay",
    response_model=ContractReplayReport,
    responses={
        422: {"description": "Contract fixture replay failed validation"},
    },
)
def run_provider_contract_replay_route() -> ContractReplayReport:
    try:
        return replay_contract_fixtures()
    except (ProviderPolicyNotFoundError, ProviderPolicyValidationError) as exc:
        raise HTTPException(422, str(exc)) from exc


@app.get(
    "/api/v1/accounts/{account_id}/provider-policy/pin",
    operation_id="getProviderAdapterPin",
    response_model=AdapterPinDTO | None,
    responses={
        404: {"description": "Account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_provider_adapter_pin_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> AdapterPinDTO | None:
    try:
        with Session(engine()) as session:
            return get_adapter_pin(session, account_id)
    except ProviderPolicyNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.put(
    "/api/v1/accounts/{account_id}/provider-policy/pin",
    operation_id="setProviderAdapterPin",
    response_model=AdapterPinDTO,
    responses={
        404: {"description": "Account or provider template not found"},
        422: {"description": "Contract fixture replay gate failed"},
        503: {"description": "Persistence unavailable"},
    },
)
def set_provider_adapter_pin_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: AdapterPinRequest,
) -> AdapterPinDTO:
    try:
        with Session(engine()) as session:
            return set_adapter_pin(session, account_id, payload)
    except ProviderPolicyNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ProviderPolicyValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/{account_id}/provider-policy/health",
    operation_id="getProviderAccountHealth",
    response_model=ProviderHealthDTO,
    responses={
        404: {"description": "Account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_provider_account_health_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> ProviderHealthDTO:
    try:
        with Session(engine()) as session:
            return get_account_provider_health(session, account_id)
    except ProviderPolicyNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.put(
    "/api/v1/accounts/{account_id}/provider-policy/health",
    operation_id="updateProviderAccountHealth",
    response_model=ProviderHealthDTO,
    responses={
        404: {"description": "Account not found"},
        422: {"description": "Invalid health update payload"},
        503: {"description": "Persistence unavailable"},
    },
)
def update_provider_account_health_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: ProviderHealthUpdateRequest,
) -> ProviderHealthDTO:
    try:
        with Session(engine()) as session:
            return update_account_provider_health(session, account_id, payload)
    except ProviderPolicyNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ProviderPolicyValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/accounts/{account_id}/provider-policy/evaluate",
    operation_id="evaluateProviderPolicy",
    response_model=ProviderPolicyEvaluationDTO,
    responses={
        404: {"description": "Account not found"},
        422: {"description": "Invalid policy evaluation request"},
        503: {"description": "Persistence unavailable"},
    },
)
def evaluate_provider_policy_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
    payload: ProviderPolicyEvaluateRequest,
) -> ProviderPolicyEvaluationDTO:
    try:
        with Session(engine()) as session:
            return evaluate_account_provider_policy(session, account_id, payload)
    except ProviderPolicyNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ProviderPolicyValidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/accounts/{account_id}/provider-policy/evaluations",
    operation_id="listProviderPolicyEvaluations",
    response_model=list[ProviderPolicyEvaluationDTO],
    responses={
        404: {"description": "Account not found"},
        503: {"description": "Persistence unavailable"},
    },
)
def list_provider_policy_evaluations_route(
    account_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> list[ProviderPolicyEvaluationDTO]:
    try:
        with Session(engine()) as session:
            return list_policy_evaluations(session, account_id)
    except ProviderPolicyNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/intentions/consolidate",
    operation_id="consolidateIntentions",
    response_model=ConsolidationResultDTO,
    responses={
        409: {
            "description": "Consolidation ID conflict with different input/plan hash"
        },
        422: {"description": "Invalid consolidation request"},
        503: {"description": "Persistence unavailable"},
    },
)
def consolidate_intentions_route(
    payload: ConsolidationRequestDTO,
) -> ConsolidationResultDTO:
    try:
        if payload.persist:
            with Session(engine()) as session:
                return run_intention_consolidation(payload, session=session)
        return run_intention_consolidation(payload, session=None)
    except ConsolidationConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except ConsolidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/intentions/consolidations",
    operation_id="listConsolidationRuns",
    response_model=list[ConsolidationRunSummaryDTO],
    responses={
        503: {"description": "Persistence unavailable"},
    },
)
def list_consolidation_runs_route(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[ConsolidationRunSummaryDTO]:
    try:
        with Session(engine()) as session:
            return list_consolidation_runs(session, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/intentions/consolidations/{consolidation_id}",
    operation_id="getConsolidationRun",
    response_model=ConsolidationResultDTO,
    responses={
        404: {"description": "Consolidation run not found"},
        422: {"description": "Persisted consolidation result is invalid"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_consolidation_run_route(
    consolidation_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> ConsolidationResultDTO:
    try:
        with Session(engine()) as session:
            return get_consolidation_run(session, consolidation_id)
    except ConsolidationNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except ConsolidationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/plans/approvals",
    operation_id="issuePlanApproval",
    response_model=PlanApprovalDTO,
    responses={
        409: {"description": "Conflicting immutable approval_id"},
        503: {"description": "Persistence unavailable"},
    },
)
def issue_plan_approval_route(
    req: IssuePlanApprovalRequestDTO,
) -> PlanApprovalDTO:
    try:
        with Session(engine()) as session:
            result = issue_plan_approval(session, req)
            session.commit()
            return result
    except PlanApprovalConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/plans/approvals/{approval_id}/revoke",
    operation_id="revokePlanApproval",
    response_model=PlanApprovalDTO,
    responses={
        404: {"description": "Plan approval not found"},
        409: {"description": "Conflicting revocation_id"},
        422: {"description": "Invalid revocation timestamp"},
        503: {"description": "Persistence unavailable"},
    },
)
def revoke_plan_approval_route(
    approval_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: RevokePlanApprovalRequestDTO,
) -> PlanApprovalDTO:
    try:
        with Session(engine()) as session:
            result = revoke_plan_approval(session, approval_id, req)
            # Commit outer transaction; service layer uses savepoints for idempotent retries.
            session.commit()
            return result
    except PlanApprovalNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PlanApprovalConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except PlanAuthorizationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/plans/approvals",
    operation_id="listPlanApprovals",
    response_model=list[PlanApprovalDTO],
    responses={
        503: {"description": "Persistence unavailable"},
    },
)
def list_plan_approvals_route(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[PlanApprovalDTO]:
    try:
        with Session(engine()) as session:
            return list_plan_approvals(session, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/plans/authorize",
    operation_id="authorizePlan",
    response_model=PlanAuthorizationVerdictDTO,
    responses={
        422: {"description": "Plan authorization input invalid"},
        503: {"description": "Persistence unavailable"},
    },
)
def authorize_plan_route(
    req: AuthorizePlanRequestDTO,
) -> PlanAuthorizationVerdictDTO:
    try:
        with Session(engine()) as session:
            verdict = authorize_plan(session, req)
            session.commit()
            return verdict
    except PlanAuthorizationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.get(
    "/api/v1/plans/authorizations",
    operation_id="listPlanAuthorizations",
    response_model=list[PlanAuthorizationSummaryDTO],
    responses={
        503: {"description": "Persistence unavailable"},
    },
)
def list_plan_authorizations_route(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[PlanAuthorizationSummaryDTO]:
    try:
        with Session(engine()) as session:
            return list_plan_authorizations(session, limit=limit)
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.get(
    "/api/v1/plans/authorizations/{authorization_id}",
    operation_id="getPlanAuthorization",
    response_model=PlanAuthorizationVerdictDTO,
    responses={
        404: {"description": "Plan authorization not found"},
        422: {"description": "Persisted authorization verdict invalid"},
        503: {"description": "Persistence unavailable"},
    },
)
def get_plan_authorization_route(
    authorization_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> PlanAuthorizationVerdictDTO:
    try:
        with Session(engine()) as session:
            return get_plan_authorization(session, authorization_id)
    except PlanAuthorizationNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except PlanAuthorizationError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence unavailable") from exc


@app.post(
    "/api/v1/order-graphs",
    operation_id="createOrderGraph",
    response_model=OrderGraphDTO,
    responses={
        403: {"description": "Plan authorization missing or denied"},
        409: {"description": "Order graph conflict or insufficient reservation"},
        422: {"description": "Invalid order graph request"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def create_order_graph_route(req: OrderGraphCreateRequestDTO) -> OrderGraphDTO:
    try:
        with Session(engine()) as session:
            return create_order_graph(session, req)
    except OrderGraphUnauthorizedError as exc:
        raise HTTPException(403, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.get(
    "/api/v1/order-graphs",
    operation_id="listOrderGraphs",
    response_model=list[OrderGraphDTO],
    responses={
        422: {"description": "Persisted order graph payload invalid"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def list_order_graphs_route(
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[OrderGraphDTO]:
    try:
        with Session(engine()) as session:
            return list_order_graphs(session, limit=limit)
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.get(
    "/api/v1/order-graphs/{graph_id}",
    operation_id="getOrderGraph",
    response_model=OrderGraphDTO,
    responses={
        404: {"description": "Order graph not found"},
        422: {"description": "Persisted order graph payload invalid"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def get_order_graph_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
) -> OrderGraphDTO:
    try:
        with Session(engine()) as session:
            return get_order_graph(session, graph_id)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/{graph_id}/submit-attempt",
    operation_id="recordOrderGraphSubmitAttempt",
    response_model=OrderGraphStepResultDTO,
    responses={
        404: {"description": "Order graph not found"},
        409: {"description": "Blind retry or stale fence blocked"},
        422: {"description": "Invalid submit attempt"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def record_order_graph_submit_attempt_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: OrderGraphSubmitAttemptRequestDTO,
) -> OrderGraphStepResultDTO:
    try:
        with Session(engine()) as session:
            return record_order_graph_submit_attempt(session, graph_id, req)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/{graph_id}/submit-ack",
    operation_id="recordOrderGraphSubmitAck",
    response_model=OrderGraphStepResultDTO,
    responses={
        404: {"description": "Order graph not found"},
        409: {"description": "Stale fence or conflict"},
        422: {"description": "Invalid submit ack"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def record_order_graph_submit_ack_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: OrderGraphSubmitAckRequestDTO,
) -> OrderGraphStepResultDTO:
    try:
        with Session(engine()) as session:
            return record_order_graph_submit_ack(session, graph_id, req)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/{graph_id}/fills",
    operation_id="applyOrderGraphFill",
    response_model=OrderGraphStepResultDTO,
    responses={
        404: {"description": "Order graph not found"},
        409: {"description": "Stale fence or fill conflict"},
        422: {"description": "Invalid fill"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def apply_order_graph_fill_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: OrderGraphFillRequestDTO,
) -> OrderGraphStepResultDTO:
    try:
        with Session(engine()) as session:
            return apply_order_graph_fill(session, graph_id, req)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/{graph_id}/cancel",
    operation_id="requestOrderGraphCancel",
    response_model=OrderGraphStepResultDTO,
    responses={
        404: {"description": "Order graph not found"},
        409: {"description": "Cancel blocked or stale fence"},
        422: {"description": "Invalid cancel request"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def request_order_graph_cancel_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: OrderGraphCancelRequestDTO,
) -> OrderGraphStepResultDTO:
    try:
        with Session(engine()) as session:
            return request_order_graph_cancel(session, graph_id, req)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/{graph_id}/confirm-cancel",
    operation_id="confirmOrderGraphCancel",
    response_model=OrderGraphStepResultDTO,
    responses={
        404: {"description": "Order graph not found"},
        409: {"description": "Cancel confirm blocked or stale fence"},
        422: {"description": "Invalid cancel confirmation"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def confirm_order_graph_cancel_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: OrderGraphCancelRequestDTO,
) -> OrderGraphStepResultDTO:
    try:
        with Session(engine()) as session:
            return confirm_order_graph_cancel(session, graph_id, req)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/{graph_id}/reconcile",
    operation_id="reconcileOrderGraphUnknown",
    response_model=OrderGraphStepResultDTO,
    responses={
        404: {"description": "Order graph not found"},
        409: {"description": "Stale fence or conflict"},
        422: {"description": "Invalid reconcile payload"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def reconcile_order_graph_unknown_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: OrderGraphReconcileRequestDTO,
) -> OrderGraphStepResultDTO:
    try:
        with Session(engine()) as session:
            return reconcile_order_graph_unknown(session, graph_id, req)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/{graph_id}/replan",
    operation_id="proposeOrderGraphReplan",
    response_model=OrderGraphDTO,
    responses={
        404: {"description": "Order graph not found"},
        409: {"description": "Order graph not reconciled or stale fence"},
        422: {"description": "Invalid replan request"},
        503: {"description": "Persistence or native engine unavailable"},
    },
)
def propose_order_graph_replan_route(
    graph_id: Annotated[str, Path(min_length=1, max_length=128)],
    req: OrderGraphReplanRequestDTO,
) -> OrderGraphDTO:
    try:
        with Session(engine()) as session:
            return propose_order_graph_replan(session, graph_id, req)
    except OrderGraphNotFoundError as exc:
        raise HTTPException(404, str(exc)) from exc
    except OrderGraphConflictError as exc:
        raise HTTPException(409, str(exc)) from exc
    except OrderGraphError as exc:
        raise HTTPException(422, str(exc)) from exc
    except (ImportError, KeyError, SQLAlchemyError) as exc:
        raise HTTPException(503, "Persistence or native engine unavailable") from exc


@app.post(
    "/api/v1/order-graphs/dst",
    operation_id="runOrderGraphDst",
    response_model=dict[str, object],
    responses={
        422: {"description": "Invalid DST configuration"},
        503: {"description": "Native engine unavailable"},
    },
)
def run_order_graph_dst_route(req: OrderGraphDstRequestDTO) -> dict[str, object]:
    try:
        return run_order_graph_dst(req)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from exc
    except ImportError as exc:
        raise HTTPException(503, "Native engine unavailable") from exc
