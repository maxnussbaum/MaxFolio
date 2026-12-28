#![no_main]

use std::collections::BTreeSet;

use libfuzzer_sys::fuzz_target;
use maxfolio_domain::{
    DslFormat, EnvironmentCapabilities, ExecutionFeature, ExecutionMode, InstrumentClass,
    MarketDataCapability, RiskModelKind, compile_strategy_dsl,
};

fn sample_granted_caps() -> EnvironmentCapabilities {
    EnvironmentCapabilities {
        instruments: BTreeSet::from([
            InstrumentClass::Etf,
            InstrumentClass::Equity,
            InstrumentClass::CashEquivalent,
        ]),
        market_data: BTreeSet::from([MarketDataCapability::EndOfDayPrices]),
        execution_features: BTreeSet::from([
            ExecutionFeature::MarketOrders,
            ExecutionFeature::LimitOrders,
        ]),
        risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
        allowed_execution_modes: BTreeSet::from([
            ExecutionMode::Disabled,
            ExecutionMode::Backtest,
            ExecutionMode::Replay,
            ExecutionMode::LocalSimulation,
            ExecutionMode::BrokerPaper,
        ]),
    }
}

fuzz_target!(|data: &[u8]| {
    let Some((&selector, rest)) = data.split_first() else {
        return;
    };
    let Ok(raw) = std::str::from_utf8(rest) else {
        return;
    };
    let format = if selector & 1 == 0 {
        DslFormat::Toml
    } else {
        DslFormat::Json
    };
    let granted = sample_granted_caps();
    let (granted_opt, mode_opt) = match (selector >> 1) & 0b11 {
        0 => (None, None),
        1 => (Some(&granted), Some(ExecutionMode::Backtest)),
        2 => (Some(&granted), Some(ExecutionMode::LocalSimulation)),
        _ => (Some(&granted), Some(ExecutionMode::AutomatedLive)),
    };
    if let Ok(first) = compile_strategy_dsl(raw, format, granted_opt, mode_opt)
        && let Ok(second) = compile_strategy_dsl(raw, format, granted_opt, mode_opt)
    {
        assert_eq!(first, second, "compile_strategy_dsl must be deterministic");
        assert_eq!(
            first.content_hash, second.content_hash,
            "compiled strategy IR content hash must be deterministic"
        );
    }
});
