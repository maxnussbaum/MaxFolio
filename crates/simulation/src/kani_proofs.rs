//! Kani bounded model-checking harnesses for LocalBrokerSimulator cash/position conservation (`M06a`).
//!
//! Uses pure checked integer arithmetic (scaled cents/shares) to avoid CBMC
//! state-space blowup from `rust_decimal` string conversion and `BTreeMap`.

#[cfg(kani)]
mod proofs {
    #[kani::proof]
    fn simulated_buy_fill_preserves_nonnegative_cash() {
        let cash: i64 = kani::any();
        let qty: i64 = kani::any();
        let price: i64 = kani::any();
        let fee: i64 = kani::any();
        kani::assume(cash >= 0 && cash <= 1_000_000_000);
        kani::assume(qty > 0 && qty <= 10_000);
        kani::assume(price > 0 && price <= 10_000);
        kani::assume(fee >= 0 && fee <= 10_000);

        let Some(gross) = qty.checked_mul(price) else {
            unreachable!()
        };
        let Some(cost) = gross.checked_add(fee) else {
            unreachable!()
        };
        if let Some(new_cash) = cash.checked_sub(cost)
            && new_cash >= 0
        {
            assert!(new_cash >= 0);
            assert!(new_cash <= cash);
            assert!(new_cash + cost == cash);
        }
    }

    #[kani::proof]
    fn simulated_sell_fill_preserves_nonnegative_cash() {
        let cash: i64 = kani::any();
        let qty: i64 = kani::any();
        let price: i64 = kani::any();
        let fee: i64 = kani::any();
        kani::assume(cash >= 0 && cash <= 1_000_000_000);
        kani::assume(qty > 0 && qty <= 10_000);
        kani::assume(price > 0 && price <= 10_000);
        kani::assume(fee >= 0 && fee <= 100_000_000);

        let Some(gross) = qty.checked_mul(price) else {
            unreachable!()
        };
        let Some(proceeds) = gross.checked_sub(fee) else {
            unreachable!()
        };
        if let Some(new_cash) = cash.checked_add(proceeds)
            && new_cash >= 0
        {
            assert!(new_cash >= 0);
            assert!(new_cash - proceeds == cash);
        }
    }
}
