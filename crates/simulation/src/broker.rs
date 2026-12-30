//! Deterministic local brokerage simulator implementing `maxfolio_engine::BrokerPort` (`Q488`, `Q173`).

use std::collections::BTreeMap;

use maxfolio_accounting::{
    ExternalBrokerSnapshot, ExternalCashSnapshot, ExternalPositionSnapshot, ExternalTradeRecord,
    HistoryCompletenessFlag, LedgerEnvironment,
};
use maxfolio_domain::{
    CurrencyCode, FixedDecimal, InstrumentId, LedgerAccountId, MAX_SCALE, Timestamp,
};
use maxfolio_engine::{
    BrokerPort, CancelOutcome, CancelRequestId, CostModelConfig, EngineError, FillEvent, FillId,
    OrderId, OrderRequest, OrderSide, OrderSnapshot, OrderStatus, OrderType, PlanApproval,
    PredictedCost, SubmitAck, apply_fill, confirm_cancel, estimate_order_cost, request_cancel,
    verify_plan_approval,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::faults::{FaultAction, FaultEvent, FaultProfile};
use crate::rng::DeterministicRng;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SimulatorConfig {
    pub source_id: String,
    pub account_id: LedgerAccountId,
    pub environment: LedgerEnvironment,
    pub currency: CurrencyCode,
    #[serde(with = "rust_decimal::serde::str")]
    pub initial_cash: Decimal,
    #[serde(default)]
    pub initial_positions: BTreeMap<String, String>,
    pub seed: u64,
    #[serde(default = "CostModelConfig::default_synthetic")]
    pub cost_model: CostModelConfig,
    #[serde(default)]
    pub fault_profile: FaultProfile,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct LocalBrokerSimulator {
    pub source_id: String,
    pub account_id: LedgerAccountId,
    pub environment: LedgerEnvironment,
    pub currency: CurrencyCode,
    #[serde(with = "rust_decimal::serde::str")]
    pub cash_balance: Decimal,
    pub positions: BTreeMap<String, String>,
    pub orders: BTreeMap<String, OrderSnapshot>,
    pub client_to_order_id: BTreeMap<String, String>,
    pub predicted_costs: BTreeMap<String, PredictedCost>,
    pub pending_fills: Vec<FillEvent>,
    pub seen_fill_ids: BTreeMap<String, FillEvent>,
    pub fault_profile: FaultProfile,
    pub fault_events: Vec<FaultEvent>,
    pub rng: DeterministicRng,
    pub sequence: u64,
    pub next_order_num: u64,
    pub next_fill_num: u64,
}

fn decimal_to_fixed(val: Decimal) -> Result<FixedDecimal, EngineError> {
    let raw = val.normalize().to_string();
    let scale = match raw.split_once('.') {
        Some((_, frac)) => frac.len().min(MAX_SCALE as usize) as u8,
        None => 0,
    };
    FixedDecimal::parse(&raw, scale).map_err(|e| EngineError::SerializationError {
        reason: e.to_string(),
    })
}

fn parse_pos_qty(raw: &str) -> Result<Decimal, EngineError> {
    raw.parse::<Decimal>()
        .map_err(|e| EngineError::SerializationError {
            reason: format!("invalid position quantity {raw:?}: {e}"),
        })
}

impl LocalBrokerSimulator {
    /// Creates a new simulator strictly scoped to `LedgerEnvironment::Simulated` (`Q135`).
    pub fn new(config: SimulatorConfig) -> Result<Self, EngineError> {
        if config.environment != LedgerEnvironment::Simulated {
            return Err(EngineError::EnvironmentDenied {
                reason: format!(
                    "LocalBrokerSimulator only allows Simulated environment; got {:?}",
                    config.environment
                ),
            });
        }
        if config.initial_cash < Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: "initial_cash must be non-negative".to_string(),
            });
        }
        for (inst_key, raw_qty) in &config.initial_positions {
            InstrumentId::parse(inst_key).map_err(|e| EngineError::InvalidOrder {
                reason: format!("invalid initial position instrument_id {inst_key:?}: {e}"),
            })?;
            let qty = parse_pos_qty(raw_qty)?;
            if qty < Decimal::ZERO {
                return Err(EngineError::InvalidOrder {
                    reason: "initial position quantities must be non-negative".to_string(),
                });
            }
        }

        Ok(Self {
            source_id: config.source_id,
            account_id: config.account_id,
            environment: LedgerEnvironment::Simulated,
            currency: config.currency,
            cash_balance: config.initial_cash,
            positions: config.initial_positions,
            orders: BTreeMap::new(),
            client_to_order_id: BTreeMap::new(),
            predicted_costs: BTreeMap::new(),
            pending_fills: Vec::new(),
            seen_fill_ids: BTreeMap::new(),
            fault_profile: config.fault_profile,
            fault_events: Vec::new(),
            rng: DeterministicRng::new(config.seed),
            sequence: 0,
            next_order_num: 1,
            next_fill_num: 1,
        })
    }

    pub fn export_checkpoint(&self) -> Result<String, EngineError> {
        serde_json::to_string(self).map_err(|e| EngineError::SerializationError {
            reason: e.to_string(),
        })
    }

    pub fn from_checkpoint(json: &str) -> Result<Self, EngineError> {
        let sim: Self =
            serde_json::from_str(json).map_err(|e| EngineError::SerializationError {
                reason: e.to_string(),
            })?;
        if sim.environment != LedgerEnvironment::Simulated {
            return Err(EngineError::EnvironmentDenied {
                reason: "checkpoint environment is not Simulated".to_string(),
            });
        }
        Ok(sim)
    }

    pub fn set_fault_profile(&mut self, profile: FaultProfile) {
        self.fault_profile = profile;
    }

    fn next_seq(&mut self) -> u64 {
        self.sequence = self.sequence.saturating_add(1);
        self.sequence
    }

    fn record_fault(
        &mut self,
        boundary: &str,
        action: FaultAction,
        order_id: Option<String>,
        detail: impl Into<String>,
        recorded_at: Timestamp,
    ) -> FaultEvent {
        let seq = self.next_seq();
        let ev = FaultEvent {
            sequence: seq,
            boundary: boundary.to_string(),
            action,
            order_id,
            detail: detail.into(),
            recorded_at,
        };
        self.fault_events.push(ev.clone());
        ev
    }

    pub fn position_qty(&self, instrument_id: &str) -> Result<Decimal, EngineError> {
        match self.positions.get(instrument_id) {
            Some(raw) => parse_pos_qty(raw),
            None => Ok(Decimal::ZERO),
        }
    }

    /// Submit an order with optional reference quote price to also store predicted cost.
    pub fn submit_order_with_quote(
        &mut self,
        request: &OrderRequest,
        quote_price: Decimal,
        adv_quantity: Decimal,
        cost_model: &CostModelConfig,
    ) -> Result<(SubmitAck, Option<FaultEvent>), EngineError> {
        if request.environment != LedgerEnvironment::Simulated {
            return Err(EngineError::EnvironmentDenied {
                reason: format!(
                    "order environment {:?} denied by LocalBrokerSimulator",
                    request.environment
                ),
            });
        }
        if request.account_id != self.account_id {
            return Err(EngineError::EnvironmentDenied {
                reason: format!(
                    "order account_id {} does not match simulator account {}",
                    request.account_id, self.account_id
                ),
            });
        }
        if request.currency != self.currency {
            return Err(EngineError::InvalidOrder {
                reason: format!(
                    "order currency {} does not match simulator currency {}",
                    request.currency, self.currency
                ),
            });
        }
        request.validate()?;

        // Idempotency by client_order_id: reject if already submitted_unknown (blocks blind retry!).
        if let Some(existing_id) = self
            .client_to_order_id
            .get(request.client_order_id.as_str())
            && let Some(existing) = self.orders.get(existing_id)
        {
            if existing.submission_unknown {
                return Err(EngineError::UnknownSubmissionBlocked {
                    order_id: existing.order_id.to_string(),
                });
            }
            return Err(EngineError::DuplicateClientOrderId {
                client_order_id: request.client_order_id.to_string(),
            });
        }

        // Pre-flight cash/position check for long-only simulated account.
        let ref_price = request.limit_price.unwrap_or(quote_price);
        match request.side {
            OrderSide::Buy => {
                let required = request.quantity.checked_mul(ref_price).ok_or(
                    EngineError::ArithmeticOverflow {
                        context: "buy_required_cash",
                    },
                )?;
                if required > self.cash_balance {
                    return Err(EngineError::InsufficientCash {
                        required: required.to_string(),
                        available: self.cash_balance.to_string(),
                    });
                }
            }
            OrderSide::Sell => {
                let available = self.position_qty(request.instrument_id.as_str())?;
                if request.quantity > available {
                    return Err(EngineError::InsufficientPosition {
                        instrument_id: request.instrument_id.to_string(),
                        required: request.quantity.to_string(),
                        available: available.to_string(),
                    });
                }
            }
        }

        let order_id = OrderId::new(format!(
            "sim-ord-{}-{}",
            self.account_id, self.next_order_num
        ))?;
        self.next_order_num = self.next_order_num.saturating_add(1);

        let pred = estimate_order_cost(request, quote_price, adv_quantity, cost_model)?;
        self.predicted_costs.insert(order_id.to_string(), pred);

        let scripted =
            std::mem::replace(&mut self.fault_profile.next_submit_fault, FaultAction::None);
        let injected_fault = if scripted != FaultAction::None {
            scripted
        } else if self.rng.chance_bps(self.fault_profile.drop_submit_bps) {
            FaultAction::DropSubmitResponse
        } else {
            FaultAction::None
        };

        let drop_or_crash = matches!(
            injected_fault,
            FaultAction::DropSubmitResponse | FaultAction::CrashAfterAccept
        );

        let snap = if drop_or_crash {
            OrderSnapshot::new_submitted_unknown(
                order_id.clone(),
                request.clone(),
                request.submitted_at,
            )?
        } else {
            OrderSnapshot::new_accepted(order_id.clone(), request.clone(), request.submitted_at)?
        };

        self.client_to_order_id
            .insert(request.client_order_id.to_string(), order_id.to_string());
        self.orders.insert(order_id.to_string(), snap);

        let fault_event = if drop_or_crash {
            Some(self.record_fault(
                "submit_order",
                injected_fault,
                Some(order_id.to_string()),
                "broker accepted order but response was dropped/crashed; marked submitted_unknown",
                request.submitted_at,
            ))
        } else {
            None
        };

        let ack = SubmitAck {
            order_id,
            client_order_id: request.client_order_id.clone(),
            status: if drop_or_crash {
                OrderStatus::SubmittedUnknown
            } else {
                OrderStatus::Accepted
            },
            accepted_at: request.submitted_at,
            response_dropped: drop_or_crash,
        };
        Ok((ack, fault_event))
    }

    /// Verify a `PlanApproval` fail-closed before submitting an order (`Q162`, `Q172`).
    #[allow(clippy::too_many_arguments)]
    pub fn submit_order_with_approval(
        &mut self,
        request: &OrderRequest,
        approval: &PlanApproval,
        expected_plan_hash: &str,
        expected_policy_version: &str,
        expected_policy_hash: &str,
        now: Timestamp,
        revoked: bool,
    ) -> Result<SubmitAck, EngineError> {
        verify_plan_approval(
            approval,
            expected_plan_hash,
            expected_policy_version,
            expected_policy_hash,
            request.environment,
            &request.account_id,
            now,
            revoked,
        )?;
        self.submit_order(request)
    }

    /// Execute a deterministic partial or full fill against an open (or late-canceled) order.
    pub fn execute_fill(
        &mut self,
        order_id: &OrderId,
        fill_qty: Decimal,
        fill_price: Decimal,
        fee: Decimal,
        executed_at: Timestamp,
        explicit_fill_id: Option<FillId>,
    ) -> Result<(OrderSnapshot, FillEvent, bool, Option<FaultEvent>), EngineError> {
        let existing = self.orders.get(order_id.as_str()).cloned().ok_or_else(|| {
            EngineError::OrderNotFound {
                order_id: order_id.to_string(),
            }
        })?;

        // Enforce limit price for Limit orders.
        if existing.request.order_type == OrderType::Limit
            && let Some(limit) = existing.request.limit_price
        {
            match existing.request.side {
                OrderSide::Buy if fill_price > limit => {
                    return Err(EngineError::InvalidFill {
                        reason: format!("buy fill price {fill_price} exceeds limit {limit}"),
                    });
                }
                OrderSide::Sell if fill_price < limit => {
                    return Err(EngineError::InvalidFill {
                        reason: format!("sell fill price {fill_price} is below limit {limit}"),
                    });
                }
                _ => {}
            }
        }

        let fill_id = match explicit_fill_id {
            Some(id) => id,
            None => {
                let id = FillId::new(format!(
                    "sim-fill-{}-{}",
                    self.account_id, self.next_fill_num
                ))?;
                self.next_fill_num = self.next_fill_num.saturating_add(1);
                id
            }
        };

        // Cross-order fill_id collision guard.
        if let Some(prev) = self.seen_fill_ids.get(fill_id.as_str())
            && prev.order_id != existing.order_id
        {
            return Err(EngineError::ConflictingFill {
                fill_id: fill_id.to_string(),
            });
        }

        let scripted = if self.fault_profile.next_fill_fault != FaultAction::None {
            std::mem::replace(&mut self.fault_profile.next_fill_fault, FaultAction::None)
        } else {
            FaultAction::None
        };

        let mut capped_fault: Option<(u32, String)> = None;
        let effective_qty = match scripted {
            FaultAction::PartialFillOnly { max_bps } => {
                if max_bps == 0 || max_bps > 10_000 {
                    return Err(EngineError::InvalidFill {
                        reason: format!(
                            "PartialFillOnly max_bps must be in 1..=10000; got {max_bps}"
                        ),
                    });
                }
                let scaled = fill_qty
                    .checked_mul(Decimal::from(max_bps))
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "partial_fill_only_mul",
                    })?
                    .checked_div(Decimal::from(10_000))
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "partial_fill_only_div",
                    })?;
                if scaled <= Decimal::ZERO {
                    return Err(EngineError::InvalidFill {
                        reason: format!(
                            "PartialFillOnly max_bps {max_bps} reduced fill quantity {fill_qty} to zero"
                        ),
                    });
                }
                capped_fault = Some((
                    max_bps,
                    format!("fill quantity capped from {fill_qty} to {scaled}"),
                ));
                scaled
            }
            _ => fill_qty,
        };

        let seq = self.next_seq();
        let fill = FillEvent {
            fill_id: fill_id.clone(),
            order_id: existing.order_id.clone(),
            client_order_id: existing.client_order_id.clone(),
            sequence: seq,
            quantity: effective_qty,
            price: fill_price,
            fee,
            currency: existing.request.currency,
            executed_at,
            idempotency_key: format!("{}:{}", existing.order_id, fill_id),
        };

        // Validate fill against state machine BEFORE queueing delays so invalid/overfills fail closed.
        let (updated, newly_applied) = apply_fill(&existing, &fill)?;

        let should_delay = matches!(scripted, FaultAction::DelayFill)
            || (scripted == FaultAction::None
                && self.rng.chance_bps(self.fault_profile.delay_fill_bps));
        if should_delay {
            self.pending_fills.push(fill.clone());
            let fe = self.record_fault(
                "fill_order",
                FaultAction::DelayFill,
                Some(order_id.to_string()),
                "fill delayed into pending queue for out-of-order replay",
                executed_at,
            );
            return Ok((existing, fill, false, Some(fe)));
        }

        if newly_applied {
            // Apply cash and position delta strictly once per unique confirmed fill.
            let gross =
                fill.quantity
                    .checked_mul(fill.price)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "fill_gross_notional",
                    })?;
            let inst_key = existing.request.instrument_id.to_string();
            let cur_pos = self.position_qty(&inst_key)?;

            match existing.request.side {
                OrderSide::Buy => {
                    let cash_delta =
                        gross
                            .checked_add(fill.fee)
                            .ok_or(EngineError::ArithmeticOverflow {
                                context: "buy_cash_delta",
                            })?;
                    let new_cash = self.cash_balance.checked_sub(cash_delta).ok_or(
                        EngineError::ArithmeticOverflow {
                            context: "buy_cash_balance",
                        },
                    )?;
                    if new_cash < Decimal::ZERO {
                        return Err(EngineError::InsufficientCash {
                            required: cash_delta.to_string(),
                            available: self.cash_balance.to_string(),
                        });
                    }
                    let new_pos = cur_pos.checked_add(fill.quantity).ok_or(
                        EngineError::ArithmeticOverflow {
                            context: "buy_position",
                        },
                    )?;
                    self.cash_balance = new_cash;
                    self.positions
                        .insert(inst_key, new_pos.normalize().to_string());
                }
                OrderSide::Sell => {
                    let new_pos = cur_pos.checked_sub(fill.quantity).ok_or(
                        EngineError::ArithmeticOverflow {
                            context: "sell_position",
                        },
                    )?;
                    if new_pos < Decimal::ZERO {
                        return Err(EngineError::InsufficientPosition {
                            instrument_id: inst_key,
                            required: fill.quantity.to_string(),
                            available: cur_pos.to_string(),
                        });
                    }
                    let proceeds =
                        gross
                            .checked_sub(fill.fee)
                            .ok_or(EngineError::ArithmeticOverflow {
                                context: "sell_proceeds",
                            })?;
                    let new_cash = self.cash_balance.checked_add(proceeds).ok_or(
                        EngineError::ArithmeticOverflow {
                            context: "sell_cash_balance",
                        },
                    )?;
                    if new_cash < Decimal::ZERO {
                        return Err(EngineError::InsufficientCash {
                            required: fill.fee.to_string(),
                            available: self
                                .cash_balance
                                .checked_add(gross)
                                .unwrap_or(self.cash_balance)
                                .to_string(),
                        });
                    }
                    self.cash_balance = new_cash;
                    self.positions
                        .insert(inst_key, new_pos.normalize().to_string());
                }
            }
            self.seen_fill_ids.insert(fill_id.to_string(), fill.clone());
            self.orders.insert(order_id.to_string(), updated.clone());
        }

        let should_duplicate = matches!(scripted, FaultAction::DuplicateFill)
            || (scripted == FaultAction::None
                && newly_applied
                && self.rng.chance_bps(self.fault_profile.duplicate_fill_bps));
        let fault_event = if should_duplicate {
            self.pending_fills.push(fill.clone());
            Some(self.record_fault(
                "fill_order",
                FaultAction::DuplicateFill,
                Some(order_id.to_string()),
                "duplicate fill queued for idempotency verification",
                executed_at,
            ))
        } else if let Some((max_bps, detail)) = capped_fault {
            Some(self.record_fault(
                "fill_order",
                FaultAction::PartialFillOnly { max_bps },
                Some(order_id.to_string()),
                detail,
                executed_at,
            ))
        } else {
            None
        };

        Ok((updated, fill, newly_applied, fault_event))
    }

    /// Mark `submitted_unknown` orders resolved from current local fill state (no external broker sync).
    pub fn reconcile_unknown_orders(&mut self, as_of: Timestamp) -> Vec<OrderId> {
        let mut reconciled = Vec::new();
        for snap in self.orders.values_mut() {
            if snap.submission_unknown {
                snap.submission_unknown = false;
                snap.status = if snap.remaining_qty == Decimal::ZERO {
                    OrderStatus::Filled
                } else if snap.filled_qty > Decimal::ZERO {
                    OrderStatus::PartiallyFilled
                } else {
                    OrderStatus::Accepted
                };
                snap.updated_at = as_of;
                reconciled.push(snap.order_id.clone());
            }
        }
        reconciled
    }

    /// Flush delayed/duplicate fills, optionally reordering deterministically via `self.rng` (`Q173`, `M06b`).
    /// Preserves any armed fault settings so queued events always drain deterministically.
    pub fn flush_pending_fills(&mut self, reorder: bool) -> Result<usize, EngineError> {
        let mut batch = std::mem::take(&mut self.pending_fills);
        let armed_reorder = self.fault_profile.next_fill_fault == FaultAction::ReorderFills;
        if armed_reorder {
            self.fault_profile.next_fill_fault = FaultAction::None;
        }
        if (reorder || armed_reorder) && batch.len() > 1 {
            // Deterministic Fisher-Yates shuffle driven by seeded SplitMix64 PRNG.
            let mut i = batch.len();
            while i > 1 {
                let j = self.rng.next_bounded(i as u64) as usize;
                i -= 1;
                batch.swap(i, j);
            }
        }
        let saved_fault =
            std::mem::replace(&mut self.fault_profile.next_fill_fault, FaultAction::None);
        let saved_delay_bps = std::mem::replace(&mut self.fault_profile.delay_fill_bps, 0);
        let saved_dup_bps = std::mem::replace(&mut self.fault_profile.duplicate_fill_bps, 0);
        let mut applied_count = 0usize;
        let mut iter = batch.into_iter();
        let result = (|| -> Result<usize, EngineError> {
            while let Some(fill) = iter.next() {
                match self.execute_fill(
                    &fill.order_id,
                    fill.quantity,
                    fill.price,
                    fill.fee,
                    fill.executed_at,
                    Some(fill.fill_id.clone()),
                ) {
                    Ok((_snap, _f, applied, _fe)) => {
                        if applied {
                            applied_count = applied_count.saturating_add(1);
                        }
                    }
                    Err(err) => {
                        let mut remaining = Vec::new();
                        remaining.push(fill);
                        remaining.extend(iter);
                        self.pending_fills.extend(remaining);
                        return Err(err);
                    }
                }
            }
            Ok(applied_count)
        })();
        self.fault_profile.next_fill_fault = saved_fault;
        self.fault_profile.delay_fill_bps = saved_delay_bps;
        self.fault_profile.duplicate_fill_bps = saved_dup_bps;
        result
    }
}

impl BrokerPort for LocalBrokerSimulator {
    fn submit_order(&mut self, request: &OrderRequest) -> Result<SubmitAck, EngineError> {
        let cfg = CostModelConfig::default_synthetic();
        let (ack, _fault) = self.submit_order_with_quote(
            request,
            request.expected_price,
            Decimal::from(100_000),
            &cfg,
        )?;
        Ok(ack)
    }

    fn cancel_order(
        &mut self,
        order_id: &OrderId,
        cancel_id: &CancelRequestId,
        now: Timestamp,
    ) -> Result<CancelOutcome, EngineError> {
        let existing = self.orders.get(order_id.as_str()).cloned().ok_or_else(|| {
            EngineError::OrderNotFound {
                order_id: order_id.to_string(),
            }
        })?;

        let pending = request_cancel(&existing, cancel_id.clone(), now)?;
        let confirmed = confirm_cancel(&pending, cancel_id.clone(), now)?;
        self.orders.insert(order_id.to_string(), confirmed.clone());

        let scripted =
            std::mem::replace(&mut self.fault_profile.next_cancel_fault, FaultAction::None);
        let dropped = matches!(scripted, FaultAction::DropCancelResponse);
        if dropped {
            self.record_fault(
                "cancel_order",
                FaultAction::DropCancelResponse,
                Some(order_id.to_string()),
                "cancel confirmed at broker but response dropped",
                now,
            );
        }

        Ok(CancelOutcome {
            order_id: order_id.clone(),
            cancel_request_id: cancel_id.clone(),
            status: confirmed.status,
            confirmed_filled_qty: confirmed.filled_qty,
            canceled_remainder_qty: confirmed.remaining_qty,
            resolved_at: now,
            response_dropped: dropped,
        })
    }

    fn get_order(&self, order_id: &OrderId) -> Result<OrderSnapshot, EngineError> {
        self.orders
            .get(order_id.as_str())
            .cloned()
            .ok_or_else(|| EngineError::OrderNotFound {
                order_id: order_id.to_string(),
            })
    }

    fn list_fills(&self, order_id: &OrderId) -> Vec<FillEvent> {
        self.orders
            .get(order_id.as_str())
            .map(|o| o.fills.clone())
            .unwrap_or_default()
    }

    fn snapshot(&self, as_of: Timestamp) -> Result<ExternalBrokerSnapshot, EngineError> {
        let cash = vec![ExternalCashSnapshot {
            ledger_account_id: self.account_id.clone(),
            currency: self.currency,
            balance: decimal_to_fixed(self.cash_balance)?,
        }];

        let mut positions = Vec::with_capacity(self.positions.len());
        for (inst_id, raw_qty) in &self.positions {
            let qty = parse_pos_qty(raw_qty)?;
            positions.push(ExternalPositionSnapshot {
                ledger_account_id: self.account_id.clone(),
                instrument_id: InstrumentId::parse(inst_id).map_err(|e| {
                    EngineError::SerializationError {
                        reason: e.to_string(),
                    }
                })?,
                quantity: decimal_to_fixed(qty)?,
            });
        }

        let mut trades = Vec::new();
        for snap in self.orders.values() {
            for fill in &snap.fills {
                let signed_qty = match snap.request.side {
                    OrderSide::Buy => fill.quantity,
                    OrderSide::Sell => Decimal::ZERO.checked_sub(fill.quantity).ok_or(
                        EngineError::ArithmeticOverflow {
                            context: "sell_trade_delta",
                        },
                    )?,
                };
                trades.push(ExternalTradeRecord {
                    external_trade_id: fill.fill_id.to_string(),
                    ledger_account_id: self.account_id.clone(),
                    instrument_id: snap.request.instrument_id.clone(),
                    quantity_delta: decimal_to_fixed(signed_qty)?,
                    executed_at: fill.executed_at,
                });
            }
        }

        Ok(ExternalBrokerSnapshot {
            source_id: self.source_id.clone(),
            environment: LedgerEnvironment::Simulated,
            as_of_at: as_of,
            completeness_flag: HistoryCompletenessFlag::Complete,
            cash,
            positions,
            lots: Vec::new(),
            trades,
            covered_scopes: std::collections::BTreeSet::from([self.account_id.to_string()]),
        })
    }
}
