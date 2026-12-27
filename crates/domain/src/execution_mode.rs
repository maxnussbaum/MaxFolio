//! Canonical 10-mode execution isolation policy, port guards, transition gates,
//! and non-HFT intraday schedule validation (M04d: Q603, Q624, Q625, Q653).

use std::fmt;

use serde::{Deserialize, Serialize};

use crate::capability::ExecutionMode;

/// Minimum allowed intraday cadence in seconds to prevent latency-sensitive HFT (Q603).
pub const MIN_INTRADAY_INTERVAL_SECONDS: u32 = 60;

/// Temporal task queue names aligned to the 4 DB environments.
pub const QUEUE_LIVE: &str = "maxfolio-live-v1";
pub const QUEUE_SHADOW: &str = "maxfolio-shadow-v1";
pub const QUEUE_SIMULATED: &str = "maxfolio-simulated-v1";
pub const QUEUE_RESEARCH: &str = "maxfolio-research-v1";

/// Database/runtime isolation tier aligned with PostgreSQL `environment` CHECK constraints.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EnvironmentTier {
    Research,
    Simulated,
    Shadow,
    Live,
}

/// Capability-scoped execution port granted to a mode.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExecutionPortKind {
    None,
    SimulatedBroker,
    PaperBroker,
    RecommendationOnly,
    ApprovalLive,
    AutomatedLive,
}

/// Canonical isolation policy for one of the 10 execution modes.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ModePolicy {
    pub mode: ExecutionMode,
    pub environment: Option<EnvironmentTier>,
    pub task_queue: Option<&'static str>,
    pub priority: u8,
    pub execution_port: ExecutionPortKind,
    pub allows_live_credentials: bool,
    pub allows_live_reservations: bool,
    pub allows_live_state_mutation: bool,
    pub requires_immutable_partition_ref: bool,
    pub allows_intraday_schedule: bool,
    pub allows_experiment_cache: bool,
}

/// Configurable intraday schedule policy (Q603).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct IntradaySchedulePolicy {
    pub enabled: bool,
    pub min_interval_seconds: u32,
    pub max_runs_per_day: u32,
}

/// Request to transition a strategy instance from one execution mode to another.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ModeTransitionRequest {
    pub from_mode: ExecutionMode,
    pub to_mode: ExecutionMode,
    pub authorization_ref: Option<String>,
    pub evidence_hash: Option<String>,
    pub approved_target_mode: Option<ExecutionMode>,
}

/// Fail-closed errors returned by execution-mode isolation guards.
#[derive(Clone, Debug, PartialEq, Eq)]
pub enum ExecutionModeError {
    PortAccessDenied {
        mode: ExecutionMode,
        requested_port: ExecutionPortKind,
        granted_port: ExecutionPortKind,
    },
    PromotionAuthorizationRequired {
        from_mode: ExecutionMode,
        to_mode: ExecutionMode,
    },
    InvalidEvidenceHash {
        value: String,
    },
    ApprovedTargetMismatch {
        requested: ExecutionMode,
        approved: ExecutionMode,
    },
    IntradayNotPermitted {
        mode: ExecutionMode,
    },
    HftIntervalRejected {
        min_interval_seconds: u32,
        floor_seconds: u32,
    },
    InvalidMaxRunsPerDay {
        max_runs_per_day: u32,
    },
}

impl fmt::Display for ExecutionModeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::PortAccessDenied {
                mode,
                requested_port,
                granted_port,
            } => write!(
                f,
                "mode {mode:?} denied access to port {requested_port:?} (granted: {granted_port:?})"
            ),
            Self::PromotionAuthorizationRequired { from_mode, to_mode } => write!(
                f,
                "promoting {from_mode:?} -> {to_mode:?} requires explicit authorization_ref, \
                 evidence_hash, and approved_target_mode"
            ),
            Self::InvalidEvidenceHash { value } => write!(
                f,
                "evidence_hash must be a 64-character lowercase hex SHA-256 digest (got {value:?})"
            ),
            Self::ApprovedTargetMismatch {
                requested,
                approved,
            } => write!(
                f,
                "approved_target_mode {approved:?} does not match requested target {requested:?}"
            ),
            Self::IntradayNotPermitted { mode } => {
                write!(f, "intraday scheduling is not permitted in mode {mode:?}")
            }
            Self::HftIntervalRejected {
                min_interval_seconds,
                floor_seconds,
            } => write!(
                f,
                "intraday min_interval_seconds={min_interval_seconds} is below non-HFT floor \
                 of {floor_seconds}s"
            ),
            Self::InvalidMaxRunsPerDay { max_runs_per_day } => write!(
                f,
                "intraday max_runs_per_day must be >= 1 when enabled (got {max_runs_per_day})"
            ),
        }
    }
}

impl std::error::Error for ExecutionModeError {}

const ALL_MODES: [ExecutionMode; 10] = [
    ExecutionMode::Disabled,
    ExecutionMode::Backtest,
    ExecutionMode::Replay,
    ExecutionMode::Research,
    ExecutionMode::LocalSimulation,
    ExecutionMode::BrokerPaper,
    ExecutionMode::LiveShadow,
    ExecutionMode::RecommendationOnly,
    ExecutionMode::ApprovalLive,
    ExecutionMode::AutomatedLive,
];

/// Returns the canonical isolation policy for a single execution mode.
pub fn policy_for_mode(mode: ExecutionMode) -> ModePolicy {
    match mode {
        ExecutionMode::Disabled => ModePolicy {
            mode,
            environment: None,
            task_queue: None,
            priority: 0,
            execution_port: ExecutionPortKind::None,
            allows_live_credentials: false,
            allows_live_reservations: false,
            allows_live_state_mutation: false,
            requires_immutable_partition_ref: false,
            allows_intraday_schedule: false,
            allows_experiment_cache: false,
        },
        ExecutionMode::Backtest | ExecutionMode::Replay => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Research),
            task_queue: Some(QUEUE_RESEARCH),
            priority: 1,
            execution_port: ExecutionPortKind::None,
            allows_live_credentials: false,
            allows_live_reservations: false,
            allows_live_state_mutation: false,
            requires_immutable_partition_ref: true,
            allows_intraday_schedule: false,
            allows_experiment_cache: true,
        },
        ExecutionMode::Research => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Research),
            task_queue: Some(QUEUE_RESEARCH),
            priority: 1,
            execution_port: ExecutionPortKind::None,
            allows_live_credentials: false,
            allows_live_reservations: false,
            allows_live_state_mutation: false,
            requires_immutable_partition_ref: true,
            allows_intraday_schedule: false,
            allows_experiment_cache: true,
        },
        ExecutionMode::LocalSimulation => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Simulated),
            task_queue: Some(QUEUE_SIMULATED),
            priority: 2,
            execution_port: ExecutionPortKind::SimulatedBroker,
            allows_live_credentials: false,
            allows_live_reservations: false,
            allows_live_state_mutation: false,
            requires_immutable_partition_ref: true,
            allows_intraday_schedule: true,
            allows_experiment_cache: true,
        },
        ExecutionMode::BrokerPaper => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Simulated),
            task_queue: Some(QUEUE_SIMULATED),
            priority: 2,
            execution_port: ExecutionPortKind::PaperBroker,
            allows_live_credentials: false,
            allows_live_reservations: false,
            allows_live_state_mutation: false,
            requires_immutable_partition_ref: false,
            allows_intraday_schedule: true,
            allows_experiment_cache: true,
        },
        ExecutionMode::LiveShadow => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Shadow),
            task_queue: Some(QUEUE_SHADOW),
            priority: 3,
            execution_port: ExecutionPortKind::None,
            allows_live_credentials: false,
            allows_live_reservations: false,
            allows_live_state_mutation: false,
            requires_immutable_partition_ref: false,
            allows_intraday_schedule: true,
            allows_experiment_cache: false,
        },
        ExecutionMode::RecommendationOnly => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Live),
            task_queue: Some(QUEUE_LIVE),
            priority: 4,
            execution_port: ExecutionPortKind::RecommendationOnly,
            allows_live_credentials: false,
            allows_live_reservations: false,
            allows_live_state_mutation: false,
            requires_immutable_partition_ref: false,
            allows_intraday_schedule: true,
            allows_experiment_cache: false,
        },
        ExecutionMode::ApprovalLive => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Live),
            task_queue: Some(QUEUE_LIVE),
            priority: 4,
            execution_port: ExecutionPortKind::ApprovalLive,
            allows_live_credentials: true,
            allows_live_reservations: true,
            allows_live_state_mutation: true,
            requires_immutable_partition_ref: false,
            allows_intraday_schedule: true,
            allows_experiment_cache: false,
        },
        ExecutionMode::AutomatedLive => ModePolicy {
            mode,
            environment: Some(EnvironmentTier::Live),
            task_queue: Some(QUEUE_LIVE),
            priority: 4,
            execution_port: ExecutionPortKind::AutomatedLive,
            allows_live_credentials: true,
            allows_live_reservations: true,
            allows_live_state_mutation: true,
            requires_immutable_partition_ref: false,
            allows_intraday_schedule: true,
            allows_experiment_cache: false,
        },
    }
}

/// Returns canonical policies for all 10 execution modes in deterministic order.
pub fn list_mode_policies() -> Vec<ModePolicy> {
    ALL_MODES.iter().copied().map(policy_for_mode).collect()
}

/// Verifies fail-closed that `mode` is allowed to acquire `requested_port`.
pub fn assert_port_access(
    mode: ExecutionMode,
    requested_port: ExecutionPortKind,
) -> Result<(), ExecutionModeError> {
    let granted = policy_for_mode(mode).execution_port;
    if requested_port == ExecutionPortKind::None || requested_port == granted {
        Ok(())
    } else {
        Err(ExecutionModeError::PortAccessDenied {
            mode,
            requested_port,
            granted_port: granted,
        })
    }
}

fn is_sha256_hex(s: &str) -> bool {
    s.len() == 64
        && s.bytes()
            .all(|b| b.is_ascii_digit() || (b'a'..=b'f').contains(&b))
}

fn requires_live_promotion_auth(from: ExecutionMode, to: ExecutionMode) -> bool {
    let target_is_live_exec = matches!(
        to,
        ExecutionMode::ApprovalLive | ExecutionMode::AutomatedLive
    );
    let source_is_lower = from.is_non_live()
        || from == ExecutionMode::RecommendationOnly
        || (from == ExecutionMode::ApprovalLive && to == ExecutionMode::AutomatedLive);
    target_is_live_exec && source_is_lower && from != to
}

/// Validates a strategy execution mode transition.
///
/// Emergency disable and downgrades always succeed without fresh promotion evidence.
/// Any promotion into `approval_live` or `automated_live` fails closed without explicit
/// `authorization_ref`, valid 64-char lowercase hex `evidence_hash`, and matching
/// `approved_target_mode`.
pub fn validate_mode_transition(req: &ModeTransitionRequest) -> Result<(), ExecutionModeError> {
    if req.to_mode == ExecutionMode::Disabled || req.from_mode == req.to_mode {
        return Ok(());
    }

    if requires_live_promotion_auth(req.from_mode, req.to_mode) {
        let auth_ref = req
            .authorization_ref
            .as_deref()
            .map(str::trim)
            .filter(|s| !s.is_empty());
        let evidence = req
            .evidence_hash
            .as_deref()
            .map(str::trim)
            .filter(|s| !s.is_empty());
        let (Some(_auth), Some(hash), Some(approved_target)) =
            (auth_ref, evidence, req.approved_target_mode)
        else {
            return Err(ExecutionModeError::PromotionAuthorizationRequired {
                from_mode: req.from_mode,
                to_mode: req.to_mode,
            });
        };

        if !is_sha256_hex(hash) {
            return Err(ExecutionModeError::InvalidEvidenceHash {
                value: hash.to_string(),
            });
        }

        if approved_target != req.to_mode {
            return Err(ExecutionModeError::ApprovedTargetMismatch {
                requested: req.to_mode,
                approved: approved_target,
            });
        }
    }

    Ok(())
}

/// Validates an intraday schedule policy against mode eligibility and the non-HFT floor (Q603).
pub fn validate_intraday_schedule(
    policy: &IntradaySchedulePolicy,
    mode: ExecutionMode,
) -> Result<(), ExecutionModeError> {
    if !policy.enabled {
        return Ok(());
    }
    if !policy_for_mode(mode).allows_intraday_schedule {
        return Err(ExecutionModeError::IntradayNotPermitted { mode });
    }
    if policy.min_interval_seconds < MIN_INTRADAY_INTERVAL_SECONDS {
        return Err(ExecutionModeError::HftIntervalRejected {
            min_interval_seconds: policy.min_interval_seconds,
            floor_seconds: MIN_INTRADAY_INTERVAL_SECONDS,
        });
    }
    if policy.max_runs_per_day == 0 {
        return Err(ExecutionModeError::InvalidMaxRunsPerDay {
            max_runs_per_day: policy.max_runs_per_day,
        });
    }
    Ok(())
}
