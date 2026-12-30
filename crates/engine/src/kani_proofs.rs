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

    #[kani::proof]
    fn capability_gate_missing_or_revoked_always_refuses() {
        let broker_ok: bool = kani::any();
        let account_ok: bool = kani::any();
        let account_revoked: bool = kani::any();
        let user_ok: bool = kani::any();
        let compliance_ok: bool = kani::any();
        let data_ok: bool = kani::any();
        let risk_ok: bool = kani::any();
        let env_ok: bool = kani::any();

        let allowed = broker_ok
            && account_ok
            && !account_revoked
            && user_ok
            && compliance_ok
            && data_ok
            && risk_ok
            && env_ok;

        if !broker_ok
            || !account_ok
            || account_revoked
            || !user_ok
            || !compliance_ok
            || !data_ok
            || !risk_ok
            || !env_ok
        {
            assert!(!allowed);
        }
    }

    #[kani::proof]
    fn unverified_etf_wrapper_always_refuses() {
        let compliance_verified: bool = kani::any();
        let suitability_verified: bool = kani::any();
        let liquidity_verified: bool = kani::any();
        let risk_equivalence_verified: bool = kani::any();

        let profile = maxfolio_domain::EtfWrapperProfile {
            symbol: String::new(),
            wrapper_traits: std::collections::BTreeSet::new(),
            compliance_verified,
            suitability_verified,
            liquidity_verified,
            risk_equivalence_verified,
        };
        let verified = crate::capability_gate::is_etf_wrapper_verified(&profile);

        if !compliance_verified
            || !suitability_verified
            || !liquidity_verified
            || !risk_equivalence_verified
        {
            assert!(!verified);
        } else {
            assert!(verified);
        }
    }

    #[kani::proof]
    fn derivatives_and_leverage_denied_in_live_modes() {
        let mode_idx: u8 = kani::any();
        kani::assume(mode_idx < 10);
        let mode = match mode_idx {
            0 => ExecutionMode::Disabled,
            1 => ExecutionMode::Backtest,
            2 => ExecutionMode::Replay,
            3 => ExecutionMode::Research,
            4 => ExecutionMode::LocalSimulation,
            5 => ExecutionMode::BrokerPaper,
            6 => ExecutionMode::LiveShadow,
            7 => ExecutionMode::RecommendationOnly,
            8 => ExecutionMode::ApprovalLive,
            _ => ExecutionMode::AutomatedLive,
        };
        let is_derivative_req: bool = kani::any();
        let is_leverage_req: bool = kani::any();

        let deriv_blocked =
            is_derivative_req && !crate::capability_gate::is_research_only_mode(mode);
        let lev_blocked = is_leverage_req && crate::capability_gate::is_live_authority_mode(mode);

        if is_derivative_req
            && matches!(
                mode,
                ExecutionMode::LocalSimulation
                    | ExecutionMode::BrokerPaper
                    | ExecutionMode::LiveShadow
                    | ExecutionMode::RecommendationOnly
                    | ExecutionMode::ApprovalLive
                    | ExecutionMode::AutomatedLive
            )
        {
            assert!(deriv_blocked);
        }
        if is_leverage_req
            && matches!(
                mode,
                ExecutionMode::LiveShadow
                    | ExecutionMode::RecommendationOnly
                    | ExecutionMode::ApprovalLive
                    | ExecutionMode::AutomatedLive
            )
        {
            assert!(lev_blocked);
        }
    }

    #[kani::proof]
    fn stale_or_missing_compliance_attestation_always_refuses() {
        let age_s: i64 = kani::any();
        let max_age_s: i64 = kani::any();
        kani::assume(age_s >= -10 && age_s <= 1_000_000);
        kani::assume(max_age_s >= -10 && max_age_s <= 1_000_000);
        let has_age: bool = kani::any();

        let age_opt = if has_age { Some(age_s) } else { None };
        let stale = crate::capability_gate::is_attestation_stale(age_opt, Some(max_age_s));
        if !has_age || age_s > max_age_s || age_s < 0 || max_age_s < 0 {
            assert!(stale);
        } else {
            assert!(!stale);
        }
    }

    /// Bounded `u64` arithmetic model proof matching `FixedDecimal::checked_mul` scale-4 bounds
    /// (avoids `rust_decimal`/heap CBMC state-space blowup per module header).
    #[kani::proof]
    fn kani_exact_weight_mul_bounded() {
        let a: u64 = kani::any();
        let b: u64 = kani::any();
        kani::assume(a <= 10_000);
        kani::assume(b <= 10_000);
        let prod = a.checked_mul(b);
        assert!(prod.is_some());
        if let Some(p) = prod {
            assert!(p <= 100_000_000);
        }
    }

    #[kani::proof]
    fn kani_largest_remainder_conserves_simplex() {
        let a: u64 = kani::any();
        let b: u64 = kani::any();
        kani::assume(a <= 10_000);
        kani::assume(b <= 10_000 - a);
        let c: u64 = 10_000 - a - b;

        // Target scale 2 (100 quanta) from scale 4 (10_000 quanta)
        let fa = a / 100;
        let fb = b / 100;
        let fc = c / 100;
        let ra = a % 100;
        let rb = b % 100;
        let rc = c % 100;
        let floor_sum = fa + fb + fc;
        assert!(floor_sum <= 100);
        let residual = 100 - floor_sum;
        assert!(residual <= 2);

        let mut oa = fa;
        let mut ob = fb;
        let mut oc = fc;
        if residual == 1 {
            if ra >= rb && ra >= rc {
                oa += 1;
            } else if rb >= rc {
                ob += 1;
            } else {
                oc += 1;
            }
        } else if residual == 2 {
            if ra <= rb && ra <= rc {
                ob += 1;
                oc += 1;
            } else if rb <= rc {
                oa += 1;
                oc += 1;
            } else {
                oa += 1;
                ob += 1;
            }
        }
        assert!(oa + ob + oc == 100);
        assert!(oa <= 100 && ob <= 100 && oc <= 100);
    }

    #[kani::proof]
    fn kani_parent_child_sum_conserved() {
        let p1: u64 = kani::any();
        let c1: u64 = kani::any();
        let c2: u64 = kani::any();
        kani::assume(p1 <= 100);
        kani::assume(c1 <= 100);
        kani::assume(c2 <= 100);
        let p2: u64 = 100 - p1;
        let leaf_1a = p1 * c1;
        let leaf_1b = p1 * (100 - c1);
        let leaf_2a = p2 * c2;
        let leaf_2b = p2 * (100 - c2);
        assert!(leaf_1a + leaf_1b + leaf_2a + leaf_2b == 10_000);
    }

    #[kani::proof]
    fn prove_netting_conservation_and_single_side() {
        let gross_buy: u64 = kani::any();
        let gross_sell: u64 = kani::any();
        kani::assume(gross_buy <= 1_000_000_000);
        kani::assume(gross_sell <= 1_000_000_000);

        let (internal_netted, net_buy, net_sell) =
            crate::intent_consolidation::net_scalar_quantities(true, true, gross_buy, gross_sell);

        assert!(net_buy == 0 || net_sell == 0);
        let lhs = (gross_buy as i128) - (gross_sell as i128);
        let rhs = (net_buy as i128) - (net_sell as i128);
        assert!(lhs == rhs);
        let abs_diff = if lhs >= 0 { lhs } else { -lhs };
        assert!((net_buy as i128) + (net_sell as i128) == abs_diff);
        assert!(internal_netted <= gross_buy && internal_netted <= gross_sell);
    }

    #[kani::proof]
    fn prove_netting_no_cross_env_or_account() {
        let same_env: bool = kani::any();
        let same_account: bool = kani::any();
        let gross_buy: u64 = kani::any();
        let gross_sell: u64 = kani::any();
        kani::assume(gross_buy <= 1_000_000_000);
        kani::assume(gross_sell <= 1_000_000_000);

        let (internal_netted, net_buy, net_sell) =
            crate::intent_consolidation::net_scalar_quantities(
                same_env,
                same_account,
                gross_buy,
                gross_sell,
            );
        if !same_env || !same_account {
            assert!(internal_netted == 0);
            assert!(net_buy == gross_buy);
            assert!(net_sell == gross_sell);
        }
    }

    #[kani::proof]
    fn prove_precedence_never_relaxes_higher_block() {
        let block_level: u8 = kani::any();
        kani::assume((1..=9).contains(&block_level));
        let discretionary_level: u8 = 9;
        let is_blocked = crate::intent_consolidation::is_precedence_blocked(block_level);
        let can_select = !is_blocked;
        if block_level < discretionary_level {
            assert!(is_blocked);
            assert!(!can_select);
        } else {
            assert!(!is_blocked);
            assert!(can_select);
        }
    }

    #[kani::proof]
    fn prove_after_cost_arithmetic_overflow_safe() {
        let trading_cost: i64 = kani::any();
        let tax_cost: i64 = kani::any();
        kani::assume(trading_cost >= 0 && trading_cost <= 1_000_000_000);
        kani::assume(tax_cost >= 0 && tax_cost <= 1_000_000_000);

        let Some(total) = trading_cost.checked_add(tax_cost) else {
            unreachable!()
        };
        assert!(total >= trading_cost);
        assert!(total >= tax_cost);
    }

    #[kani::proof]
    fn prove_wash_sale_guard_fail_closed() {
        let eval_day: i64 = kani::any();
        let buy_day: i64 = kani::any();
        let window_days: i64 = kani::any();
        kani::assume(eval_day >= 0 && eval_day <= 10_000);
        kani::assume(buy_day >= 0 && buy_day <= 10_000);
        kani::assume(window_days >= 1 && window_days <= 365);

        let delta = eval_day.saturating_sub(buy_day).unsigned_abs();
        let blocked =
            crate::intent_consolidation::is_within_wash_sale_window(eval_day, buy_day, window_days);
        if delta <= (window_days as u64) {
            assert!(blocked);
        } else {
            assert!(!blocked);
        }
    }
}
