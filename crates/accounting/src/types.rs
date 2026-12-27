//! Pure double-entry accounting domain types and error definitions.

use std::fmt;

use maxfolio_domain::{
    ContentHash, CurrencyCode, DomainError, IdentityError, InstrumentId, JournalEntryId,
    LedgerAccountId, Money, Quantity, Timestamp,
};
use serde::{Deserialize, Serialize};

/// Maximum permitted length in bytes for idempotency keys and external event IDs.
pub const MAX_KEY_LEN: usize = 128;

/// Error returned when validating, posting, reversing, or converting ledger records.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AccountingError {
    EmptyJournal,
    InsufficientLines,
    NonPositiveAmount,
    CurrencyMismatch {
        expected: CurrencyCode,
        actual: CurrencyCode,
    },
    EnvironmentMismatch {
        expected: LedgerEnvironment,
        actual: LedgerEnvironment,
    },
    UnbalancedCurrency {
        currency: CurrencyCode,
        debits: String,
        credits: String,
    },
    InvalidAccountType(String),
    InvalidEntrySide(String),
    InvalidEnvironment(String),
    InvalidField {
        field: &'static str,
        reason: &'static str,
    },
    InvalidFxRate,
    ZeroFxRate,
    SameFxCurrency,
    SelfReversal,
    InsufficientPosition {
        account_id: String,
        instrument_id: String,
        available: String,
        requested: String,
    },
    LotNotFound(String),
    LotHeld {
        lot_id: String,
        reason: &'static str,
    },
    InvalidSplitRatio,
    NegativeBasis,
    DuplicateEventId(String),
    DuplicateLotId(String),
    TransferMismatch {
        transfer_id: String,
        reason: &'static str,
    },
    BorrowingNotApproved {
        sleeve_id: String,
        deficit: String,
        approved_limit: String,
    },
    ReservationExceeded {
        account_id: String,
        currency: CurrencyCode,
        available: String,
        requested: String,
    },
    ReservationNotFound(String),
    ReconciliationMismatch {
        scope: &'static str,
        key: String,
        physical: String,
        virtual_sum: String,
    },
    InvalidAllocationWeights {
        reason: &'static str,
    },
    UnknownSleeve(String),
    ReconciliationBlocked {
        scope: &'static str,
        key: String,
        reason: String,
    },
    DiscrepancyNotFound(String),
    DiscrepancyNotVerified(String),
    StaleSnapshot {
        decision_type: String,
        age_seconds: i64,
        max_age_seconds: i64,
    },
    InvalidDesignation(String),
    Domain(DomainError),
    Identity(IdentityError),
    Overflow,
}

impl fmt::Display for AccountingError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::EmptyJournal => write!(f, "journal entry must contain at least two lines"),
            Self::InsufficientLines => write!(f, "journal entry must contain at least two lines"),
            Self::NonPositiveAmount => write!(
                f,
                "journal line amount must be strictly positive and quantity movement must be non-zero"
            ),
            Self::CurrencyMismatch { expected, actual } => {
                write!(f, "currency mismatch: expected {expected}, got {actual}")
            }
            Self::EnvironmentMismatch { expected, actual } => {
                write!(
                    f,
                    "environment mismatch: expected {}, got {}",
                    expected.as_str(),
                    actual.as_str()
                )
            }
            Self::UnbalancedCurrency {
                currency,
                debits,
                credits,
            } => write!(
                f,
                "unbalanced journal for currency {currency}: debits={debits}, credits={credits}"
            ),
            Self::InvalidAccountType(raw) => write!(f, "invalid account type: {raw:?}"),
            Self::InvalidEntrySide(raw) => write!(f, "invalid entry side: {raw:?}"),
            Self::InvalidEnvironment(raw) => write!(f, "invalid ledger environment: {raw:?}"),
            Self::InvalidField { field, reason } => write!(f, "invalid {field}: {reason}"),
            Self::InvalidFxRate => write!(f, "FX rate must be strictly positive"),
            Self::ZeroFxRate => write!(f, "FX rate must not be zero"),
            Self::SameFxCurrency => write!(f, "FX base and quote currencies must differ"),
            Self::SelfReversal => write!(f, "a journal entry cannot reverse itself"),
            Self::InsufficientPosition {
                account_id,
                instrument_id,
                available,
                requested,
            } => write!(
                f,
                "insufficient position for {account_id}/{instrument_id}: available={available}, requested={requested}"
            ),
            Self::LotNotFound(lot_id) => write!(f, "tax lot not found: {lot_id}"),
            Self::LotHeld { lot_id, reason } => write!(f, "tax lot {lot_id} is held: {reason}"),
            Self::InvalidSplitRatio => {
                write!(f, "split numerator and denominator must both be positive")
            }
            Self::NegativeBasis => write!(f, "cost basis must not be negative"),
            Self::DuplicateEventId(event_id) => {
                write!(f, "duplicate position event id: {event_id}")
            }
            Self::DuplicateLotId(lot_id) => write!(f, "duplicate tax lot id: {lot_id}"),
            Self::TransferMismatch {
                transfer_id,
                reason,
            } => write!(f, "transfer {transfer_id} mismatch: {reason}"),
            Self::BorrowingNotApproved {
                sleeve_id,
                deficit,
                approved_limit,
            } => write!(
                f,
                "virtual borrowing not approved for sleeve {sleeve_id}: deficit={deficit}, approved_limit={approved_limit}"
            ),
            Self::ReservationExceeded {
                account_id,
                currency,
                available,
                requested,
            } => write!(
                f,
                "reservation exceeded for {account_id}/{currency}: available={available}, requested={requested}"
            ),
            Self::ReservationNotFound(reservation_id) => {
                write!(f, "reservation not found: {reservation_id}")
            }
            Self::ReconciliationMismatch {
                scope,
                key,
                physical,
                virtual_sum,
            } => write!(
                f,
                "virtual-to-physical reconciliation mismatch ({scope}) for {key}: physical={physical}, virtual_sum={virtual_sum}"
            ),
            Self::InvalidAllocationWeights { reason } => {
                write!(f, "invalid allocation weights: {reason}")
            }
            Self::UnknownSleeve(sleeve_id) => write!(f, "unknown sleeve: {sleeve_id}"),
            Self::ReconciliationBlocked { scope, key, reason } => {
                write!(f, "reconciliation blocked ({scope}) for {key}: {reason}")
            }
            Self::DiscrepancyNotFound(id) => write!(f, "discrepancy not found: {id}"),
            Self::DiscrepancyNotVerified(id) => {
                write!(
                    f,
                    "discrepancy {id} cannot be resolved without verified clean reconciliation"
                )
            }
            Self::StaleSnapshot {
                decision_type,
                age_seconds,
                max_age_seconds,
            } => write!(
                f,
                "stale snapshot for {decision_type}: age={age_seconds}s > max={max_age_seconds}s"
            ),
            Self::InvalidDesignation(reason) => write!(f, "invalid position designation: {reason}"),
            Self::Domain(err) => write!(f, "{err}"),
            Self::Identity(err) => write!(f, "{err}"),
            Self::Overflow => write!(f, "accounting arithmetic overflow"),
        }
    }
}

impl std::error::Error for AccountingError {}

impl From<DomainError> for AccountingError {
    fn from(value: DomainError) -> Self {
        Self::Domain(value)
    }
}

impl From<IdentityError> for AccountingError {
    fn from(value: IdentityError) -> Self {
        Self::Identity(value)
    }
}

/// Isolated execution environment for accounting records (matches M02c/M04a/M04b).
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum LedgerEnvironment {
    Research,
    Simulated,
    Shadow,
    Live,
}

impl LedgerEnvironment {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Research => "research",
            Self::Simulated => "simulated",
            Self::Shadow => "shadow",
            Self::Live => "live",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "research" => Ok(Self::Research),
            "simulated" => Ok(Self::Simulated),
            "shadow" => Ok(Self::Shadow),
            "live" => Ok(Self::Live),
            _ => Err(AccountingError::InvalidEnvironment(raw.to_owned())),
        }
    }
}

/// Closed chart-of-accounts classification.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum AccountType {
    Asset,
    Liability,
    Equity,
    Income,
    Expense,
    Clearing,
}

impl AccountType {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Asset => "asset",
            Self::Liability => "liability",
            Self::Equity => "equity",
            Self::Income => "income",
            Self::Expense => "expense",
            Self::Clearing => "clearing",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "asset" => Ok(Self::Asset),
            "liability" => Ok(Self::Liability),
            "equity" => Ok(Self::Equity),
            "income" => Ok(Self::Income),
            "expense" => Ok(Self::Expense),
            "clearing" => Ok(Self::Clearing),
            _ => Err(AccountingError::InvalidAccountType(raw.to_owned())),
        }
    }

    /// Returns `true` for debit-normal accounts (`Asset`, `Expense`).
    pub const fn normal_balance_is_debit(self) -> bool {
        matches!(self, Self::Asset | Self::Expense)
    }
}

/// Double-entry posting side.
#[derive(Debug, Clone, Copy, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum EntrySide {
    Debit,
    Credit,
}

impl EntrySide {
    pub const fn as_str(self) -> &'static str {
        match self {
            Self::Debit => "debit",
            Self::Credit => "credit",
        }
    }

    pub fn parse(raw: &str) -> Result<Self, AccountingError> {
        match raw {
            "debit" => Ok(Self::Debit),
            "credit" => Ok(Self::Credit),
            _ => Err(AccountingError::InvalidEntrySide(raw.to_owned())),
        }
    }

    /// Returns the opposite double-entry side.
    pub const fn opposite(self) -> Self {
        match self {
            Self::Debit => Self::Credit,
            Self::Credit => Self::Debit,
        }
    }
}

/// Strictly single-currency chart-of-accounts ledger account.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct LedgerAccount {
    pub id: LedgerAccountId,
    pub account_type: AccountType,
    pub currency: CurrencyCode,
    pub code: String,
}

impl LedgerAccount {
    pub fn new(
        id: LedgerAccountId,
        account_type: AccountType,
        currency: CurrencyCode,
        code: String,
    ) -> Result<Self, AccountingError> {
        let trimmed = code.trim();
        if trimmed.is_empty() || trimmed.len() > 64 {
            return Err(AccountingError::InvalidField {
                field: "code",
                reason: "must be non-empty and at most 64 bytes",
            });
        }
        Ok(Self {
            id,
            account_type,
            currency,
            code: trimmed.to_owned(),
        })
    }
}

/// Single monetary double-entry posting line. `amount` must be strictly positive.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct JournalLine {
    pub account_id: LedgerAccountId,
    pub account_type: AccountType,
    pub side: EntrySide,
    pub amount: Money,
    pub memo: Option<String>,
}

/// Independent non-currency quantity movement attached to a journal entry (`Q177`).
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct QuantityMovement {
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub quantity: Quantity,
}

/// Unvalidated draft passed into [`crate::post_journal`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct JournalEntryDraft {
    pub entry_id: JournalEntryId,
    pub environment: LedgerEnvironment,
    pub idempotency_key: String,
    pub external_event_id: Option<String>,
    pub effective_at: Timestamp,
    pub recorded_at: Timestamp,
    pub reverses_entry_id: Option<JournalEntryId>,
    pub description: String,
    pub lines: Vec<JournalLine>,
    pub quantities: Vec<QuantityMovement>,
}

/// Validated, immutable, hash-pinned balanced journal entry.
#[derive(Debug, Clone, PartialEq, Eq)]
pub struct JournalEntry {
    pub entry_id: JournalEntryId,
    pub environment: LedgerEnvironment,
    pub idempotency_key: String,
    pub external_event_id: Option<String>,
    pub effective_at: Timestamp,
    pub recorded_at: Timestamp,
    pub reverses_entry_id: Option<JournalEntryId>,
    pub description: String,
    pub lines: Vec<JournalLine>,
    pub quantities: Vec<QuantityMovement>,
    pub content_hash: ContentHash,
}

/// Canonical JSON-serializable view of a journal line for hashing and FFI.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalJournalLine {
    pub account_id: LedgerAccountId,
    pub account_type: AccountType,
    pub side: EntrySide,
    pub amount: String,
    pub currency: CurrencyCode,
    pub scale: u8,
    pub memo: Option<String>,
}

/// Canonical JSON-serializable view of a quantity movement for hashing and FFI.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalQuantityMovement {
    pub account_id: LedgerAccountId,
    pub instrument_id: InstrumentId,
    pub quantity: String,
    pub scale: u8,
}

/// Canonical JSON-serializable view of a posted journal entry for hashing and FFI.
#[derive(Debug, Clone, PartialEq, Eq, Serialize, Deserialize)]
pub struct CanonicalJournalEntry {
    pub entry_id: JournalEntryId,
    pub environment: LedgerEnvironment,
    pub idempotency_key: String,
    pub external_event_id: Option<String>,
    pub effective_at: Timestamp,
    pub recorded_at: Timestamp,
    pub reverses_entry_id: Option<JournalEntryId>,
    pub description: String,
    pub lines: Vec<CanonicalJournalLine>,
    pub quantities: Vec<CanonicalQuantityMovement>,
    pub content_hash: ContentHash,
}
