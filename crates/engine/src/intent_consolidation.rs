//! Deterministic intention consolidation, after-cost candidate comparison,
//! 9-level conflict-resolution precedence, basic tax-lot cost estimation,
//! simple variance/ES risk limits, and compatible virtual order netting
//! (`M09b`, `Q32`-`Q38`, `Q56`-`Q59`, `Q66`-`Q71`, `Q137`, `Q611`-`Q616`, `Q621`).
//!
//! All arithmetic uses checked `rust_decimal::Decimal`. Zero floating-point math,
//! zero `unsafe`, zero panics on valid or adversarial inputs.

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
    sha256_hex,
};
use rust_decimal::{Decimal, RoundingStrategy};
use serde::{Deserialize, Serialize};

use crate::cost_and_slice::{CostModelConfig, PredictedCost, estimate_order_cost};
use crate::types::{ClientOrderId, EngineError, OrderRequest, OrderSide, OrderType, TimeInForce};

/// Canonical schema version for [`ConsolidationResult`].
pub const CONSOLIDATION_SCHEMA_VERSION: &str = "1.0.0";

const BPS_DIVISOR: i64 = 10_000;
const QUANTITY_SCALE_DP: u32 = 6;
const MONEY_SCALE_DP: u32 = 6;
const ZERO_EPOCH_TIMESTAMP: &str = "1970-01-01T00:00:00Z";

/// Pure deterministic scalar netting kernel (invoked by Kani proofs directly).
/// Returns `(internal_netted, net_buy, net_sell)`.
pub const fn net_scalar_quantities(
    same_env: bool,
    same_account: bool,
    gross_buy: u64,
    gross_sell: u64,
) -> (u64, u64, u64) {
    let internal_netted = if same_env && same_account {
        if gross_buy < gross_sell {
            gross_buy
        } else {
            gross_sell
        }
    } else {
        0
    };
    (
        internal_netted,
        gross_buy - internal_netted,
        gross_sell - internal_netted,
    )
}

/// Pure deterministic precedence-block guard (`1..=8` block discretionary level `9`).
pub const fn is_precedence_blocked(block_level: u8) -> bool {
    block_level >= 1 && block_level <= 8
}

/// Pure deterministic wash-sale window guard using saturating integer arithmetic.
pub const fn is_within_wash_sale_window(eval_day: i64, event_day: i64, window_days: i64) -> bool {
    if window_days <= 0 {
        return false;
    }
    eval_day.saturating_sub(event_day).unsigned_abs() <= (window_days as u64)
}

/// 9-level deterministic conflict-resolution precedence (`docs/INVESTMENT_POLICY.md`).
/// Lower numeric value means strictly higher precedence.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum PrecedenceLevel {
    Compliance = 1,
    Capability = 2,
    EmergencyStop = 3,
    HardRisk = 4,
    CashReservation = 5,
    ProtectedHolding = 6,
    WashSale = 7,
    MandatoryPolicy = 8,
    DiscretionaryObjective = 9,
}

/// Classification of a detected conflict or gate event during consolidation.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ConflictKind {
    ComplianceBlocked,
    CapabilityDenied,
    EnvironmentMismatch,
    EmergencyStop,
    RiskLimitExceeded,
    CashReservationViolation,
    ProtectedHoldingViolation,
    CrossStrategyWashSale,
    ImplicitBorrowingDenied,
    OpposingIntentionNetted,
    OverlappingInstrumentMerged,
}

/// Outcome of resolving a [`ConflictRecord`].
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ConflictResolution {
    NettedInternally,
    Merged,
    RejectedFailClosed,
}

/// Explicit candidate strategy evaluated in parallel by the consolidation engine.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CandidateKind {
    DoNothing,
    CashOnlyDeposit,
    DriftBandMinimalTurnover,
    FullRebalance,
}

/// Tax-lot selection policy for basic tax-cost estimation (`M09b`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "method", content = "lot_ids", rename_all = "snake_case")]
pub enum LotMethod {
    Fifo,
    Hifo,
    SpecificLot(Vec<String>),
}

/// Hard limits and policy parameters governing consolidation and feasibility.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConsolidationLimits {
    pub max_turnover_bps: u32,
    pub max_single_weight_bps: u32,
    pub max_portfolio_volatility_bps: u32,
    pub max_expected_shortfall_bps: u32,
    pub drift_band_bps: u32,
    pub cash_only: bool,
    pub allow_implicit_borrowing: bool,
    pub wash_sale_window_days: u32,
    pub lot_method: LotMethod,
}

/// Market quote and cost model for an instrument.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct MarketQuoteInput {
    pub instrument_id: InstrumentId,
    pub symbol: String,
    pub currency: CurrencyCode,
    #[serde(with = "rust_decimal::serde::str")]
    pub quote_price: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub adv_quantity: Decimal,
    pub cost_model: CostModelConfig,
}

/// Simple per-instrument risk assumptions for variance & expected shortfall (ES) stub.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct AssetRiskProfile {
    pub instrument_id: InstrumentId,
    pub volatility_bps: u32,
    pub tail_loss_bps_at_confidence: u32,
}

/// Pairwise correlation assumption between two instruments in basis points `[-10000, 10000]`.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CorrelationEntry {
    pub instrument_a: InstrumentId,
    pub instrument_b: InstrumentId,
    pub correlation_bps: i32,
}

/// Tax lot snapshot owned by a sleeve for basic ST/LT capital gain cost estimation.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct TaxLotInput {
    pub lot_id: String,
    pub sleeve_id: SleeveId,
    pub instrument_id: InstrumentId,
    pub acquired_day: i64,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub cost_basis_per_unit: Decimal,
    pub short_term_tax_rate_bps: u32,
    pub long_term_tax_rate_bps: u32,
    pub long_term_threshold_days: u32,
}

/// Target weight inside a sleeve proposal (`target_weight_bps` in `0..=10000`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SleeveTargetWeight {
    pub instrument_id: InstrumentId,
    pub target_weight_bps: u32,
}

/// Provider-agnostic sleeve intention submitted to the consolidation pipeline (`Q611`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SleeveIntentInput {
    pub sleeve_id: SleeveId,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub decision_id: DecisionId,
    pub currency: CurrencyCode,
    #[serde(with = "rust_decimal::serde::str")]
    pub unreserved_cash: Decimal,
    /// Optional contribution cap for cash-only deposit allocation.
    /// When absent, existing callers retain the original unreserved-cash budget.
    #[serde(default, with = "rust_decimal::serde::str_option")]
    pub deposit_budget: Option<Decimal>,
    #[serde(with = "rust_decimal::serde::str")]
    pub reserved_cash: Decimal,
    #[serde(default)]
    pub positions: BTreeMap<InstrumentId, Decimal>,
    #[serde(default)]
    pub targets: Vec<SleeveTargetWeight>,
    #[serde(default)]
    pub protected_instruments: BTreeSet<InstrumentId>,
    #[serde(default)]
    pub tax_lots: Vec<TaxLotInput>,
    #[serde(default)]
    pub compliance_blocked: bool,
    #[serde(default = "default_true")]
    pub capability_allowed: bool,
    #[serde(default)]
    pub emergency_stopped: bool,
    #[serde(default)]
    pub is_withdrawal: bool,
    #[serde(default)]
    pub recent_loss_sale_instruments: BTreeMap<InstrumentId, i64>,
    #[serde(default)]
    pub recent_buy_instruments: BTreeMap<InstrumentId, i64>,
}

fn default_true() -> bool {
    true
}

/// Input bundle for a single deterministic consolidation run.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConsolidationRequest {
    pub consolidation_id: String,
    pub evaluation_day: i64,
    pub limits: ConsolidationLimits,
    pub quotes: Vec<MarketQuoteInput>,
    #[serde(default)]
    pub risk_profiles: Vec<AssetRiskProfile>,
    #[serde(default)]
    pub correlations: Vec<CorrelationEntry>,
    pub sleeves: Vec<SleeveIntentInput>,
}

/// Strict isolation key ensuring orders only net within identical env, account, instrument, currency.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub struct NettingKey {
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
}

/// Raw un-netted sleeve order intention produced by a [`RebalanceSolver`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SleeveRawOrderIntent {
    pub sleeve_id: SleeveId,
    pub decision_id: DecisionId,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    pub side: OrderSide,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
}

/// Virtual internal position transfer offsetting compatible opposing sleeve orders.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct InternalTransferLeg {
    pub from_sleeve_id: SleeveId,
    pub to_sleeve_id: SleeveId,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub currency: CurrencyCode,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub reference_price: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_cost_saved: Decimal,
}

/// Single sleeve's attribution inside a netted external order.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SleeveContribution {
    pub sleeve_id: SleeveId,
    pub decision_id: DecisionId,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
}

/// Residual net external order emitted after internal netting (`net_buy == 0 || net_sell == 0`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct NettedExternalOrder {
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub symbol: String,
    pub currency: CurrencyCode,
    pub side: OrderSide,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub reference_price: Decimal,
    pub estimated_cost: PredictedCost,
    pub contributing_sleeves: Vec<SleeveContribution>,
}

/// Auditable conflict / precedence record emitted during consolidation (`Q616`, `Q621`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConflictRecord {
    pub conflict_id: String,
    pub kind: ConflictKind,
    pub precedence: PrecedenceLevel,
    pub resolution: ConflictResolution,
    pub affected_sleeves: Vec<SleeveId>,
    pub instrument_id: Option<InstrumentId>,
    pub explanation: String,
}

/// Explicit rejection reason explaining why a candidate was rejected or not selected (`Q71`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct RejectionReason {
    pub code: String,
    pub precedence: PrecedenceLevel,
    pub explanation: String,
}

/// Summary of basic ST/LT capital gain tax estimates for a candidate.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct TaxEstimateSummary {
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_st_gain: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_lt_gain: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_st_loss: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_lt_loss: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_tax_cost: Decimal,
    pub lots_used: Vec<String>,
}

/// Summary of simple portfolio variance & expected shortfall (ES) risk stub.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct RiskEstimateSummary {
    pub model_name: String,
    #[serde(with = "rust_decimal::serde::str")]
    pub portfolio_variance_bps_sq: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub portfolio_volatility_bps: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub expected_shortfall_bps: Decimal,
    pub max_single_weight_bps: u32,
    pub breached_limits: Vec<String>,
}

/// Full evaluation output for a single candidate rebalance.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CandidateEvaluation {
    pub candidate_kind: CandidateKind,
    pub solver_name: String,
    pub is_feasible: bool,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_turnover_notional: Decimal,
    pub gross_order_count: usize,
    pub net_external_order_count: usize,
    pub internal_transfer_count: usize,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_trading_cost: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_tax_cost: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub estimated_total_after_cost: Decimal,
    pub residual_drift_bps: u32,
    pub risk: RiskEstimateSummary,
    pub tax: TaxEstimateSummary,
    pub netted_orders: Vec<NettedExternalOrder>,
    pub internal_transfers: Vec<InternalTransferLeg>,
    pub conflicts: Vec<ConflictRecord>,
    pub rejection_reasons: Vec<RejectionReason>,
}

/// Final immutable output of consolidating strategy intentions (`M09b`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConsolidationResult {
    pub schema_version: String,
    pub consolidation_id: String,
    pub input_hash: String,
    pub plan_hash: String,
    pub selected_candidate: CandidateKind,
    pub selected: CandidateEvaluation,
    pub rejected_candidates: Vec<CandidateEvaluation>,
    pub conflicts: Vec<ConflictRecord>,
    pub hard_blocked_sleeves: Vec<SleeveId>,
    pub warnings: Vec<String>,
}

/// Shared read-only context passed to every [`RebalanceSolver`] and [`RiskMetricModel`].
pub struct ConsolidationContext<'a> {
    pub request: &'a ConsolidationRequest,
    pub quotes: BTreeMap<&'a InstrumentId, &'a MarketQuoteInput>,
    pub risk_profiles: BTreeMap<&'a InstrumentId, &'a AssetRiskProfile>,
    pub correlations: BTreeMap<(InstrumentId, InstrumentId), i32>,
    pub admissible_sleeves: Vec<&'a SleeveIntentInput>,
}

/// Pluggable candidate rebalance solver interface (`Q67`).
pub trait RebalanceSolver {
    fn kind(&self) -> CandidateKind;
    fn name(&self) -> &'static str;
    fn generate_intents(
        &self,
        ctx: &ConsolidationContext<'_>,
        candidate_conflicts: &mut Vec<ConflictRecord>,
    ) -> Result<Vec<SleeveRawOrderIntent>, EngineError>;
}

/// Pluggable portfolio risk metric model interface (`Q56`, `M16a` extension point).
pub trait RiskMetricModel {
    fn model_name(&self) -> &'static str;
    fn evaluate(
        &self,
        ctx: &ConsolidationContext<'_>,
        post_trade_holdings: &BTreeMap<InstrumentId, Decimal>,
        total_equity: Decimal,
    ) -> Result<RiskEstimateSummary, EngineError>;
}

/// Built-in parametric variance & weighted-tail Expected Shortfall (ES) stub.
pub struct ParametricRiskStub;

impl RiskMetricModel for ParametricRiskStub {
    fn model_name(&self) -> &'static str {
        "parametric_variance_es_stub_v1"
    }

    fn evaluate(
        &self,
        ctx: &ConsolidationContext<'_>,
        post_trade_holdings: &BTreeMap<InstrumentId, Decimal>,
        total_equity: Decimal,
    ) -> Result<RiskEstimateSummary, EngineError> {
        if total_equity <= Decimal::ZERO {
            return Ok(RiskEstimateSummary {
                model_name: self.model_name().to_string(),
                portfolio_variance_bps_sq: Decimal::ZERO,
                portfolio_volatility_bps: Decimal::ZERO,
                expected_shortfall_bps: Decimal::ZERO,
                max_single_weight_bps: 0,
                breached_limits: Vec::new(),
            });
        }

        let bps_dec = Decimal::from(BPS_DIVISOR);
        let mut weights: Vec<(&InstrumentId, Decimal, Decimal)> = Vec::new();
        let mut max_single_weight_bps: u32 = 0;

        for (inst_id, qty) in post_trade_holdings {
            if *qty <= Decimal::ZERO {
                continue;
            }
            let Some(quote) = ctx.quotes.get(inst_id) else {
                continue;
            };
            let mv = qty
                .checked_mul(quote.quote_price)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_market_value",
                })?;
            let w_frac = mv
                .checked_div(total_equity)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_weight_fraction",
                })?;
            let w_bps_dec = w_frac
                .checked_mul(bps_dec)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_weight_bps",
                })?
                .round_dp_with_strategy(0, RoundingStrategy::MidpointAwayFromZero);
            let w_bps_u32 = w_bps_dec.to_string().parse::<u32>().map_err(|_| {
                EngineError::ArithmeticOverflow {
                    context: "risk_weight_bps",
                }
            })?;
            if w_bps_u32 > max_single_weight_bps {
                max_single_weight_bps = w_bps_u32;
            }

            let vol_bps = ctx
                .risk_profiles
                .get(inst_id)
                .map_or(Decimal::ZERO, |p| Decimal::from(p.volatility_bps));
            weights.push((inst_id, w_frac, vol_bps));
        }

        // Variance in bps^2: sum_i (w_i * vol_i)^2 + 2 sum_{i<j} w_i * w_j * vol_i * vol_j * corr_ij
        let mut variance = Decimal::ZERO;
        for i in 0..weights.len() {
            let (id_i, w_i, vol_i) = weights[i];
            let term_i = w_i
                .checked_mul(vol_i)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_term_i",
                })?;
            let diag = term_i
                .checked_mul(term_i)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_diag",
                })?;
            variance = variance
                .checked_add(diag)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_variance_add_diag",
                })?;
            for &(id_j, w_j, vol_j) in weights.iter().skip(i + 1) {
                let corr_bps = lookup_correlation(&ctx.correlations, id_i, id_j);
                let corr_frac = Decimal::from(corr_bps).checked_div(bps_dec).ok_or(
                    EngineError::ArithmeticOverflow {
                        context: "risk_corr_frac",
                    },
                )?;
                let term_j = w_j
                    .checked_mul(vol_j)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "risk_term_j",
                    })?;
                let cov = Decimal::from(2)
                    .checked_mul(term_i)
                    .and_then(|v| v.checked_mul(term_j))
                    .and_then(|v| v.checked_mul(corr_frac))
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "risk_cov",
                    })?;
                variance = variance
                    .checked_add(cov)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "risk_variance_add_cov",
                    })?;
            }
        }
        if variance < Decimal::ZERO {
            variance = Decimal::ZERO;
        }
        let variance_rounded =
            variance.round_dp_with_strategy(2, RoundingStrategy::MidpointAwayFromZero);
        let volatility_bps = decimal_sqrt(variance_rounded)?;

        // Simple weighted-tail Expected Shortfall (ES) stub in bps.
        let mut es_bps = Decimal::ZERO;
        for (inst_id, w_frac, _) in &weights {
            let tail_loss = ctx.risk_profiles.get(inst_id).map_or(Decimal::ZERO, |p| {
                Decimal::from(p.tail_loss_bps_at_confidence)
            });
            let contrib = w_frac
                .checked_mul(tail_loss)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_es_contrib",
                })?;
            es_bps = es_bps
                .checked_add(contrib)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "risk_es_sum",
                })?;
        }
        let es_rounded = es_bps.round_dp_with_strategy(2, RoundingStrategy::MidpointAwayFromZero);

        let mut breached = Vec::new();
        if max_single_weight_bps > ctx.request.limits.max_single_weight_bps {
            breached.push(format!(
                "max_single_weight_bps {} > limit {}",
                max_single_weight_bps, ctx.request.limits.max_single_weight_bps
            ));
        }
        if volatility_bps > Decimal::from(ctx.request.limits.max_portfolio_volatility_bps) {
            breached.push(format!(
                "portfolio_volatility_bps {} > limit {}",
                volatility_bps, ctx.request.limits.max_portfolio_volatility_bps
            ));
        }
        if es_rounded > Decimal::from(ctx.request.limits.max_expected_shortfall_bps) {
            breached.push(format!(
                "expected_shortfall_bps {} > limit {}",
                es_rounded, ctx.request.limits.max_expected_shortfall_bps
            ));
        }

        Ok(RiskEstimateSummary {
            model_name: self.model_name().to_string(),
            portfolio_variance_bps_sq: variance_rounded,
            portfolio_volatility_bps: volatility_bps,
            expected_shortfall_bps: es_rounded,
            max_single_weight_bps,
            breached_limits: breached,
        })
    }
}

/// Deterministic Newton-Raphson square root over `Decimal` (bounded iterations, zero floats).
fn decimal_sqrt(value: Decimal) -> Result<Decimal, EngineError> {
    if value <= Decimal::ZERO {
        return Ok(Decimal::ZERO);
    }
    let two = Decimal::from(2);
    let mut x = if value > Decimal::ONE {
        value
            .checked_div(two)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "sqrt_init",
            })?
    } else {
        Decimal::ONE
    };
    let eps = Decimal::new(1, 4); // 0.0001
    for _ in 0..40 {
        let div = value
            .checked_div(x)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "sqrt_div",
            })?;
        let next = x.checked_add(div).and_then(|v| v.checked_div(two)).ok_or(
            EngineError::ArithmeticOverflow {
                context: "sqrt_next",
            },
        )?;
        let diff = next
            .checked_sub(x)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "sqrt_diff",
            })?
            .abs();
        x = next;
        if diff <= eps {
            break;
        }
    }
    Ok(x.round_dp_with_strategy(2, RoundingStrategy::MidpointAwayFromZero))
}

fn lookup_correlation(
    correlations: &BTreeMap<(InstrumentId, InstrumentId), i32>,
    a: &InstrumentId,
    b: &InstrumentId,
) -> i32 {
    if a == b {
        return 10_000;
    }
    let key = if a < b {
        (a.clone(), b.clone())
    } else {
        (b.clone(), a.clone())
    };
    correlations.get(&key).copied().unwrap_or(0)
}

/// Built-in explicit do-nothing baseline solver (`Q602`).
struct DoNothingSolver;

impl RebalanceSolver for DoNothingSolver {
    fn kind(&self) -> CandidateKind {
        CandidateKind::DoNothing
    }
    fn name(&self) -> &'static str {
        "do_nothing_v1"
    }
    fn generate_intents(
        &self,
        _ctx: &ConsolidationContext<'_>,
        _candidate_conflicts: &mut Vec<ConflictRecord>,
    ) -> Result<Vec<SleeveRawOrderIntent>, EngineError> {
        Ok(Vec::new())
    }
}

/// Built-in cash-only deposit allocator: deploys unreserved cash to underweight targets, never sells (`Q32`, `Q33`).
struct CashOnlyDepositSolver;

impl RebalanceSolver for CashOnlyDepositSolver {
    fn kind(&self) -> CandidateKind {
        CandidateKind::CashOnlyDeposit
    }
    fn name(&self) -> &'static str {
        "cash_only_deposit_v1"
    }
    fn generate_intents(
        &self,
        ctx: &ConsolidationContext<'_>,
        _candidate_conflicts: &mut Vec<ConflictRecord>,
    ) -> Result<Vec<SleeveRawOrderIntent>, EngineError> {
        let mut intents = Vec::new();
        let bps_dec = Decimal::from(BPS_DIVISOR);

        for s in &ctx.admissible_sleeves {
            let available_budget = s
                .deposit_budget
                .map_or(s.unreserved_cash, |deposit_budget| {
                    s.unreserved_cash.min(deposit_budget)
                });
            if available_budget <= Decimal::ZERO {
                continue;
            }
            let equity = sleeve_equity(s, &ctx.quotes)?;
            if equity <= Decimal::ZERO {
                continue;
            }

            // Compute positive dollar deficits toward targets.
            let mut deficits: Vec<(&InstrumentId, Decimal, Decimal)> = Vec::new();
            let mut total_deficit = Decimal::ZERO;
            for target in &s.targets {
                let Some(quote) = ctx.quotes.get(&target.instrument_id) else {
                    continue;
                };
                let target_mv = equity
                    .checked_mul(Decimal::from(target.target_weight_bps))
                    .and_then(|v| v.checked_div(bps_dec))
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "cash_only_target_mv",
                    })?;
                let cur_qty = s
                    .positions
                    .get(&target.instrument_id)
                    .copied()
                    .unwrap_or(Decimal::ZERO);
                let cur_mv = cur_qty.checked_mul(quote.quote_price).ok_or(
                    EngineError::ArithmeticOverflow {
                        context: "cash_only_cur_mv",
                    },
                )?;
                let deficit =
                    target_mv
                        .checked_sub(cur_mv)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "cash_only_deficit",
                        })?;
                if deficit > Decimal::ZERO {
                    deficits.push((&target.instrument_id, deficit, quote.quote_price));
                    total_deficit = total_deficit.checked_add(deficit).ok_or(
                        EngineError::ArithmeticOverflow {
                            context: "cash_only_total_deficit",
                        },
                    )?;
                }
            }

            if total_deficit <= Decimal::ZERO {
                continue;
            }
            let budget = if available_budget < total_deficit {
                available_budget
            } else {
                total_deficit
            };

            let mut spent = Decimal::ZERO;
            for (idx, (inst_id, deficit, price)) in deficits.iter().enumerate() {
                let alloc = if idx + 1 == deficits.len() {
                    budget.checked_sub(spent).unwrap_or(Decimal::ZERO)
                } else {
                    budget
                        .checked_mul(*deficit)
                        .and_then(|v| v.checked_div(total_deficit))
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "cash_only_alloc",
                        })?
                };
                let qty = alloc
                    .checked_div(*price)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "cash_only_qty",
                    })?
                    .round_dp_with_strategy(QUANTITY_SCALE_DP, RoundingStrategy::ToZero);
                if qty > Decimal::ZERO {
                    let notional = qty.checked_mul(*price).unwrap_or(Decimal::ZERO);
                    if spent.checked_add(notional).unwrap_or(Decimal::MAX) <= available_budget {
                        spent = spent.checked_add(notional).unwrap_or(spent);
                        intents.push(SleeveRawOrderIntent {
                            sleeve_id: s.sleeve_id.clone(),
                            decision_id: s.decision_id.clone(),
                            environment: s.environment,
                            account_id: s.account_id.clone(),
                            instrument_id: (*inst_id).clone(),
                            currency: s.currency,
                            side: OrderSide::Buy,
                            quantity: qty,
                        });
                    }
                }
            }
        }
        fit_deposit_intents_to_after_cost_budget(ctx, &mut intents)?;
        Ok(intents)
    }
}

fn fit_deposit_intents_to_after_cost_budget(
    ctx: &ConsolidationContext<'_>,
    intents: &mut Vec<SleeveRawOrderIntent>,
) -> Result<(), EngineError> {
    if intents.is_empty()
        || !ctx
            .admissible_sleeves
            .iter()
            .any(|sleeve| sleeve.deposit_budget.is_some())
    {
        return Ok(());
    }

    let budget = ctx
        .admissible_sleeves
        .iter()
        .try_fold(Decimal::ZERO, |total, sleeve| {
            let sleeve_budget = sleeve
                .deposit_budget
                .map_or(sleeve.unreserved_cash, |deposit_budget| {
                    sleeve.unreserved_cash.min(deposit_budget)
                });
            total
                .checked_add(sleeve_budget)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "cash_only_deposit_budget_total",
                })
        })?;
    if budget <= Decimal::ZERO {
        intents.clear();
        return Ok(());
    }

    let original = intents.clone();
    let mut scale = Decimal::ONE;
    for _ in 0..128 {
        let scaled: Vec<SleeveRawOrderIntent> = original
            .iter()
            .filter_map(|intent| {
                let quantity = intent
                    .quantity
                    .checked_mul(scale)?
                    .round_dp_with_strategy(QUANTITY_SCALE_DP, RoundingStrategy::ToZero);
                (quantity > Decimal::ZERO).then(|| {
                    let mut scaled_intent = intent.clone();
                    scaled_intent.quantity = quantity;
                    scaled_intent
                })
            })
            .collect();
        if scaled.is_empty() {
            intents.clear();
            return Ok(());
        }
        let total_spend = estimated_cash_only_spend(ctx, &scaled)?;
        if total_spend <= budget {
            *intents = scaled;
            return Ok(());
        }
        let mut next_scale = scale
            .checked_mul(budget.checked_div(total_spend).ok_or(
                EngineError::ArithmeticOverflow {
                    context: "cash_only_deposit_cost_ratio",
                },
            )?)
            .and_then(|value| value.checked_mul(Decimal::new(999_999, 6)))
            .ok_or(EngineError::ArithmeticOverflow {
                context: "cash_only_deposit_cost_scale",
            })?;
        if next_scale >= scale {
            next_scale =
                scale
                    .checked_sub(Decimal::new(1, 12))
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "cash_only_deposit_cost_step",
                    })?;
        }
        if next_scale <= Decimal::ZERO {
            intents.clear();
            return Ok(());
        }
        scale = next_scale;
    }
    intents.clear();
    Ok(())
}

fn estimated_cash_only_spend(
    ctx: &ConsolidationContext<'_>,
    intents: &[SleeveRawOrderIntent],
) -> Result<Decimal, EngineError> {
    let mut grouped: BTreeMap<NettingKey, (Decimal, SleeveRawOrderIntent)> = BTreeMap::new();
    for intent in intents {
        let key = NettingKey {
            environment: intent.environment,
            account_id: intent.account_id.clone(),
            instrument_id: intent.instrument_id.clone(),
            currency: intent.currency,
        };
        let entry = grouped
            .entry(key)
            .or_insert((Decimal::ZERO, intent.clone()));
        entry.0 = entry
            .0
            .checked_add(intent.quantity)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "cash_only_deposit_group_qty",
            })?;
    }

    let epoch =
        Timestamp::parse_rfc3339(ZERO_EPOCH_TIMESTAMP).map_err(|_| EngineError::InvalidOrder {
            reason: "invalid internal cash-only cost timestamp".to_string(),
        })?;
    grouped
        .into_iter()
        .try_fold(Decimal::ZERO, |total, (key, (quantity, first))| {
            let quote =
                ctx.quotes
                    .get(&key.instrument_id)
                    .ok_or_else(|| EngineError::InvalidOrder {
                        reason: format!("missing quote for {}", key.instrument_id),
                    })?;
            let request = OrderRequest {
                client_order_id: ClientOrderId::new("cash-only-budget-probe")?,
                environment: key.environment,
                account_id: key.account_id,
                sleeve_id: first.sleeve_id,
                decision_id: first.decision_id,
                instrument_id: key.instrument_id,
                symbol: quote.symbol.clone(),
                instrument_class: InstrumentClass::Etf,
                side: OrderSide::Buy,
                order_type: OrderType::Market,
                quantity,
                limit_price: None,
                currency: key.currency,
                time_in_force: TimeInForce::Day,
                expected_price: quote.quote_price,
                max_slippage_bps: 50,
                depends_on: Vec::new(),
                submitted_at: epoch,
            };
            let cost = estimate_order_cost(
                &request,
                quote.quote_price,
                quote.adv_quantity,
                &quote.cost_model,
            )?;
            total
                .checked_add(cost.expected_notional)
                .and_then(|value| value.checked_add(cost.total_cost))
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "cash_only_deposit_total_spend",
                })
        })
}

/// Built-in drift-band minimal-turnover solver: only rebalances instruments outside `drift_band_bps`.
struct DriftBandMinimalTurnoverSolver;

impl RebalanceSolver for DriftBandMinimalTurnoverSolver {
    fn kind(&self) -> CandidateKind {
        CandidateKind::DriftBandMinimalTurnover
    }
    fn name(&self) -> &'static str {
        "drift_band_min_turnover_v1"
    }
    fn generate_intents(
        &self,
        ctx: &ConsolidationContext<'_>,
        candidate_conflicts: &mut Vec<ConflictRecord>,
    ) -> Result<Vec<SleeveRawOrderIntent>, EngineError> {
        generate_target_rebalance_intents(
            ctx,
            ctx.request.limits.drift_band_bps,
            candidate_conflicts,
        )
    }
}

/// Built-in full-rebalance solver: trades every non-zero delta toward compiled target weights.
struct FullRebalanceSolver;

impl RebalanceSolver for FullRebalanceSolver {
    fn kind(&self) -> CandidateKind {
        CandidateKind::FullRebalance
    }
    fn name(&self) -> &'static str {
        "full_rebalance_v1"
    }
    fn generate_intents(
        &self,
        ctx: &ConsolidationContext<'_>,
        candidate_conflicts: &mut Vec<ConflictRecord>,
    ) -> Result<Vec<SleeveRawOrderIntent>, EngineError> {
        generate_target_rebalance_intents(ctx, 0, candidate_conflicts)
    }
}

fn generate_target_rebalance_intents(
    ctx: &ConsolidationContext<'_>,
    drift_band_bps: u32,
    candidate_conflicts: &mut Vec<ConflictRecord>,
) -> Result<Vec<SleeveRawOrderIntent>, EngineError> {
    let mut intents = Vec::new();
    let bps_dec = Decimal::from(BPS_DIVISOR);

    for s in &ctx.admissible_sleeves {
        let equity = sleeve_equity(s, &ctx.quotes)?;
        if equity <= Decimal::ZERO {
            continue;
        }
        let target_map: BTreeMap<&InstrumentId, u32> = s
            .targets
            .iter()
            .map(|t| (&t.instrument_id, t.target_weight_bps))
            .collect();

        let mut all_instruments: BTreeSet<&InstrumentId> = BTreeSet::new();
        for k in s.positions.keys() {
            all_instruments.insert(k);
        }
        for k in target_map.keys() {
            all_instruments.insert(*k);
        }

        for inst_id in all_instruments {
            let Some(quote) = ctx.quotes.get(inst_id) else {
                continue;
            };
            let target_bps = target_map.get(inst_id).copied().unwrap_or(0);
            let cur_qty = s.positions.get(inst_id).copied().unwrap_or(Decimal::ZERO);
            let cur_mv =
                cur_qty
                    .checked_mul(quote.quote_price)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "rebalance_cur_mv",
                    })?;
            let cur_bps = cur_mv
                .checked_div(equity)
                .and_then(|v| v.checked_mul(bps_dec))
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "rebalance_cur_bps",
                })?;
            let drift_bps = cur_bps
                .checked_sub(Decimal::from(target_bps))
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "rebalance_drift_bps",
                })?
                .abs();
            if drift_bps <= Decimal::from(drift_band_bps) {
                continue;
            }

            let target_mv = equity
                .checked_mul(Decimal::from(target_bps))
                .and_then(|v| v.checked_div(bps_dec))
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "rebalance_target_mv",
                })?;
            let delta_mv =
                target_mv
                    .checked_sub(cur_mv)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "rebalance_delta_mv",
                    })?;
            let raw_qty = delta_mv
                .checked_div(quote.quote_price)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "rebalance_raw_qty",
                })?
                .round_dp_with_strategy(QUANTITY_SCALE_DP, RoundingStrategy::ToZero);

            if raw_qty > Decimal::ZERO {
                intents.push(SleeveRawOrderIntent {
                    sleeve_id: s.sleeve_id.clone(),
                    decision_id: s.decision_id.clone(),
                    environment: s.environment,
                    account_id: s.account_id.clone(),
                    instrument_id: inst_id.clone(),
                    currency: s.currency,
                    side: OrderSide::Buy,
                    quantity: raw_qty,
                });
            } else if raw_qty < Decimal::ZERO {
                if s.protected_instruments.contains(inst_id) {
                    candidate_conflicts.push(ConflictRecord {
                        conflict_id: format!("prot:{}:{}", s.sleeve_id, inst_id),
                        kind: ConflictKind::ProtectedHoldingViolation,
                        precedence: PrecedenceLevel::ProtectedHolding,
                        resolution: ConflictResolution::RejectedFailClosed,
                        affected_sleeves: vec![s.sleeve_id.clone()],
                        instrument_id: Some(inst_id.clone()),
                        explanation: format!(
                            "protected instrument {inst_id} in sleeve {} cannot be sold",
                            s.sleeve_id
                        ),
                    });
                    continue;
                }
                if ctx.request.limits.cash_only {
                    candidate_conflicts.push(ConflictRecord {
                        conflict_id: format!("cash_only:{}:{}", s.sleeve_id, inst_id),
                        kind: ConflictKind::ImplicitBorrowingDenied,
                        precedence: PrecedenceLevel::MandatoryPolicy,
                        resolution: ConflictResolution::RejectedFailClosed,
                        affected_sleeves: vec![s.sleeve_id.clone()],
                        instrument_id: Some(inst_id.clone()),
                        explanation: format!(
                            "cash_only policy blocks selling {inst_id} in sleeve {}",
                            s.sleeve_id
                        ),
                    });
                    continue;
                }
                intents.push(SleeveRawOrderIntent {
                    sleeve_id: s.sleeve_id.clone(),
                    decision_id: s.decision_id.clone(),
                    environment: s.environment,
                    account_id: s.account_id.clone(),
                    instrument_id: inst_id.clone(),
                    currency: s.currency,
                    side: OrderSide::Sell,
                    quantity: raw_qty.abs(),
                });
            }
        }
    }

    Ok(intents)
}

fn sleeve_equity(
    sleeve: &SleeveIntentInput,
    quotes: &BTreeMap<&InstrumentId, &MarketQuoteInput>,
) -> Result<Decimal, EngineError> {
    let mut total = sleeve.unreserved_cash;
    for (inst_id, qty) in &sleeve.positions {
        let Some(quote) = quotes.get(inst_id) else {
            continue;
        };
        let mv = qty
            .checked_mul(quote.quote_price)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "sleeve_position_mv",
            })?;
        total = total
            .checked_add(mv)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "sleeve_equity_add",
            })?;
    }
    Ok(total)
}

/// Validates a [`ConsolidationRequest`] fail-closed before any computation.
pub fn validate_request(req: &ConsolidationRequest) -> Result<(), EngineError> {
    if req.consolidation_id.trim().is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "consolidation_id must be non-empty".to_string(),
        });
    }
    if req.quotes.is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "quotes must be non-empty".to_string(),
        });
    }
    let mut seen_quotes = BTreeSet::new();
    for q in &req.quotes {
        if !seen_quotes.insert(&q.instrument_id) {
            return Err(EngineError::InvalidOrder {
                reason: format!("duplicate quote for instrument {}", q.instrument_id),
            });
        }
        if q.quote_price <= Decimal::ZERO || q.adv_quantity <= Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: format!("quote {} must have positive price and adv", q.instrument_id),
            });
        }
        if q.cost_model.fixed_fee < Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: format!("quote {} has negative fixed_fee", q.instrument_id),
            });
        }
    }
    let mut seen_corrs: BTreeSet<(InstrumentId, InstrumentId)> = BTreeSet::new();
    for c in &req.correlations {
        if !(-10_000..=10_000).contains(&c.correlation_bps) {
            return Err(EngineError::InvalidOrder {
                reason: format!(
                    "correlation_bps {} out of [-10000, 10000]",
                    c.correlation_bps
                ),
            });
        }
        let pair = if c.instrument_a < c.instrument_b {
            (c.instrument_a.clone(), c.instrument_b.clone())
        } else {
            (c.instrument_b.clone(), c.instrument_a.clone())
        };
        if !seen_corrs.insert(pair) {
            return Err(EngineError::InvalidOrder {
                reason: format!(
                    "duplicate correlation entry for ({}, {})",
                    c.instrument_a, c.instrument_b
                ),
            });
        }
    }
    let mut seen_sleeves = BTreeSet::new();
    let mut seen_lots: BTreeSet<&str> = BTreeSet::new();
    for s in &req.sleeves {
        if !seen_sleeves.insert(&s.sleeve_id) {
            return Err(EngineError::InvalidOrder {
                reason: format!("duplicate sleeve_id {}", s.sleeve_id),
            });
        }
        if s.unreserved_cash < Decimal::ZERO || s.reserved_cash < Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: format!("sleeve {} has negative cash", s.sleeve_id),
            });
        }
        if s.deposit_budget
            .is_some_and(|budget| budget < Decimal::ZERO)
        {
            return Err(EngineError::InvalidOrder {
                reason: format!("sleeve {} has negative deposit budget", s.sleeve_id),
            });
        }
        let mut seen_targets = BTreeSet::new();
        for t in &s.targets {
            if !seen_targets.insert(&t.instrument_id) {
                return Err(EngineError::InvalidOrder {
                    reason: format!(
                        "duplicate target instrument {} in sleeve {}",
                        t.instrument_id, s.sleeve_id
                    ),
                });
            }
        }
        let target_sum: u64 = s
            .targets
            .iter()
            .map(|t| u64::from(t.target_weight_bps))
            .sum();
        if target_sum > 10_000 {
            return Err(EngineError::InvalidOrder {
                reason: format!(
                    "sleeve {} target weights sum to {target_sum} bps (> 10000)",
                    s.sleeve_id
                ),
            });
        }
        for (inst_id, qty) in &s.positions {
            if *qty < Decimal::ZERO {
                return Err(EngineError::InvalidOrder {
                    reason: format!("sleeve {} has negative position in {inst_id}", s.sleeve_id),
                });
            }
        }
        for lot in &s.tax_lots {
            if lot.quantity <= Decimal::ZERO || lot.cost_basis_per_unit < Decimal::ZERO {
                return Err(EngineError::InvalidOrder {
                    reason: format!("invalid tax lot {}", lot.lot_id),
                });
            }
            if lot.sleeve_id != s.sleeve_id {
                return Err(EngineError::InvalidOrder {
                    reason: format!(
                        "tax lot {} sleeve_id {} does not match owning sleeve {}",
                        lot.lot_id, lot.sleeve_id, s.sleeve_id
                    ),
                });
            }
            if lot.short_term_tax_rate_bps > 10_000 || lot.long_term_tax_rate_bps > 10_000 {
                return Err(EngineError::InvalidOrder {
                    reason: format!("tax lot {} tax rate exceeds 10000 bps", lot.lot_id),
                });
            }
            if !seen_lots.insert(lot.lot_id.as_str()) {
                return Err(EngineError::InvalidOrder {
                    reason: format!("duplicate tax lot_id {}", lot.lot_id),
                });
            }
        }
    }
    if let LotMethod::SpecificLot(ids) = &req.limits.lot_method {
        if ids.is_empty() {
            return Err(EngineError::InvalidOrder {
                reason: "specific_lot method requires at least one lot_id".to_string(),
            });
        }
        let mut seen_spec = BTreeSet::new();
        for id in ids {
            if !seen_spec.insert(id.as_str()) {
                return Err(EngineError::InvalidOrder {
                    reason: format!("duplicate specific lot_id {id}"),
                });
            }
            if !seen_lots.contains(id.as_str()) {
                return Err(EngineError::InvalidOrder {
                    reason: format!("specific lot {id} not found in sleeve tax_lots"),
                });
            }
        }
    }
    Ok(())
}

/// Estimates basic ST/LT realized gains, losses, and tax cost for a sleeve's sell intents.
fn estimate_tax_for_sells(
    ctx: &ConsolidationContext<'_>,
    raw_intents: &[SleeveRawOrderIntent],
) -> Result<TaxEstimateSummary, EngineError> {
    let mut est_st_gain = Decimal::ZERO;
    let mut est_lt_gain = Decimal::ZERO;
    let mut est_st_loss = Decimal::ZERO;
    let mut est_lt_loss = Decimal::ZERO;
    let mut est_tax = Decimal::ZERO;
    let mut lots_used = Vec::new();
    let bps_dec = Decimal::from(BPS_DIVISOR);

    let sleeve_map: BTreeMap<&SleeveId, &SleeveIntentInput> = ctx
        .admissible_sleeves
        .iter()
        .map(|s| (&s.sleeve_id, *s))
        .collect();

    let mut ordered_sells: Vec<&SleeveRawOrderIntent> = raw_intents
        .iter()
        .filter(|i| i.side == OrderSide::Sell)
        .collect();
    ordered_sells.sort_by(|a, b| {
        a.sleeve_id
            .cmp(&b.sleeve_id)
            .then_with(|| a.instrument_id.cmp(&b.instrument_id))
    });

    for intent in ordered_sells {
        let Some(sleeve) = sleeve_map.get(&intent.sleeve_id) else {
            continue;
        };
        let Some(quote) = ctx.quotes.get(&intent.instrument_id) else {
            continue;
        };
        let lots = select_lots_for_sale(
            sleeve,
            &intent.instrument_id,
            &ctx.request.limits.lot_method,
        );
        if lots.is_empty() {
            continue;
        }

        let mut remaining = intent.quantity;
        for lot in lots {
            if remaining <= Decimal::ZERO {
                break;
            }
            let take = if remaining < lot.quantity {
                remaining
            } else {
                lot.quantity
            };
            let gain_per_unit = quote
                .quote_price
                .checked_sub(lot.cost_basis_per_unit)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "tax_gain_per_unit",
                })?;
            let gain = take
                .checked_mul(gain_per_unit)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "tax_gain",
                })?;
            let held_days = ctx.request.evaluation_day.saturating_sub(lot.acquired_day);
            let is_long_term = held_days >= i64::from(lot.long_term_threshold_days);
            if gain >= Decimal::ZERO {
                let rate_bps =
                    if is_long_term {
                        est_lt_gain = est_lt_gain.checked_add(gain).ok_or(
                            EngineError::ArithmeticOverflow {
                                context: "est_lt_gain",
                            },
                        )?;
                        lot.long_term_tax_rate_bps
                    } else {
                        est_st_gain = est_st_gain.checked_add(gain).ok_or(
                            EngineError::ArithmeticOverflow {
                                context: "est_st_gain",
                            },
                        )?;
                        lot.short_term_tax_rate_bps
                    };
                let tax = gain
                    .checked_mul(Decimal::from(rate_bps))
                    .and_then(|v| v.checked_div(bps_dec))
                    .ok_or(EngineError::ArithmeticOverflow { context: "lot_tax" })?;
                est_tax = est_tax
                    .checked_add(tax)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "est_tax_add",
                    })?;
            } else if is_long_term {
                est_lt_loss =
                    est_lt_loss
                        .checked_add(gain.abs())
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "est_lt_loss",
                        })?;
            } else {
                est_st_loss =
                    est_st_loss
                        .checked_add(gain.abs())
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "est_st_loss",
                        })?;
            }
            lots_used.push(lot.lot_id.clone());
            remaining = remaining
                .checked_sub(take)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "tax_remaining",
                })?;
        }
    }

    Ok(TaxEstimateSummary {
        estimated_st_gain: est_st_gain
            .round_dp_with_strategy(MONEY_SCALE_DP, RoundingStrategy::MidpointAwayFromZero),
        estimated_lt_gain: est_lt_gain
            .round_dp_with_strategy(MONEY_SCALE_DP, RoundingStrategy::MidpointAwayFromZero),
        estimated_st_loss: est_st_loss
            .round_dp_with_strategy(MONEY_SCALE_DP, RoundingStrategy::MidpointAwayFromZero),
        estimated_lt_loss: est_lt_loss
            .round_dp_with_strategy(MONEY_SCALE_DP, RoundingStrategy::MidpointAwayFromZero),
        estimated_tax_cost: est_tax
            .round_dp_with_strategy(MONEY_SCALE_DP, RoundingStrategy::MidpointAwayFromZero),
        lots_used,
    })
}

fn select_lots_for_sale<'a>(
    sleeve: &'a SleeveIntentInput,
    instrument_id: &InstrumentId,
    lot_method: &LotMethod,
) -> Vec<&'a TaxLotInput> {
    let mut lots: Vec<&TaxLotInput> = sleeve
        .tax_lots
        .iter()
        .filter(|l| &l.instrument_id == instrument_id)
        .collect();
    match lot_method {
        LotMethod::Fifo => {
            lots.sort_by(|a, b| {
                a.acquired_day
                    .cmp(&b.acquired_day)
                    .then_with(|| a.lot_id.cmp(&b.lot_id))
            });
        }
        LotMethod::Hifo => {
            lots.sort_by(|a, b| {
                b.cost_basis_per_unit
                    .cmp(&a.cost_basis_per_unit)
                    .then_with(|| a.lot_id.cmp(&b.lot_id))
            });
        }
        LotMethod::SpecificLot(ids) => {
            let allowed: BTreeSet<&str> = ids.iter().map(String::as_str).collect();
            lots.retain(|l| allowed.contains(l.lot_id.as_str()));
            lots.sort_by(|a, b| a.lot_id.cmp(&b.lot_id));
        }
    }
    lots
}

/// Checks cross-strategy wash-sale conflicts within the same environment (Precedence Level 7, fail-closed).
fn detect_wash_sale_conflicts(
    ctx: &ConsolidationContext<'_>,
    raw_intents: &[SleeveRawOrderIntent],
) -> Vec<ConflictRecord> {
    let window = i64::from(ctx.request.limits.wash_sale_window_days);
    if window == 0 {
        return Vec::new();
    }

    let mut conflicts = Vec::new();
    let sleeve_map: BTreeMap<&SleeveId, &SleeveIntentInput> = ctx
        .admissible_sleeves
        .iter()
        .map(|s| (&s.sleeve_id, *s))
        .collect();

    // (a) Check proposed loss sales (derived from lots selected under LotMethod)
    //     against other same-environment sleeves' recent or concurrent buys.
    let mut sells: Vec<&SleeveRawOrderIntent> = raw_intents
        .iter()
        .filter(|i| i.side == OrderSide::Sell)
        .collect();
    sells.sort_by(|a, b| {
        a.sleeve_id
            .cmp(&b.sleeve_id)
            .then_with(|| a.instrument_id.cmp(&b.instrument_id))
    });

    for sell in sells {
        let Some(seller) = sleeve_map.get(&sell.sleeve_id) else {
            continue;
        };
        let Some(quote) = ctx.quotes.get(&sell.instrument_id) else {
            continue;
        };
        let selected_lots =
            select_lots_for_sale(seller, &sell.instrument_id, &ctx.request.limits.lot_method);
        let mut remaining = sell.quantity;
        let mut is_loss_sale = false;
        for lot in selected_lots {
            if remaining <= Decimal::ZERO {
                break;
            }
            if lot.cost_basis_per_unit > quote.quote_price {
                is_loss_sale = true;
                break;
            }
            remaining = remaining.saturating_sub(lot.quantity);
        }
        if !is_loss_sale {
            continue;
        }

        for other in &ctx.admissible_sleeves {
            if other.sleeve_id == sell.sleeve_id || other.environment != sell.environment {
                continue;
            }
            if let Some(&buy_day) = other.recent_buy_instruments.get(&sell.instrument_id)
                && is_within_wash_sale_window(ctx.request.evaluation_day, buy_day, window)
            {
                let delta = ctx.request.evaluation_day.saturating_sub(buy_day).abs();
                conflicts.push(ConflictRecord {
                    conflict_id: format!(
                        "ws:{}:{}:{}",
                        sell.sleeve_id, other.sleeve_id, sell.instrument_id
                    ),
                    kind: ConflictKind::CrossStrategyWashSale,
                    precedence: PrecedenceLevel::WashSale,
                    resolution: ConflictResolution::RejectedFailClosed,
                    affected_sleeves: vec![sell.sleeve_id.clone(), other.sleeve_id.clone()],
                    instrument_id: Some(sell.instrument_id.clone()),
                    explanation: format!(
                        "loss sale of {} in {} conflicts with recent buy in {} ({delta}d <= {window}d window)",
                        sell.instrument_id, sell.sleeve_id, other.sleeve_id
                    ),
                });
            }
            let also_buying = raw_intents.iter().any(|b| {
                b.side == OrderSide::Buy
                    && b.sleeve_id == other.sleeve_id
                    && b.environment == sell.environment
                    && b.instrument_id == sell.instrument_id
            });
            if also_buying {
                conflicts.push(ConflictRecord {
                    conflict_id: format!(
                        "ws_batch:{}:{}:{}",
                        sell.sleeve_id, other.sleeve_id, sell.instrument_id
                    ),
                    kind: ConflictKind::CrossStrategyWashSale,
                    precedence: PrecedenceLevel::WashSale,
                    resolution: ConflictResolution::RejectedFailClosed,
                    affected_sleeves: vec![sell.sleeve_id.clone(), other.sleeve_id.clone()],
                    instrument_id: Some(sell.instrument_id.clone()),
                    explanation: format!(
                        "loss sale of {} in {} conflicts with concurrent buy in {}",
                        sell.instrument_id, sell.sleeve_id, other.sleeve_id
                    ),
                });
            }
        }
    }

    // (b) Check proposed buys against other same-environment sleeves' recent loss sales.
    let mut buys: Vec<&SleeveRawOrderIntent> = raw_intents
        .iter()
        .filter(|i| i.side == OrderSide::Buy)
        .collect();
    buys.sort_by(|a, b| {
        a.sleeve_id
            .cmp(&b.sleeve_id)
            .then_with(|| a.instrument_id.cmp(&b.instrument_id))
    });
    for buy in buys {
        for other in &ctx.admissible_sleeves {
            if other.sleeve_id == buy.sleeve_id || other.environment != buy.environment {
                continue;
            }
            if let Some(&loss_day) = other.recent_loss_sale_instruments.get(&buy.instrument_id)
                && is_within_wash_sale_window(ctx.request.evaluation_day, loss_day, window)
            {
                let delta = ctx.request.evaluation_day.saturating_sub(loss_day).abs();
                conflicts.push(ConflictRecord {
                    conflict_id: format!(
                        "ws_buy:{}:{}:{}",
                        buy.sleeve_id, other.sleeve_id, buy.instrument_id
                    ),
                    kind: ConflictKind::CrossStrategyWashSale,
                    precedence: PrecedenceLevel::WashSale,
                    resolution: ConflictResolution::RejectedFailClosed,
                    affected_sleeves: vec![buy.sleeve_id.clone(), other.sleeve_id.clone()],
                    instrument_id: Some(buy.instrument_id.clone()),
                    explanation: format!(
                        "proposed buy of {} in {} conflicts with recent loss sale in {} ({delta}d <= {window}d window)",
                        buy.instrument_id, buy.sleeve_id, other.sleeve_id
                    ),
                });
            }
        }
    }

    conflicts
}

/// Nets compatible raw sleeve orders strictly within `(environment, account_id, instrument_id, currency)`.
fn net_compatible_orders(
    ctx: &ConsolidationContext<'_>,
    raw_intents: &[SleeveRawOrderIntent],
    conflicts: &mut Vec<ConflictRecord>,
) -> Result<(Vec<NettedExternalOrder>, Vec<InternalTransferLeg>), EngineError> {
    let mut groups: BTreeMap<NettingKey, Vec<&SleeveRawOrderIntent>> = BTreeMap::new();
    for intent in raw_intents {
        if intent.quantity <= Decimal::ZERO {
            continue;
        }
        let key = NettingKey {
            environment: intent.environment,
            account_id: intent.account_id.clone(),
            instrument_id: intent.instrument_id.clone(),
            currency: intent.currency,
        };
        groups.entry(key).or_default().push(intent);
    }

    let mut external_orders = Vec::new();
    let mut internal_transfers = Vec::new();
    let epoch =
        Timestamp::parse_rfc3339(ZERO_EPOCH_TIMESTAMP).map_err(|_| EngineError::InvalidOrder {
            reason: "internal epoch timestamp parse failure".to_string(),
        })?;

    for (key, intents) in groups {
        let Some(quote) = ctx.quotes.get(&key.instrument_id) else {
            continue;
        };

        let mut buys: Vec<(SleeveId, DecisionId, Decimal)> = Vec::new();
        let mut sells: Vec<(SleeveId, DecisionId, Decimal)> = Vec::new();
        for item in intents {
            match item.side {
                OrderSide::Buy => buys.push((
                    item.sleeve_id.clone(),
                    item.decision_id.clone(),
                    item.quantity,
                )),
                OrderSide::Sell => sells.push((
                    item.sleeve_id.clone(),
                    item.decision_id.clone(),
                    item.quantity,
                )),
            }
        }
        buys.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.cmp(&b.1)));
        sells.sort_by(|a, b| a.0.cmp(&b.0).then_with(|| a.1.cmp(&b.1)));

        let gross_buy: Decimal = buys.iter().try_fold(Decimal::ZERO, |acc, (_, _, q)| {
            acc.checked_add(*q).ok_or(EngineError::ArithmeticOverflow {
                context: "gross_buy",
            })
        })?;
        let gross_sell: Decimal = sells.iter().try_fold(Decimal::ZERO, |acc, (_, _, q)| {
            acc.checked_add(*q).ok_or(EngineError::ArithmeticOverflow {
                context: "gross_sell",
            })
        })?;

        if gross_buy > Decimal::ZERO && gross_sell > Decimal::ZERO {
            // Match sells (from) to buys (to) deterministically to form internal virtual transfers.
            let mut bi = 0usize;
            let mut si = 0usize;
            let mut affected = BTreeSet::new();
            let max_iters = buys.len().saturating_add(sells.len());
            for _ in 0..max_iters {
                if bi >= buys.len() || si >= sells.len() {
                    break;
                }
                let b_rem = buys[bi].2;
                let s_rem = sells[si].2;
                let matched = if b_rem < s_rem { b_rem } else { s_rem };
                if matched > Decimal::ZERO {
                    let saved_cost = estimate_pair_cost(quote, matched, epoch)?;
                    internal_transfers.push(InternalTransferLeg {
                        from_sleeve_id: sells[si].0.clone(),
                        to_sleeve_id: buys[bi].0.clone(),
                        environment: key.environment,
                        account_id: key.account_id.clone(),
                        instrument_id: key.instrument_id.clone(),
                        currency: key.currency,
                        quantity: matched,
                        reference_price: quote.quote_price,
                        estimated_cost_saved: saved_cost,
                    });
                    affected.insert(sells[si].0.clone());
                    affected.insert(buys[bi].0.clone());
                }
                buys[bi].2 =
                    buys[bi]
                        .2
                        .checked_sub(matched)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "net_buy_sub",
                        })?;
                sells[si].2 =
                    sells[si]
                        .2
                        .checked_sub(matched)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "net_sell_sub",
                        })?;
                if buys[bi].2 == Decimal::ZERO {
                    bi += 1;
                }
                if sells[si].2 == Decimal::ZERO {
                    si += 1;
                }
            }
            conflicts.push(ConflictRecord {
                conflict_id: format!(
                    "net:{}:{}:{}",
                    key.environment.as_str(),
                    key.account_id,
                    key.instrument_id
                ),
                kind: ConflictKind::OpposingIntentionNetted,
                precedence: PrecedenceLevel::DiscretionaryObjective,
                resolution: ConflictResolution::NettedInternally,
                affected_sleeves: affected.into_iter().collect(),
                instrument_id: Some(key.instrument_id.clone()),
                explanation: format!(
                    "netted compatible opposing intentions on {} within account {}",
                    key.instrument_id, key.account_id
                ),
            });
        } else if buys.len() > 1 || sells.len() > 1 {
            let affected: BTreeSet<SleeveId> = buys
                .iter()
                .chain(sells.iter())
                .map(|(s, _, _)| s.clone())
                .collect();
            conflicts.push(ConflictRecord {
                conflict_id: format!(
                    "merge:{}:{}:{}",
                    key.environment.as_str(),
                    key.account_id,
                    key.instrument_id
                ),
                kind: ConflictKind::OverlappingInstrumentMerged,
                precedence: PrecedenceLevel::DiscretionaryObjective,
                resolution: ConflictResolution::Merged,
                affected_sleeves: affected.into_iter().collect(),
                instrument_id: Some(key.instrument_id.clone()),
                explanation: format!(
                    "merged same-side sleeve intentions on {} within account {}",
                    key.instrument_id, key.account_id
                ),
            });
        }

        let rem_buy: Decimal = buys.iter().try_fold(Decimal::ZERO, |acc, (_, _, q)| {
            acc.checked_add(*q)
                .ok_or(EngineError::ArithmeticOverflow { context: "rem_buy" })
        })?;
        let rem_sell: Decimal = sells.iter().try_fold(Decimal::ZERO, |acc, (_, _, q)| {
            acc.checked_add(*q).ok_or(EngineError::ArithmeticOverflow {
                context: "rem_sell",
            })
        })?;

        let (side, net_qty, contributors_src) = if rem_buy > Decimal::ZERO {
            (OrderSide::Buy, rem_buy, buys)
        } else if rem_sell > Decimal::ZERO {
            (OrderSide::Sell, rem_sell, sells)
        } else {
            continue;
        };

        let first_sleeve = contributors_src[0].0.clone();
        let first_decision = contributors_src[0].1.clone();
        let req = OrderRequest {
            client_order_id: ClientOrderId::new(format!(
                "net_{}_{}",
                key.account_id.as_str(),
                key.instrument_id.as_str()
            ))?,
            environment: key.environment,
            account_id: key.account_id.clone(),
            sleeve_id: first_sleeve,
            decision_id: first_decision,
            instrument_id: key.instrument_id.clone(),
            symbol: quote.symbol.clone(),
            instrument_class: InstrumentClass::Etf,
            side,
            order_type: OrderType::Market,
            quantity: net_qty,
            limit_price: None,
            currency: key.currency,
            time_in_force: TimeInForce::Day,
            expected_price: quote.quote_price,
            max_slippage_bps: 50,
            depends_on: Vec::new(),
            submitted_at: epoch,
        };
        let estimated_cost = estimate_order_cost(
            &req,
            quote.quote_price,
            quote.adv_quantity,
            &quote.cost_model,
        )?;

        let contributing_sleeves = contributors_src
            .into_iter()
            .filter(|(_, _, q)| *q > Decimal::ZERO)
            .map(|(sleeve_id, decision_id, quantity)| SleeveContribution {
                sleeve_id,
                decision_id,
                quantity,
            })
            .collect();

        external_orders.push(NettedExternalOrder {
            environment: key.environment,
            account_id: key.account_id,
            instrument_id: key.instrument_id,
            symbol: quote.symbol.clone(),
            currency: key.currency,
            side,
            quantity: net_qty,
            reference_price: quote.quote_price,
            estimated_cost,
            contributing_sleeves,
        });
    }

    Ok((external_orders, internal_transfers))
}

/// Estimates combined buy + sell external order costs saved by internal netting.
fn estimate_pair_cost(
    quote: &MarketQuoteInput,
    quantity: Decimal,
    epoch: Timestamp,
) -> Result<Decimal, EngineError> {
    let buy_req = OrderRequest {
        client_order_id: ClientOrderId::new("net_saved_buy")?,
        environment: LedgerEnvironment::Simulated,
        account_id: LedgerAccountId::parse("acct_ref").map_err(|e| EngineError::InvalidOrder {
            reason: e.to_string(),
        })?,
        sleeve_id: SleeveId::parse("sleeve_ref").map_err(|e| EngineError::InvalidOrder {
            reason: e.to_string(),
        })?,
        decision_id: DecisionId::parse("dec_ref").map_err(|e| EngineError::InvalidOrder {
            reason: e.to_string(),
        })?,
        instrument_id: quote.instrument_id.clone(),
        symbol: quote.symbol.clone(),
        instrument_class: InstrumentClass::Etf,
        side: OrderSide::Buy,
        order_type: OrderType::Market,
        quantity,
        limit_price: None,
        currency: quote.currency,
        time_in_force: TimeInForce::Day,
        expected_price: quote.quote_price,
        max_slippage_bps: 50,
        depends_on: Vec::new(),
        submitted_at: epoch,
    };
    let mut sell_req = buy_req.clone();
    sell_req.side = OrderSide::Sell;
    let bc = estimate_order_cost(
        &buy_req,
        quote.quote_price,
        quote.adv_quantity,
        &quote.cost_model,
    )?;
    let sc = estimate_order_cost(
        &sell_req,
        quote.quote_price,
        quote.adv_quantity,
        &quote.cost_model,
    )?;
    bc.total_cost
        .checked_add(sc.total_cost)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "saved_cost_sum",
        })
}

struct PostTradeState {
    holdings: BTreeMap<InstrumentId, Decimal>,
    total_equity: Decimal,
    residual_drift_bps: u32,
    borrowing_shortfalls: Vec<(SleeveId, Decimal)>,
}

fn compute_post_trade_holdings(
    ctx: &ConsolidationContext<'_>,
    raw_intents: &[SleeveRawOrderIntent],
) -> Result<PostTradeState, EngineError> {
    let mut holdings: BTreeMap<InstrumentId, Decimal> = BTreeMap::new();
    let mut sleeve_cash: BTreeMap<SleeveId, Decimal> = BTreeMap::new();
    let mut total_cash = Decimal::ZERO;
    let bps_dec = Decimal::from(BPS_DIVISOR);

    for s in &ctx.admissible_sleeves {
        sleeve_cash.insert(s.sleeve_id.clone(), s.unreserved_cash);
        total_cash =
            total_cash
                .checked_add(s.unreserved_cash)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "post_trade_cash_init",
                })?;
        for (inst_id, qty) in &s.positions {
            let entry = holdings.entry(inst_id.clone()).or_insert(Decimal::ZERO);
            *entry = entry
                .checked_add(*qty)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "post_trade_pos_init",
                })?;
        }
    }

    for intent in raw_intents {
        let Some(quote) = ctx.quotes.get(&intent.instrument_id) else {
            continue;
        };
        let notional = intent.quantity.checked_mul(quote.quote_price).ok_or(
            EngineError::ArithmeticOverflow {
                context: "post_trade_notional",
            },
        )?;
        let entry = holdings
            .entry(intent.instrument_id.clone())
            .or_insert(Decimal::ZERO);
        let s_cash = sleeve_cash
            .entry(intent.sleeve_id.clone())
            .or_insert(Decimal::ZERO);
        match intent.side {
            OrderSide::Buy => {
                *entry =
                    entry
                        .checked_add(intent.quantity)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "post_trade_buy_qty",
                        })?;
                *s_cash = s_cash
                    .checked_sub(notional)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "post_trade_sleeve_buy_cash",
                    })?;
                total_cash =
                    total_cash
                        .checked_sub(notional)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "post_trade_buy_cash",
                        })?;
            }
            OrderSide::Sell => {
                *entry =
                    entry
                        .checked_sub(intent.quantity)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "post_trade_sell_qty",
                        })?;
                *s_cash = s_cash
                    .checked_add(notional)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "post_trade_sleeve_sell_cash",
                    })?;
                total_cash =
                    total_cash
                        .checked_add(notional)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "post_trade_sell_cash",
                        })?;
            }
        }
    }

    let borrowing_shortfalls: Vec<(SleeveId, Decimal)> = sleeve_cash
        .into_iter()
        .filter(|(_, c)| *c < Decimal::ZERO)
        .collect();

    // Never clamp negative post-trade cash to zero (do not fabricate equity/cash).
    let mut total_equity = total_cash;
    for (inst_id, qty) in &holdings {
        if *qty <= Decimal::ZERO {
            continue;
        }
        if let Some(quote) = ctx.quotes.get(inst_id) {
            let mv = qty
                .checked_mul(quote.quote_price)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "post_trade_equity_mv",
                })?;
            total_equity = total_equity
                .checked_add(mv)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "post_trade_equity_add",
                })?;
        }
    }

    // Compute residual drift (sum of |actual - target| / 2 across admissible sleeves).
    let mut aggregate_target_mv: BTreeMap<InstrumentId, Decimal> = BTreeMap::new();
    for s in &ctx.admissible_sleeves {
        let eq = sleeve_equity(s, &ctx.quotes)?;
        for t in &s.targets {
            let mv = eq
                .checked_mul(Decimal::from(t.target_weight_bps))
                .and_then(|v| v.checked_div(bps_dec))
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "residual_target_mv",
                })?;
            let entry = aggregate_target_mv
                .entry(t.instrument_id.clone())
                .or_insert(Decimal::ZERO);
            *entry = entry
                .checked_add(mv)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "residual_target_mv_add",
                })?;
        }
    }

    let mut abs_drift_sum = Decimal::ZERO;
    if total_equity > Decimal::ZERO {
        let all_keys: BTreeSet<&InstrumentId> =
            holdings.keys().chain(aggregate_target_mv.keys()).collect();
        for inst_id in all_keys {
            let cur_mv = holdings
                .get(inst_id)
                .copied()
                .unwrap_or(Decimal::ZERO)
                .checked_mul(
                    ctx.quotes
                        .get(inst_id)
                        .map_or(Decimal::ZERO, |q| q.quote_price),
                )
                .unwrap_or(Decimal::ZERO);
            let tgt_mv = aggregate_target_mv
                .get(inst_id)
                .copied()
                .unwrap_or(Decimal::ZERO);
            let diff_bps = cur_mv
                .checked_sub(tgt_mv)
                .unwrap_or(Decimal::ZERO)
                .abs()
                .checked_div(total_equity)
                .and_then(|v| v.checked_mul(bps_dec))
                .unwrap_or(Decimal::ZERO);
            abs_drift_sum = abs_drift_sum.checked_add(diff_bps).unwrap_or(abs_drift_sum);
        }
    }
    let residual_drift_bps = abs_drift_sum
        .checked_div(Decimal::from(2))
        .unwrap_or(Decimal::ZERO)
        .round_dp_with_strategy(0, RoundingStrategy::MidpointAwayFromZero)
        .to_string()
        .parse::<u32>()
        .map_err(|_| EngineError::ArithmeticOverflow {
            context: "residual_drift_bps",
        })?;

    Ok(PostTradeState {
        holdings,
        total_equity,
        residual_drift_bps,
        borrowing_shortfalls,
    })
}

fn evaluate_candidate(
    ctx: &ConsolidationContext<'_>,
    solver: &dyn RebalanceSolver,
    risk_model: &dyn RiskMetricModel,
) -> Result<CandidateEvaluation, EngineError> {
    let mut candidate_conflicts = Vec::new();
    let raw_intents = solver.generate_intents(ctx, &mut candidate_conflicts)?;

    let gross_order_count = raw_intents.len();
    let mut total_turnover = Decimal::ZERO;
    for intent in &raw_intents {
        if let Some(quote) = ctx.quotes.get(&intent.instrument_id) {
            let notional = intent.quantity.checked_mul(quote.quote_price).ok_or(
                EngineError::ArithmeticOverflow {
                    context: "turnover_notional",
                },
            )?;
            total_turnover =
                total_turnover
                    .checked_add(notional)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "turnover_sum",
                    })?;
        }
    }

    let ws_conflicts = detect_wash_sale_conflicts(ctx, &raw_intents);
    let has_wash_sale_conflict = !ws_conflicts.is_empty();
    candidate_conflicts.extend(ws_conflicts);

    let (netted_orders, internal_transfers) =
        net_compatible_orders(ctx, &raw_intents, &mut candidate_conflicts)?;

    let estimated_trading_cost = netted_orders
        .iter()
        .try_fold(Decimal::ZERO, |acc, o| {
            acc.checked_add(o.estimated_cost.total_cost)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "trading_cost_sum",
                })
        })?
        .round_dp_with_strategy(MONEY_SCALE_DP, RoundingStrategy::MidpointAwayFromZero);

    let tax = estimate_tax_for_sells(ctx, &raw_intents)?;
    let estimated_total_after_cost = estimated_trading_cost
        .checked_add(tax.estimated_tax_cost)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "total_after_cost",
        })?;

    let PostTradeState {
        holdings: post_holdings,
        total_equity,
        residual_drift_bps,
        borrowing_shortfalls,
    } = compute_post_trade_holdings(ctx, &raw_intents)?;
    let risk = risk_model.evaluate(ctx, &post_holdings, total_equity)?;

    let mut rejection_reasons = Vec::new();
    if has_wash_sale_conflict {
        rejection_reasons.push(RejectionReason {
            code: "wash_sale_conflict".to_string(),
            precedence: PrecedenceLevel::WashSale,
            explanation: "cross-strategy wash-sale conflict blocks candidate fail-closed"
                .to_string(),
        });
    }
    if solver.kind() != CandidateKind::DoNothing {
        if !ctx.request.limits.allow_implicit_borrowing && !borrowing_shortfalls.is_empty() {
            for (s_id, shortfall) in &borrowing_shortfalls {
                candidate_conflicts.push(ConflictRecord {
                    conflict_id: format!("borrow:{}:{:?}", s_id, solver.kind()),
                    kind: ConflictKind::ImplicitBorrowingDenied,
                    precedence: PrecedenceLevel::MandatoryPolicy,
                    resolution: ConflictResolution::RejectedFailClosed,
                    affected_sleeves: vec![s_id.clone()],
                    instrument_id: None,
                    explanation: format!(
                        "sleeve {s_id} post-trade cash {shortfall} violates no-implicit-borrowing policy"
                    ),
                });
            }
            rejection_reasons.push(RejectionReason {
                code: "implicit_borrowing_denied".to_string(),
                precedence: PrecedenceLevel::MandatoryPolicy,
                explanation: format!(
                    "{} sleeve(s) would incur negative post-trade cash without borrowing approval",
                    borrowing_shortfalls.len()
                ),
            });
        }
        for breach in &risk.breached_limits {
            rejection_reasons.push(RejectionReason {
                code: "hard_risk_limit_breached".to_string(),
                precedence: PrecedenceLevel::HardRisk,
                explanation: breach.clone(),
            });
        }
        if total_equity > Decimal::ZERO {
            let turnover_bps = total_turnover
                .checked_div(total_equity)
                .and_then(|v| v.checked_mul(Decimal::from(BPS_DIVISOR)))
                .unwrap_or(Decimal::MAX);
            if turnover_bps > Decimal::from(ctx.request.limits.max_turnover_bps) {
                rejection_reasons.push(RejectionReason {
                    code: "max_turnover_exceeded".to_string(),
                    precedence: PrecedenceLevel::HardRisk,
                    explanation: format!(
                        "turnover {} bps exceeds max_turnover_bps {}",
                        turnover_bps.round_dp(0),
                        ctx.request.limits.max_turnover_bps
                    ),
                });
            }
        }
    }

    let is_feasible = rejection_reasons.is_empty();

    Ok(CandidateEvaluation {
        candidate_kind: solver.kind(),
        solver_name: solver.name().to_string(),
        is_feasible,
        total_turnover_notional: total_turnover
            .round_dp_with_strategy(MONEY_SCALE_DP, RoundingStrategy::MidpointAwayFromZero),
        gross_order_count,
        net_external_order_count: netted_orders.len(),
        internal_transfer_count: internal_transfers.len(),
        estimated_trading_cost,
        estimated_tax_cost: tax.estimated_tax_cost,
        estimated_total_after_cost,
        residual_drift_bps,
        risk,
        tax,
        netted_orders,
        internal_transfers,
        conflicts: candidate_conflicts,
        rejection_reasons,
    })
}

/// Consolidates proposed sleeve intentions into a single deterministic, hash-pinned plan.
///
/// Enforces the 9-level conflict precedence, nets compatible same-(env, account, instrument,
/// currency) buy/sell orders into virtual internal transfers + residual external orders,
/// compares 4 built-in candidate solvers after trading and basic tax-lot costs, never relaxes
/// hard limits, and emits explicit rejection reasons for every non-selected candidate.
pub fn consolidate_intentions(
    request: &ConsolidationRequest,
) -> Result<ConsolidationResult, EngineError> {
    validate_request(request)?;

    // Canonicalize sleeve, target, tax lot, quote, risk, and correlation order for permutation invariance.
    let mut canonical_req = request.clone();
    for s in &mut canonical_req.sleeves {
        s.targets
            .sort_by(|a, b| a.instrument_id.cmp(&b.instrument_id));
        s.tax_lots.sort_by(|a, b| a.lot_id.cmp(&b.lot_id));
    }
    canonical_req
        .sleeves
        .sort_by(|a, b| a.sleeve_id.cmp(&b.sleeve_id));
    canonical_req
        .quotes
        .sort_by(|a, b| a.instrument_id.cmp(&b.instrument_id));
    canonical_req
        .risk_profiles
        .sort_by(|a, b| a.instrument_id.cmp(&b.instrument_id));
    for entry in &mut canonical_req.correlations {
        if entry.instrument_b < entry.instrument_a {
            std::mem::swap(&mut entry.instrument_a, &mut entry.instrument_b);
        }
    }
    canonical_req.correlations.sort_by(|a, b| {
        a.instrument_a
            .cmp(&b.instrument_a)
            .then_with(|| a.instrument_b.cmp(&b.instrument_b))
    });

    let input_bytes =
        serde_json::to_vec(&canonical_req).map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?;
    let input_hash = sha256_hex(&input_bytes).as_str().to_string();

    let quotes: BTreeMap<&InstrumentId, &MarketQuoteInput> = canonical_req
        .quotes
        .iter()
        .map(|q| (&q.instrument_id, q))
        .collect();
    let risk_profiles: BTreeMap<&InstrumentId, &AssetRiskProfile> = canonical_req
        .risk_profiles
        .iter()
        .map(|r| (&r.instrument_id, r))
        .collect();
    let mut correlations = BTreeMap::new();
    for entry in &canonical_req.correlations {
        let key = if entry.instrument_a < entry.instrument_b {
            (entry.instrument_a.clone(), entry.instrument_b.clone())
        } else {
            (entry.instrument_b.clone(), entry.instrument_a.clone())
        };
        correlations.insert(key, entry.correlation_bps);
    }

    let mut global_conflicts = Vec::new();
    let mut hard_blocked_sleeves = Vec::new();
    let mut admissible_sleeves = Vec::new();
    let mut warnings = Vec::new();

    for s in &canonical_req.sleeves {
        if s.compliance_blocked {
            hard_blocked_sleeves.push(s.sleeve_id.clone());
            global_conflicts.push(ConflictRecord {
                conflict_id: format!("compliance:{}", s.sleeve_id),
                kind: ConflictKind::ComplianceBlocked,
                precedence: PrecedenceLevel::Compliance,
                resolution: ConflictResolution::RejectedFailClosed,
                affected_sleeves: vec![s.sleeve_id.clone()],
                instrument_id: None,
                explanation: format!("sleeve {} blocked by compliance gate", s.sleeve_id),
            });
            continue;
        }
        if !s.capability_allowed {
            hard_blocked_sleeves.push(s.sleeve_id.clone());
            global_conflicts.push(ConflictRecord {
                conflict_id: format!("capability:{}", s.sleeve_id),
                kind: ConflictKind::CapabilityDenied,
                precedence: PrecedenceLevel::Capability,
                resolution: ConflictResolution::RejectedFailClosed,
                affected_sleeves: vec![s.sleeve_id.clone()],
                instrument_id: None,
                explanation: format!("sleeve {} denied by capability gate", s.sleeve_id),
            });
            continue;
        }
        if s.emergency_stopped {
            hard_blocked_sleeves.push(s.sleeve_id.clone());
            global_conflicts.push(ConflictRecord {
                conflict_id: format!("estop:{}", s.sleeve_id),
                kind: ConflictKind::EmergencyStop,
                precedence: PrecedenceLevel::EmergencyStop,
                resolution: ConflictResolution::RejectedFailClosed,
                affected_sleeves: vec![s.sleeve_id.clone()],
                instrument_id: None,
                explanation: format!("sleeve {} halted by emergency stop", s.sleeve_id),
            });
            continue;
        }
        if s.reserved_cash > Decimal::ZERO || s.is_withdrawal {
            warnings.push(format!(
                "sleeve {} preserves reserved cash / withdrawal instruction ({})",
                s.sleeve_id, s.reserved_cash
            ));
        }
        admissible_sleeves.push(s);
    }

    let ctx = ConsolidationContext {
        request: &canonical_req,
        quotes,
        risk_profiles,
        correlations,
        admissible_sleeves,
    };

    let solvers: Vec<Box<dyn RebalanceSolver>> = vec![
        Box::new(DoNothingSolver),
        Box::new(CashOnlyDepositSolver),
        Box::new(DriftBandMinimalTurnoverSolver),
        Box::new(FullRebalanceSolver),
    ];
    let risk_model = ParametricRiskStub;

    let mut evaluations = Vec::with_capacity(solvers.len());
    for solver in &solvers {
        let eval = evaluate_candidate(&ctx, solver.as_ref(), &risk_model)?;
        evaluations.push(eval);
    }

    // Collect netting/conflict records across candidates into top-level audit list.
    for ev in &evaluations {
        for c in &ev.conflicts {
            if !global_conflicts
                .iter()
                .any(|g| g.conflict_id == c.conflict_id)
            {
                global_conflicts.push(c.clone());
            }
        }
    }
    global_conflicts.sort_by(|a, b| {
        a.precedence
            .cmp(&b.precedence)
            .then_with(|| a.conflict_id.cmp(&b.conflict_id))
    });

    // Rank strictly among feasible candidates: lowest after-cost total, then lowest residual drift,
    // then lowest turnover, then deterministic CandidateKind order.
    let mut feasible_indices: Vec<usize> = evaluations
        .iter()
        .enumerate()
        .filter(|(_, e)| e.is_feasible)
        .map(|(idx, _)| idx)
        .collect();

    let deposit_mode = canonical_req.limits.cash_only
        && canonical_req
            .sleeves
            .iter()
            .any(|sleeve| sleeve.deposit_budget.is_some());
    if deposit_mode {
        // M11a must execute the budgeted allocator, not let the general objective
        // prefer do-nothing or a full-rebalance candidate that bypasses this cap.
        let selected_deposit_idx = evaluations
            .iter()
            .position(|evaluation| {
                evaluation.candidate_kind == CandidateKind::CashOnlyDeposit
                    && evaluation.is_feasible
                    && !evaluation.netted_orders.is_empty()
            })
            .or_else(|| {
                evaluations
                    .iter()
                    .position(|evaluation| evaluation.candidate_kind == CandidateKind::DoNothing)
            });
        feasible_indices = selected_deposit_idx.into_iter().collect();
    }

    if feasible_indices.is_empty() {
        // Guaranteed fallback: explicit DoNothing is always selectable fail-closed.
        let do_nothing_idx = evaluations
            .iter()
            .position(|e| e.candidate_kind == CandidateKind::DoNothing)
            .unwrap_or(0);
        feasible_indices.push(do_nothing_idx);
    }

    feasible_indices.sort_by(|&a, &b| {
        let ea = &evaluations[a];
        let eb = &evaluations[b];
        ea.estimated_total_after_cost
            .cmp(&eb.estimated_total_after_cost)
            .then_with(|| ea.residual_drift_bps.cmp(&eb.residual_drift_bps))
            .then_with(|| ea.total_turnover_notional.cmp(&eb.total_turnover_notional))
            .then_with(|| ea.candidate_kind.cmp(&eb.candidate_kind))
    });

    let winner_idx = feasible_indices[0];
    let mut selected = None;
    let mut rejected_candidates = Vec::new();
    for (idx, mut ev) in evaluations.into_iter().enumerate() {
        if idx == winner_idx {
            selected = Some(ev);
        } else {
            if ev.is_feasible {
                ev.rejection_reasons.push(RejectionReason {
                    code: "suboptimal_after_cost".to_string(),
                    precedence: PrecedenceLevel::DiscretionaryObjective,
                    explanation: "feasible candidate ranked below selected after-cost winner"
                        .to_string(),
                });
            }
            rejected_candidates.push(ev);
        }
    }

    let selected = selected.ok_or(EngineError::InvalidOrder {
        reason: "no candidate available after evaluation".to_string(),
    })?;
    let selected_candidate = selected.candidate_kind;

    let plan_bytes =
        serde_json::to_vec(&(&input_hash, &selected_candidate, &selected)).map_err(|e| {
            EngineError::SerializationError {
                reason: e.to_string(),
            }
        })?;
    let plan_hash = sha256_hex(&plan_bytes).as_str().to_string();

    Ok(ConsolidationResult {
        schema_version: CONSOLIDATION_SCHEMA_VERSION.to_string(),
        consolidation_id: canonical_req.consolidation_id,
        input_hash,
        plan_hash,
        selected_candidate,
        selected,
        rejected_candidates,
        conflicts: global_conflicts,
        hard_blocked_sleeves,
        warnings,
    })
}
