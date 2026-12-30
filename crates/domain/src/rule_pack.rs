//! Declarative, versioned, schema-validated, data-only rule packs (ADR 016, Q659-Q662).
//!
//! Strictly in-memory (`&str` parsing only; zero filesystem or network I/O).

use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use serde::{Deserialize, Serialize};

use crate::capability::{EnvironmentCapabilities, EtfWrapperTrait, InstrumentClass};
use crate::clock::Timestamp;
use crate::identity::{ContentHash, RulePackId, sha256_hex};

fn default_true() -> bool {
    true
}

/// Supported declarative rule-pack serialization formats.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RulePackFormat {
    Toml,
    Json,
}

/// Supported ADR 016 rule-pack kinds.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RulePackKind {
    TaxJurisdiction,
    CompliancePolicy,
    StrategyTemplate,
    ProviderCapabilities,
    StressScenario,
    PlanningPreset,
}

/// Strictly data-only payload variants corresponding to [`RulePackKind`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum RulePackPayload {
    TaxJurisdiction {
        jurisdiction: String,
        short_term_rate_bps: u32,
        long_term_rate_bps: u32,
        wash_sale_window_days: u16,
    },
    CompliancePolicy {
        policy_name: String,
        blocked_symbols: Vec<String>,
        preclearance_required: bool,
        #[serde(default)]
        blocked_instrument_classes: BTreeSet<InstrumentClass>,
        #[serde(default)]
        restricted_wrapper_traits: BTreeSet<EtfWrapperTrait>,
        #[serde(default)]
        attestation_max_age_s: Option<i64>,
        #[serde(default = "default_true")]
        require_verified_etf_wrappers: bool,
    },
    StrategyTemplate {
        template_name: String,
        description: String,
        default_drift_threshold_bps: u32,
    },
    ProviderCapabilities {
        provider_name: String,
        capabilities: EnvironmentCapabilities,
    },
    StressScenario {
        scenario_name: String,
        equity_shock_bps: i32,
        bond_shock_bps: i32,
        cash_shock_bps: i32,
    },
    PlanningPreset {
        preset_name: String,
        target_horizon_years: u16,
        min_cash_reserve_bps: u32,
    },
}

impl RulePackPayload {
    /// Returns the matching [`RulePackKind`] for this payload variant.
    pub fn kind(&self) -> RulePackKind {
        match self {
            Self::TaxJurisdiction { .. } => RulePackKind::TaxJurisdiction,
            Self::CompliancePolicy { .. } => RulePackKind::CompliancePolicy,
            Self::StrategyTemplate { .. } => RulePackKind::StrategyTemplate,
            Self::ProviderCapabilities { .. } => RulePackKind::ProviderCapabilities,
            Self::StressScenario { .. } => RulePackKind::StressScenario,
            Self::PlanningPreset { .. } => RulePackKind::PlanningPreset,
        }
    }
}

/// Raw schema-validated rule-pack envelope (rejects unknown fields fail-closed).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RulePackEnvelope {
    pub schema_version: String,
    pub pack_id: RulePackId,
    pub kind: RulePackKind,
    pub effective_from: Timestamp,
    #[serde(default)]
    pub effective_until: Option<Timestamp>,
    pub provenance_source: String,
    #[serde(default)]
    pub provenance_citation: Option<String>,
    #[serde(default)]
    pub declared_content_hash: Option<ContentHash>,
    pub is_synthetic_template: bool,
    pub payload: RulePackPayload,
}

/// Validated rule pack carrying its pinned canonical SHA-256 content hash.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ValidatedRulePack {
    pub envelope: RulePackEnvelope,
    pub content_hash: ContentHash,
}

/// Fail-closed validation errors for ADR 016 rule packs.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum RulePackError {
    ParseError(String),
    EmptyField {
        field: &'static str,
    },
    KindMismatch {
        envelope_kind: RulePackKind,
        payload_kind: RulePackKind,
    },
    InvalidEffectiveRange {
        effective_from: Timestamp,
        effective_until: Timestamp,
    },
    ContentHashMismatch {
        declared: ContentHash,
        computed: ContentHash,
    },
    OverlappingEffectiveRange {
        pack_id: RulePackId,
        kind: RulePackKind,
    },
    Serialization(String),
}

impl fmt::Display for RulePackError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::ParseError(msg) => write!(f, "rule pack parse error: {msg}"),
            Self::EmptyField { field } => write!(f, "rule pack field {field} must not be empty"),
            Self::KindMismatch {
                envelope_kind,
                payload_kind,
            } => write!(
                f,
                "rule pack kind mismatch: envelope is {envelope_kind:?}, payload is {payload_kind:?}"
            ),
            Self::InvalidEffectiveRange {
                effective_from,
                effective_until,
            } => write!(
                f,
                "rule pack effective_until {effective_until} must be strictly after effective_from {effective_from}"
            ),
            Self::ContentHashMismatch { declared, computed } => write!(
                f,
                "rule pack content hash mismatch: declared {declared}, computed {computed}"
            ),
            Self::OverlappingEffectiveRange { pack_id, kind } => write!(
                f,
                "overlapping effective date ranges for rule pack {pack_id} ({kind:?})"
            ),
            Self::Serialization(msg) => write!(f, "rule pack serialization error: {msg}"),
        }
    }
}

impl std::error::Error for RulePackError {}

/// Parses and validates a declarative TOML or JSON rule pack from in-memory text.
pub fn parse_rule_pack(
    raw: &str,
    format: RulePackFormat,
) -> Result<ValidatedRulePack, RulePackError> {
    let envelope: RulePackEnvelope = match format {
        RulePackFormat::Toml => {
            toml::from_str(raw).map_err(|e| RulePackError::ParseError(e.to_string()))?
        }
        RulePackFormat::Json => {
            serde_json::from_str(raw).map_err(|e| RulePackError::ParseError(e.to_string()))?
        }
    };
    validate_rule_pack_envelope(envelope)
}

/// Validates a deserialized [`RulePackEnvelope`] and computes its canonical SHA-256 hash.
pub fn validate_rule_pack_envelope(
    envelope: RulePackEnvelope,
) -> Result<ValidatedRulePack, RulePackError> {
    if envelope.schema_version.trim().is_empty() {
        return Err(RulePackError::EmptyField {
            field: "schema_version",
        });
    }
    if envelope.provenance_source.trim().is_empty() {
        return Err(RulePackError::EmptyField {
            field: "provenance_source",
        });
    }
    if envelope.payload.kind() != envelope.kind {
        return Err(RulePackError::KindMismatch {
            envelope_kind: envelope.kind,
            payload_kind: envelope.payload.kind(),
        });
    }
    if let Some(until) = envelope.effective_until
        && until <= envelope.effective_from
    {
        return Err(RulePackError::InvalidEffectiveRange {
            effective_from: envelope.effective_from,
            effective_until: until,
        });
    }
    let mut hashable = envelope.clone();
    hashable.declared_content_hash = None;
    let canonical_envelope = serde_json::to_string(&hashable)
        .map_err(|e| RulePackError::Serialization(e.to_string()))?;
    let computed = sha256_hex(canonical_envelope.as_bytes());
    if let Some(ref declared) = envelope.declared_content_hash
        && declared != &computed
    {
        return Err(RulePackError::ContentHashMismatch {
            declared: declared.clone(),
            computed,
        });
    }
    Ok(ValidatedRulePack {
        envelope,
        content_hash: computed,
    })
}

/// Fails closed if any two packs sharing `(pack_id, kind)` have overlapping `[effective_from, effective_until)` intervals.
pub fn validate_non_overlapping_packs(packs: &[ValidatedRulePack]) -> Result<(), RulePackError> {
    type EffectiveInterval = (Timestamp, Option<Timestamp>);
    let mut grouped: BTreeMap<(&RulePackId, RulePackKind), Vec<EffectiveInterval>> =
        BTreeMap::new();
    for pack in packs {
        grouped
            .entry((&pack.envelope.pack_id, pack.envelope.kind))
            .or_default()
            .push((pack.envelope.effective_from, pack.envelope.effective_until));
    }
    for ((pack_id, kind), mut intervals) in grouped {
        intervals.sort_by_key(|(start, _)| *start);
        for window in intervals.windows(2) {
            let (start_a, end_a) = window[0];
            let (start_b, _end_b) = window[1];
            match end_a {
                None => {
                    return Err(RulePackError::OverlappingEffectiveRange {
                        pack_id: pack_id.clone(),
                        kind,
                    });
                }
                Some(end) if end > start_b || start_a == start_b => {
                    return Err(RulePackError::OverlappingEffectiveRange {
                        pack_id: pack_id.clone(),
                        kind,
                    });
                }
                Some(_) => {}
            }
        }
    }
    Ok(())
}
