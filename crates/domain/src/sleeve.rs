//! Logical portfolio hierarchy (`Owner -> Portfolio -> Strategy Sleeve -> Strategy Instance`),
//! hidden 100% single-sleeve default, separate capital vs. risk budgets, and 26 explicit
//! grouped sleeve configuration parameters.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use serde::{Deserialize, Serialize};

use crate::capability::{
    CapabilityDeclaration, ExecutionFeature, ExecutionMode, InstrumentClass, MarketDataCapability,
    RiskModelKind,
};
use crate::identity::{
    AccountId, ContentHash, OwnerId, PortfolioId, RulePackId, SleeveId, StrategyId,
    StrategyInstanceId, sha256_hex,
};
use crate::snapshot::Weight;
use crate::units::{CurrencyCode, FixedDecimal};

/// Validation error returned when constructing sleeve hierarchy or config objects.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SleeveError {
    EmptyField {
        field: &'static str,
    },
    InvalidParameter {
        field: &'static str,
        reason: String,
    },
    LeverageRequiresBorrowing {
        max_leverage_bps: u32,
    },
    DuplicateSleeve {
        sleeve_id: SleeveId,
    },
    DuplicateInstance {
        instance_id: StrategyInstanceId,
    },
    MismatchedPortfolio {
        expected: PortfolioId,
        actual: PortfolioId,
    },
    MismatchedSleeve {
        expected: SleeveId,
        actual: SleeveId,
    },
    TotalCapitalWeightExceeded {
        total: String,
    },
    HiddenDefaultInvariant(String),
    Serialization(String),
}

impl fmt::Display for SleeveError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyField { field } => write!(f, "field {field} must not be empty"),
            Self::InvalidParameter { field, reason } => {
                write!(f, "invalid parameter {field}: {reason}")
            }
            Self::LeverageRequiresBorrowing { max_leverage_bps } => write!(
                f,
                "max leverage {max_leverage_bps} bps exceeds 10000 bps while allow_borrowing is false"
            ),
            Self::DuplicateSleeve { sleeve_id } => {
                write!(f, "duplicate sleeve {sleeve_id} in portfolio")
            }
            Self::DuplicateInstance { instance_id } => {
                write!(f, "duplicate strategy instance {instance_id} in sleeve")
            }
            Self::MismatchedPortfolio { expected, actual } => write!(
                f,
                "sleeve portfolio_id {actual} does not match parent portfolio {expected}"
            ),
            Self::MismatchedSleeve { expected, actual } => write!(
                f,
                "instance sleeve_id {actual} does not match parent sleeve {expected}"
            ),
            Self::TotalCapitalWeightExceeded { total } => {
                write!(f, "sum of sleeve capital weights {total} exceeds 1.0")
            }
            Self::HiddenDefaultInvariant(reason) => {
                write!(
                    f,
                    "hidden single-sleeve default invariant violated: {reason}"
                )
            }
            Self::Serialization(reason) => write!(f, "serialization error: {reason}"),
        }
    }
}

impl std::error::Error for SleeveError {}

/// Execution / signal cadence options.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum Cadence {
    Manual,
    Daily,
    Weekly,
    Monthly,
    Quarterly,
    Annual,
}

/// Tax-awareness mode for sleeve execution planning.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TaxAwarenessMode {
    TaxAgnostic,
    TaxAware,
    TaxLossHarvesting,
}

/// Approval policy controlling human sign-off requirements.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ApprovalPolicy {
    ManualRequired,
    AutoWithinBounds,
    Blocked,
}

/// Group 1 (params 1-3): Sleeve risk bounds.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RiskConfig {
    pub max_volatility_bps: u32,
    pub max_drawdown_bps: u32,
    pub max_var_bps: u32,
}

/// Group 2 (params 4-5): Gross and net exposure caps.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ExposureConfig {
    pub max_gross_exposure_bps: u32,
    pub max_net_exposure_bps: u32,
}

/// Group 3 (params 6-7): Single-instrument and sector concentration limits.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ConcentrationConfig {
    pub max_single_instrument_bps: u32,
    pub max_sector_bps: u32,
}

/// Group 4 (params 8-9): Liquidity thresholds.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LiquidityConfig {
    pub min_adv_coverage_bps: u32,
    pub max_illiquid_bps: u32,
}

/// Group 5 (params 10-12): Leverage, shorting, and borrowing controls.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct LeverageAndShortingConfig {
    pub max_leverage_bps: u32,
    pub allow_shorting: bool,
    pub allow_borrowing: bool,
}

/// Group 6 (params 13-14): Cash reserve and sweep controls.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CashConfig {
    pub min_cash_reserve_bps: u32,
    pub cash_sweep_enabled: bool,
}

/// Group 7 (params 15-17): Signal and execution schedule.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ScheduleConfig {
    pub signal_cadence: Cadence,
    pub execution_cadence: Cadence,
    pub rebalance_window_utc_hour: u8,
}

/// Group 8 (params 18-19): Drift and minimum trade notional bands.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct DriftConfig {
    pub drift_threshold_bps: u32,
    pub min_trade_notional_bps: u32,
}

/// Group 9 (params 20-22): Turnover, cost model, and tax awareness.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CostAndTaxConfig {
    pub max_turnover_annual_bps: u32,
    pub cost_model_id: String,
    pub tax_awareness_mode: TaxAwarenessMode,
}

/// Group 10 (param 23): Benchmark identifier.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BenchmarkConfig {
    pub benchmark_id: String,
}

/// Group 11 (params 24-26): Compute budget, emergency shutdown, and approval policy.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct GovernanceConfig {
    pub compute_budget_ms: u64,
    pub emergency_shutdown: bool,
    pub approval_policy: ApprovalPolicy,
}

/// 26 independent sleeve configuration parameters grouped into 11 cohesive sub-structs.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SleeveConfig {
    pub risk: RiskConfig,
    pub exposure: ExposureConfig,
    pub concentration: ConcentrationConfig,
    pub liquidity: LiquidityConfig,
    pub leverage_and_shorting: LeverageAndShortingConfig,
    pub cash: CashConfig,
    pub schedule: ScheduleConfig,
    pub drift: DriftConfig,
    pub cost_and_tax: CostAndTaxConfig,
    pub benchmark: BenchmarkConfig,
    pub governance: GovernanceConfig,
}

impl SleeveConfig {
    /// Conservative long-only passive default suitable for the hidden 100% single-sleeve portfolio.
    pub fn passive_default() -> Self {
        Self {
            risk: RiskConfig {
                max_volatility_bps: 2000,
                max_drawdown_bps: 3500,
                max_var_bps: 1500,
            },
            exposure: ExposureConfig {
                max_gross_exposure_bps: 10_000,
                max_net_exposure_bps: 10_000,
            },
            concentration: ConcentrationConfig {
                max_single_instrument_bps: 10_000,
                max_sector_bps: 10_000,
            },
            liquidity: LiquidityConfig {
                min_adv_coverage_bps: 500,
                max_illiquid_bps: 0,
            },
            leverage_and_shorting: LeverageAndShortingConfig {
                max_leverage_bps: 10_000,
                allow_shorting: false,
                allow_borrowing: false,
            },
            cash: CashConfig {
                min_cash_reserve_bps: 0,
                cash_sweep_enabled: false,
            },
            schedule: ScheduleConfig {
                signal_cadence: Cadence::Monthly,
                execution_cadence: Cadence::Monthly,
                rebalance_window_utc_hour: 15,
            },
            drift: DriftConfig {
                drift_threshold_bps: 500,
                min_trade_notional_bps: 25,
            },
            cost_and_tax: CostAndTaxConfig {
                max_turnover_annual_bps: 2500,
                cost_model_id: "default_synth".to_string(),
                tax_awareness_mode: TaxAwarenessMode::TaxAware,
            },
            benchmark: BenchmarkConfig {
                benchmark_id: "none".to_string(),
            },
            governance: GovernanceConfig {
                compute_budget_ms: 5000,
                emergency_shutdown: false,
                approval_policy: ApprovalPolicy::ManualRequired,
            },
        }
    }

    /// Validates all 26 configuration parameters fail-closed.
    pub fn validate(&self) -> Result<(), SleeveError> {
        if self.risk.max_drawdown_bps > 10_000 {
            return Err(SleeveError::InvalidParameter {
                field: "risk.max_drawdown_bps",
                reason: "must be <= 10000".to_string(),
            });
        }
        if self.concentration.max_single_instrument_bps > 10_000 {
            return Err(SleeveError::InvalidParameter {
                field: "concentration.max_single_instrument_bps",
                reason: "must be <= 10000".to_string(),
            });
        }
        if self.concentration.max_sector_bps > 10_000 {
            return Err(SleeveError::InvalidParameter {
                field: "concentration.max_sector_bps",
                reason: "must be <= 10000".to_string(),
            });
        }
        if self.liquidity.max_illiquid_bps > 10_000 {
            return Err(SleeveError::InvalidParameter {
                field: "liquidity.max_illiquid_bps",
                reason: "must be <= 10000".to_string(),
            });
        }
        if !self.leverage_and_shorting.allow_borrowing
            && self.leverage_and_shorting.max_leverage_bps > 10_000
        {
            return Err(SleeveError::LeverageRequiresBorrowing {
                max_leverage_bps: self.leverage_and_shorting.max_leverage_bps,
            });
        }
        if self.exposure.max_gross_exposure_bps > self.leverage_and_shorting.max_leverage_bps {
            return Err(SleeveError::InvalidParameter {
                field: "exposure.max_gross_exposure_bps",
                reason: "cannot exceed leverage_and_shorting.max_leverage_bps".to_string(),
            });
        }
        if self.exposure.max_net_exposure_bps > self.exposure.max_gross_exposure_bps {
            return Err(SleeveError::InvalidParameter {
                field: "exposure.max_net_exposure_bps",
                reason: "cannot exceed exposure.max_gross_exposure_bps".to_string(),
            });
        }
        if self.cash.min_cash_reserve_bps > 10_000 {
            return Err(SleeveError::InvalidParameter {
                field: "cash.min_cash_reserve_bps",
                reason: "must be <= 10000".to_string(),
            });
        }
        if self.schedule.rebalance_window_utc_hour > 23 {
            return Err(SleeveError::InvalidParameter {
                field: "schedule.rebalance_window_utc_hour",
                reason: "must be in 0..=23".to_string(),
            });
        }
        if self.drift.drift_threshold_bps > 10_000 {
            return Err(SleeveError::InvalidParameter {
                field: "drift.drift_threshold_bps",
                reason: "must be <= 10000".to_string(),
            });
        }
        if self.cost_and_tax.cost_model_id.trim().is_empty() {
            return Err(SleeveError::EmptyField {
                field: "cost_and_tax.cost_model_id",
            });
        }
        if self.benchmark.benchmark_id.trim().is_empty() {
            return Err(SleeveError::EmptyField {
                field: "benchmark.benchmark_id",
            });
        }
        if self.governance.compute_budget_ms == 0 {
            return Err(SleeveError::InvalidParameter {
                field: "governance.compute_budget_ms",
                reason: "must be > 0".to_string(),
            });
        }
        Ok(())
    }
}

/// Capital allocation budget for a sleeve (strictly separated from [`RiskBudget`], Q607).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CapitalBudget {
    pub allocation_weight: Weight,
    pub max_capital_fraction: Weight,
    pub min_cash_buffer: Weight,
}

impl CapitalBudget {
    /// Constructs a validated capital budget.
    pub fn new(
        allocation_weight: Weight,
        max_capital_fraction: Weight,
        min_cash_buffer: Weight,
    ) -> Result<Self, SleeveError> {
        let budget = Self {
            allocation_weight,
            max_capital_fraction,
            min_cash_buffer,
        };
        budget.validate()?;
        Ok(budget)
    }

    /// Validates that `allocation_weight <= max_capital_fraction` with matching scales.
    pub fn validate(&self) -> Result<(), SleeveError> {
        let ord = self
            .allocation_weight
            .value()
            .checked_cmp(self.max_capital_fraction.value())
            .map_err(|e| SleeveError::InvalidParameter {
                field: "capital_budget.allocation_weight",
                reason: e.to_string(),
            })?;
        if ord == std::cmp::Ordering::Greater {
            return Err(SleeveError::InvalidParameter {
                field: "capital_budget.allocation_weight",
                reason: "cannot exceed max_capital_fraction".to_string(),
            });
        }
        Ok(())
    }
}

/// Independent risk budget for a sleeve (Q607).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RiskBudget {
    pub max_volatility_bps: u32,
    pub max_drawdown_bps: u32,
    pub max_var_bps: u32,
    pub max_gross_leverage_bps: u32,
    pub max_net_exposure_bps: u32,
    pub allow_borrowing: bool,
}

impl RiskBudget {
    /// Constructs a validated risk budget. Rejects leverage > 10000 bps without borrowing.
    pub fn new(
        max_volatility_bps: u32,
        max_drawdown_bps: u32,
        max_var_bps: u32,
        max_gross_leverage_bps: u32,
        max_net_exposure_bps: u32,
        allow_borrowing: bool,
    ) -> Result<Self, SleeveError> {
        let rb = Self {
            max_volatility_bps,
            max_drawdown_bps,
            max_var_bps,
            max_gross_leverage_bps,
            max_net_exposure_bps,
            allow_borrowing,
        };
        rb.validate()?;
        Ok(rb)
    }

    /// Conservative unlevered default risk budget.
    pub fn passive_default() -> Self {
        Self {
            max_volatility_bps: 2000,
            max_drawdown_bps: 3500,
            max_var_bps: 1500,
            max_gross_leverage_bps: 10_000,
            max_net_exposure_bps: 10_000,
            allow_borrowing: false,
        }
    }

    /// Validates risk budget invariants independently of capital allocation size.
    pub fn validate(&self) -> Result<(), SleeveError> {
        if !self.allow_borrowing && self.max_gross_leverage_bps > 10_000 {
            return Err(SleeveError::LeverageRequiresBorrowing {
                max_leverage_bps: self.max_gross_leverage_bps,
            });
        }
        if self.max_drawdown_bps > 10_000 {
            return Err(SleeveError::InvalidParameter {
                field: "risk_budget.max_drawdown_bps",
                reason: "must be <= 10000".to_string(),
            });
        }
        if self.max_net_exposure_bps > self.max_gross_leverage_bps {
            return Err(SleeveError::InvalidParameter {
                field: "risk_budget.max_net_exposure_bps",
                reason: "cannot exceed max_gross_leverage_bps".to_string(),
            });
        }
        Ok(())
    }
}

/// Top-level portfolio owner.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Owner {
    owner_id: OwnerId,
    label: String,
}

impl Owner {
    pub fn new(owner_id: OwnerId, label: &str) -> Result<Self, SleeveError> {
        let trimmed = label.trim();
        if trimmed.is_empty() {
            return Err(SleeveError::EmptyField { field: "label" });
        }
        Ok(Self {
            owner_id,
            label: trimmed.to_owned(),
        })
    }

    pub fn owner_id(&self) -> &OwnerId {
        &self.owner_id
    }

    pub fn label(&self) -> &str {
        &self.label
    }
}

/// Immutable strategy instance running inside a logical [`StrategySleeve`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StrategyInstance {
    instance_id: StrategyInstanceId,
    sleeve_id: SleeveId,
    strategy_id: StrategyId,
    model_version: String,
    dsl_hash: ContentHash,
    rule_pack_hashes: BTreeMap<RulePackId, ContentHash>,
    capabilities: CapabilityDeclaration,
    execution_mode: ExecutionMode,
}

impl StrategyInstance {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        instance_id: StrategyInstanceId,
        sleeve_id: SleeveId,
        strategy_id: StrategyId,
        model_version: &str,
        dsl_hash: ContentHash,
        rule_pack_hashes: BTreeMap<RulePackId, ContentHash>,
        capabilities: CapabilityDeclaration,
        execution_mode: ExecutionMode,
    ) -> Result<Self, SleeveError> {
        if model_version.trim().is_empty() {
            return Err(SleeveError::EmptyField {
                field: "model_version",
            });
        }
        Ok(Self {
            instance_id,
            sleeve_id,
            strategy_id,
            model_version: model_version.trim().to_owned(),
            dsl_hash,
            rule_pack_hashes,
            capabilities,
            execution_mode,
        })
    }

    pub fn instance_id(&self) -> &StrategyInstanceId {
        &self.instance_id
    }

    pub fn sleeve_id(&self) -> &SleeveId {
        &self.sleeve_id
    }

    pub fn strategy_id(&self) -> &StrategyId {
        &self.strategy_id
    }

    pub fn model_version(&self) -> &str {
        &self.model_version
    }

    pub fn dsl_hash(&self) -> &ContentHash {
        &self.dsl_hash
    }

    pub fn rule_pack_hashes(&self) -> &BTreeMap<RulePackId, ContentHash> {
        &self.rule_pack_hashes
    }

    pub fn capabilities(&self) -> &CapabilityDeclaration {
        &self.capabilities
    }

    pub fn execution_mode(&self) -> ExecutionMode {
        self.execution_mode
    }
}

/// Logical strategy sleeve decoupled from physical brokerage accounts (Q604-Q609).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StrategySleeve {
    sleeve_id: SleeveId,
    portfolio_id: PortfolioId,
    is_hidden_default: bool,
    capital_budget: CapitalBudget,
    risk_budget: RiskBudget,
    config: SleeveConfig,
    account_bindings: BTreeSet<AccountId>,
    instances: Vec<StrategyInstance>,
}

impl StrategySleeve {
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        sleeve_id: SleeveId,
        portfolio_id: PortfolioId,
        is_hidden_default: bool,
        capital_budget: CapitalBudget,
        risk_budget: RiskBudget,
        config: SleeveConfig,
        account_bindings: BTreeSet<AccountId>,
        instances: Vec<StrategyInstance>,
    ) -> Result<Self, SleeveError> {
        capital_budget.validate()?;
        risk_budget.validate()?;
        config.validate()?;
        let mut seen = BTreeSet::new();
        for inst in &instances {
            if inst.sleeve_id() != &sleeve_id {
                return Err(SleeveError::MismatchedSleeve {
                    expected: sleeve_id,
                    actual: inst.sleeve_id().clone(),
                });
            }
            if !seen.insert(inst.instance_id().clone()) {
                return Err(SleeveError::DuplicateInstance {
                    instance_id: inst.instance_id().clone(),
                });
            }
        }
        Ok(Self {
            sleeve_id,
            portfolio_id,
            is_hidden_default,
            capital_budget,
            risk_budget,
            config,
            account_bindings,
            instances,
        })
    }

    pub fn sleeve_id(&self) -> &SleeveId {
        &self.sleeve_id
    }

    pub fn portfolio_id(&self) -> &PortfolioId {
        &self.portfolio_id
    }

    pub fn is_hidden_default(&self) -> bool {
        self.is_hidden_default
    }

    pub fn capital_budget(&self) -> &CapitalBudget {
        &self.capital_budget
    }

    pub fn risk_budget(&self) -> &RiskBudget {
        &self.risk_budget
    }

    pub fn config(&self) -> &SleeveConfig {
        &self.config
    }

    pub fn account_bindings(&self) -> &BTreeSet<AccountId> {
        &self.account_bindings
    }

    pub fn instances(&self) -> &[StrategyInstance] {
        &self.instances
    }
}

/// Top-level logical portfolio aggregate (`Owner -> Portfolio -> Strategy Sleeve -> Strategy Instance`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Portfolio {
    portfolio_id: PortfolioId,
    owner_id: OwnerId,
    base_currency: CurrencyCode,
    hidden_default_mode: bool,
    sleeves: Vec<StrategySleeve>,
}

impl Portfolio {
    /// Constructs a validated portfolio enforcing unique IDs, matching parent links,
    /// and total capital allocation weight <= 1.0 (or == 1.0 when `require_full_allocation`).
    pub fn new(
        portfolio_id: PortfolioId,
        owner_id: OwnerId,
        base_currency: CurrencyCode,
        sleeves: Vec<StrategySleeve>,
        hidden_default_mode: bool,
        require_full_allocation: bool,
    ) -> Result<Self, SleeveError> {
        let mut seen = BTreeSet::new();
        let common_scale = sleeves
            .first()
            .map_or(4, |s| s.capital_budget().allocation_weight.scale());
        let mut total =
            FixedDecimal::zero(common_scale).map_err(|e| SleeveError::InvalidParameter {
                field: "capital_budget.allocation_weight",
                reason: e.to_string(),
            })?;
        for sleeve in &sleeves {
            if sleeve.portfolio_id() != &portfolio_id {
                return Err(SleeveError::MismatchedPortfolio {
                    expected: portfolio_id,
                    actual: sleeve.portfolio_id().clone(),
                });
            }
            if !seen.insert(sleeve.sleeve_id().clone()) {
                return Err(SleeveError::DuplicateSleeve {
                    sleeve_id: sleeve.sleeve_id().clone(),
                });
            }
            sleeve.capital_budget().validate()?;
            sleeve.risk_budget().validate()?;
            sleeve.config().validate()?;
            let mut seen_instances = BTreeSet::new();
            for inst in sleeve.instances() {
                if inst.sleeve_id() != sleeve.sleeve_id() {
                    return Err(SleeveError::MismatchedSleeve {
                        expected: sleeve.sleeve_id().clone(),
                        actual: inst.sleeve_id().clone(),
                    });
                }
                if !seen_instances.insert(inst.instance_id().clone()) {
                    return Err(SleeveError::DuplicateInstance {
                        instance_id: inst.instance_id().clone(),
                    });
                }
                if inst.model_version().trim().is_empty() {
                    return Err(SleeveError::EmptyField {
                        field: "model_version",
                    });
                }
            }
            total = total
                .checked_add(sleeve.capital_budget().allocation_weight.value())
                .map_err(|e| SleeveError::InvalidParameter {
                    field: "capital_budget.allocation_weight",
                    reason: e.to_string(),
                })?;
        }
        let one = FixedDecimal::one(common_scale).map_err(|e| SleeveError::InvalidParameter {
            field: "capital_budget.allocation_weight",
            reason: e.to_string(),
        })?;
        let cmp = total
            .checked_cmp(&one)
            .map_err(|e| SleeveError::InvalidParameter {
                field: "capital_budget.allocation_weight",
                reason: e.to_string(),
            })?;
        if cmp == std::cmp::Ordering::Greater {
            return Err(SleeveError::TotalCapitalWeightExceeded {
                total: total.to_decimal_string(),
            });
        }
        if require_full_allocation && cmp != std::cmp::Ordering::Equal {
            return Err(SleeveError::InvalidParameter {
                field: "capital_budget.allocation_weight",
                reason: format!(
                    "expected total weight 1.0000, got {}",
                    total.to_decimal_string()
                ),
            });
        }
        if hidden_default_mode
            && (sleeves.len() != 1
                || !sleeves[0].is_hidden_default()
                || cmp != std::cmp::Ordering::Equal)
        {
            return Err(SleeveError::HiddenDefaultInvariant(
                "hidden_default_mode requires exactly one hidden sleeve with 100% capital"
                    .to_string(),
            ));
        }
        Ok(Self {
            portfolio_id,
            owner_id,
            base_currency,
            hidden_default_mode,
            sleeves,
        })
    }

    /// Creates a hidden 100%-capital single-sleeve default portfolio (Q605).
    pub fn single_passive_default(
        portfolio_id: PortfolioId,
        owner_id: OwnerId,
        base_currency: CurrencyCode,
        sleeve_id: SleeveId,
        instance_id: StrategyInstanceId,
        strategy_id: StrategyId,
        dsl_hash: ContentHash,
    ) -> Result<Self, SleeveError> {
        let caps = CapabilityDeclaration {
            required_instruments: BTreeSet::from([
                InstrumentClass::Etf,
                InstrumentClass::CashEquivalent,
            ]),
            required_market_data: BTreeSet::from([MarketDataCapability::EndOfDayPrices]),
            required_execution_features: BTreeSet::from([ExecutionFeature::MarketOrders]),
            required_risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
            allowed_execution_modes: BTreeSet::from([
                ExecutionMode::Disabled,
                ExecutionMode::Backtest,
                ExecutionMode::Replay,
                ExecutionMode::LocalSimulation,
            ]),
        };
        let inst = StrategyInstance::new(
            instance_id,
            sleeve_id.clone(),
            strategy_id,
            "0.1.0",
            dsl_hash,
            BTreeMap::new(),
            caps,
            ExecutionMode::Disabled,
        )?;
        let cap = CapitalBudget::new(
            Weight::parse("1.0000", 4).map_err(|e| SleeveError::InvalidParameter {
                field: "capital_budget.allocation_weight",
                reason: e.to_string(),
            })?,
            Weight::parse("1.0000", 4).map_err(|e| SleeveError::InvalidParameter {
                field: "capital_budget.max_capital_fraction",
                reason: e.to_string(),
            })?,
            Weight::parse("0.0000", 4).map_err(|e| SleeveError::InvalidParameter {
                field: "capital_budget.min_cash_buffer",
                reason: e.to_string(),
            })?,
        )?;
        let sleeve = StrategySleeve::new(
            sleeve_id,
            portfolio_id.clone(),
            true,
            cap,
            RiskBudget::passive_default(),
            SleeveConfig::passive_default(),
            BTreeSet::new(),
            vec![inst],
        )?;
        Self::new(
            portfolio_id,
            owner_id,
            base_currency,
            vec![sleeve],
            true,
            true,
        )
    }

    pub fn portfolio_id(&self) -> &PortfolioId {
        &self.portfolio_id
    }

    pub fn owner_id(&self) -> &OwnerId {
        &self.owner_id
    }

    pub fn base_currency(&self) -> CurrencyCode {
        self.base_currency
    }

    pub fn hidden_default_mode(&self) -> bool {
        self.hidden_default_mode
    }

    pub fn sleeves(&self) -> &[StrategySleeve] {
        &self.sleeves
    }

    pub fn account_bindings_empty(&self) -> bool {
        self.sleeves.iter().all(|s| s.account_bindings().is_empty())
    }

    /// Re-validates all nested invariants after deserialization.
    pub fn validate(&self) -> Result<(), SleeveError> {
        Self::new(
            self.portfolio_id.clone(),
            self.owner_id.clone(),
            self.base_currency,
            self.sleeves.clone(),
            self.hidden_default_mode,
            self.hidden_default_mode,
        )?;
        Ok(())
    }

    /// Deterministic canonical JSON representation.
    pub fn canonical_json(&self) -> Result<String, SleeveError> {
        serde_json::to_string(self).map_err(|e| SleeveError::Serialization(e.to_string()))
    }

    /// SHA-256 content hash over the canonical JSON encoding.
    pub fn content_hash(&self) -> Result<ContentHash, SleeveError> {
        Ok(sha256_hex(self.canonical_json()?.as_bytes()))
    }
}
