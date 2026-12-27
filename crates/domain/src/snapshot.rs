//! Immutable, fail-closed portfolio snapshots and exact simplex allocation weights.
//!
//! All types in this module are pure, deterministic, and independent from I/O,
//! wall-clock time, and floating-point arithmetic.

use std::cmp::Ordering;
use std::collections::{BTreeMap, BTreeSet};
use std::fmt;

use crate::clock::{BiTemporalStamp, ReplayClocks, Timestamp};
use crate::identity::{
    AccountId, AllocationNodeId, EventId, InstrumentId, ObservationId, SnapshotId,
};
use crate::units::{CurrencyCode, FixedDecimal, Money, Quantity};

/// Validation error returned when constructing a [`Weight`], [`AllocationGroup`],
/// [`AccountSnapshot`], or [`PortfolioSnapshot`].
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum SnapshotError {
    InvalidWeight {
        reason: String,
    },
    EmptyAllocationGroup {
        parent_id: AllocationNodeId,
    },
    DuplicateAllocationChild {
        parent_id: AllocationNodeId,
        child_id: AllocationNodeId,
    },
    WeightScaleMismatch {
        parent_id: AllocationNodeId,
        expected_scale: u8,
        actual_scale: u8,
    },
    WeightSumMismatch {
        parent_id: AllocationNodeId,
        actual_sum: String,
        expected_sum: String,
    },
    DuplicateAccount {
        account_id: AccountId,
    },
    DuplicatePosition {
        account_id: AccountId,
        instrument_id: InstrumentId,
    },
    DuplicateAllocationParent {
        parent_id: AllocationNodeId,
    },
    CurrencyMismatch {
        account_id: AccountId,
        expected: CurrencyCode,
        actual: CurrencyCode,
    },
    NegativeCash {
        account_id: AccountId,
        amount: String,
    },
    NegativePosition {
        account_id: AccountId,
        instrument_id: InstrumentId,
        quantity: String,
    },
    FutureEvidence {
        event_id: EventId,
        known_at: Timestamp,
        availability_time: Timestamp,
    },
    ConflictingEvidence {
        event_id: EventId,
    },
    ArithmeticOverflow(String),
}

impl fmt::Display for SnapshotError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidWeight { reason } => write!(f, "invalid weight: {reason}"),
            Self::EmptyAllocationGroup { parent_id } => {
                write!(f, "allocation group {parent_id} must not be empty")
            }
            Self::DuplicateAllocationChild {
                parent_id,
                child_id,
            } => write!(
                f,
                "duplicate allocation child {child_id} in group {parent_id}"
            ),
            Self::WeightScaleMismatch {
                parent_id,
                expected_scale,
                actual_scale,
            } => write!(
                f,
                "weight scale mismatch in group {parent_id}: expected {expected_scale}, got {actual_scale}"
            ),
            Self::WeightSumMismatch {
                parent_id,
                actual_sum,
                expected_sum,
            } => write!(
                f,
                "weight sum mismatch in group {parent_id}: sum is {actual_sum}, expected {expected_sum}"
            ),
            Self::DuplicateAccount { account_id } => {
                write!(f, "duplicate account {account_id} in snapshot")
            }
            Self::DuplicatePosition {
                account_id,
                instrument_id,
            } => write!(
                f,
                "duplicate position {instrument_id} in account {account_id}"
            ),
            Self::DuplicateAllocationParent { parent_id } => {
                write!(f, "duplicate allocation parent {parent_id} in snapshot")
            }
            Self::CurrencyMismatch {
                account_id,
                expected,
                actual,
            } => write!(
                f,
                "currency mismatch in account {account_id}: expected {expected}, got {actual}"
            ),
            Self::NegativeCash { account_id, amount } => {
                write!(
                    f,
                    "negative cash {amount} disallowed under LongOnly policy in account {account_id}"
                )
            }
            Self::NegativePosition {
                account_id,
                instrument_id,
                quantity,
            } => write!(
                f,
                "negative position quantity {quantity} for {instrument_id} disallowed under LongOnly policy in account {account_id}"
            ),
            Self::FutureEvidence {
                event_id,
                known_at,
                availability_time,
            } => write!(
                f,
                "future evidence {event_id}: known_at {known_at} is after availability_time {availability_time}"
            ),
            Self::ConflictingEvidence { event_id } => {
                write!(f, "conflicting evidence entries for event_id {event_id}")
            }
            Self::ArithmeticOverflow(reason) => {
                write!(f, "snapshot arithmetic overflow: {reason}")
            }
        }
    }
}

impl std::error::Error for SnapshotError {}

/// Policy controlling whether negative cash balances and short positions are permitted.
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Hash)]
pub enum PositionSignPolicy {
    #[default]
    LongOnly,
    AllowSigned,
}

/// Exact allocation weight constrained to the closed interval `[0, 1]`.
#[derive(Copy, Clone, Debug, PartialEq, Eq)]
pub struct Weight(FixedDecimal);

impl Weight {
    /// Strictly parses a base-10 decimal weight literal in `[0, 1]` at `scale <= MAX_SCALE`.
    pub fn parse(raw: &str, scale: u8) -> Result<Self, SnapshotError> {
        let value =
            FixedDecimal::parse(raw, scale).map_err(|err| SnapshotError::InvalidWeight {
                reason: err.to_string(),
            })?;
        Self::from_decimal(value)
    }

    /// Validates an existing [`FixedDecimal`] as a weight in `[0, 1]`.
    pub fn from_decimal(value: FixedDecimal) -> Result<Self, SnapshotError> {
        if value.is_negative() {
            return Err(SnapshotError::InvalidWeight {
                reason: format!(
                    "weight must be non-negative, got {}",
                    value.to_decimal_string()
                ),
            });
        }
        let one = FixedDecimal::one(value.scale()).map_err(|err| SnapshotError::InvalidWeight {
            reason: err.to_string(),
        })?;
        let cmp = value
            .checked_cmp(&one)
            .map_err(|err| SnapshotError::InvalidWeight {
                reason: err.to_string(),
            })?;
        if cmp == Ordering::Greater {
            return Err(SnapshotError::InvalidWeight {
                reason: format!("weight must be <= 1, got {}", value.to_decimal_string()),
            });
        }
        Ok(Self(value))
    }

    /// Returns the underlying fixed decimal value.
    pub fn value(&self) -> &FixedDecimal {
        &self.0
    }

    /// Returns the fractional scale.
    pub fn scale(&self) -> u8 {
        self.0.scale()
    }

    /// Formats the weight with exact trailing zeros matching `self.scale()`.
    pub fn to_decimal_string(&self) -> String {
        self.0.to_decimal_string()
    }
}

impl serde::Serialize for Weight {
    fn serialize<S: serde::Serializer>(&self, serializer: S) -> Result<S::Ok, S::Error> {
        #[derive(serde::Serialize)]
        struct WeightRepr {
            value: String,
            scale: u8,
        }
        WeightRepr {
            value: self.to_decimal_string(),
            scale: self.scale(),
        }
        .serialize(serializer)
    }
}

impl<'de> serde::Deserialize<'de> for Weight {
    fn deserialize<D: serde::Deserializer<'de>>(deserializer: D) -> Result<Self, D::Error> {
        #[derive(serde::Deserialize)]
        #[serde(deny_unknown_fields)]
        struct WeightRepr {
            value: String,
            scale: u8,
        }
        let repr = WeightRepr::deserialize(deserializer)?;
        Self::parse(&repr.value, repr.scale).map_err(serde::de::Error::custom)
    }
}

/// Immutable position holding within an account snapshot.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Position {
    instrument_id: InstrumentId,
    quantity: Quantity,
    market_value: Money,
}

impl Position {
    /// Constructs an immutable position record.
    pub fn new(instrument_id: InstrumentId, quantity: Quantity, market_value: Money) -> Self {
        Self {
            instrument_id,
            quantity,
            market_value,
        }
    }

    /// Returns the instrument identifier.
    pub fn instrument_id(&self) -> &InstrumentId {
        &self.instrument_id
    }

    /// Returns the held quantity.
    pub fn quantity(&self) -> &Quantity {
        &self.quantity
    }

    /// Returns the market value of the position.
    pub fn market_value(&self) -> &Money {
        &self.market_value
    }
}

/// Immutable snapshot of a single physical brokerage account.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AccountSnapshot {
    account_id: AccountId,
    cash: Money,
    positions: Vec<Position>,
}

impl AccountSnapshot {
    /// Constructs a validated account snapshot, rejecting duplicate `instrument_id` entries.
    pub fn new(
        account_id: AccountId,
        cash: Money,
        positions: Vec<Position>,
    ) -> Result<Self, SnapshotError> {
        let mut seen = BTreeSet::new();
        for pos in &positions {
            if !seen.insert(pos.instrument_id.clone()) {
                return Err(SnapshotError::DuplicatePosition {
                    account_id,
                    instrument_id: pos.instrument_id.clone(),
                });
            }
        }
        Ok(Self {
            account_id,
            cash,
            positions,
        })
    }

    /// Returns the account identifier.
    pub fn account_id(&self) -> &AccountId {
        &self.account_id
    }

    /// Returns the account cash balance.
    pub fn cash(&self) -> &Money {
        &self.cash
    }

    /// Returns the account positions slice.
    pub fn positions(&self) -> &[Position] {
        &self.positions
    }
}

/// Single child weight entry within an [`AllocationGroup`].
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AllocationEntry {
    child_id: AllocationNodeId,
    weight: Weight,
}

impl AllocationEntry {
    /// Constructs an allocation entry pairing a child node with a validated [`Weight`].
    pub fn new(child_id: AllocationNodeId, weight: Weight) -> Self {
        Self { child_id, weight }
    }

    /// Returns the child node identifier.
    pub fn child_id(&self) -> &AllocationNodeId {
        &self.child_id
    }

    /// Returns the child allocation weight.
    pub fn weight(&self) -> Weight {
        self.weight
    }
}

/// Simplex-validated allocation group whose child weights sum to exactly `1`.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AllocationGroup {
    parent_id: AllocationNodeId,
    entries: Vec<AllocationEntry>,
}

impl AllocationGroup {
    /// Constructs a validated allocation group.
    ///
    /// Rejects empty groups, duplicate child identifiers, mixed weight scales,
    /// and any weight sum not strictly equal to `1`.
    pub fn new(
        parent_id: AllocationNodeId,
        entries: Vec<AllocationEntry>,
    ) -> Result<Self, SnapshotError> {
        let Some(first) = entries.first() else {
            return Err(SnapshotError::EmptyAllocationGroup { parent_id });
        };

        let expected_scale = first.weight.scale();
        let mut seen = BTreeSet::new();
        let mut sum = FixedDecimal::zero(expected_scale)
            .map_err(|err| SnapshotError::ArithmeticOverflow(err.to_string()))?;

        for entry in &entries {
            if !seen.insert(entry.child_id.clone()) {
                return Err(SnapshotError::DuplicateAllocationChild {
                    parent_id,
                    child_id: entry.child_id.clone(),
                });
            }
            if entry.weight.scale() != expected_scale {
                return Err(SnapshotError::WeightScaleMismatch {
                    parent_id,
                    expected_scale,
                    actual_scale: entry.weight.scale(),
                });
            }
            sum = sum
                .checked_add(entry.weight.value())
                .map_err(|err| SnapshotError::ArithmeticOverflow(err.to_string()))?;
        }

        let one = FixedDecimal::one(expected_scale)
            .map_err(|err| SnapshotError::ArithmeticOverflow(err.to_string()))?;
        let cmp = sum
            .checked_cmp(&one)
            .map_err(|err| SnapshotError::ArithmeticOverflow(err.to_string()))?;
        if cmp != Ordering::Equal {
            return Err(SnapshotError::WeightSumMismatch {
                parent_id,
                actual_sum: sum.to_decimal_string(),
                expected_sum: one.to_decimal_string(),
            });
        }

        Ok(Self { parent_id, entries })
    }

    /// Returns the parent node identifier.
    pub fn parent_id(&self) -> &AllocationNodeId {
        &self.parent_id
    }

    /// Returns the validated allocation entries slice.
    pub fn entries(&self) -> &[AllocationEntry] {
        &self.entries
    }
}

/// Provenance reference linking a snapshot to an immutable domain event and bitemporal stamp.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct EvidenceRef {
    event_id: EventId,
    observation_id: Option<ObservationId>,
    stamp: BiTemporalStamp,
}

impl EvidenceRef {
    /// Constructs an evidence reference.
    pub fn new(
        event_id: EventId,
        observation_id: Option<ObservationId>,
        stamp: BiTemporalStamp,
    ) -> Self {
        Self {
            event_id,
            observation_id,
            stamp,
        }
    }

    /// Returns the referenced domain event identifier.
    pub fn event_id(&self) -> &EventId {
        &self.event_id
    }

    /// Returns the optional observation identifier.
    pub fn observation_id(&self) -> Option<&ObservationId> {
        self.observation_id.as_ref()
    }

    /// Returns the bitemporal stamp of the evidence.
    pub fn stamp(&self) -> BiTemporalStamp {
        self.stamp
    }
}

/// Immutable, point-in-time portfolio snapshot validated fail-closed on construction.
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PortfolioSnapshot {
    snapshot_id: SnapshotId,
    base_currency: CurrencyCode,
    clocks: ReplayClocks,
    sign_policy: PositionSignPolicy,
    accounts: Vec<AccountSnapshot>,
    allocation_groups: Vec<AllocationGroup>,
    evidence: Vec<EvidenceRef>,
}

impl PortfolioSnapshot {
    /// Constructs a validated, immutable portfolio snapshot.
    ///
    /// Enforces single base currency across cash and positions, sign policy limits,
    /// uniqueness of accounts and allocation parents, no future evidence beyond
    /// `clocks.availability_time`, and stable deduplication (with conflict rejection)
    /// of evidence references.
    pub fn new(
        snapshot_id: SnapshotId,
        base_currency: CurrencyCode,
        clocks: ReplayClocks,
        sign_policy: PositionSignPolicy,
        accounts: Vec<AccountSnapshot>,
        allocation_groups: Vec<AllocationGroup>,
        evidence: Vec<EvidenceRef>,
    ) -> Result<Self, SnapshotError> {
        let mut seen_accounts = BTreeSet::new();
        for account in &accounts {
            if !seen_accounts.insert(account.account_id.clone()) {
                return Err(SnapshotError::DuplicateAccount {
                    account_id: account.account_id.clone(),
                });
            }
            if account.cash.currency() != base_currency {
                return Err(SnapshotError::CurrencyMismatch {
                    account_id: account.account_id.clone(),
                    expected: base_currency,
                    actual: account.cash.currency(),
                });
            }
            if sign_policy == PositionSignPolicy::LongOnly && account.cash.amount().is_negative() {
                return Err(SnapshotError::NegativeCash {
                    account_id: account.account_id.clone(),
                    amount: account.cash.to_decimal_string(),
                });
            }
            for pos in &account.positions {
                if pos.market_value.currency() != base_currency {
                    return Err(SnapshotError::CurrencyMismatch {
                        account_id: account.account_id.clone(),
                        expected: base_currency,
                        actual: pos.market_value.currency(),
                    });
                }
                if sign_policy == PositionSignPolicy::LongOnly && pos.quantity.value().is_negative()
                {
                    return Err(SnapshotError::NegativePosition {
                        account_id: account.account_id.clone(),
                        instrument_id: pos.instrument_id.clone(),
                        quantity: pos.quantity.to_decimal_string(),
                    });
                }
            }
        }

        let mut seen_parents = BTreeSet::new();
        for group in &allocation_groups {
            if !seen_parents.insert(group.parent_id.clone()) {
                return Err(SnapshotError::DuplicateAllocationParent {
                    parent_id: group.parent_id.clone(),
                });
            }
        }

        let mut seen_evidence: BTreeMap<EventId, (Option<ObservationId>, BiTemporalStamp)> =
            BTreeMap::new();
        let mut deduped_evidence = Vec::with_capacity(evidence.len());
        let availability_time = clocks.availability_time;
        for ev in evidence {
            if ev.stamp.known_at > availability_time {
                return Err(SnapshotError::FutureEvidence {
                    event_id: ev.event_id,
                    known_at: ev.stamp.known_at,
                    availability_time,
                });
            }
            if let Some(existing) = seen_evidence.get(&ev.event_id) {
                if existing.0 != ev.observation_id || existing.1 != ev.stamp {
                    return Err(SnapshotError::ConflictingEvidence {
                        event_id: ev.event_id,
                    });
                }
                continue;
            }
            seen_evidence.insert(ev.event_id.clone(), (ev.observation_id.clone(), ev.stamp));
            deduped_evidence.push(ev);
        }

        Ok(Self {
            snapshot_id,
            base_currency,
            clocks,
            sign_policy,
            accounts,
            allocation_groups,
            evidence: deduped_evidence,
        })
    }

    /// Returns the snapshot identifier.
    pub fn snapshot_id(&self) -> &SnapshotId {
        &self.snapshot_id
    }

    /// Returns the snapshot base currency.
    pub fn base_currency(&self) -> CurrencyCode {
        self.base_currency
    }

    /// Returns the explicit replay clocks attached to this snapshot.
    pub fn clocks(&self) -> ReplayClocks {
        self.clocks
    }

    /// Returns the position sign policy enforced on construction.
    pub fn sign_policy(&self) -> PositionSignPolicy {
        self.sign_policy
    }

    /// Returns the account snapshots slice.
    pub fn accounts(&self) -> &[AccountSnapshot] {
        &self.accounts
    }

    /// Returns the allocation groups slice.
    pub fn allocation_groups(&self) -> &[AllocationGroup] {
        &self.allocation_groups
    }

    /// Returns the deduplicated provenance evidence slice.
    pub fn evidence(&self) -> &[EvidenceRef] {
        &self.evidence
    }
}
