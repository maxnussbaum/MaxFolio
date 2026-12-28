// Formal protocol specification for M23a owner access, session revocation,
// research credential isolation, and lockdown persistence.
//
// Models:
//   - Remote access gated strictly by an issued, unrevoked session.
//   - Revoked sessions remain permanently revoked and can never authenticate.
//   - Research contexts never acquire non-research or execution credentials.
//   - Persistent lockdown latch: survives restarts, blocks all mutating actions,
//     and can only be cleared with valid step-up reauth and explicit confirmation.
//
// Verify with:
//   quint typecheck formal/owner_access_lockdown.qnt
//   quint run formal/owner_access_lockdown.qnt --invariant=Safety --max-steps=20 --max-samples=200

module owner_access_lockdown {
  pure val SESSIONS: Set[str] = Set("s1", "s2")
  pure val CONTEXTS: Set[str] = Set("research", "simulated", "shadow", "live")
  pure val CREDENTIALS: Set[str] = Set(
    "research_read",
    "simulated_exec",
    "shadow_exec",
    "live_exec",
  )

  var issuedSessions: Set[str]
  var revokedSessions: Set[str]
  var lastRemoteAllowed: bool
  var lastRemoteSessionValid: bool
  var contextCreds: str -> Set[str]
  var lockdown: bool
  var lastMutationAllowed: bool
  var lastClearAuthorized: bool

  pure def isSessionValid(sess: str, issued: Set[str], revoked: Set[str]): bool =
    issued.contains(sess) and not(revoked.contains(sess))

  pure def isKnownSession(sess: str): bool = SESSIONS.contains(sess)

  pure def isExecutionCred(cred: str): bool =
    cred != "research_read"

  action init = all {
    issuedSessions' = Set(),
    revokedSessions' = Set(),
    lastRemoteAllowed' = false,
    lastRemoteSessionValid' = false,
    contextCreds' = Map(
      "research" -> Set(),
      "simulated" -> Set(),
      "shadow" -> Set(),
      "live" -> Set(),
    ),
    lockdown' = false,
    lastMutationAllowed' = false,
    lastClearAuthorized' = true,
  }

  action issueSession(sess: str): bool = all {
    SESSIONS.contains(sess),
    not(lockdown),
    not(revokedSessions.contains(sess)),
    issuedSessions' = issuedSessions.union(Set(sess)),
    revokedSessions' = revokedSessions,
    lastRemoteAllowed' = lastRemoteAllowed,
    lastRemoteSessionValid' = lastRemoteSessionValid,
    contextCreds' = contextCreds,
    lockdown' = lockdown,
    lastMutationAllowed' = lastMutationAllowed,
    lastClearAuthorized' = lastClearAuthorized,
  }

  action revokeSession(sess: str): bool = all {
    SESSIONS.contains(sess),
    issuedSessions.contains(sess),
    revokedSessions' = revokedSessions.union(Set(sess)),
    issuedSessions' = issuedSessions,
    lastRemoteAllowed' = lastRemoteAllowed,
    lastRemoteSessionValid' = lastRemoteSessionValid,
    contextCreds' = contextCreds,
    lockdown' = lockdown,
    lastMutationAllowed' = lastMutationAllowed,
    lastClearAuthorized' = lastClearAuthorized,
  }

  action remoteAccess(sess: str): bool = {
    val valid = isSessionValid(sess, issuedSessions, revokedSessions)
    all {
      isKnownSession(sess),
      lastRemoteSessionValid' = valid,
      lastRemoteAllowed' = (valid and not(lockdown)),
      issuedSessions' = issuedSessions,
      revokedSessions' = revokedSessions,
      contextCreds' = contextCreds,
      lockdown' = lockdown,
      lastMutationAllowed' = lastMutationAllowed,
      lastClearAuthorized' = lastClearAuthorized,
    }
  }

  action grantCredential(ctx: str, cred: str): bool = all {
    CONTEXTS.contains(ctx),
    CREDENTIALS.contains(cred),
    not(lockdown),
    // Fail-closed: research contexts may only hold research_read.
    (ctx == "research") implies not(isExecutionCred(cred)),
    contextCreds' = contextCreds.set(ctx, contextCreds.get(ctx).union(Set(cred))),
    issuedSessions' = issuedSessions,
    revokedSessions' = revokedSessions,
    lastRemoteAllowed' = lastRemoteAllowed,
    lastRemoteSessionValid' = lastRemoteSessionValid,
    lockdown' = lockdown,
    lastMutationAllowed' = lastMutationAllowed,
    lastClearAuthorized' = lastClearAuthorized,
  }

  action triggerLockdown = all {
    lockdown' = true,
    lastMutationAllowed' = false,
    lastRemoteAllowed' = false,
    issuedSessions' = issuedSessions,
    revokedSessions' = revokedSessions.union(issuedSessions),
    lastRemoteSessionValid' = lastRemoteSessionValid,
    contextCreds' = contextCreds,
    lastClearAuthorized' = lastClearAuthorized,
  }

  action attemptMutation(sess: str): bool = {
    val valid = isSessionValid(sess, issuedSessions, revokedSessions)
    all {
      SESSIONS.contains(sess),
      lastMutationAllowed' = (valid and not(lockdown)),
      issuedSessions' = issuedSessions,
      revokedSessions' = revokedSessions,
      lastRemoteAllowed' = lastRemoteAllowed,
      lastRemoteSessionValid' = lastRemoteSessionValid,
      contextCreds' = contextCreds,
      lockdown' = lockdown,
      lastClearAuthorized' = lastClearAuthorized,
    }
  }

  // Restart preserves persistent lockdown state and revoked sessions.
  action restart = all {
    lockdown' = lockdown,
    issuedSessions' = issuedSessions,
    revokedSessions' = revokedSessions,
    lastRemoteAllowed' = false,
    lastRemoteSessionValid' = false,
    contextCreds' = contextCreds,
    lastMutationAllowed' = false,
    lastClearAuthorized' = lastClearAuthorized,
  }

  action clearLockdown(stepUpReauth: bool, explicitConfirm: bool): bool = all {
    lockdown == true,
    any {
      all {
        stepUpReauth and explicitConfirm,
        lockdown' = false,
        lastClearAuthorized' = true,
      },
      all {
        not(stepUpReauth and explicitConfirm),
        lockdown' = true,
        lastClearAuthorized' = false,
      },
    },
    issuedSessions' = issuedSessions,
    revokedSessions' = revokedSessions,
    lastRemoteAllowed' = false,
    lastRemoteSessionValid' = lastRemoteSessionValid,
    contextCreds' = contextCreds,
    lastMutationAllowed' = false,
  }

  action step = {
    nondet s = SESSIONS.oneOf()
    nondet c = CONTEXTS.oneOf()
    nondet cred = CREDENTIALS.oneOf()
    any {
      issueSession(s),
      revokeSession(s),
      remoteAccess(s),
      grantCredential(c, cred),
      triggerLockdown,
      attemptMutation(s),
      restart,
      clearLockdown(true, true),
      clearLockdown(false, true),
      clearLockdown(true, false),
    }
  }

  val RemoteUnauthenticatedDenied =
    lastRemoteAllowed implies lastRemoteSessionValid

  val ResearchCredentialIsolation =
    contextCreds.get("research").forall(cred => not(isExecutionCred(cred)))

  val LockdownPersistsUntilAuthorizedClear =
    (lockdown implies (not(lastMutationAllowed) and not(lastRemoteAllowed)))
      and (not(lastClearAuthorized) implies lockdown)

  val RevokedSessionNeverAuthenticates =
    revokedSessions.forall(s => not(isSessionValid(s, issuedSessions, revokedSessions)))

  val Safety =
    RemoteUnauthenticatedDenied
      and ResearchCredentialIsolation
      and LockdownPersistsUntilAuthorizedClear
      and RevokedSessionNeverAuthenticates
}
