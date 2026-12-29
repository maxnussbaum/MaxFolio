//! Capability-driven provider templates and fail-closed eligibility checks (`Q107`-`Q110`, `Q135`, `Q151`, `Q152`).

use std::collections::BTreeSet;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CapabilityDeclaration, DayStatus, EnvironmentCapabilities, ExecutionFeature, ExecutionMode,
    ExecutionPortKind, InstrumentClass, InstrumentDayContext, MarketDataCapability, RiskModelKind,
    assert_port_access, validate_capabilities,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::types::{EngineError, OrderRequest, OrderType};

/// Versioned declarative template describing what a provider/broker supports (`Q108`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProviderTemplate {
    pub provider_id: String,
    pub template_version: String,
    pub read_only: bool,
    pub allowed_environments: BTreeSet<LedgerEnvironment>,
    pub supported_order_types: BTreeSet<OrderType>,
    pub supports_fractional: bool,
    #[serde(with = "rust_decimal::serde::str")]
    pub min_quantity: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub min_notional: Decimal,
    pub max_quantity_scale: u32,
    #[serde(with = "rust_decimal::serde::str")]
    pub price_tick_size: Decimal,
    pub capabilities: EnvironmentCapabilities,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct EligibilityCheckResult {
    pub eligible: bool,
    pub provider_id: String,
    pub template_version: String,
    pub reasons: Vec<String>,
    pub manual_fallback_guidance: Option<String>,
}

impl EligibilityCheckResult {
    pub fn is_eligible(&self) -> bool {
        self.eligible
    }
}

/// Built-in synthetic provider templates (`Q107`, `Q108`).
pub fn builtin_provider_templates() -> Vec<ProviderTemplate> {
    let local_caps = EnvironmentCapabilities {
        instruments: BTreeSet::from([
            InstrumentClass::Etf,
            InstrumentClass::Equity,
            InstrumentClass::CashEquivalent,
            InstrumentClass::FixedIncome,
        ]),
        market_data: BTreeSet::from([
            MarketDataCapability::EndOfDayPrices,
            MarketDataCapability::IntradayBars,
            MarketDataCapability::QuotesAndSpreads,
        ]),
        execution_features: BTreeSet::from([
            ExecutionFeature::MarketOrders,
            ExecutionFeature::LimitOrders,
            ExecutionFeature::FractionalShares,
            ExecutionFeature::TaxLotSelection,
        ]),
        risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
        allowed_execution_modes: BTreeSet::from([
            ExecutionMode::Backtest,
            ExecutionMode::Replay,
            ExecutionMode::LocalSimulation,
        ]),
    };

    let alpaca_paper_caps = EnvironmentCapabilities {
        instruments: BTreeSet::from([InstrumentClass::Etf, InstrumentClass::Equity]),
        market_data: BTreeSet::from([
            MarketDataCapability::EndOfDayPrices,
            MarketDataCapability::QuotesAndSpreads,
        ]),
        execution_features: BTreeSet::from([
            ExecutionFeature::MarketOrders,
            ExecutionFeature::LimitOrders,
            ExecutionFeature::FractionalShares,
        ]),
        risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
        allowed_execution_modes: BTreeSet::from([ExecutionMode::BrokerPaper]),
    };

    let public_shadow_caps = EnvironmentCapabilities {
        instruments: BTreeSet::from([InstrumentClass::Etf, InstrumentClass::Equity]),
        market_data: BTreeSet::from([
            MarketDataCapability::EndOfDayPrices,
            MarketDataCapability::QuotesAndSpreads,
        ]),
        execution_features: BTreeSet::new(),
        risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
        allowed_execution_modes: BTreeSet::from([ExecutionMode::LiveShadow]),
    };

    vec![
        ProviderTemplate {
            provider_id: "local_sim_v1".to_string(),
            template_version: "1.0.0".to_string(),
            read_only: false,
            allowed_environments: BTreeSet::from([LedgerEnvironment::Simulated]),
            supported_order_types: BTreeSet::from([OrderType::Market, OrderType::Limit]),
            supports_fractional: true,
            min_quantity: Decimal::new(1, 6), // 0.000001
            min_notional: Decimal::new(1, 2), // 0.01
            max_quantity_scale: 6,
            price_tick_size: Decimal::new(1, 4), // 0.0001
            capabilities: local_caps,
        },
        ProviderTemplate {
            provider_id: "alpaca_paper_v1".to_string(),
            template_version: "1.0.0".to_string(),
            read_only: false,
            allowed_environments: BTreeSet::from([LedgerEnvironment::Simulated]),
            supported_order_types: BTreeSet::from([OrderType::Market, OrderType::Limit]),
            supports_fractional: true,
            min_quantity: Decimal::new(1, 4),
            min_notional: Decimal::ONE,
            max_quantity_scale: 4,
            price_tick_size: Decimal::new(1, 2),
            capabilities: alpaca_paper_caps,
        },
        ProviderTemplate {
            provider_id: "public_shadow_v1".to_string(),
            template_version: "1.0.0".to_string(),
            read_only: true,
            allowed_environments: BTreeSet::from([LedgerEnvironment::Shadow]),
            supported_order_types: BTreeSet::new(),
            supports_fractional: false,
            min_quantity: Decimal::ONE,
            min_notional: Decimal::ONE,
            max_quantity_scale: 0,
            price_tick_size: Decimal::new(1, 2),
            capabilities: public_shadow_caps,
        },
    ]
}

pub fn builtin_provider_template(provider_id: &str) -> Result<ProviderTemplate, EngineError> {
    builtin_provider_templates()
        .into_iter()
        .find(|tpl| tpl.provider_id == provider_id)
        .ok_or_else(|| EngineError::ProviderNotFound {
            provider_id: provider_id.to_string(),
        })
}

/// Versioned runtime eligibility check across mode isolation, capabilities,
/// order types, exchange calendar/early-close sessions, and fractional rules (`Q109`, `Q110`, `Q151`, `Q152`).
pub fn check_order_eligibility(
    order: &OrderRequest,
    template: &ProviderTemplate,
    mode: ExecutionMode,
    day_context: Option<&InstrumentDayContext>,
) -> EligibilityCheckResult {
    let mut reasons = Vec::new();

    if let Err(err) = order.validate() {
        reasons.push(err.to_string());
    }

    if template.read_only {
        reasons.push(format!(
            "provider {} is read-only and cannot execute orders",
            template.provider_id
        ));
    }

    if !template.allowed_environments.contains(&order.environment) {
        reasons.push(format!(
            "environment {:?} is not allowed by provider {}",
            order.environment, template.provider_id
        ));
    }

    // Fail-closed port isolation check (Q135): simulated broker requires SimulatedBroker port.
    let requested_port = if template.provider_id == "local_sim_v1" {
        ExecutionPortKind::SimulatedBroker
    } else if template.provider_id == "alpaca_paper_v1" {
        ExecutionPortKind::PaperBroker
    } else {
        ExecutionPortKind::None
    };

    if let Err(err) = assert_port_access(mode, requested_port) {
        reasons.push(err.to_string());
    }

    // Build required capability declaration from the order request.
    let mut required_features = BTreeSet::new();
    match order.order_type {
        OrderType::Market => {
            required_features.insert(ExecutionFeature::MarketOrders);
        }
        OrderType::Limit => {
            required_features.insert(ExecutionFeature::LimitOrders);
        }
    }
    if order.quantity.fract() != Decimal::ZERO {
        required_features.insert(ExecutionFeature::FractionalShares);
    }

    let required_caps = CapabilityDeclaration {
        required_instruments: BTreeSet::from([order.instrument_class]),
        required_market_data: BTreeSet::from([MarketDataCapability::EndOfDayPrices]),
        required_execution_features: required_features,
        required_risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
        allowed_execution_modes: BTreeSet::from([mode]),
    };

    if let Err(err) = validate_capabilities(&required_caps, &template.capabilities, mode) {
        reasons.push(err.to_string());
    }

    if !template.supported_order_types.contains(&order.order_type) {
        reasons.push(format!(
            "order type {:?} not supported by {}",
            order.order_type, template.provider_id
        ));
    }

    // Fractional precision, minimums, and tick-size checks (Q152).
    if order.quantity.fract() != Decimal::ZERO && !template.supports_fractional {
        reasons.push("fractional shares are not supported by provider template".to_string());
    }
    if order.quantity.scale() > template.max_quantity_scale {
        reasons.push(format!(
            "quantity scale {} exceeds max {}",
            order.quantity.scale(),
            template.max_quantity_scale
        ));
    }
    if order.quantity < template.min_quantity {
        reasons.push(format!(
            "quantity {} is below minimum {}",
            order.quantity, template.min_quantity
        ));
    }
    let price_for_notional = order.limit_price.unwrap_or(order.expected_price);
    if let Some(notional) = order.quantity.checked_mul(price_for_notional) {
        if notional < template.min_notional {
            reasons.push(format!(
                "estimated notional {} is below minimum {}",
                notional, template.min_notional
            ));
        }
    } else {
        reasons.push("order notional overflowed exact decimal arithmetic".to_string());
    }

    if let Some(limit) = order.limit_price
        && template.price_tick_size > Decimal::ZERO
    {
        match limit.checked_rem(template.price_tick_size) {
            Some(rem) if rem == Decimal::ZERO => {}
            Some(_) => reasons.push(format!(
                "limit price {limit} is not aligned to tick size {}",
                template.price_tick_size
            )),
            None => reasons.push(format!(
                "tick-size check overflowed for limit price {limit} and tick {}",
                template.price_tick_size
            )),
        }
    }

    // Exchange schedule & early-close check (Q151).
    if let Some(ctx) = day_context {
        match ctx.trading.status {
            DayStatus::Holiday | DayStatus::Weekend | DayStatus::ExceptionalClosure => {
                reasons.push(format!(
                    "trading calendar is closed ({:?}) on {}",
                    ctx.trading.status, ctx.trading.date
                ));
            }
            DayStatus::EarlyClose => {
                // Early close days remain eligible but only during the shortened session;
                // callers with intraday timestamps enforce cutoff against ctx.trading.sessions.
            }
            DayStatus::Open => {}
        }
    }

    let eligible = reasons.is_empty();
    let manual_fallback_guidance = if eligible {
        None
    } else {
        Some(
            "Unsafe automatic fallback rejected (Q110). Review eligibility failures and submit manually or select a compatible template."
                .to_string(),
        )
    };

    EligibilityCheckResult {
        eligible,
        provider_id: template.provider_id.clone(),
        template_version: template.template_version.clone(),
        reasons,
        manual_fallback_guidance,
    }
}
