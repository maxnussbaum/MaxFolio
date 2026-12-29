//! Fail-closed provider policy evaluation covering per-operation permissions,
//! adapter version pinning, outage isolation, decision-type freshness,
//! priority-aware rate limits, separated balance buckets, and FX metadata
//! (`M08b`, `Q108`-`Q110`, `Q115`, `Q121`-`Q123`, `Q130`-`Q133`, `Q135`).

use std::collections::BTreeSet;

use maxfolio_accounting::LedgerEnvironment;
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

/// Explicit provider operation scope (`Q115`, `Q131`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProviderOperation {
    ReadPositions,
    ReadLots,
    ReadBalances,
    SubmitOrder,
    CancelOrder,
    Liquidate,
    BankTransfer,
    Deposit,
    Withdraw,
    MarginBorrow,
}

impl ProviderOperation {
    /// Returns `true` for money-movement operations unconditionally forbidden (`Q131`).
    pub fn is_forbidden_money_movement(self) -> bool {
        matches!(self, Self::BankTransfer | Self::Deposit | Self::Withdraw)
    }

    /// Returns `true` when the operation mutates account/order state.
    pub fn is_mutating(self) -> bool {
        matches!(
            self,
            Self::SubmitOrder
                | Self::CancelOrder
                | Self::Liquidate
                | Self::BankTransfer
                | Self::Deposit
                | Self::Withdraw
                | Self::MarginBorrow
        )
    }
}

/// Decision category used for freshness and outage policies (`Q122`, `Q123`, `Q133`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ProviderDecisionType {
    Rebalance,
    TaxLotSelection,
    Reporting,
    RiskCheck,
}

/// Priority class for priority-aware rate-limit budgets (`Q121`).
#[derive(Clone, Copy, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RequestPriority {
    Critical,
    High,
    Normal,
    Low,
}

/// Separated cash/debt/reserve buckets and native FX metadata (`Q132`, `Q133`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct BalanceBuckets {
    #[serde(with = "rust_decimal::serde::str")]
    pub settled_cash: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub open_order_reserved: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub margin_debt: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub cash_reserve: Decimal,
    pub native_currency: String,
    pub base_currency: String,
    #[serde(with = "rust_decimal::serde::str")]
    pub native_amount: Decimal,
    #[serde(default, with = "rust_decimal::serde::str_option")]
    pub fx_rate_to_base: Option<Decimal>,
    #[serde(default)]
    pub fx_as_of: Option<String>,
}

/// Structured fail-closed refusal reason referencing its design requirement.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct PolicyRefusalReason {
    pub code: String,
    pub message: String,
    pub requirement_id: String,
}

/// Complete input for a deterministic provider policy evaluation.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderPolicyRequest {
    pub provider_id: String,
    pub template_version: String,
    pub pinned_version: Option<String>,
    pub account_read_only: bool,
    pub account_environment: LedgerEnvironment,
    pub requested_environment: LedgerEnvironment,
    pub operation: ProviderOperation,
    pub granted_operations: BTreeSet<ProviderOperation>,
    #[serde(default)]
    pub revoked_operations: BTreeSet<ProviderOperation>,
    pub decision_type: ProviderDecisionType,
    pub lots_age_s: Option<i64>,
    pub max_age_s: i64,
    pub rate_limit_used: u32,
    pub rate_limit_max: u32,
    pub rate_limit_critical_reserve: u32,
    pub priority: RequestPriority,
    pub provider_outage: bool,
    #[serde(default)]
    pub balance_buckets: Option<BalanceBuckets>,
}

/// Output verdict returned by [`evaluate_provider_policy`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderPolicyVerdict {
    pub allowed: bool,
    pub stale_analytics: bool,
    pub provider_id: String,
    pub template_version: String,
    pub pinned_version: Option<String>,
    pub refusal_codes: Vec<String>,
    pub reasons: Vec<PolicyRefusalReason>,
    #[serde(default, with = "rust_decimal::serde::str_option")]
    pub spendable_cash: Option<Decimal>,
    pub manual_fallback_guidance: Option<String>,
}

fn push_refusal(
    reasons: &mut Vec<PolicyRefusalReason>,
    codes: &mut Vec<String>,
    code: &str,
    message: impl Into<String>,
    requirement_id: &str,
) {
    codes.push(code.to_string());
    reasons.push(PolicyRefusalReason {
        code: code.to_string(),
        message: message.into(),
        requirement_id: requirement_id.to_string(),
    });
}

/// Computes `settled_cash - open_order_reserved - cash_reserve` when buckets are valid.
/// Never treats margin debt as spendable cash (`Q132`).
pub fn compute_spendable_cash(buckets: &BalanceBuckets) -> Option<Decimal> {
    if buckets.open_order_reserved < Decimal::ZERO
        || buckets.cash_reserve < Decimal::ZERO
        || buckets.margin_debt < Decimal::ZERO
    {
        return None;
    }
    buckets
        .settled_cash
        .checked_sub(buckets.open_order_reserved)?
        .checked_sub(buckets.cash_reserve)
}

/// Pure fail-closed provider policy evaluator (`M08b`).
pub fn evaluate_provider_policy(req: &ProviderPolicyRequest) -> ProviderPolicyVerdict {
    let mut reasons = Vec::new();
    let mut refusal_codes = Vec::new();
    let mut stale_analytics = false;

    // 1. Unconditional money-movement & implicit-borrowing refusal (Q131).
    if req.operation.is_forbidden_money_movement() {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "bank_transfer_forbidden",
            format!(
                "Operation {:?} is unconditionally forbidden; Maxfolio never initiates bank transfers, deposits, or withdrawals.",
                req.operation
            ),
            "Q131",
        );
    } else if req.operation == ProviderOperation::MarginBorrow {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "implicit_borrowing_forbidden",
            "Margin borrowing is refused fail-closed; no implicit borrowing is permitted.",
            "Q131",
        );
    }

    // 2. Adapter version pin check (Q130).
    match req.pinned_version.as_deref() {
        None => push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "pin_missing",
            format!(
                "No pinned adapter version recorded for provider {}; run contract replay and pin version {} first.",
                req.provider_id, req.template_version
            ),
            "Q130",
        ),
        Some(pinned) if pinned != req.template_version => push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "pin_version_mismatch",
            format!(
                "Pinned adapter version {pinned} does not match template version {} for provider {}.",
                req.template_version, req.provider_id
            ),
            "Q130",
        ),
        Some(_) => {}
    }

    // 3. Account read-only & environment isolation checks (Q115, Q135).
    if req.account_read_only && req.operation.is_mutating() {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "account_read_only",
            format!(
                "Account is read-only and refuses mutating operation {:?}.",
                req.operation
            ),
            "Q115",
        );
    }
    if req.account_environment != req.requested_environment {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "environment_mismatch",
            format!(
                "Account environment {:?} cannot execute request in environment {:?}.",
                req.account_environment, req.requested_environment
            ),
            "Q135",
        );
    }

    // 4. Per-operation grant and revocation checks (Q115).
    if req.revoked_operations.contains(&req.operation) {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "permission_revoked",
            format!(
                "Operation {:?} has been revoked for provider {}.",
                req.operation, req.provider_id
            ),
            "Q115",
        );
    } else if !req.operation.is_forbidden_money_movement()
        && req.operation != ProviderOperation::MarginBorrow
        && !req.granted_operations.contains(&req.operation)
    {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            "operation_not_granted",
            format!(
                "Operation {:?} is not granted by provider template {}.",
                req.operation, req.provider_id
            ),
            "Q115",
        );
    }

    let is_reporting = req.decision_type == ProviderDecisionType::Reporting;

    // 5. Outage isolation (Q122).
    if req.provider_outage {
        stale_analytics = true;
        if !is_reporting || req.operation.is_mutating() {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                "provider_outage",
                format!(
                    "Provider {} is in an active outage; {:?} / {:?} refused while reporting remains readable as stale.",
                    req.provider_id, req.decision_type, req.operation
                ),
                "Q122",
            );
        }
    }

    // 6. Freshness / stale-lot check per decision type (Q123).
    if let Some(age_s) = req.lots_age_s
        && (age_s < 0 || req.max_age_s < 0 || age_s > req.max_age_s)
    {
        stale_analytics = true;
        if !is_reporting || req.operation.is_mutating() {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                "stale_lots",
                format!(
                    "Lot/balance age {age_s}s exceeds max allowed age {}s for decision {:?}.",
                    req.max_age_s, req.decision_type
                ),
                "Q123",
            );
        }
    }

    // 7. Priority-aware rate-limit check (Q121).
    if req.rate_limit_max > 0 {
        if req.rate_limit_used >= req.rate_limit_max {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                "rate_limit_exhausted",
                format!(
                    "Rate limit exhausted ({}/{} requests per minute).",
                    req.rate_limit_used, req.rate_limit_max
                ),
                "Q121",
            );
        } else if req.priority != RequestPriority::Critical {
            let non_critical_cap = req
                .rate_limit_max
                .saturating_sub(req.rate_limit_critical_reserve);
            if req.rate_limit_used >= non_critical_cap {
                push_refusal(
                    &mut reasons,
                    &mut refusal_codes,
                    "rate_limit_reserve_exhausted",
                    format!(
                        "Non-critical request ({:?}) held back to preserve critical reserve ({}/{} RPM, reserve {}).",
                        req.priority,
                        req.rate_limit_used,
                        req.rate_limit_max,
                        req.rate_limit_critical_reserve
                    ),
                    "Q121",
                );
            }
        }
    }

    // 8. Balance bucket separation & historical FX metadata (Q132, Q133).
    let mut spendable_cash = None;
    if let Some(buckets) = &req.balance_buckets {
        match compute_spendable_cash(buckets) {
            Some(cash) => spendable_cash = Some(cash),
            None => push_refusal(
                &mut reasons,
                &mut refusal_codes,
                "invalid_balance_buckets",
                "Balance buckets contain negative reserves/margin debt or overflowed exact arithmetic.",
                "Q132",
            ),
        }

        let native_ccy = buckets.native_currency.trim().to_ascii_uppercase();
        let base_ccy = buckets.base_currency.trim().to_ascii_uppercase();
        if native_ccy != base_ccy {
            let has_valid_fx = matches!(buckets.fx_rate_to_base, Some(rate) if rate > Decimal::ZERO)
                && buckets
                    .fx_as_of
                    .as_deref()
                    .is_some_and(|s| !s.trim().is_empty());
            if !has_valid_fx {
                stale_analytics = true;
                if !is_reporting || req.operation.is_mutating() {
                    push_refusal(
                        &mut reasons,
                        &mut refusal_codes,
                        "missing_fx_metadata",
                        format!(
                            "Non-base currency {native_ccy} (base {base_ccy}) lacks positive historical fx_rate_to_base and fx_as_of metadata."
                        ),
                        "Q133",
                    );
                }
            }
        }
    }

    let allowed = reasons.is_empty();
    let manual_fallback_guidance = if allowed {
        None
    } else {
        Some(
            "Unsafe automatic fallback rejected (Q110). Review refusal codes and complete the action manually or restore permissions/freshness/pin before retrying."
                .to_string(),
        )
    };

    ProviderPolicyVerdict {
        allowed,
        stale_analytics,
        provider_id: req.provider_id.clone(),
        template_version: req.template_version.clone(),
        pinned_version: req.pinned_version.clone(),
        refusal_codes,
        reasons,
        spendable_cash,
        manual_fallback_guidance,
    }
}
