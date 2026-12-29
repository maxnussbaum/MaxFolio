//! Pure order lifecycle transitions enforcing conservation and no pretend rollback (`Q155`, `Q157`).

use maxfolio_domain::Timestamp;
use rust_decimal::Decimal;

use crate::types::{
    CancelRequestId, EngineError, FillEvent, OrderRequest, OrderSnapshot, OrderStatus,
};

/// Apply a confirmed broker fill to an order snapshot.
/// Returns `(updated_snapshot, true)` if newly applied, or `(snapshot, false)` if exact duplicate.
/// Late fills after `CancelPending` / `Canceled` are still recorded (no pretend rollback, `Q157`).
pub fn apply_fill(
    snapshot: &OrderSnapshot,
    fill: &FillEvent,
) -> Result<(OrderSnapshot, bool), EngineError> {
    fill.validate()?;

    if fill.order_id != snapshot.order_id || fill.client_order_id != snapshot.client_order_id {
        return Err(EngineError::InvalidFill {
            reason: "fill does not match target order identifiers".to_string(),
        });
    }

    if let Some(existing) = snapshot.fills.iter().find(|f| f.fill_id == fill.fill_id) {
        if existing.matches_payload(fill) {
            return Ok((snapshot.clone(), false));
        }
        return Err(EngineError::ConflictingFill {
            fill_id: fill.fill_id.to_string(),
        });
    }

    if matches!(
        snapshot.status,
        OrderStatus::Rejected | OrderStatus::PendingSubmit
    ) {
        return Err(EngineError::InvalidStateTransition {
            from: snapshot.status,
            action: "apply_fill",
        });
    }

    let new_filled =
        snapshot
            .filled_qty
            .checked_add(fill.quantity)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "new_filled",
            })?;
    if new_filled > snapshot.ordered_qty {
        return Err(EngineError::OverfillRejected {
            order_id: snapshot.order_id.to_string(),
            ordered: snapshot.ordered_qty.to_string(),
            attempted_filled: new_filled.to_string(),
        });
    }

    let new_remaining =
        snapshot
            .ordered_qty
            .checked_sub(new_filled)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "new_remaining",
            })?;

    let new_status = if new_remaining == Decimal::ZERO {
        OrderStatus::Filled
    } else if matches!(
        snapshot.status,
        OrderStatus::Canceled | OrderStatus::CancelPending
    ) {
        // Keep cancel state intact while recording the confirmed late fill (Q157).
        snapshot.status
    } else {
        OrderStatus::PartiallyFilled
    };

    let mut next = snapshot.clone();
    next.fills.push(fill.clone());
    next.filled_qty = new_filled;
    next.remaining_qty = new_remaining;
    next.status = new_status;
    next.submission_unknown = false;
    next.updated_at = fill.executed_at;
    Ok((next, true))
}

/// Request cancellation of an order's remaining open quantity.
pub fn request_cancel(
    snapshot: &OrderSnapshot,
    cancel_id: CancelRequestId,
    now: Timestamp,
) -> Result<OrderSnapshot, EngineError> {
    if snapshot.submission_unknown {
        return Err(EngineError::UnknownSubmissionBlocked {
            order_id: snapshot.order_id.to_string(),
        });
    }
    match snapshot.status {
        OrderStatus::Accepted | OrderStatus::PartiallyFilled => {
            let mut next = snapshot.clone();
            next.status = OrderStatus::CancelPending;
            next.cancel_request_id = Some(cancel_id);
            next.updated_at = now;
            Ok(next)
        }
        OrderStatus::CancelPending | OrderStatus::Canceled => Ok(snapshot.clone()),
        other => Err(EngineError::InvalidStateTransition {
            from: other,
            action: "request_cancel",
        }),
    }
}

/// Confirm cancellation of the unfilled remainder; confirmed fills remain untouched (`Q157`).
pub fn confirm_cancel(
    snapshot: &OrderSnapshot,
    cancel_id: CancelRequestId,
    now: Timestamp,
) -> Result<OrderSnapshot, EngineError> {
    if snapshot.submission_unknown {
        return Err(EngineError::UnknownSubmissionBlocked {
            order_id: snapshot.order_id.to_string(),
        });
    }
    match snapshot.status {
        OrderStatus::Accepted | OrderStatus::PartiallyFilled | OrderStatus::CancelPending => {
            let mut next = snapshot.clone();
            next.cancel_request_id = Some(cancel_id);
            next.status = if next.remaining_qty == Decimal::ZERO {
                OrderStatus::Filled
            } else {
                OrderStatus::Canceled
            };
            next.updated_at = now;
            Ok(next)
        }
        OrderStatus::Canceled => Ok(snapshot.clone()),
        other => Err(EngineError::InvalidStateTransition {
            from: other,
            action: "confirm_cancel",
        }),
    }
}

/// Produce an explicit remainder replan request when an order has unfilled quantity (`Q155`).
pub fn replan_remainder(snapshot: &OrderSnapshot) -> Result<Option<OrderRequest>, EngineError> {
    if snapshot.remaining_qty <= Decimal::ZERO {
        return Ok(None);
    }
    if snapshot.submission_unknown {
        return Err(EngineError::UnknownSubmissionBlocked {
            order_id: snapshot.order_id.to_string(),
        });
    }
    let mut rem = snapshot.request.clone();
    rem.quantity = snapshot.remaining_qty;
    rem.client_order_id =
        crate::types::ClientOrderId::new(format!("{}-rem", snapshot.client_order_id))?;
    rem.depends_on = vec![];
    rem.validate()?;
    Ok(Some(rem))
}
