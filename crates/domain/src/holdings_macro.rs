//! Dated holdings look-through with cycle detection and bitemporal macro vintages (`M07c`).
//!
//! Covers `Q218`, `Q219`, `Q226`, `Q227`, `Q228`, and `Q240`.
//! All weights and macro values use exact [`Decimal`] arithmetic (zero floating-point).

use crate::identity::sha256_hex;
use chrono::{DateTime, NaiveDate, Utc};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;
use std::str::FromStr;

/// Default maximum recursion depth when resolving nested fund holdings.
pub const DEFAULT_MAX_LOOKTHROUGH_DEPTH: usize = 16;

/// Errors returned by holdings look-through and macro vintage resolution.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum HoldingsMacroError {
    /// Required identifier or metadata field is empty.
    EmptyField(&'static str),
    /// Date string is not valid `YYYY-MM-DD`.
    InvalidDate { field: &'static str, value: String },
    /// Timestamp string is not valid RFC 3339 UTC.
    InvalidTimestamp { field: &'static str, value: String },
    /// Decimal string is invalid or violates domain bounds.
    InvalidDecimal {
        field: &'static str,
        value: String,
        reason: &'static str,
    },
    /// Duplicate child instrument inside a single holdings snapshot.
    DuplicateHolding {
        parent_instrument_id: String,
        child_instrument_id: String,
    },
    /// Disclosed holdings sum exceeds `1.0`.
    OverweightSnapshot {
        parent_instrument_id: String,
        disclosed_total: String,
    },
    /// A true cycle was detected while traversing nested fund holdings.
    CycleDetected { path: Vec<String> },
    /// Recursion depth exceeded the configured safety limit.
    MaxDepthExceeded { max_depth: usize, path: Vec<String> },
    /// Macro series metadata violates its `series_kind` constraints.
    InvalidMacroSeries { series_id: String, reason: String },
    /// Vintage mode string is unrecognized.
    InvalidVintageMode(String),
    /// Macro observation has an invalid revision number.
    InvalidRevisionNumber { observation_id: String, value: u32 },
}

impl fmt::Display for HoldingsMacroError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyField(field) => write!(f, "field `{field}` must not be empty"),
            Self::InvalidDate { field, value } => {
                write!(
                    f,
                    "invalid date for `{field}`: {value:?} (expected YYYY-MM-DD)"
                )
            }
            Self::InvalidTimestamp { field, value } => {
                write!(f, "invalid RFC3339 timestamp for `{field}`: {value:?}")
            }
            Self::InvalidDecimal {
                field,
                value,
                reason,
            } => write!(f, "invalid decimal for `{field}` ({value:?}): {reason}"),
            Self::DuplicateHolding {
                parent_instrument_id,
                child_instrument_id,
            } => write!(
                f,
                "duplicate holding `{child_instrument_id}` in snapshot for `{parent_instrument_id}`"
            ),
            Self::OverweightSnapshot {
                parent_instrument_id,
                disclosed_total,
            } => write!(
                f,
                "disclosed holdings weight for `{parent_instrument_id}` exceeds 1.0: {disclosed_total}"
            ),
            Self::CycleDetected { path } => {
                write!(
                    f,
                    "cycle detected in nested holdings: {}",
                    path.join(" -> ")
                )
            }
            Self::MaxDepthExceeded { max_depth, path } => {
                write!(
                    f,
                    "holdings look-through exceeded max depth {max_depth}: {}",
                    path.join(" -> ")
                )
            }
            Self::InvalidMacroSeries { series_id, reason } => {
                write!(f, "invalid macro series `{series_id}`: {reason}")
            }
            Self::InvalidVintageMode(raw) => write!(
                f,
                "invalid vintage mode {raw:?}: expected 'first_release', 'latest_as_of', or 'full_history'"
            ),
            Self::InvalidRevisionNumber {
                observation_id,
                value,
            } => write!(
                f,
                "invalid revision_number {value} for observation `{observation_id}`: must be >= 1"
            ),
        }
    }
}

impl std::error::Error for HoldingsMacroError {}

fn parse_non_empty(field: &'static str, value: &str) -> Result<String, HoldingsMacroError> {
    let trimmed = value.trim();
    if trimmed.is_empty() {
        return Err(HoldingsMacroError::EmptyField(field));
    }
    Ok(trimmed.to_string())
}

fn parse_date(field: &'static str, value: &str) -> Result<NaiveDate, HoldingsMacroError> {
    NaiveDate::parse_from_str(value.trim(), "%Y-%m-%d").map_err(|_| {
        HoldingsMacroError::InvalidDate {
            field,
            value: value.to_string(),
        }
    })
}

fn parse_utc_timestamp(
    field: &'static str,
    value: &str,
) -> Result<DateTime<Utc>, HoldingsMacroError> {
    DateTime::parse_from_rfc3339(value.trim())
        .map(|dt| dt.with_timezone(&Utc))
        .map_err(|_| HoldingsMacroError::InvalidTimestamp {
            field,
            value: value.to_string(),
        })
}

fn parse_decimal(field: &'static str, value: &str) -> Result<Decimal, HoldingsMacroError> {
    Decimal::from_str(value.trim()).map_err(|_| HoldingsMacroError::InvalidDecimal {
        field,
        value: value.to_string(),
        reason: "must be a valid base-10 decimal string",
    })
}

fn format_decimal_clean(value: Decimal) -> String {
    value.normalize().to_string()
}

/// One disclosed holding line within a dated fund holdings snapshot (`Q218`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct HoldingDisclosureEntry {
    pub child_instrument_id: String,
    pub weight_str: String,
    #[serde(default)]
    pub child_is_registered: bool,
    #[serde(default)]
    pub asset_class: Option<String>,
    #[serde(default)]
    pub sector: Option<String>,
    #[serde(default)]
    pub region: Option<String>,
}

/// Dated, bitemporal holdings disclosure snapshot for a parent fund (`Q218`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct HoldingsSnapshotInput {
    #[serde(default)]
    pub snapshot_id: Option<String>,
    pub parent_instrument_id: String,
    pub provider_id: String,
    pub as_of_date: String,
    pub disclosure_source: String,
    pub effective_at: String,
    pub published_at: String,
    pub known_at: String,
    #[serde(default)]
    pub reported_total_weight_str: Option<String>,
    pub entries: Vec<HoldingDisclosureEntry>,
    #[serde(default)]
    pub is_synthetic: bool,
}

/// Validated, hash-pinned holdings snapshot with computed disclosed and unknown weights.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ValidatedHoldingsSnapshot {
    pub snapshot_id: String,
    pub parent_instrument_id: String,
    pub provider_id: String,
    pub as_of_date: String,
    pub disclosure_source: String,
    pub effective_at: String,
    pub published_at: String,
    pub known_at: String,
    pub reported_total_weight_str: String,
    pub disclosed_weight_str: String,
    pub unknown_weight_str: String,
    pub entry_count: usize,
    pub entries: Vec<HoldingDisclosureEntry>,
    pub is_synthetic: bool,
    pub content_hash: String,
}

/// Validate a holdings snapshot and compute exact `disclosed_weight`, `unknown_weight`, and SHA-256 `content_hash`.
pub fn validate_holdings_snapshot(
    input: &HoldingsSnapshotInput,
) -> Result<ValidatedHoldingsSnapshot, HoldingsMacroError> {
    let parent_instrument_id =
        parse_non_empty("parent_instrument_id", &input.parent_instrument_id)?;
    let provider_id = parse_non_empty("provider_id", &input.provider_id)?;
    let disclosure_source = parse_non_empty("disclosure_source", &input.disclosure_source)?;
    let as_of_date = parse_date("as_of_date", &input.as_of_date)?
        .format("%Y-%m-%d")
        .to_string();
    let effective_at = parse_utc_timestamp("effective_at", &input.effective_at)?;
    let published_at = parse_utc_timestamp("published_at", &input.published_at)?;
    let known_at = parse_utc_timestamp("known_at", &input.known_at)?;

    let mut seen_children = BTreeSet::new();
    let mut normalized_entries = Vec::with_capacity(input.entries.len());
    let mut disclosed_sum = Decimal::ZERO;

    for entry in &input.entries {
        let child_id = parse_non_empty("child_instrument_id", &entry.child_instrument_id)?;
        if !seen_children.insert(child_id.clone()) {
            return Err(HoldingsMacroError::DuplicateHolding {
                parent_instrument_id,
                child_instrument_id: child_id,
            });
        }
        let weight = parse_decimal("weight_str", &entry.weight_str)?;
        if weight <= Decimal::ZERO || weight > Decimal::ONE {
            return Err(HoldingsMacroError::InvalidDecimal {
                field: "weight_str",
                value: entry.weight_str.clone(),
                reason: "holding weight must be strictly > 0 and <= 1",
            });
        }
        disclosed_sum =
            disclosed_sum
                .checked_add(weight)
                .ok_or(HoldingsMacroError::InvalidDecimal {
                    field: "weight_str",
                    value: entry.weight_str.clone(),
                    reason: "decimal overflow summing holding weights",
                })?;
        normalized_entries.push(HoldingDisclosureEntry {
            child_instrument_id: child_id,
            weight_str: format_decimal_clean(weight),
            child_is_registered: entry.child_is_registered,
            asset_class: entry
                .asset_class
                .as_deref()
                .map(str::trim)
                .filter(|s| !s.is_empty())
                .map(ToString::to_string),
            sector: entry
                .sector
                .as_deref()
                .map(str::trim)
                .filter(|s| !s.is_empty())
                .map(ToString::to_string),
            region: entry
                .region
                .as_deref()
                .map(str::trim)
                .filter(|s| !s.is_empty())
                .map(ToString::to_string),
        });
    }

    if disclosed_sum > Decimal::ONE {
        return Err(HoldingsMacroError::OverweightSnapshot {
            parent_instrument_id,
            disclosed_total: format_decimal_clean(disclosed_sum),
        });
    }

    // Deterministic entry order for reproducible content hashing.
    normalized_entries.sort_by(|a, b| a.child_instrument_id.cmp(&b.child_instrument_id));

    let reported_total = match &input.reported_total_weight_str {
        Some(raw) => {
            let val = parse_decimal("reported_total_weight_str", raw)?;
            if val < Decimal::ZERO || val > Decimal::ONE {
                return Err(HoldingsMacroError::InvalidDecimal {
                    field: "reported_total_weight_str",
                    value: raw.clone(),
                    reason: "reported total weight must be >= 0 and <= 1",
                });
            }
            val
        }
        None => disclosed_sum,
    };

    let unknown_weight = Decimal::ONE - disclosed_sum;
    let effective_str = effective_at.to_rfc3339();
    let published_str = published_at.to_rfc3339();
    let known_str = known_at.to_rfc3339();

    let canonical_payload = serde_json::json!({
        "parent_instrument_id": parent_instrument_id,
        "provider_id": provider_id,
        "as_of_date": as_of_date,
        "disclosure_source": disclosure_source,
        "effective_at": effective_str,
        "published_at": published_str,
        "known_at": known_str,
        "reported_total_weight_str": format_decimal_clean(reported_total),
        "entries": normalized_entries,
        "is_synthetic": input.is_synthetic,
    });
    let content_hash = sha256_hex(canonical_payload.to_string().as_bytes())
        .as_str()
        .to_string();
    let snapshot_id = match &input.snapshot_id {
        Some(raw) if !raw.trim().is_empty() => raw.trim().to_string(),
        _ => format!("hsnap_{}", &content_hash[..16]),
    };

    Ok(ValidatedHoldingsSnapshot {
        snapshot_id,
        parent_instrument_id,
        provider_id,
        as_of_date,
        disclosure_source,
        effective_at: effective_str,
        published_at: published_str,
        known_at: known_str,
        reported_total_weight_str: format_decimal_clean(reported_total),
        disclosed_weight_str: format_decimal_clean(disclosed_sum),
        unknown_weight_str: format_decimal_clean(unknown_weight),
        entry_count: normalized_entries.len(),
        entries: normalized_entries,
        is_synthetic: input.is_synthetic,
        content_hash,
    })
}

/// Resolved leaf exposure produced by recursive look-through (`Q219`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResolvedLeafExposure {
    pub instrument_id: String,
    pub weight_str: String,
    pub asset_class: Option<String>,
    pub sector: Option<String>,
    pub region: Option<String>,
    pub source_paths: Vec<Vec<String>>,
}

/// Node whose exposure could not be fully expanded and was placed into `unknown_exposure`.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct UndisclosedNode {
    pub instrument_id: String,
    pub weight_str: String,
    pub reason: String,
    pub path: Vec<String>,
}

/// Result of resolving nested fund holdings without cycles (`Q218`, `Q219`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct LookThroughResult {
    pub root_instrument_id: String,
    pub as_of_known_at: String,
    pub max_depth: usize,
    pub max_depth_reached: usize,
    pub leaf_exposures: Vec<ResolvedLeafExposure>,
    pub disclosed_weight_str: String,
    pub unknown_exposure_str: String,
    pub total_weight_str: String,
    pub undisclosed_nodes: Vec<UndisclosedNode>,
    pub used_snapshot_ids: Vec<String>,
}

fn select_latest_snapshot<'a>(
    snapshots: &'a [ValidatedHoldingsSnapshot],
    parent_id: &str,
    as_of_known_at: DateTime<Utc>,
) -> Option<&'a ValidatedHoldingsSnapshot> {
    let mut best: Option<(&ValidatedHoldingsSnapshot, NaiveDate, DateTime<Utc>)> = None;
    for snap in snapshots {
        if snap.parent_instrument_id != parent_id {
            continue;
        }
        let Ok(known) = parse_utc_timestamp("known_at", &snap.known_at) else {
            continue;
        };
        if known > as_of_known_at {
            continue;
        }
        let Ok(as_of) = parse_date("as_of_date", &snap.as_of_date) else {
            continue;
        };
        let replace = match best {
            None => true,
            Some((prev, prev_date, prev_known)) => {
                (as_of, known, snap.content_hash.as_str())
                    > (prev_date, prev_known, prev.content_hash.as_str())
            }
        };
        if replace {
            best = Some((snap, as_of, known));
        }
    }
    best.map(|(s, _, _)| s)
}

#[derive(Default)]
struct LeafAccum {
    weight: Decimal,
    asset_class: Option<String>,
    sector: Option<String>,
    region: Option<String>,
    paths: Vec<Vec<String>>,
}

struct LookThroughCtx<'a> {
    snapshots: &'a [ValidatedHoldingsSnapshot],
    as_of_known_at: DateTime<Utc>,
    max_depth: usize,
    max_depth_reached: usize,
    leaves: BTreeMap<String, LeafAccum>,
    unknown_exposure: Decimal,
    undisclosed_nodes: Vec<UndisclosedNode>,
    used_snapshot_ids: BTreeSet<String>,
}

impl<'a> LookThroughCtx<'a> {
    fn visit(
        &mut self,
        instrument_id: &str,
        current_weight: Decimal,
        path: &mut Vec<String>,
        visiting: &mut Vec<String>,
    ) -> Result<(), HoldingsMacroError> {
        if let Some(pos) = visiting.iter().position(|n| n == instrument_id) {
            let mut cycle = visiting[pos..].to_vec();
            cycle.push(instrument_id.to_string());
            return Err(HoldingsMacroError::CycleDetected { path: cycle });
        }

        let depth = path.len().saturating_sub(1);
        if depth > self.max_depth {
            return Err(HoldingsMacroError::MaxDepthExceeded {
                max_depth: self.max_depth,
                path: path.clone(),
            });
        }
        if depth > self.max_depth_reached {
            self.max_depth_reached = depth;
        }

        let Some(snapshot) =
            select_latest_snapshot(self.snapshots, instrument_id, self.as_of_known_at)
        else {
            // Root with no snapshot is entirely unknown exposure.
            self.unknown_exposure = self.unknown_exposure.checked_add(current_weight).ok_or(
                HoldingsMacroError::InvalidDecimal {
                    field: "unknown_exposure_str",
                    value: current_weight.to_string(),
                    reason: "decimal overflow accumulating unknown exposure",
                },
            )?;
            self.undisclosed_nodes.push(UndisclosedNode {
                instrument_id: instrument_id.to_string(),
                weight_str: format_decimal_clean(current_weight),
                reason: "no_disclosed_snapshot_as_of_known_at".to_string(),
                path: path.clone(),
            });
            return Ok(());
        };

        self.used_snapshot_ids.insert(snapshot.snapshot_id.clone());
        visiting.push(instrument_id.to_string());

        let mut child_weight_sum = Decimal::ZERO;
        for entry in &snapshot.entries {
            let w = parse_decimal("weight_str", &entry.weight_str)?;
            child_weight_sum =
                child_weight_sum
                    .checked_add(w)
                    .ok_or(HoldingsMacroError::InvalidDecimal {
                        field: "weight_str",
                        value: entry.weight_str.clone(),
                        reason: "decimal overflow summing child weights",
                    })?;
            let child_effective_weight =
                current_weight
                    .checked_mul(w)
                    .ok_or(HoldingsMacroError::InvalidDecimal {
                        field: "weight_str",
                        value: entry.weight_str.clone(),
                        reason: "decimal overflow multiplying nested weights",
                    })?;

            path.push(entry.child_instrument_id.clone());
            // Check whether this child has a known snapshot of its own.
            let has_child_snapshot = select_latest_snapshot(
                self.snapshots,
                &entry.child_instrument_id,
                self.as_of_known_at,
            )
            .is_some();

            if has_child_snapshot {
                self.visit(
                    &entry.child_instrument_id,
                    child_effective_weight,
                    path,
                    visiting,
                )?;
            } else if visiting.iter().any(|n| n == &entry.child_instrument_id) {
                let pos = visiting
                    .iter()
                    .position(|n| n == &entry.child_instrument_id)
                    .unwrap_or(0);
                let mut cycle = visiting[pos..].to_vec();
                cycle.push(entry.child_instrument_id.clone());
                return Err(HoldingsMacroError::CycleDetected { path: cycle });
            } else {
                let child_depth = path.len().saturating_sub(1);
                if child_depth > self.max_depth {
                    return Err(HoldingsMacroError::MaxDepthExceeded {
                        max_depth: self.max_depth,
                        path: path.clone(),
                    });
                }
                if child_depth > self.max_depth_reached {
                    self.max_depth_reached = child_depth;
                }
                let acc = self
                    .leaves
                    .entry(entry.child_instrument_id.clone())
                    .or_default();
                acc.weight = acc.weight.checked_add(child_effective_weight).ok_or(
                    HoldingsMacroError::InvalidDecimal {
                        field: "weight_str",
                        value: child_effective_weight.to_string(),
                        reason: "decimal overflow accumulating leaf weight",
                    },
                )?;
                if acc.asset_class.is_none() {
                    acc.asset_class.clone_from(&entry.asset_class);
                }
                if acc.sector.is_none() {
                    acc.sector.clone_from(&entry.sector);
                }
                if acc.region.is_none() {
                    acc.region.clone_from(&entry.region);
                }
                acc.paths.push(path.clone());
            }
            path.pop();
        }

        if child_weight_sum < Decimal::ONE {
            let residual_fraction = Decimal::ONE - child_weight_sum;
            let residual_weight = current_weight.checked_mul(residual_fraction).ok_or(
                HoldingsMacroError::InvalidDecimal {
                    field: "unknown_exposure_str",
                    value: residual_fraction.to_string(),
                    reason: "decimal overflow computing unknown residual",
                },
            )?;
            self.unknown_exposure = self.unknown_exposure.checked_add(residual_weight).ok_or(
                HoldingsMacroError::InvalidDecimal {
                    field: "unknown_exposure_str",
                    value: residual_weight.to_string(),
                    reason: "decimal overflow accumulating unknown exposure",
                },
            )?;
            self.undisclosed_nodes.push(UndisclosedNode {
                instrument_id: instrument_id.to_string(),
                weight_str: format_decimal_clean(residual_weight),
                reason: "partial_disclosure_residual".to_string(),
                path: path.clone(),
            });
        }

        visiting.pop();
        Ok(())
    }
}

/// Resolve nested fund holdings recursively as-of `as_of_known_at`.
///
/// Diamond DAGs are accumulated accurately without error; true cycles return
/// [`HoldingsMacroError::CycleDetected`] with the full offending cycle path.
/// Partial disclosures (< 100%) are never renormalized and are disclosed in
/// `unknown_exposure_str` and `undisclosed_nodes`.
pub fn resolve_look_through(
    root_instrument_id: &str,
    snapshots: &[ValidatedHoldingsSnapshot],
    as_of_known_at: &str,
    max_depth: usize,
) -> Result<LookThroughResult, HoldingsMacroError> {
    let root = parse_non_empty("root_instrument_id", root_instrument_id)?;
    let cutoff = parse_utc_timestamp("as_of_known_at", as_of_known_at)?;

    let mut ctx = LookThroughCtx {
        snapshots,
        as_of_known_at: cutoff,
        max_depth,
        max_depth_reached: 0,
        leaves: BTreeMap::new(),
        unknown_exposure: Decimal::ZERO,
        undisclosed_nodes: Vec::new(),
        used_snapshot_ids: BTreeSet::new(),
    };

    let mut path = vec![root.clone()];
    let mut visiting = Vec::new();
    ctx.visit(&root, Decimal::ONE, &mut path, &mut visiting)?;

    let mut disclosed_total = Decimal::ZERO;
    let mut leaf_exposures = Vec::with_capacity(ctx.leaves.len());
    for (inst_id, acc) in ctx.leaves {
        disclosed_total =
            disclosed_total
                .checked_add(acc.weight)
                .ok_or(HoldingsMacroError::InvalidDecimal {
                    field: "disclosed_weight_str",
                    value: acc.weight.to_string(),
                    reason: "decimal overflow summing disclosed leaf weights",
                })?;
        leaf_exposures.push(ResolvedLeafExposure {
            instrument_id: inst_id,
            weight_str: format_decimal_clean(acc.weight),
            asset_class: acc.asset_class,
            sector: acc.sector,
            region: acc.region,
            source_paths: acc.paths,
        });
    }

    let total = disclosed_total + ctx.unknown_exposure;
    Ok(LookThroughResult {
        root_instrument_id: root,
        as_of_known_at: cutoff.to_rfc3339(),
        max_depth,
        max_depth_reached: ctx.max_depth_reached,
        leaf_exposures,
        disclosed_weight_str: format_decimal_clean(disclosed_total),
        unknown_exposure_str: format_decimal_clean(ctx.unknown_exposure),
        total_weight_str: format_decimal_clean(total),
        undisclosed_nodes: ctx.undisclosed_nodes,
        used_snapshot_ids: ctx.used_snapshot_ids.into_iter().collect(),
    })
}

/// Per-instrument holdings disclosure coverage entry (`Q240`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct InstrumentHoldingsCoverage {
    pub instrument_id: String,
    pub has_disclosure: bool,
    pub latest_as_of_date: Option<String>,
    pub latest_known_at: Option<String>,
    pub disclosed_weight_str: String,
    pub unknown_weight_str: String,
    pub snapshot_id: Option<String>,
}

/// Comparison coverage report across a set of requested instruments (`Q240`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct HoldingsCoverageReport {
    pub as_of_known_at: String,
    pub requested_count: usize,
    pub disclosed_count: usize,
    pub missing_count: usize,
    pub coverage_ratio_str: String,
    pub instruments: Vec<InstrumentHoldingsCoverage>,
}

/// Compute comparison holdings disclosure coverage across requested instruments as-of `as_of_known_at`.
pub fn compute_holdings_coverage(
    instrument_ids: &[String],
    snapshots: &[ValidatedHoldingsSnapshot],
    as_of_known_at: &str,
) -> Result<HoldingsCoverageReport, HoldingsMacroError> {
    let cutoff = parse_utc_timestamp("as_of_known_at", as_of_known_at)?;
    let mut unique_ids = Vec::new();
    let mut seen = BTreeSet::new();
    for raw in instrument_ids {
        let id = parse_non_empty("instrument_id", raw)?;
        if seen.insert(id.clone()) {
            unique_ids.push(id);
        }
    }

    let mut instruments = Vec::with_capacity(unique_ids.len());
    let mut disclosed_count = 0usize;

    for inst_id in &unique_ids {
        if let Some(snap) = select_latest_snapshot(snapshots, inst_id, cutoff) {
            disclosed_count += 1;
            instruments.push(InstrumentHoldingsCoverage {
                instrument_id: inst_id.clone(),
                has_disclosure: true,
                latest_as_of_date: Some(snap.as_of_date.clone()),
                latest_known_at: Some(snap.known_at.clone()),
                disclosed_weight_str: snap.disclosed_weight_str.clone(),
                unknown_weight_str: snap.unknown_weight_str.clone(),
                snapshot_id: Some(snap.snapshot_id.clone()),
            });
        } else {
            instruments.push(InstrumentHoldingsCoverage {
                instrument_id: inst_id.clone(),
                has_disclosure: false,
                latest_as_of_date: None,
                latest_known_at: None,
                disclosed_weight_str: "0".to_string(),
                unknown_weight_str: "1".to_string(),
                snapshot_id: None,
            });
        }
    }

    let requested_count = unique_ids.len();
    let missing_count = requested_count.saturating_sub(disclosed_count);
    let ratio = if requested_count == 0 {
        Decimal::ZERO
    } else {
        Decimal::from(disclosed_count) / Decimal::from(requested_count)
    };

    Ok(HoldingsCoverageReport {
        as_of_known_at: cutoff.to_rfc3339(),
        requested_count,
        disclosed_count,
        missing_count,
        coverage_ratio_str: format_decimal_clean(ratio),
        instruments,
    })
}

/// Supported unified macro series categories (`Q226`, `Q228`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MacroSeriesKind {
    EconomicIndicator,
    YieldCurvePoint,
    CreditSpread,
    FinancingRate,
}

/// Publication frequency of a macro series.
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MacroFrequency {
    Daily,
    Weekly,
    Monthly,
    Quarterly,
    Annual,
    EventDriven,
}

/// Release classification distinguishing initial releases from revisions (`Q227`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MacroReleaseKind {
    FirstRelease,
    Revised,
}

/// Query mode for bitemporal macro vintage resolution (`Q227`).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum VintageMode {
    FirstRelease,
    LatestAsOf,
    FullHistory,
}

impl VintageMode {
    pub fn parse(raw: &str) -> Result<Self, HoldingsMacroError> {
        match raw.trim() {
            "first_release" => Ok(Self::FirstRelease),
            "latest_as_of" => Ok(Self::LatestAsOf),
            "full_history" => Ok(Self::FullHistory),
            _ => Err(HoldingsMacroError::InvalidVintageMode(raw.to_string())),
        }
    }
}

/// Configurable economic, yield-curve, spread, or financing series definition (`Q226`, `Q228`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MacroSeriesDefinitionInput {
    pub series_id: String,
    pub series_kind: MacroSeriesKind,
    pub name: String,
    pub unit: String,
    pub frequency: MacroFrequency,
    pub provider_id: String,
    #[serde(default)]
    pub tenor_months: Option<u32>,
    #[serde(default)]
    pub reference_series_id: Option<String>,
    #[serde(default)]
    pub currency: Option<String>,
    pub known_at: String,
    #[serde(default)]
    pub is_synthetic: bool,
}

/// Validated, hash-pinned macro series definition.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ValidatedMacroSeriesDefinition {
    pub series_id: String,
    pub series_kind: MacroSeriesKind,
    pub name: String,
    pub unit: String,
    pub frequency: MacroFrequency,
    pub provider_id: String,
    pub tenor_months: Option<u32>,
    pub reference_series_id: Option<String>,
    pub currency: Option<String>,
    pub known_at: String,
    pub is_synthetic: bool,
    pub content_hash: String,
}

/// Validate a macro series definition against its `series_kind` rules (`Q226`, `Q228`).
pub fn validate_macro_series_definition(
    input: &MacroSeriesDefinitionInput,
) -> Result<ValidatedMacroSeriesDefinition, HoldingsMacroError> {
    let series_id = parse_non_empty("series_id", &input.series_id)?;
    let name = parse_non_empty("name", &input.name)?;
    let unit = parse_non_empty("unit", &input.unit)?;
    let provider_id = parse_non_empty("provider_id", &input.provider_id)?;
    let known_at = parse_utc_timestamp("known_at", &input.known_at)?;

    if let Some(tenor) = input.tenor_months
        && tenor == 0
    {
        return Err(HoldingsMacroError::InvalidMacroSeries {
            series_id,
            reason: "tenor_months must be > 0 when provided".to_string(),
        });
    }

    if input.series_kind == MacroSeriesKind::YieldCurvePoint && input.tenor_months.is_none() {
        return Err(HoldingsMacroError::InvalidMacroSeries {
            series_id,
            reason: "yield_curve_point series requires tenor_months > 0".to_string(),
        });
    }

    let reference_series_id = input
        .reference_series_id
        .as_deref()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .map(ToString::to_string);

    let currency = input
        .currency
        .as_deref()
        .map(str::trim)
        .filter(|s| !s.is_empty())
        .map(|s| s.to_ascii_uppercase());

    let known_str = known_at.to_rfc3339();
    let canonical = serde_json::json!({
        "series_id": series_id,
        "series_kind": input.series_kind,
        "name": name,
        "unit": unit,
        "frequency": input.frequency,
        "provider_id": provider_id,
        "tenor_months": input.tenor_months,
        "reference_series_id": reference_series_id,
        "currency": currency,
        "known_at": known_str,
        "is_synthetic": input.is_synthetic,
    });
    let content_hash = sha256_hex(canonical.to_string().as_bytes())
        .as_str()
        .to_string();

    Ok(ValidatedMacroSeriesDefinition {
        series_id,
        series_kind: input.series_kind,
        name,
        unit,
        frequency: input.frequency,
        provider_id,
        tenor_months: input.tenor_months,
        reference_series_id,
        currency,
        known_at: known_str,
        is_synthetic: input.is_synthetic,
        content_hash,
    })
}

/// Macro observation record input (`Q227`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct MacroObservationRecord {
    pub observation_id: String,
    pub series_id: String,
    pub provider_id: String,
    pub observation_period: String,
    pub value_str: String,
    pub revision_number: u32,
    pub effective_at: String,
    pub published_at: String,
    pub known_at: String,
    #[serde(default)]
    pub is_synthetic: bool,
}

/// Resolved macro vintage distinguishing first release from revised values (`Q227`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResolvedMacroVintage {
    pub observation_id: String,
    pub series_id: String,
    pub provider_id: String,
    pub observation_period: String,
    pub value_str: String,
    pub revision_number: u32,
    pub release_kind: MacroReleaseKind,
    pub is_revised: bool,
    pub first_release_value_str: String,
    pub delta_from_first_release_str: String,
    pub effective_at: String,
    pub published_at: String,
    pub known_at: String,
    pub is_synthetic: bool,
}

/// Resolve bitemporal macro observations as-of `as_of_known_at` using `mode`.
///
/// Future observations (`known_at > as_of_known_at`) are strictly excluded so
/// later revisions can never alter earlier point-in-time reads.
pub fn resolve_macro_vintages(
    observations: &[MacroObservationRecord],
    as_of_known_at: &str,
    mode: VintageMode,
) -> Result<Vec<ResolvedMacroVintage>, HoldingsMacroError> {
    struct ParsedMacroObs<'a> {
        obs: &'a MacroObservationRecord,
        effective_at: DateTime<Utc>,
        published_at: DateTime<Utc>,
        known_at: DateTime<Utc>,
        value: Decimal,
    }

    let cutoff = parse_utc_timestamp("as_of_known_at", as_of_known_at)?;
    let mut grouped: BTreeMap<(String, String), Vec<ParsedMacroObs<'_>>> = BTreeMap::new();

    for obs in observations {
        let obs_id = parse_non_empty("observation_id", &obs.observation_id)?;
        let series_id = parse_non_empty("series_id", &obs.series_id)?;
        let _provider_id = parse_non_empty("provider_id", &obs.provider_id)?;
        let period = parse_non_empty("observation_period", &obs.observation_period)?;
        if obs.revision_number == 0 {
            return Err(HoldingsMacroError::InvalidRevisionNumber {
                observation_id: obs_id,
                value: obs.revision_number,
            });
        }
        let eff = parse_utc_timestamp("effective_at", &obs.effective_at)?;
        let pub_at = parse_utc_timestamp("published_at", &obs.published_at)?;
        let known = parse_utc_timestamp("known_at", &obs.known_at)?;
        let val = parse_decimal("value_str", &obs.value_str)?;

        if known > cutoff {
            continue;
        }
        grouped
            .entry((series_id, period))
            .or_default()
            .push(ParsedMacroObs {
                obs,
                effective_at: eff,
                published_at: pub_at,
                known_at: known,
                value: val,
            });
    }

    let mut output = Vec::new();
    for ((_series_id, _period), mut rows) in grouped {
        rows.sort_by(|a, b| {
            (
                a.published_at,
                a.known_at,
                a.obs.revision_number,
                a.obs.observation_id.as_str(),
            )
                .cmp(&(
                    b.published_at,
                    b.known_at,
                    b.obs.revision_number,
                    b.obs.observation_id.as_str(),
                ))
        });

        let first_val = rows[0].value;
        let first_val_str = format_decimal_clean(first_val);

        let build = |idx: usize, item: &ParsedMacroObs<'_>| {
            let is_revised = idx > 0 || item.obs.revision_number > 1;
            let release_kind = if is_revised {
                MacroReleaseKind::Revised
            } else {
                MacroReleaseKind::FirstRelease
            };
            let delta = item.value - first_val;
            ResolvedMacroVintage {
                observation_id: item.obs.observation_id.clone(),
                series_id: item.obs.series_id.clone(),
                provider_id: item.obs.provider_id.clone(),
                observation_period: item.obs.observation_period.clone(),
                value_str: format_decimal_clean(item.value),
                revision_number: item.obs.revision_number,
                release_kind,
                is_revised,
                first_release_value_str: first_val_str.clone(),
                delta_from_first_release_str: format_decimal_clean(delta),
                effective_at: item.effective_at.to_rfc3339(),
                published_at: item.published_at.to_rfc3339(),
                known_at: item.known_at.to_rfc3339(),
                is_synthetic: item.obs.is_synthetic,
            }
        };

        match mode {
            VintageMode::FirstRelease => {
                output.push(build(0, &rows[0]));
            }
            VintageMode::LatestAsOf => {
                let last_idx = rows.len() - 1;
                output.push(build(last_idx, &rows[last_idx]));
            }
            VintageMode::FullHistory => {
                for (idx, row) in rows.iter().enumerate() {
                    output.push(build(idx, row));
                }
            }
        }
    }

    Ok(output)
}

/// Ordered yield curve tenor point (`Q228`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct YieldCurvePointView {
    pub series_id: String,
    pub name: String,
    pub tenor_months: u32,
    pub unit: String,
    pub value_str: String,
    pub revision_number: u32,
    pub release_kind: MacroReleaseKind,
    pub is_revised: bool,
    pub published_at: String,
    pub known_at: String,
}

/// Yield curve snapshot ordered by `tenor_months` as-of `as_of_known_at` (`Q228`).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct YieldCurveSnapshot {
    pub curve_date: String,
    pub as_of_known_at: String,
    pub points: Vec<YieldCurvePointView>,
}

/// Resolve all `YieldCurvePoint` observations for `curve_date` ordered by `tenor_months`.
pub fn resolve_yield_curve_snapshot(
    series_defs: &[ValidatedMacroSeriesDefinition],
    observations: &[MacroObservationRecord],
    curve_date: &str,
    as_of_known_at: &str,
) -> Result<YieldCurveSnapshot, HoldingsMacroError> {
    let date = parse_date("curve_date", curve_date)?
        .format("%Y-%m-%d")
        .to_string();
    let cutoff = parse_utc_timestamp("as_of_known_at", as_of_known_at)?;

    let mut yc_series: BTreeMap<&str, &ValidatedMacroSeriesDefinition> = BTreeMap::new();
    for def in series_defs {
        if def.series_kind == MacroSeriesKind::YieldCurvePoint {
            yc_series.insert(def.series_id.as_str(), def);
        }
    }

    let filtered: Vec<MacroObservationRecord> = observations
        .iter()
        .filter(|o| {
            o.observation_period.trim() == date && yc_series.contains_key(o.series_id.trim())
        })
        .cloned()
        .collect();

    let resolved =
        resolve_macro_vintages(&filtered, &cutoff.to_rfc3339(), VintageMode::LatestAsOf)?;
    let mut points = Vec::with_capacity(resolved.len());
    for row in resolved {
        if let Some(def) = yc_series.get(row.series_id.as_str())
            && let Some(tenor) = def.tenor_months
        {
            points.push(YieldCurvePointView {
                series_id: row.series_id,
                name: def.name.clone(),
                tenor_months: tenor,
                unit: def.unit.clone(),
                value_str: row.value_str,
                revision_number: row.revision_number,
                release_kind: row.release_kind,
                is_revised: row.is_revised,
                published_at: row.published_at,
                known_at: row.known_at,
            });
        }
    }
    points.sort_by(|a, b| {
        (a.tenor_months, a.series_id.as_str()).cmp(&(b.tenor_months, b.series_id.as_str()))
    });

    Ok(YieldCurveSnapshot {
        curve_date: date,
        as_of_known_at: cutoff.to_rfc3339(),
        points,
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    fn snap(
        parent: &str,
        as_of: &str,
        known_at: &str,
        entries: Vec<(&str, &str)>,
    ) -> Result<ValidatedHoldingsSnapshot, HoldingsMacroError> {
        validate_holdings_snapshot(&HoldingsSnapshotInput {
            snapshot_id: None,
            parent_instrument_id: parent.to_string(),
            provider_id: "synth_prov".to_string(),
            as_of_date: as_of.to_string(),
            disclosure_source: "synthetic_fixture".to_string(),
            effective_at: format!("{as_of}T20:00:00Z"),
            published_at: known_at.to_string(),
            known_at: known_at.to_string(),
            reported_total_weight_str: None,
            entries: entries
                .into_iter()
                .map(|(child, w)| HoldingDisclosureEntry {
                    child_instrument_id: child.to_string(),
                    weight_str: w.to_string(),
                    child_is_registered: false,
                    asset_class: Some("equity".to_string()),
                    sector: None,
                    region: None,
                })
                .collect(),
            is_synthetic: true,
        })
    }

    #[test]
    fn diamond_dag_accumulates_exact_weights_without_cycle_error() -> Result<(), HoldingsMacroError>
    {
        let fof = snap(
            "fof",
            "2024-05-01",
            "2024-05-02T00:00:00Z",
            vec![("etf_a", "0.6"), ("etf_b", "0.4")],
        )?;
        let etf_a = snap(
            "etf_a",
            "2024-05-01",
            "2024-05-02T00:00:00Z",
            vec![("common", "0.5"), ("only_a", "0.5")],
        )?;
        let etf_b = snap(
            "etf_b",
            "2024-05-01",
            "2024-05-02T00:00:00Z",
            vec![("common", "0.25"), ("only_b", "0.5")],
        )?;

        let res = resolve_look_through(
            "fof",
            &[fof, etf_a, etf_b],
            "2024-05-10T00:00:00Z",
            DEFAULT_MAX_LOOKTHROUGH_DEPTH,
        )?;

        let Some(common) = res
            .leaf_exposures
            .iter()
            .find(|l| l.instrument_id == "common")
        else {
            return Err(HoldingsMacroError::EmptyField("common_leaf_exposure"));
        };
        assert_eq!(common.weight_str, "0.4");
        assert_eq!(common.source_paths.len(), 2);
        assert_eq!(res.unknown_exposure_str, "0.1");
        assert_eq!(res.disclosed_weight_str, "0.9");
        assert_eq!(res.total_weight_str, "1");
        assert_eq!(res.undisclosed_nodes.len(), 1);
        Ok(())
    }

    #[test]
    fn self_loop_and_multi_hop_cycles_fail_closed_with_path() -> Result<(), HoldingsMacroError> {
        let self_loop = snap(
            "cyc_self",
            "2024-05-01",
            "2024-05-02T00:00:00Z",
            vec![("cyc_self", "1.0")],
        )?;
        assert_eq!(
            resolve_look_through("cyc_self", &[self_loop], "2024-05-10T00:00:00Z", 16),
            Err(HoldingsMacroError::CycleDetected {
                path: vec!["cyc_self".to_string(), "cyc_self".to_string()]
            })
        );

        let a = snap(
            "a",
            "2024-05-01",
            "2024-05-02T00:00:00Z",
            vec![("b", "1.0")],
        )?;
        let b = snap(
            "b",
            "2024-05-01",
            "2024-05-02T00:00:00Z",
            vec![("c", "1.0")],
        )?;
        let c = snap(
            "c",
            "2024-05-01",
            "2024-05-02T00:00:00Z",
            vec![("a", "1.0")],
        )?;
        assert_eq!(
            resolve_look_through("a", &[a, b, c], "2024-05-10T00:00:00Z", 16),
            Err(HoldingsMacroError::CycleDetected {
                path: vec!["a", "b", "c", "a"]
                    .into_iter()
                    .map(ToString::to_string)
                    .collect()
            })
        );
        Ok(())
    }

    #[test]
    fn overweight_and_duplicate_snapshots_fail_closed() {
        let dup = validate_holdings_snapshot(&HoldingsSnapshotInput {
            snapshot_id: None,
            parent_instrument_id: "p".to_string(),
            provider_id: "prov".to_string(),
            as_of_date: "2024-05-01".to_string(),
            disclosure_source: "synth".to_string(),
            effective_at: "2024-05-01T20:00:00Z".to_string(),
            published_at: "2024-05-02T00:00:00Z".to_string(),
            known_at: "2024-05-02T00:00:00Z".to_string(),
            reported_total_weight_str: None,
            entries: vec![
                HoldingDisclosureEntry {
                    child_instrument_id: "x".to_string(),
                    weight_str: "0.3".to_string(),
                    child_is_registered: false,
                    asset_class: None,
                    sector: None,
                    region: None,
                },
                HoldingDisclosureEntry {
                    child_instrument_id: "x".to_string(),
                    weight_str: "0.2".to_string(),
                    child_is_registered: false,
                    asset_class: None,
                    sector: None,
                    region: None,
                },
            ],
            is_synthetic: true,
        });
        assert!(matches!(
            dup,
            Err(HoldingsMacroError::DuplicateHolding { .. })
        ));

        let over = validate_holdings_snapshot(&HoldingsSnapshotInput {
            snapshot_id: None,
            parent_instrument_id: "p".to_string(),
            provider_id: "prov".to_string(),
            as_of_date: "2024-05-01".to_string(),
            disclosure_source: "synth".to_string(),
            effective_at: "2024-05-01T20:00:00Z".to_string(),
            published_at: "2024-05-02T00:00:00Z".to_string(),
            known_at: "2024-05-02T00:00:00Z".to_string(),
            reported_total_weight_str: None,
            entries: vec![
                HoldingDisclosureEntry {
                    child_instrument_id: "x".to_string(),
                    weight_str: "0.7".to_string(),
                    child_is_registered: false,
                    asset_class: None,
                    sector: None,
                    region: None,
                },
                HoldingDisclosureEntry {
                    child_instrument_id: "y".to_string(),
                    weight_str: "0.4".to_string(),
                    child_is_registered: false,
                    asset_class: None,
                    sector: None,
                    region: None,
                },
            ],
            is_synthetic: true,
        });
        assert!(matches!(
            over,
            Err(HoldingsMacroError::OverweightSnapshot { .. })
        ));
    }

    #[test]
    fn macro_vintages_distinguish_first_release_from_revision_without_lookahead()
    -> Result<(), HoldingsMacroError> {
        let obs = vec![
            MacroObservationRecord {
                observation_id: "obs_1".to_string(),
                series_id: "synth_cpi_yoy".to_string(),
                provider_id: "synth_prov".to_string(),
                observation_period: "2024-05-01".to_string(),
                value_str: "3.2".to_string(),
                revision_number: 1,
                effective_at: "2024-05-31T00:00:00Z".to_string(),
                published_at: "2024-06-12T12:30:00Z".to_string(),
                known_at: "2024-06-12T12:35:00Z".to_string(),
                is_synthetic: true,
            },
            MacroObservationRecord {
                observation_id: "obs_2".to_string(),
                series_id: "synth_cpi_yoy".to_string(),
                provider_id: "synth_prov".to_string(),
                observation_period: "2024-05-01".to_string(),
                value_str: "3.4".to_string(),
                revision_number: 2,
                effective_at: "2024-05-31T00:00:00Z".to_string(),
                published_at: "2024-07-11T12:30:00Z".to_string(),
                known_at: "2024-07-11T12:35:00Z".to_string(),
                is_synthetic: true,
            },
        ];

        let june_latest =
            resolve_macro_vintages(&obs, "2024-06-20T00:00:00Z", VintageMode::LatestAsOf)?;
        assert_eq!(june_latest.len(), 1);
        assert_eq!(june_latest[0].value_str, "3.2");
        assert_eq!(june_latest[0].release_kind, MacroReleaseKind::FirstRelease);
        assert!(!june_latest[0].is_revised);

        let aug_latest =
            resolve_macro_vintages(&obs, "2024-08-01T00:00:00Z", VintageMode::LatestAsOf)?;
        assert_eq!(aug_latest[0].value_str, "3.4");
        assert_eq!(aug_latest[0].release_kind, MacroReleaseKind::Revised);
        assert!(aug_latest[0].is_revised);
        assert_eq!(aug_latest[0].first_release_value_str, "3.2");
        assert_eq!(aug_latest[0].delta_from_first_release_str, "0.2");

        let aug_first =
            resolve_macro_vintages(&obs, "2024-08-01T00:00:00Z", VintageMode::FirstRelease)?;
        assert_eq!(aug_first[0].value_str, "3.2");
        assert_eq!(aug_first[0].release_kind, MacroReleaseKind::FirstRelease);
        Ok(())
    }

    #[test]
    fn yield_curve_orders_tenors_and_rejects_missing_tenor() -> Result<(), HoldingsMacroError> {
        let missing = validate_macro_series_definition(&MacroSeriesDefinitionInput {
            series_id: "yc_bad".to_string(),
            series_kind: MacroSeriesKind::YieldCurvePoint,
            name: "Bad".to_string(),
            unit: "percent".to_string(),
            frequency: MacroFrequency::Daily,
            provider_id: "synth".to_string(),
            tenor_months: None,
            reference_series_id: None,
            currency: Some("USD".to_string()),
            known_at: "2024-01-01T00:00:00Z".to_string(),
            is_synthetic: true,
        });
        assert!(matches!(
            missing,
            Err(HoldingsMacroError::InvalidMacroSeries { .. })
        ));

        let d10 = validate_macro_series_definition(&MacroSeriesDefinitionInput {
            series_id: "yc_10y".to_string(),
            series_kind: MacroSeriesKind::YieldCurvePoint,
            name: "10Y".to_string(),
            unit: "percent".to_string(),
            frequency: MacroFrequency::Daily,
            provider_id: "synth".to_string(),
            tenor_months: Some(120),
            reference_series_id: None,
            currency: Some("USD".to_string()),
            known_at: "2024-01-01T00:00:00Z".to_string(),
            is_synthetic: true,
        })?;
        let d2 = validate_macro_series_definition(&MacroSeriesDefinitionInput {
            series_id: "yc_2y".to_string(),
            series_kind: MacroSeriesKind::YieldCurvePoint,
            name: "2Y".to_string(),
            unit: "percent".to_string(),
            frequency: MacroFrequency::Daily,
            provider_id: "synth".to_string(),
            tenor_months: Some(24),
            reference_series_id: None,
            currency: Some("USD".to_string()),
            known_at: "2024-01-01T00:00:00Z".to_string(),
            is_synthetic: true,
        })?;

        let obs = vec![
            MacroObservationRecord {
                observation_id: "o10".to_string(),
                series_id: "yc_10y".to_string(),
                provider_id: "synth".to_string(),
                observation_period: "2024-05-24".to_string(),
                value_str: "4.47".to_string(),
                revision_number: 1,
                effective_at: "2024-05-24T20:00:00Z".to_string(),
                published_at: "2024-05-24T21:00:00Z".to_string(),
                known_at: "2024-05-24T21:05:00Z".to_string(),
                is_synthetic: true,
            },
            MacroObservationRecord {
                observation_id: "o2".to_string(),
                series_id: "yc_2y".to_string(),
                provider_id: "synth".to_string(),
                observation_period: "2024-05-24".to_string(),
                value_str: "4.93".to_string(),
                revision_number: 1,
                effective_at: "2024-05-24T20:00:00Z".to_string(),
                published_at: "2024-05-24T21:00:00Z".to_string(),
                known_at: "2024-05-24T21:05:00Z".to_string(),
                is_synthetic: true,
            },
        ];

        let curve =
            resolve_yield_curve_snapshot(&[d10, d2], &obs, "2024-05-24", "2024-05-25T00:00:00Z")?;
        assert_eq!(curve.points.len(), 2);
        assert_eq!(curve.points[0].tenor_months, 24);
        assert_eq!(curve.points[1].tenor_months, 120);
        Ok(())
    }

    proptest! {
        #[test]
        fn prop_lookthrough_conserves_total_weight_to_one(
            w1 in 1u32..=500u32,
            w2 in 1u32..=500u32,
            wc in 1u32..=1000u32,
        ) {
            let s1 = Decimal::from(w1) / Decimal::from(1000u32);
            let s2 = Decimal::from(w2) / Decimal::from(1000u32);
            let sc = Decimal::from(wc) / Decimal::from(1000u32);
            let Ok(root) = snap(
                "root",
                "2024-05-01",
                "2024-05-02T00:00:00Z",
                vec![("child_a", &s1.to_string()), ("leaf_direct", &s2.to_string())],
            ) else {
                prop_assert!(false, "root snapshot must validate");
                return Ok(());
            };
            let Ok(child) = snap(
                "child_a",
                "2024-05-01",
                "2024-05-02T00:00:00Z",
                vec![("leaf_nested", &sc.to_string())],
            ) else {
                prop_assert!(false, "child snapshot must validate");
                return Ok(());
            };
            let Ok(res) = resolve_look_through("root", &[root, child], "2024-05-10T00:00:00Z", 16) else {
                prop_assert!(false, "look-through must succeed on acyclic DAG");
                return Ok(());
            };
            let Ok(disclosed) = Decimal::from_str(&res.disclosed_weight_str) else {
                prop_assert!(false, "disclosed_weight_str must parse as Decimal");
                return Ok(());
            };
            let Ok(unknown) = Decimal::from_str(&res.unknown_exposure_str) else {
                prop_assert!(false, "unknown_exposure_str must parse as Decimal");
                return Ok(());
            };
            prop_assert_eq!(disclosed + unknown, Decimal::ONE);
        }

        #[test]
        fn prop_future_macro_revisions_never_alter_past_snapshot(
            base_val in -1000i32..=1000i32,
            rev_val in -1000i32..=1000i32,
        ) {
            let r1 = MacroObservationRecord {
                observation_id: "r1".to_string(),
                series_id: "s".to_string(),
                provider_id: "p".to_string(),
                observation_period: "2024-05-01".to_string(),
                value_str: base_val.to_string(),
                revision_number: 1,
                effective_at: "2024-05-01T00:00:00Z".to_string(),
                published_at: "2024-05-10T00:00:00Z".to_string(),
                known_at: "2024-05-10T00:05:00Z".to_string(),
                is_synthetic: true,
            };
            let r2 = MacroObservationRecord {
                observation_id: "r2".to_string(),
                series_id: "s".to_string(),
                provider_id: "p".to_string(),
                observation_period: "2024-05-01".to_string(),
                value_str: rev_val.to_string(),
                revision_number: 2,
                effective_at: "2024-05-01T00:00:00Z".to_string(),
                published_at: "2024-06-10T00:00:00Z".to_string(),
                known_at: "2024-06-10T00:05:00Z".to_string(),
                is_synthetic: true,
            };
            let Ok(before) = resolve_macro_vintages(std::slice::from_ref(&r1), "2024-05-15T00:00:00Z", VintageMode::LatestAsOf) else {
                prop_assert!(false, "before resolve must succeed");
                return Ok(());
            };
            let Ok(with_future) = resolve_macro_vintages(&[r1, r2], "2024-05-15T00:00:00Z", VintageMode::LatestAsOf) else {
                prop_assert!(false, "with_future resolve must succeed");
                return Ok(());
            };
            prop_assert_eq!(before, with_future);
        }
    }
}
