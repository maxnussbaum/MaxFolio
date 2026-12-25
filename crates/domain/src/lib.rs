//! Domain types enforcing exact units, precision, and explicit rounding policies.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod units;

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
