// Formal protocol specification for M03a double-entry ledger posting, reversal chaining,
// environment isolation, and advisory-locked cash balance projection rebuilds.
//
// Models:
//   - Repeated deposit with same idempotency_key changes cash once.
//   - Double-reversal of the same entry is blocked; reversal-of-reversal is allowed.
//   - Shared advisory lock for concurrent writers vs exclusive advisory lock for rebuild.
//   - Environment isolation between "research" and "live".
//
// Note: Verify with `quint typecheck formal/ledger_protocol.qnt` and
// `quint run formal/ledger_protocol.qnt --invariant=Safety --max-steps=20 --max-samples=200`.

module ledger_protocol {
  pure val ENTRIES: Set[str] = Set("e1", "e2", "e3")
  pure val REVS: Set[str] = Set("r1", "r2")

  // Advisory lock state (shared writers vs exclusive rebuild).
  var writersActive: int
  var rebuildActive: bool

  // Research environment ledger state (mirrored independently from live).
  var postedResearch: Set[str]
  var postedLive: Set[str]

  // Authoritative net cash delta from append-only journal entries.
  var ledgerSumResearch: int
  var ledgerSumLive: int

  // Rebuildable cash_balances projection.
  var projResearch: int
  var projLive: int

  // Reversal links: original_id -> reversal_id (partial unique index).
  var reversedBy: str -> str
  var revTarget: str -> str
  var revActive: Set[str]

  // Idempotency keys already posted in research.
  var seenIdemKeys: Set[str]

  action init = all {
    writersActive' = 0,
    rebuildActive' = false,
    postedResearch' = Set(),
    postedLive' = Set(),
    ledgerSumResearch' = 0,
    ledgerSumLive' = 0,
    projResearch' = 0,
    projLive' = 0,
    reversedBy' = ENTRIES.union(REVS).mapBy(_ => ""),
    revTarget' = REVS.mapBy(_ => ""),
    revActive' = Set(),
    seenIdemKeys' = Set(),
  }

  // Acquire shared writer lock (blocked while rebuild holds exclusive lock).
  action writerEnter = all {
    not(rebuildActive),
    writersActive < 3,
    writersActive' = writersActive + 1,
    rebuildActive' = rebuildActive,
    postedResearch' = postedResearch,
    postedLive' = postedLive,
    ledgerSumResearch' = ledgerSumResearch,
    ledgerSumLive' = ledgerSumLive,
    projResearch' = projResearch,
    projLive' = projLive,
    reversedBy' = reversedBy,
    revTarget' = revTarget,
    revActive' = revActive,
    seenIdemKeys' = seenIdemKeys,
  }

  action writerExit = all {
    writersActive > 0,
    writersActive' = writersActive - 1,
    rebuildActive' = rebuildActive,
    postedResearch' = postedResearch,
    postedLive' = postedLive,
    ledgerSumResearch' = ledgerSumResearch,
    ledgerSumLive' = ledgerSumLive,
    projResearch' = projResearch,
    projLive' = projLive,
    reversedBy' = reversedBy,
    revTarget' = revTarget,
    revActive' = revActive,
    seenIdemKeys' = seenIdemKeys,
  }

  // Post a balanced +100 deposit in research (idempotent by key).
  action postResearchDeposit(e: str): bool = all {
    writersActive > 0,
    not(rebuildActive),
    not(seenIdemKeys.contains(e)),
    not(postedResearch.contains(e)),
    postedResearch' = postedResearch.union(Set(e)),
    seenIdemKeys' = seenIdemKeys.union(Set(e)),
    ledgerSumResearch' = ledgerSumResearch + 100,
    projResearch' = projResearch + 100,
    writersActive' = writersActive,
    rebuildActive' = rebuildActive,
    postedLive' = postedLive,
    ledgerSumLive' = ledgerSumLive,
    projLive' = projLive,
    reversedBy' = reversedBy,
    revTarget' = revTarget,
    revActive' = revActive,
  }

  // Repeated deposit with an already-seen idempotency key is a no-op (cash changes once).
  action replayResearchDeposit(e: str): bool = all {
    writersActive > 0,
    seenIdemKeys.contains(e),
    writersActive' = writersActive,
    rebuildActive' = rebuildActive,
    postedResearch' = postedResearch,
    postedLive' = postedLive,
    ledgerSumResearch' = ledgerSumResearch,
    ledgerSumLive' = ledgerSumLive,
    projResearch' = projResearch,
    projLive' = projLive,
    reversedBy' = reversedBy,
    revTarget' = revTarget,
    revActive' = revActive,
    seenIdemKeys' = seenIdemKeys,
  }

  // Post a balanced +50 deposit in live (isolated from research).
  action postLiveDeposit(e: str): bool = all {
    writersActive > 0,
    not(rebuildActive),
    not(postedLive.contains(e)),
    postedLive' = postedLive.union(Set(e)),
    ledgerSumLive' = ledgerSumLive + 50,
    projLive' = projLive + 50,
    writersActive' = writersActive,
    rebuildActive' = rebuildActive,
    postedResearch' = postedResearch,
    ledgerSumResearch' = ledgerSumResearch,
    projResearch' = projResearch,
    reversedBy' = reversedBy,
    revTarget' = revTarget,
    revActive' = revActive,
    seenIdemKeys' = seenIdemKeys,
  }

  // Reverse a posted research entry once (double-reversal blocked; self-reversal blocked).
  action reverseResearch(target: str, r: str): bool = all {
    writersActive > 0,
    not(rebuildActive),
    target != r,
    postedResearch.contains(target),
    not(revActive.contains(r)),
    reversedBy.get(target) == "",
    reversedBy' = reversedBy.set(target, r),
    revTarget' = revTarget.set(r, target),
    revActive' = revActive.union(Set(r)),
    ledgerSumResearch' = ledgerSumResearch - 100,
    projResearch' = projResearch - 100,
    writersActive' = writersActive,
    rebuildActive' = rebuildActive,
    postedResearch' = postedResearch,
    postedLive' = postedLive,
    ledgerSumLive' = ledgerSumLive,
    projLive' = projLive,
    seenIdemKeys' = seenIdemKeys,
  }

  // Reversal of a reversal restores +100 as a linked audit chain (REVS size 2 bounds depth to 2).
  action reverseReversal(revId: str, restoreId: str): bool = all {
    writersActive > 0,
    not(rebuildActive),
    revId != restoreId,
    revActive.contains(revId),
    not(revActive.contains(restoreId)),
    reversedBy.get(revId) == "",
    reversedBy' = reversedBy.set(revId, restoreId),
    revTarget' = revTarget.set(restoreId, revId),
    revActive' = revActive.union(Set(restoreId)),
    ledgerSumResearch' = ledgerSumResearch + 100,
    projResearch' = projResearch + 100,
    writersActive' = writersActive,
    rebuildActive' = rebuildActive,
    postedResearch' = postedResearch,
    postedLive' = postedLive,
    ledgerSumLive' = ledgerSumLive,
    projLive' = projLive,
    seenIdemKeys' = seenIdemKeys,
  }

  // Exclusive advisory lock for projection rebuild (cannot run while writers active).
  action beginRebuild = all {
    not(rebuildActive),
    writersActive == 0,
    rebuildActive' = true,
    projResearch' = 0,
    projLive' = 0,
    writersActive' = writersActive,
    postedResearch' = postedResearch,
    postedLive' = postedLive,
    ledgerSumResearch' = ledgerSumResearch,
    ledgerSumLive' = ledgerSumLive,
    reversedBy' = reversedBy,
    revTarget' = revTarget,
    revActive' = revActive,
    seenIdemKeys' = seenIdemKeys,
  }

  action finishRebuild = all {
    rebuildActive,
    rebuildActive' = false,
    projResearch' = ledgerSumResearch,
    projLive' = ledgerSumLive,
    writersActive' = writersActive,
    postedResearch' = postedResearch,
    postedLive' = postedLive,
    ledgerSumResearch' = ledgerSumResearch,
    ledgerSumLive' = ledgerSumLive,
    reversedBy' = reversedBy,
    revTarget' = revTarget,
    revActive' = revActive,
    seenIdemKeys' = seenIdemKeys,
  }

  action step = {
    nondet e = ENTRIES.oneOf()
    nondet r = REVS.oneOf()
    nondet r2 = REVS.oneOf()
    any {
      writerEnter,
      writerExit,
      postResearchDeposit(e),
      replayResearchDeposit(e),
      postLiveDeposit(e),
      reverseResearch(e, r),
      reverseReversal(r, r2),
      beginRebuild,
      finishRebuild,
    }
  }

  // --- Safety Invariants ---

  // Shared writers and exclusive rebuild never hold the advisory lock concurrently.
  val AdvisoryLockExclusion = not(rebuildActive and writersActive > 0)

  // Whenever no rebuild is mid-flight, cash_balances matches the append-only ledger exactly.
  val ProjectionMatchesLedger = not(rebuildActive) implies all {
    projResearch == ledgerSumResearch,
    projLive == ledgerSumLive,
  }

  // No entry ever reverses itself.
  val NoSelfReversal = REVS.forall(r => revTarget.get(r) != r)

  // No two distinct active reversals may target the same entry (double-reversal blocked).
  val NoDoubleReversal = REVS.forall(r1 =>
    REVS.forall(r2 =>
      (revActive.contains(r1) and revActive.contains(r2) and r1 != r2) implies
        (revTarget.get(r1) != revTarget.get(r2))
    )
  )

  // Reversal links remain bounded to entries that actually exist.
  val ReversalsLinkToExistingEntries = ENTRIES.forall(e =>
    (reversedBy.get(e) != "") implies postedResearch.contains(e)
  )

  val Safety = all {
    AdvisoryLockExclusion,
    ProjectionMatchesLedger,
    NoSelfReversal,
    NoDoubleReversal,
    ReversalsLinkToExistingEntries,
  }
}
