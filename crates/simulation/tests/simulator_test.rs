use std::collections::BTreeMap;
use std::str::FromStr;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
};
use maxfolio_engine::{
    BrokerPort, CancelRequestId, ClientOrderId, CostModelConfig, EngineError, FillId, OrderRequest,
    OrderSide, OrderStatus, OrderType, TimeInForce,
};
use maxfolio_simulation::{FaultAction, FaultProfile, LocalBrokerSimulator, SimulatorConfig};
use proptest::prelude::*;
use rust_decimal::Decimal;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn dec(s: &str) -> Result<Decimal, Box<dyn std::error::Error>> {
    Ok(Decimal::from_str(s)?)
}

fn ts(s: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::parse_rfc3339(s)?)
}

fn base_config(seed: u64, cash: &str) -> Result<SimulatorConfig, Box<dyn std::error::Error>> {
    Ok(SimulatorConfig {
        source_id: "local-sim-test".to_string(),
        account_id: LedgerAccountId::parse("acct-sim-1")?,
        environment: LedgerEnvironment::Simulated,
        currency: CurrencyCode::parse("USD")?,
        initial_cash: dec(cash)?,
        initial_positions: BTreeMap::new(),
        seed,
        cost_model: CostModelConfig::default_synthetic(),
        fault_profile: FaultProfile::none(),
    })
}

fn buy_order(
    client_id: &str,
    qty: &str,
    order_type: OrderType,
    limit: Option<&str>,
) -> Result<OrderRequest, Box<dyn std::error::Error>> {
    Ok(OrderRequest {
        client_order_id: ClientOrderId::new(client_id)?,
        environment: LedgerEnvironment::Simulated,
        account_id: LedgerAccountId::parse("acct-sim-1")?,
        sleeve_id: SleeveId::parse("sleeve-core")?,
        decision_id: DecisionId::parse("dec-1")?,
        instrument_id: InstrumentId::parse("inst-vti")?,
        symbol: "VTI".to_string(),
        instrument_class: InstrumentClass::Etf,
        side: OrderSide::Buy,
        order_type,
        quantity: dec(qty)?,
        limit_price: limit.map(dec).transpose()?,
        currency: CurrencyCode::parse("USD")?,
        time_in_force: TimeInForce::Day,
        expected_price: dec("100.00")?,
        max_slippage_bps: 50,
        depends_on: vec![],
        submitted_at: ts("2026-01-15T15:00:00Z")?,
    })
}

#[test]
fn m06a_acceptance_submit_partial_fill_cancel_restart_reconcile() -> TestResult {
    let mut sim = LocalBrokerSimulator::new(base_config(42, "10000.00")?)?;
    let order = buy_order("ord-accept-1", "10", OrderType::Limit, Some("101.00"))?;
    let ack = sim.submit_order(&order)?;
    assert_eq!(ack.status, OrderStatus::Accepted);

    let (after_fill, fill, applied, _) = sim.execute_fill(
        &ack.order_id,
        dec("4")?,
        dec("100.50")?,
        dec("0.50")?,
        ts("2026-01-15T15:01:00Z")?,
        Some(FillId::new("f-1")?),
    )?;
    assert!(applied);
    assert_eq!(fill.quantity, dec("4")?);
    assert_eq!(after_fill.status, OrderStatus::PartiallyFilled);
    assert_eq!(after_fill.filled_qty, dec("4")?);
    assert_eq!(after_fill.remaining_qty, dec("6")?);

    let cxl = sim.cancel_order(
        &ack.order_id,
        &CancelRequestId::new("cxl-1")?,
        ts("2026-01-15T15:02:00Z")?,
    )?;
    assert_eq!(cxl.status, OrderStatus::Canceled);
    assert_eq!(cxl.confirmed_filled_qty, dec("4")?);
    assert_eq!(cxl.canceled_remainder_qty, dec("6")?);

    let checkpoint = sim.export_checkpoint()?;
    let restored = LocalBrokerSimulator::from_checkpoint(&checkpoint)?;
    let snap = restored.snapshot(ts("2026-01-15T15:03:00Z")?)?;
    assert_eq!(snap.environment, LedgerEnvironment::Simulated);
    assert_eq!(snap.cash.len(), 1);
    assert_eq!(snap.cash[0].balance.to_decimal_string(), "9597.5");
    assert_eq!(snap.positions.len(), 1);
    assert_eq!(snap.positions[0].quantity.to_decimal_string(), "4");
    assert_eq!(snap.trades.len(), 1);
    Ok(())
}

#[test]
fn crash_after_accept_blocks_blind_retry_until_reconciled() -> TestResult {
    let mut sim = LocalBrokerSimulator::new(base_config(7, "5000.00")?)?;
    sim.set_fault_profile(FaultProfile::crash_after_next_accept());

    let order = buy_order("ord-crash-1", "5", OrderType::Market, None)?;
    let ack = sim.submit_order(&order)?;
    assert!(ack.response_dropped);
    assert_eq!(ack.status, OrderStatus::SubmittedUnknown);

    let retry = sim.submit_order(&order);
    assert!(matches!(
        retry,
        Err(EngineError::UnknownSubmissionBlocked { .. })
    ));

    let reconciled = sim.reconcile_unknown_orders(ts("2026-01-15T15:05:00Z")?);
    assert_eq!(reconciled, vec![ack.order_id.clone()]);
    assert_eq!(sim.get_order(&ack.order_id)?.status, OrderStatus::Accepted);
    Ok(())
}

#[test]
fn rejects_non_simulated_environment_fail_closed() -> TestResult {
    let mut cfg = base_config(1, "1000.00")?;
    cfg.environment = LedgerEnvironment::Live;
    assert!(matches!(
        LocalBrokerSimulator::new(cfg),
        Err(EngineError::EnvironmentDenied { .. })
    ));
    Ok(())
}

#[test]
fn duplicate_and_delayed_reordered_fills_preserve_exact_balances() -> TestResult {
    let mut sim = LocalBrokerSimulator::new(base_config(99, "10000.00")?)?;
    let order = buy_order("ord-dup-1", "10", OrderType::Market, None)?;
    let ack = sim.submit_order(&order)?;

    let mut fp = FaultProfile::none();
    fp.next_fill_fault = FaultAction::DelayFill;
    sim.set_fault_profile(fp);
    let (_s, f1, applied1, fe1) = sim.execute_fill(
        &ack.order_id,
        dec("3")?,
        dec("100.00")?,
        dec("0.00")?,
        ts("2026-01-15T15:01:00Z")?,
        Some(FillId::new("f-delayed")?),
    )?;
    assert!(!applied1);
    assert!(fe1.is_some());

    let mut fp2 = FaultProfile::none();
    fp2.next_fill_fault = FaultAction::DuplicateFill;
    sim.set_fault_profile(fp2);
    let (_s2, _f2, applied2, _) = sim.execute_fill(
        &ack.order_id,
        dec("4")?,
        dec("100.00")?,
        dec("0.00")?,
        ts("2026-01-15T15:02:00Z")?,
        Some(FillId::new("f-2")?),
    )?;
    assert!(applied2);

    let newly_applied = sim.flush_pending_fills(true)?;
    assert_eq!(newly_applied, 1);

    let final_order = sim.get_order(&ack.order_id)?;
    assert_eq!(final_order.filled_qty, dec("7")?);
    assert_eq!(final_order.remaining_qty, dec("3")?);
    assert_eq!(sim.cash_balance, dec("9300.00")?);
    assert_eq!(f1.quantity, dec("3")?);
    Ok(())
}

#[test]
fn regression_sell_fee_exceeding_gross_rejects_negative_cash() -> TestResult {
    let mut cfg = base_config(5, "10.00")?;
    cfg.initial_positions
        .insert("inst-vti".to_string(), "1".to_string());
    let mut sim = LocalBrokerSimulator::new(cfg)?;
    let mut sell = buy_order("sell-fee-1", "1", OrderType::Market, None)?;
    sell.side = OrderSide::Sell;
    let ack = sim.submit_order(&sell)?;
    let err = sim.execute_fill(
        &ack.order_id,
        dec("1")?,
        dec("1.00")?,
        dec("100.00")?,
        ts("2026-01-15T15:01:00Z")?,
        Some(FillId::new("f-sell-fee")?),
    );
    assert!(matches!(err, Err(EngineError::InsufficientCash { .. })));
    assert_eq!(sim.cash_balance, dec("10.00")?);
    Ok(())
}

#[test]
fn regression_scoping_and_cross_order_fill_id_collisions() -> TestResult {
    let mut sim = LocalBrokerSimulator::new(base_config(11, "10000.00")?)?;

    // Mismatched account_id
    let mut bad_acct = buy_order("bad-acct", "1", OrderType::Market, None)?;
    bad_acct.account_id = LedgerAccountId::parse("acct-other")?;
    assert!(matches!(
        sim.submit_order(&bad_acct),
        Err(EngineError::EnvironmentDenied { .. })
    ));

    // Mismatched currency
    let mut bad_ccy = buy_order("bad-ccy", "1", OrderType::Market, None)?;
    bad_ccy.currency = CurrencyCode::parse("EUR")?;
    assert!(matches!(
        sim.submit_order(&bad_ccy),
        Err(EngineError::InvalidOrder { .. })
    ));

    // Account-scoped order IDs prevent collisions across accounts
    let o1 = sim.submit_order(&buy_order("ord-a", "2", OrderType::Market, None)?)?;
    let o2 = sim.submit_order(&buy_order("ord-b", "2", OrderType::Market, None)?)?;
    assert!(o1.order_id.as_str().contains("acct-sim-1"));

    sim.execute_fill(
        &o1.order_id,
        dec("2")?,
        dec("100.00")?,
        dec("0.00")?,
        ts("2026-01-15T15:01:00Z")?,
        Some(FillId::new("shared-fill-id")?),
    )?;
    // Reusing same fill_id on a different order must fail closed
    assert!(matches!(
        sim.execute_fill(
            &o2.order_id,
            dec("2")?,
            dec("100.00")?,
            dec("0.00")?,
            ts("2026-01-15T15:02:00Z")?,
            Some(FillId::new("shared-fill-id")?),
        ),
        Err(EngineError::ConflictingFill { .. })
    ));

    // DelayFill validates before queueing (overfill must fail immediately)
    let mut fp = FaultProfile::none();
    fp.next_fill_fault = FaultAction::DelayFill;
    sim.set_fault_profile(fp);
    assert!(matches!(
        sim.execute_fill(
            &o2.order_id,
            dec("99")?,
            dec("100.00")?,
            dec("0.00")?,
            ts("2026-01-15T15:03:00Z")?,
            Some(FillId::new("overfill-delayed")?),
        ),
        Err(EngineError::OverfillRejected { .. })
    ));
    assert!(sim.pending_fills.is_empty());
    Ok(())
}

proptest! {
    #[test]
    fn prop_partial_fills_and_cancel_conserve_cash_and_quantity(
        fill1 in 1i64..=50,
        fill2 in 1i64..=50,
        price_cents in 100i64..=5000,
    ) {
        let ordered = 100i64;
        let price = Decimal::new(price_cents, 2);
        let cfg = base_config(123, "100000.00").map_err(|e| TestCaseError::fail(e.to_string()))?;
        let mut sim = LocalBrokerSimulator::new(cfg).map_err(|e| TestCaseError::fail(e.to_string()))?;
        let mut order = buy_order("prop-ord", "100", OrderType::Market, None)
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        order.expected_price = price;
        let ack = sim.submit_order(&order).map_err(|e| TestCaseError::fail(e.to_string()))?;

        let t1 = ts("2026-01-15T15:01:00Z").map_err(|e| TestCaseError::fail(e.to_string()))?;
        let t2 = ts("2026-01-15T15:02:00Z").map_err(|e| TestCaseError::fail(e.to_string()))?;
        let t3 = ts("2026-01-15T15:03:00Z").map_err(|e| TestCaseError::fail(e.to_string()))?;
        let fid1 = FillId::new("pf-1").map_err(|e| TestCaseError::fail(e.to_string()))?;
        let fid2 = FillId::new("pf-2").map_err(|e| TestCaseError::fail(e.to_string()))?;
        let cid = CancelRequestId::new("pcxl").map_err(|e| TestCaseError::fail(e.to_string()))?;

        let _ = sim.execute_fill(&ack.order_id, Decimal::from(fill1), price, Decimal::ZERO, t1, Some(fid1))
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        let _ = sim.execute_fill(&ack.order_id, Decimal::from(fill2), price, Decimal::ZERO, t2, Some(fid2))
            .map_err(|e| TestCaseError::fail(e.to_string()))?;

        let filled_sum = Decimal::from(fill1 + fill2);
        let init_cash = dec("100000.00").map_err(|e| TestCaseError::fail(e.to_string()))?;
        let expected_cash = init_cash - filled_sum * price;
        prop_assert_eq!(sim.cash_balance, expected_cash);

        let snap = sim.get_order(&ack.order_id).map_err(|e| TestCaseError::fail(e.to_string()))?;
        prop_assert_eq!(snap.filled_qty, filled_sum);
        prop_assert_eq!(snap.filled_qty + snap.remaining_qty, Decimal::from(ordered));

        if snap.remaining_qty > Decimal::ZERO {
            let cxl = sim.cancel_order(&ack.order_id, &cid, t3)
                .map_err(|e| TestCaseError::fail(e.to_string()))?;
            prop_assert_eq!(cxl.confirmed_filled_qty, filled_sum);
            prop_assert_eq!(cxl.canceled_remainder_qty, Decimal::from(ordered) - filled_sum);
        }
    }
}
