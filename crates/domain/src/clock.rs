//! Deterministic UTC timestamps, explicit replay clocks, and bitemporal record selection.
//!
//! This module contains no ambient wall-clock access.

use std::fmt;

use chrono::{DateTime, Datelike, Timelike, Utc};

use crate::identity::{EventId, deduplicate_by_id};

const NANOS_PER_SECOND: i128 = 1_000_000_000;
const MIN_YEAR: i32 = 1;
const MAX_YEAR: i32 = 9999;

/// Error returned when parsing, constructing, or normalizing a [`Timestamp`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum TimeError {
    InvalidTimestamp(String),
    AmbiguousTimestamp(String),
    InvalidOffset(String),
    OutOfRange,
}

impl fmt::Display for TimeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidTimestamp(raw) => write!(f, "invalid RFC 3339 timestamp: {raw:?}"),
            Self::AmbiguousTimestamp(raw) => {
                write!(
                    f,
                    "ambiguous timestamp without explicit UTC offset: {raw:?}"
                )
            }
            Self::InvalidOffset(raw) => write!(f, "invalid UTC offset in timestamp: {raw:?}"),
            Self::OutOfRange => write!(f, "timestamp is outside supported range 0001..=9999 UTC"),
        }
    }
}

impl std::error::Error for TimeError {}

/// Canonical UTC instant with nanosecond precision within `0001-01-01T00:00:00Z`..=`9999-12-31T23:59:59.999999999Z`.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct Timestamp(DateTime<Utc>);

impl Timestamp {
    /// Earliest representable instant: `0001-01-01T00:00:00Z`.
    pub const MIN_UNIX_NANOS: i128 = -62_135_596_800_000_000_000;
    /// Latest representable instant: `9999-12-31T23:59:59.999999999Z`.
    pub const MAX_UNIX_NANOS: i128 = 253_402_300_799_999_999_999;

    /// Parses a strict RFC 3339 timestamp and normalizes it to UTC.
    ///
    /// Naive timestamps (no timezone designator) and `-00:00` (unknown local offset)
    /// are rejected as [`TimeError::AmbiguousTimestamp`]. Leap seconds (`:60`) and
    /// fractional precision beyond 9 digits are rejected as [`TimeError::InvalidTimestamp`].
    pub fn parse_rfc3339(raw: &str) -> Result<Self, TimeError> {
        let bytes = raw.as_bytes();
        if bytes.len() < 19 || !raw.is_ascii() {
            return Err(TimeError::InvalidTimestamp(raw.to_owned()));
        }

        // Exact `YYYY-MM-DDTHH:MM:SS` prefix with uppercase `T`.
        let is_digits = |slice: &[u8]| slice.iter().all(u8::is_ascii_digit);
        let prefix_ok = is_digits(&bytes[0..4])
            && bytes[4] == b'-'
            && is_digits(&bytes[5..7])
            && bytes[7] == b'-'
            && is_digits(&bytes[8..10])
            && bytes[10] == b'T'
            && is_digits(&bytes[11..13])
            && bytes[13] == b':'
            && is_digits(&bytes[14..16])
            && bytes[16] == b':'
            && is_digits(&bytes[17..19]);
        if !prefix_ok {
            return Err(TimeError::InvalidTimestamp(raw.to_owned()));
        }

        // Explicitly reject leap seconds (`:60`) and out-of-range time fields.
        let second = parse_two_digits(bytes[17], bytes[18]);
        if second >= 60 {
            return Err(TimeError::InvalidTimestamp(raw.to_owned()));
        }

        let mut rest = &raw[19..];

        // Optional fractional seconds: `.` followed by 1..=9 ASCII digits.
        if let Some(after_dot) = rest.strip_prefix('.') {
            let frac_len = after_dot.bytes().take_while(u8::is_ascii_digit).count();
            if frac_len == 0 || frac_len > 9 {
                return Err(TimeError::InvalidTimestamp(raw.to_owned()));
            }
            rest = &after_dot[frac_len..];
        }

        // Timezone designator: must be `Z` or `[+-]HH:MM` (excluding `-00:00`).
        if rest.is_empty() {
            return Err(TimeError::AmbiguousTimestamp(raw.to_owned()));
        }
        if rest == "-00:00" {
            return Err(TimeError::AmbiguousTimestamp(raw.to_owned()));
        }
        if rest != "Z" {
            let off = rest.as_bytes();
            let offset_syntax_ok = off.len() == 6
                && matches!(off[0], b'+' | b'-')
                && off[1].is_ascii_digit()
                && off[2].is_ascii_digit()
                && off[3] == b':'
                && off[4].is_ascii_digit()
                && off[5].is_ascii_digit();
            if !offset_syntax_ok {
                return Err(TimeError::InvalidTimestamp(raw.to_owned()));
            }
            let offset_hour = parse_two_digits(off[1], off[2]);
            let offset_min = parse_two_digits(off[4], off[5]);
            if offset_hour > 23 || offset_min > 59 {
                return Err(TimeError::InvalidOffset(raw.to_owned()));
            }
        }

        let parsed = DateTime::parse_from_rfc3339(raw)
            .map_err(|_| TimeError::InvalidTimestamp(raw.to_owned()))?;
        let utc = parsed.with_timezone(&Utc);
        let year = utc.year();
        if !(MIN_YEAR..=MAX_YEAR).contains(&year) {
            return Err(TimeError::OutOfRange);
        }
        Ok(Self(utc))
    }

    /// Constructs a UTC timestamp from Unix epoch nanoseconds within the supported range.
    pub fn from_unix_nanos(nanos: i128) -> Result<Self, TimeError> {
        if !(Self::MIN_UNIX_NANOS..=Self::MAX_UNIX_NANOS).contains(&nanos) {
            return Err(TimeError::OutOfRange);
        }
        let secs =
            i64::try_from(nanos.div_euclid(NANOS_PER_SECOND)).map_err(|_| TimeError::OutOfRange)?;
        let subsec_nanos =
            u32::try_from(nanos.rem_euclid(NANOS_PER_SECOND)).map_err(|_| TimeError::OutOfRange)?;
        let utc = DateTime::from_timestamp(secs, subsec_nanos).ok_or(TimeError::OutOfRange)?;
        let year = utc.year();
        if !(MIN_YEAR..=MAX_YEAR).contains(&year) {
            return Err(TimeError::OutOfRange);
        }
        Ok(Self(utc))
    }

    /// Returns this timestamp as signed nanoseconds since `1970-01-01T00:00:00Z`.
    pub fn as_unix_nanos(self) -> i128 {
        i128::from(self.0.timestamp()) * NANOS_PER_SECOND
            + i128::from(self.0.timestamp_subsec_nanos())
    }

    /// Formats this timestamp in canonical UTC RFC 3339 form with trailing fractional zeros trimmed.
    pub fn to_rfc3339(self) -> String {
        let base = format!(
            "{:04}-{:02}-{:02}T{:02}:{:02}:{:02}",
            self.0.year(),
            self.0.month(),
            self.0.day(),
            self.0.hour(),
            self.0.minute(),
            self.0.second()
        );
        let subsec = self.0.timestamp_subsec_nanos();
        if subsec == 0 {
            format!("{base}Z")
        } else {
            let frac_buf = format!("{subsec:09}");
            let trimmed = frac_buf.trim_end_matches('0');
            format!("{base}.{trimmed}Z")
        }
    }
}

impl fmt::Display for Timestamp {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.to_rfc3339())
    }
}

impl serde::Serialize for Timestamp {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.to_rfc3339())
    }
}

impl<'de> serde::Deserialize<'de> for Timestamp {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let raw = String::deserialize(deserializer)?;
        Self::parse_rfc3339(&raw).map_err(serde::de::Error::custom)
    }
}

fn parse_two_digits(tens: u8, ones: u8) -> u8 {
    (tens - b'0') * 10 + (ones - b'0')
}

/// Abstract clock source injected into domain logic instead of reading ambient wall time.
pub trait Clock {
    /// Returns the current instant according to this clock.
    fn now(&self) -> Timestamp;
}

/// Deterministic clock that always returns a fixed [`Timestamp`].
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct FixedClock {
    instant: Timestamp,
}

impl FixedClock {
    /// Creates a clock pinned to `instant`.
    pub const fn new(instant: Timestamp) -> Self {
        Self { instant }
    }
}

impl Clock for FixedClock {
    fn now(&self) -> Timestamp {
        self.instant
    }
}

/// Explicit event, availability, and processing clocks for deterministic replay.
#[derive(Copy, Clone, Debug, PartialEq, Eq, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ReplayClocks {
    pub event_time: Timestamp,
    pub availability_time: Timestamp,
    pub processing_time: Timestamp,
}

impl ReplayClocks {
    /// Creates a replay clock tuple with distinct event, availability, and processing times.
    pub const fn new(
        event_time: Timestamp,
        availability_time: Timestamp,
        processing_time: Timestamp,
    ) -> Self {
        Self {
            event_time,
            availability_time,
            processing_time,
        }
    }

    /// Creates a replay clock tuple where all three clocks share `instant`.
    pub const fn at_single_instant(instant: Timestamp) -> Self {
        Self::new(instant, instant, instant)
    }
}

/// Bitemporal stamp separating when a fact is effective from when it became known.
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash, serde::Serialize, serde::Deserialize)]
#[serde(deny_unknown_fields)]
pub struct BiTemporalStamp {
    pub effective_at: Timestamp,
    pub known_at: Timestamp,
}

impl BiTemporalStamp {
    /// Creates a bitemporal stamp with explicit `effective_at` and `known_at` instants.
    pub const fn new(effective_at: Timestamp, known_at: Timestamp) -> Self {
        Self {
            effective_at,
            known_at,
        }
    }

    /// Returns `true` if this record was known at or before `as_of`.
    pub fn is_available_at(&self, as_of: Timestamp) -> bool {
        self.known_at <= as_of
    }
}

/// Immutable event-identified record carrying a [`BiTemporalStamp`] and typed payload.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct VersionedRecord<T> {
    pub id: EventId,
    pub stamp: BiTemporalStamp,
    pub payload: T,
}

/// Selects records known at or before `availability_time` and stably deduplicates by [`EventId`].
pub fn select_available<T: Clone>(
    records: &[VersionedRecord<T>],
    availability_time: Timestamp,
) -> Vec<VersionedRecord<T>> {
    let available = records
        .iter()
        .filter(|rec| rec.stamp.is_available_at(availability_time))
        .map(|rec| (rec.id.clone(), rec.clone()))
        .collect();
    deduplicate_by_id(available)
        .into_iter()
        .map(|(_, rec)| rec)
        .collect()
}
