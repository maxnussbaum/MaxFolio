//! Shared provider-agnostic execution & brokerage contract (`Q488`, `M06a`).

pub mod account;
pub mod allocation_compiler;
pub mod approval;
pub mod capability_gate;
pub mod cost_and_slice;
pub mod dag;
pub mod intent_consolidation;
#[cfg(kani)]
pub mod kani_proofs;
pub mod order_graph;
pub mod plan_authorization;
pub mod port;
pub mod provider;
pub mod provider_policy;
pub mod state_machine;
pub mod types;

pub use account::{
    AccountAggregationResult, AccountOrderEligibilityInput, AccountPermission, AccountRecordLite,
    AggregatedSymbolHolding, AggregationCashInput, AggregationPositionInput, ClassifiedImportRow,
    DedupClassification, HistoryCompletenessFlag, ImportCandidateRow, ImportPreviewSummary,
    aggregate_accounts_for_reporting, classify_import_batch, compute_import_row_fingerprint,
    evaluate_account_order_eligibility,
};
pub use allocation_compiler::{
    AllocationCompileError, CompiledAllocationTree, ExposureKind, LookThroughMap, RoleBinding,
    RoleBindingMap, TargetExposure, TreeRoundingPolicy, compile_allocation_tree,
    round_largest_remainder, validate_tree_against_strategy_dsl,
};
pub use approval::{ApprovalKind, PlanApproval, verify_plan_approval};
pub use capability_gate::{
    CapabilityDimension, CapabilityGateRefusal, CapabilityGateRequest, CapabilityGateVerdict,
    ComplianceAttestation, CompliancePolicyInput, evaluate_capability_gate, is_attestation_stale,
    is_etf_wrapper_verified, is_live_authority_mode, is_research_only_mode,
};
pub use cost_and_slice::{
    CostModelConfig, PredictedCost, RealizedCost, SliceChild, SlicePlan, compare_costs,
    estimate_order_cost, plan_slices,
};
pub use dag::OrderDag;
pub use intent_consolidation::{
    AssetRiskProfile, CONSOLIDATION_SCHEMA_VERSION, CandidateEvaluation, CandidateKind,
    ConflictKind, ConflictRecord, ConflictResolution, ConsolidationContext, ConsolidationLimits,
    ConsolidationRequest, ConsolidationResult, CorrelationEntry, InternalTransferLeg, LotMethod,
    MarketQuoteInput, NettedExternalOrder, NettingKey, ParametricRiskStub, PrecedenceLevel,
    RebalanceSolver, RejectionReason, RiskEstimateSummary, RiskMetricModel, SleeveContribution,
    SleeveIntentInput, SleeveRawOrderIntent, SleeveTargetWeight, TaxEstimateSummary, TaxLotInput,
    consolidate_intentions, validate_request,
};
pub use order_graph::{
    GraphEvent, GraphStatus, ORDER_GRAPH_SCHEMA_VERSION, OrderGraphId, OrderGraphNode,
    OrderGraphState, OrderReservation, RemainderReplanProposal, ReservationKind, ReservationState,
    ReservationTotals, apply_graph_fill, confirm_graph_cancel, create_order_graph,
    graph_reservation_summary, is_graph_replan_allowed, is_order_retry_allowed,
    is_reservation_conserved, propose_remainder_replan, ready_to_submit, reconcile_unknown_order,
    record_submit_ack, record_submit_attempt, request_graph_cancel,
};
pub use plan_authorization::{
    AuthorizationPolicy, AuthorizationPrecedence, AuthorizationRefusal, ExchangeSessionInput,
    ManualPlanExportManifest, PLAN_AUTH_SCHEMA_VERSION, PlanAuthorizationRequest,
    PlanAuthorizationVerdict, PlanOrderQuoteFreshness, compute_authorization_policy_hash,
    evaluate_plan_authorization, is_plan_authorized_scalar, is_price_jump_anomalous,
    is_quote_fresh, is_session_open_for_auth,
};
pub use port::BrokerPort;
pub use provider::{
    EligibilityCheckResult, ProviderTemplate, builtin_provider_template,
    builtin_provider_templates, check_order_eligibility,
};
pub use provider_policy::{
    BalanceBuckets, PolicyRefusalReason, ProviderDecisionType, ProviderOperation,
    ProviderPolicyRequest, ProviderPolicyVerdict, RequestPriority, compute_spendable_cash,
    evaluate_provider_policy,
};
pub use state_machine::{apply_fill, confirm_cancel, replan_remainder, request_cancel};
pub use types::{
    CancelOutcome, CancelRequestId, ClientOrderId, EngineError, FillEvent, FillId, OrderId,
    OrderRequest, OrderSide, OrderSnapshot, OrderStatus, OrderType, SubmitAck, TimeInForce,
};
