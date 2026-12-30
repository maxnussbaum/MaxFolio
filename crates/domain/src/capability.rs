//! Capability declarations, 10 execution modes, and fail-closed validation.

use std::collections::BTreeSet;
use std::fmt;

use serde::{Deserialize, Serialize};

/// The 10 independent execution modes defined in `docs/ARCHITECTURE.md`.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionMode {
    Disabled,
    Backtest,
    Replay,
    Research,
    LocalSimulation,
    BrokerPaper,
    LiveShadow,
    RecommendationOnly,
    ApprovalLive,
    AutomatedLive,
}

impl ExecutionMode {
    /// Returns true if this mode is strictly non-live (no real brokerage execution authority).
    pub fn is_non_live(self) -> bool {
        matches!(
            self,
            Self::Disabled
                | Self::Backtest
                | Self::Replay
                | Self::Research
                | Self::LocalSimulation
                | Self::BrokerPaper
                | Self::LiveShadow
        )
    }
}

/// Capability-driven instrument classes (Q637). Data enum only; no speculative derivatives code.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum InstrumentClass {
    Etf,
    Equity,
    CashEquivalent,
    FixedIncome,
    MutualFund,
    Option,
    Future,
    OtherApproved,
}

impl InstrumentClass {
    /// Returns true if this instrument class represents a derivative requiring research-only gating initially (Q635).
    pub fn is_derivative(self) -> bool {
        matches!(self, Self::Option | Self::Future)
    }
}

/// ETF wrapper risk/structure traits that must never be assumed equivalent to plain-vanilla ETFs (Q636).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EtfWrapperTrait {
    Leveraged,
    Inverse,
    Volatility,
    DerivativeLinked,
    LowLiquidity,
    ComplexStructured,
}

/// Explicit attestation profile for an ETF wrapper symbol (Q636).
/// Missing or `false` verification flags fail closed.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EtfWrapperProfile {
    pub symbol: String,
    #[serde(default)]
    pub wrapper_traits: BTreeSet<EtfWrapperTrait>,
    pub compliance_verified: bool,
    pub suitability_verified: bool,
    pub liquidity_verified: bool,
    pub risk_equivalence_verified: bool,
}

/// Market data feeds a strategy may declare as required.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MarketDataCapability {
    EndOfDayPrices,
    IntradayBars,
    QuotesAndSpreads,
    CorporateActions,
    Fundamentals,
    OptionsChain,
}

/// Broker/execution features a strategy may require.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionFeature {
    MarketOrders,
    LimitOrders,
    FractionalShares,
    TaxLotSelection,
    ShortSelling,
    MarginBorrowing,
}

impl ExecutionFeature {
    /// Returns true if this execution feature introduces shorting or leverage (Q635).
    pub fn is_leverage_or_shorting(self) -> bool {
        matches!(self, Self::ShortSelling | Self::MarginBorrowing)
    }
}

/// Risk model primitives a strategy may require.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RiskModelKind {
    BasicExposure,
    FactorCovariance,
    TailVar,
    StressScenario,
}

/// Declarative requirements declared by a strategy or Strategy DSL document (Q638).
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CapabilityDeclaration {
    pub required_instruments: BTreeSet<InstrumentClass>,
    pub required_market_data: BTreeSet<MarketDataCapability>,
    pub required_execution_features: BTreeSet<ExecutionFeature>,
    pub required_risk_models: BTreeSet<RiskModelKind>,
    pub allowed_execution_modes: BTreeSet<ExecutionMode>,
}

/// Capabilities granted by broker, account, compliance rules, data feeds, risk engine, and environment.
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct EnvironmentCapabilities {
    pub instruments: BTreeSet<InstrumentClass>,
    pub market_data: BTreeSet<MarketDataCapability>,
    pub execution_features: BTreeSet<ExecutionFeature>,
    pub risk_models: BTreeSet<RiskModelKind>,
    pub allowed_execution_modes: BTreeSet<ExecutionMode>,
}

/// Fail-closed capability validation errors.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CapabilityError {
    DisallowedExecutionMode { mode: ExecutionMode },
    MissingInstrument { instrument: InstrumentClass },
    MissingMarketData { feed: MarketDataCapability },
    MissingExecutionFeature { feature: ExecutionFeature },
    MissingRiskModel { model: RiskModelKind },
}

impl fmt::Display for CapabilityError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::DisallowedExecutionMode { mode } => {
                write!(f, "execution mode {mode:?} is not permitted")
            }
            Self::MissingInstrument { instrument } => {
                write!(f, "missing required instrument capability: {instrument:?}")
            }
            Self::MissingMarketData { feed } => {
                write!(f, "missing required market data capability: {feed:?}")
            }
            Self::MissingExecutionFeature { feature } => {
                write!(f, "missing required execution feature: {feature:?}")
            }
            Self::MissingRiskModel { model } => {
                write!(f, "missing required risk model: {model:?}")
            }
        }
    }
}

impl std::error::Error for CapabilityError {}

/// Validates `required` capabilities against `granted` environment capabilities and `mode`.
/// Fails closed on the first missing capability or disallowed execution mode.
pub fn validate_capabilities(
    required: &CapabilityDeclaration,
    granted: &EnvironmentCapabilities,
    mode: ExecutionMode,
) -> Result<(), CapabilityError> {
    if !required.allowed_execution_modes.contains(&mode)
        || !granted.allowed_execution_modes.contains(&mode)
    {
        return Err(CapabilityError::DisallowedExecutionMode { mode });
    }
    if let Some(&instrument) = required
        .required_instruments
        .iter()
        .find(|i| !granted.instruments.contains(i))
    {
        return Err(CapabilityError::MissingInstrument { instrument });
    }
    if let Some(&feed) = required
        .required_market_data
        .iter()
        .find(|d| !granted.market_data.contains(d))
    {
        return Err(CapabilityError::MissingMarketData { feed });
    }
    if let Some(&feature) = required
        .required_execution_features
        .iter()
        .find(|e| !granted.execution_features.contains(e))
    {
        return Err(CapabilityError::MissingExecutionFeature { feature });
    }
    if let Some(&model) = required
        .required_risk_models
        .iter()
        .find(|r| !granted.risk_models.contains(r))
    {
        return Err(CapabilityError::MissingRiskModel { model });
    }
    Ok(())
}
