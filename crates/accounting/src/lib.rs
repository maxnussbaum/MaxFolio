//! Pure double-entry accounting ledger, linked reversals, and explicit FX conversion.

pub mod fx;
pub mod journal;
#[cfg(kani)]
pub mod kani_proofs;
pub mod kernels;
pub mod projections;
pub mod types;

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
pub use types::{
    AccountType, AccountingError, CanonicalJournalEntry, CanonicalJournalLine,
    CanonicalQuantityMovement, EntrySide, JournalEntry, JournalEntryDraft, JournalLine,
    LedgerAccount, LedgerEnvironment, MAX_KEY_LEN, QuantityMovement,
};
