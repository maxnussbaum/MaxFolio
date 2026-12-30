use std::collections::BTreeMap;
use std::str::FromStr;

use maxfolio_domain::{
    CurrencyCode, DecisionId, ExecutionMode, InstrumentClass, InstrumentId, LedgerAccountId,
    SleeveId, Timestamp,
};
use maxfolio_engine::{
    CancelRequestId, ClientOrderId, CostModelConfig, EngineError, FillEvent, FillId, OrderDag,
    OrderId, OrderRequest, OrderSide, OrderSnapshot, OrderStatus, OrderType, PlanApproval,
    TimeInForce, apply_fill, builtin_provider_template, check_order_eligibility, compare_costs,
    estimate_order_cost, plan_slices, replan_remainder, request_cancel, verify_plan_approval,
};
use rust_decimal::Decimal;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn dec(s: &str) -> Result<Decimal, Box<dyn std::error::Error>> {
    Ok(Decimal::from_str(s)?)
}

fn ts(s: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::parse_rfc3339(s)?)
}

fn sample_order(
    client_id: &str,
    qty: &str,
    order_type: OrderType,
    limit: Option<&str>,
) -> Result<OrderRequest, Box<dyn std::error::Error>> {
    Ok(OrderRequest {
        client_order_id: ClientOrderId::new(client_id)?,
        environment: maxfolio_accounting::LedgerEnvironment::Simulated,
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
        expected_price: dec("250.00")?,
        max_slippage_bps: 50,
        depends_on: vec![],
        submitted_at: ts("2026-01-15T15:00:00Z")?,
    })
}

#[test]
fn eligibility_allows_simulated_and_rejects_live_fail_closed() -> TestResult {
    let tpl = builtin_provider_template("local_sim_v1")?;
    let order = sample_order("ord-1", "10.5", OrderType::Market, None)?;
    let ok = check_order_eligibility(&order, &tpl, ExecutionMode::LocalSimulation, None);
    assert!(ok.is_eligible());

    let denied = check_order_eligibility(&order, &tpl, ExecutionMode::AutomatedLive, None);
    assert!(!denied.is_eligible());
    assert!(denied.manual_fallback_guidance.is_some());
    Ok(())
}

#[test]
fn partial_fill_cancel_remainder_and_late_fill_no_rollback() -> TestResult {
    let order = sample_order("ord-2", "100", OrderType::Limit, Some("251.00"))?;
    let mut snap = OrderSnapshot::new_accepted(
        OrderId::new("sim-ord-1")?,
        order,
        ts("2026-01-15T15:00:01Z")?,
    )?;

    let fill1 = FillEvent {
        fill_id: FillId::new("fill-1")?,
        order_id: snap.order_id.clone(),
        client_order_id: snap.client_order_id.clone(),
        sequence: 1,
        quantity: dec("40")?,
        price: dec("250.50")?,
        fee: dec("0.50")?,
        currency: CurrencyCode::parse("USD")?,
        executed_at: ts("2026-01-15T15:00:02Z")?,
        idempotency_key: "idem-fill-1".to_string(),
    };

    let (after_f1, applied) = apply_fill(&snap, &fill1)?;
    assert!(applied);
    assert_eq!(after_f1.status, OrderStatus::PartiallyFilled);
    assert_eq!(after_f1.filled_qty, dec("40")?);
    assert_eq!(after_f1.remaining_qty, dec("60")?);

    // Duplicate fill is idempotent no-op.
    let (after_dup, applied_dup) = apply_fill(&after_f1, &fill1)?;
    assert!(!applied_dup);
    assert_eq!(after_dup.filled_qty, dec("40")?);

    // Cancel remainder preserves confirmed fill.
    snap = request_cancel(
        &after_f1,
        CancelRequestId::new("cxl-1")?,
        ts("2026-01-15T15:00:03Z")?,
    )?;
    assert_eq!(snap.status, OrderStatus::CancelPending);
    assert_eq!(snap.filled_qty, dec("40")?);
    assert_eq!(snap.remaining_qty, dec("60")?);

    // Late fill arriving after cancel request is still recorded (Q157).
    let fill2 = FillEvent {
        fill_id: FillId::new("fill-2")?,
        order_id: snap.order_id.clone(),
        client_order_id: snap.client_order_id.clone(),
        sequence: 2,
        quantity: dec("10")?,
        price: dec("250.60")?,
        fee: dec("0.10")?,
        currency: CurrencyCode::parse("USD")?,
        executed_at: ts("2026-01-15T15:00:04Z")?,
        idempotency_key: "idem-fill-2".to_string(),
    };
    let (after_late, applied_late) = apply_fill(&snap, &fill2)?;
    assert!(applied_late);
    assert_eq!(after_late.filled_qty, dec("50")?);
    assert_eq!(after_late.remaining_qty, dec("50")?);

    let rem = replan_remainder(&after_late)?.ok_or("expected remainder request")?;
    assert_eq!(rem.quantity, dec("50")?);
    Ok(())
}

#[test]
fn overfill_is_rejected_fail_closed() -> TestResult {
    let order = sample_order("ord-3", "10", OrderType::Market, None)?;
    let snap = OrderSnapshot::new_accepted(
        OrderId::new("sim-ord-3")?,
        order,
        ts("2026-01-15T15:00:01Z")?,
    )?;
    let big_fill = FillEvent {
        fill_id: FillId::new("fill-big")?,
        order_id: snap.order_id.clone(),
        client_order_id: snap.client_order_id.clone(),
        sequence: 1,
        quantity: dec("11")?,
        price: dec("250.00")?,
        fee: dec("0.00")?,
        currency: CurrencyCode::parse("USD")?,
        executed_at: ts("2026-01-15T15:00:02Z")?,
        idempotency_key: "idem-big".to_string(),
    };
    assert!(matches!(
        apply_fill(&snap, &big_fill),
        Err(EngineError::OverfillRejected { .. })
    ));
    Ok(())
}

#[test]
fn cost_estimate_compare_and_conditional_slicing() -> TestResult {
    let order = sample_order("ord-4", "100", OrderType::Market, None)?;
    let cfg = CostModelConfig::default_synthetic();
    let pred = estimate_order_cost(&order, dec("250.00")?, dec("10000")?, &cfg)?;
    assert!(pred.total_cost > Decimal::ZERO);

    let fill = FillEvent {
        fill_id: FillId::new("fill-c")?,
        order_id: OrderId::new("sim-ord-4")?,
        client_order_id: order.client_order_id.clone(),
        sequence: 1,
        quantity: dec("100")?,
        price: dec("250.20")?,
        fee: dec("1.00")?,
        currency: CurrencyCode::parse("USD")?,
        executed_at: ts("2026-01-15T15:00:02Z")?,
        idempotency_key: "idem-c".to_string(),
    };
    let realized = compare_costs(&pred, &[fill])?;
    assert_eq!(realized.filled_notional, dec("25020.00")?);

    // Small order relative to ADV does not slice (Q154).
    let no_slice = plan_slices(&order, dec("10000")?, 500, dec("1000")?)?;
    assert_eq!(no_slice.slices.len(), 1);
    assert!(!no_slice.was_sliced);

    // Large order exceeding participation cap slices cleanly with exact sum.
    let large = sample_order("ord-5", "1200", OrderType::Market, None)?;
    let sliced = plan_slices(&large, dec("10000")?, 500, dec("1000")?)?;
    assert!(sliced.was_sliced);
    let sum: Decimal = sliced.slices.iter().map(|s| s.quantity).sum();
    assert_eq!(sum, dec("1200")?);
    Ok(())
}

#[test]
fn dag_orders_parallel_branches_and_rejects_cycles() -> TestResult {
    let a = sample_order("a", "10", OrderType::Market, None)?;
    let mut b = sample_order("b", "20", OrderType::Market, None)?;
    b.depends_on = vec![ClientOrderId::new("a")?];
    let c = sample_order("c", "5", OrderType::Market, None)?;

    let dag = OrderDag::new(vec![a, b, c])?;
    let mut done = BTreeMap::new();
    let ready0 = dag.ready_orders(&done);
    assert_eq!(ready0.len(), 2);

    done.insert(ClientOrderId::new("a")?, OrderStatus::Filled);
    let ready1 = dag.ready_orders(&done);
    assert!(ready1.contains(&ClientOrderId::new("b")?));

    // Cycle detection
    let mut x = sample_order("x", "1", OrderType::Market, None)?;
    let mut y = sample_order("y", "1", OrderType::Market, None)?;
    x.depends_on = vec![ClientOrderId::new("y")?];
    y.depends_on = vec![ClientOrderId::new("x")?];
    assert!(matches!(
        OrderDag::new(vec![x, y]),
        Err(EngineError::DagCycleDetected)
    ));
    Ok(())
}

#[test]
fn plan_approval_binding_and_expiry_fail_closed() -> TestResult {
    let acct = LedgerAccountId::parse("acct-sim-1")?;
    let other_acct = LedgerAccountId::parse("acct-sim-2")?;
    let approved_at = ts("2026-01-15T15:00:00Z")?;
    let expires_at = ts("2026-01-15T15:10:00Z")?;
    let valid_now = ts("2026-01-15T15:05:00Z")?;

    let approval = PlanApproval {
        approval_id: "apr-1".to_string(),
        plan_hash: "sha256:abc123".to_string(),
        policy_version: "auth_v1".to_string(),
        policy_hash: "sha256:pol123".to_string(),
        environment: maxfolio_accounting::LedgerEnvironment::Simulated,
        account_id: acct.clone(),
        approved_by: "operator".to_string(),
        approval_kind: maxfolio_engine::ApprovalKind::ManualPlan,
        approved_at,
        expires_at,
    };

    verify_plan_approval(
        &approval,
        "sha256:abc123",
        "auth_v1",
        "sha256:pol123",
        maxfolio_accounting::LedgerEnvironment::Simulated,
        &acct,
        valid_now,
        false,
    )?;

    // Post-dated approval: now < approved_at fails closed.
    let before_approved = ts("2026-01-15T14:59:59Z")?;
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            before_approved,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));

    // Boundary expiry: now == expires_at fails closed.
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            expires_at,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));

    // Tampered plan_hash fails closed.
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:tampered",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            valid_now,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));

    // Policy version / hash mismatch and revocation fail closed.
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:abc123",
            "auth_v2",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            valid_now,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol-stale",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            valid_now,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            valid_now,
            true,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));

    // Cross-environment replay fails closed.
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Live,
            &acct,
            valid_now,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));

    // Cross-account replay fails closed.
    assert!(matches!(
        verify_plan_approval(
            &approval,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &other_acct,
            valid_now,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));

    // Invalid window (expires_at <= approved_at) fails closed.
    let mut bad_window = approval.clone();
    bad_window.expires_at = approved_at;
    assert!(matches!(
        verify_plan_approval(
            &bad_window,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            approved_at,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));

    // Empty approval_id or plan_hash fails closed.
    let mut empty_id = approval;
    empty_id.approval_id = "   ".to_string();
    assert!(matches!(
        verify_plan_approval(
            &empty_id,
            "sha256:abc123",
            "auth_v1",
            "sha256:pol123",
            maxfolio_accounting::LedgerEnvironment::Simulated,
            &acct,
            valid_now,
            false,
        ),
        Err(EngineError::ApprovalInvalid { .. })
    ));
    Ok(())
}
