//! TDD integration & regression tests for the durable order graph coordinator (`M10b`, `Q155`-`Q161`).

use std::collections::BTreeMap;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
};
use maxfolio_engine::{
    CancelRequestId, ClientOrderId, EngineError, FillEvent, FillId, GraphStatus, OrderGraphId,
    OrderId, OrderRequest, OrderSide, OrderSnapshot, OrderStatus, OrderType, ReservationKind,
    SubmitAck, TimeInForce, apply_fill, apply_graph_fill, confirm_graph_cancel, create_order_graph,
    propose_remainder_replan, ready_to_submit, reconcile_unknown_order, record_submit_ack,
    record_submit_attempt, request_graph_cancel,
};
use rust_decimal::Decimal;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn ts(raw: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
    Ok(Timestamp::parse_rfc3339(raw)?)
}

fn dec(raw: &str) -> Result<Decimal, Box<dyn std::error::Error>> {
    Ok(raw.parse()?)
}

fn make_order(
    client_order_id: &str,
    instrument_id: &str,
    symbol: &str,
    side: OrderSide,
    qty: &str,
    price: &str,
    depends_on: Vec<&str>,
) -> Result<OrderRequest, Box<dyn std::error::Error>> {
    Ok(OrderRequest {
        client_order_id: ClientOrderId::new(client_order_id)?,
        environment: LedgerEnvironment::Simulated,
        account_id: LedgerAccountId::parse("acct-sim-1")?,
        sleeve_id: SleeveId::parse("sleeve-core")?,
        decision_id: DecisionId::parse("dec-1")?,
        instrument_id: InstrumentId::parse(instrument_id)?,
        symbol: symbol.to_string(),
        instrument_class: InstrumentClass::Etf,
        side,
        order_type: OrderType::Limit,
        quantity: dec(qty)?,
        limit_price: Some(dec(price)?),
        currency: CurrencyCode::parse("USD")?,
        time_in_force: TimeInForce::Day,
        expected_price: dec(price)?,
        max_slippage_bps: 50,
        depends_on: depends_on
            .into_iter()
            .map(ClientOrderId::new)
            .collect::<Result<Vec<_>, _>>()?,
        submitted_at: ts("2026-01-15T15:00:00Z")?,
    })
}

fn cash_map(amount: &str) -> Result<BTreeMap<String, Decimal>, Box<dyn std::error::Error>> {
    Ok(BTreeMap::from([("USD".to_string(), dec(amount)?)]))
}

fn lot_map(
    entries: &[(&str, &str)],
) -> Result<BTreeMap<String, Decimal>, Box<dyn std::error::Error>> {
    let mut map = BTreeMap::new();
    for (k, v) in entries {
        map.insert((*k).to_string(), dec(v)?);
    }
    Ok(map)
}

#[allow(clippy::too_many_arguments)]
fn make_fill(
    fill_id: &str,
    order_id: &str,
    client_order_id: &str,
    seq: u64,
    qty: &str,
    price: &str,
    fee: &str,
    key: &str,
    at: &str,
) -> Result<FillEvent, Box<dyn std::error::Error>> {
    Ok(FillEvent {
        fill_id: FillId::new(fill_id)?,
        order_id: OrderId::new(order_id)?,
        client_order_id: ClientOrderId::new(client_order_id)?,
        sequence: seq,
        quantity: dec(qty)?,
        price: dec(price)?,
        fee: dec(fee)?,
        currency: CurrencyCode::parse("USD")?,
        executed_at: ts(at)?,
        idempotency_key: key.to_string(),
    })
}

#[test]
fn dependent_and_parallel_branches_isolate_unknown_node() -> TestResult {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    )?;
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "5",
        "50",
        vec!["ord-a"],
    )?;
    let c = make_order(
        "ord-c",
        "inst-vxus",
        "VXUS",
        OrderSide::Buy,
        "10",
        "60",
        vec![],
    )?;

    let state = create_order_graph(
        OrderGraphId::new("graph-1")?,
        None,
        "plan-hash-1".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1")?,
        1,
        vec![a, b, c],
        cash_map("5000")?,
        lot_map(&[])?,
        ts("2026-01-15T15:00:00Z")?,
    )?;

    let ord_a = ClientOrderId::new("ord-a")?;
    let ord_c = ClientOrderId::new("ord-c")?;
    assert_eq!(ready_to_submit(&state), vec![ord_a.clone(), ord_c.clone()]);

    let (state, changed) =
        record_submit_attempt(&state, &ord_a, "sub-a-1", 1, ts("2026-01-15T15:00:01Z")?)?;
    assert!(changed);

    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a")?,
            client_order_id: ord_a.clone(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z")?,
            response_dropped: true,
        },
        1,
    )?;

    assert_eq!(state.status, GraphStatus::BlockedUnknown);

    let node_a = state.nodes.get(&ord_a).ok_or("missing ord-a")?;
    assert_eq!(
        node_a.snapshot.as_ref().ok_or("missing snap")?.status,
        OrderStatus::SubmittedUnknown
    );
    assert_eq!(node_a.reservations[0].kind, ReservationKind::Cash);
    assert_eq!(node_a.reservations[0].active_held()?, dec("1000")?);

    let err = record_submit_attempt(
        &state,
        &ord_a,
        "sub-a-retry",
        1,
        ts("2026-01-15T15:00:03Z")?,
    );
    assert!(matches!(
        err,
        Err(EngineError::UnknownSubmissionBlocked { .. })
    ));

    assert_eq!(ready_to_submit(&state), vec![ord_c.clone()]);

    let err = propose_remainder_replan(&state, 1, 2);
    assert!(matches!(err, Err(EngineError::GraphNotReconciled { .. })));

    let (state, _) =
        record_submit_attempt(&state, &ord_c, "sub-c-1", 1, ts("2026-01-15T15:00:04Z")?)?;
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-c")?,
            client_order_id: ord_c.clone(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:05Z")?,
            response_dropped: false,
        },
        1,
    )?;
    let (state, applied) = apply_graph_fill(
        &state,
        &make_fill(
            "f-c-1",
            "brk-c",
            "ord-c",
            1,
            "10",
            "60",
            "0",
            "fill-c-1",
            "2026-01-15T15:00:06Z",
        )?,
        1,
    )?;
    assert!(applied);
    let node_c = state.nodes.get(&ord_c).ok_or("missing ord-c")?;
    assert_eq!(
        node_c.snapshot.as_ref().ok_or("missing snap")?.status,
        OrderStatus::Filled
    );
    assert_eq!(node_c.reservations[0].active_held()?, dec("0")?);
    Ok(())
}

#[test]
fn partial_fill_cancel_reconcile_then_replan_remainder() -> TestResult {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    )?;
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "4",
        "50",
        vec!["ord-a"],
    )?;

    let ord_a = ClientOrderId::new("ord-a")?;
    let state = create_order_graph(
        OrderGraphId::new("graph-2")?,
        None,
        "plan-hash-2".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1")?,
        10,
        vec![a.clone(), b],
        cash_map("2000")?,
        lot_map(&[])?,
        ts("2026-01-15T15:00:00Z")?,
    )?;

    let (state, _) =
        record_submit_attempt(&state, &ord_a, "sub-a-1", 10, ts("2026-01-15T15:00:01Z")?)?;
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a")?,
            client_order_id: ord_a.clone(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z")?,
            response_dropped: true,
        },
        10,
    )?;

    let broker_snap =
        OrderSnapshot::new_accepted(OrderId::new("brk-a")?, a, ts("2026-01-15T15:00:02Z")?)?;
    let fill_a1 = make_fill(
        "f-a-1",
        "brk-a",
        "ord-a",
        1,
        "4",
        "100",
        "0",
        "fill-a-1",
        "2026-01-15T15:00:05Z",
    )?;
    let (broker_snap, _) = apply_fill(&broker_snap, &fill_a1)?;

    let (state, changed) = reconcile_unknown_order(
        &state,
        &broker_snap,
        "rec-a-1",
        10,
        ts("2026-01-15T15:00:06Z")?,
    )?;
    assert!(changed);

    let res_a = &state.nodes.get(&ord_a).ok_or("missing ord-a")?.reservations[0];
    assert_eq!(res_a.consumed_qty, dec("400")?);
    assert_eq!(res_a.active_held()?, dec("600")?);

    let (state_dup, applied) = apply_graph_fill(&state, &fill_a1, 10)?;
    assert!(!applied);
    assert_eq!(state_dup.nodes, state.nodes);

    let (state, _) = request_graph_cancel(
        &state,
        &ord_a,
        CancelRequestId::new("cxl-a-1")?,
        "cxl-req-a-1",
        10,
        ts("2026-01-15T15:00:07Z")?,
    )?;
    let (state, _) = confirm_graph_cancel(
        &state,
        &ord_a,
        CancelRequestId::new("cxl-a-1")?,
        "cxl-cfm-a-1",
        10,
        ts("2026-01-15T15:00:08Z")?,
    )?;

    let res_a = &state.nodes.get(&ord_a).ok_or("missing ord-a")?.reservations[0];
    assert_eq!(res_a.consumed_qty, dec("400")?);
    assert_eq!(res_a.released_qty, dec("600")?);
    assert_eq!(res_a.active_held()?, dec("0")?);

    let (state, late_applied) = apply_graph_fill(
        &state,
        &make_fill(
            "f-a-late",
            "brk-a",
            "ord-a",
            2,
            "1",
            "100",
            "0",
            "fill-a-late",
            "2026-01-15T15:00:09Z",
        )?,
        10,
    )?;
    assert!(late_applied);
    let node_a = state.nodes.get(&ord_a).ok_or("missing ord-a")?;
    let snap_a = node_a.snapshot.as_ref().ok_or("missing snap")?;
    assert_eq!(snap_a.filled_qty, dec("5")?);
    assert_eq!(snap_a.remaining_qty, dec("5")?);
    assert_eq!(snap_a.status, OrderStatus::Canceled);

    assert!(ready_to_submit(&state).is_empty());
    assert_eq!(state.status, GraphStatus::Reconciled);

    let proposal = propose_remainder_replan(&state, 10, 2)?.ok_or("missing proposal")?;
    assert_eq!(proposal.parent_graph_id, OrderGraphId::new("graph-2")?);
    assert_eq!(proposal.proposed_version, 2);
    assert_eq!(proposal.orders.len(), 1);
    assert_eq!(proposal.orders[0].quantity, dec("5")?);
    Ok(())
}

#[test]
fn stale_fence_token_and_insufficient_reservations_fail_closed() -> TestResult {
    let sell = make_order(
        "ord-sell",
        "inst-vti",
        "VTI",
        OrderSide::Sell,
        "10",
        "100",
        vec![],
    )?;

    let err = create_order_graph(
        OrderGraphId::new("graph-bad")?,
        None,
        "plan-hash-bad".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1")?,
        5,
        vec![sell.clone()],
        cash_map("0")?,
        lot_map(&[("inst-vti", "9")])?,
        ts("2026-01-15T15:00:00Z")?,
    );
    assert!(matches!(err, Err(EngineError::InsufficientPosition { .. })));

    let state = create_order_graph(
        OrderGraphId::new("graph-ok")?,
        None,
        "plan-hash-ok".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1")?,
        5,
        vec![sell],
        cash_map("0")?,
        lot_map(&[("inst-vti", "10")])?,
        ts("2026-01-15T15:00:00Z")?,
    )?;

    let err = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-sell")?,
        "sub-stale",
        4,
        ts("2026-01-15T15:00:01Z")?,
    );
    assert!(matches!(err, Err(EngineError::StaleFenceToken { .. })));
    Ok(())
}

#[test]
fn review_regressions_ack_reconcile_and_dependent_release_fail_closed() -> TestResult {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    )?;
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "4",
        "50",
        vec!["ord-a"],
    )?;
    let ord_a = ClientOrderId::new("ord-a")?;
    let ord_b = ClientOrderId::new("ord-b")?;

    let state = create_order_graph(
        OrderGraphId::new("graph-reg")?,
        None,
        "plan-hash-reg".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1")?,
        1,
        vec![a.clone(), b],
        cash_map("2000")?,
        lot_map(&[])?,
        ts("2026-01-15T15:00:00Z")?,
    )?;

    let err = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a")?,
            client_order_id: ord_a.clone(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:01Z")?,
            response_dropped: false,
        },
        1,
    );
    assert!(matches!(
        err,
        Err(EngineError::InvalidStateTransition { .. })
    ));

    let (state, _) =
        record_submit_attempt(&state, &ord_a, "sub-a-1", 1, ts("2026-01-15T15:00:01Z")?)?;
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a")?,
            client_order_id: ord_a.clone(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z")?,
            response_dropped: false,
        },
        1,
    )?;

    let err = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a-2")?,
            client_order_id: ord_a.clone(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:03Z")?,
            response_dropped: false,
        },
        1,
    );
    assert!(matches!(
        err,
        Err(EngineError::InvalidStateTransition { .. })
    ));

    let snap = OrderSnapshot::new_accepted(OrderId::new("brk-a")?, a, ts("2026-01-15T15:00:02Z")?)?;
    let err = reconcile_unknown_order(
        &state,
        &snap,
        "rec-bad-state",
        1,
        ts("2026-01-15T15:00:04Z")?,
    );
    assert!(matches!(
        err,
        Err(EngineError::InvalidStateTransition { .. })
    ));

    let (state, _) = request_graph_cancel(
        &state,
        &ord_a,
        CancelRequestId::new("cxl-a")?,
        "cxl-req-a",
        1,
        ts("2026-01-15T15:00:05Z")?,
    )?;
    let (state, _) = confirm_graph_cancel(
        &state,
        &ord_a,
        CancelRequestId::new("cxl-a")?,
        "cxl-cfm-a",
        1,
        ts("2026-01-15T15:00:06Z")?,
    )?;
    let node_b = state.nodes.get(&ord_b).ok_or("missing ord-b")?;
    assert!(node_b.blocked_by_dependency);
    assert_eq!(node_b.reservations[0].active_held()?, dec("0")?);
    assert_eq!(node_b.reservations[0].released_qty, dec("200")?);
    Ok(())
}

#[test]
fn transitive_three_node_chain_releases_all_downstream_reservations() -> TestResult {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    )?;
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "4",
        "50",
        vec!["ord-a"],
    )?;
    let c = make_order(
        "ord-c",
        "inst-vxus",
        "VXUS",
        OrderSide::Buy,
        "5",
        "60",
        vec!["ord-b"],
    )?;
    let ord_a = ClientOrderId::new("ord-a")?;
    let ord_b = ClientOrderId::new("ord-b")?;
    let ord_c = ClientOrderId::new("ord-c")?;

    let state = create_order_graph(
        OrderGraphId::new("graph-chain")?,
        None,
        "plan-hash-chain".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1")?,
        1,
        vec![a, b, c],
        cash_map("2000")?,
        lot_map(&[])?,
        ts("2026-01-15T15:00:00Z")?,
    )?;

    let (state, _) =
        record_submit_attempt(&state, &ord_a, "sub-a-1", 1, ts("2026-01-15T15:00:01Z")?)?;
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a")?,
            client_order_id: ord_a.clone(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z")?,
            response_dropped: false,
        },
        1,
    )?;
    let (state, _) = request_graph_cancel(
        &state,
        &ord_a,
        CancelRequestId::new("cxl-a")?,
        "cxl-req-a",
        1,
        ts("2026-01-15T15:00:03Z")?,
    )?;
    let (state, _) = confirm_graph_cancel(
        &state,
        &ord_a,
        CancelRequestId::new("cxl-a")?,
        "cxl-cfm-a",
        1,
        ts("2026-01-15T15:00:04Z")?,
    )?;

    let node_b = state.nodes.get(&ord_b).ok_or("missing ord-b")?;
    let node_c = state.nodes.get(&ord_c).ok_or("missing ord-c")?;
    assert!(node_b.blocked_by_dependency);
    assert!(node_c.blocked_by_dependency);
    assert_eq!(node_b.reservations[0].active_held()?, dec("0")?);
    assert_eq!(node_c.reservations[0].active_held()?, dec("0")?);
    assert_eq!(node_c.reservations[0].released_qty, dec("300")?);
    Ok(())
}
