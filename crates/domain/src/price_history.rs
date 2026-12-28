//! Versioned price histories, adjustments, conflict detection, gap classification,
//! proxy stitching, schema quarantine, adaptive polling, and retention enforcement (M07b).
//!
//! Strictly pure and deterministic: zero I/O, zero ambient clocks, exact decimal arithmetic,
//! and fail-closed validation (Q180-Q181, Q211-Q217, Q231-Q238).

use std::collections::{BTreeMap, BTreeSet, HashMap, HashSet};
use std::fmt;
use std::str::FromStr;

use chrono::NaiveDate;
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::identity::{InstrumentId, sha256_hex};
use crate::instrument::VenueMic;

/// Supported schema version for raw price bar ingestion envelopes.
pub const PRICE_BAR_SCHEMA_VERSION: &str = "1.0";

/// Errors returned by price history domain operations.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum PriceHistoryError {
    EmptyField(&'static str),
    InvalidDate(String),
    InvalidDecimal {
        field: &'static str,
        value: String,
    },
    NonPositiveValue {
        field: &'static str,
        value: String,
    },
    NegativeValue {
        field: &'static str,
        value: String,
    },
    InvalidOhlcBounds(String),
    IntradayJustificationRequired(String),
    InvalidEffectiveRange {
        from: String,
        until: String,
    },
    OverlappingProxyLink {
        instrument_id: String,
        first_link_id: String,
        second_link_id: String,
    },
    ProxyCycleDetected(Vec<String>),
    InvalidVenueMic(String),
    InvalidInstrumentId(String),
    InvalidRetentionPolicy(String),
    InvalidPollConfig(String),
}

impl fmt::Display for PriceHistoryError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyField(field) => write!(f, "field {field} must be non-empty"),
            Self::InvalidDate(d) => write!(f, "invalid ISO date: {d:?}"),
            Self::InvalidDecimal { field, value } => {
                write!(f, "invalid decimal for {field}: {value:?}")
            }
            Self::NonPositiveValue { field, value } => {
                write!(f, "field {field} must be positive, got {value:?}")
            }
            Self::NegativeValue { field, value } => {
                write!(f, "field {field} must be non-negative, got {value:?}")
            }
            Self::InvalidOhlcBounds(msg) => write!(f, "invalid OHLC bounds: {msg}"),
            Self::IntradayJustificationRequired(gran) => write!(
                f,
                "intraday granularity {gran:?} requires a non-empty intraday_justification"
            ),
            Self::InvalidEffectiveRange { from, until } => write!(
                f,
                "invalid effective range: until {until} must be after from {from}"
            ),
            Self::OverlappingProxyLink {
                instrument_id,
                first_link_id,
                second_link_id,
            } => write!(
                f,
                "overlapping proxy links for {instrument_id}: {first_link_id} and {second_link_id}"
            ),
            Self::ProxyCycleDetected(cycle) => {
                write!(f, "proxy link cycle detected: {}", cycle.join(" -> "))
            }
            Self::InvalidVenueMic(m) => write!(f, "invalid venue MIC: {m:?}"),
            Self::InvalidInstrumentId(i) => write!(f, "invalid instrument id: {i:?}"),
            Self::InvalidRetentionPolicy(msg) => write!(f, "invalid retention policy: {msg}"),
            Self::InvalidPollConfig(msg) => write!(f, "invalid poll config: {msg}"),
        }
    }
}

impl std::error::Error for PriceHistoryError {}

/// Price bar granularity (Q212: daily default, justified intraday).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
pub enum BarGranularity {
    #[serde(rename = "daily")]
    Daily,
    #[serde(rename = "minute_1")]
    Minute1,
    #[serde(rename = "minute_5")]
    Minute5,
    #[serde(rename = "hour_1")]
    Hour1,
}

impl BarGranularity {
    pub fn is_intraday(self) -> bool {
        !matches!(self, Self::Daily)
    }

    pub fn as_str(self) -> &'static str {
        match self {
            Self::Daily => "daily",
            Self::Minute1 => "minute_1",
            Self::Minute5 => "minute_5",
            Self::Hour1 => "hour_1",
        }
    }
}

/// Fail-closed check requiring explicit justification for intraday granularity (Q212).
pub fn validate_granularity_policy(
    granularity: BarGranularity,
    intraday_justification: Option<&str>,
) -> Result<(), PriceHistoryError> {
    if granularity.is_intraday() {
        let ok = intraday_justification
            .map(|s| !s.trim().is_empty())
            .unwrap_or(false);
        if !ok {
            return Err(PriceHistoryError::IntradayJustificationRequired(
                granularity.as_str().to_string(),
            ));
        }
    }
    Ok(())
}

/// Reason returned when an incoming bar payload fails schema validation and is quarantined (Q237).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct QuarantineReason {
    pub reason_code: String,
    pub detail: String,
}

/// Result of schema validation for a raw bar payload (Q237).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BarSchemaValidationResult {
    pub valid: bool,
    pub content_hash: Option<String>,
    pub quarantine_reason: Option<QuarantineReason>,
}

/// Validated raw price bar input (JSON shape for PyO3 ingestion).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RawPriceBarInput {
    pub schema_version: String,
    pub instrument_id: String,
    pub provider_id: String,
    pub venue_mic: String,
    pub granularity: BarGranularity,
    pub session_date: String,
    pub open_str: String,
    pub high_str: String,
    pub low_str: String,
    pub close_str: String,
    pub volume_str: String,
    pub currency: String,
    pub bar_timestamp_utc: String,
    pub effective_at: String,
    pub known_at: String,
    #[serde(default)]
    pub published_at: Option<String>,
    #[serde(default)]
    pub is_synthetic: bool,
    #[serde(default)]
    pub intraday_justification: Option<String>,
}

fn parse_decimal(field: &'static str, raw: &str) -> Result<Decimal, PriceHistoryError> {
    let trimmed = raw.trim();
    if trimmed.is_empty() {
        return Err(PriceHistoryError::InvalidDecimal {
            field,
            value: raw.to_string(),
        });
    }
    let upper = trimmed.to_ascii_uppercase();
    if upper == "NAN" || upper == "INF" || upper == "-INF" || upper == "+INF" || upper == "INFINITY"
    {
        return Err(PriceHistoryError::InvalidDecimal {
            field,
            value: raw.to_string(),
        });
    }
    Decimal::from_str(trimmed).map_err(|_| PriceHistoryError::InvalidDecimal {
        field,
        value: raw.to_string(),
    })
}

fn parse_iso_date(raw: &str) -> Result<NaiveDate, PriceHistoryError> {
    NaiveDate::parse_from_str(raw.trim(), "%Y-%m-%d")
        .map_err(|_| PriceHistoryError::InvalidDate(raw.to_string()))
}

fn canonical_bar_hash(
    bar: &RawPriceBarInput,
    o: Decimal,
    h: Decimal,
    l: Decimal,
    c: Decimal,
    v: Decimal,
) -> String {
    let canonical = serde_json::json!({
        "schema_version": bar.schema_version,
        "instrument_id": bar.instrument_id,
        "provider_id": bar.provider_id,
        "venue_mic": bar.venue_mic,
        "granularity": bar.granularity.as_str(),
        "session_date": bar.session_date,
        "open": o.normalize().to_string(),
        "high": h.normalize().to_string(),
        "low": l.normalize().to_string(),
        "close": c.normalize().to_string(),
        "volume": v.normalize().to_string(),
        "currency": bar.currency,
        "bar_timestamp_utc": bar.bar_timestamp_utc,
        "effective_at": bar.effective_at,
        "known_at": bar.known_at,
        "published_at": bar.published_at,
        "is_synthetic": bar.is_synthetic,
    });
    sha256_hex(canonical.to_string().as_bytes()).to_string()
}

/// Validate a raw JSON price bar payload. Never panics; incompatible payloads return
/// `valid = false` with a structured `QuarantineReason` (Q237).
pub fn validate_price_bar_json(
    raw_json: &str,
    expected_schema_version: &str,
) -> BarSchemaValidationResult {
    let value: serde_json::Value = match serde_json::from_str(raw_json) {
        Ok(v) => v,
        Err(err) => {
            return BarSchemaValidationResult {
                valid: false,
                content_hash: None,
                quarantine_reason: Some(QuarantineReason {
                    reason_code: "invalid_json".to_string(),
                    detail: format!("failed to parse JSON: {err}"),
                }),
            };
        }
    };

    let Some(obj) = value.as_object() else {
        return BarSchemaValidationResult {
            valid: false,
            content_hash: None,
            quarantine_reason: Some(QuarantineReason {
                reason_code: "invalid_shape".to_string(),
                detail: "payload must be a JSON object".to_string(),
            }),
        };
    };

    let allowed_keys: HashSet<&str> = [
        "schema_version",
        "instrument_id",
        "provider_id",
        "venue_mic",
        "granularity",
        "session_date",
        "open_str",
        "high_str",
        "low_str",
        "close_str",
        "volume_str",
        "currency",
        "bar_timestamp_utc",
        "effective_at",
        "known_at",
        "published_at",
        "is_synthetic",
        "intraday_justification",
    ]
    .into_iter()
    .collect();

    for key in obj.keys() {
        if !allowed_keys.contains(key.as_str()) {
            return BarSchemaValidationResult {
                valid: false,
                content_hash: None,
                quarantine_reason: Some(QuarantineReason {
                    reason_code: "unexpected_field".to_string(),
                    detail: format!("unexpected field in bar payload: {key}"),
                }),
            };
        }
    }

    let schema_ver = obj
        .get("schema_version")
        .and_then(|v| v.as_str())
        .unwrap_or("");
    if schema_ver != expected_schema_version {
        return BarSchemaValidationResult {
            valid: false,
            content_hash: None,
            quarantine_reason: Some(QuarantineReason {
                reason_code: "schema_version_mismatch".to_string(),
                detail: format!(
                    "expected schema_version {expected_schema_version:?}, got {schema_ver:?}"
                ),
            }),
        };
    }

    let bar: RawPriceBarInput = match serde_json::from_value(value) {
        Ok(b) => b,
        Err(err) => {
            return BarSchemaValidationResult {
                valid: false,
                content_hash: None,
                quarantine_reason: Some(QuarantineReason {
                    reason_code: "missing_or_invalid_field".to_string(),
                    detail: err.to_string(),
                }),
            };
        }
    };

    if let Err(err) = validate_bar_semantics(&bar) {
        let code = match err {
            PriceHistoryError::IntradayJustificationRequired(_) => "intraday_justification_missing",
            PriceHistoryError::InvalidOhlcBounds(_) => "invalid_ohlc_bounds",
            PriceHistoryError::NonPositiveValue { .. } => "non_positive_price",
            PriceHistoryError::NegativeValue { .. } => "negative_volume",
            PriceHistoryError::InvalidDecimal { .. } => "invalid_decimal",
            PriceHistoryError::InvalidDate(_) => "invalid_date",
            _ => "semantic_validation_failed",
        };
        return BarSchemaValidationResult {
            valid: false,
            content_hash: None,
            quarantine_reason: Some(QuarantineReason {
                reason_code: code.to_string(),
                detail: err.to_string(),
            }),
        };
    }

    // Re-parse validated decimals for canonical hashing
    let (Ok(o), Ok(h), Ok(l), Ok(c), Ok(v)) = (
        parse_decimal("open_str", &bar.open_str),
        parse_decimal("high_str", &bar.high_str),
        parse_decimal("low_str", &bar.low_str),
        parse_decimal("close_str", &bar.close_str),
        parse_decimal("volume_str", &bar.volume_str),
    ) else {
        return BarSchemaValidationResult {
            valid: false,
            content_hash: None,
            quarantine_reason: Some(QuarantineReason {
                reason_code: "invalid_decimal".to_string(),
                detail: "failed to parse OHLCV decimals".to_string(),
            }),
        };
    };

    BarSchemaValidationResult {
        valid: true,
        content_hash: Some(canonical_bar_hash(&bar, o, h, l, c, v)),
        quarantine_reason: None,
    }
}

fn validate_bar_semantics(bar: &RawPriceBarInput) -> Result<(), PriceHistoryError> {
    if bar.provider_id.trim().is_empty() {
        return Err(PriceHistoryError::EmptyField("provider_id"));
    }
    if bar.currency.trim().is_empty() {
        return Err(PriceHistoryError::EmptyField("currency"));
    }
    if bar.bar_timestamp_utc.trim().is_empty() {
        return Err(PriceHistoryError::EmptyField("bar_timestamp_utc"));
    }
    chrono::DateTime::parse_from_rfc3339(bar.bar_timestamp_utc.trim())
        .map_err(|_| PriceHistoryError::InvalidDate(bar.bar_timestamp_utc.clone()))?;
    if bar.effective_at.trim().is_empty() {
        return Err(PriceHistoryError::EmptyField("effective_at"));
    }
    if bar.known_at.trim().is_empty() {
        return Err(PriceHistoryError::EmptyField("known_at"));
    }
    let eff_dt = chrono::DateTime::parse_from_rfc3339(bar.effective_at.trim())
        .map_err(|_| PriceHistoryError::InvalidDate(bar.effective_at.clone()))?;
    let known_dt = chrono::DateTime::parse_from_rfc3339(bar.known_at.trim())
        .map_err(|_| PriceHistoryError::InvalidDate(bar.known_at.clone()))?;
    if eff_dt > known_dt {
        return Err(PriceHistoryError::InvalidEffectiveRange {
            from: bar.effective_at.clone(),
            until: bar.known_at.clone(),
        });
    }
    if let Some(ref pub_raw) = bar.published_at {
        let pub_dt = chrono::DateTime::parse_from_rfc3339(pub_raw.trim())
            .map_err(|_| PriceHistoryError::InvalidDate(pub_raw.clone()))?;
        if pub_dt > known_dt {
            return Err(PriceHistoryError::InvalidEffectiveRange {
                from: pub_raw.clone(),
                until: bar.known_at.clone(),
            });
        }
    }
    InstrumentId::parse(&bar.instrument_id)
        .map_err(|e| PriceHistoryError::InvalidInstrumentId(e.to_string()))?;
    VenueMic::parse(&bar.venue_mic)
        .map_err(|e| PriceHistoryError::InvalidVenueMic(e.to_string()))?;
    parse_iso_date(&bar.session_date)?;
    validate_granularity_policy(bar.granularity, bar.intraday_justification.as_deref())?;

    let o = parse_decimal("open_str", &bar.open_str)?;
    let h = parse_decimal("high_str", &bar.high_str)?;
    let l = parse_decimal("low_str", &bar.low_str)?;
    let c = parse_decimal("close_str", &bar.close_str)?;
    let v = parse_decimal("volume_str", &bar.volume_str)?;

    if o <= Decimal::ZERO {
        return Err(PriceHistoryError::NonPositiveValue {
            field: "open_str",
            value: bar.open_str.clone(),
        });
    }
    if h <= Decimal::ZERO {
        return Err(PriceHistoryError::NonPositiveValue {
            field: "high_str",
            value: bar.high_str.clone(),
        });
    }
    if l <= Decimal::ZERO {
        return Err(PriceHistoryError::NonPositiveValue {
            field: "low_str",
            value: bar.low_str.clone(),
        });
    }
    if c <= Decimal::ZERO {
        return Err(PriceHistoryError::NonPositiveValue {
            field: "close_str",
            value: bar.close_str.clone(),
        });
    }
    if v < Decimal::ZERO {
        return Err(PriceHistoryError::NegativeValue {
            field: "volume_str",
            value: bar.volume_str.clone(),
        });
    }
    if h < o || h < c || h < l {
        return Err(PriceHistoryError::InvalidOhlcBounds(format!(
            "high ({h}) must be >= open ({o}), close ({c}), and low ({l})"
        )));
    }
    if l > o || l > c {
        return Err(PriceHistoryError::InvalidOhlcBounds(format!(
            "low ({l}) must be <= open ({o}) and close ({c})"
        )));
    }
    Ok(())
}

/// Compute order-independent canonical SHA-256 hash for an immutable dataset (Q235).
pub fn compute_dataset_content_hash(bar_hashes: &[String]) -> String {
    let mut sorted: Vec<&str> = bar_hashes.iter().map(|s| s.as_str()).collect();
    sorted.sort_unstable();
    let payload = serde_json::json!({
        "bar_count": sorted.len(),
        "bar_hashes": sorted,
    });
    sha256_hex(payload.to_string().as_bytes()).to_string()
}

/// Field-level difference between two conflicting observations (Q214, Q232).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct BarFieldDiff {
    pub field: String,
    pub existing: String,
    pub candidate: String,
}

/// Result of comparing an existing raw bar against a candidate bar (Q214, Q232).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ConflictComparisonResult {
    pub has_conflict: bool,
    pub diffs: Vec<BarFieldDiff>,
}

/// Compare two raw bars sharing `(instrument_id, granularity, session_date, venue_mic)`
/// and report field-level discrepancies without discarding either observation (Q214, Q232).
pub fn detect_bar_conflict(
    existing: &RawPriceBarInput,
    candidate: &RawPriceBarInput,
) -> Result<ConflictComparisonResult, PriceHistoryError> {
    let mut diffs = Vec::new();
    let mut check_dec = |field: &str, a: &str, b: &str| -> Result<(), PriceHistoryError> {
        let da = parse_decimal("field", a)?.normalize();
        let db = parse_decimal("field", b)?.normalize();
        if da != db {
            diffs.push(BarFieldDiff {
                field: field.to_string(),
                existing: da.to_string(),
                candidate: db.to_string(),
            });
        }
        Ok(())
    };

    check_dec("open_str", &existing.open_str, &candidate.open_str)?;
    check_dec("high_str", &existing.high_str, &candidate.high_str)?;
    check_dec("low_str", &existing.low_str, &candidate.low_str)?;
    check_dec("close_str", &existing.close_str, &candidate.close_str)?;
    check_dec("volume_str", &existing.volume_str, &candidate.volume_str)?;

    if existing.currency != candidate.currency {
        diffs.push(BarFieldDiff {
            field: "currency".to_string(),
            existing: existing.currency.clone(),
            candidate: candidate.currency.clone(),
        });
    }
    if existing.bar_timestamp_utc != candidate.bar_timestamp_utc {
        diffs.push(BarFieldDiff {
            field: "bar_timestamp_utc".to_string(),
            existing: existing.bar_timestamp_utc.clone(),
            candidate: candidate.bar_timestamp_utc.clone(),
        });
    }

    Ok(ConflictComparisonResult {
        has_conflict: !diffs.is_empty(),
        diffs,
    })
}

/// Supported corporate action kinds for versioned price adjustments (Q215).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CorporateActionKind {
    Split,
    ReverseSplit,
    CashDividend,
}

/// Corporate action input record (Q215).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CorporateActionInput {
    pub action_kind: CorporateActionKind,
    pub ex_date: String,
    #[serde(default)]
    pub ratio_num_str: Option<String>,
    #[serde(default)]
    pub ratio_den_str: Option<String>,
    #[serde(default)]
    pub cash_amount_str: Option<String>,
}

/// Simple `(session_date, close_str)` entry used for total-return dividend adjustment.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct SessionClose {
    pub session_date: String,
    pub close_str: String,
}

/// Computed adjustment factor for a single session date (Q215).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AdjustmentFactorPoint {
    pub session_date: String,
    pub split_factor_str: String,
    pub total_return_factor_str: String,
}

/// Compute cumulative split and total-return adjustment factors backwards from `basis_date` (Q215).
///
/// Convention:
/// - For a session `d < action.ex_date`:
///   - A 2-for-1 split (`ratio_num=2, ratio_den=1`) divides pre-split prices by `2`
///     (so `split_factor` multiplies by `1/2 = 0.5`).
///   - A 1-for-4 reverse split (`ratio_num=1, ratio_den=4`) multiplies pre-split prices by `4`
///     (`ratio_den / ratio_num`).
///   - A cash dividend `D` on `ex_date` with prior close `P_prev` multiplies total-return factor by
///     `(P_prev - D) / P_prev` (requires `P_prev > D > 0`).
pub fn compute_split_adjustment_factors(
    session_closes: &[SessionClose],
    actions: &[CorporateActionInput],
    basis_date: &str,
) -> Result<Vec<AdjustmentFactorPoint>, PriceHistoryError> {
    let basis = parse_iso_date(basis_date)?;

    let mut closes_by_date: BTreeMap<NaiveDate, Decimal> = BTreeMap::new();
    for sc in session_closes {
        let d = parse_iso_date(&sc.session_date)?;
        let c = parse_decimal("close_str", &sc.close_str)?;
        if c <= Decimal::ZERO {
            return Err(PriceHistoryError::NonPositiveValue {
                field: "close_str",
                value: sc.close_str.clone(),
            });
        }
        if closes_by_date.insert(d, c).is_some() {
            return Err(PriceHistoryError::InvalidDate(format!(
                "duplicate session_date in session_closes: {}",
                sc.session_date
            )));
        }
    }

    // Group validated action multipliers by ex_date (only actions with ex_date <= basis_date)
    let mut split_ratios: BTreeMap<NaiveDate, Decimal> = BTreeMap::new();
    let mut cash_dividends: BTreeMap<NaiveDate, Decimal> = BTreeMap::new();

    for act in actions {
        let ex = parse_iso_date(&act.ex_date)?;
        if ex > basis {
            continue;
        }
        match act.action_kind {
            CorporateActionKind::Split | CorporateActionKind::ReverseSplit => {
                let num_s = act
                    .ratio_num_str
                    .as_deref()
                    .ok_or(PriceHistoryError::EmptyField("ratio_num_str"))?;
                let den_s = act
                    .ratio_den_str
                    .as_deref()
                    .ok_or(PriceHistoryError::EmptyField("ratio_den_str"))?;
                let num = parse_decimal("ratio_num_str", num_s)?;
                let den = parse_decimal("ratio_den_str", den_s)?;
                if num <= Decimal::ZERO {
                    return Err(PriceHistoryError::NonPositiveValue {
                        field: "ratio_num_str",
                        value: num_s.to_string(),
                    });
                }
                if den <= Decimal::ZERO {
                    return Err(PriceHistoryError::NonPositiveValue {
                        field: "ratio_den_str",
                        value: den_s.to_string(),
                    });
                }
                // Price multiplier for dates strictly before ex_date is den / num.
                let mult = den / num;
                *split_ratios.entry(ex).or_insert(Decimal::ONE) *= mult;
            }
            CorporateActionKind::CashDividend => {
                let amt_s = act
                    .cash_amount_str
                    .as_deref()
                    .ok_or(PriceHistoryError::EmptyField("cash_amount_str"))?;
                let amt = parse_decimal("cash_amount_str", amt_s)?;
                if amt <= Decimal::ZERO {
                    return Err(PriceHistoryError::NonPositiveValue {
                        field: "cash_amount_str",
                        value: amt_s.to_string(),
                    });
                }
                *cash_dividends.entry(ex).or_insert(Decimal::ZERO) += amt;
            }
        }
    }

    let ordered_dates: Vec<NaiveDate> = closes_by_date.keys().copied().collect();
    let mut results: Vec<AdjustmentFactorPoint> = Vec::with_capacity(ordered_dates.len());
    let mut cum_split = Decimal::ONE;
    let mut cum_tr = Decimal::ONE;

    // Walk backwards from most recent date, applying every action with ex_date strictly
    // after `d` (and <= prev upper bound) so actions on missing/non-trading dates are never dropped.
    let mut upper_bound: Option<NaiveDate> = None;
    for (idx, &d) in ordered_dates.iter().enumerate().rev() {
        let mut s_step = Decimal::ONE;
        let mut div_step = Decimal::ZERO;
        for (&ex, &s_mult) in split_ratios.iter().rev() {
            if ex > d && upper_bound.is_none_or(|ub| ex <= ub) {
                s_step *= s_mult;
            }
        }
        for (&ex, &amt) in cash_dividends.iter().rev() {
            if ex > d && upper_bound.is_none_or(|ub| ex <= ub) {
                div_step += amt;
            }
        }
        if upper_bound.is_some() {
            cum_split *= s_step;
            cum_tr *= s_step;
            if div_step > Decimal::ZERO
                && let Some(&close_d) = closes_by_date.get(&d)
            {
                if close_d <= div_step {
                    return Err(PriceHistoryError::InvalidOhlcBounds(format!(
                        "cash dividend ({div_step}) must be strictly less than prior close ({close_d}) on {}",
                        d.format("%Y-%m-%d")
                    )));
                }
                let tr_mult = (close_d - div_step) / close_d;
                cum_tr *= tr_mult;
            }
        }
        let _ = idx;
        results.push(AdjustmentFactorPoint {
            session_date: d.format("%Y-%m-%d").to_string(),
            split_factor_str: cum_split.round_dp(12).normalize().to_string(),
            total_return_factor_str: cum_tr.round_dp(12).normalize().to_string(),
        });
        upper_bound = Some(d);
    }

    results.reverse();
    Ok(results)
}

/// Classification for missing/non-standard trading dates (Q216).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum GapKind {
    ExpectedHoliday,
    EarlyClose,
    TradingHalt,
    PreInception,
    MissingUnexplained,
    SyntheticFilled,
}

/// Calendar day status summary passed in from M07a calendar resolver.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CalendarDayExpectation {
    pub date: String,
    /// e.g. "open", "early_close", "closed"
    pub status: String,
}

/// Classified gap record for a single date (Q216).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ClassifiedGap {
    pub date: String,
    pub gap_kind: GapKind,
}

/// Classify gaps across a calendar day range using M07a resolved statuses (Q216).
pub fn classify_price_gaps(
    days: &[CalendarDayExpectation],
    observed_dates: &[String],
    halted_dates: &[String],
    synthetic_dates: &[String],
    inception_date: Option<&str>,
) -> Result<Vec<ClassifiedGap>, PriceHistoryError> {
    let observed: BTreeSet<&str> = observed_dates.iter().map(|s| s.as_str()).collect();
    let halted: BTreeSet<&str> = halted_dates.iter().map(|s| s.as_str()).collect();
    let synthetic: BTreeSet<&str> = synthetic_dates.iter().map(|s| s.as_str()).collect();
    let inception = match inception_date {
        Some(raw) => Some(parse_iso_date(raw)?),
        None => None,
    };

    let mut gaps = Vec::new();
    for day in days {
        let d = parse_iso_date(&day.date)?;
        let d_str = day.date.as_str();
        if synthetic.contains(d_str) {
            gaps.push(ClassifiedGap {
                date: day.date.clone(),
                gap_kind: GapKind::SyntheticFilled,
            });
            continue;
        }
        if let Some(inc) = inception
            && d < inc
            && !observed.contains(d_str)
        {
            gaps.push(ClassifiedGap {
                date: day.date.clone(),
                gap_kind: GapKind::PreInception,
            });
            continue;
        }
        match day.status.as_str() {
            "closed" => {
                if !observed.contains(d_str) {
                    gaps.push(ClassifiedGap {
                        date: day.date.clone(),
                        gap_kind: GapKind::ExpectedHoliday,
                    });
                }
            }
            "early_close" => {
                if observed.contains(d_str) {
                    gaps.push(ClassifiedGap {
                        date: day.date.clone(),
                        gap_kind: GapKind::EarlyClose,
                    });
                } else if halted.contains(d_str) {
                    gaps.push(ClassifiedGap {
                        date: day.date.clone(),
                        gap_kind: GapKind::TradingHalt,
                    });
                } else {
                    gaps.push(ClassifiedGap {
                        date: day.date.clone(),
                        gap_kind: GapKind::MissingUnexplained,
                    });
                }
            }
            "open" => {
                if !observed.contains(d_str) {
                    let kind = if halted.contains(d_str) {
                        GapKind::TradingHalt
                    } else {
                        GapKind::MissingUnexplained
                    };
                    gaps.push(ClassifiedGap {
                        date: day.date.clone(),
                        gap_kind: kind,
                    });
                }
            }
            other => {
                return Err(PriceHistoryError::InvalidDate(format!(
                    "unknown calendar day status {other:?} for {}",
                    day.date
                )));
            }
        }
    }
    Ok(gaps)
}

/// Dated proxy link mapping an instrument to a historical proxy instrument (Q217).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct ProxyLinkInput {
    pub proxy_link_id: String,
    pub instrument_id: String,
    pub proxy_instrument_id: String,
    pub effective_from: String,
    pub effective_until: String,
    pub scale_factor_str: String,
}

/// Validate proxy links for non-overlap per instrument, positive scale factor,
/// valid date range, and absence of cycles in the proxy graph (Q217).
pub fn validate_proxy_links(links: &[ProxyLinkInput]) -> Result<(), PriceHistoryError> {
    let mut by_inst: HashMap<&str, Vec<(&ProxyLinkInput, NaiveDate, NaiveDate)>> = HashMap::new();
    let mut edges: HashMap<&str, Vec<&str>> = HashMap::new();

    for link in links {
        if link.proxy_link_id.trim().is_empty() {
            return Err(PriceHistoryError::EmptyField("proxy_link_id"));
        }
        let from = parse_iso_date(&link.effective_from)?;
        let until = parse_iso_date(&link.effective_until)?;
        if until <= from {
            return Err(PriceHistoryError::InvalidEffectiveRange {
                from: link.effective_from.clone(),
                until: link.effective_until.clone(),
            });
        }
        let scale = parse_decimal("scale_factor_str", &link.scale_factor_str)?;
        if scale <= Decimal::ZERO {
            return Err(PriceHistoryError::NonPositiveValue {
                field: "scale_factor_str",
                value: link.scale_factor_str.clone(),
            });
        }
        if link.instrument_id == link.proxy_instrument_id {
            return Err(PriceHistoryError::ProxyCycleDetected(vec![
                link.instrument_id.clone(),
                link.proxy_instrument_id.clone(),
            ]));
        }
        by_inst
            .entry(link.instrument_id.as_str())
            .or_default()
            .push((link, from, until));
        edges
            .entry(link.instrument_id.as_str())
            .or_default()
            .push(link.proxy_instrument_id.as_str());
    }

    // Check non-overlapping windows per instrument
    for (inst, mut windows) in by_inst {
        windows.sort_by_key(|(_, from, until)| (*from, *until));
        for pair in windows.windows(2) {
            let (first, _, first_until) = pair[0];
            let (second, second_from, _) = pair[1];
            if second_from < first_until {
                return Err(PriceHistoryError::OverlappingProxyLink {
                    instrument_id: inst.to_string(),
                    first_link_id: first.proxy_link_id.clone(),
                    second_link_id: second.proxy_link_id.clone(),
                });
            }
        }
    }

    // DFS cycle detection across the proxy graph
    let mut visited: HashSet<&str> = HashSet::new();
    let mut stack: Vec<&str> = Vec::new();
    let mut in_stack: HashSet<&str> = HashSet::new();

    fn dfs<'a>(
        node: &'a str,
        edges: &HashMap<&'a str, Vec<&'a str>>,
        visited: &mut HashSet<&'a str>,
        stack: &mut Vec<&'a str>,
        in_stack: &mut HashSet<&'a str>,
    ) -> Result<(), PriceHistoryError> {
        if in_stack.contains(node) {
            let start = stack.iter().position(|&n| n == node).unwrap_or(0);
            let mut cycle: Vec<String> = stack[start..].iter().map(|&s| s.to_string()).collect();
            cycle.push(node.to_string());
            return Err(PriceHistoryError::ProxyCycleDetected(cycle));
        }
        if visited.contains(node) {
            return Ok(());
        }
        in_stack.insert(node);
        stack.push(node);
        if let Some(neighbors) = edges.get(node) {
            for &next in neighbors {
                dfs(next, edges, visited, stack, in_stack)?;
            }
        }
        stack.pop();
        in_stack.remove(node);
        visited.insert(node);
        Ok(())
    }

    let mut nodes: Vec<&str> = edges.keys().copied().collect();
    nodes.sort_unstable();
    for node in nodes {
        dfs(node, &edges, &mut visited, &mut stack, &mut in_stack)?;
    }

    Ok(())
}

/// Retention & export policy input (Q238).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RetentionPolicyInput {
    #[serde(default)]
    pub retention_limit_days: Option<i64>,
    pub export_allowed: bool,
    pub redistribution_allowed: bool,
}

/// Requested data access kind for retention enforcement (Q238).
#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum RetentionRequestKind {
    Read,
    Export,
    Redistribute,
}

/// Decision returned by fail-closed retention evaluator (Q238).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct RetentionDecision {
    pub allowed: bool,
    pub reason: String,
}

/// Evaluate retention and export rights fail-closed against an explicit reference date (Q238).
pub fn evaluate_retention_policy(
    policy: &RetentionPolicyInput,
    as_of_date: &str,
    session_date: &str,
    request_kind: RetentionRequestKind,
) -> Result<RetentionDecision, PriceHistoryError> {
    let as_of = parse_iso_date(as_of_date)?;
    let sess = parse_iso_date(session_date)?;

    if let Some(limit) = policy.retention_limit_days {
        if limit <= 0 {
            return Err(PriceHistoryError::InvalidRetentionPolicy(
                "retention_limit_days must be > 0".to_string(),
            ));
        }
        let age_days = (as_of - sess).num_days();
        if age_days > limit {
            return Ok(RetentionDecision {
                allowed: false,
                reason: format!(
                    "session_date {session_date} is {age_days} days old, exceeding retention_limit_days={limit}"
                ),
            });
        }
    }

    match request_kind {
        RetentionRequestKind::Read => Ok(RetentionDecision {
            allowed: true,
            reason: "read permitted within retention policy".to_string(),
        }),
        RetentionRequestKind::Export => {
            if policy.export_allowed {
                Ok(RetentionDecision {
                    allowed: true,
                    reason: "export permitted by retention policy".to_string(),
                })
            } else {
                Ok(RetentionDecision {
                    allowed: false,
                    reason: "export disallowed by provider retention policy".to_string(),
                })
            }
        }
        RetentionRequestKind::Redistribute => {
            if policy.redistribution_allowed {
                Ok(RetentionDecision {
                    allowed: true,
                    reason: "redistribution permitted by retention policy".to_string(),
                })
            } else {
                Ok(RetentionDecision {
                    allowed: false,
                    reason: "redistribution disallowed by provider retention policy".to_string(),
                })
            }
        }
    }
}

/// Transport & polling recommendation from adaptive source health evaluation (Q213).
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct AdaptivePollDecision {
    /// "stream" | "polling" | "outage_backoff"
    pub mode: String,
    pub next_interval_seconds: u64,
    pub reason: String,
}

/// Compute adaptive transport & polling interval from M04b source health state (Q213).
pub fn compute_adaptive_poll_interval(
    health_status: &str,
    consecutive_failures: u32,
    base_seconds: u64,
    max_seconds: u64,
) -> Result<AdaptivePollDecision, PriceHistoryError> {
    if base_seconds == 0 || max_seconds < base_seconds {
        return Err(PriceHistoryError::InvalidPollConfig(format!(
            "expected 0 < base_seconds ({base_seconds}) <= max_seconds ({max_seconds})"
        )));
    }
    let decision = match health_status {
        "healthy" if consecutive_failures == 0 => AdaptivePollDecision {
            mode: "stream".to_string(),
            next_interval_seconds: base_seconds,
            reason: "source healthy; streaming with baseline fallback".to_string(),
        },
        "healthy" | "degraded" => {
            let exp = consecutive_failures.min(10);
            let factor = 1u64 << exp;
            let interval = base_seconds.saturating_mul(factor).min(max_seconds);
            AdaptivePollDecision {
                mode: "polling".to_string(),
                next_interval_seconds: interval,
                reason: format!("source {health_status}; adaptive polling backoff"),
            }
        }
        "outage" | "paused" => AdaptivePollDecision {
            mode: "outage_backoff".to_string(),
            next_interval_seconds: max_seconds,
            reason: format!("source in {health_status}; capped outage backoff"),
        },
        other => {
            return Ok(AdaptivePollDecision {
                mode: "outage_backoff".to_string(),
                next_interval_seconds: max_seconds,
                reason: format!(
                    "unknown source health state {other:?}; failing closed to max backoff"
                ),
            });
        }
    };
    Ok(decision)
}

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    fn sample_bar() -> RawPriceBarInput {
        RawPriceBarInput {
            schema_version: PRICE_BAR_SCHEMA_VERSION.to_string(),
            instrument_id: "inst_synth_eq".to_string(),
            provider_id: "synth_prov_a".to_string(),
            venue_mic: "XNYS".to_string(),
            granularity: BarGranularity::Daily,
            session_date: "2024-05-24".to_string(),
            open_str: "100.00".to_string(),
            high_str: "105.00".to_string(),
            low_str: "99.50".to_string(),
            close_str: "104.00".to_string(),
            volume_str: "1000".to_string(),
            currency: "USD".to_string(),
            bar_timestamp_utc: "2024-05-24T20:00:00Z".to_string(),
            effective_at: "2024-05-24T20:00:00Z".to_string(),
            known_at: "2024-05-24T20:05:00Z".to_string(),
            published_at: Some("2024-05-24T20:01:00Z".to_string()),
            is_synthetic: true,
            intraday_justification: None,
        }
    }

    #[test]
    fn valid_bar_passes_schema_validation() -> Result<(), Box<dyn std::error::Error>> {
        let json = serde_json::to_string(&sample_bar())?;
        let res = validate_price_bar_json(&json, PRICE_BAR_SCHEMA_VERSION);
        assert!(res.valid, "expected valid: {res:?}");
        assert!(res.content_hash.is_some());
        assert!(res.quarantine_reason.is_none());
        Ok(())
    }

    #[test]
    fn incompatible_schema_and_unexpected_field_are_quarantined()
    -> Result<(), Box<dyn std::error::Error>> {
        let bad_ver = serde_json::json!({ "schema_version": "9.9" }).to_string();
        let res = validate_price_bar_json(&bad_ver, PRICE_BAR_SCHEMA_VERSION);
        assert!(!res.valid);
        assert_eq!(
            res.quarantine_reason
                .as_ref()
                .map(|r| r.reason_code.as_str()),
            Some("schema_version_mismatch")
        );

        let mut val: serde_json::Value = serde_json::to_value(sample_bar())?;
        if let Some(obj) = val.as_object_mut() {
            obj.insert("surprise".to_string(), serde_json::json!(123));
        } else {
            return Err("expected JSON object".into());
        }
        let res2 = validate_price_bar_json(&val.to_string(), PRICE_BAR_SCHEMA_VERSION);
        assert!(!res2.valid);
        assert_eq!(
            res2.quarantine_reason
                .as_ref()
                .map(|r| r.reason_code.as_str()),
            Some("unexpected_field")
        );
        Ok(())
    }

    #[test]
    fn intraday_granularity_requires_justification() -> Result<(), Box<dyn std::error::Error>> {
        let mut bar = sample_bar();
        bar.granularity = BarGranularity::Minute5;
        let json = serde_json::to_string(&bar)?;
        let res = validate_price_bar_json(&json, PRICE_BAR_SCHEMA_VERSION);
        assert!(!res.valid);
        assert_eq!(
            res.quarantine_reason
                .as_ref()
                .map(|r| r.reason_code.as_str()),
            Some("intraday_justification_missing")
        );
        bar.intraday_justification = Some("intraday liquidity study".to_string());
        let json2 = serde_json::to_string(&bar)?;
        assert!(validate_price_bar_json(&json2, PRICE_BAR_SCHEMA_VERSION).valid);
        Ok(())
    }

    #[test]
    fn invalid_ohlc_bounds_are_quarantined() -> Result<(), Box<dyn std::error::Error>> {
        let mut bar = sample_bar();
        bar.high_str = "98.00".to_string();
        let json = serde_json::to_string(&bar)?;
        let res = validate_price_bar_json(&json, PRICE_BAR_SCHEMA_VERSION);
        assert!(!res.valid);
        assert_eq!(
            res.quarantine_reason
                .as_ref()
                .map(|r| r.reason_code.as_str()),
            Some("invalid_ohlc_bounds")
        );
        Ok(())
    }

    #[test]
    fn split_and_dividend_adjustment_factors_match_exact_decimal()
    -> Result<(), Box<dyn std::error::Error>> {
        let closes = vec![
            SessionClose {
                session_date: "2024-05-23".into(),
                close_str: "200.00".into(),
            },
            SessionClose {
                session_date: "2024-05-24".into(),
                close_str: "100.00".into(),
            },
            SessionClose {
                session_date: "2024-05-28".into(),
                close_str: "102.00".into(),
            },
        ];
        let actions = vec![
            CorporateActionInput {
                action_kind: CorporateActionKind::Split,
                ex_date: "2024-05-24".into(),
                ratio_num_str: Some("2".into()),
                ratio_den_str: Some("1".into()),
                cash_amount_str: None,
            },
            CorporateActionInput {
                action_kind: CorporateActionKind::CashDividend,
                ex_date: "2024-05-28".into(),
                ratio_num_str: None,
                ratio_den_str: None,
                cash_amount_str: Some("1.00".into()),
            },
        ];
        let factors = compute_split_adjustment_factors(&closes, &actions, "2024-05-28")?;
        assert_eq!(factors.len(), 3);
        assert_eq!(factors[0].split_factor_str, "0.5");
        assert_eq!(factors[1].split_factor_str, "1");
        assert_eq!(factors[2].split_factor_str, "1");
        // Total return on 2024-05-24 = (100 - 1) / 100 = 0.99
        assert_eq!(factors[1].total_return_factor_str, "0.99");
        // Total return on 2024-05-23 = 0.99 * 0.5 = 0.495
        assert_eq!(factors[0].total_return_factor_str, "0.495");
        Ok(())
    }

    #[test]
    fn conflict_detection_reports_field_diffs() -> Result<(), Box<dyn std::error::Error>> {
        let a = sample_bar();
        let mut b = sample_bar();
        b.provider_id = "synth_prov_b".into();
        b.close_str = "104.25".into();
        let res = detect_bar_conflict(&a, &b)?;
        assert!(res.has_conflict);
        assert_eq!(res.diffs.len(), 1);
        assert_eq!(res.diffs[0].field, "close_str");
        Ok(())
    }

    #[test]
    fn gap_classification_distinguishes_holiday_early_halt_missing_synthetic()
    -> Result<(), Box<dyn std::error::Error>> {
        let days = vec![
            CalendarDayExpectation {
                date: "2024-05-22".into(),
                status: "open".into(),
            },
            CalendarDayExpectation {
                date: "2024-05-23".into(),
                status: "open".into(),
            },
            CalendarDayExpectation {
                date: "2024-05-24".into(),
                status: "early_close".into(),
            },
            CalendarDayExpectation {
                date: "2024-05-27".into(),
                status: "closed".into(),
            },
            CalendarDayExpectation {
                date: "2024-05-28".into(),
                status: "open".into(),
            },
        ];
        let gaps = classify_price_gaps(
            &days,
            &["2024-05-24".into()],
            &["2024-05-23".into()],
            &["2024-05-28".into()],
            None,
        )?;
        assert_eq!(gaps[0].gap_kind, GapKind::MissingUnexplained);
        assert_eq!(gaps[1].gap_kind, GapKind::TradingHalt);
        assert_eq!(gaps[2].gap_kind, GapKind::EarlyClose);
        assert_eq!(gaps[3].gap_kind, GapKind::ExpectedHoliday);
        assert_eq!(gaps[4].gap_kind, GapKind::SyntheticFilled);
        Ok(())
    }

    #[test]
    fn proxy_cycle_and_overlap_are_rejected() {
        let cycle = vec![
            ProxyLinkInput {
                proxy_link_id: "l1".into(),
                instrument_id: "A".into(),
                proxy_instrument_id: "B".into(),
                effective_from: "2020-01-01".into(),
                effective_until: "2021-01-01".into(),
                scale_factor_str: "1".into(),
            },
            ProxyLinkInput {
                proxy_link_id: "l2".into(),
                instrument_id: "B".into(),
                proxy_instrument_id: "A".into(),
                effective_from: "2020-01-01".into(),
                effective_until: "2021-01-01".into(),
                scale_factor_str: "1".into(),
            },
        ];
        assert!(matches!(
            validate_proxy_links(&cycle),
            Err(PriceHistoryError::ProxyCycleDetected(_))
        ));

        let overlap = vec![
            ProxyLinkInput {
                proxy_link_id: "l1".into(),
                instrument_id: "A".into(),
                proxy_instrument_id: "B".into(),
                effective_from: "2020-01-01".into(),
                effective_until: "2021-06-01".into(),
                scale_factor_str: "1".into(),
            },
            ProxyLinkInput {
                proxy_link_id: "l2".into(),
                instrument_id: "A".into(),
                proxy_instrument_id: "C".into(),
                effective_from: "2021-01-01".into(),
                effective_until: "2022-01-01".into(),
                scale_factor_str: "1".into(),
            },
        ];
        assert!(matches!(
            validate_proxy_links(&overlap),
            Err(PriceHistoryError::OverlappingProxyLink { .. })
        ));
    }

    #[test]
    fn retention_policy_fails_closed() -> Result<(), Box<dyn std::error::Error>> {
        let policy = RetentionPolicyInput {
            retention_limit_days: Some(30),
            export_allowed: false,
            redistribution_allowed: false,
        };
        assert!(
            !evaluate_retention_policy(
                &policy,
                "2024-06-01",
                "2024-04-01",
                RetentionRequestKind::Read
            )?
            .allowed
        );
        assert!(
            evaluate_retention_policy(
                &policy,
                "2024-06-01",
                "2024-05-20",
                RetentionRequestKind::Read
            )?
            .allowed
        );
        assert!(
            !evaluate_retention_policy(
                &policy,
                "2024-06-01",
                "2024-05-20",
                RetentionRequestKind::Export
            )?
            .allowed
        );
        assert!(
            !evaluate_retention_policy(
                &policy,
                "2024-06-01",
                "2024-05-20",
                RetentionRequestKind::Redistribute
            )?
            .allowed
        );
        Ok(())
    }

    #[test]
    fn adaptive_poll_interval_scales_and_caps() -> Result<(), Box<dyn std::error::Error>> {
        let d0 = compute_adaptive_poll_interval("healthy", 0, 10, 120)?;
        assert_eq!(d0.mode, "stream");
        assert_eq!(d0.next_interval_seconds, 10);

        let d1 = compute_adaptive_poll_interval("degraded", 2, 10, 120)?;
        assert_eq!(d1.mode, "polling");
        assert_eq!(d1.next_interval_seconds, 40);

        let d2 = compute_adaptive_poll_interval("outage", 5, 10, 120)?;
        assert_eq!(d2.mode, "outage_backoff");
        assert_eq!(d2.next_interval_seconds, 120);
        Ok(())
    }

    proptest! {
        #[test]
        fn dataset_content_hash_is_order_independent(mut hashes in prop::collection::vec("[a-f0-9]{8}", 0..20)) {
            let h1 = compute_dataset_content_hash(&hashes);
            hashes.reverse();
            let h2 = compute_dataset_content_hash(&hashes);
            prop_assert_eq!(h1, h2);
        }
    }
}
