//! Provider-agnostic proposed decision envelopes and explicit reproducible do-nothing decisions
//! (Q602, Q611). Strategies never submit brokerage orders directly.

use std::collections::BTreeMap;
use std::fmt;

use serde::{Deserialize, Serialize};

use crate::capability::ExecutionMode;
use crate::clock::ReplayClocks;
use crate::identity::{
    ContentHash, DecisionId, OwnerId, PortfolioId, RulePackId, SleeveId, SnapshotId, StrategyId,
    StrategyInstanceId, sha256_hex,
};
use crate::snapshot::Weight;

/// Canonical schema version for [`ProposedDecisionEnvelope`].
pub const DECISION_SCHEMA_VERSION: &str = "1.0.0";

/// Explicit auditable reasons for choosing to do nothing (Q602).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DoNothingReason {
    WithinDriftBand,
    InsufficientCash,
    EmergencyShutdown,
    CapabilityBlocked,
    ScheduleInactive,
    ApprovalRequired,
    NoActionableSignal,
    ExplicitHold,
}

/// Target allocation proposal emitted inside a provider-agnostic rebalance decision.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TargetAllocation {
    pub symbol: String,
    pub target_weight: Weight,
}

/// Decision body emitted by a strategy instance into the centralized 17-stage pipeline.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum DecisionKind {
    DoNothing {
        reason_code: DoNothingReason,
        explanation: String,
    },
    ProposedRebalance {
        targets: Vec<TargetAllocation>,
        max_turnover_bps: u32,
    },
}

/// Errors returned when constructing or verifying a [`ProposedDecisionEnvelope`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum DecisionError {
    EmptyField {
        field: &'static str,
    },
    UnsupportedSchemaVersion {
        version: String,
    },
    InvalidTarget {
        reason: String,
    },
    ContentHashMismatch {
        declared: ContentHash,
        computed: ContentHash,
    },
    Serialization(String),
}

impl fmt::Display for DecisionError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyField { field } => write!(f, "decision field {field} must not be empty"),
            Self::UnsupportedSchemaVersion { version } => {
                write!(
                    f,
                    "unsupported decision schema_version {version:?}: expected {DECISION_SCHEMA_VERSION:?}"
                )
            }
            Self::InvalidTarget { reason } => write!(f, "invalid decision target: {reason}"),
            Self::ContentHashMismatch { declared, computed } => write!(
                f,
                "decision content hash mismatch: declared {declared}, computed {computed}"
            ),
            Self::Serialization(msg) => write!(f, "decision serialization error: {msg}"),
        }
    }
}

impl std::error::Error for DecisionError {}

/// Immutable, hash-pinned, provider-agnostic decision envelope emitted by a strategy instance.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ProposedDecisionEnvelope {
    pub decision_id: DecisionId,
    pub schema_version: String,
    pub execution_mode: ExecutionMode,
    pub owner_id: OwnerId,
    pub portfolio_id: PortfolioId,
    pub sleeve_id: SleeveId,
    pub instance_id: StrategyInstanceId,
    pub strategy_id: StrategyId,
    pub model_version: String,
    pub input_snapshot_id: SnapshotId,
    pub input_snapshot_hash: ContentHash,
    pub strategy_dsl_hash: ContentHash,
    pub rule_pack_hashes: BTreeMap<RulePackId, ContentHash>,
    pub clocks: ReplayClocks,
    pub decision: DecisionKind,
    pub content_hash: ContentHash,
}

#[derive(Serialize)]
struct HashableDecisionBody<'a> {
    decision_id: &'a DecisionId,
    schema_version: &'a str,
    execution_mode: ExecutionMode,
    owner_id: &'a OwnerId,
    portfolio_id: &'a PortfolioId,
    sleeve_id: &'a SleeveId,
    instance_id: &'a StrategyInstanceId,
    strategy_id: &'a StrategyId,
    model_version: &'a str,
    input_snapshot_id: &'a SnapshotId,
    input_snapshot_hash: &'a ContentHash,
    strategy_dsl_hash: &'a ContentHash,
    rule_pack_hashes: &'a BTreeMap<RulePackId, ContentHash>,
    clocks: ReplayClocks,
    decision: &'a DecisionKind,
}

impl ProposedDecisionEnvelope {
    /// Constructs a validated decision envelope and computes its canonical SHA-256 hash.
    #[allow(clippy::too_many_arguments)]
    pub fn new(
        decision_id: DecisionId,
        execution_mode: ExecutionMode,
        owner_id: OwnerId,
        portfolio_id: PortfolioId,
        sleeve_id: SleeveId,
        instance_id: StrategyInstanceId,
        strategy_id: StrategyId,
        model_version: &str,
        input_snapshot_id: SnapshotId,
        input_snapshot_hash: ContentHash,
        strategy_dsl_hash: ContentHash,
        rule_pack_hashes: BTreeMap<RulePackId, ContentHash>,
        clocks: ReplayClocks,
        decision: DecisionKind,
    ) -> Result<Self, DecisionError> {
        if model_version.trim().is_empty() {
            return Err(DecisionError::EmptyField {
                field: "model_version",
            });
        }
        Self::validate_decision(&decision)?;
        let model_version = model_version.trim().to_owned();
        let schema_version = DECISION_SCHEMA_VERSION.to_owned();
        let content_hash = Self::compute_hash(
            &decision_id,
            &schema_version,
            execution_mode,
            &owner_id,
            &portfolio_id,
            &sleeve_id,
            &instance_id,
            &strategy_id,
            &model_version,
            &input_snapshot_id,
            &input_snapshot_hash,
            &strategy_dsl_hash,
            &rule_pack_hashes,
            clocks,
            &decision,
        )?;
        Ok(Self {
            decision_id,
            schema_version,
            execution_mode,
            owner_id,
            portfolio_id,
            sleeve_id,
            instance_id,
            strategy_id,
            model_version,
            input_snapshot_id,
            input_snapshot_hash,
            strategy_dsl_hash,
            rule_pack_hashes,
            clocks,
            decision,
            content_hash,
        })
    }

    /// Convenience constructor for an explicit, auditable, reproducible do-nothing decision (Q602).
    #[allow(clippy::too_many_arguments)]
    pub fn do_nothing(
        decision_id: DecisionId,
        execution_mode: ExecutionMode,
        owner_id: OwnerId,
        portfolio_id: PortfolioId,
        sleeve_id: SleeveId,
        instance_id: StrategyInstanceId,
        strategy_id: StrategyId,
        model_version: &str,
        input_snapshot_id: SnapshotId,
        input_snapshot_hash: ContentHash,
        strategy_dsl_hash: ContentHash,
        rule_pack_hashes: BTreeMap<RulePackId, ContentHash>,
        clocks: ReplayClocks,
        reason_code: DoNothingReason,
        explanation: &str,
    ) -> Result<Self, DecisionError> {
        let trimmed = explanation.trim();
        if trimmed.is_empty() {
            return Err(DecisionError::EmptyField {
                field: "decision.explanation",
            });
        }
        Self::new(
            decision_id,
            execution_mode,
            owner_id,
            portfolio_id,
            sleeve_id,
            instance_id,
            strategy_id,
            model_version,
            input_snapshot_id,
            input_snapshot_hash,
            strategy_dsl_hash,
            rule_pack_hashes,
            clocks,
            DecisionKind::DoNothing {
                reason_code,
                explanation: trimmed.to_owned(),
            },
        )
    }

    fn validate_decision(decision: &DecisionKind) -> Result<(), DecisionError> {
        match decision {
            DecisionKind::DoNothing { explanation, .. } => {
                if explanation.trim().is_empty() {
                    return Err(DecisionError::EmptyField {
                        field: "decision.explanation",
                    });
                }
            }
            DecisionKind::ProposedRebalance {
                targets,
                max_turnover_bps,
            } => {
                if targets.is_empty() {
                    return Err(DecisionError::InvalidTarget {
                        reason: "proposed rebalance must contain at least one target".to_string(),
                    });
                }
                if *max_turnover_bps > 20_000 {
                    return Err(DecisionError::InvalidTarget {
                        reason: "max_turnover_bps must be <= 20000".to_string(),
                    });
                }
                let mut seen_symbols = std::collections::BTreeSet::new();
                for target in targets {
                    let trimmed = target.symbol.trim();
                    if trimmed.is_empty() {
                        return Err(DecisionError::InvalidTarget {
                            reason: "target symbol must not be empty".to_string(),
                        });
                    }
                    if !seen_symbols.insert(trimmed) {
                        return Err(DecisionError::InvalidTarget {
                            reason: format!("duplicate target symbol: {trimmed}"),
                        });
                    }
                }
            }
        }
        Ok(())
    }

    #[allow(clippy::too_many_arguments)]
    fn compute_hash(
        decision_id: &DecisionId,
        schema_version: &str,
        execution_mode: ExecutionMode,
        owner_id: &OwnerId,
        portfolio_id: &PortfolioId,
        sleeve_id: &SleeveId,
        instance_id: &StrategyInstanceId,
        strategy_id: &StrategyId,
        model_version: &str,
        input_snapshot_id: &SnapshotId,
        input_snapshot_hash: &ContentHash,
        strategy_dsl_hash: &ContentHash,
        rule_pack_hashes: &BTreeMap<RulePackId, ContentHash>,
        clocks: ReplayClocks,
        decision: &DecisionKind,
    ) -> Result<ContentHash, DecisionError> {
        let body = HashableDecisionBody {
            decision_id,
            schema_version,
            execution_mode,
            owner_id,
            portfolio_id,
            sleeve_id,
            instance_id,
            strategy_id,
            model_version,
            input_snapshot_id,
            input_snapshot_hash,
            strategy_dsl_hash,
            rule_pack_hashes,
            clocks,
            decision,
        };
        let bytes =
            serde_json::to_vec(&body).map_err(|e| DecisionError::Serialization(e.to_string()))?;
        Ok(sha256_hex(&bytes))
    }

    /// Returns the pinned SHA-256 content hash.
    pub fn content_hash(&self) -> &ContentHash {
        &self.content_hash
    }

    /// Recomputes the canonical hash and fails closed if the envelope was mutated.
    pub fn verify_hash(&self) -> Result<(), DecisionError> {
        if self.schema_version != DECISION_SCHEMA_VERSION {
            return Err(DecisionError::UnsupportedSchemaVersion {
                version: self.schema_version.clone(),
            });
        }
        if self.model_version.trim().is_empty() {
            return Err(DecisionError::EmptyField {
                field: "model_version",
            });
        }
        Self::validate_decision(&self.decision)?;
        let computed = Self::compute_hash(
            &self.decision_id,
            &self.schema_version,
            self.execution_mode,
            &self.owner_id,
            &self.portfolio_id,
            &self.sleeve_id,
            &self.instance_id,
            &self.strategy_id,
            &self.model_version,
            &self.input_snapshot_id,
            &self.input_snapshot_hash,
            &self.strategy_dsl_hash,
            &self.rule_pack_hashes,
            self.clocks,
            &self.decision,
        )?;
        if computed != self.content_hash {
            return Err(DecisionError::ContentHashMismatch {
                declared: self.content_hash.clone(),
                computed,
            });
        }
        Ok(())
    }

    /// Serializes the envelope into deterministic canonical JSON.
    pub fn canonical_json(&self) -> Result<String, DecisionError> {
        serde_json::to_string(self).map_err(|e| DecisionError::Serialization(e.to_string()))
    }
}
