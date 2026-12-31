// Formal protocol specification for M11a irregular deposit investment.
//
// Models:
//   - Stable deposit-event identity and idempotent replay.
//   - Batching by physical account, currency, and selected market session.
//   - A full cancellation lead time before the selected session.
//   - Atomic cancel-versus-create-graph transitions and at-most-once graph creation.
//   - Deposit and spendable-cash caps plus order-reservation conservation.
//   - Calendar coverage loss/recovery and cancellation while no window is assigned.
//
// Time is abstracted to small discrete steps. The `late` deposit is assigned to the
// following session because the first session cannot preserve its configured lead time.
//
// Verify with:
//   quint typecheck formal/deposit_investment.qnt
//   quint run formal/deposit_investment.qnt --invariant=Safety --max-steps=20 --max-samples=200

module deposit_investment {
  pure val USD_S1: str = "acct1|USD|session1"
  pure val EUR_S1: str = "acct1|EUR|session1"
  pure val USD_S2: str = "acct1|USD|session2"

  pure val DEPOSITS: Set[str] = Set("depA", "depB", "depEUR", "depLate")
  pure val BATCHES: Set[str] = Set(USD_S1, EUR_S1, USD_S2)

  // Different currencies and sessions cannot join the first account/USD batch.
  pure val batchForDeposit: str -> str = Map(
    "depA" -> USD_S1,
    "depB" -> USD_S1,
    "depEUR" -> EUR_S1,
    "depLate" -> USD_S2,
  )
  pure val amountForDeposit: str -> int = Map(
    "depA" -> 60,
    "depB" -> 40,
    "depEUR" -> 30,
    "depLate" -> 50,
  )

  // A time step abstracts half of the configured 24-hour cancellation lead.
  pure val WINDOW_AT: str -> int = Map(USD_S1 -> 4, EUR_S1 -> 4, USD_S2 -> 8)
  pure val CANCEL_CUTOFF: str -> int = Map(USD_S1 -> 2, EUR_S1 -> 2, USD_S2 -> 6)

  // Spendable cash is the fresh settled balance after open-order, future-cash,
  // and sleeve/account reserve exclusions have already been applied.
  pure val SPENDABLE_CASH: str -> int = Map(USD_S1 -> 70, EUR_S1 -> 30, USD_S2 -> 45)

  var now: int
  var seenDepositIds: Set[str]
  var batchDepositIds: str -> Set[str]
  var batchAmount: str -> int
  var batchState: str -> str
  var cancelledAt: str -> int
  var graphCount: str -> int
  var graphOrderCount: str -> int
  var maxOrderCount: str -> int
  var graphAmount: str -> int
  var reserved: str -> int
  var consumed: str -> int
  var released: str -> int
  var reflected: str -> int
  var held: str -> int
  var awaitingWithoutWindow: Set[str]
  var awaitingOrderLimit: Set[str]

  pure def minInt(a: int, b: int): int = if (a <= b) a else b

  pure def expectedAmount(key: str, members: str -> Set[str]): int =
    (if (members.get(key).contains("depA")) 60 else 0) +
    (if (members.get(key).contains("depB")) 40 else 0) +
    (if (members.get(key).contains("depEUR")) 30 else 0) +
    (if (members.get(key).contains("depLate")) 50 else 0)

  action init = all {
    now' = 0,
    seenDepositIds' = Set(),
    batchDepositIds' = BATCHES.mapBy(_ => Set()),
    batchAmount' = BATCHES.mapBy(_ => 0),
    batchState' = BATCHES.mapBy(_ => "queued"),
    cancelledAt' = BATCHES.mapBy(_ => -1),
    graphCount' = BATCHES.mapBy(_ => 0),
    graphOrderCount' = BATCHES.mapBy(_ => 0),
    maxOrderCount' = BATCHES.mapBy(_ => 1),
    graphAmount' = BATCHES.mapBy(_ => 0),
    reserved' = BATCHES.mapBy(_ => 0),
    consumed' = BATCHES.mapBy(_ => 0),
    released' = BATCHES.mapBy(_ => 0),
    reflected' = BATCHES.mapBy(_ => 0),
    held' = BATCHES.mapBy(_ => 0),
    awaitingWithoutWindow' = Set(),
    awaitingOrderLimit' = Set(),
  }

  // Deposit identity is unique; distinct events assigned the same batch are coalesced.
  action recordDeposit(depositId: str): bool = {
    val key = batchForDeposit.get(depositId)
    all {
      DEPOSITS.contains(depositId),
      not(seenDepositIds.contains(depositId)),
      batchState.get(key) == "queued",
      now <= CANCEL_CUTOFF.get(key),
      seenDepositIds' = seenDepositIds.union(Set(depositId)),
      batchDepositIds' = batchDepositIds.set(key, batchDepositIds.get(key).union(Set(depositId))),
      batchAmount' = batchAmount.set(key, batchAmount.get(key) + amountForDeposit.get(depositId)),
      now' = now,
      batchState' = batchState,
      cancelledAt' = cancelledAt,
      graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
      graphAmount' = graphAmount,
      reserved' = reserved,
      consumed' = consumed,
      released' = released,
      reflected' = reflected,
      held' = held,
      awaitingWithoutWindow' = awaitingWithoutWindow,
    }
  }

  // Exact redelivery is a no-op: neither batch membership nor its amount changes.
  action replayDeposit(depositId: str): bool = all {
    DEPOSITS.contains(depositId),
    seenDepositIds.contains(depositId),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    batchState' = batchState,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    reflected' = reflected,
    held' = held,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  action advanceTime = all {
    now < 8,
    now' = now + 1,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    batchState' = batchState,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    reflected' = reflected,
    held' = held,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  // A batch without an assigned window remains cancellable until reassessment.
  action cancelBatch(key: str): bool = all {
    BATCHES.contains(key),
    (batchState.get(key) == "queued" and now < CANCEL_CUTOFF.get(key)) or
      (batchState.get(key) == "awaiting_reassessment" and
        (awaitingWithoutWindow.contains(key) or awaitingOrderLimit.contains(key))),
    batchState' = batchState.set(key, "cancelled"),
    cancelledAt' = cancelledAt.set(key, now),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    reflected' = reflected,
    held' = held,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  // Calendar loss moves a nonterminal batch into dispatcher recovery.
  action loseCalendarCoverage(key: str): bool = all {
    BATCHES.contains(key),
    batchState.get(key) == "queued",
    batchState' = batchState.set(key, "awaiting_reassessment"),
    awaitingWithoutWindow' = awaitingWithoutWindow.union(Set(key)),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    reflected' = reflected,
    held' = held,
  }

  // A workflow retry after local calendar recovery assigns a fresh window.
  action restoreCalendarCoverage(key: str): bool = all {
    BATCHES.contains(key),
    batchState.get(key) == "awaiting_reassessment",
    awaitingWithoutWindow.contains(key),
    batchState' = batchState.set(key, "queued"),
    awaitingWithoutWindow' = awaitingWithoutWindow.exclude(Set(key)),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    reflected' = reflected,
    held' = held,
  }

  // The selected session builds no more than one graph, caps graph nodes by
  // max_order_count, and caps spend by queued deposits and current cash.
  action createGraph(key: str, proposedOrderCount: int): bool = {
    val budget = minInt(batchAmount.get(key), SPENDABLE_CASH.get(key))
    all {
      BATCHES.contains(key),
      batchState.get(key) == "queued",
      not(awaitingWithoutWindow.contains(key)),
      now >= WINDOW_AT.get(key),
      batchAmount.get(key) > 0,
      budget == 0 or
        (proposedOrderCount > 0 and proposedOrderCount <= maxOrderCount.get(key)),
      batchState' = batchState.set(key, if (budget > 0) "graph_created" else "no_op"),
      graphCount' = graphCount.set(key, if (budget > 0) graphCount.get(key) + 1 else graphCount.get(key)),
      graphOrderCount' = graphOrderCount.set(key, if (budget > 0) proposedOrderCount else 0),
      maxOrderCount' = maxOrderCount,
      awaitingOrderLimit' = awaitingOrderLimit,
      graphAmount' = graphAmount.set(key, budget),
      reserved' = reserved.set(key, budget),
      held' = held.set(key, budget),
      consumed' = consumed,
      released' = released,
      reflected' = reflected,
      cancelledAt' = cancelledAt,
      now' = now,
      seenDepositIds' = seenDepositIds,
      batchDepositIds' = batchDepositIds,
      batchAmount' = batchAmount,
      awaitingWithoutWindow' = awaitingWithoutWindow,
    }
  }

  // An oversized per-sleeve expansion waits for operator policy/template repair.
  action deferOversizedGraph(key: str, proposedOrderCount: int): bool = all {
    BATCHES.contains(key),
    batchState.get(key) == "queued",
    not(awaitingWithoutWindow.contains(key)),
    now >= WINDOW_AT.get(key),
    minInt(batchAmount.get(key), SPENDABLE_CASH.get(key)) > 0,
    proposedOrderCount > maxOrderCount.get(key),
    batchState' = batchState.set(key, "awaiting_reassessment"),
    awaitingOrderLimit' = awaitingOrderLimit.union(Set(key)),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    reflected' = reflected,
    held' = held,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  // Policy updates can safely retry an order-limit batch under a new pinned cap.
  action adoptUpdatedOrderLimit(key: str, updatedMaxOrderCount: int): bool = all {
    BATCHES.contains(key),
    batchState.get(key) == "awaiting_reassessment",
    awaitingOrderLimit.contains(key),
    updatedMaxOrderCount > 0,
    batchState' = batchState.set(key, "queued"),
    maxOrderCount' = maxOrderCount.set(key, updatedMaxOrderCount),
    awaitingOrderLimit' = awaitingOrderLimit.exclude(Set(key)),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    reflected' = reflected,
    held' = held,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  // M10b consumes a reservation only for a confirmed fill.
  action fillOne(key: str): bool = all {
    BATCHES.contains(key),
    batchState.get(key) == "graph_created",
    held.get(key) > 0,
    consumed' = consumed.set(key, consumed.get(key) + 1),
    held' = held.set(key, held.get(key) - 1),
    reflected' = reflected,
    batchState' = batchState.set(key, if (held.get(key) == 1) "filled" else "graph_created"),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    released' = released,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  // A consumed reservation is cleared only after its exact fill-linked cash
  // journal entry is reflected; unrelated cash projection movement is a stutter.
  action reflectOneFillCash(key: str): bool = all {
    BATCHES.contains(key),
    graphCount.get(key) == 1,
    consumed.get(key) > reflected.get(key),
    reflected' = reflected.set(key, reflected.get(key) + 1),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    batchState' = batchState,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    released' = released,
    held' = held,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  // Cancellation after graph creation releases only its unfilled reservation.
  action cancelGraphRemainder(key: str): bool = all {
    BATCHES.contains(key),
    batchState.get(key) == "graph_created",
    held.get(key) > 0,
    released' = released.set(key, released.get(key) + held.get(key)),
    held' = held.set(key, 0),
    reflected' = reflected,
    batchState' = batchState.set(key, "graph_cancelled"),
    now' = now,
    seenDepositIds' = seenDepositIds,
    batchDepositIds' = batchDepositIds,
    batchAmount' = batchAmount,
    cancelledAt' = cancelledAt,
    graphCount' = graphCount,
    graphOrderCount' = graphOrderCount,
    maxOrderCount' = maxOrderCount,
    awaitingOrderLimit' = awaitingOrderLimit,
    graphAmount' = graphAmount,
    reserved' = reserved,
    consumed' = consumed,
    awaitingWithoutWindow' = awaitingWithoutWindow,
  }

  action step = any {
    recordDeposit("depA"),
    recordDeposit("depB"),
    recordDeposit("depEUR"),
    recordDeposit("depLate"),
    replayDeposit("depA"),
    replayDeposit("depB"),
    replayDeposit("depEUR"),
    replayDeposit("depLate"),
    advanceTime,
    loseCalendarCoverage(USD_S1),
    restoreCalendarCoverage(USD_S1),
    cancelBatch(USD_S1),
    cancelBatch(EUR_S1),
    cancelBatch(USD_S2),
    createGraph(USD_S1, 1),
    createGraph(EUR_S1, 1),
    createGraph(USD_S2, 1),
    deferOversizedGraph(USD_S1, 2),
    adoptUpdatedOrderLimit(USD_S1, 2),
    createGraph(USD_S1, 2),
    fillOne(USD_S1),
    fillOne(EUR_S1),
    fillOne(USD_S2),
    cancelGraphRemainder(USD_S1),
    cancelGraphRemainder(EUR_S1),
    cancelGraphRemainder(USD_S2),
    reflectOneFillCash(USD_S1),
    reflectOneFillCash(EUR_S1),
    reflectOneFillCash(USD_S2),
  }

  val Safety = all {
    // Each event appears once and only in its account/currency/session batch.
    DEPOSITS.forall(id =>
      BATCHES.forall(key =>
        batchDepositIds.get(key).contains(id) ==
          (seenDepositIds.contains(id) and batchForDeposit.get(id) == key)
      )
    ),
    BATCHES.forall(key => batchAmount.get(key) == expectedAmount(key, batchDepositIds)),
    // Every batch creates at most one order graph; canceled batches never create one.
    BATCHES.forall(key => graphCount.get(key) <= 1),
    // Per-sleeve graph expansion cannot exceed the authorization order limit.
    BATCHES.forall(key => graphOrderCount.get(key) <= maxOrderCount.get(key)),
    BATCHES.forall(key => (graphCount.get(key) == 0) implies graphOrderCount.get(key) == 0),
    BATCHES.forall(key =>
      awaitingOrderLimit.contains(key) implies
        (batchState.get(key) == "awaiting_reassessment" or batchState.get(key) == "cancelled")
    ),
    BATCHES.forall(key =>
      (batchState.get(key) == "cancelled") implies
        (graphCount.get(key) == 0 and
          (awaitingWithoutWindow.contains(key) or awaitingOrderLimit.contains(key) or
            cancelledAt.get(key) < CANCEL_CUTOFF.get(key)))
    ),
    BATCHES.forall(key =>
      awaitingWithoutWindow.contains(key) implies
        (batchState.get(key) == "awaiting_reassessment" or
          batchState.get(key) == "cancelled")
    ),
    BATCHES.forall(key =>
      (graphCount.get(key) == 1) implies
        (now >= WINDOW_AT.get(key) and graphAmount.get(key) <= batchAmount.get(key) and
          graphAmount.get(key) <= SPENDABLE_CASH.get(key))
    ),
    BATCHES.forall(key => CANCEL_CUTOFF.get(key) + 2 == WINDOW_AT.get(key)),
    // M10b reservation accounting remains conserved through fills and cancellation.
    BATCHES.forall(key =>
      reserved.get(key) == consumed.get(key) + released.get(key) + held.get(key)
    ),
    BATCHES.forall(key => held.get(key) >= 0),
    BATCHES.forall(key => consumed.get(key) + released.get(key) <= reserved.get(key)),
    // A linked journal can release only consumed cash; unlinked projection changes do not.
    BATCHES.forall(key => reflected.get(key) <= consumed.get(key)),
    BATCHES.forall(key => held.get(key) + consumed.get(key) - reflected.get(key) <= reserved.get(key)),
    now >= 0 and now <= 8,
  }
}
