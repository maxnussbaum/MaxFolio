use std::collections::BTreeMap;
use std::str::FromStr;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
};
use maxfolio_engine::{
    BrokerPort, ClientOrderId, CostModelConfig, EngineError, FillId, OrderRequest, OrderSide,
    OrderType, PlanApproval, TimeInForce,
};
use maxfolio_simulation::{
    DstConfig, FaultAction, FaultProfile, LocalBrokerSimulator, SimulatorConfig, run_dst_scenario,
};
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
        source_id: "dst-test".to_string(),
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

fn buy_order(client_id: &str, qty: &str) -> Result<OrderRequest, Box<dyn std::error::Error>> {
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
        order_type: OrderType::Market,
        quantity: dec(qty)?,
        limit_price: None,
        currency: CurrencyCode::parse("USD")?,
        time_in_force: TimeInForce::Day,
        expected_price: dec("100.00")?,
        max_slippage_bps: 50,
        depends_on: vec![],
        submitted_at: ts("2026-01-15T15:00:00Z")?,
    })
}

#[test]
fn m06b_acceptance_reorder_repeat_drop_restart_balances_identical() -> TestResult {
    let cfg = DstConfig {
        seed: 20260602,
        order_count: 8,
        max_fills_per_order: 3,
        initial_cash: dec("250000.00")?,
        drop_submit_bps: 4_000,
        drop_cancel_bps: 3_500,
        duplicate_fill_bps: 4_500,
        delay_fill_bps: 4_500,
        crash_restart_bps: 4_000,
        reorder_fills: true,
        include_approval_checks: true,
    };

    let report = run_dst_scenario(&cfg)?;
    assert!(
        report.passed,
        "DST failed for seed {}: {:?}",
        report.seed, report.failure_reason
    );
    assert_eq!(report.baseline_cash, report.faulty_cash);
    assert_eq!(report.baseline_positions, report.faulty_positions);
    assert_eq!(report.baseline_filled_qty, report.faulty_filled_qty);
    assert_eq!(report.baseline_trade_count, report.faulty_trade_count);
    assert!(report.submit_responses_dropped > 0);
    assert!(report.restarts_performed > 0);
    assert!(report.blind_retries_blocked > 0);
    assert!(report.delayed_flushed > 0);
    assert!(report.approval_rejections > 0);

    // Same seed must reproduce identically.
    let replay = run_dst_scenario(&cfg)?;
    assert_eq!(report, replay);
    Ok(())
}

#[test]
fn fault_profile_bps_and_partial_fill_only_and_reorder_are_wired() -> TestResult {
    let mut sim = LocalBrokerSimulator::new(base_config(42, "50000.00")?)?;
    let order = buy_order("ord-wire-1", "10")?;
    let ack = sim.submit_order(&order)?;

    // PartialFillOnly caps 10 shares at 50% (5000 bps) -> 5 shares.
    let mut fp = FaultProfile::none();
    fp.next_fill_fault = FaultAction::PartialFillOnly { max_bps: 5_000 };
    sim.set_fault_profile(fp);
    let (snap1, fill1, applied1, fe1) = sim.execute_fill(
        &ack.order_id,
        dec("10")?,
        dec("100.00")?,
        dec("0.00")?,
        ts("2026-01-15T15:01:00Z")?,
        Some(FillId::new("f-cap")?),
    )?;
    assert!(applied1);
    assert_eq!(fill1.quantity, dec("5")?);
    assert_eq!(snap1.filled_qty, dec("5")?);
    assert!(matches!(
        fe1.map(|e| e.action),
        Some(FaultAction::PartialFillOnly { max_bps: 5_000 })
    ));

    // Invalid PartialFillOnly max_bps fails closed.
    let mut bad_fp = FaultProfile::none();
    bad_fp.next_fill_fault = FaultAction::PartialFillOnly { max_bps: 0 };
    sim.set_fault_profile(bad_fp);
    assert!(matches!(
        sim.execute_fill(
            &ack.order_id,
            dec("2")?,
            dec("100.00")?,
            dec("0.00")?,
            ts("2026-01-15T15:02:00Z")?,
            Some(FillId::new("f-bad-cap")?),
        ),
        Err(EngineError::InvalidFill { .. })
    ));

    // Probabilistic delay_fill_bps = 10_000 queues fill instead of applying immediately.
    let mut delay_fp = FaultProfile::none();
    delay_fp.delay_fill_bps = 10_000;
    sim.set_fault_profile(delay_fp);
    let (_s, _f, applied_delayed, fe_delay) = sim.execute_fill(
        &ack.order_id,
        dec("2")?,
        dec("100.00")?,
        dec("0.00")?,
        ts("2026-01-15T15:03:00Z")?,
        Some(FillId::new("f-prob-delay")?),
    )?;
    assert!(!applied_delayed);
    assert_eq!(sim.pending_fills.len(), 1);
    assert!(matches!(
        fe_delay.map(|e| e.action),
        Some(FaultAction::DelayFill)
    ));

    // flush_pending_fills drains cleanly even when delay_fill_bps/duplicate_fill_bps are set.
    let mut both_fp = FaultProfile::none();
    both_fp.delay_fill_bps = 10_000;
    both_fp.duplicate_fill_bps = 10_000;
    sim.set_fault_profile(both_fp);
    let flushed = sim.flush_pending_fills(true)?;
    assert_eq!(flushed, 1);
    assert!(sim.pending_fills.is_empty());
    assert_eq!(sim.get_order(&ack.order_id)?.filled_qty, dec("7")?);

    // duplicate_fill_bps = 10_000 applies once and queues a duplicate copy.
    let mut dup_fp = FaultProfile::none();
    dup_fp.duplicate_fill_bps = 10_000;
    sim.set_fault_profile(dup_fp);
    let (_s2, _f2, applied_dup, fe_dup) = sim.execute_fill(
        &ack.order_id,
        dec("3")?,
        dec("100.00")?,
        dec("0.00")?,
        ts("2026-01-15T15:04:00Z")?,
        Some(FillId::new("f-prob-dup")?),
    )?;
    assert!(applied_dup);
    assert_eq!(sim.pending_fills.len(), 1);
    assert!(matches!(
        fe_dup.map(|e| e.action),
        Some(FaultAction::DuplicateFill)
    ));
    assert_eq!(sim.flush_pending_fills(false)?, 0);
    assert_eq!(sim.get_order(&ack.order_id)?.filled_qty, dec("10")?);
    Ok(())
}

#[test]
fn submit_order_with_approval_enforces_q162_fail_closed() -> TestResult {
    let mut sim = LocalBrokerSimulator::new(base_config(7, "10000.00")?)?;
    let order = buy_order("ord-apr-1", "5")?;
    let approval = PlanApproval {
        approval_id: "apr-sim-1".to_string(),
        plan_hash: "sha256:plan-ok".to_string(),
        policy_version: "auth_v1".to_string(),
        policy_hash: "sha256:pol-ok".to_string(),
        environment: LedgerEnvironment::Simulated,
        account_id: LedgerAccountId::parse("acct-sim-1")?,
        approved_by: "operator".to_string(),
        approval_kind: maxfolio_engine::ApprovalKind::ManualPlan,
        approved_at: ts("2026-01-15T14:55:00Z")?,
        expires_at: ts("2026-01-15T15:05:00Z")?,
    };

    // Wrong hash fails closed and leaves zero orders.
    assert!(matches!(
        sim.submit_order_with_approval(
            &order,
            &approval,
            "sha256:wrong",
            "auth_v1",
            "sha256:pol-ok",
            ts("2026-01-15T15:00:00Z")?,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));
    assert!(sim.orders.is_empty());

    // Revoked approval fails closed and leaves zero orders.
    assert!(matches!(
        sim.submit_order_with_approval(
            &order,
            &approval,
            "sha256:plan-ok",
            "auth_v1",
            "sha256:pol-ok",
            ts("2026-01-15T15:00:00Z")?,
            true,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));
    assert!(sim.orders.is_empty());

    // Valid approval submits normally.
    let ack = sim.submit_order_with_approval(
        &order,
        &approval,
        "sha256:plan-ok",
        "auth_v1",
        "sha256:pol-ok",
        ts("2026-01-15T15:00:00Z")?,
        false,
    )?;
    assert_eq!(ack.status, maxfolio_engine::OrderStatus::Accepted);
    Ok(())
}

proptest! {
    #[test]
    fn prop_seeded_dst_always_preserves_balance_parity(
        seed in any::<u64>(),
        order_count in 2usize..=8,
        drop_submit_bps in 0u32..=6_000,
        duplicate_fill_bps in 0u32..=6_000,
        delay_fill_bps in 0u32..=6_000,
        crash_restart_bps in 0u32..=6_000,
        reorder_fills in any::<bool>(),
    ) {
        let cfg = DstConfig {
            seed,
            order_count,
            max_fills_per_order: 3,
            initial_cash: Decimal::from(500_000),
            drop_submit_bps,
            drop_cancel_bps: drop_submit_bps,
            duplicate_fill_bps,
            delay_fill_bps,
            crash_restart_bps,
            reorder_fills,
            include_approval_checks: true,
        };
        let report = run_dst_scenario(&cfg).map_err(|e| TestCaseError::fail(e.to_string()))?;
        prop_assert!(
            report.passed,
            "DST parity failure for seed {}: {:?}",
            report.seed,
            report.failure_reason
        );
        prop_assert_eq!(report.baseline_cash, report.faulty_cash);
        prop_assert_eq!(report.baseline_positions, report.faulty_positions);
        prop_assert_eq!(report.baseline_filled_qty, report.faulty_filled_qty);
        prop_assert_eq!(report.baseline_trade_count, report.faulty_trade_count);
    }
}
