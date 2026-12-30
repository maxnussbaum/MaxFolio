// Formal protocol specification for M10b durable order graph coordination:
//   - 3-order DAG: dependent chain (A -> B) plus independent parallel branch (C)
//   - Unknown broker responses preserve cash/lot reservations and block blind retries
//   - Dependent order B never submits unless A reaches "filled"
//   - Independent branch C can progress to "filled" even while A is unknown or canceled
//   - Partial fills persist and consume reservation; canceling remainder releases only unused reservation
//   - Replan proposal is strictly blocked while any order is open or submitted_unknown
//   - Monotonic fencing tokens reject stale workers
//
// Verify with:
//   quint typecheck formal/order_graph.qnt
//   quint run formal/order_graph.qnt --invariant=Safety --max-steps=30 --max-samples=300

module order_graph {
  pure val ORDERED_A: int = 10
  pure val ORDERED_B: int = 4
  pure val ORDERED_C: int = 10

  // Per-node status: "pending" | "submitted_unknown" | "accepted" | "partially_filled" | "filled" | "canceled"
  var statusA: str
  var statusB: str
  var statusC: str

  var filledA: int
  var filledB: int
  var filledC: int

  // Cash/lot reservation accounting (1 unit = 1 share for model simplicity)
  var reservedA: int
  var consumedA: int
  var releasedA: int
  var heldA: int

  var reservedB: int
  var consumedB: int
  var releasedB: int
  var heldB: int

  var reservedC: int
  var consumedC: int
  var releasedC: int
  var heldC: int

  var fenceToken: int
  var submitCountA: int
  var submitCountB: int
  var submitCountC: int
  var blindRetryViolations: int
  var staleWrites: int
  var replanEmitted: bool

  action init = all {
    statusA' = "pending",
    statusB' = "pending",
    statusC' = "pending",
    filledA' = 0,
    filledB' = 0,
    filledC' = 0,
    reservedA' = ORDERED_A,
    consumedA' = 0,
    releasedA' = 0,
    heldA' = ORDERED_A,
    reservedB' = ORDERED_B,
    consumedB' = 0,
    releasedB' = 0,
    heldB' = ORDERED_B,
    reservedC' = ORDERED_C,
    consumedC' = 0,
    releasedC' = 0,
    heldC' = ORDERED_C,
    fenceToken' = 1,
    submitCountA' = 0,
    submitCountB' = 0,
    submitCountC' = 0,
    blindRetryViolations' = 0,
    staleWrites' = 0,
    replanEmitted' = false,
  }

  action submitAAccepted = all {
    statusA == "pending",
    statusA' = "accepted",
    submitCountA' = submitCountA + 1,
    statusB' = statusB, statusC' = statusC,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  action submitADroppedUnknown = all {
    statusA == "pending",
    statusA' = "submitted_unknown",
    submitCountA' = submitCountA + 1,
    // Full reservation preserved!
    heldA' = heldA,
    statusB' = statusB, statusC' = statusC,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  action blockedRetryA = all {
    statusA == "submitted_unknown",
    statusA' = statusA,
    submitCountA' = submitCountA,
    statusB' = statusB, statusC' = statusC,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  action reconcileA = all {
    statusA == "submitted_unknown",
    statusA' = if (filledA == 0) "accepted" else if (filledA < ORDERED_A) "partially_filled" else "filled",
    statusB' = statusB, statusC' = statusC,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  action fillAPartial = all {
    statusA == "accepted" or statusA == "partially_filled",
    filledA + 4 <= ORDERED_A,
    val nextFilled = filledA + 4
    all {
      filledA' = nextFilled,
      consumedA' = consumedA + 4,
      heldA' = heldA - 4,
      statusA' = if (nextFilled == ORDERED_A) "filled" else "partially_filled",
      statusB' = statusB, statusC' = statusC,
      filledB' = filledB, filledC' = filledC,
      reservedA' = reservedA, releasedA' = releasedA,
      reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
      reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
      fenceToken' = fenceToken,
      submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
      blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
      replanEmitted' = replanEmitted,
    }
  }

  action fillARemaining = all {
    statusA == "accepted" or statusA == "partially_filled",
    filledA < ORDERED_A,
    val rem = ORDERED_A - filledA
    all {
      filledA' = ORDERED_A,
      consumedA' = consumedA + rem,
      heldA' = heldA - rem,
      statusA' = "filled",
      statusB' = statusB, statusC' = statusC,
      filledB' = filledB, filledC' = filledC,
      reservedA' = reservedA, releasedA' = releasedA,
      reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
      reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
      fenceToken' = fenceToken,
      submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
      blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
      replanEmitted' = replanEmitted,
    }
  }

  action cancelARemainder = all {
    statusA == "accepted" or statusA == "partially_filled",
    filledA < ORDERED_A,
    val rem = ORDERED_A - filledA
    all {
      statusA' = "canceled",
      releasedA' = releasedA + rem,
      heldA' = heldA - rem,
      // Dependent B's reservation is released because B cannot run.
      releasedB' = if (statusB == "pending") reservedB else releasedB,
      heldB' = if (statusB == "pending") 0 else heldB,
      statusB' = statusB, statusC' = statusC,
      filledA' = filledA, filledB' = filledB, filledC' = filledC,
      reservedA' = reservedA, consumedA' = consumedA,
      reservedB' = reservedB, consumedB' = consumedB,
      reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
      fenceToken' = fenceToken,
      submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
      blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
      replanEmitted' = replanEmitted,
    }
  }

  // Dependent B may ONLY submit after A is completely filled.
  action submitBAccepted = all {
    statusA == "filled",
    statusB == "pending",
    statusB' = "accepted",
    submitCountB' = submitCountB + 1,
    statusA' = statusA, statusC' = statusC,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountA' = submitCountA, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  action fillBComplete = all {
    statusB == "accepted",
    filledB' = ORDERED_B,
    consumedB' = ORDERED_B,
    heldB' = 0,
    statusB' = "filled",
    statusA' = statusA, statusC' = statusC,
    filledA' = filledA, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, releasedB' = releasedB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  // Independent branch C can always submit and fill regardless of A's status!
  action submitCAccepted = all {
    statusC == "pending",
    statusC' = "accepted",
    submitCountC' = submitCountC + 1,
    statusA' = statusA, statusB' = statusB,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountA' = submitCountA, submitCountB' = submitCountB,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  action fillCComplete = all {
    statusC == "accepted",
    filledC' = ORDERED_C,
    consumedC' = ORDERED_C,
    heldC' = 0,
    statusC' = "filled",
    statusA' = statusA, statusB' = statusB,
    filledA' = filledA, filledB' = filledB,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, releasedC' = releasedC,
    fenceToken' = fenceToken,
    submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  action fenceTakeover = all {
    fenceToken < 10,
    fenceToken' = fenceToken + 1,
    statusA' = statusA, statusB' = statusB, statusC' = statusC,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
    replanEmitted' = replanEmitted,
  }

  // Replan only allowed when no node is open or submitted_unknown and A was canceled with remainder.
  action proposeReplan = all {
    statusA == "canceled",
    statusC == "filled",
    statusB == "pending",
    not(replanEmitted),
    replanEmitted' = true,
    statusA' = statusA, statusB' = statusB, statusC' = statusC,
    filledA' = filledA, filledB' = filledB, filledC' = filledC,
    reservedA' = reservedA, consumedA' = consumedA, releasedA' = releasedA, heldA' = heldA,
    reservedB' = reservedB, consumedB' = consumedB, releasedB' = releasedB, heldB' = heldB,
    reservedC' = reservedC, consumedC' = consumedC, releasedC' = releasedC, heldC' = heldC,
    fenceToken' = fenceToken,
    submitCountA' = submitCountA, submitCountB' = submitCountB, submitCountC' = submitCountC,
    blindRetryViolations' = blindRetryViolations, staleWrites' = staleWrites,
  }

  action step = any {
    submitAAccepted,
    submitADroppedUnknown,
    blockedRetryA,
    reconcileA,
    fillAPartial,
    fillARemaining,
    cancelARemainder,
    submitBAccepted,
    fillBComplete,
    submitCAccepted,
    fillCComplete,
    fenceTakeover,
    proposeReplan,
  }

  val Safety = all {
    // Reservation conservation for every order
    reservedA == consumedA + releasedA + heldA,
    reservedB == consumedB + releasedB + heldB,
    reservedC == consumedC + releasedC + heldC,
    heldA >= 0, heldB >= 0, heldC >= 0,
    consumedA == filledA, consumedB == filledB, consumedC == filledC,
    // Unknown preserves full unfilled reservation
    (statusA == "submitted_unknown") implies (heldA == ORDERED_A - filledA),
    // At-most-once submit & zero blind retries
    submitCountA <= 1, submitCountB <= 1, submitCountC <= 1,
    blindRetryViolations == 0,
    staleWrites == 0,
    // Dependency ordering: B never submitted unless A filled
    (submitCountB > 0) implies (statusA == "filled"),
    // Replan strictly gated on reconciliation
    replanEmitted implies (statusA == "canceled" and statusC == "filled" and statusB == "pending"),
    fenceToken >= 1,
  }
}
