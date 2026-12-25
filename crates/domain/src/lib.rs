//! Domain types enforcing exact units, precision, and explicit rounding policies.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod clock;
pub mod identity;
pub mod units;

pub use clock::{
    BiTemporalStamp, Clock, FixedClock, ReplayClocks, TimeError, Timestamp, VersionedRecord,
    select_available,
};
pub use identity::{
    AccountId, EventId, IdentityError, MAX_ID_LEN, ObservationId, SleeveId, SnapshotId, StrategyId,
    deduplicate_by_id,
};
pub use units::{
    CurrencyCode, DomainError, FixedDecimal, MAX_SCALE, Money, Quantity, RoundedMoney,
    RoundedQuantity, RoundingMode, RoundingPolicy,
};

#[cfg(test)]
mod tests {
    #[test]
    fn version_matches_workspace_release() {
        assert_eq!(super::VERSION, "0.1.0");
    }
}
