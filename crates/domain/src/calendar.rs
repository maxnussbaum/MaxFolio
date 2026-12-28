//! Pure, deterministic, tiered calendar resolution engine (Q229, Q230).
//!
//! Supports declarative TOML/JSON calendar packs, optional Python adapter pass-through layers,
//! multi-session windows (`pre_market`, `regular`, `after_hours`, `auction`, `extended`),
//! intraday settlement cutoffs, and strict fail-closed resolution when uncovered.

use std::collections::BTreeMap;
use std::fmt;

use chrono::{Datelike, NaiveDate, Weekday};
use serde::{Deserialize, Serialize};

use crate::clock::Timestamp;
use crate::identity::{ContentHash, InstrumentId, sha256_hex};
use crate::instrument::{CalendarBinding, validate_calendar_id};
use crate::rule_pack::RulePackFormat;

/// Semantic role of a calendar layer.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CalendarKind {
    Trading,
    Settlement,
    Bank,
    ExceptionalOverride,
}

/// Explicit resolution precedence tier (lower discriminant = higher priority).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CalendarTierKind {
    /// Tier 1: ad-hoc/exceptional TOML/JSON overrides (emergency closures, special hours).
    ExceptionalOverride = 0,
    /// Tier 2: pinned declarative TOML/JSON calendar packs checked into the repo or persisted.
    DeclarativePack = 1,
    /// Tier 3: normalized slice supplied by an optional Python adapter (`pandas_market_calendars` / `exchange_calendars`).
    PythonAdapter = 2,
}

/// Whole-day market/settlement/bank status.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum DayStatus {
    Open,
    EarlyClose,
    Holiday,
    Weekend,
    ExceptionalClosure,
}

/// Session granularity inside a trading day (supports multi-session and split days).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum SessionKind {
    PreMarket,
    Regular,
    AfterHours,
    Auction,
    Extended,
}

/// One UTC session window within a calendar day.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SessionWindow {
    pub kind: SessionKind,
    pub open_utc: Timestamp,
    pub close_utc: Timestamp,
}

impl SessionWindow {
    pub fn validate(&self, date: &str) -> Result<(), CalendarError> {
        if self.open_utc >= self.close_utc {
            return Err(CalendarError::InvalidSessionWindow {
                date: date.to_owned(),
                detail: format!(
                    "open_utc {} must be before close_utc {}",
                    self.open_utc.to_rfc3339(),
                    self.close_utc.to_rfc3339()
                ),
            });
        }
        Ok(())
    }
}

/// Single day entry inside a [`CalendarLayer`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CalendarDayEntry {
    pub status: DayStatus,
    #[serde(default)]
    pub sessions: Vec<SessionWindow>,
    #[serde(default)]
    pub settlement_cutoff_utc: Option<Timestamp>,
    #[serde(default)]
    pub reason: Option<String>,
}

impl CalendarDayEntry {
    pub fn validate(&self, date: &str) -> Result<(), CalendarError> {
        parse_iso_date(date)?;
        let is_closed = matches!(
            self.status,
            DayStatus::Holiday | DayStatus::Weekend | DayStatus::ExceptionalClosure
        );
        if is_closed && !self.sessions.is_empty() {
            return Err(CalendarError::InvalidSessionWindow {
                date: date.to_owned(),
                detail: "closed day status must not contain trading sessions".to_owned(),
            });
        }
        for window in &self.sessions {
            window.validate(date)?;
        }
        // Reject overlapping windows of the same kind, or across core intraday phases.
        let is_core_phase = |k: SessionKind| {
            matches!(
                k,
                SessionKind::PreMarket | SessionKind::Regular | SessionKind::AfterHours
            )
        };
        for (i, a) in self.sessions.iter().enumerate() {
            for b in self.sessions.iter().skip(i + 1) {
                let conflicting_kind =
                    a.kind == b.kind || (is_core_phase(a.kind) && is_core_phase(b.kind));
                if conflicting_kind && a.open_utc < b.close_utc && b.open_utc < a.close_utc {
                    return Err(CalendarError::InvalidSessionWindow {
                        date: date.to_owned(),
                        detail: format!("overlapping sessions {:?} and {:?}", a.kind, b.kind),
                    });
                }
            }
        }
        Ok(())
    }
}

/// Raw declarative calendar pack envelope (TOML/JSON).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CalendarLayerInput {
    pub schema_version: String,
    pub calendar_id: String,
    pub calendar_kind: CalendarKind,
    pub tier: CalendarTierKind,
    pub tier_id: String,
    pub timezone: String,
    pub effective_from: String,
    pub effective_until: String,
    pub provenance_source: String,
    #[serde(default)]
    pub declared_content_hash: Option<ContentHash>,
    pub days: BTreeMap<String, CalendarDayEntry>,
}

/// Validated, hash-pinned canonical calendar layer passed into the tiered resolver.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CalendarLayer {
    pub schema_version: String,
    pub calendar_id: String,
    pub calendar_kind: CalendarKind,
    pub tier: CalendarTierKind,
    pub tier_id: String,
    pub timezone: String,
    pub effective_from: String,
    pub effective_until: String,
    pub provenance_source: String,
    pub content_hash: ContentHash,
    pub days: BTreeMap<String, CalendarDayEntry>,
}

/// Resolved calendar day with full tier provenance and convenience regular-session accessors.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct ResolvedDay {
    pub date: String,
    pub calendar_id: String,
    pub calendar_kind: CalendarKind,
    pub status: DayStatus,
    pub sessions: Vec<SessionWindow>,
    pub regular_open_utc: Option<Timestamp>,
    pub regular_close_utc: Option<Timestamp>,
    pub settlement_cutoff_utc: Option<Timestamp>,
    pub is_trading_day: bool,
    pub is_early_close: bool,
    pub is_settlement_day: bool,
    pub is_bank_day: bool,
    pub winning_tier: CalendarTierKind,
    pub winning_tier_id: String,
    pub winning_source_hash: ContentHash,
    pub reason: Option<String>,
}

/// Combined trading, settlement, and bank calendar resolution for one instrument on one date.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct InstrumentDayContext {
    pub instrument_id: InstrumentId,
    pub date: String,
    pub settlement_cycle_days: u8,
    pub default_settlement_cutoff_local: Option<String>,
    pub timezone: String,
    pub trading: ResolvedDay,
    pub settlement: ResolvedDay,
    pub bank: ResolvedDay,
}

/// Result of deterministic `T+N` settlement-date arithmetic over settlement calendar layers.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SettlementDateResult {
    pub trade_date: String,
    pub settlement_date: String,
    pub settlement_cycle_days: u8,
    pub settlement_calendar_id: String,
    pub skipped_settlement_holidays: Vec<String>,
    pub skipped_weekends: Vec<String>,
    pub winning_tier_ids: Vec<String>,
    pub snapshot_hash: ContentHash,
}

/// Unified configurable event calendar categories (Q230).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum UnifiedEventKind {
    MacroRelease,
    DividendExDate,
    DividendPayDate,
    CorporateAction,
    RebalanceWindow,
    TradingHalt,
    ExchangeEarlyClose,
    SettlementHoliday,
    BankHoliday,
    Custom,
}

/// Errors returned by calendar parsing, validation, or tiered resolution.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum CalendarError {
    ParseError(String),
    UnsupportedSchemaVersion(String),
    InvalidCalendarId(String),
    InvalidDate(String),
    InvalidDateRange {
        from: String,
        until: String,
    },
    EmptyField(&'static str),
    ContentHashMismatch {
        expected: String,
        actual: String,
    },
    InvalidSessionWindow {
        date: String,
        detail: String,
    },
    NoCoverage {
        calendar_id: String,
        calendar_kind: CalendarKind,
        date: String,
    },
    AmbiguousCalendarLayer {
        calendar_id: String,
        calendar_kind: CalendarKind,
        date: String,
        first_tier_id: String,
        second_tier_id: String,
    },
    MaxSearchExceeded {
        calendar_id: String,
        start_date: String,
    },
}

impl fmt::Display for CalendarError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::ParseError(msg) => write!(f, "failed to parse calendar layer: {msg}"),
            Self::UnsupportedSchemaVersion(v) => {
                write!(f, "unsupported calendar schema_version: {v:?}")
            }
            Self::InvalidCalendarId(id) => write!(f, "invalid calendar_id: {id:?}"),
            Self::InvalidDate(d) => write!(f, "invalid ISO date (expected YYYY-MM-DD): {d:?}"),
            Self::InvalidDateRange { from, until } => {
                write!(
                    f,
                    "invalid date range: effective_until {until} precedes effective_from {from}"
                )
            }
            Self::EmptyField(field) => write!(f, "calendar field {field} must be non-empty"),
            Self::ContentHashMismatch { expected, actual } => write!(
                f,
                "calendar content hash mismatch: declared={expected}, computed={actual}"
            ),
            Self::InvalidSessionWindow { date, detail } => {
                write!(f, "invalid session window on {date}: {detail}")
            }
            Self::NoCoverage {
                calendar_id,
                calendar_kind,
                date,
            } => write!(
                f,
                "no calendar tier covers {calendar_id} ({calendar_kind:?}) on {date}"
            ),
            Self::AmbiguousCalendarLayer {
                calendar_id,
                calendar_kind,
                date,
                first_tier_id,
                second_tier_id,
            } => write!(
                f,
                "conflicting same-tier calendar layers for {calendar_id} ({calendar_kind:?}) on {date}: {first_tier_id} vs {second_tier_id}"
            ),
            Self::MaxSearchExceeded {
                calendar_id,
                start_date,
            } => write!(
                f,
                "exceeded max search horizon resolving settlement date for {calendar_id} from {start_date}"
            ),
        }
    }
}

impl std::error::Error for CalendarError {}

fn parse_iso_date(raw: &str) -> Result<NaiveDate, CalendarError> {
    let b = raw.as_bytes();
    if b.len() != 10
        || !b[0..4].iter().all(u8::is_ascii_digit)
        || b[4] != b'-'
        || !b[5..7].iter().all(u8::is_ascii_digit)
        || b[7] != b'-'
        || !b[8..10].iter().all(u8::is_ascii_digit)
    {
        return Err(CalendarError::InvalidDate(raw.to_owned()));
    }
    NaiveDate::parse_from_str(raw, "%Y-%m-%d")
        .map_err(|_| CalendarError::InvalidDate(raw.to_owned()))
}

fn format_iso_date(date: NaiveDate) -> String {
    date.format("%Y-%m-%d").to_string()
}

/// Computes the canonical SHA-256 hash over a calendar layer's deterministic payload.
pub fn compute_calendar_layer_hash(
    input: &CalendarLayerInput,
) -> Result<ContentHash, CalendarError> {
    let canonical = serde_json::json!({
        "schema_version": input.schema_version,
        "calendar_id": input.calendar_id,
        "calendar_kind": input.calendar_kind,
        "tier": input.tier,
        "tier_id": input.tier_id,
        "timezone": input.timezone,
        "effective_from": input.effective_from,
        "effective_until": input.effective_until,
        "provenance_source": input.provenance_source,
        "days": input.days,
    });
    let bytes =
        serde_json::to_vec(&canonical).map_err(|err| CalendarError::ParseError(err.to_string()))?;
    Ok(sha256_hex(&bytes))
}

/// Validates a [`CalendarLayerInput`] and promotes it into a hash-pinned [`CalendarLayer`].
pub fn validate_calendar_layer_input(
    input: CalendarLayerInput,
) -> Result<CalendarLayer, CalendarError> {
    if input.schema_version != "1" {
        return Err(CalendarError::UnsupportedSchemaVersion(
            input.schema_version,
        ));
    }
    validate_calendar_id(&input.calendar_id)
        .map_err(|_| CalendarError::InvalidCalendarId(input.calendar_id.clone()))?;
    if input.tier_id.trim().is_empty() {
        return Err(CalendarError::EmptyField("tier_id"));
    }
    if input.timezone.trim().is_empty() {
        return Err(CalendarError::EmptyField("timezone"));
    }
    if input.provenance_source.trim().is_empty() {
        return Err(CalendarError::EmptyField("provenance_source"));
    }
    let from = parse_iso_date(&input.effective_from)?;
    let until = parse_iso_date(&input.effective_until)?;
    if until < from {
        return Err(CalendarError::InvalidDateRange {
            from: input.effective_from,
            until: input.effective_until,
        });
    }
    for (date_key, entry) in &input.days {
        let parsed = parse_iso_date(date_key)?;
        if parsed < from || parsed > until {
            return Err(CalendarError::InvalidDateRange {
                from: input.effective_from.clone(),
                until: date_key.clone(),
            });
        }
        entry.validate(date_key)?;
    }

    let computed = compute_calendar_layer_hash(&input)?;
    if let Some(declared) = &input.declared_content_hash
        && declared != &computed
    {
        return Err(CalendarError::ContentHashMismatch {
            expected: declared.as_str().to_owned(),
            actual: computed.as_str().to_owned(),
        });
    }

    Ok(CalendarLayer {
        schema_version: input.schema_version,
        calendar_id: input.calendar_id,
        calendar_kind: input.calendar_kind,
        tier: input.tier,
        tier_id: input.tier_id,
        timezone: input.timezone,
        effective_from: input.effective_from,
        effective_until: input.effective_until,
        provenance_source: input.provenance_source,
        content_hash: computed,
        days: input.days,
    })
}

/// Parses and validates a declarative TOML or JSON calendar layer strictly in memory.
pub fn parse_calendar_layer(
    raw: &str,
    format: RulePackFormat,
) -> Result<CalendarLayer, CalendarError> {
    let input: CalendarLayerInput = match format {
        RulePackFormat::Toml => {
            toml::from_str(raw).map_err(|err| CalendarError::ParseError(err.to_string()))?
        }
        RulePackFormat::Json => {
            serde_json::from_str(raw).map_err(|err| CalendarError::ParseError(err.to_string()))?
        }
    };
    validate_calendar_layer_input(input)
}

/// Resolves a single `(calendar_id, calendar_kind, date)` across explicit tiers:
/// `ExceptionalOverride` > `DeclarativePack` > `PythonAdapter`.
/// Tie-breaks deterministically by `(tier_id, content_hash)`. Fails closed if uncovered.
pub fn resolve_day(
    layers: &[CalendarLayer],
    calendar_id: &str,
    calendar_kind: CalendarKind,
    date: &str,
) -> Result<ResolvedDay, CalendarError> {
    let parsed_date = parse_iso_date(date)?;
    let mut candidates: Vec<(&CalendarLayer, &CalendarDayEntry)> = Vec::new();

    for layer in layers {
        if layer.calendar_id != calendar_id {
            continue;
        }
        // An ExceptionalOverride layer may override any matching calendar_id regardless of kind.
        let kind_matches = layer.tier == CalendarTierKind::ExceptionalOverride
            || layer.calendar_kind == calendar_kind;
        if !kind_matches {
            continue;
        }
        let from = parse_iso_date(&layer.effective_from)?;
        let until = parse_iso_date(&layer.effective_until)?;
        if parsed_date < from || parsed_date > until {
            continue;
        }
        if let Some(entry) = layer.days.get(date) {
            candidates.push((layer, entry));
        }
    }

    candidates.sort_by(|(a, _), (b, _)| {
        a.tier
            .cmp(&b.tier)
            .then_with(|| a.tier_id.cmp(&b.tier_id))
            .then_with(|| a.content_hash.cmp(&b.content_hash))
    });

    let Some((winner, entry)) = candidates.first().copied() else {
        return Err(CalendarError::NoCoverage {
            calendar_id: calendar_id.to_owned(),
            calendar_kind,
            date: date.to_owned(),
        });
    };

    for (other, other_entry) in candidates.iter().skip(1) {
        if other.tier != winner.tier {
            break;
        }
        if *other_entry != entry {
            return Err(CalendarError::AmbiguousCalendarLayer {
                calendar_id: calendar_id.to_owned(),
                calendar_kind,
                date: date.to_owned(),
                first_tier_id: winner.tier_id.clone(),
                second_tier_id: other.tier_id.clone(),
            });
        }
    }

    let regular = entry
        .sessions
        .iter()
        .find(|s| s.kind == SessionKind::Regular);
    let is_open_status = matches!(entry.status, DayStatus::Open | DayStatus::EarlyClose);

    Ok(ResolvedDay {
        date: date.to_owned(),
        calendar_id: calendar_id.to_owned(),
        calendar_kind,
        status: entry.status,
        sessions: entry.sessions.clone(),
        regular_open_utc: regular.map(|s| s.open_utc),
        regular_close_utc: regular.map(|s| s.close_utc),
        settlement_cutoff_utc: entry.settlement_cutoff_utc,
        is_trading_day: calendar_kind == CalendarKind::Trading && is_open_status,
        is_early_close: entry.status == DayStatus::EarlyClose,
        is_settlement_day: calendar_kind == CalendarKind::Settlement && is_open_status,
        is_bank_day: calendar_kind == CalendarKind::Bank && is_open_status,
        winning_tier: winner.tier,
        winning_tier_id: winner.tier_id.clone(),
        winning_source_hash: winner.content_hash.clone(),
        reason: entry.reason.clone(),
    })
}

/// Resolves trading, settlement, and bank statuses together for one instrument's binding.
pub fn resolve_instrument_day(
    binding: &CalendarBinding,
    layers: &[CalendarLayer],
    date: &str,
) -> Result<InstrumentDayContext, CalendarError> {
    let trading = resolve_day(
        layers,
        &binding.trading_calendar_id,
        CalendarKind::Trading,
        date,
    )?;
    let settlement = resolve_day(
        layers,
        &binding.settlement_calendar_id,
        CalendarKind::Settlement,
        date,
    )?;
    let bank_kind = if binding.bank_calendar_id == binding.settlement_calendar_id {
        // When bank shares the settlement calendar ID, allow settlement layers to answer.
        CalendarKind::Settlement
    } else {
        CalendarKind::Bank
    };
    let mut bank = resolve_day(layers, &binding.bank_calendar_id, bank_kind, date)?;
    if bank_kind == CalendarKind::Settlement {
        let is_open = matches!(bank.status, DayStatus::Open | DayStatus::EarlyClose);
        bank.calendar_kind = CalendarKind::Bank;
        bank.is_bank_day = is_open;
    }

    Ok(InstrumentDayContext {
        instrument_id: binding.instrument_id.clone(),
        date: date.to_owned(),
        settlement_cycle_days: binding.settlement_cycle_days,
        default_settlement_cutoff_local: binding.default_settlement_cutoff_local.clone(),
        timezone: binding.timezone.clone(),
        trading,
        settlement,
        bank,
    })
}

/// Computes `T+N` settlement date over settlement calendar layers, independently skipping
/// weekends and settlement holidays (even when equity trading is open).
pub fn compute_settlement_date(
    trade_date: &str,
    cycle_days: u8,
    layers: &[CalendarLayer],
    settlement_calendar_id: &str,
) -> Result<SettlementDateResult, CalendarError> {
    let mut cursor = parse_iso_date(trade_date)?;
    let mut skipped_holidays = Vec::new();
    let mut skipped_weekends = Vec::new();
    let mut winning_tier_ids: Vec<String> = Vec::new();
    let mut counted: u8 = 0;

    // For T+0, verify the trade date itself is a valid settlement day.
    let mut steps: u32 = 0;
    let max_steps: u32 = 366;

    if cycle_days == 0 {
        let resolved = resolve_day(
            layers,
            settlement_calendar_id,
            CalendarKind::Settlement,
            trade_date,
        )?;
        if !resolved.is_settlement_day {
            winning_tier_ids.push(resolved.winning_tier_id);
            if matches!(resolved.status, DayStatus::Weekend) {
                skipped_weekends.push(trade_date.to_owned());
            } else {
                skipped_holidays.push(trade_date.to_owned());
            }
            // Advance to next open settlement day for T+0 executed on a non-settlement day.
            loop {
                steps += 1;
                if steps > max_steps {
                    return Err(CalendarError::MaxSearchExceeded {
                        calendar_id: settlement_calendar_id.to_owned(),
                        start_date: trade_date.to_owned(),
                    });
                }
                cursor = cursor
                    .succ_opt()
                    .ok_or_else(|| CalendarError::InvalidDate(trade_date.to_owned()))?;
                let d = format_iso_date(cursor);
                let day =
                    resolve_day(layers, settlement_calendar_id, CalendarKind::Settlement, &d)?;
                if !winning_tier_ids.contains(&day.winning_tier_id) {
                    winning_tier_ids.push(day.winning_tier_id);
                }
                if day.is_settlement_day {
                    break;
                }
                if matches!(day.status, DayStatus::Weekend)
                    || matches!(cursor.weekday(), Weekday::Sat | Weekday::Sun)
                {
                    skipped_weekends.push(d);
                } else {
                    skipped_holidays.push(d);
                }
            }
        } else {
            winning_tier_ids.push(resolved.winning_tier_id);
        }
    } else {
        while counted < cycle_days {
            steps += 1;
            if steps > max_steps {
                return Err(CalendarError::MaxSearchExceeded {
                    calendar_id: settlement_calendar_id.to_owned(),
                    start_date: trade_date.to_owned(),
                });
            }
            cursor = cursor
                .succ_opt()
                .ok_or_else(|| CalendarError::InvalidDate(trade_date.to_owned()))?;
            let d = format_iso_date(cursor);
            let day = resolve_day(layers, settlement_calendar_id, CalendarKind::Settlement, &d)?;
            if !winning_tier_ids.contains(&day.winning_tier_id) {
                winning_tier_ids.push(day.winning_tier_id);
            }
            if day.is_settlement_day {
                counted += 1;
            } else if matches!(day.status, DayStatus::Weekend)
                || matches!(cursor.weekday(), Weekday::Sat | Weekday::Sun)
            {
                skipped_weekends.push(d);
            } else {
                skipped_holidays.push(d);
            }
        }
    }

    let settlement_date = format_iso_date(cursor);
    winning_tier_ids.sort();
    let hash_payload = serde_json::json!({
        "trade_date": trade_date,
        "settlement_date": settlement_date,
        "settlement_cycle_days": cycle_days,
        "settlement_calendar_id": settlement_calendar_id,
        "skipped_settlement_holidays": skipped_holidays,
        "skipped_weekends": skipped_weekends,
        "winning_tier_ids": winning_tier_ids,
    });
    let hash_bytes = serde_json::to_vec(&hash_payload)
        .map_err(|err| CalendarError::ParseError(err.to_string()))?;

    Ok(SettlementDateResult {
        trade_date: trade_date.to_owned(),
        settlement_date,
        settlement_cycle_days: cycle_days,
        settlement_calendar_id: settlement_calendar_id.to_owned(),
        skipped_settlement_holidays: skipped_holidays,
        skipped_weekends,
        winning_tier_ids,
        snapshot_hash: sha256_hex(&hash_bytes),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    const XNYS_FIXTURE: &str = include_str!("../../../config/calendars/xnys_2024_fixture.toml");
    const FEDWIRE_FIXTURE: &str =
        include_str!("../../../config/calendars/us_settlement_2024_fixture.toml");
    const SIFMA_FIXTURE: &str =
        include_str!("../../../config/calendars/sifma_us_2024_fixture.toml");
    const EXCEPTIONAL_FIXTURE: &str =
        include_str!("../../../config/calendars/xnys_exceptional_fixture.toml");

    #[test]
    fn early_close_and_multi_session_fixture_verification() -> Result<(), Box<dyn std::error::Error>>
    {
        let xnys = parse_calendar_layer(XNYS_FIXTURE, RulePackFormat::Toml)?;
        let multi = resolve_day(
            std::slice::from_ref(&xnys),
            "XNYS",
            CalendarKind::Trading,
            "2024-07-01",
        )?;
        assert!(multi.is_trading_day);
        assert!(!multi.is_early_close);
        assert_eq!(multi.sessions.len(), 3);
        assert_eq!(
            multi.regular_open_utc.map(|t| t.to_rfc3339()),
            Some("2024-07-01T13:30:00Z".to_owned())
        );

        let early = resolve_day(&[xnys], "XNYS", CalendarKind::Trading, "2024-07-03")?;
        assert!(early.is_trading_day);
        assert!(early.is_early_close);
        assert_eq!(
            early.regular_close_utc.map(|t| t.to_rfc3339()),
            Some("2024-07-03T17:00:00Z".to_owned())
        );
        Ok(())
    }

    #[test]
    fn distinct_settlement_holiday_and_t_plus_n_arithmetic()
    -> Result<(), Box<dyn std::error::Error>> {
        let xnys = parse_calendar_layer(XNYS_FIXTURE, RulePackFormat::Toml)?;
        let fedwire = parse_calendar_layer(FEDWIRE_FIXTURE, RulePackFormat::Toml)?;
        let sifma = parse_calendar_layer(SIFMA_FIXTURE, RulePackFormat::Toml)?;
        let layers = vec![xnys, fedwire, sifma];

        // Columbus Day 2024-10-14: equity open, bond closed, settlement closed!
        let eq = resolve_day(&layers, "XNYS", CalendarKind::Trading, "2024-10-14")?;
        let bond = resolve_day(&layers, "SIFMA_US", CalendarKind::Trading, "2024-10-14")?;
        let stl = resolve_day(
            &layers,
            "US_FEDWIRE",
            CalendarKind::Settlement,
            "2024-10-14",
        )?;
        assert!(eq.is_trading_day);
        assert!(!bond.is_trading_day);
        assert!(!stl.is_settlement_day);

        // Bond early close on 2024-07-03 is 14:00 ET (18:00Z) vs equity 13:00 ET (17:00Z).
        let eq_early = resolve_day(&layers, "XNYS", CalendarKind::Trading, "2024-07-03")?;
        let bond_early = resolve_day(&layers, "SIFMA_US", CalendarKind::Trading, "2024-07-03")?;
        assert_eq!(
            eq_early.regular_close_utc.map(|t| t.to_rfc3339()),
            Some("2024-07-03T17:00:00Z".to_owned())
        );
        assert_eq!(
            bond_early.regular_close_utc.map(|t| t.to_rfc3339()),
            Some("2024-07-03T18:00:00Z".to_owned())
        );

        // Trade on Friday 2024-10-11 with T+1 skips weekend (12, 13) AND Columbus Day (14) -> 2024-10-15.
        let t1 = compute_settlement_date("2024-10-11", 1, &layers, "US_FEDWIRE")?;
        assert_eq!(t1.settlement_date, "2024-10-15");
        assert_eq!(t1.skipped_weekends, vec!["2024-10-12", "2024-10-13"]);
        assert_eq!(t1.skipped_settlement_holidays, vec!["2024-10-14"]);

        // T+2 from Friday 2024-10-11 -> Wednesday 2024-10-16.
        let t2 = compute_settlement_date("2024-10-11", 2, &layers, "US_FEDWIRE")?;
        assert_eq!(t2.settlement_date, "2024-10-16");
        Ok(())
    }

    #[test]
    fn tier_precedence_and_fail_closed_coverage() -> Result<(), Box<dyn std::error::Error>> {
        let xnys = parse_calendar_layer(XNYS_FIXTURE, RulePackFormat::Toml)?;
        let exc = parse_calendar_layer(EXCEPTIONAL_FIXTURE, RulePackFormat::Toml)?;

        // ExceptionalOverride wins regardless of slice ordering.
        let r1 = resolve_day(
            &[xnys.clone(), exc.clone()],
            "XNYS",
            CalendarKind::Trading,
            "2024-12-26",
        )?;
        let r2 = resolve_day(
            &[exc, xnys.clone()],
            "XNYS",
            CalendarKind::Trading,
            "2024-12-26",
        )?;
        assert_eq!(r1, r2);
        assert_eq!(r1.status, DayStatus::ExceptionalClosure);
        assert!(!r1.is_trading_day);
        assert_eq!(r1.winning_tier, CalendarTierKind::ExceptionalOverride);

        // Uncovered date fails closed.
        assert!(matches!(
            resolve_day(&[xnys], "XNYS", CalendarKind::Trading, "2025-01-02"),
            Err(CalendarError::NoCoverage { .. })
        ));
        Ok(())
    }

    #[test]
    fn corrupted_declared_hash_rejected_fail_closed() -> Result<(), Box<dyn std::error::Error>> {
        let bad = format!(
            "declared_content_hash = \"{}\"\n{EXCEPTIONAL_FIXTURE}",
            "0".repeat(64)
        );
        assert!(matches!(
            parse_calendar_layer(&bad, RulePackFormat::Toml),
            Err(CalendarError::ContentHashMismatch { .. })
        ));
        Ok(())
    }

    #[test]
    fn same_tier_conflicting_layers_fail_closed() -> Result<(), Box<dyn std::error::Error>> {
        let exc_closed = parse_calendar_layer(EXCEPTIONAL_FIXTURE, RulePackFormat::Toml)?;
        let exc_open_toml = r#"
schema_version = "1"
calendar_id = "XNYS"
calendar_kind = "trading"
tier = "exceptional_override"
tier_id = "override:a_conflicting_open"
timezone = "America/New_York"
effective_from = "2024-12-26"
effective_until = "2024-12-26"
provenance_source = "synthetic_conflict"

[days."2024-12-26"]
status = "open"
sessions = [
  { kind = "regular", open_utc = "2024-12-26T14:30:00Z", close_utc = "2024-12-26T21:00:00Z" },
]
"#;
        let exc_open = parse_calendar_layer(exc_open_toml, RulePackFormat::Toml)?;
        assert!(matches!(
            resolve_day(
                &[exc_open, exc_closed],
                "XNYS",
                CalendarKind::Trading,
                "2024-12-26",
            ),
            Err(CalendarError::AmbiguousCalendarLayer { .. })
        ));
        Ok(())
    }

    #[test]
    fn cross_kind_core_session_overlap_rejected() {
        let bad = r#"
schema_version = "1"
calendar_id = "XNYS"
calendar_kind = "trading"
tier = "declarative_pack"
tier_id = "repo_pack:bad_overlap"
timezone = "America/New_York"
effective_from = "2024-07-01"
effective_until = "2024-07-01"
provenance_source = "synthetic"

[days."2024-07-01"]
status = "open"
sessions = [
  { kind = "pre_market", open_utc = "2024-07-01T12:00:00Z", close_utc = "2024-07-01T14:00:00Z" },
  { kind = "regular", open_utc = "2024-07-01T13:30:00Z", close_utc = "2024-07-01T20:00:00Z" },
]
"#;
        assert!(matches!(
            parse_calendar_layer(bad, RulePackFormat::Toml),
            Err(CalendarError::InvalidSessionWindow { .. })
        ));
    }

    #[test]
    fn t0_rollover_records_holiday_winning_tier_id() -> Result<(), Box<dyn std::error::Error>> {
        let fedwire = parse_calendar_layer(FEDWIRE_FIXTURE, RulePackFormat::Toml)?;
        let res = compute_settlement_date("2024-10-14", 0, &[fedwire], "US_FEDWIRE")?;
        assert_eq!(res.settlement_date, "2024-10-15");
        assert_eq!(res.skipped_settlement_holidays, vec!["2024-10-14"]);
        assert_eq!(
            res.winning_tier_ids,
            vec!["repo_pack:us_settlement_2024_fixture"]
        );
        Ok(())
    }

    proptest! {
        #[test]
        fn tier_resolution_is_order_invariant(flip in any::<bool>()) {
            let xnys = parse_calendar_layer(XNYS_FIXTURE, RulePackFormat::Toml);
            let exc = parse_calendar_layer(EXCEPTIONAL_FIXTURE, RulePackFormat::Toml);
            if let (Ok(a), Ok(b)) = (xnys, exc) {
                let ordered = if flip { vec![a, b] } else { vec![b, a] };
                let res = resolve_day(&ordered, "XNYS", CalendarKind::Trading, "2024-12-26");
                prop_assert!(res.is_ok());
                if let Ok(day) = res {
                    prop_assert_eq!(day.winning_tier, CalendarTierKind::ExceptionalOverride);
                    prop_assert_eq!(day.status, DayStatus::ExceptionalClosure);
                }
            }
        }
    }
}
