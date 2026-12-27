//! Typed domain identifiers with strict allowlist validation and deterministic deduplication.

use std::collections::BTreeSet;
use std::fmt;

use serde::{Deserialize, Deserializer, Serialize, Serializer};
use sha2::{Digest, Sha256};

/// Maximum permitted length in bytes for any validated domain identifier.
pub const MAX_ID_LEN: usize = 128;

/// Error returned when a raw identifier violates the domain allowlist.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum IdentityError {
    InvalidId { kind: &'static str, value: String },
}

impl fmt::Display for IdentityError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidId { kind, value } => {
                write!(f, "invalid {kind}: {value:?}")
            }
        }
    }
}

impl std::error::Error for IdentityError {}

fn validate_id(kind: &'static str, raw: &str) -> Result<(), IdentityError> {
    let bytes = raw.as_bytes();
    let Some((&first, rest)) = bytes.split_first() else {
        return Err(IdentityError::InvalidId {
            kind,
            value: raw.to_owned(),
        });
    };
    if bytes.len() > MAX_ID_LEN || !first.is_ascii_alphanumeric() {
        return Err(IdentityError::InvalidId {
            kind,
            value: raw.to_owned(),
        });
    }
    if rest
        .iter()
        .any(|b| !(b.is_ascii_alphanumeric() || matches!(b, b'.' | b'_' | b':' | b'-')))
    {
        return Err(IdentityError::InvalidId {
            kind,
            value: raw.to_owned(),
        });
    }
    Ok(())
}

macro_rules! define_id_type {
    ($name:ident, $doc:literal) => {
        #[doc = $doc]
        #[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash)]
        pub struct $name(String);

        impl $name {
            /// Parses a raw identifier matching `[A-Za-z0-9][A-Za-z0-9._:-]{0,127}`.
            pub fn parse(raw: &str) -> Result<Self, IdentityError> {
                validate_id(stringify!($name), raw)?;
                Ok(Self(raw.to_owned()))
            }

            /// Returns the validated identifier string slice.
            pub fn as_str(&self) -> &str {
                &self.0
            }
        }

        impl fmt::Display for $name {
            fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str(&self.0)
            }
        }

        impl Serialize for $name {
            fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
                serializer.serialize_str(&self.0)
            }
        }

        impl<'de> Deserialize<'de> for $name {
            fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
                let raw = String::deserialize(deserializer)?;
                Self::parse(&raw).map_err(serde::de::Error::custom)
            }
        }
    };
}

define_id_type!(
    AccountId,
    "Validated identifier for a physical brokerage account."
);
define_id_type!(
    SleeveId,
    "Validated identifier for a logical strategy sleeve."
);
define_id_type!(
    StrategyId,
    "Validated identifier for an investment strategy."
);
define_id_type!(
    EventId,
    "Validated identifier for an immutable domain event."
);
define_id_type!(
    ObservationId,
    "Validated identifier for a market or data observation."
);
define_id_type!(
    SnapshotId,
    "Validated identifier for a point-in-time snapshot."
);
define_id_type!(
    InstrumentId,
    "Validated identifier for a tradable or held instrument."
);
define_id_type!(
    AllocationNodeId,
    "Validated identifier for a portfolio or sleeve allocation node."
);
define_id_type!(OwnerId, "Validated identifier for a portfolio owner.");
define_id_type!(PortfolioId, "Validated identifier for a logical portfolio.");
define_id_type!(
    StrategyInstanceId,
    "Validated identifier for a strategy instance within a sleeve."
);
define_id_type!(
    DecisionId,
    "Validated identifier for an immutable proposed decision envelope."
);
define_id_type!(
    RulePackId,
    "Validated identifier for a declarative rule pack."
);
define_id_type!(
    JournalEntryId,
    "Validated identifier for an immutable double-entry journal entry."
);
define_id_type!(
    LedgerAccountId,
    "Validated identifier for a chart-of-accounts ledger account."
);

/// Validated lowercase 64-character hex SHA-256 content hash.
#[derive(Debug, Clone, PartialEq, Eq, PartialOrd, Ord, Hash)]
pub struct ContentHash(String);

impl ContentHash {
    /// Parses a strictly lowercase 64-character hex SHA-256 digest.
    pub fn parse(raw: &str) -> Result<Self, IdentityError> {
        let bytes = raw.as_bytes();
        if bytes.len() != 64
            || bytes
                .iter()
                .any(|b| !(b.is_ascii_digit() || matches!(b, b'a'..=b'f')))
        {
            return Err(IdentityError::InvalidId {
                kind: "ContentHash",
                value: raw.to_owned(),
            });
        }
        Ok(Self(raw.to_owned()))
    }

    /// Returns the hex digest string slice.
    pub fn as_str(&self) -> &str {
        &self.0
    }
}

impl fmt::Display for ContentHash {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.0)
    }
}

impl Serialize for ContentHash {
    fn serialize<S: Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        serializer.serialize_str(&self.0)
    }
}

impl<'de> Deserialize<'de> for ContentHash {
    fn deserialize<D: Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        let raw = String::deserialize(deserializer)?;
        Self::parse(&raw).map_err(serde::de::Error::custom)
    }
}

/// Computes a lowercase hexadecimal SHA-256 [`ContentHash`] over `bytes`.
pub fn sha256_hex(bytes: &[u8]) -> ContentHash {
    const HEX: &[u8; 16] = b"0123456789abcdef";
    let digest = Sha256::digest(bytes);
    let mut out = String::with_capacity(64);
    for byte in digest {
        out.push(HEX[usize::from(byte >> 4)] as char);
        out.push(HEX[usize::from(byte & 0x0f)] as char);
    }
    ContentHash(out)
}

/// Stably deduplicates `(id, value)` pairs by keeping the first occurrence of each identifier.
pub fn deduplicate_by_id<Id: Ord + Clone, T>(items: Vec<(Id, T)>) -> Vec<(Id, T)> {
    let mut seen = BTreeSet::new();
    let mut out = Vec::with_capacity(items.len());
    for (id, value) in items {
        if seen.insert(id.clone()) {
            out.push((id, value));
        }
    }
    out
}
