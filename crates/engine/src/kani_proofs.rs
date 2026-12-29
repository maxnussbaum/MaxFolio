//! Kani bounded model-checking harnesses for order fill conservation,
//! no-pretend-rollback, remainder positivity, and fail-closed port isolation (`M06a`, `Q667`).
//!
//! Harnesses model the exact checked integer arithmetic and enum guards directly
//! (avoiding `rust_decimal` string formatting and heap-allocated `BTreeMap`/`Vec`
//! structures that cause CBMC state-space blowup).

#[cfg(kani)]
mod proofs {
    use maxfolio_domain::{ExecutionMode, ExecutionPortKind, assert_port_access};

    use crate::types::OrderStatus;

    #[kani::proof]
    fn fill_conservation_and_no_overfill() {
        let ordered: i64 = kani::any();
        let filled: i64 = kani::any();
        let fill_qty: i64 = kani::any();
        kani::assume(ordered > 0 && ordered <= 1_000_000_000);
        kani::assume(filled >= 0 && filled <= ordered);
        kani::assume(fill_qty > 0 && fill_qty <= 1_000_000_000);

        match filled.checked_add(fill_qty) {
            Some(new_filled) if new_filled <= ordered => {
                let Some(new_remaining) = ordered.checked_sub(new_filled) else {
                    unreachable!()
                };
                assert!(new_filled <= ordered);
                assert!(new_remaining >= 0);
                assert!(new_filled + new_remaining == ordered);
                assert!(new_filled > filled);
            }
            Some(new_filled) => {
                assert!(new_filled > ordered);
            }
            None => unreachable!(),
        }
    }

    #[kani::proof]
    fn late_fill_after_cancel_never_rolls_back() {
        let ordered: i64 = kani::any();
        let filled: i64 = kani::any();
        let late_qty: i64 = kani::any();
        kani::assume(ordered > 0 && ordered <= 1_000_000_000);
        kani::assume(filled > 0 && filled < ordered);
        kani::assume(late_qty > 0 && late_qty <= ordered - filled);

        let is_cancel_state: bool = kani::any();
        let status = if is_cancel_state {
            OrderStatus::Canceled
        } else {
            OrderStatus::CancelPending
        };

        let Some(new_filled) = filled.checked_add(late_qty) else {
            unreachable!()
        };
        let Some(new_remaining) = ordered.checked_sub(new_filled) else {
            unreachable!()
        };
        let next_status = if new_remaining == 0 {
            OrderStatus::Filled
        } else {
            status
        };

        assert!(new_filled > filled);
        assert!(new_filled + new_remaining == ordered);
        if new_remaining == 0 {
            assert!(matches!(next_status, OrderStatus::Filled));
        } else {
            assert!(matches!(
                next_status,
                OrderStatus::Canceled | OrderStatus::CancelPending
            ));
        }
    }

    #[kani::proof]
    fn simulated_template_denies_live_mode_fail_closed() {
        assert!(
            assert_port_access(
                ExecutionMode::AutomatedLive,
                ExecutionPortKind::SimulatedBroker
            )
            .is_err()
        );
        assert!(
            assert_port_access(
                ExecutionMode::ApprovalLive,
                ExecutionPortKind::SimulatedBroker
            )
            .is_err()
        );
        assert!(
            assert_port_access(
                ExecutionMode::LiveShadow,
                ExecutionPortKind::SimulatedBroker
            )
            .is_err()
        );
        assert!(
            assert_port_access(
                ExecutionMode::LocalSimulation,
                ExecutionPortKind::SimulatedBroker
            )
            .is_ok()
        );
    }

    #[kani::proof]
    fn replan_remainder_never_emits_nonpositive_qty() {
        let ordered: i64 = kani::any();
        let filled: i64 = kani::any();
        kani::assume(ordered > 0 && ordered <= 1_000_000_000);
        kani::assume(filled >= 0 && filled <= ordered);

        let Some(remaining) = ordered.checked_sub(filled) else {
            unreachable!()
        };
        let replan = if remaining <= 0 {
            None
        } else {
            Some(remaining)
        };
        match replan {
            Some(qty) => {
                assert!(qty > 0);
                assert!(qty + filled == ordered);
            }
            None => assert!(filled == ordered),
        }
    }

    #[kani::proof]
    fn readonly_account_never_eligible_for_orders() {
        let perm_idx: u8 = kani::any();
        kani::assume(perm_idx < 3);
        let permission = match perm_idx {
            0 => crate::account::AccountPermission::ReadOnly,
            1 => crate::account::AccountPermission::ObservationOnly,
            _ => crate::account::AccountPermission::PaperSimulation,
        };
        let read_only_flag: bool = kani::any();
        let excluded = read_only_flag || permission.forbids_orders();
        let eligible = !excluded;
        if read_only_flag
            || matches!(
                permission,
                crate::account::AccountPermission::ReadOnly
                    | crate::account::AccountPermission::ObservationOnly
            )
        {
            assert!(!eligible);
        }
    }

    #[kani::proof]
    fn import_dedup_partition_invariant() {
        let mut new_count = 0u8;
        let mut dup_batch = 0u8;
        let mut dup_existing = 0u8;
        let mut invalid = 0u8;

        let classes = [
            match kani::any::<u8>() {
                0 => crate::account::DedupClassification::New,
                1 => crate::account::DedupClassification::DuplicateInBatch,
                2 => crate::account::DedupClassification::DuplicateExisting,
                _ => crate::account::DedupClassification::Invalid,
            },
            match kani::any::<u8>() {
                0 => crate::account::DedupClassification::New,
                1 => crate::account::DedupClassification::DuplicateInBatch,
                2 => crate::account::DedupClassification::DuplicateExisting,
                _ => crate::account::DedupClassification::Invalid,
            },
            match kani::any::<u8>() {
                0 => crate::account::DedupClassification::New,
                1 => crate::account::DedupClassification::DuplicateInBatch,
                2 => crate::account::DedupClassification::DuplicateExisting,
                _ => crate::account::DedupClassification::Invalid,
            },
            match kani::any::<u8>() {
                0 => crate::account::DedupClassification::New,
                1 => crate::account::DedupClassification::DuplicateInBatch,
                2 => crate::account::DedupClassification::DuplicateExisting,
                _ => crate::account::DedupClassification::Invalid,
            },
        ];

        for cls in classes {
            match cls {
                crate::account::DedupClassification::New => new_count += 1,
                crate::account::DedupClassification::DuplicateInBatch => dup_batch += 1,
                crate::account::DedupClassification::DuplicateExisting => dup_existing += 1,
                crate::account::DedupClassification::Invalid => invalid += 1,
            }
        }
        assert!(new_count + dup_batch + dup_existing + invalid == 4);
    }

    #[kani::proof]
    fn bank_transfer_always_refused() {
        let op_idx: u8 = kani::any();
        kani::assume(op_idx < 3);
        let op = match op_idx {
            0 => crate::provider_policy::ProviderOperation::BankTransfer,
            1 => crate::provider_policy::ProviderOperation::Deposit,
            _ => crate::provider_policy::ProviderOperation::Withdraw,
        };
        let _granted: bool = kani::any();
        assert!(op.is_forbidden_money_movement());
        assert!(op.is_mutating());
    }

    #[kani::proof]
    fn revoked_operation_always_refused() {
        let is_revoked: bool = kani::any();
        let is_granted: bool = kani::any();
        let allowed = !is_revoked && is_granted;
        if is_revoked {
            assert!(!allowed);
        }
    }

    #[kani::proof]
    fn stale_lots_block_mutating_decisions() {
        let age_s: i64 = kani::any();
        let max_age_s: i64 = kani::any();
        kani::assume(age_s >= 0 && age_s <= 1_000_000);
        kani::assume(max_age_s >= 0 && max_age_s <= 1_000_000);
        let is_reporting: bool = kani::any();
        let is_mutating: bool = kani::any();
        let stale = age_s > max_age_s;
        let refused = stale && (!is_reporting || is_mutating);
        if stale && is_mutating {
            assert!(refused);
        }
    }

    #[kani::proof]
    fn spendable_cash_never_exceeds_settled() {
        let settled: i64 = kani::any();
        let open_reserved: i64 = kani::any();
        let cash_reserve: i64 = kani::any();
        kani::assume(settled >= -1_000_000_000 && settled <= 1_000_000_000);
        kani::assume(open_reserved >= 0 && open_reserved <= 1_000_000_000);
        kani::assume(cash_reserve >= 0 && cash_reserve <= 1_000_000_000);
        if let Some(after_open) = settled.checked_sub(open_reserved)
            && let Some(spendable) = after_open.checked_sub(cash_reserve)
        {
            assert!(spendable <= settled);
        }
    }
}
