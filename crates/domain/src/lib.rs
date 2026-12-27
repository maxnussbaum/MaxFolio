//! Domain types enforcing exact units, precision, and explicit rounding policies.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod capability;
pub mod clock;
pub mod decision;
pub mod execution_mode;
pub mod identity;
pub mod rule_pack;
pub mod sleeve;
pub mod snapshot;
pub mod strategy_dsl;
pub mod units;

pub use capability::{
    CapabilityDeclaration, CapabilityError, EnvironmentCapabilities, ExecutionFeature,
    ExecutionMode, InstrumentClass, MarketDataCapability, RiskModelKind, validate_capabilities,
};
pub use clock::{
    BiTemporalStamp, Clock, FixedClock, ReplayClocks, TimeError, Timestamp, VersionedRecord,
    select_available,
};
pub use decision::{
    DECISION_SCHEMA_VERSION, DecisionError, DecisionKind, DoNothingReason,
    ProposedDecisionEnvelope, TargetAllocation,
};
pub use execution_mode::{
    EnvironmentTier, ExecutionModeError, ExecutionPortKind, IntradaySchedulePolicy,
    MIN_INTRADAY_INTERVAL_SECONDS, ModePolicy, ModeTransitionRequest, QUEUE_LIVE, QUEUE_RESEARCH,
    QUEUE_SHADOW, QUEUE_SIMULATED, assert_port_access, list_mode_policies, policy_for_mode,
    validate_intraday_schedule, validate_mode_transition,
};
pub use identity::{
    AccountId, AllocationNodeId, ContentHash, DecisionId, EventId, IdentityError, InstrumentId,
    JournalEntryId, LedgerAccountId, MAX_ID_LEN, ObservationId, OwnerId, PortfolioId, RulePackId,
    SleeveId, SnapshotId, StrategyId, StrategyInstanceId, deduplicate_by_id, sha256_hex,
};
pub use rule_pack::{
    RulePackEnvelope, RulePackError, RulePackFormat, RulePackKind, RulePackPayload,
    ValidatedRulePack, parse_rule_pack, validate_non_overlapping_packs,
    validate_rule_pack_envelope,
};
pub use sleeve::{
    ApprovalPolicy, BenchmarkConfig, Cadence, CapitalBudget, CashConfig, ConcentrationConfig,
    CostAndTaxConfig, DriftConfig, ExposureConfig, GovernanceConfig, LeverageAndShortingConfig,
    LiquidityConfig, Owner, Portfolio, RiskBudget, RiskConfig, ScheduleConfig, SleeveConfig,
    SleeveError, StrategyInstance, StrategySleeve, TaxAwarenessMode,
};
pub use snapshot::{
    AccountSnapshot, AllocationEntry, AllocationGroup, EvidenceRef, PortfolioSnapshot, Position,
    PositionSignPolicy, SnapshotError, Weight,
};
pub use strategy_dsl::{
    CompiledStrategyIr, DslFormat, RebalanceTrigger, SignalOp, StrategyDslDocument,
    StrategyDslError, StrategyPreferences, UniverseSelector, WeightingBlock, compile_strategy_doc,
    compile_strategy_dsl,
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
