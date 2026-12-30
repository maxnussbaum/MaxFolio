//! Minimal declarative, data-only Strategy DSL compiler into a typed deterministic Rust IR/AST
//! (ADR 017, Q663-Q666). Zero I/O, zero embedded scripts, zero eval.

use std::fmt;

use serde::{Deserialize, Serialize};

use crate::capability::{
    CapabilityDeclaration, CapabilityError, EnvironmentCapabilities, ExecutionMode,
    InstrumentClass, validate_capabilities,
};
use crate::identity::{ContentHash, StrategyId, sha256_hex};
use crate::sleeve::{Cadence, TaxAwarenessMode};
use crate::snapshot::Weight;

/// Supported Strategy DSL input formats.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DslFormat {
    Toml,
    Json,
    Yaml,
}

/// Universe selector block in a Strategy DSL document.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum UniverseSelector {
    StaticList {
        symbols: Vec<String>,
        allowed_instrument_classes: Vec<InstrumentClass>,
    },
    ByInstrumentClass {
        allowed_instrument_classes: Vec<InstrumentClass>,
    },
}

/// Closed set of reviewed, deterministic signal operators (Q665).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum SignalOp {
    ConstantWeight {
        symbol: String,
        weight: String,
        scale: u8,
    },
    EqualWeight,
    InverseVolatility {
        lookback_days: u16,
    },
    MomentumLookback {
        lookback_days: u16,
        skip_days: u16,
    },
    ThresholdBand {
        symbol: String,
        lower_bps: u32,
        upper_bps: u32,
    },
}

/// Portfolio construction / weighting block.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum WeightingBlock {
    FixedWeights { min_cash_buffer_bps: u32 },
    EqualWeight { min_cash_buffer_bps: u32 },
    InverseVolatilityCap { max_single_weight_bps: u32 },
    MinCashBuffer { min_cash_buffer_bps: u32 },
}

/// Rebalance trigger declaration.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum RebalanceTrigger {
    Calendar { cadence: Cadence },
    DriftBand { threshold_bps: u32 },
    ManualOnly,
}

/// Tax and cost preferences in a Strategy DSL document.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StrategyPreferences {
    pub tax_awareness_mode: TaxAwarenessMode,
    pub max_turnover_annual_bps: u32,
}

/// Declarative, data-only Strategy DSL source document (rejects unknown fields).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct StrategyDslDocument {
    pub schema_version: String,
    pub strategy_id: StrategyId,
    pub version: String,
    pub universe: UniverseSelector,
    pub capabilities: CapabilityDeclaration,
    pub signals: Vec<SignalOp>,
    pub construction: WeightingBlock,
    pub rebalance_trigger: RebalanceTrigger,
    pub preferences: StrategyPreferences,
    #[serde(default)]
    pub declared_content_hash: Option<ContentHash>,
}

/// Typed, immutable compiled Strategy DSL IR/AST with pinned SHA-256 content hash.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CompiledStrategyIr {
    pub schema_version: String,
    pub strategy_id: StrategyId,
    pub version: String,
    pub universe: UniverseSelector,
    pub capabilities: CapabilityDeclaration,
    pub signals: Vec<SignalOp>,
    pub construction: WeightingBlock,
    pub rebalance_trigger: RebalanceTrigger,
    pub preferences: StrategyPreferences,
    pub content_hash: ContentHash,
}

/// Fail-closed Strategy DSL compilation errors.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum StrategyDslError {
    ParseError(String),
    EmptyField {
        field: &'static str,
    },
    InvalidSignal {
        reason: String,
    },
    InvalidTrigger {
        reason: String,
    },
    ContentHashMismatch {
        declared: ContentHash,
        computed: ContentHash,
    },
    Capability(CapabilityError),
    Serialization(String),
}

impl fmt::Display for StrategyDslError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::ParseError(msg) => write!(f, "strategy DSL parse error: {msg}"),
            Self::EmptyField { field } => write!(f, "strategy DSL field {field} must not be empty"),
            Self::InvalidSignal { reason } => write!(f, "invalid strategy DSL signal: {reason}"),
            Self::InvalidTrigger { reason } => write!(f, "invalid strategy DSL trigger: {reason}"),
            Self::ContentHashMismatch { declared, computed } => write!(
                f,
                "strategy DSL content hash mismatch: declared {declared}, computed {computed}"
            ),
            Self::Capability(err) => write!(f, "strategy DSL capability error: {err}"),
            Self::Serialization(msg) => write!(f, "strategy DSL serialization error: {msg}"),
        }
    }
}

impl std::error::Error for StrategyDslError {}

/// Parses, validates, and compiles a declarative TOML/JSON Strategy DSL document into [`CompiledStrategyIr`].
/// If `granted_caps` is provided, also validates capability compatibility fail-closed.
pub fn compile_strategy_dsl(
    raw: &str,
    format: DslFormat,
    granted_caps: Option<&EnvironmentCapabilities>,
    mode: Option<ExecutionMode>,
) -> Result<CompiledStrategyIr, StrategyDslError> {
    let doc: StrategyDslDocument =
        match format {
            DslFormat::Toml => {
                toml::from_str(raw).map_err(|e| StrategyDslError::ParseError(e.to_string()))?
            }
            DslFormat::Json => serde_json::from_str(raw)
                .map_err(|e| StrategyDslError::ParseError(e.to_string()))?,
            DslFormat::Yaml => serde_yaml_ng::from_str(raw)
                .map_err(|e| StrategyDslError::ParseError(e.to_string()))?,
        };
    compile_strategy_doc(doc, granted_caps, mode)
}

/// Validates an already-deserialized [`StrategyDslDocument`] and produces [`CompiledStrategyIr`].
pub fn compile_strategy_doc(
    doc: StrategyDslDocument,
    granted_caps: Option<&EnvironmentCapabilities>,
    mode: Option<ExecutionMode>,
) -> Result<CompiledStrategyIr, StrategyDslError> {
    if doc.schema_version.trim().is_empty() {
        return Err(StrategyDslError::EmptyField {
            field: "schema_version",
        });
    }
    if doc.version.trim().is_empty() {
        return Err(StrategyDslError::EmptyField { field: "version" });
    }
    match &doc.universe {
        UniverseSelector::StaticList {
            symbols,
            allowed_instrument_classes,
        } => {
            if symbols.is_empty() || symbols.iter().any(|s| s.trim().is_empty()) {
                return Err(StrategyDslError::EmptyField {
                    field: "universe.symbols",
                });
            }
            let mut seen_symbols = std::collections::BTreeSet::new();
            for sym in symbols {
                if !seen_symbols.insert(sym.trim()) {
                    return Err(StrategyDslError::InvalidSignal {
                        reason: format!("duplicate universe symbol: {sym}"),
                    });
                }
            }
            if allowed_instrument_classes.is_empty() {
                return Err(StrategyDslError::EmptyField {
                    field: "universe.allowed_instrument_classes",
                });
            }
        }
        UniverseSelector::ByInstrumentClass {
            allowed_instrument_classes,
        } => {
            if allowed_instrument_classes.is_empty() {
                return Err(StrategyDslError::EmptyField {
                    field: "universe.allowed_instrument_classes",
                });
            }
        }
    }
    match doc.construction {
        WeightingBlock::FixedWeights {
            min_cash_buffer_bps,
        }
        | WeightingBlock::EqualWeight {
            min_cash_buffer_bps,
        }
        | WeightingBlock::MinCashBuffer {
            min_cash_buffer_bps,
        } => {
            if min_cash_buffer_bps > 10_000 {
                return Err(StrategyDslError::InvalidSignal {
                    reason: "min_cash_buffer_bps must be <= 10000".to_string(),
                });
            }
        }
        WeightingBlock::InverseVolatilityCap {
            max_single_weight_bps,
        } => {
            if max_single_weight_bps == 0 || max_single_weight_bps > 10_000 {
                return Err(StrategyDslError::InvalidSignal {
                    reason: "max_single_weight_bps must be in 1..=10000".to_string(),
                });
            }
        }
    }
    if doc.signals.is_empty() {
        return Err(StrategyDslError::EmptyField { field: "signals" });
    }
    for signal in &doc.signals {
        match signal {
            SignalOp::ConstantWeight {
                symbol,
                weight,
                scale,
            } => {
                if symbol.trim().is_empty() {
                    return Err(StrategyDslError::InvalidSignal {
                        reason: "constant_weight symbol must not be empty".to_string(),
                    });
                }
                Weight::parse(weight, *scale).map_err(|e| StrategyDslError::InvalidSignal {
                    reason: e.to_string(),
                })?;
            }
            SignalOp::EqualWeight => {}
            SignalOp::InverseVolatility { lookback_days } => {
                if *lookback_days == 0 {
                    return Err(StrategyDslError::InvalidSignal {
                        reason: "inverse_volatility lookback_days must be > 0".to_string(),
                    });
                }
            }
            SignalOp::MomentumLookback {
                lookback_days,
                skip_days,
            } => {
                if *lookback_days == 0 || *skip_days >= *lookback_days {
                    return Err(StrategyDslError::InvalidSignal {
                        reason: "momentum_lookback requires lookback_days > skip_days".to_string(),
                    });
                }
            }
            SignalOp::ThresholdBand {
                symbol,
                lower_bps,
                upper_bps,
            } => {
                if symbol.trim().is_empty() || lower_bps >= upper_bps || *upper_bps > 10_000 {
                    return Err(StrategyDslError::InvalidSignal {
                        reason: "threshold_band requires non-empty symbol and 0 <= lower_bps < upper_bps <= 10000"
                            .to_string(),
                    });
                }
            }
        }
    }
    if let RebalanceTrigger::DriftBand { threshold_bps } = doc.rebalance_trigger
        && (threshold_bps == 0 || threshold_bps > 10_000)
    {
        return Err(StrategyDslError::InvalidTrigger {
            reason: "drift_band threshold_bps must be in 1..=10000".to_string(),
        });
    }
    match (granted_caps, mode) {
        (Some(granted), Some(exec_mode)) => {
            validate_capabilities(&doc.capabilities, granted, exec_mode)
                .map_err(StrategyDslError::Capability)?;
        }
        (Some(_), None) => {
            return Err(StrategyDslError::EmptyField {
                field: "execution_mode",
            });
        }
        (None, Some(_)) => {
            return Err(StrategyDslError::EmptyField {
                field: "granted_capabilities",
            });
        }
        (None, None) => {}
    }

    let mut hashable = doc.clone();
    hashable.declared_content_hash = None;
    let canonical = serde_json::to_string(&hashable)
        .map_err(|e| StrategyDslError::Serialization(e.to_string()))?;
    let computed = sha256_hex(canonical.as_bytes());
    if let Some(ref declared) = doc.declared_content_hash
        && declared != &computed
    {
        return Err(StrategyDslError::ContentHashMismatch {
            declared: declared.clone(),
            computed,
        });
    }
    Ok(CompiledStrategyIr {
        schema_version: doc.schema_version,
        strategy_id: doc.strategy_id,
        version: doc.version,
        universe: doc.universe,
        capabilities: doc.capabilities,
        signals: doc.signals,
        construction: doc.construction,
        rebalance_trigger: doc.rebalance_trigger,
        preferences: doc.preferences,
        content_hash: computed,
    })
}
