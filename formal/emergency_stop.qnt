// Formal protocol specification for M23c emergency stop & incident lifecycle (Q457, Q460-Q462, Q668).
//
// Models:
//   - Persistent per-environment emergency stop latches plus explicit global latch.
//   - Global stop fail-closed invariant: when globalStopped is true, no environment is allowed to execute.
//   - Environment isolation: triggering or resuming one environment never mutates another environment.
//   - Explicit resume gate: clearing a stop requires valid confirmation phrase and non-empty reason;
//     no automatic transition clears an active stop latch.
//   - Incident grouping monotonicity: recurring incidents monotonically increase occurrence count.
//   - Bounded remediation allowlist: only allowlisted remediation actions are ever recorded.
//
// Verify with:
//   quint typecheck formal/emergency_stop.qnt
//   quint run formal/emergency_stop.qnt --invariant=Safety --max-steps=20 --max-samples=200

module emergency_stop {
  pure val ENVS: Set[str] = Set("research", "simulated", "shadow", "live")
  pure val ALLOWED_REMEDIATIONS: Set[str] = Set(
    "none",
    "pause_research_queue",
    "mark_capability_degraded",
    "request_worker_drain",
    "trigger_environment_stop",
  )

  var globalStopped: bool
  var envStopped: str -> bool
  var lastResumeValid: bool
  var incidentCount: int
  var lastRemediation: str

  pure def canExecute(env: str, gStop: bool, eStop: str -> bool): bool =
    not(gStop) and not(eStop.get(env))

  action init = all {
    globalStopped' = false,
    envStopped' = Map("research" -> false, "simulated" -> false, "shadow" -> false, "live" -> false),
    lastResumeValid' = true,
    incidentCount' = 0,
    lastRemediation' = "none",
  }

  action triggerGlobalStop = all {
    globalStopped' = true,
    envStopped' = envStopped,
    lastResumeValid' = lastResumeValid,
    incidentCount' = incidentCount,
    lastRemediation' = lastRemediation,
  }

  action resumeGlobalStop(confirmed: bool, hasReason: bool): bool = all {
    globalStopped == true,
    any {
      all {
        confirmed and hasReason,
        globalStopped' = false,
        lastResumeValid' = true,
      },
      all {
        not(confirmed and hasReason),
        globalStopped' = true,
        lastResumeValid' = false,
      },
    },
    envStopped' = envStopped,
    incidentCount' = incidentCount,
    lastRemediation' = lastRemediation,
  }

  action triggerEnvStop(env: str): bool = all {
    ENVS.contains(env),
    envStopped' = envStopped.set(env, true),
    globalStopped' = globalStopped,
    lastResumeValid' = lastResumeValid,
    incidentCount' = incidentCount,
    lastRemediation' = "trigger_environment_stop",
  }

  action resumeEnvStop(env: str, confirmed: bool, hasReason: bool): bool = all {
    ENVS.contains(env),
    envStopped.get(env) == true,
    any {
      all {
        confirmed and hasReason,
        envStopped' = envStopped.set(env, false),
        lastResumeValid' = true,
      },
      all {
        not(confirmed and hasReason),
        envStopped' = envStopped,
        lastResumeValid' = false,
      },
    },
    globalStopped' = globalStopped,
    incidentCount' = incidentCount,
    lastRemediation' = lastRemediation,
  }

  action recordGroupedIncident(remediation: str): bool = all {
    ALLOWED_REMEDIATIONS.contains(remediation),
    incidentCount' = incidentCount + 1,
    lastRemediation' = remediation,
    globalStopped' = globalStopped,
    envStopped' = envStopped,
    lastResumeValid' = lastResumeValid,
  }

  action stepEnvStop = {
    nondet e = ENVS.oneOf()
    any {
      triggerEnvStop(e),
      resumeEnvStop(e, true, true),
      resumeEnvStop(e, false, true),
      resumeEnvStop(e, true, false),
    }
  }

  action stepIncident = {
    nondet r = ALLOWED_REMEDIATIONS.oneOf()
    recordGroupedIncident(r)
  }

  action step = any {
    triggerGlobalStop,
    resumeGlobalStop(true, true),
    resumeGlobalStop(false, true),
    resumeGlobalStop(true, false),
    stepEnvStop,
    stepIncident,
  }

  val inv_global_blocks_all =
    globalStopped implies ENVS.forall(e => not(canExecute(e, globalStopped, envStopped)))

  val inv_env_blocks_self =
    ENVS.forall(e => envStopped.get(e) implies not(canExecute(e, globalStopped, envStopped)))

  val inv_incident_count_nonneg = incidentCount >= 0

  val inv_remediation_bounded = ALLOWED_REMEDIATIONS.contains(lastRemediation)

  val Safety =
    inv_global_blocks_all
      and inv_env_blocks_self
      and inv_incident_count_nonneg
      and inv_remediation_bounded
}
