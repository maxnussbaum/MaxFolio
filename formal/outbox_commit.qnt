// Formal protocol specification for M02c atomic effect receipts, fencing, and outbox.
//
// Models:
//   - Environment-isolated execution ("research" vs "live").
//   - Monotonic fencing tokens rejecting stale workers before commit.
//   - Atomic commit of effect receipt + outbox entry (or crash before commit).
//   - Duplicate redelivery returning the original receipt (at most one logical effect).
//   - Outbox delivery transitions: pending -> dispatched | dead_letter.
//
// Note: Verify with `quint typecheck formal/outbox_commit.qnt` and
// `quint run formal/outbox_commit.qnt --invariant=Safety --max-steps=20 --max-samples=200`.

module outbox_commit {
  type Env = str // "research" | "live"
  type OutboxStatus = str // "none" | "pending" | "dispatched" | "dead_letter"

  pure val ENVS: Set[Env] = Set("research", "live")
  pure val KEYS: Set[str] = Set("k1", "k2")

  var highWaterToken: int
  var receiptCount: str -> int      // env|key -> 0 or 1
  var receiptHash: str -> str       // env|key -> "" | "hA" | "hB"
  var receiptToken: str -> int      // env|key -> committing token
  var outboxStatus: str -> OutboxStatus
  var conflictsRejected: int
  var staleRejected: int

  pure def slot(env: Env, k: str): str =
    if (env == "research") {
      if (k == "k1") "research|k1" else "research|k2"
    } else {
      if (k == "k1") "live|k1" else "live|k2"
    }

  pure val ALL_SLOTS: Set[str] = Set("research|k1", "research|k2", "live|k1", "live|k2")

  action init = all {
    highWaterToken' = 0,
    receiptCount' = ALL_SLOTS.mapBy(_ => 0),
    receiptHash' = ALL_SLOTS.mapBy(_ => ""),
    receiptToken' = ALL_SLOTS.mapBy(_ => 0),
    outboxStatus' = ALL_SLOTS.mapBy(_ => "none"),
    conflictsRejected' = 0,
    staleRejected' = 0,
  }

  // Advance the monotonic fencing token (new worker takeover).
  action bumpFence = all {
    highWaterToken < 10,
    highWaterToken' = highWaterToken + 1,
    receiptCount' = receiptCount,
    receiptHash' = receiptHash,
    receiptToken' = receiptToken,
    outboxStatus' = outboxStatus,
    conflictsRejected' = conflictsRejected,
    staleRejected' = staleRejected,
  }

  // Atomic commit of receipt + pending outbox entry (same transaction).
  action commitEffect(env: Env, k: str, h: str, tok: int): bool = all {
    tok == highWaterToken,
    tok > 0,
    val s = slot(env, k)
    all {
      receiptCount.get(s) == 0,
      receiptCount' = receiptCount.set(s, 1),
      receiptHash' = receiptHash.set(s, h),
      receiptToken' = receiptToken.set(s, tok),
      outboxStatus' = outboxStatus.set(s, "pending"),
      highWaterToken' = highWaterToken,
      conflictsRejected' = conflictsRejected,
      staleRejected' = staleRejected,
    }
  }

  // Stale worker write rejected before touching receipt or outbox.
  action rejectStale(tok: int): bool = all {
    tok < highWaterToken,
    staleRejected' = staleRejected + 1,
    highWaterToken' = highWaterToken,
    receiptCount' = receiptCount,
    receiptHash' = receiptHash,
    receiptToken' = receiptToken,
    outboxStatus' = outboxStatus,
    conflictsRejected' = conflictsRejected,
  }

  // Redelivery with same key and same payload hash is a deduplicated no-op.
  action replayDuplicate(env: Env, k: str, h: str): bool = all {
    val s = slot(env, k)
    all {
      receiptCount.get(s) == 1,
      receiptHash.get(s) == h,
      highWaterToken' = highWaterToken,
      receiptCount' = receiptCount,
      receiptHash' = receiptHash,
      receiptToken' = receiptToken,
      outboxStatus' = outboxStatus,
      conflictsRejected' = conflictsRejected,
      staleRejected' = staleRejected,
    }
  }

  // Redelivery reusing a key with a conflicting hash is rejected fail-closed.
  action rejectConflict(env: Env, k: str, h: str): bool = all {
    val s = slot(env, k)
    all {
      receiptCount.get(s) == 1,
      receiptHash.get(s) != h,
      conflictsRejected' = conflictsRejected + 1,
      highWaterToken' = highWaterToken,
      receiptCount' = receiptCount,
      receiptHash' = receiptHash,
      receiptToken' = receiptToken,
      outboxStatus' = outboxStatus,
      staleRejected' = staleRejected,
    }
  }

  action dispatchOutbox(env: Env, k: str): bool = all {
    val s = slot(env, k)
    all {
      outboxStatus.get(s) == "pending",
      outboxStatus' = outboxStatus.set(s, "dispatched"),
      highWaterToken' = highWaterToken,
      receiptCount' = receiptCount,
      receiptHash' = receiptHash,
      receiptToken' = receiptToken,
      conflictsRejected' = conflictsRejected,
      staleRejected' = staleRejected,
    }
  }

  action deadLetterOutbox(env: Env, k: str): bool = all {
    val s = slot(env, k)
    all {
      outboxStatus.get(s) == "pending",
      outboxStatus' = outboxStatus.set(s, "dead_letter"),
      highWaterToken' = highWaterToken,
      receiptCount' = receiptCount,
      receiptHash' = receiptHash,
      receiptToken' = receiptToken,
      conflictsRejected' = conflictsRejected,
      staleRejected' = staleRejected,
    }
  }

  action step = {
    nondet env = ENVS.oneOf()
    nondet k = KEYS.oneOf()
    nondet h = Set("hA", "hB").oneOf()
    nondet tok = 0.to(10).oneOf()
    any {
      bumpFence,
      commitEffect(env, k, h, tok),
      rejectStale(tok),
      replayDuplicate(env, k, h),
      rejectConflict(env, k, h),
      dispatchOutbox(env, k),
      deadLetterOutbox(env, k),
    }
  }

  // --- Safety Invariants ---

  // Every (environment, idempotency_key) produces at most one logical receipt.
  val AtMostOneReceiptPerKey = ALL_SLOTS.forall(s =>
    receiptCount.get(s) == 0 or receiptCount.get(s) == 1
  )

  // Every committed receipt has a matching outbox record; none exist without a receipt.
  val ReceiptOutboxAtomic = ALL_SLOTS.forall(s =>
    (receiptCount.get(s) == 1) == (outboxStatus.get(s) != "none")
  )

  // No committed receipt can carry a fencing token ahead of the high-water mark.
  val CommittedTokenBounded = ALL_SLOTS.forall(s =>
    receiptToken.get(s) <= highWaterToken
  )

  // Every receipt records a non-empty payload hash.
  val CommittedHasHash = ALL_SLOTS.forall(s =>
    (receiptCount.get(s) == 1) implies (receiptHash.get(s) != "")
  )

  val Safety = all {
    AtMostOneReceiptPerKey,
    ReceiptOutboxAtomic,
    CommittedTokenBounded,
    CommittedHasHash,
  }
}
