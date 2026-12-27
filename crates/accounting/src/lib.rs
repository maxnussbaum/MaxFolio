//! Pure double-entry accounting ledger, linked reversals, and explicit FX conversion.

pub mod fx;
pub mod journal;
#[cfg(kani)]
pub mod kani_proofs;
pub mod kernels;
pub mod projections;
pub mod reconciliation;
pub mod types;
pub mod virtual_ownership;

pub use fx::{FxConversionResult, FxRate, convert_fx};
pub use journal::{
    build_reversal, compute_account_balances, post_journal, to_canonical_entry,
    verify_ledger_balanced,
};
pub use projections::{
    CanonicalPositionEvent, CanonicalPositionEventPayload, CanonicalPositionProjection,
    CanonicalRealizedEventRecord, CanonicalReplayResult, CanonicalResidualCashBalance,
    CanonicalTaxLot, CanonicalTransferredLot, DistributionKind, LotHoldFlag, LotSelectionMethod,
    LotStatus, PositionEvent, PositionEventPayload, PositionProjection, ProjectionViewMode,
    RealizedEventRecord, ReplayPolicy, ReplayResult, ResidualCashBalance, TaxLot, TransferredLot,
    allocate_pro_rata_basis, compare_replay_results, hash_position_event, replay_positions,
    to_canonical_event, to_canonical_replay_result, verify_replay_conservation,
};
pub use reconciliation::{
    BlockDecision, DecisionType, DiscrepancyKind, DiscrepancyRecord, DiscrepancySeverity,
    DiscrepancyStatus, ExternalBrokerSnapshot, ExternalCashSnapshot, ExternalLotSnapshot,
    ExternalPositionSnapshot, ExternalTradeRecord, FreshnessCheckResult, HistoryCompletenessFlag,
    ImpactScope, InternalCashState, InternalLotState, InternalPositionState,
    InternalVirtualCashState, InternalVirtualPositionState, InvariantCheckResult, PendingPlanRef,
    PlanInvalidationRecord, PositionDesignation, PositionDesignationKind, ReconciliationMode,
    ReconciliationPolicy, ReconciliationRequest, ReconciliationResult, check_financial_invariants,
    evaluate_decision_freshness, evaluate_operation_block, reconcile_external_snapshot,
};
pub use types::{
    AccountType, AccountingError, CanonicalJournalEntry, CanonicalJournalLine,
    CanonicalQuantityMovement, EntrySide, JournalEntry, JournalEntryDraft, JournalLine,
    LedgerAccount, LedgerEnvironment, MAX_KEY_LEN, QuantityMovement,
};
pub use virtual_ownership::{
    BorrowingApproval, PhysicalCashBalance, PhysicalPositionBalance, ResidualDistributionMode,
    SleeveAllocationWeight, SleeveFillIntent, VirtualAllocationPolicy, VirtualAuditEntry,
    VirtualEventPayload, VirtualOwnershipEvent, VirtualOwnershipReplayResult, VirtualReservation,
    VirtualRoundingResidual, VirtualSleeveCash, VirtualSleevePosition, allocate_across_sleeves,
    hash_virtual_event, replay_virtual_ownership, verify_virtual_reconciliation,
};
