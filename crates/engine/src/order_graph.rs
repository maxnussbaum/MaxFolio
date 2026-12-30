//! Durable multi-order graph coordinator (`M10b`, `Q155`-`Q161`).
//!
//! Coordinates an [`OrderDag`] with:
//! - Transactional cash & lot reservation tracking (`reserved == consumed + released + held`)
//! - Per-branch isolation: unknown/rejected/canceled-with-remainder nodes block only their
//!   downstream dependents; independent parallel branches continue to completion (`Q156`)
//! - Unknown submission states preserve reservations and block blind retries (`Q159`)
//! - Exact idempotency-key deduplication for every financial effect (`Q158`)
//! - Confirmed fills are never rolled back, even when arriving after cancel (`Q157`)
//! - Monotonic fencing tokens reject stale workers (`Q160`, `Q161`)
//! - Explicit reconcile-then-replan: remainder proposals are strictly blocked until all
//!   open and unknown nodes are reconciled (`Q155`)
//!
//! Pure and panic-free: zero I/O, zero ambient clocks, zero unsafe code.

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{LedgerAccountId, MAX_ID_LEN, Timestamp, sha256_hex};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::dag::OrderDag;
use crate::state_machine::{apply_fill, confirm_cancel, replan_remainder, request_cancel};
use crate::types::{
    CancelRequestId, ClientOrderId, EngineError, FillEvent, OrderRequest, OrderSide, OrderSnapshot,
    OrderStatus, SubmitAck,
};

pub const ORDER_GRAPH_SCHEMA_VERSION: &str = "order_graph_v1";

/// Validated identifier for a durable order graph.
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(try_from = "String", into = "String")]
pub struct OrderGraphId(String);

impl OrderGraphId {
    pub fn new(raw: impl Into<String>) -> Result<Self, EngineError> {
        let value = raw.into();
        let trimmed = value.trim();
        if trimmed.is_empty() {
            return Err(EngineError::InvalidIdentifier {
                kind: "order_graph_id",
                reason: "must be non-empty",
            });
        }
        if trimmed.len() > MAX_ID_LEN {
            return Err(EngineError::InvalidIdentifier {
                kind: "order_graph_id",
                reason: "exceeds max length",
            });
        }
        if !trimmed
            .bytes()
            .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.' | b':'))
        {
            return Err(EngineError::InvalidIdentifier {
                kind: "order_graph_id",
                reason: "contains disallowed characters",
            });
        }
        Ok(Self(trimmed.to_string()))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl TryFrom<String> for OrderGraphId {
    type Error = EngineError;

    fn try_from(value: String) -> Result<Self, Self::Error> {
        Self::new(value)
    }
}

impl From<OrderGraphId> for String {
    fn from(value: OrderGraphId) -> Self {
        value.0
    }
}

impl fmt::Display for OrderGraphId {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum GraphStatus {
    Pending,
    Running,
    BlockedUnknown,
    PartiallyComplete,
    Reconciled,
    Completed,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ReservationKind {
    Cash,
    Lot,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ReservationState {
    Held,
    Consumed,
    Released,
}

/// Cash or lot reservation bound to a single order inside a graph (`Q159`, `Q161`).
///
/// Conservation invariant: `reserved_qty == consumed_qty + released_qty + active_held()`.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderReservation {
    pub idempotency_key: String,
    pub client_order_id: ClientOrderId,
    pub kind: ReservationKind,
    pub asset_key: String,
    #[serde(with = "rust_decimal::serde::str")]
    pub reserved_qty: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub consumed_qty: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub released_qty: Decimal,
    pub state: ReservationState,
}

impl OrderReservation {
    pub fn active_held(&self) -> Result<Decimal, EngineError> {
        let used = self.consumed_qty.checked_add(self.released_qty).ok_or(
            EngineError::ArithmeticOverflow {
                context: "reservation_used",
            },
        )?;
        let held = self
            .reserved_qty
            .checked_sub(used)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "reservation_held",
            })?;
        if held < Decimal::ZERO {
            return Err(EngineError::ReservationConflict {
                reason: format!(
                    "negative held reservation for {}: {held}",
                    self.client_order_id
                ),
            });
        }
        Ok(held)
    }

    fn refresh_state(&mut self) -> Result<(), EngineError> {
        let held = self.active_held()?;
        self.state = if held > Decimal::ZERO {
            ReservationState::Held
        } else if self.consumed_qty > Decimal::ZERO && self.released_qty == Decimal::ZERO {
            ReservationState::Consumed
        } else {
            ReservationState::Released
        };
        Ok(())
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderGraphNode {
    pub request: OrderRequest,
    pub snapshot: Option<OrderSnapshot>,
    pub submit_attempted: bool,
    pub submit_idempotency_key: Option<String>,
    pub blocked_by_dependency: bool,
    pub reservations: Vec<OrderReservation>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct GraphEvent {
    pub seq: u64,
    pub idempotency_key: String,
    pub kind: String,
    pub client_order_id: Option<ClientOrderId>,
    pub at: Timestamp,
    pub detail: String,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct RemainderReplanProposal {
    pub parent_graph_id: OrderGraphId,
    pub parent_plan_hash: String,
    pub proposed_version: u64,
    pub orders: Vec<OrderRequest>,
    pub source_client_order_ids: Vec<ClientOrderId>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ReservationTotals {
    #[serde(with = "rust_decimal::serde::str")]
    pub reserved: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub consumed: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub released: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub held: Decimal,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderGraphState {
    pub schema_version: String,
    pub graph_id: OrderGraphId,
    pub parent_graph_id: Option<OrderGraphId>,
    pub plan_hash: String,
    pub plan_version: u64,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub fencing_token: u64,
    pub dag: OrderDag,
    pub nodes: BTreeMap<ClientOrderId, OrderGraphNode>,
    pub applied_effect_keys: BTreeSet<String>,
    pub effect_payload_digests: BTreeMap<String, String>,
    pub events: Vec<GraphEvent>,
    pub status: GraphStatus,
    pub created_at: Timestamp,
    pub updated_at: Timestamp,
}

fn check_fence(state: &OrderGraphState, fence_token: u64) -> Result<(), EngineError> {
    if fence_token < state.fencing_token {
        return Err(EngineError::StaleFenceToken {
            expected_min: state.fencing_token,
            got: fence_token,
        });
    }
    Ok(())
}

fn require_nonempty_key(key: &str) -> Result<(), EngineError> {
    if key.trim().is_empty() {
        return Err(EngineError::InvalidIdentifier {
            kind: "idempotency_key",
            reason: "must be non-empty",
        });
    }
    Ok(())
}

fn payload_digest(label: &str, payload: &str) -> String {
    sha256_hex(format!("{label}|{payload}").as_bytes())
        .as_str()
        .to_string()
}

fn check_idempotency(
    state: &OrderGraphState,
    key: &str,
    digest: &str,
) -> Result<bool, EngineError> {
    require_nonempty_key(key)?;
    if state.applied_effect_keys.contains(key) {
        match state.effect_payload_digests.get(key) {
            Some(existing) if existing == digest => return Ok(true),
            Some(_) => {
                return Err(EngineError::ReservationConflict {
                    reason: format!("idempotency key '{key}' reused with conflicting payload"),
                });
            }
            None => {
                return Err(EngineError::ReservationConflict {
                    reason: format!("idempotency key '{key}' recorded without payload digest"),
                });
            }
        }
    }
    Ok(false)
}

fn record_event(
    state: &mut OrderGraphState,
    idempotency_key: &str,
    digest: String,
    kind: &str,
    client_order_id: Option<ClientOrderId>,
    at: Timestamp,
    detail: String,
) {
    let seq = state.events.len() as u64 + 1;
    state
        .applied_effect_keys
        .insert(idempotency_key.to_string());
    state
        .effect_payload_digests
        .insert(idempotency_key.to_string(), digest);
    state.events.push(GraphEvent {
        seq,
        idempotency_key: idempotency_key.to_string(),
        kind: kind.to_string(),
        client_order_id,
        at,
        detail,
    });
    if at >= state.updated_at {
        state.updated_at = at;
    }
}

fn unit_price_for_reservation(req: &OrderRequest) -> Decimal {
    req.limit_price.unwrap_or(req.expected_price)
}

fn required_reservation(
    req: &OrderRequest,
) -> Result<(ReservationKind, String, Decimal), EngineError> {
    match req.side {
        OrderSide::Buy => {
            let price = unit_price_for_reservation(req);
            let notional =
                req.quantity
                    .checked_mul(price)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "buy_reservation_notional",
                    })?;
            Ok((
                ReservationKind::Cash,
                req.currency.as_str().to_string(),
                notional,
            ))
        }
        OrderSide::Sell => Ok((
            ReservationKind::Lot,
            req.instrument_id.as_str().to_string(),
            req.quantity,
        )),
    }
}

/// Recompute blocked flags for downstream dependents and graph-level status.
fn recompute_status_and_blocks(state: &mut OrderGraphState) -> Result<(), EngineError> {
    let topo = state.dag.topo_order().to_vec();
    let mut terminally_blocked: BTreeSet<ClientOrderId> = BTreeSet::new();
    for id in &topo {
        let deps = state
            .nodes
            .get(id)
            .map(|n| n.request.depends_on.clone())
            .unwrap_or_default();
        let blocked = deps.iter().any(|dep| {
            let Some(dep_node) = state.nodes.get(dep) else {
                return true;
            };
            if dep_node.blocked_by_dependency {
                return true;
            }
            match dep_node.snapshot.as_ref().map(|s| s.status) {
                Some(OrderStatus::SubmittedUnknown)
                | Some(OrderStatus::Rejected)
                | Some(OrderStatus::CancelPending) => true,
                Some(OrderStatus::Canceled) => {
                    // Canceled with unfilled remainder blocks dependents.
                    dep_node
                        .snapshot
                        .as_ref()
                        .is_some_and(|s| s.remaining_qty > Decimal::ZERO)
                }
                _ => false,
            }
        });
        let blocked_by_terminal = deps.iter().any(|dep| {
            if terminally_blocked.contains(dep) {
                return true;
            }
            let Some(dep_node) = state.nodes.get(dep) else {
                return true;
            };
            match dep_node.snapshot.as_ref().map(|s| s.status) {
                Some(OrderStatus::Rejected) => true,
                Some(OrderStatus::Canceled) => dep_node
                    .snapshot
                    .as_ref()
                    .is_some_and(|s| s.remaining_qty > Decimal::ZERO),
                _ => false,
            }
        });
        if blocked_by_terminal {
            terminally_blocked.insert(id.clone());
        }
        if let Some(node) = state.nodes.get_mut(id) {
            node.blocked_by_dependency = blocked;
            if blocked_by_terminal && !node.submit_attempted && node.snapshot.is_none() {
                release_remaining_reservation(node)?;
            }
        }
    }

    let mut any_unknown = false;
    let mut any_open = false;
    let mut any_submitted = false;
    let mut any_ready_unblocked = false;
    let mut any_filled = false;
    let mut any_canceled_or_rejected = false;

    for node in state.nodes.values() {
        match node.snapshot.as_ref().map(|s| s.status) {
            Some(OrderStatus::SubmittedUnknown) => {
                any_unknown = true;
                any_submitted = true;
            }
            Some(
                OrderStatus::Accepted | OrderStatus::PartiallyFilled | OrderStatus::CancelPending,
            ) => {
                any_open = true;
                any_submitted = true;
            }
            Some(OrderStatus::Filled) => {
                any_filled = true;
                any_submitted = true;
            }
            Some(OrderStatus::Canceled | OrderStatus::Rejected) => {
                any_canceled_or_rejected = true;
                any_submitted = true;
            }
            Some(OrderStatus::PendingSubmit) | None => {
                if node.submit_attempted {
                    any_unknown = true;
                    any_submitted = true;
                } else if !node.blocked_by_dependency {
                    any_ready_unblocked = true;
                }
            }
        }
    }

    state.status = if any_unknown {
        GraphStatus::BlockedUnknown
    } else if any_open || (any_submitted && any_ready_unblocked) {
        if any_filled || any_canceled_or_rejected {
            GraphStatus::PartiallyComplete
        } else {
            GraphStatus::Running
        }
    } else if !any_submitted {
        GraphStatus::Pending
    } else if any_canceled_or_rejected {
        GraphStatus::Reconciled
    } else {
        GraphStatus::Completed
    };

    Ok(())
}

/// Apply confirmed fill quantity to a node's reservation without rolling back prior fills.
fn consume_reservation_for_filled_qty(
    node: &mut OrderGraphNode,
    total_filled_qty: Decimal,
) -> Result<(), EngineError> {
    let unit_price = unit_price_for_reservation(&node.request);
    for res in &mut node.reservations {
        let target_consumed =
            match res.kind {
                ReservationKind::Cash => total_filled_qty.checked_mul(unit_price).ok_or(
                    EngineError::ArithmeticOverflow {
                        context: "reservation_consumed_cash",
                    },
                )?,
                ReservationKind::Lot => total_filled_qty,
            };
        let clamped = target_consumed.min(res.reserved_qty);
        if clamped > res.consumed_qty {
            res.consumed_qty = clamped;
            // If a late fill arrives after cancel released part of the reservation,
            // reduce released_qty with checked arithmetic so reserved == consumed + released + held holds strictly.
            let used = res.consumed_qty.checked_add(res.released_qty).ok_or(
                EngineError::ArithmeticOverflow {
                    context: "reservation_used_late_fill",
                },
            )?;
            if used > res.reserved_qty {
                let over_released =
                    used.checked_sub(res.reserved_qty)
                        .ok_or(EngineError::ArithmeticOverflow {
                            context: "reservation_over_released",
                        })?;
                res.released_qty = res
                    .released_qty
                    .checked_sub(over_released)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "reservation_released_adjust",
                    })?
                    .max(Decimal::ZERO);
            }
            res.refresh_state()?;
        }
    }
    Ok(())
}

fn release_remaining_reservation(node: &mut OrderGraphNode) -> Result<(), EngineError> {
    for res in &mut node.reservations {
        let held = res.active_held()?;
        if held > Decimal::ZERO {
            res.released_qty =
                res.released_qty
                    .checked_add(held)
                    .ok_or(EngineError::ArithmeticOverflow {
                        context: "reservation_release",
                    })?;
            res.refresh_state()?;
        }
    }
    Ok(())
}

/// Create a new durable order graph with transactional cash & lot reservations (`Q156`, `Q161`).
#[allow(clippy::too_many_arguments)]
pub fn create_order_graph(
    graph_id: OrderGraphId,
    parent_graph_id: Option<OrderGraphId>,
    plan_hash: String,
    plan_version: u64,
    environment: LedgerEnvironment,
    account_id: LedgerAccountId,
    fencing_token: u64,
    requests: Vec<OrderRequest>,
    available_cash: BTreeMap<String, Decimal>,
    available_lots: BTreeMap<String, Decimal>,
    created_at: Timestamp,
) -> Result<OrderGraphState, EngineError> {
    if plan_hash.trim().is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "plan_hash must be non-empty".to_string(),
        });
    }
    if plan_version == 0 {
        return Err(EngineError::InvalidOrder {
            reason: "plan_version must be >= 1".to_string(),
        });
    }
    if requests.is_empty() {
        return Err(EngineError::InvalidOrder {
            reason: "order graph must contain at least one order".to_string(),
        });
    }

    for req in &requests {
        if req.environment != environment {
            return Err(EngineError::EnvironmentDenied {
                reason: format!(
                    "order {} environment {:?} does not match graph environment {:?}",
                    req.client_order_id, req.environment, environment
                ),
            });
        }
        if req.account_id != account_id {
            return Err(EngineError::InvalidOrder {
                reason: format!(
                    "order {} account_id {} does not match graph account_id {}",
                    req.client_order_id, req.account_id, account_id
                ),
            });
        }
    }

    let dag = OrderDag::new(requests.clone())?;

    let mut remaining_cash = available_cash;
    let mut remaining_lots = available_lots;
    let mut nodes: BTreeMap<ClientOrderId, OrderGraphNode> = BTreeMap::new();

    for id in dag.topo_order() {
        let req = requests
            .iter()
            .find(|r| &r.client_order_id == id)
            .cloned()
            .ok_or_else(|| EngineError::OrderNotFound {
                order_id: id.to_string(),
            })?;

        let (kind, asset_key, needed) = required_reservation(&req)?;
        match kind {
            ReservationKind::Cash => {
                let avail = remaining_cash
                    .get(&asset_key)
                    .copied()
                    .unwrap_or(Decimal::ZERO);
                if needed > avail {
                    return Err(EngineError::InsufficientCash {
                        required: needed.to_string(),
                        available: avail.to_string(),
                    });
                }
                remaining_cash.insert(asset_key.clone(), avail - needed);
            }
            ReservationKind::Lot => {
                let avail = remaining_lots
                    .get(&asset_key)
                    .copied()
                    .unwrap_or(Decimal::ZERO);
                if needed > avail {
                    return Err(EngineError::InsufficientPosition {
                        instrument_id: asset_key,
                        required: needed.to_string(),
                        available: avail.to_string(),
                    });
                }
                remaining_lots.insert(asset_key.clone(), avail - needed);
            }
        }

        let res = OrderReservation {
            idempotency_key: format!("res:{}:{id}", graph_id.as_str()),
            client_order_id: id.clone(),
            kind,
            asset_key,
            reserved_qty: needed,
            consumed_qty: Decimal::ZERO,
            released_qty: Decimal::ZERO,
            state: ReservationState::Held,
        };

        nodes.insert(
            id.clone(),
            OrderGraphNode {
                request: req,
                snapshot: None,
                submit_attempted: false,
                submit_idempotency_key: None,
                blocked_by_dependency: false,
                reservations: vec![res],
            },
        );
    }

    let mut state = OrderGraphState {
        schema_version: ORDER_GRAPH_SCHEMA_VERSION.to_string(),
        graph_id: graph_id.clone(),
        parent_graph_id,
        plan_hash: plan_hash.clone(),
        plan_version,
        environment,
        account_id,
        fencing_token,
        dag,
        nodes,
        applied_effect_keys: BTreeSet::new(),
        effect_payload_digests: BTreeMap::new(),
        events: Vec::new(),
        status: GraphStatus::Pending,
        created_at,
        updated_at: created_at,
    };

    recompute_status_and_blocks(&mut state)?;
    let init_key = format!("create:{}", graph_id.as_str());
    let digest = payload_digest(
        "create",
        &format!("{plan_hash}:{plan_version}:{fencing_token}"),
    );
    let order_count = state.nodes.len();
    record_event(
        &mut state,
        &init_key,
        digest,
        "graph_created",
        None,
        created_at,
        format!("created order graph {graph_id} with {order_count} orders"),
    );
    Ok(state)
}

/// Return all unblocked, not-yet-submitted orders whose dependencies have all reached `Filled`.
/// Independent parallel branches are returned together (`Q156`).
pub fn ready_to_submit(state: &OrderGraphState) -> Vec<ClientOrderId> {
    let statuses: BTreeMap<ClientOrderId, OrderStatus> = state
        .nodes
        .iter()
        .filter_map(|(id, node)| node.snapshot.as_ref().map(|s| (id.clone(), s.status)))
        .collect();

    state
        .dag
        .ready_orders(&statuses)
        .into_iter()
        .filter(|id| {
            state
                .nodes
                .get(id)
                .is_some_and(|n| !n.submit_attempted && !n.blocked_by_dependency)
        })
        .collect()
}

/// Record a durable submit attempt before calling the broker.
/// Blocks blind retries if the order is already attempted or in `SubmittedUnknown` (`Q159`).
pub fn record_submit_attempt(
    state: &OrderGraphState,
    client_order_id: &ClientOrderId,
    idempotency_key: &str,
    fence_token: u64,
    at: Timestamp,
) -> Result<(OrderGraphState, bool), EngineError> {
    check_fence(state, fence_token)?;
    let digest = payload_digest(
        "submit_attempt",
        &format!("{client_order_id}:{fence_token}"),
    );
    if check_idempotency(state, idempotency_key, &digest)? {
        return Ok((state.clone(), false));
    }

    let mut next = state.clone();
    next.fencing_token = fence_token;

    let node = next
        .nodes
        .get_mut(client_order_id)
        .ok_or_else(|| EngineError::OrderNotFound {
            order_id: client_order_id.to_string(),
        })?;

    if matches!(
        node.snapshot.as_ref().map(|s| s.status),
        Some(OrderStatus::SubmittedUnknown)
    ) || (node.submit_attempted && node.snapshot.is_none())
    {
        return Err(EngineError::UnknownSubmissionBlocked {
            order_id: client_order_id.to_string(),
        });
    }

    if node.submit_attempted {
        return Err(EngineError::InvalidStateTransition {
            from: node
                .snapshot
                .as_ref()
                .map(|s| s.status)
                .unwrap_or(OrderStatus::PendingSubmit),
            action: "submit_attempt",
        });
    }

    if node.blocked_by_dependency {
        return Err(EngineError::InvalidStateTransition {
            from: OrderStatus::PendingSubmit,
            action: "submit_blocked_dependency",
        });
    }

    node.submit_attempted = true;
    node.submit_idempotency_key = Some(idempotency_key.to_string());

    recompute_status_and_blocks(&mut next)?;
    record_event(
        &mut next,
        idempotency_key,
        digest,
        "submit_attempted",
        Some(client_order_id.clone()),
        at,
        format!("recorded submit attempt for {client_order_id}"),
    );
    Ok((next, true))
}

/// Record a broker submit acknowledgement (or dropped ack -> `SubmittedUnknown`).
/// Unknown responses strictly preserve cash & lot reservations (`Q159`).
pub fn record_submit_ack(
    state: &OrderGraphState,
    ack: &SubmitAck,
    fence_token: u64,
) -> Result<(OrderGraphState, bool), EngineError> {
    check_fence(state, fence_token)?;
    let key = format!(
        "submit_ack:{}:{}:{}",
        ack.client_order_id, ack.order_id, ack.response_dropped
    );
    let digest = payload_digest(
        "submit_ack",
        &format!(
            "{}:{}:{:?}:{}",
            ack.client_order_id, ack.order_id, ack.status, ack.response_dropped
        ),
    );
    if check_idempotency(state, &key, &digest)? {
        return Ok((state.clone(), false));
    }

    let mut next = state.clone();
    next.fencing_token = fence_token;

    let node =
        next.nodes
            .get_mut(&ack.client_order_id)
            .ok_or_else(|| EngineError::OrderNotFound {
                order_id: ack.client_order_id.to_string(),
            })?;

    if !node.submit_attempted {
        return Err(EngineError::InvalidStateTransition {
            from: OrderStatus::PendingSubmit,
            action: "record_submit_ack_before_attempt",
        });
    }
    if let Some(existing) = &node.snapshot {
        return Err(EngineError::InvalidStateTransition {
            from: existing.status,
            action: "record_submit_ack_already_acked",
        });
    }

    let snapshot = if ack.response_dropped || ack.status == OrderStatus::SubmittedUnknown {
        OrderSnapshot::new_submitted_unknown(
            ack.order_id.clone(),
            node.request.clone(),
            ack.accepted_at,
        )?
    } else if ack.status == OrderStatus::Rejected {
        let mut s = OrderSnapshot::new_accepted(
            ack.order_id.clone(),
            node.request.clone(),
            ack.accepted_at,
        )?;
        s.status = OrderStatus::Rejected;
        s.rejection_reason = Some("broker_rejected".to_string());
        s
    } else if ack.status == OrderStatus::Accepted {
        OrderSnapshot::new_accepted(ack.order_id.clone(), node.request.clone(), ack.accepted_at)?
    } else {
        return Err(EngineError::InvalidStateTransition {
            from: ack.status,
            action: "record_submit_ack_invalid_status",
        });
    };

    if snapshot.status == OrderStatus::Rejected {
        release_remaining_reservation(node)?;
    }
    node.submit_attempted = true;
    node.snapshot = Some(snapshot.clone());

    recompute_status_and_blocks(&mut next)?;
    let event_kind = match snapshot.status {
        OrderStatus::SubmittedUnknown => "submit_unknown_preserved_reservation",
        OrderStatus::Rejected => "submit_rejected",
        _ => "submit_accepted",
    };
    record_event(
        &mut next,
        &key,
        digest,
        event_kind,
        Some(ack.client_order_id.clone()),
        ack.accepted_at,
        format!(
            "order {} ack status {:?}",
            ack.client_order_id, snapshot.status
        ),
    );
    Ok((next, true))
}

/// Apply a confirmed fill event, deduplicating by `fill.idempotency_key` (`Q157`, `Q158`).
pub fn apply_graph_fill(
    state: &OrderGraphState,
    fill: &FillEvent,
    fence_token: u64,
) -> Result<(OrderGraphState, bool), EngineError> {
    check_fence(state, fence_token)?;
    fill.validate()?;

    let digest = payload_digest(
        "fill",
        &format!(
            "{}:{}:{}:{}:{}:{}:{}",
            fill.fill_id,
            fill.order_id,
            fill.client_order_id,
            fill.quantity,
            fill.price,
            fill.fee,
            fill.currency.as_str()
        ),
    );
    if check_idempotency(state, &fill.idempotency_key, &digest)? {
        return Ok((state.clone(), false));
    }

    let mut next = state.clone();
    next.fencing_token = fence_token;

    let node =
        next.nodes
            .get_mut(&fill.client_order_id)
            .ok_or_else(|| EngineError::OrderNotFound {
                order_id: fill.client_order_id.to_string(),
            })?;

    let current_snap = node
        .snapshot
        .as_ref()
        .ok_or(EngineError::InvalidStateTransition {
            from: OrderStatus::PendingSubmit,
            action: "apply_fill",
        })?;

    let (updated_snap, applied) = apply_fill(current_snap, fill)?;
    if !applied {
        return Ok((state.clone(), false));
    }

    let filled_qty = updated_snap.filled_qty;
    node.snapshot = Some(updated_snap);
    consume_reservation_for_filled_qty(node, filled_qty)?;

    recompute_status_and_blocks(&mut next)?;
    record_event(
        &mut next,
        &fill.idempotency_key,
        digest,
        "fill_applied",
        Some(fill.client_order_id.clone()),
        fill.executed_at,
        format!(
            "applied fill {} qty {} @ {}",
            fill.fill_id, fill.quantity, fill.price
        ),
    );
    Ok((next, true))
}

/// Request cancellation of an order's remaining unfilled quantity.
pub fn request_graph_cancel(
    state: &OrderGraphState,
    client_order_id: &ClientOrderId,
    cancel_id: CancelRequestId,
    idempotency_key: &str,
    fence_token: u64,
    at: Timestamp,
) -> Result<(OrderGraphState, bool), EngineError> {
    check_fence(state, fence_token)?;
    let digest = payload_digest("request_cancel", &format!("{client_order_id}:{cancel_id}"));
    if check_idempotency(state, idempotency_key, &digest)? {
        return Ok((state.clone(), false));
    }

    let mut next = state.clone();
    next.fencing_token = fence_token;

    let node = next
        .nodes
        .get_mut(client_order_id)
        .ok_or_else(|| EngineError::OrderNotFound {
            order_id: client_order_id.to_string(),
        })?;

    let current_snap = node
        .snapshot
        .as_ref()
        .ok_or(EngineError::InvalidStateTransition {
            from: OrderStatus::PendingSubmit,
            action: "request_cancel",
        })?;
    let updated = request_cancel(current_snap, cancel_id.clone(), at)?;
    node.snapshot = Some(updated);

    recompute_status_and_blocks(&mut next)?;
    record_event(
        &mut next,
        idempotency_key,
        digest,
        "cancel_requested",
        Some(client_order_id.clone()),
        at,
        format!("cancel requested {cancel_id} for {client_order_id}"),
    );
    Ok((next, true))
}

/// Confirm cancellation of an order's unfilled remainder.
/// Preserves consumed reservations for confirmed fills and releases only the unused remainder (`Q157`).
pub fn confirm_graph_cancel(
    state: &OrderGraphState,
    client_order_id: &ClientOrderId,
    cancel_id: CancelRequestId,
    idempotency_key: &str,
    fence_token: u64,
    at: Timestamp,
) -> Result<(OrderGraphState, bool), EngineError> {
    check_fence(state, fence_token)?;
    let digest = payload_digest("confirm_cancel", &format!("{client_order_id}:{cancel_id}"));
    if check_idempotency(state, idempotency_key, &digest)? {
        return Ok((state.clone(), false));
    }

    let mut next = state.clone();
    next.fencing_token = fence_token;

    let node = next
        .nodes
        .get_mut(client_order_id)
        .ok_or_else(|| EngineError::OrderNotFound {
            order_id: client_order_id.to_string(),
        })?;

    let current_snap = node
        .snapshot
        .as_ref()
        .ok_or(EngineError::InvalidStateTransition {
            from: OrderStatus::PendingSubmit,
            action: "confirm_cancel",
        })?;
    let updated = confirm_cancel(current_snap, cancel_id.clone(), at)?;
    let is_canceled = updated.status == OrderStatus::Canceled;
    node.snapshot = Some(updated);

    if is_canceled {
        release_remaining_reservation(node)?;
    }

    recompute_status_and_blocks(&mut next)?;
    record_event(
        &mut next,
        idempotency_key,
        digest,
        "cancel_confirmed",
        Some(client_order_id.clone()),
        at,
        format!("cancel confirmed {cancel_id} for {client_order_id}"),
    );
    Ok((next, true))
}

/// Reconcile a `SubmittedUnknown` order against explicit broker truth (`Q159`, `Q160`).
pub fn reconcile_unknown_order(
    state: &OrderGraphState,
    broker_snapshot: &OrderSnapshot,
    idempotency_key: &str,
    fence_token: u64,
    at: Timestamp,
) -> Result<(OrderGraphState, bool), EngineError> {
    check_fence(state, fence_token)?;
    let digest = payload_digest(
        "reconcile",
        &format!(
            "{}:{}:{:?}:{}:{}",
            broker_snapshot.client_order_id,
            broker_snapshot.order_id,
            broker_snapshot.status,
            broker_snapshot.filled_qty,
            broker_snapshot.fills.len()
        ),
    );
    if check_idempotency(state, idempotency_key, &digest)? {
        return Ok((state.clone(), false));
    }

    let mut next = state.clone();
    next.fencing_token = fence_token;

    let node = next
        .nodes
        .get(&broker_snapshot.client_order_id)
        .ok_or_else(|| EngineError::OrderNotFound {
            order_id: broker_snapshot.client_order_id.to_string(),
        })?;

    let is_unknown_node = matches!(
        node.snapshot.as_ref().map(|s| s.status),
        Some(OrderStatus::SubmittedUnknown)
    ) || (node.submit_attempted && node.snapshot.is_none());
    if !is_unknown_node {
        return Err(EngineError::InvalidStateTransition {
            from: node
                .snapshot
                .as_ref()
                .map(|s| s.status)
                .unwrap_or(OrderStatus::PendingSubmit),
            action: "reconcile_unknown_order",
        });
    }

    if broker_snapshot.status == OrderStatus::SubmittedUnknown {
        return Err(EngineError::UnknownSubmissionBlocked {
            order_id: broker_snapshot.client_order_id.to_string(),
        });
    }
    if broker_snapshot.request.environment != state.environment {
        return Err(EngineError::EnvironmentDenied {
            reason: "reconciled broker snapshot environment mismatch".to_string(),
        });
    }
    if broker_snapshot.request.account_id != state.account_id {
        return Err(EngineError::InvalidOrder {
            reason: "reconciled broker snapshot account_id mismatch".to_string(),
        });
    }
    if let Some(existing_snap) = &node.snapshot
        && existing_snap.order_id != broker_snapshot.order_id
    {
        return Err(EngineError::InvalidOrder {
            reason: format!(
                "reconciled order_id {} does not match known order_id {}",
                broker_snapshot.order_id, existing_snap.order_id
            ),
        });
    }
    if broker_snapshot.ordered_qty != node.request.quantity
        || broker_snapshot.filled_qty < Decimal::ZERO
        || broker_snapshot.remaining_qty < Decimal::ZERO
    {
        return Err(EngineError::InvalidOrder {
            reason: "reconciled broker snapshot has invalid quantities".to_string(),
        });
    }
    let total_qty = broker_snapshot
        .filled_qty
        .checked_add(broker_snapshot.remaining_qty)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "reconcile_qty_conservation",
        })?;
    if total_qty != broker_snapshot.ordered_qty {
        return Err(EngineError::InvalidOrder {
            reason: "reconciled broker snapshot violates filled + remaining == ordered".to_string(),
        });
    }

    let mut fill_digests: Vec<(String, String)> = Vec::with_capacity(broker_snapshot.fills.len());
    let mut staged_digests: BTreeMap<String, String> = BTreeMap::new();
    for fill in &broker_snapshot.fills {
        fill.validate()?;
        if fill.order_id != broker_snapshot.order_id
            || fill.client_order_id != broker_snapshot.client_order_id
        {
            return Err(EngineError::InvalidFill {
                reason: "reconciled fill does not match target order identifiers".to_string(),
            });
        }
        let fdigest = payload_digest(
            "fill",
            &format!(
                "{}:{}:{}:{}:{}:{}:{}",
                fill.fill_id,
                fill.order_id,
                fill.client_order_id,
                fill.quantity,
                fill.price,
                fill.fee,
                fill.currency.as_str()
            ),
        );
        if let Some(prev) = staged_digests.get(&fill.idempotency_key) {
            if prev != &fdigest {
                return Err(EngineError::ReservationConflict {
                    reason: format!(
                        "intra-batch duplicate fill idempotency key '{}' with conflicting payload",
                        fill.idempotency_key
                    ),
                });
            }
            continue;
        }
        let _ = check_idempotency(&next, &fill.idempotency_key, &fdigest)?;
        staged_digests.insert(fill.idempotency_key.clone(), fdigest.clone());
        fill_digests.push((fill.idempotency_key.clone(), fdigest));
    }

    let mut reconciled = broker_snapshot.clone();
    reconciled.submission_unknown = false;
    let filled_qty = reconciled.filled_qty;
    let is_terminal_release = matches!(
        reconciled.status,
        OrderStatus::Canceled | OrderStatus::Rejected
    );

    for (fkey, fdigest) in fill_digests {
        next.applied_effect_keys.insert(fkey.clone());
        next.effect_payload_digests.insert(fkey, fdigest);
    }

    let node = next
        .nodes
        .get_mut(&broker_snapshot.client_order_id)
        .ok_or_else(|| EngineError::OrderNotFound {
            order_id: broker_snapshot.client_order_id.to_string(),
        })?;
    node.submit_attempted = true;
    node.snapshot = Some(reconciled);
    consume_reservation_for_filled_qty(node, filled_qty)?;
    if is_terminal_release {
        release_remaining_reservation(node)?;
    }

    recompute_status_and_blocks(&mut next)?;
    record_event(
        &mut next,
        idempotency_key,
        digest,
        "order_reconciled",
        Some(broker_snapshot.client_order_id.clone()),
        at,
        format!(
            "reconciled {} to {:?} (filled={})",
            broker_snapshot.client_order_id, broker_snapshot.status, filled_qty
        ),
    );
    Ok((next, true))
}

/// Emit an explicit remainder replan proposal ONLY after the graph is fully reconciled (`Q155`).
pub fn propose_remainder_replan(
    state: &OrderGraphState,
    fence_token: u64,
    next_version: u64,
) -> Result<Option<RemainderReplanProposal>, EngineError> {
    check_fence(state, fence_token)?;
    if next_version <= state.plan_version {
        return Err(EngineError::StalePlanVersion {
            expected_after: state.plan_version,
            got: next_version,
        });
    }

    // Fail-closed: block rescheduling while ANY order is unknown, open, or still unblocked-pending.
    for (id, node) in &state.nodes {
        match node.snapshot.as_ref().map(|s| s.status) {
            Some(OrderStatus::SubmittedUnknown) => {
                return Err(EngineError::GraphNotReconciled {
                    reason: format!("order {id} is still submitted_unknown"),
                });
            }
            Some(
                OrderStatus::Accepted | OrderStatus::PartiallyFilled | OrderStatus::CancelPending,
            ) => {
                return Err(EngineError::GraphNotReconciled {
                    reason: format!("order {id} is still open"),
                });
            }
            Some(OrderStatus::PendingSubmit) | None if node.submit_attempted => {
                return Err(EngineError::GraphNotReconciled {
                    reason: format!("order {id} is still submitted_unknown"),
                });
            }
            Some(OrderStatus::PendingSubmit) | None if !node.blocked_by_dependency => {
                return Err(EngineError::GraphNotReconciled {
                    reason: format!("order {id} has not been submitted"),
                });
            }
            _ => {}
        }
    }

    let mut orders = Vec::new();
    let mut source_ids = Vec::new();

    for id in state.dag.topo_order() {
        let Some(node) = state.nodes.get(id) else {
            continue;
        };
        let Some(snap) = &node.snapshot else {
            continue;
        };
        if snap.status == OrderStatus::Canceled
            && snap.remaining_qty > Decimal::ZERO
            && let Some(rem_req) = replan_remainder(snap)?
        {
            orders.push(rem_req);
            source_ids.push(id.clone());
        }
    }

    if orders.is_empty() {
        return Ok(None);
    }

    Ok(Some(RemainderReplanProposal {
        parent_graph_id: state.graph_id.clone(),
        parent_plan_hash: state.plan_hash.clone(),
        proposed_version: next_version,
        orders,
        source_client_order_ids: source_ids,
    }))
}

/// Summarize total reserved / consumed / released / held quantities per asset key.
pub fn graph_reservation_summary(
    state: &OrderGraphState,
) -> Result<BTreeMap<String, ReservationTotals>, EngineError> {
    let mut out: BTreeMap<String, ReservationTotals> = BTreeMap::new();
    for node in state.nodes.values() {
        for res in &node.reservations {
            let held = res.active_held()?;
            let entry = out
                .entry(res.asset_key.clone())
                .or_insert(ReservationTotals {
                    reserved: Decimal::ZERO,
                    consumed: Decimal::ZERO,
                    released: Decimal::ZERO,
                    held: Decimal::ZERO,
                });
            entry.reserved = entry.reserved.checked_add(res.reserved_qty).ok_or(
                EngineError::ArithmeticOverflow {
                    context: "summary_reserved",
                },
            )?;
            entry.consumed = entry.consumed.checked_add(res.consumed_qty).ok_or(
                EngineError::ArithmeticOverflow {
                    context: "summary_consumed",
                },
            )?;
            entry.released = entry.released.checked_add(res.released_qty).ok_or(
                EngineError::ArithmeticOverflow {
                    context: "summary_released",
                },
            )?;
            entry.held = entry
                .held
                .checked_add(held)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "summary_held",
                })?;
        }
    }
    Ok(out)
}

/// Scalar reservation-conservation guard verified by Kani (`Q667`).
pub const fn is_reservation_conserved(
    reserved: i64,
    consumed: i64,
    released: i64,
    held: i64,
) -> bool {
    if reserved < 0 || consumed < 0 || released < 0 || held < 0 {
        return false;
    }
    let Some(used) = consumed.checked_add(released) else {
        return false;
    };
    let Some(total) = used.checked_add(held) else {
        return false;
    };
    total == reserved
}

/// Scalar retry guard: blind retries are strictly forbidden once attempted or unknown (`Q159`).
pub const fn is_order_retry_allowed(submit_attempted: bool, is_unknown: bool) -> bool {
    !submit_attempted && !is_unknown
}

/// Scalar replan guard: replanning is strictly blocked while any order is open or unknown (`Q155`).
pub const fn is_graph_replan_allowed(
    open_count: u32,
    unknown_count: u32,
    unblocked_pending_count: u32,
) -> bool {
    open_count == 0 && unknown_count == 0 && unblocked_pending_count == 0
}
