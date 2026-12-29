//! Kani bounded model-checking harnesses for order fill conservation,
//! no-pretend-rollback, and fail-closed environment isolation (`M06a`, `Q667`).

#[cfg(kani)]
mod proofs {
    use maxfolio_accounting::LedgerEnvironment;
    use maxfolio_domain::{
        CurrencyCode, DecisionId, ExecutionMode, InstrumentClass, InstrumentId, LedgerAccountId,
        SleeveId, Timestamp,
    };
    use rust_decimal::Decimal;

    use crate::provider::{builtin_provider_template, check_order_eligibility};
    use crate::state_machine::{apply_fill, replan_remainder};
    use crate::types::{
        ClientOrderId, FillEvent, FillId, OrderId, OrderRequest, OrderSide, OrderSnapshot,
        OrderStatus, OrderType, TimeInForce,
    };

    fn sample_ts(nanos: i128) -> Timestamp {
        Timestamp::from_unix_nanos(nanos).unwrap_or_else(|_| unreachable!())
    }

    fn base_req(client_id: &str, quantity: Decimal) -> OrderRequest {
        OrderRequest {
            client_order_id: ClientOrderId::new(client_id).unwrap_or_else(|_| unreachable!()),
            environment: LedgerEnvironment::Simulated,
            account_id: LedgerAccountId::parse("a1").unwrap_or_else(|_| unreachable!()),
            sleeve_id: SleeveId::parse("s1").unwrap_or_else(|_| unreachable!()),
            decision_id: DecisionId::parse("d1").unwrap_or_else(|_| unreachable!()),
            instrument_id: InstrumentId::parse("i1").unwrap_or_else(|_| unreachable!()),
            symbol: "VTI".to_string(),
            instrument_class: InstrumentClass::Etf,
            side: OrderSide::Buy,
            order_type: OrderType::Market,
            quantity,
            limit_price: None,
            currency: CurrencyCode::parse("USD").unwrap_or_else(|_| unreachable!()),
            time_in_force: TimeInForce::Day,
            expected_price: Decimal::new(10_000, 2),
            max_slippage_bps: 50,
            depends_on: vec![],
            submitted_at: sample_ts(0),
        }
    }

    #[kani::proof]
    fn fill_conservation_and_no_overfill() {
        let ordered_i: i64 = kani::any();
        let fill_i: i64 = kani::any();
        kani::assume(ordered_i > 0 && ordered_i <= 1_000_000);
        kani::assume(fill_i > 0 && fill_i <= 1_000_000);

        let ordered = Decimal::new(ordered_i, 2);
        let fill_qty = Decimal::new(fill_i, 2);
        let Ok(snap) = OrderSnapshot::new_accepted(
            OrderId::new("o1").unwrap_or_else(|_| unreachable!()),
            base_req("c1", ordered),
            sample_ts(1),
        ) else {
            return;
        };
        let fill = FillEvent {
            fill_id: FillId::new("f1").unwrap_or_else(|_| unreachable!()),
            order_id: snap.order_id.clone(),
            client_order_id: snap.client_order_id.clone(),
            sequence: 1,
            quantity: fill_qty,
            price: Decimal::new(10_000, 2),
            fee: Decimal::ZERO,
            currency: CurrencyCode::parse("USD").unwrap_or_else(|_| unreachable!()),
            executed_at: sample_ts(2),
            idempotency_key: "k1".to_string(),
        };
        match apply_fill(&snap, &fill) {
            Ok((next, true)) => {
                assert!(next.filled_qty <= next.ordered_qty);
                assert!(next.filled_qty + next.remaining_qty == next.ordered_qty);
                assert!(next.filled_qty >= snap.filled_qty);
            }
            Ok((next, false)) => {
                assert!(next.filled_qty == snap.filled_qty);
            }
            Err(err) => {
                assert!(matches!(
                    err,
                    crate::types::EngineError::OverfillRejected { .. }
                ));
                assert!(fill_qty > ordered);
            }
        }
    }

    #[kani::proof]
    fn late_fill_after_cancel_never_rolls_back() {
        let filled_i: i64 = kani::any();
        let late_i: i64 = kani::any();
        kani::assume(filled_i > 0 && filled_i < 1000);
        kani::assume(late_i > 0 && late_i <= 1000 - filled_i);

        let Ok(mut snap) = OrderSnapshot::new_accepted(
            OrderId::new("o2").unwrap_or_else(|_| unreachable!()),
            base_req("c2", Decimal::from(1000)),
            sample_ts(1),
        ) else {
            return;
        };
        snap.status = OrderStatus::Canceled;
        snap.filled_qty = Decimal::from(filled_i);
        snap.remaining_qty = Decimal::from(1000 - filled_i);

        let fill = FillEvent {
            fill_id: FillId::new("f-late").unwrap_or_else(|_| unreachable!()),
            order_id: snap.order_id.clone(),
            client_order_id: snap.client_order_id.clone(),
            sequence: 2,
            quantity: Decimal::from(late_i),
            price: Decimal::from(100),
            fee: Decimal::ZERO,
            currency: CurrencyCode::parse("USD").unwrap_or_else(|_| unreachable!()),
            executed_at: sample_ts(3),
            idempotency_key: "k-late".to_string(),
        };
        if let Ok((next, true)) = apply_fill(&snap, &fill) {
            assert!(next.filled_qty > snap.filled_qty);
            assert!(next.filled_qty + next.remaining_qty == next.ordered_qty);
        }
    }

    #[kani::proof]
    fn simulated_template_denies_live_mode_fail_closed() {
        let Ok(tpl) = builtin_provider_template("local_sim_v1") else {
            return;
        };
        let res = check_order_eligibility(
            &base_req("c3", Decimal::from(10)),
            &tpl,
            ExecutionMode::AutomatedLive,
            None,
        );
        assert!(!res.is_eligible());
    }

    #[kani::proof]
    fn replan_remainder_never_emits_nonpositive_qty() {
        let rem_i: i64 = kani::any();
        kani::assume(rem_i >= 0 && rem_i <= 100);
        let Ok(mut snap) = OrderSnapshot::new_accepted(
            OrderId::new("o4").unwrap_or_else(|_| unreachable!()),
            base_req("c4", Decimal::from(100)),
            sample_ts(1),
        ) else {
            return;
        };
        snap.remaining_qty = Decimal::from(rem_i);
        snap.filled_qty = Decimal::from(100 - rem_i);
        if let Ok(Some(rem_req)) = replan_remainder(&snap) {
            assert!(rem_req.quantity > Decimal::ZERO);
        }
    }
}
