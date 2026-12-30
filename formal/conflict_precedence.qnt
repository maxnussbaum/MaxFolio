// Formal protocol specification for M09b conflict-resolution precedence & order netting
// (Q616, Q621, Q668).
//
// Models:
//   - 9-level deterministic conflict-resolution precedence (1 = highest, 9 = lowest):
//       1: legal/regulatory/employer compliance
//       2: execution environment, capability & account permissions
//       3: emergency stops & suspension
//       4: hard portfolio/sleeve risk, leverage & margin limits
//       5: explicit withdrawals & protected cash reservations
//       6: protected/unmanaged holdings & verified lot-basis constraints
//       7: cross-account & cross-strategy wash-sale restrictions
//       8: mandatory portfolio policy (cash-only, no implicit borrowing)
//       9: discretionary strategy objectives
//   - Same-(env, account, instrument) order netting conservation & single-side guarantee.
//   - Cross-environment / cross-account netting isolation.
//   - Cross-strategy wash-sale fail-closed blocking.
//   - Hard-limit non-relaxation (infeasible candidates are never selected).
//
// Verify with:
//   quint typecheck formal/conflict_precedence.qnt
//   quint run formal/conflict_precedence.qnt --invariant=Safety --max-steps=20 --max-samples=200

module conflict_precedence {
  pure val ENVS: Set[str] = Set("simulated", "live")
  pure val ACCOUNTS: Set[str] = Set("acct_a", "acct_b")

  // Precedence ranks: lower integer = higher priority (1..9).
  pure val COMPLIANCE: int = 1
  pure val CAPABILITY: int = 2
  pure val EMERGENCY_STOP: int = 3
  pure val HARD_RISK: int = 4
  pure val CASH_RESERVATION: int = 5
  pure val PROTECTED_HOLDING: int = 6
  pure val WASH_SALE: int = 7
  pure val MANDATORY_POLICY: int = 8
  pure val DISCRETIONARY: int = 9

  var grossBuy: int
  var grossSell: int
  var internalNetted: int
  var netBuy: int
  var netSell: int
  var envBuy: str
  var envSell: str
  var acctBuy: str
  var acctSell: str
  var activeBlockLevel: int
  var candidateFeasible: bool
  var candidateSelected: bool
  var washSaleConflict: bool
  var washSaleBlocked: bool

  pure def minInt(a: int, b: int): int =
    if (a <= b) a else b

  pure def isBlocked(blockLevel: int): bool =
    blockLevel >= COMPLIANCE and blockLevel <= MANDATORY_POLICY

  action init = all {
    grossBuy' = 0,
    grossSell' = 0,
    internalNetted' = 0,
    netBuy' = 0,
    netSell' = 0,
    envBuy' = "simulated",
    envSell' = "simulated",
    acctBuy' = "acct_a",
    acctSell' = "acct_a",
    activeBlockLevel' = DISCRETIONARY,
    candidateFeasible' = true,
    candidateSelected' = false,
    washSaleConflict' = false,
    washSaleBlocked' = false,
  }

  action submitAndNet(
    bQty: int,
    sQty: int,
    eBuy: str,
    eSell: str,
    aBuy: str,
    aSell: str,
  ): bool = {
    val compatible = (eBuy == eSell) and (aBuy == aSell)
    val netted = if (compatible) minInt(bQty, sQty) else 0
    val remBuy = bQty - netted
    val remSell = sQty - netted
    all {
      bQty >= 0,
      sQty >= 0,
      ENVS.contains(eBuy),
      ENVS.contains(eSell),
      ACCOUNTS.contains(aBuy),
      ACCOUNTS.contains(aSell),
      grossBuy' = bQty,
      grossSell' = sQty,
      internalNetted' = netted,
      netBuy' = remBuy,
      netSell' = remSell,
      envBuy' = eBuy,
      envSell' = eSell,
      acctBuy' = aBuy,
      acctSell' = aSell,
      activeBlockLevel' = activeBlockLevel,
      candidateFeasible' = candidateFeasible,
      candidateSelected' = candidateSelected,
      washSaleConflict' = washSaleConflict,
      washSaleBlocked' = washSaleBlocked,
    }
  }

  action evaluatePrecedence(blockLevel: int, wsConflict: bool): bool = {
    val effectiveBlock =
      if (wsConflict and blockLevel > WASH_SALE) WASH_SALE else blockLevel
    val blocked = isBlocked(effectiveBlock)
    val feasible = not(blocked)
    all {
      blockLevel >= COMPLIANCE,
      blockLevel <= DISCRETIONARY,
      grossBuy' = grossBuy,
      grossSell' = grossSell,
      internalNetted' = internalNetted,
      netBuy' = netBuy,
      netSell' = netSell,
      envBuy' = envBuy,
      envSell' = envSell,
      acctBuy' = acctBuy,
      acctSell' = acctSell,
      activeBlockLevel' = effectiveBlock,
      candidateFeasible' = feasible,
      candidateSelected' = feasible,
      washSaleConflict' = wsConflict,
      washSaleBlocked' = wsConflict,
    }
  }

  action stepNet = {
    nondet b = Set(0, 5, 10, 25).oneOf()
    nondet s = Set(0, 5, 10, 25).oneOf()
    nondet eb = ENVS.oneOf()
    nondet es = ENVS.oneOf()
    nondet ab = ACCOUNTS.oneOf()
    nondet as_ = ACCOUNTS.oneOf()
    submitAndNet(b, s, eb, es, ab, as_)
  }

  action stepPrecedence = {
    nondet lvl = Set(
      COMPLIANCE,
      CAPABILITY,
      EMERGENCY_STOP,
      HARD_RISK,
      CASH_RESERVATION,
      PROTECTED_HOLDING,
      WASH_SALE,
      MANDATORY_POLICY,
      DISCRETIONARY,
    ).oneOf()
    nondet ws = Set(false, true).oneOf()
    evaluatePrecedence(lvl, ws)
  }

  action step = any {
    stepNet,
    stepPrecedence,
  }

  // Conservation: grossBuy - grossSell == netBuy - netSell and netted <= min(grossBuy, grossSell).
  val inv_netting_conservation =
    (grossBuy - grossSell == netBuy - netSell)
      and (internalNetted >= 0)
      and (netBuy == grossBuy - internalNetted)
      and (netSell == grossSell - internalNetted)

  // Isolation: orders in different environments or accounts never net internally.
  val inv_isolation =
    ((envBuy != envSell) or (acctBuy != acctSell)) implies (internalNetted == 0)

  // Single-side: compatible netted orders never leave simultaneous opposing external legs.
  val inv_single_external_side =
    ((envBuy == envSell) and (acctBuy == acctSell)) implies ((netBuy == 0) or (netSell == 0))

  // Precedence non-relaxation: any block level 1..8 prevents selection.
  val inv_precedence_monotonic =
    isBlocked(activeBlockLevel) implies (not(candidateFeasible) and not(candidateSelected))

  // Hard limits: infeasible candidates are never selected.
  val inv_never_select_infeasible =
    not(candidateFeasible) implies not(candidateSelected)

  // Wash-sale fail-closed: flagged wash-sale conflict is always blocked and never selected.
  val inv_wash_sale_fail_closed =
    washSaleConflict implies (washSaleBlocked and activeBlockLevel <= WASH_SALE and not(candidateSelected))

  val Safety =
    inv_netting_conservation
      and inv_isolation
      and inv_single_external_side
      and inv_precedence_monotonic
      and inv_never_select_infeasible
      and inv_wash_sale_fail_closed
}
