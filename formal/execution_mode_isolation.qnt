// Formal protocol specification for M04d execution-mode isolation (Q624, Q625, Q653, Q668).
//
// Models:
//   - All 10 independent execution modes grouped into 4 environment queues plus disabled.
//   - Non-interference: disabled, backtest, replay, research, local_simulation,
//     broker_paper, live_shadow, and recommendation_only never hold live execution authority.
//   - Live promotion gate: transitioning into approval_live or automated_live requires
//     explicit authorization bound to the exact target mode (approvedTargetMode).
//   - Queue isolation / anti-starvation: research/simulated/shadow workloads cannot consume
//     worker slots reserved for live operational workloads.
//
// Verify with:
//   quint typecheck formal/execution_mode_isolation.qnt
//   quint run formal/execution_mode_isolation.qnt --invariant=safety --max-steps=20 --max-samples=200

module execution_mode_isolation {
  pure val NON_EXEC_LIVE_MODES: Set[str] = Set(
    "disabled",
    "backtest",
    "replay",
    "research",
    "local_simulation",
    "broker_paper",
    "live_shadow",
    "recommendation_only",
  )

  pure val LIVE_EXECUTION_MODES: Set[str] = Set(
    "approval_live",
    "automated_live",
  )

  pure val MAX_TOTAL_SLOTS: int = 4
  pure val RESERVED_LIVE_SLOTS: int = 2

  var currentMode: str
  var authorizedTargetMode: str   // "none" | "approval_live" | "automated_live"
  var lastAuthorizedMode: str     // "none" | "approval_live" | "automated_live"
  var holdsLiveAuthority: bool

  var liveRunning: int
  var shadowRunning: int
  var simulatedRunning: int
  var researchRunning: int

  pure def modeGrantsLiveAuthority(m: str): bool = LIVE_EXECUTION_MODES.contains(m)

  action init = all {
    currentMode' = "research",
    authorizedTargetMode' = "none",
    lastAuthorizedMode' = "none",
    holdsLiveAuthority' = modeGrantsLiveAuthority("research"),
    liveRunning' = 0,
    shadowRunning' = 0,
    simulatedRunning' = 0,
    researchRunning' = 0,
  }

  action dispatchResearch = all {
    researchRunning + simulatedRunning + shadowRunning < MAX_TOTAL_SLOTS - RESERVED_LIVE_SLOTS,
    liveRunning + shadowRunning + simulatedRunning + researchRunning < MAX_TOTAL_SLOTS,
    researchRunning' = researchRunning + 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
  }

  action completeResearch = all {
    researchRunning > 0,
    researchRunning' = researchRunning - 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
  }

  action dispatchSimulated = all {
    liveRunning + shadowRunning + simulatedRunning + researchRunning < MAX_TOTAL_SLOTS,
    researchRunning + simulatedRunning + shadowRunning < MAX_TOTAL_SLOTS - RESERVED_LIVE_SLOTS,
    simulatedRunning' = simulatedRunning + 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    researchRunning' = researchRunning,
  }

  action completeSimulated = all {
    simulatedRunning > 0,
    simulatedRunning' = simulatedRunning - 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    researchRunning' = researchRunning,
  }

  action dispatchShadow = all {
    liveRunning + shadowRunning + simulatedRunning + researchRunning < MAX_TOTAL_SLOTS,
    shadowRunning + researchRunning + simulatedRunning < MAX_TOTAL_SLOTS - RESERVED_LIVE_SLOTS,
    shadowRunning' = shadowRunning + 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action completeShadow = all {
    shadowRunning > 0,
    shadowRunning' = shadowRunning - 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action dispatchLive = all {
    liveRunning < RESERVED_LIVE_SLOTS,
    liveRunning + shadowRunning + simulatedRunning + researchRunning < MAX_TOTAL_SLOTS,
    liveRunning' = liveRunning + 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action completeLive = all {
    liveRunning > 0,
    liveRunning' = liveRunning - 1,
    currentMode' = currentMode,
    authorizedTargetMode' = authorizedTargetMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action authorizeApprovalLive = all {
    authorizedTargetMode' = "approval_live",
    currentMode' = currentMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action authorizeAutomatedLive = all {
    authorizedTargetMode' = "automated_live",
    currentMode' = currentMode,
    lastAuthorizedMode' = lastAuthorizedMode,
    holdsLiveAuthority' = holdsLiveAuthority,
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action promoteToApprovalLive = all {
    authorizedTargetMode == "approval_live",
    currentMode' = "approval_live",
    lastAuthorizedMode' = "approval_live",
    authorizedTargetMode' = "none",
    holdsLiveAuthority' = modeGrantsLiveAuthority("approval_live"),
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action promoteToAutomatedLive = all {
    authorizedTargetMode == "automated_live",
    currentMode' = "automated_live",
    lastAuthorizedMode' = "automated_live",
    authorizedTargetMode' = "none",
    holdsLiveAuthority' = modeGrantsLiveAuthority("automated_live"),
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action downgradeToPaper = all {
    currentMode' = "broker_paper",
    authorizedTargetMode' = "none",
    lastAuthorizedMode' = "none",
    holdsLiveAuthority' = modeGrantsLiveAuthority("broker_paper"),
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action emergencyDisable = all {
    currentMode' = "disabled",
    authorizedTargetMode' = "none",
    lastAuthorizedMode' = "none",
    holdsLiveAuthority' = modeGrantsLiveAuthority("disabled"),
    liveRunning' = liveRunning,
    shadowRunning' = shadowRunning,
    simulatedRunning' = simulatedRunning,
    researchRunning' = researchRunning,
  }

  action step = any {
    dispatchResearch,
    completeResearch,
    dispatchSimulated,
    completeSimulated,
    dispatchShadow,
    completeShadow,
    dispatchLive,
    completeLive,
    authorizeApprovalLive,
    authorizeAutomatedLive,
    promoteToApprovalLive,
    promoteToAutomatedLive,
    downgradeToPaper,
    emergencyDisable,
  }

  val nonInterference =
    (NON_EXEC_LIVE_MODES.contains(currentMode)) implies (not(holdsLiveAuthority))

  val promotionRequiresMatchingAuthorization =
    (LIVE_EXECUTION_MODES.contains(currentMode)) implies (lastAuthorizedMode == currentMode)

  val liveCapacityPreserved = all {
    liveRunning + shadowRunning + simulatedRunning + researchRunning <= MAX_TOTAL_SLOTS,
    researchRunning + simulatedRunning + shadowRunning <= MAX_TOTAL_SLOTS - RESERVED_LIVE_SLOTS,
    liveRunning <= RESERVED_LIVE_SLOTS,
    researchRunning >= 0,
    simulatedRunning >= 0,
    shadowRunning >= 0,
    liveRunning >= 0,
  }

  val safety = all {
    nonInterference,
    promotionRequiresMatchingAuthorization,
    liveCapacityPreserved,
  }
}
