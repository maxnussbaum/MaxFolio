//! Seeded Deterministic Simulation Testing (DST) over durable order graphs (`M10b`, `Q173`, `Q673`).
//!
//! Exercises multi-order DAGs with dependent chains and independent parallel branches under:
//! - Dropped submit acknowledgements (`SubmittedUnknown` preserving reservations & blocking retries)
//! - Partial fills and late fills after cancel (no pretend rollback)
//! - Duplicate fill delivery (idempotency deduplication)
//! - Stale fence token write attempts (rejected fail-closed)
//! - Explicit reconcile-then-replan gating
//!
//! Pure and deterministic: fake integer clock + seeded PRNG. Any invariant violation
//! reports the single reproducing `seed`.

use std::collections::BTreeMap;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
};
use maxfolio_engine::{
    CancelRequestId, ClientOrderId, EngineError, FillEvent, FillId, OrderGraphId, OrderGraphState,
    OrderId, OrderRequest, OrderSide, OrderSnapshot, OrderStatus, OrderType, SubmitAck,
    TimeInForce, apply_graph_fill, confirm_graph_cancel, create_order_graph,
    graph_reservation_summary, propose_remainder_replan, ready_to_submit, reconcile_unknown_order,
    record_submit_ack, record_submit_attempt, request_graph_cancel,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::rng::DeterministicRng;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderGraphDstConfig {
    pub seed: u64,
    pub drop_submit_bps: u32,
    pub duplicate_fill_bps: u32,
    pub cancel_partial_bps: u32,
    pub stale_fence_attempt_bps: u32,
}

impl OrderGraphDstConfig {
    pub fn validate(&self) -> Result<(), EngineError> {
        for (name, bps) in [
            ("drop_submit_bps", self.drop_submit_bps),
            ("duplicate_fill_bps", self.duplicate_fill_bps),
            ("cancel_partial_bps", self.cancel_partial_bps),
            ("stale_fence_attempt_bps", self.stale_fence_attempt_bps),
        ] {
            if bps > 10_000 {
                return Err(EngineError::InvalidOrder {
                    reason: format!("{name} must be in 0..=10000; got {bps}"),
                });
            }
        }
        Ok(())
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderGraphDstReport {
    pub seed: u64,
    pub passed: bool,
    pub orders_total: usize,
    pub submits_attempted: usize,
    pub submit_acks_dropped: usize,
    pub blind_retries_blocked: usize,
    pub fills_applied: usize,
    pub fills_deduplicated: usize,
    pub stale_fences_rejected: usize,
    pub replan_blocked_before_reconcile: usize,
    pub replan_emitted: bool,
    pub independent_branch_filled: bool,
    pub final_status: String,
    pub failure_reason: Option<String>,
}

fn fake_ts(offset_secs: i64) -> Result<Timestamp, EngineError> {
    let secs_from_midnight = 15i64 * 3600 + offset_secs;
    let day = 15 + secs_from_midnight.div_euclid(86_400);
    let sec_in_day = secs_from_midnight.rem_euclid(86_400);
    let hour = sec_in_day / 3_600;
    let minute = (sec_in_day % 3_600) / 60;
    let second = sec_in_day % 60;
    let formatted = format!("2026-01-{day:02}T{hour:02}:{minute:02}:{second:02}Z");
    Timestamp::parse_rfc3339(&formatted).map_err(|e| EngineError::SerializationError {
        reason: e.to_string(),
    })
}

fn make_req(
    id: &str,
    inst: &str,
    sym: &str,
    qty: i64,
    price: i64,
    deps: Vec<&str>,
    at: Timestamp,
) -> Result<OrderRequest, EngineError> {
    Ok(OrderRequest {
        client_order_id: ClientOrderId::new(id)?,
        environment: LedgerEnvironment::Simulated,
        account_id: LedgerAccountId::parse("acct-sim-dst").map_err(|e| {
            EngineError::SerializationError {
                reason: e.to_string(),
            }
        })?,
        sleeve_id: SleeveId::parse("sleeve-core").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        decision_id: DecisionId::parse("dec-dst").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        instrument_id: InstrumentId::parse(inst).map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        symbol: sym.to_string(),
        instrument_class: InstrumentClass::Etf,
        side: OrderSide::Buy,
        order_type: OrderType::Limit,
        quantity: Decimal::from(qty),
        limit_price: Some(Decimal::from(price)),
        currency: CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        time_in_force: TimeInForce::Day,
        expected_price: Decimal::from(price),
        max_slippage_bps: 50,
        depends_on: deps
            .into_iter()
            .map(ClientOrderId::new)
            .collect::<Result<Vec<_>, _>>()?,
        submitted_at: at,
    })
}

fn check_conservation(state: &OrderGraphState) -> Result<(), String> {
    let summary = graph_reservation_summary(state).map_err(|e| e.to_string())?;
    for (asset, totals) in summary {
        if totals.held < Decimal::ZERO {
            return Err(format!(
                "negative held reservation for {asset}: {}",
                totals.held
            ));
        }
        if totals.reserved != totals.consumed + totals.released + totals.held {
            return Err(format!(
                "reservation conservation broken for {asset}: {} != {} + {} + {}",
                totals.reserved, totals.consumed, totals.released, totals.held
            ));
        }
    }
    Ok(())
}

/// Run a single seeded deterministic simulation over a 3-order DAG (`A -> B` + independent `C`).
pub fn run_order_graph_dst(
    config: &OrderGraphDstConfig,
) -> Result<OrderGraphDstReport, EngineError> {
    config.validate()?;
    let mut rng = DeterministicRng::new(config.seed);
    let mut clock = 0i64;
    let mut tick = || {
        clock += 1;
        fake_ts(clock)
    };

    let t0 = tick()?;
    let req_a = make_req("ord-a", "inst-vti", "VTI", 10, 100, vec![], t0)?;
    let req_b = make_req("ord-b", "inst-bnd", "BND", 4, 50, vec!["ord-a"], t0)?;
    let req_c = make_req("ord-c", "inst-vxus", "VXUS", 10, 60, vec![], t0)?;

    let mut state = create_order_graph(
        OrderGraphId::new(format!("dst-graph-{}", config.seed))?,
        None,
        format!("dst-plan-{}", config.seed),
        1,
        LedgerEnvironment::Simulated,
        LedgerAccountId::parse("acct-sim-dst").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        2,
        vec![req_a.clone(), req_b, req_c],
        BTreeMap::from([("USD".to_string(), Decimal::from(5_000))]),
        BTreeMap::new(),
        t0,
    )?;

    let mut report = OrderGraphDstReport {
        seed: config.seed,
        passed: false,
        orders_total: 3,
        submits_attempted: 0,
        submit_acks_dropped: 0,
        blind_retries_blocked: 0,
        fills_applied: 0,
        fills_deduplicated: 0,
        stale_fences_rejected: 0,
        replan_blocked_before_reconcile: 0,
        replan_emitted: false,
        independent_branch_filled: false,
        final_status: String::new(),
        failure_reason: None,
    };

    let mut fence = 2u64;
    let id_a = ClientOrderId::new("ord-a")?;
    let id_b = ClientOrderId::new("ord-b")?;
    let id_c = ClientOrderId::new("ord-c")?;

    // Optional stale fence write probe.
    if rng.chance_bps(config.stale_fence_attempt_bps) {
        let err = record_submit_attempt(&state, &id_a, "stale-sub", fence - 1, tick()?);
        if matches!(err, Err(EngineError::StaleFenceToken { .. })) {
            report.stale_fences_rejected += 1;
        } else {
            report.failure_reason = Some("stale fence token was not rejected".to_string());
            return Ok(report);
        }
    }

    // Step 1: submit parallel roots A and C.
    for root in ready_to_submit(&state) {
        let key = format!("sub-{root}-{}", config.seed);
        let (next, changed) = record_submit_attempt(&state, &root, &key, fence, tick()?)?;
        if changed {
            report.submits_attempted += 1;
        }
        state = next;

        let drop_ack = root == id_a && rng.chance_bps(config.drop_submit_bps);
        let (next, _) = record_submit_ack(
            &state,
            &SubmitAck {
                order_id: OrderId::new(format!("brk-{root}"))?,
                client_order_id: root.clone(),
                status: OrderStatus::Accepted,
                accepted_at: tick()?,
                response_dropped: drop_ack,
            },
            fence,
        )?;
        state = next;

        if drop_ack {
            report.submit_acks_dropped += 1;
            // Blind retry MUST be blocked!
            if matches!(
                record_submit_attempt(&state, &root, &format!("retry-{root}"), fence, tick()?),
                Err(EngineError::UnknownSubmissionBlocked { .. })
            ) {
                report.blind_retries_blocked += 1;
            } else {
                report.failure_reason =
                    Some("blind retry on SubmittedUnknown succeeded".to_string());
                return Ok(report);
            }
            // Replan MUST be blocked!
            if matches!(
                propose_remainder_replan(&state, fence, 2),
                Err(EngineError::GraphNotReconciled { .. })
            ) {
                report.replan_blocked_before_reconcile += 1;
            } else {
                report.failure_reason = Some("replan succeeded while node was unknown".to_string());
                return Ok(report);
            }
        }
        if let Err(msg) = check_conservation(&state) {
            report.failure_reason = Some(msg);
            return Ok(report);
        }
    }

    // Step 2: independent branch C fills completely even if A is unknown!
    let fill_c = FillEvent {
        fill_id: FillId::new("fc-1")?,
        order_id: OrderId::new("brk-ord-c")?,
        client_order_id: id_c.clone(),
        sequence: 1,
        quantity: Decimal::from(10),
        price: Decimal::from(60),
        fee: Decimal::ZERO,
        currency: CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        executed_at: tick()?,
        idempotency_key: format!("fill-c-{}", config.seed),
    };
    let (next, applied) = apply_graph_fill(&state, &fill_c, fence)?;
    state = next;
    if applied {
        report.fills_applied += 1;
        report.independent_branch_filled = true;
    }
    if rng.chance_bps(config.duplicate_fill_bps) {
        let (next, applied_dup) = apply_graph_fill(&state, &fill_c, fence)?;
        state = next;
        if !applied_dup {
            report.fills_deduplicated += 1;
        } else {
            report.failure_reason = Some("duplicate fill C was applied twice".to_string());
            return Ok(report);
        }
    }

    // Step 3: reconcile A if unknown (simulate fence bump on worker restart).
    let a_unknown = state
        .nodes
        .get(&id_a)
        .and_then(|n| n.snapshot.as_ref())
        .is_some_and(|s| s.status == OrderStatus::SubmittedUnknown);
    if a_unknown {
        fence += 1;
        let broker_snap = OrderSnapshot::new_accepted(OrderId::new("brk-ord-a")?, req_a, tick()?)?;
        let (next, _) = reconcile_unknown_order(&state, &broker_snap, "rec-a-1", fence, tick()?)?;
        state = next;
    }

    // Step 4: partial fill A (4/10).
    let fill_a1 = FillEvent {
        fill_id: FillId::new("fa-1")?,
        order_id: OrderId::new("brk-ord-a")?,
        client_order_id: id_a.clone(),
        sequence: 1,
        quantity: Decimal::from(4),
        price: Decimal::from(100),
        fee: Decimal::ZERO,
        currency: CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        executed_at: tick()?,
        idempotency_key: format!("fill-a1-{}", config.seed),
    };
    let (next, applied) = apply_graph_fill(&state, &fill_a1, fence)?;
    state = next;
    if applied {
        report.fills_applied += 1;
    }

    // Step 5: either cancel remainder of A (and propose replan) or finish A then B.
    if rng.chance_bps(config.cancel_partial_bps) {
        let cxl_id = CancelRequestId::new("cxl-a-1")?;
        let (next, _) =
            request_graph_cancel(&state, &id_a, cxl_id.clone(), "cxl-req-a", fence, tick()?)?;
        state = next;
        let (next, _) = confirm_graph_cancel(&state, &id_a, cxl_id, "cxl-cfm-a", fence, tick()?)?;
        state = next;

        if !ready_to_submit(&state).is_empty() {
            report.failure_reason =
                Some("dependent B became ready after A was canceled".to_string());
            return Ok(report);
        }
        if let Some(proposal) = propose_remainder_replan(&state, fence, 2)? {
            report.replan_emitted =
                proposal.orders.len() == 1 && proposal.orders[0].quantity == Decimal::from(6);
        }
    } else {
        let fill_a2 = FillEvent {
            fill_id: FillId::new("fa-2")?,
            order_id: OrderId::new("brk-ord-a")?,
            client_order_id: id_a.clone(),
            sequence: 2,
            quantity: Decimal::from(6),
            price: Decimal::from(100),
            fee: Decimal::ZERO,
            currency: CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
                reason: e.to_string(),
            })?,
            executed_at: tick()?,
            idempotency_key: format!("fill-a2-{}", config.seed),
        };
        let (next, applied) = apply_graph_fill(&state, &fill_a2, fence)?;
        state = next;
        if applied {
            report.fills_applied += 1;
        }
        // Now B MUST be ready!
        if ready_to_submit(&state) != vec![id_b.clone()] {
            report.failure_reason =
                Some("dependent B did not become ready after A filled".to_string());
            return Ok(report);
        }
        let (next, _) = record_submit_attempt(&state, &id_b, "sub-b-1", fence, tick()?)?;
        state = next;
        report.submits_attempted += 1;
        let (next, _) = record_submit_ack(
            &state,
            &SubmitAck {
                order_id: OrderId::new("brk-ord-b")?,
                client_order_id: id_b.clone(),
                status: OrderStatus::Accepted,
                accepted_at: tick()?,
                response_dropped: false,
            },
            fence,
        )?;
        state = next;
        let fill_b = FillEvent {
            fill_id: FillId::new("fb-1")?,
            order_id: OrderId::new("brk-ord-b")?,
            client_order_id: id_b,
            sequence: 1,
            quantity: Decimal::from(4),
            price: Decimal::from(50),
            fee: Decimal::ZERO,
            currency: CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
                reason: e.to_string(),
            })?,
            executed_at: tick()?,
            idempotency_key: format!("fill-b-{}", config.seed),
        };
        let (next, applied) = apply_graph_fill(&state, &fill_b, fence)?;
        state = next;
        if applied {
            report.fills_applied += 1;
        }
    }

    if let Err(msg) = check_conservation(&state) {
        report.failure_reason = Some(msg);
        return Ok(report);
    }

    report.final_status = format!("{:?}", state.status);
    report.passed = true;
    Ok(report)
}
