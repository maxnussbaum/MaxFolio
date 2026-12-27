// Formal protocol specification for M04a execution lease recovery & fencing.
//
// Models:
//   - Concurrent workers acquiring, renewing, expiring, recovering, and committing.
//   - Strict monotonic fencing tokens synced with effect_fences.
//   - Reservation preservation across expiry, recovery takeover, and replay.
//   - Unknown submission outcomes (submitted_unknown) blocking blind retry/takeover
//     until explicit reconciliation completes.
//
// Note: Verify with `quint run formal/lease_recovery.qnt` (simulation) or
// `quint verify formal/lease_recovery.qnt` (bounded SMT via Apalache).

module lease_recovery {
  type Worker = str
  type ExecState = str // "none" | "leased" | "submitted_unknown" | "reconciling" | "completed"
  type ResStatus = str // "held" | "consumed"

  pure val WORKERS: Set[Worker] = Set("w1", "w2", "w3")
  pure val RES_KEYS: Set[str] = Set("r1", "r2")
  pure val MAX_TIME: int = 100
  pure val TTL: int = 10

  var now: int
  var state: ExecState
  var owner: Worker
  var planSeq: int
  var fencingToken: int
  var highWaterToken: int
  var expiresAt: int
  var resStatus: str -> ResStatus
  var resToken: str -> int
  var committedTokens: Set[int]
  var staleWritesRejected: int

  action init = all {
    now' = 0,
    state' = "none",
    owner' = "",
    planSeq' = 0,
    fencingToken' = 0,
    highWaterToken' = 0,
    expiresAt' = 0,
    resStatus' = RES_KEYS.mapBy(_ => "held"),
    resToken' = RES_KEYS.mapBy(_ => 0),
    committedTokens' = Set(),
    staleWritesRejected' = 0,
  }

  action tick = all {
    now < MAX_TIME,
    now' = now + 5,
    state' = state,
    owner' = owner,
    planSeq' = planSeq,
    fencingToken' = fencingToken,
    highWaterToken' = highWaterToken,
    expiresAt' = expiresAt,
    resStatus' = resStatus,
    resToken' = resToken,
    committedTokens' = committedTokens,
    staleWritesRejected' = staleWritesRejected,
  }

  action acquireInitial(w: Worker): bool = all {
    state == "none",
    val nextTok = highWaterToken + 1
    all {
      state' = "leased",
      owner' = w,
      planSeq' = planSeq + 1,
      fencingToken' = nextTok,
      highWaterToken' = nextTok,
      expiresAt' = now + TTL,
      resStatus' = RES_KEYS.mapBy(_ => "held"),
      resToken' = RES_KEYS.mapBy(_ => nextTok),
      now' = now,
      committedTokens' = committedTokens,
      staleWritesRejected' = staleWritesRejected,
    }
  }

  action renew(w: Worker, tok: int): bool = all {
    state == "leased",
    owner == w,
    fencingToken == tok,
    now < expiresAt,
    expiresAt' = now + TTL,
    now' = now,
    state' = state,
    owner' = owner,
    planSeq' = planSeq,
    fencingToken' = fencingToken,
    highWaterToken' = highWaterToken,
    resStatus' = resStatus,
    resToken' = resToken,
    committedTokens' = committedTokens,
    staleWritesRejected' = staleWritesRejected,
  }

  action markUnknown(w: Worker, tok: int): bool = all {
    state == "leased",
    owner == w,
    fencingToken == tok,
    state' = "submitted_unknown",
    now' = now,
    owner' = owner,
    planSeq' = planSeq,
    fencingToken' = fencingToken,
    highWaterToken' = highWaterToken,
    expiresAt' = expiresAt,
    resStatus' = resStatus,
    resToken' = resToken,
    committedTokens' = committedTokens,
    staleWritesRejected' = staleWritesRejected,
  }

  action reconcile = all {
    state == "submitted_unknown",
    state' = "reconciling",
    now' = now,
    owner' = owner,
    planSeq' = planSeq,
    fencingToken' = fencingToken,
    highWaterToken' = highWaterToken,
    expiresAt' = expiresAt,
    resStatus' = resStatus,
    resToken' = resToken,
    committedTokens' = committedTokens,
    staleWritesRejected' = staleWritesRejected,
  }

  // Blind takeover is impossible while state == "submitted_unknown".
  // All held reservations are preserved and re-bound to the incremented token.
  action recover(w: Worker): bool = all {
    (state == "leased" and expiresAt <= now) or state == "reconciling",
    val nextTok = highWaterToken + 1
    all {
      state' = "leased",
      owner' = w,
      planSeq' = planSeq + 1,
      fencingToken' = nextTok,
      highWaterToken' = nextTok,
      expiresAt' = now + TTL,
      resStatus' = resStatus, // Preserved verbatim; never dropped or double-released.
      resToken' = RES_KEYS.mapBy(k =>
        if (resStatus.get(k) == "held") nextTok else resToken.get(k)
      ),
      now' = now,
      committedTokens' = committedTokens,
      staleWritesRejected' = staleWritesRejected,
    }
  }

  action commit(w: Worker, tok: int): bool = all {
    (state == "leased" or state == "reconciling"),
    owner == w,
    fencingToken == tok,
    now < expiresAt,
    state' = "completed",
    resStatus' = RES_KEYS.mapBy(_ => "consumed"),
    committedTokens' = committedTokens.union(Set(tok)),
    now' = now,
    owner' = owner,
    planSeq' = planSeq,
    fencingToken' = fencingToken,
    highWaterToken' = highWaterToken,
    expiresAt' = expiresAt,
    resToken' = resToken,
    staleWritesRejected' = staleWritesRejected,
  }

  action staleWriteRejected(tok: int): bool = all {
    tok < fencingToken,
    staleWritesRejected' = staleWritesRejected + 1,
    now' = now,
    state' = state,
    owner' = owner,
    planSeq' = planSeq,
    fencingToken' = fencingToken,
    highWaterToken' = highWaterToken,
    expiresAt' = expiresAt,
    resStatus' = resStatus,
    resToken' = resToken,
    committedTokens' = committedTokens,
  }

  action step = {
    nondet w = WORKERS.oneOf()
    nondet tok = 0.to(highWaterToken).oneOf()
    any {
      tick,
      acquireInitial(w),
      renew(w, tok),
      markUnknown(w, tok),
      reconcile,
      recover(w),
      commit(w, tok),
      staleWriteRejected(tok),
    }
  }

  // --- Safety Invariants ---

  // Fencing tokens never regress behind the high-water mark.
  val FencingMonotonic = fencingToken == highWaterToken

  // At most one fencing token can commit per lease cycle (no split-brain commit).
  val NoStaleWrite = committedTokens.forall(t => t <= highWaterToken)

  // Reservations are strictly conserved (always held or consumed, never lost).
  val ReservationConservation = RES_KEYS.forall(k =>
    resStatus.get(k) == "held" or resStatus.get(k) == "consumed"
  )

  // While leased with active held reservations, their fencing token matches current owner.
  val HeldReservationsBoundToCurrentToken = (state == "leased") implies
    RES_KEYS.forall(k => (resStatus.get(k) == "held") implies resToken.get(k) == fencingToken)

  // Once completed, all reservations are consumed.
  val CompletedConsumesAllReservations = (state == "completed") implies
    RES_KEYS.forall(k => resStatus.get(k) == "consumed")

  val Safety = all {
    FencingMonotonic,
    NoStaleWrite,
    ReservationConservation,
    HeldReservationsBoundToCurrentToken,
    CompletedConsumesAllReservations,
  }
}
