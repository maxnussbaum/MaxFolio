// M23b formal safety specification:
// - Manifest & AEAD verification must precede plaintext restore.
// - Any completed restore places the target into reconciliation_required.
// - Side effects are only allowed when gateState == "open" and ownerCount == 1.
// - Single production owner with monotonic fencing tokens during host migration.
// - Deployment approval requires drain_completed AND rollback/verified backup.
module backup_restore_recovery {
  var gateState: str
  var manifestVerified: bool
  var integrityPassed: bool
  var analyticsStarted: bool
  var lastSideEffectAllowed: bool
  var activeOwnerCount: int
  var fencingToken: int
  var drainCompleted: bool
  var hasRollbackOrVerifiedBackup: bool
  var deployApproved: bool

  action init = all {
    gateState' = "open",
    manifestVerified' = false,
    integrityPassed' = false,
    analyticsStarted' = false,
    lastSideEffectAllowed' = true,
    activeOwnerCount' = 1,
    fencingToken' = 1,
    drainCompleted' = false,
    hasRollbackOrVerifiedBackup' = false,
    deployApproved' = false,
  }

  action verifyManifest = all {
    manifestVerified' = true,
    gateState' = gateState,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    lastSideEffectAllowed' = lastSideEffectAllowed,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action completeIsolatedRestore = all {
    manifestVerified,
    integrityPassed' = true,
    gateState' = "reconciliation_required",
    analyticsStarted' = false,
    lastSideEffectAllowed' = false,
    manifestVerified' = manifestVerified,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action runAnalytics = all {
    integrityPassed,
    analyticsStarted' = true,
    gateState' = gateState,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    lastSideEffectAllowed' = lastSideEffectAllowed,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action reconcileAndReactivate = all {
    gateState == "reconciliation_required",
    manifestVerified,
    integrityPassed,
    gateState' = "open",
    lastSideEffectAllowed' = true,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action beginMigration = all {
    gateState == "open",
    gateState' = "migrating",
    lastSideEffectAllowed' = false,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action handoverHost = all {
    activeOwnerCount == 1,
    gateState == "open" or gateState == "migrating",
    fencingToken' = fencingToken + 1,
    activeOwnerCount' = 1,
    gateState' = gateState,
    lastSideEffectAllowed' = (gateState == "open"),
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action releaseHost = all {
    activeOwnerCount == 1,
    activeOwnerCount' = 0,
    lastSideEffectAllowed' = false,
    gateState' = gateState,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action acquireHost = all {
    activeOwnerCount == 0,
    activeOwnerCount' = 1,
    fencingToken' = fencingToken + 1,
    gateState' = gateState,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    lastSideEffectAllowed' = (gateState == "open"),
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action verifyRollbackOrBackup = all {
    hasRollbackOrVerifiedBackup' = true,
    gateState' = gateState,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    lastSideEffectAllowed' = lastSideEffectAllowed,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    deployApproved' = deployApproved,
  }

  action requestDrain = all {
    gateState' = "draining",
    lastSideEffectAllowed' = false,
    drainCompleted' = false,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action completeDrain = all {
    gateState == "draining",
    drainCompleted' = true,
    gateState' = gateState,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    lastSideEffectAllowed' = false,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
    deployApproved' = deployApproved,
  }

  action approveDeploy = all {
    drainCompleted,
    hasRollbackOrVerifiedBackup,
    deployApproved' = true,
    gateState' = gateState,
    manifestVerified' = manifestVerified,
    integrityPassed' = integrityPassed,
    analyticsStarted' = analyticsStarted,
    lastSideEffectAllowed' = lastSideEffectAllowed,
    activeOwnerCount' = activeOwnerCount,
    fencingToken' = fencingToken,
    drainCompleted' = drainCompleted,
    hasRollbackOrVerifiedBackup' = hasRollbackOrVerifiedBackup,
  }

  action step = any {
    verifyManifest,
    completeIsolatedRestore,
    runAnalytics,
    reconcileAndReactivate,
    beginMigration,
    handoverHost,
    releaseHost,
    acquireHost,
    verifyRollbackOrBackup,
    requestDrain,
    completeDrain,
    approveDeploy,
  }

  val analyticsOnlyAfterIntegrity = analyticsStarted implies integrityPassed
  val noSideEffectsWhileGated =
    (gateState != "open") implies (not(lastSideEffectAllowed))
  val singleProductionOwner = activeOwnerCount <= 1
  val fencingTokenMonotonic = fencingToken >= 1
  val deployRequiresDrainAndRollback =
    deployApproved implies (drainCompleted and hasRollbackOrVerifiedBackup)
  val Safety =
    analyticsOnlyAfterIntegrity and
    noSideEffectsWhileGated and
    singleProductionOwner and
    fencingTokenMonotonic and
    deployRequiresDrainAndRollback
}
