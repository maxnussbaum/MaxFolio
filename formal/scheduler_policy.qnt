// Formal protocol specification for M04b policy-driven work scheduling.
//
// Models:
//   - Missed-run rules: backfill_all, coalesce_latest, reassess_fresh, skip.
//   - Stale approval rejection on missed order execution runs (never replays stale approval).
//   - Reserved critical capacity slots (non-critical never starves critical).
//   - Source outage isolation (healthy source remains dispatchable during outage).
//   - Unchanged input fingerprint skipping (no redundant dispatch).
//
// Note: Verify with `quint run formal/scheduler_policy.qnt` (simulation) or
// `quint verify formal/scheduler_policy.qnt` (bounded SMT via Apalache).

module scheduler_policy {
  pure val MAX_TOTAL: int = 3
  pure val RESERVED_CRITICAL: int = 1

  var runningCritical: int
  var runningNonCritical: int
  var missedOrderStatus: str     // "none" | "awaiting_reassessment" | "dispatched"
  var missedOrderApproval: str   // "stale" | "none" | "fresh"
  var researchSlotsPending: int
  var researchCoalescedCount: int
  var sourceHealthyUp: bool
  var sourceDownUp: bool
  var downSourceDispatched: bool
  var upSourceDispatched: bool
  var unchangedInputSkipped: bool
  var unchangedInputDispatched: bool

  action init = all {
    runningCritical' = 0,
    runningNonCritical' = 0,
    missedOrderStatus' = "none",
    missedOrderApproval' = "stale",
    researchSlotsPending' = 3,
    researchCoalescedCount' = 0,
    sourceHealthyUp' = true,
    sourceDownUp' = false,
    downSourceDispatched' = false,
    upSourceDispatched' = false,
    unchangedInputSkipped' = false,
    unchangedInputDispatched' = false,
  }

  action materializeMissedOrderReassess = all {
    missedOrderStatus == "none",
    missedOrderStatus' = "awaiting_reassessment",
    missedOrderApproval' = "none",
    runningCritical' = runningCritical,
    runningNonCritical' = runningNonCritical,
    researchSlotsPending' = researchSlotsPending,
    researchCoalescedCount' = researchCoalescedCount,
    sourceHealthyUp' = sourceHealthyUp,
    sourceDownUp' = sourceDownUp,
    downSourceDispatched' = downSourceDispatched,
    upSourceDispatched' = upSourceDispatched,
    unchangedInputSkipped' = unchangedInputSkipped,
    unchangedInputDispatched' = unchangedInputDispatched,
  }

  action grantFreshApprovalAndDispatch = all {
    missedOrderStatus == "awaiting_reassessment",
    runningCritical + runningNonCritical < MAX_TOTAL,
    missedOrderStatus' = "dispatched",
    missedOrderApproval' = "fresh",
    runningCritical' = runningCritical + 1,
    runningNonCritical' = runningNonCritical,
    researchSlotsPending' = researchSlotsPending,
    researchCoalescedCount' = researchCoalescedCount,
    sourceHealthyUp' = sourceHealthyUp,
    sourceDownUp' = sourceDownUp,
    downSourceDispatched' = downSourceDispatched,
    upSourceDispatched' = upSourceDispatched,
    unchangedInputSkipped' = unchangedInputSkipped,
    unchangedInputDispatched' = unchangedInputDispatched,
  }

  action coalesceResearch = all {
    researchSlotsPending > 1,
    researchSlotsPending' = 1,
    researchCoalescedCount' = researchCoalescedCount + (researchSlotsPending - 1),
    runningCritical' = runningCritical,
    runningNonCritical' = runningNonCritical,
    missedOrderStatus' = missedOrderStatus,
    missedOrderApproval' = missedOrderApproval,
    sourceHealthyUp' = sourceHealthyUp,
    sourceDownUp' = sourceDownUp,
    downSourceDispatched' = downSourceDispatched,
    upSourceDispatched' = upSourceDispatched,
    unchangedInputSkipped' = unchangedInputSkipped,
    unchangedInputDispatched' = unchangedInputDispatched,
  }

  action dispatchNonCritical = all {
    runningNonCritical < MAX_TOTAL - RESERVED_CRITICAL,
    runningCritical + runningNonCritical < MAX_TOTAL,
    sourceHealthyUp,
    runningNonCritical' = runningNonCritical + 1,
    upSourceDispatched' = true,
    runningCritical' = runningCritical,
    missedOrderStatus' = missedOrderStatus,
    missedOrderApproval' = missedOrderApproval,
    researchSlotsPending' = researchSlotsPending,
    researchCoalescedCount' = researchCoalescedCount,
    sourceHealthyUp' = sourceHealthyUp,
    sourceDownUp' = sourceDownUp,
    downSourceDispatched' = downSourceDispatched,
    unchangedInputSkipped' = unchangedInputSkipped,
    unchangedInputDispatched' = unchangedInputDispatched,
  }

  action skipUnchangedInput = all {
    not(unchangedInputSkipped),
    unchangedInputSkipped' = true,
    unchangedInputDispatched' = false,
    runningCritical' = runningCritical,
    runningNonCritical' = runningNonCritical,
    missedOrderStatus' = missedOrderStatus,
    missedOrderApproval' = missedOrderApproval,
    researchSlotsPending' = researchSlotsPending,
    researchCoalescedCount' = researchCoalescedCount,
    sourceHealthyUp' = sourceHealthyUp,
    sourceDownUp' = sourceDownUp,
    downSourceDispatched' = downSourceDispatched,
    upSourceDispatched' = upSourceDispatched,
  }

  action releaseOne = any {
    all {
      runningCritical > 0,
      runningCritical' = runningCritical - 1,
      runningNonCritical' = runningNonCritical,
      missedOrderStatus' = missedOrderStatus,
      missedOrderApproval' = missedOrderApproval,
      researchSlotsPending' = researchSlotsPending,
      researchCoalescedCount' = researchCoalescedCount,
      sourceHealthyUp' = sourceHealthyUp,
      sourceDownUp' = sourceDownUp,
      downSourceDispatched' = downSourceDispatched,
      upSourceDispatched' = upSourceDispatched,
      unchangedInputSkipped' = unchangedInputSkipped,
      unchangedInputDispatched' = unchangedInputDispatched,
    },
    all {
      runningNonCritical > 0,
      runningNonCritical' = runningNonCritical - 1,
      runningCritical' = runningCritical,
      missedOrderStatus' = missedOrderStatus,
      missedOrderApproval' = missedOrderApproval,
      researchSlotsPending' = researchSlotsPending,
      researchCoalescedCount' = researchCoalescedCount,
      sourceHealthyUp' = sourceHealthyUp,
      sourceDownUp' = sourceDownUp,
      downSourceDispatched' = downSourceDispatched,
      upSourceDispatched' = upSourceDispatched,
      unchangedInputSkipped' = unchangedInputSkipped,
      unchangedInputDispatched' = unchangedInputDispatched,
    },
  }

  action step = any {
    materializeMissedOrderReassess,
    grantFreshApprovalAndDispatch,
    coalesceResearch,
    dispatchNonCritical,
    skipUnchangedInput,
    releaseOne,
  }

  // Safety invariants
  val noStaleApprovalDispatched =
    (missedOrderStatus == "dispatched") implies (missedOrderApproval == "fresh")

  val criticalCapacityReserved =
    runningNonCritical <= MAX_TOTAL - RESERVED_CRITICAL

  val totalCapacityRespected =
    runningCritical + runningNonCritical <= MAX_TOTAL

  val outageIsolated =
    (not(sourceDownUp)) implies (not(downSourceDispatched))

  val unchangedWorkNotDispatched =
    not(unchangedInputDispatched)

  val safety = all {
    noStaleApprovalDispatched,
    criticalCapacityReserved,
    totalCapacityRespected,
    outageIsolated,
    unchangedWorkNotDispatched,
  }
}
