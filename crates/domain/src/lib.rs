//! Domain types enforcing exact units, precision, and explicit rounding policies.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

pub mod allocation_tree;
pub mod calendar;
pub mod capability;
pub mod clock;
pub mod decision;
pub mod execution_mode;
pub mod holdings_macro;
pub mod identity;
pub mod instrument;
pub mod price_history;
pub mod rule_pack;
pub mod sleeve;
pub mod snapshot;
pub mod strategy_dsl;
pub mod units;

pub use allocation_tree::{
    AllocationNodeKind, AllocationTreeError, AllocationTreeNode, AllocationTreeTemplate, NodeRole,
    TemplateFormat, clone_allocation_template, compute_allocation_template_hash,
    parse_allocation_template, validate_allocation_template,
};
pub use calendar::{
    CalendarDayEntry, CalendarError, CalendarKind, CalendarLayer, CalendarLayerInput,
    CalendarTierKind, DayStatus, InstrumentDayContext, ResolvedDay, SessionKind, SessionWindow,
    SettlementDateResult, UnifiedEventKind, compute_calendar_layer_hash, compute_settlement_date,
    parse_calendar_layer, resolve_day, resolve_instrument_day, validate_calendar_layer_input,
};
pub use capability::{
    CapabilityDeclaration, CapabilityError, EnvironmentCapabilities, EtfWrapperProfile,
    EtfWrapperTrait, ExecutionFeature, ExecutionMode, InstrumentClass, MarketDataCapability,
    RiskModelKind, validate_capabilities,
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
pub use instrument::{
    CalendarBinding, EnrichmentStage, InstrumentError, InstrumentRecord, MAX_SETTLEMENT_CYCLE_DAYS,
    MAX_SYMBOL_LEN, MarketDataTier, Symbol, SymbolMapping, VenueMic, resolve_calendar_binding,
    resolve_symbol, validate_local_cutoff, validate_non_overlapping_calendar_bindings,
    validate_non_overlapping_symbol_mappings,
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
