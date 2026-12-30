//! TDD integration tests for the durable order graph coordinator (`M10b`, `Q155`-`Q161`).

use std::collections::BTreeMap;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
};
use maxfolio_engine::{
    CancelRequestId, ClientOrderId, EngineError, FillEvent, FillId, GraphStatus, OrderGraphId,
    OrderId, OrderRequest, OrderSide, OrderSnapshot, OrderStatus, OrderType, ReservationKind,
    SubmitAck, TimeInForce, apply_graph_fill, confirm_graph_cancel, create_order_graph,
    propose_remainder_replan, ready_to_submit, reconcile_unknown_order, record_submit_ack,
    record_submit_attempt, request_graph_cancel,
};
use rust_decimal::Decimal;

fn ts(raw: &str) -> Timestamp {
    Timestamp::parse_rfc3339(raw).expect("valid timestamp")
}

fn dec(raw: &str) -> Decimal {
    raw.parse().expect("valid decimal")
}

fn make_order(
    client_order_id: &str,
    instrument_id: &str,
    symbol: &str,
    side: OrderSide,
    qty: &str,
    price: &str,
    depends_on: Vec<&str>,
) -> OrderRequest {
    OrderRequest {
        client_order_id: ClientOrderId::new(client_order_id).unwrap(),
        environment: LedgerEnvironment::Simulated,
        account_id: LedgerAccountId::parse("acct-sim-1").unwrap(),
        sleeve_id: SleeveId::parse("sleeve-core").unwrap(),
        decision_id: DecisionId::parse("dec-1").unwrap(),
        instrument_id: InstrumentId::parse(instrument_id).unwrap(),
        symbol: symbol.to_string(),
        instrument_class: InstrumentClass::Etf,
        side,
        order_type: OrderType::Limit,
        quantity: dec(qty),
        limit_price: Some(dec(price)),
        currency: CurrencyCode::parse("USD").unwrap(),
        time_in_force: TimeInForce::Day,
        expected_price: dec(price),
        max_slippage_bps: 50,
        depends_on: depends_on
            .into_iter()
            .map(|d| ClientOrderId::new(d).unwrap())
            .collect(),
        submitted_at: ts("2026-01-15T15:00:00Z"),
    }
}

fn cash_map(amount: &str) -> BTreeMap<String, Decimal> {
    BTreeMap::from([("USD".to_string(), dec(amount))])
}

fn lot_map(entries: &[(&str, &str)]) -> BTreeMap<String, Decimal> {
    entries
        .iter()
        .map(|(k, v)| ((*k).to_string(), dec(v)))
        .collect()
}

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
) -> FillEvent {
    FillEvent {
        fill_id: FillId::new(fill_id).unwrap(),
        order_id: OrderId::new(order_id).unwrap(),
        client_order_id: ClientOrderId::new(client_order_id).unwrap(),
        sequence: seq,
        quantity: dec(qty),
        price: dec(price),
        fee: dec(fee),
        currency: CurrencyCode::parse("USD").unwrap(),
        executed_at: ts(at),
        idempotency_key: key.to_string(),
    }
}

#[test]
fn dependent_and_parallel_branches_isolate_unknown_node() {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    );
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "5",
        "50",
        vec!["ord-a"],
    );
    let c = make_order(
        "ord-c",
        "inst-vxus",
        "VXUS",
        OrderSide::Buy,
        "10",
        "60",
        vec![],
    );

    let state = create_order_graph(
        OrderGraphId::new("graph-1").unwrap(),
        None,
        "plan-hash-1".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1").unwrap(),
        1,
        vec![a, b, c],
        cash_map("5000"),
        lot_map(&[]),
        ts("2026-01-15T15:00:00Z"),
    )
    .unwrap();

    // Parallel roots A and C are ready; dependent B is not.
    let ready = ready_to_submit(&state);
    assert_eq!(
        ready,
        vec![
            ClientOrderId::new("ord-a").unwrap(),
            ClientOrderId::new("ord-c").unwrap()
        ]
    );

    // Submit A -> ack dropped (SubmittedUnknown).
    let (state, changed) = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        "sub-a-1",
        1,
        ts("2026-01-15T15:00:01Z"),
    )
    .unwrap();
    assert!(changed);

    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a").unwrap(),
            client_order_id: ClientOrderId::new("ord-a").unwrap(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z"),
            response_dropped: true,
        },
        1,
    )
    .unwrap();

    assert_eq!(state.status, GraphStatus::BlockedUnknown);

    // Unknown node A preserves its full $1000 cash reservation.
    let node_a = state
        .nodes
        .get(&ClientOrderId::new("ord-a").unwrap())
        .unwrap();
    assert_eq!(
        node_a.snapshot.as_ref().unwrap().status,
        OrderStatus::SubmittedUnknown
    );
    assert_eq!(node_a.reservations.len(), 1);
    assert_eq!(node_a.reservations[0].kind, ReservationKind::Cash);
    assert_eq!(node_a.reservations[0].active_held().unwrap(), dec("1000"));

    // Blind retry on A is blocked.
    let err = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        "sub-a-retry",
        1,
        ts("2026-01-15T15:00:03Z"),
    )
    .unwrap_err();
    assert!(matches!(err, EngineError::UnknownSubmissionBlocked { .. }));

    // Dependent B is blocked, but independent branch C remains ready and can finish!
    let ready = ready_to_submit(&state);
    assert_eq!(ready, vec![ClientOrderId::new("ord-c").unwrap()]);

    // Replan is blocked while A is SubmittedUnknown.
    let err = propose_remainder_replan(&state, 1, 2).unwrap_err();
    assert!(matches!(err, EngineError::GraphNotReconciled { .. }));

    // Submit and fill C completely while A is still unknown.
    let (state, _) = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-c").unwrap(),
        "sub-c-1",
        1,
        ts("2026-01-15T15:00:04Z"),
    )
    .unwrap();
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-c").unwrap(),
            client_order_id: ClientOrderId::new("ord-c").unwrap(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:05Z"),
            response_dropped: false,
        },
        1,
    )
    .unwrap();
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
        ),
        1,
    )
    .unwrap();
    assert!(applied);
    assert_eq!(
        state
            .nodes
            .get(&ClientOrderId::new("ord-c").unwrap())
            .unwrap()
            .snapshot
            .as_ref()
            .unwrap()
            .status,
        OrderStatus::Filled
    );
    // C reservation fully consumed; held is 0.
    assert_eq!(
        state
            .nodes
            .get(&ClientOrderId::new("ord-c").unwrap())
            .unwrap()
            .reservations[0]
            .active_held()
            .unwrap(),
        dec("0")
    );
}

#[test]
fn partial_fill_cancel_reconcile_then_replan_remainder() {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    );
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "4",
        "50",
        vec!["ord-a"],
    );

    let state = create_order_graph(
        OrderGraphId::new("graph-2").unwrap(),
        None,
        "plan-hash-2".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1").unwrap(),
        10,
        vec![a.clone(), b],
        cash_map("2000"),
        lot_map(&[]),
        ts("2026-01-15T15:00:00Z"),
    )
    .unwrap();

    // Submit A -> dropped ack -> SubmittedUnknown
    let (state, _) = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        "sub-a-1",
        10,
        ts("2026-01-15T15:00:01Z"),
    )
    .unwrap();
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a").unwrap(),
            client_order_id: ClientOrderId::new("ord-a").unwrap(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z"),
            response_dropped: true,
        },
        10,
    )
    .unwrap();

    // Reconcile A with broker truth showing partial fill of 4/10 shares.
    let mut broker_snap = OrderSnapshot::new_accepted(
        OrderId::new("brk-a").unwrap(),
        a,
        ts("2026-01-15T15:00:02Z"),
    )
    .unwrap();
    let (broker_snap_filled, _) = maxfolio_engine::apply_fill(
        &broker_snap,
        &make_fill(
            "f-a-1",
            "brk-a",
            "ord-a",
            1,
            "4",
            "100",
            "0",
            "fill-a-1",
            "2026-01-15T15:00:05Z",
        ),
    )
    .unwrap();
    broker_snap = broker_snap_filled;

    let (state, changed) = reconcile_unknown_order(
        &state,
        &broker_snap,
        "rec-a-1",
        10,
        ts("2026-01-15T15:00:06Z"),
    )
    .unwrap();
    assert!(changed);

    // Reservation reflects 400 consumed, 600 still held.
    let res_a = &state
        .nodes
        .get(&ClientOrderId::new("ord-a").unwrap())
        .unwrap()
        .reservations[0];
    assert_eq!(res_a.consumed_qty, dec("400"));
    assert_eq!(res_a.active_held().unwrap(), dec("600"));

    // Duplicate fill replay is an idempotent no-op.
    let (state_dup, applied) = apply_graph_fill(
        &state,
        &make_fill(
            "f-a-1",
            "brk-a",
            "ord-a",
            1,
            "4",
            "100",
            "0",
            "fill-a-1",
            "2026-01-15T15:00:05Z",
        ),
        10,
    )
    .unwrap();
    assert!(!applied);
    assert_eq!(state_dup.nodes, state.nodes);

    // Request and confirm cancel on remaining 6 shares.
    let (state, _) = request_graph_cancel(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        CancelRequestId::new("cxl-a-1").unwrap(),
        "cxl-req-a-1",
        10,
        ts("2026-01-15T15:00:07Z"),
    )
    .unwrap();
    let (state, _) = confirm_graph_cancel(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        CancelRequestId::new("cxl-a-1").unwrap(),
        "cxl-cfm-a-1",
        10,
        ts("2026-01-15T15:00:08Z"),
    )
    .unwrap();

    // Confirmed fill preserved (400 consumed); only unexecuted remainder (600) released.
    let res_a = &state
        .nodes
        .get(&ClientOrderId::new("ord-a").unwrap())
        .unwrap()
        .reservations[0];
    assert_eq!(res_a.consumed_qty, dec("400"));
    assert_eq!(res_a.released_qty, dec("600"));
    assert_eq!(res_a.active_held().unwrap(), dec("0"));

    // Late fill arriving after cancel is STILL recorded (Q157: no pretend rollback).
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
        ),
        10,
    )
    .unwrap();
    assert!(late_applied);
    let node_a = state
        .nodes
        .get(&ClientOrderId::new("ord-a").unwrap())
        .unwrap();
    assert_eq!(node_a.snapshot.as_ref().unwrap().filled_qty, dec("5"));
    assert_eq!(node_a.snapshot.as_ref().unwrap().remaining_qty, dec("5"));
    assert_eq!(
        node_a.snapshot.as_ref().unwrap().status,
        OrderStatus::Canceled
    );

    // Dependent B is blocked because A was canceled with unfilled remainder.
    assert!(ready_to_submit(&state).is_empty());
    assert_eq!(state.status, GraphStatus::Reconciled);

    // Replan proposal now succeeds and emits remainder of 5 shares linked to parent graph.
    let proposal = propose_remainder_replan(&state, 10, 2).unwrap().unwrap();
    assert_eq!(
        proposal.parent_graph_id,
        OrderGraphId::new("graph-2").unwrap()
    );
    assert_eq!(proposal.proposed_version, 2);
    assert_eq!(proposal.orders.len(), 1);
    assert_eq!(proposal.orders[0].quantity, dec("5"));
}

#[test]
fn stale_fence_token_and_insufficient_reservations_fail_closed() {
    let sell = make_order(
        "ord-sell",
        "inst-vti",
        "VTI",
        OrderSide::Sell,
        "10",
        "100",
        vec![],
    );

    // Insufficient lot reservation fails closed.
    let err = create_order_graph(
        OrderGraphId::new("graph-bad").unwrap(),
        None,
        "plan-hash-bad".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1").unwrap(),
        5,
        vec![sell.clone()],
        cash_map("0"),
        lot_map(&[("inst-vti", "9")]),
        ts("2026-01-15T15:00:00Z"),
    )
    .unwrap_err();
    assert!(matches!(err, EngineError::InsufficientPosition { .. }));

    // With sufficient lots, create succeeds with fence token 5.
    let state = create_order_graph(
        OrderGraphId::new("graph-ok").unwrap(),
        None,
        "plan-hash-ok".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1").unwrap(),
        5,
        vec![sell],
        cash_map("0"),
        lot_map(&[("inst-vti", "10")]),
        ts("2026-01-15T15:00:00Z"),
    )
    .unwrap();

    // Lower fence token is rejected (Q160/Q161).
    let err = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-sell").unwrap(),
        "sub-stale",
        4,
        ts("2026-01-15T15:00:01Z"),
    )
    .unwrap_err();
    assert!(matches!(err, EngineError::StaleFenceToken { .. }));
}

#[test]
fn review_regressions_ack_reconcile_and_dependent_release_fail_closed() {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    );
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "4",
        "50",
        vec!["ord-a"],
    );

    let state = create_order_graph(
        OrderGraphId::new("graph-reg").unwrap(),
        None,
        "plan-hash-reg".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1").unwrap(),
        1,
        vec![a.clone(), b],
        cash_map("2000"),
        lot_map(&[]),
        ts("2026-01-15T15:00:00Z"),
    )
    .unwrap();

    // Finding #3: ack before submit attempt fails closed.
    let err = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a").unwrap(),
            client_order_id: ClientOrderId::new("ord-a").unwrap(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:01Z"),
            response_dropped: false,
        },
        1,
    )
    .unwrap_err();
    assert!(matches!(err, EngineError::InvalidStateTransition { .. }));

    // Submit A -> accepted.
    let (state, _) = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        "sub-a-1",
        1,
        ts("2026-01-15T15:00:01Z"),
    )
    .unwrap();
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a").unwrap(),
            client_order_id: ClientOrderId::new("ord-a").unwrap(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z"),
            response_dropped: false,
        },
        1,
    )
    .unwrap();

    // Finding #3: second ack with different order_id cannot overwrite Accepted order.
    let err = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a-2").unwrap(),
            client_order_id: ClientOrderId::new("ord-a").unwrap(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:03Z"),
            response_dropped: false,
        },
        1,
    )
    .unwrap_err();
    assert!(matches!(err, EngineError::InvalidStateTransition { .. }));

    // Finding #2: reconcile_unknown_order rejects non-unknown (Accepted) order.
    let snap = OrderSnapshot::new_accepted(
        OrderId::new("brk-a").unwrap(),
        a,
        ts("2026-01-15T15:00:02Z"),
    )
    .unwrap();
    let err = reconcile_unknown_order(
        &state,
        &snap,
        "rec-bad-state",
        1,
        ts("2026-01-15T15:00:04Z"),
    )
    .unwrap_err();
    assert!(matches!(err, EngineError::InvalidStateTransition { .. }));

    // Finding #4: canceling A releases dependent B's pending reservation (Quint parity).
    let (state, _) = request_graph_cancel(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        CancelRequestId::new("cxl-a").unwrap(),
        "cxl-req-a",
        1,
        ts("2026-01-15T15:00:05Z"),
    )
    .unwrap();
    let (state, _) = confirm_graph_cancel(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        CancelRequestId::new("cxl-a").unwrap(),
        "cxl-cfm-a",
        1,
        ts("2026-01-15T15:00:06Z"),
    )
    .unwrap();
    let node_b = state
        .nodes
        .get(&ClientOrderId::new("ord-b").unwrap())
        .unwrap();
    assert!(node_b.blocked_by_dependency);
    assert_eq!(node_b.reservations[0].active_held().unwrap(), dec("0"));
    assert_eq!(node_b.reservations[0].released_qty, dec("200"));
}

#[test]
fn transitive_three_node_chain_releases_all_downstream_reservations() {
    let a = make_order(
        "ord-a",
        "inst-vti",
        "VTI",
        OrderSide::Buy,
        "10",
        "100",
        vec![],
    );
    let b = make_order(
        "ord-b",
        "inst-bnd",
        "BND",
        OrderSide::Buy,
        "4",
        "50",
        vec!["ord-a"],
    );
    let c = make_order(
        "ord-c",
        "inst-vxus",
        "VXUS",
        OrderSide::Buy,
        "5",
        "60",
        vec!["ord-b"],
    );

    let state = create_order_graph(
        OrderGraphId::new("graph-chain").unwrap(),
        None,
        "plan-hash-chain".to_string(),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-1").unwrap(),
        1,
        vec![a, b, c],
        cash_map("2000"),
        lot_map(&[]),
        ts("2026-01-15T15:00:00Z"),
    )
    .unwrap();

    let (state, _) = record_submit_attempt(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        "sub-a-1",
        1,
        ts("2026-01-15T15:00:01Z"),
    )
    .unwrap();
    let (state, _) = record_submit_ack(
        &state,
        &SubmitAck {
            order_id: OrderId::new("brk-a").unwrap(),
            client_order_id: ClientOrderId::new("ord-a").unwrap(),
            status: OrderStatus::Accepted,
            accepted_at: ts("2026-01-15T15:00:02Z"),
            response_dropped: false,
        },
        1,
    )
    .unwrap();
    let (state, _) = request_graph_cancel(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        CancelRequestId::new("cxl-a").unwrap(),
        "cxl-req-a",
        1,
        ts("2026-01-15T15:00:03Z"),
    )
    .unwrap();
    let (state, _) = confirm_graph_cancel(
        &state,
        &ClientOrderId::new("ord-a").unwrap(),
        CancelRequestId::new("cxl-a").unwrap(),
        "cxl-cfm-a",
        1,
        ts("2026-01-15T15:00:04Z"),
    )
    .unwrap();

    let node_b = state
        .nodes
        .get(&ClientOrderId::new("ord-b").unwrap())
        .unwrap();
    let node_c = state
        .nodes
        .get(&ClientOrderId::new("ord-c").unwrap())
        .unwrap();
    assert!(node_b.blocked_by_dependency);
    assert!(node_c.blocked_by_dependency);
    assert_eq!(node_b.reservations[0].active_held().unwrap(), dec("0"));
    assert_eq!(node_c.reservations[0].active_held().unwrap(), dec("0"));
    assert_eq!(node_c.reservations[0].released_qty, dec("300"));
}
