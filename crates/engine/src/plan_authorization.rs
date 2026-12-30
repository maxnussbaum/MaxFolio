//! Deterministic, fail-closed immutable plan authorization gate (`M10a`).
//!
//! Covers:
//! - Persisted global & environment emergency stops (`Q164`, `Q165`)
//! - Immutable approval binding, revocation, expiry, and policy invalidation (`Q162`, `Q163`, `Q169`, `Q172`)
//! - Employer compliance, preclearance, and 7-dimension capability gate reuse (`M28a`, `Q170`, `Q639`)
//! - Centralized portfolio risk engine veto (`Q613`)
//! - Protected assets enforcement
//! - Cash-only mode & spendable-cash funding verification (`Q138`, `Q616`)
//! - Quote freshness / expiry / future-skew gating
//! - Exchange schedule & early-close cutoff gating (`Q151`)
//! - Deterministic anomaly & limit checks (`Q138`, `Q166`, `Q167`)
//! - Canonical manual plan export manifest (`Q171`)
//!
//! Pure and panic-free: zero I/O, zero ambient clocks, zero unsafe code.

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CalendarDayEntry, DayStatus, ExecutionMode, InstrumentId, LedgerAccountId, SessionKind,
    Timestamp, sha256_hex,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::approval::{ApprovalKind, PlanApproval, verify_plan_approval};
use crate::capability_gate::{CapabilityGateRequest, evaluate_capability_gate};
use crate::intent_consolidation::NettedExternalOrder;
use crate::provider_policy::{BalanceBuckets, compute_spendable_cash};
use crate::types::{EngineError, OrderSide};

pub const PLAN_AUTH_SCHEMA_VERSION: &str = "plan_auth_v1";
const BPS_DIVISOR: i64 = 10_000;
const NANOS_PER_SEC: i128 = 1_000_000_000;

/// Fail-closed conflict-resolution precedence (`Q616`). Lower discriminant = higher priority.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AuthorizationPrecedence {
    EmergencyStop = 1,
    ApprovalIntegrity = 2,
    Compliance = 3,
    RiskVeto = 4,
    ProtectedAsset = 5,
    CashOnlyAndFunding = 6,
    MarketDataFreshness = 7,
    ExchangeSchedule = 8,
    LimitsAndAnomalies = 9,
}

/// Structured fail-closed refusal emitted by [`evaluate_plan_authorization`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AuthorizationRefusal {
    pub code: String,
    pub precedence: AuthorizationPrecedence,
    pub requirement_id: String,
    #[serde(default)]
    pub instrument_id: Option<InstrumentId>,
    pub message: String,
}

/// Versioned authorization policy evaluated against every immutable plan (`Q138`, `Q151`, `Q166`, `Q167`, `Q172`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AuthorizationPolicy {
    pub policy_version: String,
    pub cash_only_mode: bool,
    #[serde(default)]
    pub protected_symbols: BTreeSet<String>,
    #[serde(default)]
    pub protected_instrument_ids: BTreeSet<InstrumentId>,
    pub max_price_age_s: i64,
    pub max_future_skew_s: i64,
    pub max_price_jump_bps: u32,
    #[serde(with = "rust_decimal::serde::str")]
    pub max_order_notional: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub max_plan_turnover_notional: Decimal,
    pub max_order_count: usize,
    pub require_open_exchange_session: bool,
    pub allow_early_close_session: bool,
    pub early_close_cutoff_buffer_s: i64,
    pub require_preclearance: bool,
    pub require_explicit_live_approval: bool,
}

/// Normalized symbol representation for deterministic policy hashing and matching.
fn normalize_symbol(symbol: &str) -> String {
    symbol.trim().to_ascii_uppercase()
}

/// Canonical SHA-256 content hash of an [`AuthorizationPolicy`].
pub fn compute_authorization_policy_hash(
    policy: &AuthorizationPolicy,
) -> Result<String, EngineError> {
    if policy.policy_version.trim().is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "policy_version must be non-empty".to_string(),
        });
    }
    if policy.max_price_age_s < 0
        || policy.max_future_skew_s < 0
        || policy.early_close_cutoff_buffer_s < 0
        || policy.max_order_notional < Decimal::ZERO
        || policy.max_plan_turnover_notional < Decimal::ZERO
    {
        return Err(EngineError::InvalidOrder {
            reason: "authorization policy numeric bounds must be non-negative".to_string(),
        });
    }
    let mut normalized = policy.clone();
    normalized.protected_symbols = policy
        .protected_symbols
        .iter()
        .map(|s| normalize_symbol(s))
        .collect();
    let json = serde_json::to_vec(&normalized).map_err(|e| EngineError::SerializationError {
        reason: format!("failed to serialize authorization policy: {e}"),
    })?;
    Ok(format!("sha256:{}", sha256_hex(&json).as_str()))
}

/// Per-instrument market quote freshness observation passed into authorization.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PlanOrderQuoteFreshness {
    pub instrument_id: InstrumentId,
    #[serde(with = "rust_decimal::serde::str")]
    pub quote_price: Decimal,
    #[serde(default)]
    pub quote_as_of: Option<Timestamp>,
}

/// Resolved calendar day entry used for exchange-session / early-close gating (`Q151`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ExchangeSessionInput {
    pub trading_date: String,
    pub day_entry: CalendarDayEntry,
    pub session_kind: SessionKind,
}

/// Complete deterministic input for [`evaluate_plan_authorization`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PlanAuthorizationRequest {
    pub authorization_id: String,
    pub consolidation_id: String,
    pub plan_hash: String,
    pub environment: LedgerEnvironment,
    pub execution_mode: ExecutionMode,
    pub account_id: LedgerAccountId,
    pub evaluated_at: Timestamp,
    #[serde(default)]
    pub orders: Vec<NettedExternalOrder>,
    pub selected_candidate_is_do_nothing: bool,
    #[serde(default)]
    pub approval: Option<PlanApproval>,
    #[serde(default)]
    pub approval_revoked: bool,
    pub policy: AuthorizationPolicy,
    pub global_stop_active: bool,
    pub environment_stop_active: bool,
    pub balance_buckets: BalanceBuckets,
    #[serde(default)]
    pub quote_freshness: Vec<PlanOrderQuoteFreshness>,
    #[serde(default)]
    pub exchange_session: Option<ExchangeSessionInput>,
    #[serde(default)]
    pub capability_gate_request: Option<CapabilityGateRequest>,
    pub preclearance_granted: bool,
    #[serde(default)]
    pub risk_engine_veto: bool,
    #[serde(default)]
    pub risk_engine_veto_reason: Option<String>,
}

/// Canonical manual-plan export manifest emitted only when authorization succeeds (`Q171`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ManualPlanExportManifest {
    pub schema_version: String,
    pub authorization_id: String,
    pub consolidation_id: String,
    pub plan_hash: String,
    pub policy_version: String,
    pub policy_hash: String,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub evaluated_at: Timestamp,
    pub orders: Vec<NettedExternalOrder>,
    pub export_hash: String,
}

/// Deterministic verdict returned by [`evaluate_plan_authorization`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct PlanAuthorizationVerdict {
    pub authorized: bool,
    pub authorization_id: String,
    pub plan_hash: String,
    pub policy_version: String,
    pub policy_hash: String,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub evaluated_at: Timestamp,
    pub refusal_codes: Vec<String>,
    pub refusals: Vec<AuthorizationRefusal>,
    #[serde(default, with = "rust_decimal::serde::str_option")]
    pub spendable_cash: Option<Decimal>,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_buy_notional: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_turnover_notional: Decimal,
    #[serde(default)]
    pub manual_export: Option<ManualPlanExportManifest>,
}

/// Scalar quote freshness check (also verified directly by Kani proofs).
pub const fn is_quote_fresh(
    now_s: i64,
    quote_s: i64,
    max_age_s: i64,
    max_future_skew_s: i64,
) -> bool {
    if max_age_s < 0 || max_future_skew_s < 0 {
        return false;
    }
    if quote_s > now_s {
        match quote_s.checked_sub(now_s) {
            Some(skew) => skew <= max_future_skew_s,
            None => false,
        }
    } else {
        match now_s.checked_sub(quote_s) {
            Some(age) => age <= max_age_s,
            None => false,
        }
    }
}

/// Scalar price jump anomaly check in basis points (also verified directly by Kani proofs).
pub const fn is_price_jump_anomalous(ref_price: i64, quote_price: i64, max_jump_bps: u64) -> bool {
    if ref_price <= 0 || quote_price <= 0 {
        return true;
    }
    let diff = match quote_price.checked_sub(ref_price) {
        Some(d) => d.unsigned_abs(),
        None => return true,
    };
    // Compare diff * 10_000 > ref_price * max_jump_bps using u128 to avoid overflow.
    let lhs = (diff as u128) * 10_000u128;
    let rhs = (ref_price as u128) * (max_jump_bps as u128);
    lhs > rhs
}

/// Scalar exchange-session check (`status_code`: 0 = Open, 1 = EarlyClose, >=2 = Closed).
pub const fn is_session_open_for_auth(
    status_code: u8,
    now_s: i64,
    open_s: i64,
    close_s: i64,
    allow_early_close: bool,
    cutoff_buffer_s: i64,
) -> bool {
    if close_s <= open_s || cutoff_buffer_s < 0 {
        return false;
    }
    if now_s < open_s || now_s >= close_s {
        return false;
    }
    match status_code {
        0 => true,
        1 => {
            if !allow_early_close {
                return false;
            }
            match close_s.checked_sub(cutoff_buffer_s) {
                Some(cutoff) => now_s < cutoff,
                None => false,
            }
        }
        _ => false,
    }
}

/// Pure scalar decision summary mirroring all fail-closed authorization guards (for Kani proofs).
#[allow(clippy::too_many_arguments)]
pub const fn is_plan_authorized_scalar(
    global_stop: bool,
    env_stop: bool,
    approval_valid: bool,
    approval_revoked: bool,
    compliance_ok: bool,
    preclearance_required: bool,
    preclearance_granted: bool,
    risk_veto: bool,
    protected_hit: bool,
    cash_only_violation: bool,
    quote_fresh: bool,
    session_open: bool,
    limit_or_anomaly: bool,
) -> bool {
    !global_stop
        && !env_stop
        && approval_valid
        && !approval_revoked
        && compliance_ok
        && (!preclearance_required || preclearance_granted)
        && !risk_veto
        && !protected_hit
        && !cash_only_violation
        && quote_fresh
        && session_open
        && !limit_or_anomaly
}

fn push_refusal(
    refusals: &mut Vec<AuthorizationRefusal>,
    code: &str,
    precedence: AuthorizationPrecedence,
    requirement_id: &str,
    instrument_id: Option<InstrumentId>,
    message: impl Into<String>,
) {
    refusals.push(AuthorizationRefusal {
        code: code.to_string(),
        precedence,
        requirement_id: requirement_id.to_string(),
        instrument_id,
        message: message.into(),
    });
}

fn build_manual_plan_export(
    req: &PlanAuthorizationRequest,
    policy_hash: &str,
) -> Result<ManualPlanExportManifest, EngineError> {
    #[derive(Serialize)]
    struct ExportHashPayload<'a> {
        schema_version: &'a str,
        authorization_id: &'a str,
        consolidation_id: &'a str,
        plan_hash: &'a str,
        policy_version: &'a str,
        policy_hash: &'a str,
        environment: LedgerEnvironment,
        account_id: &'a LedgerAccountId,
        evaluated_at: Timestamp,
        orders: &'a [NettedExternalOrder],
    }

    let payload = ExportHashPayload {
        schema_version: PLAN_AUTH_SCHEMA_VERSION,
        authorization_id: &req.authorization_id,
        consolidation_id: &req.consolidation_id,
        plan_hash: &req.plan_hash,
        policy_version: &req.policy.policy_version,
        policy_hash,
        environment: req.environment,
        account_id: &req.account_id,
        evaluated_at: req.evaluated_at,
        orders: &req.orders,
    };
    let bytes = serde_json::to_vec(&payload).map_err(|e| EngineError::SerializationError {
        reason: format!("failed to serialize manual export payload: {e}"),
    })?;
    let export_hash = format!("sha256:{}", sha256_hex(&bytes).as_str());
    Ok(ManualPlanExportManifest {
        schema_version: PLAN_AUTH_SCHEMA_VERSION.to_string(),
        authorization_id: req.authorization_id.clone(),
        consolidation_id: req.consolidation_id.clone(),
        plan_hash: req.plan_hash.clone(),
        policy_version: req.policy.policy_version.clone(),
        policy_hash: policy_hash.to_string(),
        environment: req.environment,
        account_id: req.account_id.clone(),
        evaluated_at: req.evaluated_at,
        orders: req.orders.clone(),
        export_hash,
    })
}

fn decimal_price_jump_anomalous(
    ref_price: Decimal,
    quote_price: Decimal,
    max_jump_bps: u32,
) -> bool {
    if ref_price <= Decimal::ZERO || quote_price <= Decimal::ZERO {
        return true;
    }
    let Some(diff) = quote_price.checked_sub(ref_price).map(|d| d.abs()) else {
        return true;
    };
    let Some(lhs) = diff.checked_mul(Decimal::from(BPS_DIVISOR)) else {
        return true;
    };
    let Some(rhs) = ref_price.checked_mul(Decimal::from(max_jump_bps)) else {
        return true;
    };
    lhs > rhs
}

/// Evaluate an immutable plan authorization request fail-closed across all M10a guards.
pub fn evaluate_plan_authorization(
    req: &PlanAuthorizationRequest,
) -> Result<PlanAuthorizationVerdict, EngineError> {
    if req.authorization_id.trim().is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "authorization_id must be non-empty".to_string(),
        });
    }
    if req.consolidation_id.trim().is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "consolidation_id must be non-empty".to_string(),
        });
    }
    if req.plan_hash.trim().is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "plan_hash must be non-empty".to_string(),
        });
    }

    let policy_hash = compute_authorization_policy_hash(&req.policy)?;
    let mut refusals = Vec::new();

    // 1. Emergency stops (global + environment, Q164, Q165)
    if req.global_stop_active {
        push_refusal(
            &mut refusals,
            "global_emergency_stop_active",
            AuthorizationPrecedence::EmergencyStop,
            "Q165",
            None,
            "global emergency stop is active; all plan authorizations fail closed",
        );
    }
    if req.environment_stop_active {
        push_refusal(
            &mut refusals,
            "environment_emergency_stop_active",
            AuthorizationPrecedence::EmergencyStop,
            "Q164",
            None,
            format!(
                "environment emergency stop is active for {:?}",
                req.environment
            ),
        );
    }

    // 2. Approval integrity, binding, revocation & live-mode explicit approval (Q162, Q163, Q169, Q172)
    match &req.approval {
        None => push_refusal(
            &mut refusals,
            "approval_missing",
            AuthorizationPrecedence::ApprovalIntegrity,
            "Q162",
            None,
            "plan authorization requires an immutable approval record",
        ),
        Some(approval) => {
            if let Err(err) = verify_plan_approval(
                approval,
                &req.plan_hash,
                &req.policy.policy_version,
                &policy_hash,
                req.environment,
                &req.account_id,
                req.evaluated_at,
                req.approval_revoked,
            ) {
                push_refusal(
                    &mut refusals,
                    "approval_invalid_or_mismatch",
                    AuthorizationPrecedence::ApprovalIntegrity,
                    "Q162",
                    None,
                    err.to_string(),
                );
            }
            if req.policy.require_explicit_live_approval
                && req.environment == LedgerEnvironment::Live
                && approval.approval_kind != ApprovalKind::LiveExplicit
            {
                push_refusal(
                    &mut refusals,
                    "live_explicit_approval_required",
                    AuthorizationPrecedence::ApprovalIntegrity,
                    "Q169",
                    None,
                    format!(
                        "live environment requires live_explicit approval, got {:?}",
                        approval.approval_kind
                    ),
                );
            }
        }
    }

    // 3. Compliance, preclearance & M28a capability gate (Q170, Q639)
    if req.policy.require_preclearance && !req.preclearance_granted {
        push_refusal(
            &mut refusals,
            "preclearance_required",
            AuthorizationPrecedence::Compliance,
            "Q170",
            None,
            "employer compliance preclearance has not been granted",
        );
    }
    if req.selected_candidate_is_do_nothing && !req.orders.is_empty() {
        push_refusal(
            &mut refusals,
            "do_nothing_contains_orders",
            AuthorizationPrecedence::ApprovalIntegrity,
            "Q71",
            None,
            "plan marked do_nothing must not contain executable orders",
        );
    }
    match &req.capability_gate_request {
        Some(cap_req) => {
            let cap_verdict = evaluate_capability_gate(cap_req);
            if !cap_verdict.allowed {
                push_refusal(
                    &mut refusals,
                    "capability_gate_refused",
                    AuthorizationPrecedence::Compliance,
                    "Q639",
                    None,
                    format!(
                        "capability gate refused plan: {}",
                        cap_verdict.refusal_codes.join(", ")
                    ),
                );
            }
        }
        None if !req.orders.is_empty() => {
            push_refusal(
                &mut refusals,
                "capability_gate_missing",
                AuthorizationPrecedence::Compliance,
                "Q639",
                None,
                "capability_gate_request is required to authorize executable orders",
            );
        }
        None => {}
    }

    // 4. Centralized portfolio risk engine veto (Q613)
    if req.risk_engine_veto {
        push_refusal(
            &mut refusals,
            "risk_engine_veto",
            AuthorizationPrecedence::RiskVeto,
            "Q613",
            None,
            req.risk_engine_veto_reason
                .clone()
                .unwrap_or_else(|| "centralized portfolio risk engine vetoed plan".to_string()),
        );
    }

    // Compute totals & check per-order invariants when orders exist
    let protected_syms: BTreeSet<String> = req
        .policy
        .protected_symbols
        .iter()
        .map(|s| normalize_symbol(s))
        .collect();
    let mut quote_map: BTreeMap<&InstrumentId, &PlanOrderQuoteFreshness> = BTreeMap::new();
    let mut duplicate_quote_ids: BTreeSet<InstrumentId> = BTreeSet::new();
    for q in &req.quote_freshness {
        if quote_map.insert(&q.instrument_id, q).is_some()
            && duplicate_quote_ids.insert(q.instrument_id.clone())
        {
            push_refusal(
                &mut refusals,
                "duplicate_quote_observation",
                AuthorizationPrecedence::MarketDataFreshness,
                "Q167",
                Some(q.instrument_id.clone()),
                format!(
                    "duplicate quote freshness observations for instrument {}",
                    q.instrument_id
                ),
            );
        }
    }

    let mut total_buy_notional = Decimal::ZERO;
    let mut total_turnover_notional = Decimal::ZERO;
    let mut overflow_seen = false;

    if req.orders.len() > req.policy.max_order_count {
        push_refusal(
            &mut refusals,
            "max_order_count_exceeded",
            AuthorizationPrecedence::LimitsAndAnomalies,
            "Q138",
            None,
            format!(
                "order count {} exceeds max_order_count {}",
                req.orders.len(),
                req.policy.max_order_count
            ),
        );
    }

    let now_ns: i128 = req.evaluated_at.as_unix_nanos();
    let max_age_ns: Option<i128> =
        i128::from(req.policy.max_price_age_s).checked_mul(NANOS_PER_SEC);
    let max_skew_ns: Option<i128> =
        i128::from(req.policy.max_future_skew_s).checked_mul(NANOS_PER_SEC);
    let cutoff_buffer_ns: Option<i128> =
        i128::from(req.policy.early_close_cutoff_buffer_s).checked_mul(NANOS_PER_SEC);

    for order in &req.orders {
        let sym_norm = normalize_symbol(&order.symbol);

        // Cross-env or cross-account order smuggling check
        if order.environment != req.environment || order.account_id != req.account_id {
            push_refusal(
                &mut refusals,
                "order_scope_mismatch",
                AuthorizationPrecedence::ApprovalIntegrity,
                "Q162",
                Some(order.instrument_id.clone()),
                format!(
                    "order for {} targets {:?}/{} instead of {:?}/{}",
                    order.symbol,
                    order.environment,
                    order.account_id,
                    req.environment,
                    req.account_id
                ),
            );
        }

        // 5. Protected asset enforcement
        if protected_syms.contains(&sym_norm)
            || req
                .policy
                .protected_instrument_ids
                .contains(&order.instrument_id)
        {
            push_refusal(
                &mut refusals,
                "protected_asset_violation",
                AuthorizationPrecedence::ProtectedAsset,
                "Q616",
                Some(order.instrument_id.clone()),
                format!(
                    "order touches protected asset {} ({})",
                    order.symbol, order.instrument_id
                ),
            );
        }

        // Order notional & turnover accumulation (checked arithmetic)
        let notional_opt = order.quantity.checked_mul(order.reference_price);
        match notional_opt {
            Some(notional)
                if order.quantity > Decimal::ZERO && order.reference_price > Decimal::ZERO =>
            {
                if notional > req.policy.max_order_notional {
                    push_refusal(
                        &mut refusals,
                        "max_order_notional_exceeded",
                        AuthorizationPrecedence::LimitsAndAnomalies,
                        "Q138",
                        Some(order.instrument_id.clone()),
                        format!(
                            "order notional {notional} exceeds max_order_notional {}",
                            req.policy.max_order_notional
                        ),
                    );
                }
                match total_turnover_notional.checked_add(notional) {
                    Some(sum) => total_turnover_notional = sum,
                    None => overflow_seen = true,
                }
                if order.estimated_cost.total_cost < Decimal::ZERO {
                    push_refusal(
                        &mut refusals,
                        "invalid_order_cost",
                        AuthorizationPrecedence::LimitsAndAnomalies,
                        "Q167",
                        Some(order.instrument_id.clone()),
                        format!(
                            "order for {} has negative estimated_cost.total_cost {}",
                            order.symbol, order.estimated_cost.total_cost
                        ),
                    );
                } else if order.side == OrderSide::Buy {
                    let buy_total = notional
                        .checked_add(order.estimated_cost.total_cost)
                        .and_then(|n| total_buy_notional.checked_add(n));
                    match buy_total {
                        Some(sum) => total_buy_notional = sum,
                        None => overflow_seen = true,
                    }
                }
            }
            _ => {
                push_refusal(
                    &mut refusals,
                    "invalid_order_notional",
                    AuthorizationPrecedence::LimitsAndAnomalies,
                    "Q167",
                    Some(order.instrument_id.clone()),
                    format!(
                        "order for {} has invalid quantity/price notional",
                        order.symbol
                    ),
                );
            }
        }

        // 7. Quote freshness (exact nanosecond precision) & price jump anomaly (Q167)
        match quote_map.get(&order.instrument_id) {
            None => push_refusal(
                &mut refusals,
                "price_missing",
                AuthorizationPrecedence::MarketDataFreshness,
                "Q167",
                Some(order.instrument_id.clone()),
                format!("missing quote freshness observation for {}", order.symbol),
            ),
            Some(quote) => {
                match quote.quote_as_of {
                    None => push_refusal(
                        &mut refusals,
                        "price_missing",
                        AuthorizationPrecedence::MarketDataFreshness,
                        "Q167",
                        Some(order.instrument_id.clone()),
                        format!("missing quote timestamp for {}", order.symbol),
                    ),
                    Some(q_ts) => {
                        let q_ns = q_ts.as_unix_nanos();
                        if q_ns > now_ns {
                            let ok = match (q_ns.checked_sub(now_ns), max_skew_ns) {
                                (Some(skew), Some(max_s)) => skew <= max_s,
                                _ => false,
                            };
                            if !ok {
                                push_refusal(
                                    &mut refusals,
                                    "price_future_skew",
                                    AuthorizationPrecedence::MarketDataFreshness,
                                    "Q167",
                                    Some(order.instrument_id.clone()),
                                    format!(
                                        "quote timestamp for {} is in the future beyond {}s skew",
                                        order.symbol, req.policy.max_future_skew_s
                                    ),
                                );
                            }
                        } else {
                            let ok = match (now_ns.checked_sub(q_ns), max_age_ns) {
                                (Some(age), Some(max_a)) => age <= max_a,
                                _ => false,
                            };
                            if !ok {
                                push_refusal(
                                    &mut refusals,
                                    "price_expired",
                                    AuthorizationPrecedence::MarketDataFreshness,
                                    "Q167",
                                    Some(order.instrument_id.clone()),
                                    format!(
                                        "quote timestamp for {} expired (max_price_age_s={})",
                                        order.symbol, req.policy.max_price_age_s
                                    ),
                                );
                            }
                        }
                    }
                }
                if decimal_price_jump_anomalous(
                    order.reference_price,
                    quote.quote_price,
                    req.policy.max_price_jump_bps,
                ) {
                    push_refusal(
                        &mut refusals,
                        "price_jump_anomaly",
                        AuthorizationPrecedence::LimitsAndAnomalies,
                        "Q167",
                        Some(order.instrument_id.clone()),
                        format!(
                            "quote price {} for {} deviates from reference {} beyond {} bps",
                            quote.quote_price,
                            order.symbol,
                            order.reference_price,
                            req.policy.max_price_jump_bps
                        ),
                    );
                }
            }
        }
    }

    if overflow_seen {
        push_refusal(
            &mut refusals,
            "arithmetic_overflow",
            AuthorizationPrecedence::LimitsAndAnomalies,
            "Q167",
            None,
            "checked arithmetic overflow while summing plan notionals",
        );
    }

    if total_turnover_notional > req.policy.max_plan_turnover_notional {
        push_refusal(
            &mut refusals,
            "max_plan_turnover_exceeded",
            AuthorizationPrecedence::LimitsAndAnomalies,
            "Q166",
            None,
            format!(
                "plan turnover {total_turnover_notional} exceeds max_plan_turnover_notional {}",
                req.policy.max_plan_turnover_notional
            ),
        );
    }

    // 6. Cash-only mode & spendable cash funding verification (Q138, Q616)
    let spendable_cash = compute_spendable_cash(&req.balance_buckets);
    if req.policy.cash_only_mode && !req.orders.is_empty() {
        if req.balance_buckets.margin_debt > Decimal::ZERO {
            push_refusal(
                &mut refusals,
                "cash_only_margin_debt_present",
                AuthorizationPrecedence::CashOnlyAndFunding,
                "Q138",
                None,
                "cash-only mode forbids execution while margin_debt is positive",
            );
        }
        match spendable_cash {
            None => push_refusal(
                &mut refusals,
                "cash_only_invalid_balances",
                AuthorizationPrecedence::CashOnlyAndFunding,
                "Q138",
                None,
                "invalid or negative balance buckets for spendable cash check",
            ),
            Some(available) if total_buy_notional > available => push_refusal(
                &mut refusals,
                "cash_only_insufficient_funds",
                AuthorizationPrecedence::CashOnlyAndFunding,
                "Q138",
                None,
                format!(
                    "buy notional + estimated cost ({total_buy_notional}) exceeds spendable cash ({available})"
                ),
            ),
            Some(_) => {}
        }
    }

    // 8. Exchange schedule & early-close cutoff gating (Q151, exact nanosecond precision)
    if req.policy.require_open_exchange_session && !req.orders.is_empty() {
        match &req.exchange_session {
            None => push_refusal(
                &mut refusals,
                "exchange_session_missing",
                AuthorizationPrecedence::ExchangeSchedule,
                "Q151",
                None,
                "exchange session calendar entry is required to authorize executable orders",
            ),
            Some(session) => {
                let status = session.day_entry.status;
                if matches!(
                    status,
                    DayStatus::Holiday | DayStatus::Weekend | DayStatus::ExceptionalClosure
                ) {
                    push_refusal(
                        &mut refusals,
                        "exchange_session_closed",
                        AuthorizationPrecedence::ExchangeSchedule,
                        "Q151",
                        None,
                        format!(
                            "exchange is closed on {} (status {:?})",
                            session.trading_date, status
                        ),
                    );
                } else if let Some(window) = session
                    .day_entry
                    .sessions
                    .iter()
                    .find(|w| w.kind == session.session_kind)
                {
                    let open_ns = window.open_utc.as_unix_nanos();
                    let close_ns = window.close_utc.as_unix_nanos();
                    let in_window = close_ns > open_ns && now_ns >= open_ns && now_ns < close_ns;
                    let session_ok = if !in_window {
                        false
                    } else {
                        match status {
                            DayStatus::Open => true,
                            DayStatus::EarlyClose => {
                                if !req.policy.allow_early_close_session {
                                    false
                                } else {
                                    match cutoff_buffer_ns.and_then(|buf| close_ns.checked_sub(buf))
                                    {
                                        Some(cutoff_ns) => now_ns < cutoff_ns,
                                        None => false,
                                    }
                                }
                            }
                            _ => false,
                        }
                    };
                    if !session_ok {
                        let code = if status == DayStatus::EarlyClose && in_window {
                            "early_close_cutoff_exceeded"
                        } else {
                            "exchange_session_closed"
                        };
                        push_refusal(
                            &mut refusals,
                            code,
                            AuthorizationPrecedence::ExchangeSchedule,
                            "Q151",
                            None,
                            format!(
                                "timestamp outside authorized {:?} session window on {} (status {:?})",
                                session.session_kind, session.trading_date, status
                            ),
                        );
                    }
                } else {
                    push_refusal(
                        &mut refusals,
                        "exchange_session_closed",
                        AuthorizationPrecedence::ExchangeSchedule,
                        "Q151",
                        None,
                        format!(
                            "no {:?} session window found for {}",
                            session.session_kind, session.trading_date
                        ),
                    );
                }
            }
        }
    }

    // Deterministic ordering by precedence then code
    refusals.sort_by(|a, b| (a.precedence, &a.code).cmp(&(b.precedence, &b.code)));
    let refusal_codes: Vec<String> = refusals.iter().map(|r| r.code.clone()).collect();
    let authorized = refusals.is_empty();
    let manual_export = if authorized {
        Some(build_manual_plan_export(req, &policy_hash)?)
    } else {
        None
    };

    Ok(PlanAuthorizationVerdict {
        authorized,
        authorization_id: req.authorization_id.clone(),
        plan_hash: req.plan_hash.clone(),
        policy_version: req.policy.policy_version.clone(),
        policy_hash,
        environment: req.environment,
        account_id: req.account_id.clone(),
        evaluated_at: req.evaluated_at,
        refusal_codes,
        refusals,
        spendable_cash,
        total_buy_notional,
        total_turnover_notional,
        manual_export,
    })
}
