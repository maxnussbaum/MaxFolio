//! Seeded Deterministic Simulation Testing (DST) runner (`M06b`, `Q173`, `Q523`, `Q524`, `Q673`).
//!
//! Runs a clean baseline `LocalBrokerSimulator` alongside a fault-injected simulator
//! on the exact same logical order/fill/cancel plan using a fake clock and seeded PRNG.
//! Any parity divergence reports the single reproducing `seed`.

use std::collections::BTreeMap;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, SleeveId, Timestamp,
};
use maxfolio_engine::{
    BrokerPort, CancelRequestId, ClientOrderId, CostModelConfig, EngineError, FillId, OrderId,
    OrderRequest, OrderSide, OrderType, PlanApproval, TimeInForce,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::broker::{LocalBrokerSimulator, SimulatorConfig};
use crate::faults::{FaultAction, FaultProfile};
use crate::rng::DeterministicRng;

const MAX_ORDERS: usize = 50;
const MAX_FILLS_PER_ORDER: usize = 10;
const INSTRUMENTS: [(&str, &str, i64); 3] = [
    ("inst-vti", "VTI", 100),
    ("inst-vxus", "VXUS", 60),
    ("inst-bnd", "BND", 75),
];

/// Configuration for a seeded DST scenario (`Q673`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct DstConfig {
    pub seed: u64,
    pub order_count: usize,
    pub max_fills_per_order: usize,
    #[serde(with = "rust_decimal::serde::str")]
    pub initial_cash: Decimal,
    pub drop_submit_bps: u32,
    pub drop_cancel_bps: u32,
    pub duplicate_fill_bps: u32,
    pub delay_fill_bps: u32,
    pub crash_restart_bps: u32,
    pub reorder_fills: bool,
    pub include_approval_checks: bool,
}

impl DstConfig {
    pub fn validate(&self) -> Result<(), EngineError> {
        if self.order_count == 0 || self.order_count > MAX_ORDERS {
            return Err(EngineError::InvalidOrder {
                reason: format!(
                    "order_count must be in 1..={MAX_ORDERS}; got {}",
                    self.order_count
                ),
            });
        }
        if self.max_fills_per_order == 0 || self.max_fills_per_order > MAX_FILLS_PER_ORDER {
            return Err(EngineError::InvalidOrder {
                reason: format!(
                    "max_fills_per_order must be in 1..={MAX_FILLS_PER_ORDER}; got {}",
                    self.max_fills_per_order
                ),
            });
        }
        if self.initial_cash < Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: "initial_cash must be non-negative".to_string(),
            });
        }
        for (name, bps) in [
            ("drop_submit_bps", self.drop_submit_bps),
            ("drop_cancel_bps", self.drop_cancel_bps),
            ("duplicate_fill_bps", self.duplicate_fill_bps),
            ("delay_fill_bps", self.delay_fill_bps),
            ("crash_restart_bps", self.crash_restart_bps),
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
pub struct DstStepRecord {
    pub step: usize,
    pub at: String,
    pub kind: String,
    pub order_id: Option<String>,
    pub detail: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct DstReport {
    pub seed: u64,
    pub passed: bool,
    pub orders_submitted: usize,
    pub fills_attempted: usize,
    pub fills_applied: usize,
    pub fills_deduplicated: usize,
    pub delayed_flushed: usize,
    pub submit_responses_dropped: usize,
    pub cancel_responses_dropped: usize,
    pub restarts_performed: usize,
    pub blind_retries_blocked: usize,
    pub approval_rejections: usize,
    pub baseline_cash: String,
    pub faulty_cash: String,
    pub baseline_positions: BTreeMap<String, String>,
    pub faulty_positions: BTreeMap<String, String>,
    pub baseline_filled_qty: BTreeMap<String, String>,
    pub faulty_filled_qty: BTreeMap<String, String>,
    pub baseline_trade_count: usize,
    pub faulty_trade_count: usize,
    pub fault_event_count: usize,
    pub steps: Vec<DstStepRecord>,
    pub failure_reason: Option<String>,
}

struct PlannedFill {
    order_idx: usize,
    fill_id: FillId,
    quantity: Decimal,
    price: Decimal,
    fee: Decimal,
    at: Timestamp,
}

struct PlannedOrder {
    request: OrderRequest,
    cancel_after_fills: bool,
    cancel_id: CancelRequestId,
    cancel_at: Timestamp,
    fills: Vec<PlannedFill>,
}

fn fake_ts(offset_secs: i64) -> Result<Timestamp, EngineError> {
    // Pure integer clock anchored at 2026-01-15T15:00:00Z (zero external crates).
    let secs_from_midnight = 15i64 * 3600 + offset_secs;
    let day_offset = secs_from_midnight.div_euclid(86_400);
    let sec_in_day = secs_from_midnight.rem_euclid(86_400);
    let hour = sec_in_day / 3_600;
    let minute = (sec_in_day % 3_600) / 60;
    let second = sec_in_day % 60;
    let day = 15 + day_offset;
    if !(1..=31).contains(&day) {
        return Err(EngineError::SerializationError {
            reason: format!("fake clock offset out of single-month range: {offset_secs}"),
        });
    }
    let formatted = format!("2026-01-{day:02}T{hour:02}:{minute:02}:{second:02}Z");
    Timestamp::parse_rfc3339(&formatted).map_err(|e| EngineError::SerializationError {
        reason: e.to_string(),
    })
}

fn restart_from_checkpoint(
    sim: &LocalBrokerSimulator,
) -> Result<LocalBrokerSimulator, EngineError> {
    let checkpoint = sim.export_checkpoint()?;
    LocalBrokerSimulator::from_checkpoint(&checkpoint)
}

fn build_plan(
    config: &DstConfig,
    account_id: &LedgerAccountId,
) -> Result<Vec<PlannedOrder>, EngineError> {
    let mut rng = DeterministicRng::new(config.seed ^ 0xD570_0001);
    let mut clock_secs = 0i64;
    let mut plan = Vec::with_capacity(config.order_count);

    for idx in 0..config.order_count {
        let (inst_id_raw, symbol, base_price) = INSTRUMENTS[idx % INSTRUMENTS.len()];
        let num_fills = 1 + (rng.next_bounded(config.max_fills_per_order as u64) as usize);
        let mut fills = Vec::with_capacity(num_fills);
        let mut fill_sum = 0i64;

        for f_idx in 0..num_fills {
            clock_secs += 15;
            let qty = 1 + (rng.next_bounded(5) as i64);
            fill_sum += qty;
            let price_delta_cents = (rng.next_bounded(201) as i64) - 100;
            let price = Decimal::new(base_price * 100 + price_delta_cents, 2);
            let fee = Decimal::new(rng.next_bounded(50) as i64, 2);
            fills.push(PlannedFill {
                order_idx: idx,
                fill_id: FillId::new(format!(
                    "dst-s{}-o{}-f{}",
                    config.seed % 100_000,
                    idx + 1,
                    f_idx + 1
                ))?,
                quantity: Decimal::from(qty),
                price,
                fee,
                at: fake_ts(clock_secs)?,
            });
        }

        // Leave an unfilled remainder on every other order so cancel-remainder paths execute.
        let extra_qty = if idx % 2 == 0 {
            1 + (rng.next_bounded(4) as i64)
        } else {
            0
        };
        let ordered_qty = fill_sum + extra_qty;
        let submitted_at = fake_ts(idx as i64 * 5)?;
        let decision_id_raw = format!("dec-dst-{}", idx + 1);
        let request = OrderRequest {
            client_order_id: ClientOrderId::new(format!("dst-ord-{}", idx + 1))?,
            environment: LedgerEnvironment::Simulated,
            account_id: account_id.clone(),
            sleeve_id: SleeveId::parse("sleeve-dst").map_err(|e| {
                EngineError::SerializationError {
                    reason: e.to_string(),
                }
            })?,
            decision_id: DecisionId::parse(&decision_id_raw).map_err(|e| {
                EngineError::SerializationError {
                    reason: e.to_string(),
                }
            })?,
            instrument_id: InstrumentId::parse(inst_id_raw).map_err(|e| {
                EngineError::SerializationError {
                    reason: e.to_string(),
                }
            })?,
            symbol: symbol.to_string(),
            instrument_class: InstrumentClass::Etf,
            side: OrderSide::Buy,
            order_type: OrderType::Market,
            quantity: Decimal::from(ordered_qty),
            limit_price: None,
            currency: CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
                reason: e.to_string(),
            })?,
            time_in_force: TimeInForce::Day,
            expected_price: Decimal::from(base_price),
            max_slippage_bps: 100,
            depends_on: vec![],
            submitted_at,
        };

        clock_secs += 10;
        plan.push(PlannedOrder {
            request,
            cancel_after_fills: extra_qty > 0,
            cancel_id: CancelRequestId::new(format!("dst-cxl-{}", idx + 1))?,
            cancel_at: fake_ts(clock_secs)?,
            fills,
        });
    }

    Ok(plan)
}

fn collect_filled_by_client_id(sim: &LocalBrokerSimulator) -> BTreeMap<String, String> {
    let mut out = BTreeMap::new();
    for snap in sim.orders.values() {
        out.insert(
            snap.client_order_id.to_string(),
            snap.filled_qty.normalize().to_string(),
        );
    }
    out
}

fn collect_positions(sim: &LocalBrokerSimulator) -> BTreeMap<String, String> {
    sim.positions
        .iter()
        .map(|(k, v)| {
            let norm = v
                .parse::<Decimal>()
                .map(|d| d.normalize().to_string())
                .unwrap_or_else(|_| v.clone());
            (k.clone(), norm)
        })
        .collect()
}

fn run_approval_negative_checks(
    sim: &mut LocalBrokerSimulator,
    account_id: &LedgerAccountId,
    now: Timestamp,
    steps: &mut Vec<DstStepRecord>,
) -> Result<usize, EngineError> {
    let mut rejected = 0usize;
    let probe_req = OrderRequest {
        client_order_id: ClientOrderId::new("dst-apr-probe")?,
        environment: LedgerEnvironment::Simulated,
        account_id: account_id.clone(),
        sleeve_id: SleeveId::parse("sleeve-dst").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        decision_id: DecisionId::parse("dec-apr-probe").map_err(|e| {
            EngineError::SerializationError {
                reason: e.to_string(),
            }
        })?,
        instrument_id: InstrumentId::parse("inst-vti").map_err(|e| {
            EngineError::SerializationError {
                reason: e.to_string(),
            }
        })?,
        symbol: "VTI".to_string(),
        instrument_class: InstrumentClass::Etf,
        side: OrderSide::Buy,
        order_type: OrderType::Market,
        quantity: Decimal::ONE,
        limit_price: None,
        currency: CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?,
        time_in_force: TimeInForce::Day,
        expected_price: Decimal::from(100),
        max_slippage_bps: 50,
        depends_on: vec![],
        submitted_at: now,
    };

    let approved_at = fake_ts(-600)?;
    let valid_expires = fake_ts(600)?;
    let expired_at = fake_ts(0)?;
    let other_acct =
        LedgerAccountId::parse("acct-other-dst").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?;

    let bad_cases = [
        (
            "expired_approval",
            PlanApproval {
                approval_id: "apr-exp".to_string(),
                plan_hash: "sha256:dst-plan".to_string(),
                policy_version: "auth_v1".to_string(),
                policy_hash: "sha256:dst-pol".to_string(),
                environment: LedgerEnvironment::Simulated,
                account_id: account_id.clone(),
                approved_by: "dst-harness".to_string(),
                approval_kind: maxfolio_engine::ApprovalKind::PaperAuto,
                approved_at,
                expires_at: expired_at,
            },
            "sha256:dst-plan",
        ),
        (
            "tampered_plan_hash",
            PlanApproval {
                approval_id: "apr-hash".to_string(),
                plan_hash: "sha256:stale-plan".to_string(),
                policy_version: "auth_v1".to_string(),
                policy_hash: "sha256:dst-pol".to_string(),
                environment: LedgerEnvironment::Simulated,
                account_id: account_id.clone(),
                approved_by: "dst-harness".to_string(),
                approval_kind: maxfolio_engine::ApprovalKind::PaperAuto,
                approved_at,
                expires_at: valid_expires,
            },
            "sha256:dst-plan",
        ),
        (
            "wrong_environment",
            PlanApproval {
                approval_id: "apr-env".to_string(),
                plan_hash: "sha256:dst-plan".to_string(),
                policy_version: "auth_v1".to_string(),
                policy_hash: "sha256:dst-pol".to_string(),
                environment: LedgerEnvironment::Live,
                account_id: account_id.clone(),
                approved_by: "dst-harness".to_string(),
                approval_kind: maxfolio_engine::ApprovalKind::PaperAuto,
                approved_at,
                expires_at: valid_expires,
            },
            "sha256:dst-plan",
        ),
        (
            "wrong_account",
            PlanApproval {
                approval_id: "apr-acct".to_string(),
                plan_hash: "sha256:dst-plan".to_string(),
                policy_version: "auth_v1".to_string(),
                policy_hash: "sha256:dst-pol".to_string(),
                environment: LedgerEnvironment::Simulated,
                account_id: other_acct,
                approved_by: "dst-harness".to_string(),
                approval_kind: maxfolio_engine::ApprovalKind::PaperAuto,
                approved_at,
                expires_at: valid_expires,
            },
            "sha256:dst-plan",
        ),
    ];

    for (label, approval, expected_hash) in bad_cases {
        match sim.submit_order_with_approval(
            &probe_req,
            &approval,
            expected_hash,
            "auth_v1",
            "sha256:dst-pol",
            now,
            false,
        ) {
            Err(EngineError::ApprovalInvalid { .. }) => {
                rejected += 1;
                steps.push(DstStepRecord {
                    step: steps.len() + 1,
                    at: now.to_string(),
                    kind: "approval_rejected".to_string(),
                    order_id: None,
                    detail: format!("{label} rejected fail-closed"),
                });
            }
            Ok(_) => {
                return Err(EngineError::ApprovalInvalid {
                    reason: format!("expected {label} to fail closed, but submit succeeded"),
                });
            }
            Err(other) => return Err(other),
        }
    }

    Ok(rejected)
}

/// Execute a deterministic baseline-vs-faulty simulation scenario (`Q673`).
pub fn run_dst_scenario(config: &DstConfig) -> Result<DstReport, EngineError> {
    config.validate()?;
    let account_id =
        LedgerAccountId::parse("acct-sim-dst").map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })?;
    let currency = CurrencyCode::parse("USD").map_err(|e| EngineError::SerializationError {
        reason: e.to_string(),
    })?;

    let plan = build_plan(config, &account_id)?;

    // 1. Clean baseline run (no faults, no restarts, in-order fills).
    let mut baseline = LocalBrokerSimulator::new(SimulatorConfig {
        source_id: "dst-baseline".to_string(),
        account_id: account_id.clone(),
        environment: LedgerEnvironment::Simulated,
        currency,
        initial_cash: config.initial_cash,
        initial_positions: BTreeMap::new(),
        seed: config.seed,
        cost_model: CostModelConfig::default_synthetic(),
        fault_profile: FaultProfile::none(),
    })?;

    let mut base_order_ids: Vec<OrderId> = Vec::with_capacity(plan.len());
    for p in &plan {
        let ack = baseline.submit_order(&p.request)?;
        base_order_ids.push(ack.order_id);
    }
    for (idx, p) in plan.iter().enumerate() {
        for f in &p.fills {
            let _ = baseline.execute_fill(
                &base_order_ids[idx],
                f.quantity,
                f.price,
                f.fee,
                f.at,
                Some(f.fill_id.clone()),
            )?;
        }
        if p.cancel_after_fills {
            let _ = baseline.cancel_order(&base_order_ids[idx], &p.cancel_id, p.cancel_at)?;
        }
    }

    // 2. Fault-injected run with restarts at every external-effect boundary.
    let mut faulty = LocalBrokerSimulator::new(SimulatorConfig {
        source_id: "dst-faulty".to_string(),
        account_id: account_id.clone(),
        environment: LedgerEnvironment::Simulated,
        currency,
        initial_cash: config.initial_cash,
        initial_positions: BTreeMap::new(),
        seed: config.seed,
        cost_model: CostModelConfig::default_synthetic(),
        fault_profile: FaultProfile {
            next_submit_fault: FaultAction::None,
            next_cancel_fault: FaultAction::None,
            next_fill_fault: FaultAction::None,
            drop_submit_bps: config.drop_submit_bps,
            duplicate_fill_bps: config.duplicate_fill_bps,
            delay_fill_bps: config.delay_fill_bps,
        },
    })?;

    let mut driver_rng = DeterministicRng::new(config.seed ^ 0xF417_9900);
    let mut steps: Vec<DstStepRecord> = Vec::new();
    let mut approval_rejections = 0usize;
    let mut submit_responses_dropped = 0usize;
    let mut cancel_responses_dropped = 0usize;
    let mut restarts_performed = 0usize;
    let mut blind_retries_blocked = 0usize;
    let mut fills_attempted = 0usize;
    let mut fills_applied = 0usize;
    let mut fills_deduplicated = 0usize;
    let mut delayed_flushed = 0usize;

    if config.include_approval_checks {
        approval_rejections =
            run_approval_negative_checks(&mut faulty, &account_id, fake_ts(0)?, &mut steps)?;
    }

    let mut faulty_order_ids: Vec<OrderId> = Vec::with_capacity(plan.len());
    for p in &plan {
        let ack = faulty.submit_order(&p.request)?;
        faulty_order_ids.push(ack.order_id.clone());

        if ack.response_dropped {
            submit_responses_dropped += 1;
            steps.push(DstStepRecord {
                step: steps.len() + 1,
                at: p.request.submitted_at.to_string(),
                kind: "submit_dropped".to_string(),
                order_id: Some(ack.order_id.to_string()),
                detail: "submit ack dropped; order marked submitted_unknown".to_string(),
            });

            // Blind retry before restart must be blocked (Q159).
            match faulty.submit_order(&p.request) {
                Err(EngineError::UnknownSubmissionBlocked { .. }) => blind_retries_blocked += 1,
                Err(other) => return Err(other),
                Ok(_) => {
                    return Err(EngineError::InvalidStateTransition {
                        from: maxfolio_engine::OrderStatus::SubmittedUnknown,
                        action: "blind_retry_before_restart",
                    });
                }
            }

            // Restart immediately after acceptance (Q524).
            faulty = restart_from_checkpoint(&faulty)?;
            restarts_performed += 1;
            steps.push(DstStepRecord {
                step: steps.len() + 1,
                at: p.request.submitted_at.to_string(),
                kind: "restart_after_accept".to_string(),
                order_id: Some(ack.order_id.to_string()),
                detail: "restored simulator from checkpoint after acceptance".to_string(),
            });

            // Blind retry after restart must STILL be blocked until reconciled.
            match faulty.submit_order(&p.request) {
                Err(EngineError::UnknownSubmissionBlocked { .. }) => blind_retries_blocked += 1,
                Err(other) => return Err(other),
                Ok(_) => {
                    return Err(EngineError::InvalidStateTransition {
                        from: maxfolio_engine::OrderStatus::SubmittedUnknown,
                        action: "blind_retry_after_restart",
                    });
                }
            }

            let _ = faulty.reconcile_unknown_orders(p.request.submitted_at);
        } else if driver_rng.chance_bps(config.crash_restart_bps) {
            faulty = restart_from_checkpoint(&faulty)?;
            restarts_performed += 1;
        }
    }

    // Collect all fills into a deterministic delivery sequence, optionally shuffled when reorder_fills is true.
    let mut delivery_order: Vec<&PlannedFill> = plan.iter().flat_map(|p| p.fills.iter()).collect();
    if config.reorder_fills && delivery_order.len() > 1 {
        let mut i = delivery_order.len();
        while i > 1 {
            let j = driver_rng.next_bounded(i as u64) as usize;
            i -= 1;
            delivery_order.swap(i, j);
        }
    }

    for f in delivery_order {
        fills_attempted += 1;
        let oid = &faulty_order_ids[f.order_idx];
        let (_snap, _ev, applied, _fe) = faulty.execute_fill(
            oid,
            f.quantity,
            f.price,
            f.fee,
            f.at,
            Some(f.fill_id.clone()),
        )?;
        if applied {
            fills_applied += 1;
        } else {
            fills_deduplicated += 1;
        }

        // Periodically replay a duplicate of the just-delivered fill directly.
        if driver_rng.chance_bps(config.duplicate_fill_bps) {
            let (_s2, _e2, dup_applied, _fe2) = faulty.execute_fill(
                oid,
                f.quantity,
                f.price,
                f.fee,
                f.at,
                Some(f.fill_id.clone()),
            )?;
            if dup_applied {
                fills_applied += 1;
            } else {
                fills_deduplicated += 1;
            }
        }

        if driver_rng.chance_bps(config.crash_restart_bps) {
            faulty = restart_from_checkpoint(&faulty)?;
            restarts_performed += 1;
        }
    }

    // Execute cancel-remainder steps (including dropped cancel acks & checkpoint restart).
    for (idx, p) in plan.iter().enumerate() {
        if !p.cancel_after_fills {
            continue;
        }
        if driver_rng.chance_bps(config.drop_cancel_bps) {
            faulty.fault_profile.next_cancel_fault = FaultAction::DropCancelResponse;
        }
        let outcome = faulty.cancel_order(&faulty_order_ids[idx], &p.cancel_id, p.cancel_at)?;
        if outcome.response_dropped {
            cancel_responses_dropped += 1;
            faulty = restart_from_checkpoint(&faulty)?;
            restarts_performed += 1;
            steps.push(DstStepRecord {
                step: steps.len() + 1,
                at: p.cancel_at.to_string(),
                kind: "cancel_dropped_restart".to_string(),
                order_id: Some(faulty_order_ids[idx].to_string()),
                detail: "cancel response dropped; restarted from checkpoint".to_string(),
            });
        }
    }

    // Final drain of delayed & duplicate fills (reordered deterministically when enabled).
    if !faulty.pending_fills.is_empty() {
        let pending_count = faulty.pending_fills.len();
        let applied_from_queue = faulty.flush_pending_fills(config.reorder_fills)?;
        delayed_flushed += applied_from_queue;
        fills_applied += applied_from_queue;
        fills_deduplicated += pending_count.saturating_sub(applied_from_queue);
        steps.push(DstStepRecord {
            step: steps.len() + 1,
            at: fake_ts(9_999)?.to_string(),
            kind: "pending_fills_flushed".to_string(),
            order_id: None,
            detail: format!(
                "flushed {pending_count} pending fill(s), applied {applied_from_queue} new"
            ),
        });
    }

    let final_ts = fake_ts(10_000)?;
    let _ = faulty.reconcile_unknown_orders(final_ts);
    let base_snap = baseline.snapshot(final_ts)?;
    let faulty_snap = faulty.snapshot(final_ts)?;

    let baseline_cash = baseline.cash_balance.normalize().to_string();
    let faulty_cash = faulty.cash_balance.normalize().to_string();
    let baseline_positions = collect_positions(&baseline);
    let faulty_positions = collect_positions(&faulty);
    let baseline_filled_qty = collect_filled_by_client_id(&baseline);
    let faulty_filled_qty = collect_filled_by_client_id(&faulty);
    let baseline_trade_count = base_snap.trades.len();
    let faulty_trade_count = faulty_snap.trades.len();

    let mut mismatches = Vec::new();
    if baseline_cash != faulty_cash {
        mismatches.push(format!(
            "cash mismatch: baseline={baseline_cash}, faulty={faulty_cash}"
        ));
    }
    if baseline_positions != faulty_positions {
        mismatches.push("positions mismatch".to_string());
    }
    if baseline_filled_qty != faulty_filled_qty {
        mismatches.push("filled_qty mismatch".to_string());
    }
    if baseline_trade_count != faulty_trade_count {
        mismatches.push(format!(
            "trade_count mismatch: baseline={baseline_trade_count}, faulty={faulty_trade_count}"
        ));
    }

    let passed = mismatches.is_empty();
    let failure_reason = if passed {
        None
    } else {
        Some(format!("seed={}: {}", config.seed, mismatches.join("; ")))
    };

    Ok(DstReport {
        seed: config.seed,
        passed,
        orders_submitted: plan.len(),
        fills_attempted,
        fills_applied,
        fills_deduplicated,
        delayed_flushed,
        submit_responses_dropped,
        cancel_responses_dropped,
        restarts_performed,
        blind_retries_blocked,
        approval_rejections,
        baseline_cash,
        faulty_cash,
        baseline_positions,
        faulty_positions,
        baseline_filled_qty,
        faulty_filled_qty,
        baseline_trade_count,
        faulty_trade_count,
        fault_event_count: faulty.fault_events.len(),
        steps,
        failure_reason,
    })
}
