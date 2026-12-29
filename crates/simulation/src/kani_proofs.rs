//! Kani bounded model-checking harnesses for LocalBrokerSimulator cash/position conservation (`M06a`).

#[cfg(kani)]
mod proofs {
    use std::collections::BTreeMap;

    use maxfolio_accounting::LedgerEnvironment;
    use maxfolio_domain::{
        CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId,
        Timestamp,
    };
    use maxfolio_engine::{
        BrokerPort, ClientOrderId, OrderRequest, OrderSide, OrderType, TimeInForce,
    };
    use rust_decimal::Decimal;

    use crate::broker::{LocalBrokerSimulator, SimulatorConfig};
    use crate::faults::FaultProfile;

    fn sample_ts(nanos: i128) -> Timestamp {
        Timestamp::from_unix_nanos(nanos).unwrap_or_else(|_| unreachable!())
    }

    #[kani::proof]
    fn simulated_buy_fill_preserves_nonnegative_cash() {
        let cash_i: i64 = kani::any();
        let qty_i: i64 = kani::any();
        let price_i: i64 = kani::any();
        kani::assume(cash_i >= 0 && cash_i <= 1_000_000);
        kani::assume(qty_i > 0 && qty_i <= 100);
        kani::assume(price_i > 0 && price_i <= 1000);

        let cfg = SimulatorConfig {
            source_id: "sim".to_string(),
            account_id: LedgerAccountId::parse("a1").unwrap_or_else(|_| unreachable!()),
            environment: LedgerEnvironment::Simulated,
            currency: CurrencyCode::parse("USD").unwrap_or_else(|_| unreachable!()),
            initial_cash: Decimal::from(cash_i),
            initial_positions: BTreeMap::new(),
            seed: 42,
            cost_model: maxfolio_engine::CostModelConfig::default_synthetic(),
            fault_profile: FaultProfile::none(),
        };
        let Ok(mut sim) = LocalBrokerSimulator::new(cfg) else {
            return;
        };
        let req = OrderRequest {
            client_order_id: ClientOrderId::new("c1").unwrap_or_else(|_| unreachable!()),
            environment: LedgerEnvironment::Simulated,
            account_id: LedgerAccountId::parse("a1").unwrap_or_else(|_| unreachable!()),
            sleeve_id: SleeveId::parse("s1").unwrap_or_else(|_| unreachable!()),
            decision_id: DecisionId::parse("d1").unwrap_or_else(|_| unreachable!()),
            instrument_id: InstrumentId::parse("i1").unwrap_or_else(|_| unreachable!()),
            symbol: "VTI".to_string(),
            instrument_class: InstrumentClass::Etf,
            side: OrderSide::Buy,
            order_type: OrderType::Market,
            quantity: Decimal::from(qty_i),
            limit_price: None,
            currency: CurrencyCode::parse("USD").unwrap_or_else(|_| unreachable!()),
            time_in_force: TimeInForce::Day,
            expected_price: Decimal::from(price_i),
            max_slippage_bps: 50,
            depends_on: vec![],
            submitted_at: sample_ts(0),
        };
        if let Ok(ack) = sim.submit_order(&req) {
            let _ = sim.execute_fill(
                &ack.order_id,
                Decimal::from(qty_i),
                Decimal::from(price_i),
                Decimal::ZERO,
                sample_ts(1),
                None,
            );
            assert!(sim.cash_balance >= Decimal::ZERO);
        }
    }
}
