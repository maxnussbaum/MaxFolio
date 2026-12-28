//! Instrument master domain types, dated symbol mappings, and versioned calendar bindings.
//!
//! Strictly pure and deterministic: zero I/O, zero ambient clocks, and fail-closed on
//! overlapping effective windows or missing calendar bindings (Q136, Q206-Q210, Q229).

use std::fmt;

use serde::{Deserialize, Deserializer, Serialize, Serializer};

use crate::capability::InstrumentClass;
use crate::clock::{BiTemporalStamp, Timestamp};
use crate::identity::{ContentHash, InstrumentId, sha256_hex};
use crate::units::CurrencyCode;

/// Maximum permitted byte length for a ticker symbol.
pub const MAX_SYMBOL_LEN: usize = 32;

/// Maximum permitted settlement cycle offset in business days (`T+0..=T+10`).
pub const MAX_SETTLEMENT_CYCLE_DAYS: u8 = 10;

/// Errors returned by instrument master, symbol mapping, or calendar binding operations.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum InstrumentError {
    InvalidSymbol(String),
    InvalidVenueMic(String),
    InvalidCalendarId(String),
    InvalidTimezone(String),
    InvalidSettlementCutoff(String),
    InvalidSettlementCycle(u8),
    InvalidEffectiveRange {
        effective_from: String,
        effective_until: String,
    },
    EmptyField(&'static str),
    OverlappingSymbolMapping {
        symbol: String,
        venue_mic: String,
        first_mapping_id: String,
        second_mapping_id: String,
    },
    AmbiguousSymbolMapping {
        symbol: String,
        venue_mic: String,
        effective_at: String,
        as_of_known_at: String,
    },
    OverlappingCalendarBinding {
        instrument_id: String,
        first_binding_id: String,
        second_binding_id: String,
    },
    MissingCalendarBinding {
        instrument_id: String,
        effective_at: String,
        as_of_known_at: String,
    },
}

impl fmt::Display for InstrumentError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidSymbol(s) => write!(f, "invalid ticker symbol: {s:?}"),
            Self::InvalidVenueMic(v) => write!(f, "invalid venue MIC: {v:?}"),
            Self::InvalidCalendarId(c) => write!(f, "invalid calendar id: {c:?}"),
            Self::InvalidTimezone(tz) => write!(f, "invalid timezone: {tz:?}"),
            Self::InvalidSettlementCutoff(c) => {
                write!(f, "invalid local settlement cutoff (expected HH:MM): {c:?}")
            }
            Self::InvalidSettlementCycle(d) => {
                write!(
                    f,
                    "invalid settlement cycle T+{d}: maximum is T+{MAX_SETTLEMENT_CYCLE_DAYS}"
                )
            }
            Self::InvalidEffectiveRange {
                effective_from,
                effective_until,
            } => write!(
                f,
                "invalid effective range: effective_until {effective_until} must be after effective_from {effective_from}"
            ),
            Self::EmptyField(field) => write!(f, "field {field} must be non-empty"),
            Self::OverlappingSymbolMapping {
                symbol,
                venue_mic,
                first_mapping_id,
                second_mapping_id,
            } => write!(
                f,
                "overlapping symbol mappings for {symbol}@{venue_mic}: {first_mapping_id} and {second_mapping_id}"
            ),
            Self::AmbiguousSymbolMapping {
                symbol,
                venue_mic,
                effective_at,
                as_of_known_at,
            } => write!(
                f,
                "ambiguous symbol mapping for {symbol}@{venue_mic} at effective={effective_at}, known={as_of_known_at}"
            ),
            Self::OverlappingCalendarBinding {
                instrument_id,
                first_binding_id,
                second_binding_id,
            } => write!(
                f,
                "overlapping calendar bindings for {instrument_id}: {first_binding_id} and {second_binding_id}"
            ),
            Self::MissingCalendarBinding {
                instrument_id,
                effective_at,
                as_of_known_at,
            } => write!(
                f,
                "no calendar binding covers instrument {instrument_id} at effective={effective_at}, known={as_of_known_at}"
            ),
        }
    }
}

impl std::error::Error for InstrumentError {}

/// Validated uppercase ticker symbol matching `[A-Z0-9][A-Z0-9.-/]{0,31}`.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Symbol(String);

impl Symbol {
    pub fn parse(raw: &str) -> Result<Self, InstrumentError> {
        let bytes = raw.as_bytes();
        let Some((&first, rest)) = bytes.split_first() else {
            return Err(InstrumentError::InvalidSymbol(raw.to_owned()));
        };
        if bytes.len() > MAX_SYMBOL_LEN || !(first.is_ascii_uppercase() || first.is_ascii_digit()) {
            return Err(InstrumentError::InvalidSymbol(raw.to_owned()));
        }
        if rest.iter().any(|b| {
            !(b.is_ascii_uppercase() || b.is_ascii_digit() || matches!(b, b'.' | b'-' | b'/'))
        }) {
            return Err(InstrumentError::InvalidSymbol(raw.to_owned()));
        }
        Ok(Self(raw.to_owned()))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl fmt::Display for Symbol {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Serialize for Symbol {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.0)
    }
}

impl<'de> Deserialize<'de> for Symbol {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let raw = String::deserialize(deserializer)?;
        Self::parse(&raw).map_err(serde::de::Error::custom)
    }
}

/// Validated 4-character uppercase ISO 10383-style venue MIC (e.g. `XNYS`, `XNAS`, `ARCX`).
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct VenueMic(String);

impl VenueMic {
    pub fn parse(raw: &str) -> Result<Self, InstrumentError> {
        let bytes = raw.as_bytes();
        if bytes.len() != 4
            || bytes
                .iter()
                .any(|b| !(b.is_ascii_uppercase() || b.is_ascii_digit()))
        {
            return Err(InstrumentError::InvalidVenueMic(raw.to_owned()));
        }
        Ok(Self(raw.to_owned()))
    }

    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl fmt::Display for VenueMic {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Serialize for VenueMic {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.0)
    }
}

impl<'de> Deserialize<'de> for VenueMic {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let raw = String::deserialize(deserializer)?;
        Self::parse(&raw).map_err(serde::de::Error::custom)
    }
}

/// Market data provider cost tier (Q207).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum MarketDataTier {
    FreeBaseline,
    CostedUpgrade,
}

/// Tiered discovery and enrichment classification (Q208).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EnrichmentStage {
    Discovery,
    CoreReference,
    Enrichment,
    ResearchOnly,
}

/// Validates a non-empty calendar identifier matching `[A-Za-z0-9][A-Za-z0-9._:-]{0,63}`.
pub(crate) fn validate_calendar_id(raw: &str) -> Result<(), InstrumentError> {
    let bytes = raw.as_bytes();
    let Some((&first, rest)) = bytes.split_first() else {
        return Err(InstrumentError::InvalidCalendarId(raw.to_owned()));
    };
    if bytes.len() > 64 || !first.is_ascii_alphanumeric() {
        return Err(InstrumentError::InvalidCalendarId(raw.to_owned()));
    }
    if rest
        .iter()
        .any(|b| !(b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b':' | b'-')))
    {
        return Err(InstrumentError::InvalidCalendarId(raw.to_owned()));
    }
    Ok(())
}

/// Validates a local settlement cutoff time string in strict `HH:MM` 24-hour format.
pub fn validate_local_cutoff(raw: &str) -> Result<(), InstrumentError> {
    let b = raw.as_bytes();
    if b.len() != 5
        || !b[0].is_ascii_digit()
        || !b[1].is_ascii_digit()
        || b[2] != b':'
        || !b[3].is_ascii_digit()
        || !b[4].is_ascii_digit()
    {
        return Err(InstrumentError::InvalidSettlementCutoff(raw.to_owned()));
    }
    let hour = (b[0] - b'0') * 10 + (b[1] - b'0');
    let minute = (b[3] - b'0') * 10 + (b[4] - b'0');
    if hour > 23 || minute > 59 {
        return Err(InstrumentError::InvalidSettlementCutoff(raw.to_owned()));
    }
    Ok(())
}

/// Validates an `[effective_from, effective_until)` half-open interval.
fn validate_effective_range(
    effective_from: Timestamp,
    effective_until: Option<Timestamp>,
) -> Result<(), InstrumentError> {
    if let Some(until) = effective_until
        && until <= effective_from
    {
        return Err(InstrumentError::InvalidEffectiveRange {
            effective_from: effective_from.to_rfc3339(),
            effective_until: until.to_rfc3339(),
        });
    }
    Ok(())
}

/// Returns true if two half-open intervals `[a_from, a_until)` and `[b_from, b_until)` overlap.
fn ranges_overlap(
    a_from: Timestamp,
    a_until: Option<Timestamp>,
    b_from: Timestamp,
    b_until: Option<Timestamp>,
) -> bool {
    let a_before_b_end = match b_until {
        Some(end) => a_from < end,
        None => true,
    };
    let b_before_a_end = match a_until {
        Some(end) => b_from < end,
        None => true,
    };
    a_before_b_end && b_before_a_end
}

/// Returns true if `instant` lies inside the half-open interval `[from, until)`.
fn instant_in_range(instant: Timestamp, from: Timestamp, until: Option<Timestamp>) -> bool {
    instant >= from
        && match until {
            Some(end) => instant < end,
            None => true,
        }
}

/// Stable instrument master record (Q209, Q210).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct InstrumentRecord {
    pub instrument_id: InstrumentId,
    pub instrument_class: InstrumentClass,
    pub currency: CurrencyCode,
    pub is_research_only: bool,
    pub primary_venue: VenueMic,
    pub description: String,
    pub provenance_source: String,
    pub stamp: BiTemporalStamp,
    pub content_hash: ContentHash,
}

impl InstrumentRecord {
    pub fn validate(&self) -> Result<(), InstrumentError> {
        if self.description.trim().is_empty() {
            return Err(InstrumentError::EmptyField("description"));
        }
        if self.provenance_source.trim().is_empty() {
            return Err(InstrumentError::EmptyField("provenance_source"));
        }
        Ok(())
    }

    pub fn compute_hash(&self) -> Result<ContentHash, InstrumentError> {
        let canonical = serde_json::json!({
            "instrument_id": self.instrument_id,
            "instrument_class": self.instrument_class,
            "currency": self.currency,
            "is_research_only": self.is_research_only,
            "primary_venue": self.primary_venue,
            "description": self.description,
            "provenance_source": self.provenance_source,
            "stamp": self.stamp,
        });
        let bytes = serde_json::to_vec(&canonical)
            .map_err(|_| InstrumentError::EmptyField("canonical_hash"))?;
        Ok(sha256_hex(&bytes))
    }
}

/// Dated, bitemporal symbol-to-instrument mapping allowing ticker reuse over time (Q210).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct SymbolMapping {
    pub mapping_id: String,
    pub instrument_id: InstrumentId,
    pub symbol: Symbol,
    pub venue_mic: VenueMic,
    pub effective_from: Timestamp,
    #[serde(default)]
    pub effective_until: Option<Timestamp>,
    pub known_at: Timestamp,
    #[serde(default)]
    pub published_at: Option<Timestamp>,
    pub source_provider: String,
    pub revision: u32,
}

impl SymbolMapping {
    pub fn validate(&self) -> Result<(), InstrumentError> {
        if self.mapping_id.trim().is_empty() {
            return Err(InstrumentError::EmptyField("mapping_id"));
        }
        if self.source_provider.trim().is_empty() {
            return Err(InstrumentError::EmptyField("source_provider"));
        }
        validate_effective_range(self.effective_from, self.effective_until)?;
        Ok(())
    }
}

/// Versioned binding coupling every instrument to its trading, settlement, and bank calendars.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CalendarBinding {
    pub binding_id: String,
    pub instrument_id: InstrumentId,
    pub trading_calendar_id: String,
    pub settlement_calendar_id: String,
    pub bank_calendar_id: String,
    pub settlement_cycle_days: u8,
    #[serde(default)]
    pub default_settlement_cutoff_local: Option<String>,
    pub timezone: String,
    pub effective_from: Timestamp,
    #[serde(default)]
    pub effective_until: Option<Timestamp>,
    pub known_at: Timestamp,
}

impl CalendarBinding {
    pub fn validate(&self) -> Result<(), InstrumentError> {
        if self.binding_id.trim().is_empty() {
            return Err(InstrumentError::EmptyField("binding_id"));
        }
        validate_calendar_id(&self.trading_calendar_id)?;
        validate_calendar_id(&self.settlement_calendar_id)?;
        validate_calendar_id(&self.bank_calendar_id)?;
        if self.settlement_cycle_days > MAX_SETTLEMENT_CYCLE_DAYS {
            return Err(InstrumentError::InvalidSettlementCycle(
                self.settlement_cycle_days,
            ));
        }
        if let Some(cutoff) = &self.default_settlement_cutoff_local {
            validate_local_cutoff(cutoff)?;
        }
        if self.timezone.trim().is_empty() {
            return Err(InstrumentError::InvalidTimezone(self.timezone.clone()));
        }
        validate_effective_range(self.effective_from, self.effective_until)?;
        Ok(())
    }
}

/// Validates that no two symbol mappings for the same `(symbol, venue_mic)` with the same
/// `(known_at, revision)` overlap in effective time. Distinct revisions are permitted when
/// superseding an earlier revision (including at the same `known_at`) or on disjoint windows.
pub fn validate_non_overlapping_symbol_mappings(
    mappings: &[SymbolMapping],
) -> Result<(), InstrumentError> {
    for mapping in mappings {
        mapping.validate()?;
    }
    for (i, a) in mappings.iter().enumerate() {
        for b in mappings.iter().skip(i + 1) {
            if a.symbol == b.symbol
                && a.venue_mic == b.venue_mic
                && a.known_at == b.known_at
                && a.revision == b.revision
                && ranges_overlap(
                    a.effective_from,
                    a.effective_until,
                    b.effective_from,
                    b.effective_until,
                )
            {
                return Err(InstrumentError::OverlappingSymbolMapping {
                    symbol: a.symbol.as_str().to_owned(),
                    venue_mic: a.venue_mic.as_str().to_owned(),
                    first_mapping_id: a.mapping_id.clone(),
                    second_mapping_id: b.mapping_id.clone(),
                });
            }
        }
    }
    Ok(())
}

/// Resolves `(symbol, venue_mic)` at `effective_at` as known at `as_of_known_at`.
///
/// Picks the highest `(known_at, revision)` among active matching mappings whose effective
/// window contains `effective_at` and whose `known_at <= as_of_known_at`. Fails closed with
/// [`InstrumentError::AmbiguousSymbolMapping`] if multiple distinct instruments tie for the
/// winning `(known_at, revision)`.
pub fn resolve_symbol<'a>(
    mappings: &'a [SymbolMapping],
    symbol: &Symbol,
    venue_mic: &VenueMic,
    effective_at: Timestamp,
    as_of_known_at: Timestamp,
) -> Result<Option<&'a SymbolMapping>, InstrumentError> {
    let mut best_key: Option<(Timestamp, u32)> = None;
    let mut best: Option<&'a SymbolMapping> = None;

    for mapping in mappings {
        if &mapping.symbol != symbol || &mapping.venue_mic != venue_mic {
            continue;
        }
        if mapping.known_at > as_of_known_at {
            continue;
        }
        if !instant_in_range(
            effective_at,
            mapping.effective_from,
            mapping.effective_until,
        ) {
            continue;
        }
        let key = (mapping.known_at, mapping.revision);
        match best_key {
            None => {
                best_key = Some(key);
                best = Some(mapping);
            }
            Some(prev) if key > prev => {
                best_key = Some(key);
                best = Some(mapping);
            }
            Some(prev) if key == prev => {
                if let Some(prev_mapping) = best
                    && prev_mapping.instrument_id != mapping.instrument_id
                {
                    return Err(InstrumentError::AmbiguousSymbolMapping {
                        symbol: symbol.as_str().to_owned(),
                        venue_mic: venue_mic.as_str().to_owned(),
                        effective_at: effective_at.to_rfc3339(),
                        as_of_known_at: as_of_known_at.to_rfc3339(),
                    });
                }
            }
            Some(_) => {}
        }
    }
    Ok(best)
}

/// Validates that no two calendar bindings for the same `instrument_id` overlap in
/// effective time at the same `known_at` instant.
pub fn validate_non_overlapping_calendar_bindings(
    bindings: &[CalendarBinding],
) -> Result<(), InstrumentError> {
    for binding in bindings {
        binding.validate()?;
    }
    for (i, a) in bindings.iter().enumerate() {
        for b in bindings.iter().skip(i + 1) {
            if a.instrument_id == b.instrument_id
                && a.known_at == b.known_at
                && ranges_overlap(
                    a.effective_from,
                    a.effective_until,
                    b.effective_from,
                    b.effective_until,
                )
            {
                return Err(InstrumentError::OverlappingCalendarBinding {
                    instrument_id: a.instrument_id.as_str().to_owned(),
                    first_binding_id: a.binding_id.clone(),
                    second_binding_id: b.binding_id.clone(),
                });
            }
        }
    }
    Ok(())
}

/// Resolves the active [`CalendarBinding`] for `instrument_id` at `effective_at` as known at
/// `as_of_known_at`. Fails closed if no binding covers the requested instant.
pub fn resolve_calendar_binding<'a>(
    bindings: &'a [CalendarBinding],
    instrument_id: &InstrumentId,
    effective_at: Timestamp,
    as_of_known_at: Timestamp,
) -> Result<&'a CalendarBinding, InstrumentError> {
    let mut best: Option<&'a CalendarBinding> = None;
    for binding in bindings {
        if &binding.instrument_id != instrument_id {
            continue;
        }
        if binding.known_at > as_of_known_at {
            continue;
        }
        if !instant_in_range(
            effective_at,
            binding.effective_from,
            binding.effective_until,
        ) {
            continue;
        }
        match best {
            None => best = Some(binding),
            Some(prev) if binding.known_at > prev.known_at => best = Some(binding),
            Some(prev) if binding.known_at == prev.known_at => {
                if binding.binding_id != prev.binding_id {
                    return Err(InstrumentError::OverlappingCalendarBinding {
                        instrument_id: instrument_id.as_str().to_owned(),
                        first_binding_id: prev.binding_id.clone(),
                        second_binding_id: binding.binding_id.clone(),
                    });
                }
            }
            Some(_) => {}
        }
    }
    best.ok_or_else(|| InstrumentError::MissingCalendarBinding {
        instrument_id: instrument_id.as_str().to_owned(),
        effective_at: effective_at.to_rfc3339(),
        as_of_known_at: as_of_known_at.to_rfc3339(),
    })
}

#[cfg(test)]
mod tests {
    use super::*;
    use proptest::prelude::*;

    fn ts(raw: &str) -> Result<Timestamp, Box<dyn std::error::Error>> {
        Ok(Timestamp::parse_rfc3339(raw)?)
    }

    #[test]
    fn reused_symbol_resolves_to_distinct_instruments_by_date()
    -> Result<(), Box<dyn std::error::Error>> {
        let old_id = InstrumentId::parse("inst_old_corp")?;
        let new_id = InstrumentId::parse("inst_new_corp")?;
        let sym = Symbol::parse("XYZ")?;
        let mic = VenueMic::parse("XNYS")?;

        let mappings = vec![
            SymbolMapping {
                mapping_id: "map_1".to_owned(),
                instrument_id: old_id.clone(),
                symbol: sym.clone(),
                venue_mic: mic.clone(),
                effective_from: ts("2020-01-01T00:00:00Z")?,
                effective_until: Some(ts("2023-06-01T00:00:00Z")?),
                known_at: ts("2020-01-01T00:00:00Z")?,
                published_at: None,
                source_provider: "synth_ref".to_owned(),
                revision: 1,
            },
            SymbolMapping {
                mapping_id: "map_2".to_owned(),
                instrument_id: new_id.clone(),
                symbol: sym.clone(),
                venue_mic: mic.clone(),
                effective_from: ts("2023-06-01T00:00:00Z")?,
                effective_until: None,
                known_at: ts("2023-06-01T00:00:00Z")?,
                published_at: None,
                source_provider: "synth_ref".to_owned(),
                revision: 1,
            },
        ];

        validate_non_overlapping_symbol_mappings(&mappings)?;

        let r1 = resolve_symbol(
            &mappings,
            &sym,
            &mic,
            ts("2022-03-15T15:00:00Z")?,
            ts("2024-01-01T00:00:00Z")?,
        )?;
        assert_eq!(r1.map(|m| &m.instrument_id), Some(&old_id));

        let r2 = resolve_symbol(
            &mappings,
            &sym,
            &mic,
            ts("2024-03-15T15:00:00Z")?,
            ts("2024-04-01T00:00:00Z")?,
        )?;
        assert_eq!(r2.map(|m| &m.instrument_id), Some(&new_id));

        // Bitemporal isolation: as of 2023-01-01, the June 2023 reuse is not yet known.
        let r3 = resolve_symbol(
            &mappings,
            &sym,
            &mic,
            ts("2024-03-15T15:00:00Z")?,
            ts("2023-01-01T00:00:00Z")?,
        )?;
        assert_eq!(r3, None);
        Ok(())
    }

    #[test]
    fn overlapping_symbol_mappings_rejected_fail_closed() -> Result<(), Box<dyn std::error::Error>>
    {
        let sym = Symbol::parse("DUP")?;
        let mic = VenueMic::parse("XNYS")?;
        let mappings = vec![
            SymbolMapping {
                mapping_id: "m1".to_owned(),
                instrument_id: InstrumentId::parse("inst_a")?,
                symbol: sym.clone(),
                venue_mic: mic.clone(),
                effective_from: ts("2022-01-01T00:00:00Z")?,
                effective_until: Some(ts("2024-01-01T00:00:00Z")?),
                known_at: ts("2022-01-01T00:00:00Z")?,
                published_at: None,
                source_provider: "synth".to_owned(),
                revision: 1,
            },
            SymbolMapping {
                mapping_id: "m2".to_owned(),
                instrument_id: InstrumentId::parse("inst_b")?,
                symbol: sym.clone(),
                venue_mic: mic.clone(),
                effective_from: ts("2023-06-01T00:00:00Z")?,
                effective_until: None,
                known_at: ts("2022-01-01T00:00:00Z")?,
                published_at: None,
                source_provider: "synth".to_owned(),
                revision: 1,
            },
        ];

        assert!(matches!(
            validate_non_overlapping_symbol_mappings(&mappings),
            Err(InstrumentError::OverlappingSymbolMapping { .. })
        ));
        assert!(matches!(
            resolve_symbol(
                &mappings,
                &sym,
                &mic,
                ts("2023-07-01T00:00:00Z")?,
                ts("2024-01-01T00:00:00Z")?,
            ),
            Err(InstrumentError::AmbiguousSymbolMapping { .. })
        ));
        Ok(())
    }

    #[test]
    fn settlement_cycle_transition_t2_to_t1_and_cutoff_validation()
    -> Result<(), Box<dyn std::error::Error>> {
        let inst = InstrumentId::parse("inst_etf_1")?;
        let bindings = vec![
            CalendarBinding {
                binding_id: "b_t2".to_owned(),
                instrument_id: inst.clone(),
                trading_calendar_id: "XNYS".to_owned(),
                settlement_calendar_id: "US_FEDWIRE".to_owned(),
                bank_calendar_id: "US_FEDWIRE".to_owned(),
                settlement_cycle_days: 2,
                default_settlement_cutoff_local: Some("18:00".to_owned()),
                timezone: "America/New_York".to_owned(),
                effective_from: ts("2020-01-01T00:00:00Z")?,
                effective_until: Some(ts("2024-05-28T00:00:00Z")?),
                known_at: ts("2020-01-01T00:00:00Z")?,
            },
            CalendarBinding {
                binding_id: "b_t1".to_owned(),
                instrument_id: inst.clone(),
                trading_calendar_id: "XNYS".to_owned(),
                settlement_calendar_id: "US_FEDWIRE".to_owned(),
                bank_calendar_id: "US_FEDWIRE".to_owned(),
                settlement_cycle_days: 1,
                default_settlement_cutoff_local: Some("18:00".to_owned()),
                timezone: "America/New_York".to_owned(),
                effective_from: ts("2024-05-28T00:00:00Z")?,
                effective_until: None,
                known_at: ts("2024-05-01T00:00:00Z")?,
            },
        ];

        validate_non_overlapping_calendar_bindings(&bindings)?;

        let pre = resolve_calendar_binding(
            &bindings,
            &inst,
            ts("2024-05-24T15:00:00Z")?,
            ts("2024-06-01T00:00:00Z")?,
        )?;
        assert_eq!(pre.settlement_cycle_days, 2);

        let post = resolve_calendar_binding(
            &bindings,
            &inst,
            ts("2024-05-28T15:00:00Z")?,
            ts("2024-06-01T00:00:00Z")?,
        )?;
        assert_eq!(post.settlement_cycle_days, 1);

        assert!(validate_local_cutoff("24:00").is_err());
        assert!(validate_local_cutoff("16:60").is_err());
        assert!(validate_local_cutoff("16:00").is_ok());
        Ok(())
    }

    #[test]
    fn symbol_and_mic_validation() {
        assert!(Symbol::parse("BRK.B").is_ok());
        assert!(Symbol::parse("SPY").is_ok());
        assert!(Symbol::parse("").is_err());
        assert!(Symbol::parse("spy").is_err());
        assert!(VenueMic::parse("XNYS").is_ok());
        assert!(VenueMic::parse("XNY").is_err());
        assert!(VenueMic::parse("xnys").is_err());
    }

    proptest! {
        #[test]
        fn future_known_mapping_never_changes_past_resolution(
            year_offset in 0u32..5u32,
        ) {
            let split_year = 2023 + year_offset;
            let known_future = format!("{split_year}-06-01T00:00:00Z");
            let sym_res = Symbol::parse("PROP");
            let mic_res = VenueMic::parse("XNYS");
            let old_res = InstrumentId::parse("inst_old");
            let new_res = InstrumentId::parse("inst_new");
            let eff0_res = Timestamp::parse_rfc3339("2020-01-01T00:00:00Z");
            let eff1_res = Timestamp::parse_rfc3339(&known_future);
            let query_eff_res = Timestamp::parse_rfc3339("2021-01-01T00:00:00Z");
            let query_known_res = Timestamp::parse_rfc3339("2022-01-01T00:00:00Z");

            if let (Ok(sym), Ok(mic), Ok(old_id), Ok(new_id), Ok(eff0), Ok(eff1), Ok(q_eff), Ok(q_known)) =
                (sym_res, mic_res, old_res, new_res, eff0_res, eff1_res, query_eff_res, query_known_res)
            {
                let base = vec![SymbolMapping {
                    mapping_id: "m1".to_owned(),
                    instrument_id: old_id.clone(),
                    symbol: sym.clone(),
                    venue_mic: mic.clone(),
                    effective_from: eff0,
                    effective_until: None,
                    known_at: eff0,
                    published_at: None,
                    source_provider: "synth".to_owned(),
                    revision: 1,
                }];
                let mut with_future = base.clone();
                with_future.push(SymbolMapping {
                    mapping_id: "m2".to_owned(),
                    instrument_id: new_id,
                    symbol: sym.clone(),
                    venue_mic: mic.clone(),
                    effective_from: eff1,
                    effective_until: None,
                    known_at: eff1,
                    published_at: None,
                    source_provider: "synth".to_owned(),
                    revision: 2,
                });

                let a = resolve_symbol(&base, &sym, &mic, q_eff, q_known).ok().flatten().map(|m| &m.instrument_id);
                let b = resolve_symbol(&with_future, &sym, &mic, q_eff, q_known).ok().flatten().map(|m| &m.instrument_id);
                prop_assert_eq!(a, b);
                prop_assert_eq!(a, Some(&old_id));
            }
        }
    }
}
