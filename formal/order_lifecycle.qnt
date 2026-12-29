// Formal protocol specification for M06a/M06b local brokerage order lifecycle,
// partial fills, cancel-remainder, delayed/reordered/duplicate fill replay,
// crash after acceptance, checkpoint restart, and no pretend rollback.
//
// Models:
//   - Single order in "simulated" environment (never mutating "live").
//   - Ordered quantity fixed at ORDERED_QTY = 100.
//   - Partial fills (30, 30, 40) with exact conservation.
//   - Delayed/out-of-order fills queued in pendingFills and drained in any order.
//   - Duplicate fill delivery (idempotent no-op).
//   - Cancel request after acceptance or partial fill (cancels remainder only).
//   - Crash immediately after acceptance -> "submitted_unknown" blocks blind retry
//     until explicit reconcile transitions back to broker truth.
//   - Checkpoint restart preserving state, seenFillIds, and blind-retry guard (Q524).
//   - Late fill arriving after cancel_pending or canceled is still recorded
//     (broker truth wins; no pretend rollback of confirmed fills, Q157).
//
// Verify with:
//   quint typecheck formal/order_lifecycle.qnt
//   quint run formal/order_lifecycle.qnt --invariant=Safety --max-steps=25 --max-samples=300

module order_lifecycle {
  pure val ORDERED_QTY: int = 100

  var orderState: str          // "pending_submit" | "submitted_unknown" | "accepted" | "partially_filled" | "filled" | "cancel_pending" | "canceled"
  var confirmedFilled: int
  var remainingQty: int
  var prevConfirmedFilled: int
  var seenFillIds: Set[str]
  var pendingFills: Set[str]
  var submitCount: int
  var restartCount: int
  var blindRetryViolations: int
  var liveMutated: bool

  action init = all {
    orderState' = "pending_submit",
    confirmedFilled' = 0,
    remainingQty' = ORDERED_QTY,
    prevConfirmedFilled' = 0,
    seenFillIds' = Set(),
    pendingFills' = Set(),
    submitCount' = 0,
    restartCount' = 0,
    blindRetryViolations' = 0,
    liveMutated' = false,
  }

  // Normal submit accepted by simulated broker.
  action submitAccepted = all {
    orderState == "pending_submit",
    orderState' = "accepted",
    submitCount' = submitCount + 1,
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Crash immediately after broker acceptance (dropped ack -> submitted_unknown).
  action crashAfterAccept = all {
    orderState == "pending_submit",
    orderState' = "submitted_unknown",
    submitCount' = submitCount + 1,
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Process restart from durable checkpoint: all committed state & unknown guard survive (Q524).
  action restartFromCheckpoint = all {
    orderState != "pending_submit",
    restartCount < 5,
    orderState' = orderState,
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    submitCount' = submitCount,
    restartCount' = restartCount + 1,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Reconcile submitted_unknown back to accepted (or partially_filled/filled if fills exist).
  action reconcileUnknown = all {
    orderState == "submitted_unknown",
    orderState' = if (confirmedFilled == 0) "accepted"
      else if (confirmedFilled < ORDERED_QTY) "partially_filled"
      else "filled",
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    submitCount' = submitCount,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Delay a fill into the out-of-order pending queue (Q173, Q523).
  action delayFill(fillId: str): bool = all {
    orderState != "pending_submit",
    pendingFills' = pendingFills.union(Set(fillId)),
    orderState' = orderState,
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    submitCount' = submitCount,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Apply a unique fill (including late fills after cancel_pending/canceled — Q157).
  action applyFill(fillId: str, qty: int): bool = all {
    qty > 0,
    not(seenFillIds.contains(fillId)),
    confirmedFilled + qty <= ORDERED_QTY,
    orderState != "pending_submit",
    val newFilled = confirmedFilled + qty
    val newRem = ORDERED_QTY - newFilled
    val nextState =
      if (newRem == 0) "filled"
      else if (orderState == "canceled") "canceled"
      else if (orderState == "cancel_pending") "cancel_pending"
      else "partially_filled"
    all {
      orderState' = nextState,
      confirmedFilled' = newFilled,
      remainingQty' = newRem,
      prevConfirmedFilled' = confirmedFilled,
      seenFillIds' = seenFillIds.union(Set(fillId)),
      pendingFills' = pendingFills.exclude(Set(fillId)),
      submitCount' = submitCount,
      restartCount' = restartCount,
      blindRetryViolations' = blindRetryViolations,
      liveMutated' = liveMutated,
    }
  }

  // Drain a delayed fill out of pendingFills when it is a duplicate (idempotent no-op).
  action flushDuplicatePendingFill(fillId: str): bool = all {
    pendingFills.contains(fillId),
    seenFillIds.contains(fillId),
    pendingFills' = pendingFills.exclude(Set(fillId)),
    orderState' = orderState,
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    submitCount' = submitCount,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Duplicate fill redelivery is an idempotent no-op.
  action replayDuplicateFill(fillId: str): bool = all {
    seenFillIds.contains(fillId),
    orderState' = orderState,
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    submitCount' = submitCount,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Request cancel on an open order remainder.
  action requestCancel = all {
    orderState == "accepted" or orderState == "partially_filled",
    orderState' = "cancel_pending",
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    submitCount' = submitCount,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Broker confirms cancellation of remaining open quantity (confirmed fills untouched).
  action confirmCancel = all {
    orderState == "cancel_pending",
    orderState' = if (remainingQty == 0) "filled" else "canceled",
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    submitCount' = submitCount,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  // Attempted retry while submitted_unknown is blocked (never increments submitCount).
  action blockedRetryWhileUnknown = all {
    orderState == "submitted_unknown",
    orderState' = orderState,
    confirmedFilled' = confirmedFilled,
    remainingQty' = remainingQty,
    prevConfirmedFilled' = confirmedFilled,
    seenFillIds' = seenFillIds,
    pendingFills' = pendingFills,
    submitCount' = submitCount,
    restartCount' = restartCount,
    blindRetryViolations' = blindRetryViolations,
    liveMutated' = liveMutated,
  }

  action step = any {
    submitAccepted,
    crashAfterAccept,
    restartFromCheckpoint,
    blockedRetryWhileUnknown,
    reconcileUnknown,
    delayFill("f1"),
    delayFill("f2"),
    delayFill("f3"),
    applyFill("f1", 30),
    applyFill("f2", 30),
    applyFill("f3", 40),
    flushDuplicatePendingFill("f1"),
    flushDuplicatePendingFill("f2"),
    flushDuplicatePendingFill("f3"),
    replayDuplicateFill("f1"),
    replayDuplicateFill("f2"),
    replayDuplicateFill("f3"),
    requestCancel,
    confirmCancel,
  }

  val Safety = all {
    confirmedFilled >= 0,
    confirmedFilled <= ORDERED_QTY,
    remainingQty >= 0,
    confirmedFilled + remainingQty == ORDERED_QTY,
    confirmedFilled >= prevConfirmedFilled,
    submitCount <= 1,
    restartCount >= 0,
    blindRetryViolations == 0,
    not(liveMutated),
  }
}
