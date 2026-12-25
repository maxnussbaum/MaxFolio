use std::cmp::Ordering;

use maxfolio_domain::{
    AccountId, AccountSnapshot, AllocationEntry, AllocationGroup, AllocationNodeId,
    BiTemporalStamp, CurrencyCode, EventId, EvidenceRef, FixedDecimal, InstrumentId, Money,
    ObservationId, PortfolioSnapshot, Position, PositionSignPolicy, Quantity, ReplayClocks,
    SnapshotError, SnapshotId, Timestamp, Weight,
};
use proptest::prelude::*;

type TestResult = Result<(), Box<dyn std::error::Error>>;

const VALID_WEIGHTS: &[(&str, u8, &str)] = &[
    ("0", 0, "0"),
    ("1", 0, "1"),
    ("0.5", 1, "0.5"),
    ("0.50", 4, "0.5000"),
    ("0.000000000001", 12, "0.000000000001"),
    ("1.000000000000", 12, "1.000000000000"),
    ("-0.00", 2, "0.00"),
];

const INVALID_WEIGHTS: &[(&str, u8, &str)] = &[
    ("-0.01", 2, "negative"),
    ("-0.000000000001", 12, "negative"),
    ("1.01", 2, "greater_than_one"),
    ("1.000000000001", 12, "greater_than_one"),
    ("0.123", 2, "precision_exceeded"),
    ("abc", 2, "invalid_decimal"),
    ("+0.5", 2, "invalid_decimal"),
    ("1e-1", 2, "invalid_decimal"),
    ("0.5", 13, "invalid_scale"),
];

fn make_clocks(
    event_time: &str,
    availability_time: &str,
    processing_time: &str,
) -> Result<ReplayClocks, Box<dyn std::error::Error>> {
    Ok(ReplayClocks::new(
        Timestamp::parse_rfc3339(event_time)?,
        Timestamp::parse_rfc3339(availability_time)?,
        Timestamp::parse_rfc3339(processing_time)?,
    ))
}

fn make_entry(
    child_id: &str,
    weight: &str,
    scale: u8,
) -> Result<AllocationEntry, Box<dyn std::error::Error>> {
    Ok(AllocationEntry::new(
        AllocationNodeId::parse(child_id)?,
        Weight::parse(weight, scale)?,
    ))
}

fn make_evidence(
    event_id: &str,
    observation_id: Option<&str>,
    effective_at: &str,
    known_at: &str,
) -> Result<EvidenceRef, Box<dyn std::error::Error>> {
    let obs = match observation_id {
        Some(raw) => Some(ObservationId::parse(raw)?),
        None => None,
    };
    let stamp = BiTemporalStamp::new(
        Timestamp::parse_rfc3339(effective_at)?,
        Timestamp::parse_rfc3339(known_at)?,
    );
    Ok(EvidenceRef::new(EventId::parse(event_id)?, obs, stamp))
}

#[test]
fn fixed_decimal_one_predicates_and_checked_cmp() -> TestResult {
    assert_eq!(FixedDecimal::one(0)?.to_decimal_string(), "1");
    assert_eq!(FixedDecimal::one(4)?.to_decimal_string(), "1.0000");
    assert_eq!(FixedDecimal::one(12)?.to_decimal_string(), "1.000000000000");
    assert!(FixedDecimal::one(13).is_err());

    let zero = FixedDecimal::zero(2)?;
    let neg_zero = FixedDecimal::parse("-0.00", 2)?;
    let neg = FixedDecimal::parse("-0.01", 2)?;
    let pos = FixedDecimal::parse("0.01", 2)?;
    let pos_scale4 = FixedDecimal::parse("0.0100", 4)?;

    assert!(zero.is_zero());
    assert!(neg_zero.is_zero());
    assert!(!neg.is_zero());
    assert!(!pos.is_zero());

    assert!(!zero.is_negative());
    assert!(!neg_zero.is_negative());
    assert!(neg.is_negative());
    assert!(!pos.is_negative());

    assert_eq!(neg.checked_cmp(&zero)?, Ordering::Less);
    assert_eq!(zero.checked_cmp(&neg_zero)?, Ordering::Equal);
    assert_eq!(pos.checked_cmp(&zero)?, Ordering::Greater);
    assert!(pos.checked_cmp(&pos_scale4).is_err());
    Ok(())
}

#[test]
fn valid_weights_parse_and_normalize() -> TestResult {
    for &(raw, scale, canonical) in VALID_WEIGHTS {
        let weight = Weight::parse(raw, scale)?;
        assert_eq!(weight.scale(), scale, "scale mismatch for {raw}");
        assert_eq!(
            weight.to_decimal_string(),
            canonical,
            "canonical mismatch for {raw}"
        );
        assert_eq!(weight.value().to_decimal_string(), canonical);

        let from_dec = Weight::from_decimal(FixedDecimal::parse(raw, scale)?)?;
        assert_eq!(from_dec, weight);
    }
    Ok(())
}

#[test]
fn invalid_weights_are_rejected() {
    for &(raw, scale, reason) in INVALID_WEIGHTS {
        let err = Weight::parse(raw, scale);
        assert!(
            err.is_err(),
            "expected weight ({raw:?}, scale={scale}) to fail for reason={reason}"
        );
    }
}

#[test]
fn valid_weight_groups_construct() -> TestResult {
    let single = AllocationGroup::new(
        AllocationNodeId::parse("PORT_SINGLE")?,
        vec![make_entry("SLV_CORE", "1.00", 2)?],
    )?;
    assert_eq!(single.entries().len(), 1);

    let three_fund = AllocationGroup::new(
        AllocationNodeId::parse("PORT_THREE_FUND")?,
        vec![
            make_entry("SLV_US", "0.60", 2)?,
            make_entry("SLV_INTL", "0.30", 2)?,
            make_entry("SLV_BOND", "0.10", 2)?,
        ],
    )?;
    assert_eq!(three_fund.entries().len(), 3);

    let high_scale = AllocationGroup::new(
        AllocationNodeId::parse("PORT_HIGH_SCALE")?,
        vec![
            make_entry("SLV_A", "0.333333333334", 12)?,
            make_entry("SLV_B", "0.333333333333", 12)?,
            make_entry("SLV_C", "0.333333333333", 12)?,
        ],
    )?;
    assert_eq!(high_scale.entries().len(), 3);

    let with_zero = AllocationGroup::new(
        AllocationNodeId::parse("PORT_WITH_ZERO")?,
        vec![
            make_entry("SLV_ACTIVE", "1.0000", 4)?,
            make_entry("SLV_IDLE", "0.0000", 4)?,
        ],
    )?;
    assert_eq!(with_zero.entries().len(), 2);
    Ok(())
}

#[test]
fn invalid_weight_groups_are_rejected() -> TestResult {
    let empty = AllocationGroup::new(AllocationNodeId::parse("PORT_EMPTY")?, vec![]);
    assert!(matches!(
        empty,
        Err(SnapshotError::EmptyAllocationGroup { .. })
    ));

    let under_one = AllocationGroup::new(
        AllocationNodeId::parse("PORT_UNDER")?,
        vec![
            make_entry("SLV_A", "0.500000000000", 12)?,
            make_entry("SLV_B", "0.499999999999", 12)?,
        ],
    );
    assert!(matches!(
        under_one,
        Err(SnapshotError::WeightSumMismatch { .. })
    ));

    let over_one = AllocationGroup::new(
        AllocationNodeId::parse("PORT_OVER")?,
        vec![
            make_entry("SLV_A", "0.500000000000", 12)?,
            make_entry("SLV_B", "0.500000000001", 12)?,
        ],
    );
    assert!(matches!(
        over_one,
        Err(SnapshotError::WeightSumMismatch { .. })
    ));

    let dup_child = AllocationGroup::new(
        AllocationNodeId::parse("PORT_DUP_CHILD")?,
        vec![
            make_entry("SLV_A", "0.50", 2)?,
            make_entry("SLV_A", "0.50", 2)?,
        ],
    );
    assert!(matches!(
        dup_child,
        Err(SnapshotError::DuplicateAllocationChild { .. })
    ));

    let mixed_scales = AllocationGroup::new(
        AllocationNodeId::parse("PORT_MIXED_SCALES")?,
        vec![
            make_entry("SLV_A", "0.5", 1)?,
            make_entry("SLV_B", "0.50", 2)?,
        ],
    );
    assert!(matches!(
        mixed_scales,
        Err(SnapshotError::WeightScaleMismatch { .. })
    ));
    Ok(())
}

#[test]
fn valid_snapshot_multi_account_long_only() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let taxable = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("1500.25", "USD", 2)?,
        vec![
            Position::new(
                InstrumentId::parse("ETF_US")?,
                Quantity::new("10.5000", 4)?,
                Money::new("2100.00", "USD", 2)?,
            ),
            Position::new(
                InstrumentId::parse("ETF_INTL")?,
                Quantity::new("5.0000", 4)?,
                Money::new("500.00", "USD", 2)?,
            ),
        ],
    )?;
    let retire = AccountSnapshot::new(
        AccountId::parse("ACCT_RETIRE")?,
        Money::new("0.00", "USD", 2)?,
        vec![Position::new(
            InstrumentId::parse("ETF_BOND")?,
            Quantity::new("20.0000", 4)?,
            Money::new("1900.00", "USD", 2)?,
        )],
    )?;
    let group = AllocationGroup::new(
        AllocationNodeId::parse("PORT_ROOT")?,
        vec![
            make_entry("SLV_EQUITY", "0.60", 2)?,
            make_entry("SLV_BOND", "0.40", 2)?,
        ],
    )?;
    let evidence = vec![
        make_evidence(
            "EVT_001",
            Some("OBS_001"),
            "2026-06-15T16:00:00Z",
            "2026-06-15T16:01:00Z",
        )?,
        make_evidence(
            "EVT_002",
            None,
            "2026-06-15T16:00:00Z",
            "2026-06-15T16:04:59.999999999Z",
        )?,
    ];

    let snapshot = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_001")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![taxable, retire],
        vec![group],
        evidence,
    )?;

    assert_eq!(snapshot.snapshot_id().as_str(), "SNAP_001");
    assert_eq!(snapshot.base_currency().as_str(), "USD");
    assert_eq!(snapshot.accounts().len(), 2);
    assert_eq!(snapshot.allocation_groups().len(), 1);
    assert_eq!(snapshot.evidence().len(), 2);
    Ok(())
}

#[test]
fn valid_snapshot_exact_availability_boundary() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:05:00Z",
    )?;
    let acct = AccountSnapshot::new(
        AccountId::parse("ACCT_MAIN")?,
        Money::new("100.00", "USD", 2)?,
        vec![],
    )?;
    let ev = make_evidence(
        "EVT_BOUNDARY",
        Some("OBS_BOUNDARY"),
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
    )?;
    let snapshot = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_002")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![acct],
        vec![],
        vec![ev],
    )?;
    assert_eq!(snapshot.evidence().len(), 1);
    Ok(())
}

#[test]
fn valid_snapshot_allow_signed_positions_and_cash() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let acct = AccountSnapshot::new(
        AccountId::parse("ACCT_SIM_MARGIN")?,
        Money::new("-250.50", "EUR", 2)?,
        vec![Position::new(
            InstrumentId::parse("ETF_HEDGE")?,
            Quantity::new("-3.0000", 4)?,
            Money::new("-300.00", "EUR", 2)?,
        )],
    )?;
    let ev = make_evidence(
        "EVT_SIM_01",
        None,
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:02:00Z",
    )?;
    let snapshot = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_003")?,
        CurrencyCode::parse("EUR")?,
        clocks,
        PositionSignPolicy::AllowSigned,
        vec![acct],
        vec![],
        vec![ev],
    )?;
    assert_eq!(snapshot.accounts().len(), 1);
    assert_eq!(snapshot.evidence().len(), 1);
    Ok(())
}

#[test]
fn valid_snapshot_deduplicates_exact_evidence() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let ev1 = make_evidence(
        "EVT_DUP",
        Some("OBS_DUP"),
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:01:00Z",
    )?;
    let ev2 = make_evidence(
        "EVT_DUP",
        Some("OBS_DUP"),
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:01:00Z",
    )?;
    let ev3 = make_evidence(
        "EVT_UNIQUE",
        None,
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:02:00Z",
    )?;
    let snapshot = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_004")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![],
        vec![],
        vec![ev1, ev2, ev3],
    )?;
    assert_eq!(snapshot.evidence().len(), 2);
    Ok(())
}

#[test]
fn valid_snapshot_empty_accounts_and_evidence() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:00:00Z",
    )?;
    let snapshot = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_005")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![],
        vec![],
        vec![],
    )?;
    assert!(snapshot.accounts().is_empty());
    assert!(snapshot.allocation_groups().is_empty());
    assert!(snapshot.evidence().is_empty());
    Ok(())
}

#[test]
fn invalid_snapshot_cash_currency_mismatch() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let acct = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("100.00", "EUR", 2)?,
        vec![],
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_BAD_CASH_CCY")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![acct],
        vec![],
        vec![],
    );
    assert!(matches!(res, Err(SnapshotError::CurrencyMismatch { .. })));
    Ok(())
}

#[test]
fn invalid_snapshot_position_currency_mismatch() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let acct = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("100.00", "USD", 2)?,
        vec![Position::new(
            InstrumentId::parse("ETF_US")?,
            Quantity::new("1.0000", 4)?,
            Money::new("100.00", "GBP", 2)?,
        )],
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_BAD_POS_CCY")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![acct],
        vec![],
        vec![],
    );
    assert!(matches!(res, Err(SnapshotError::CurrencyMismatch { .. })));
    Ok(())
}

#[test]
fn invalid_snapshot_negative_quantity_long_only() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let acct = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("100.00", "USD", 2)?,
        vec![Position::new(
            InstrumentId::parse("ETF_US")?,
            Quantity::new("-1.0000", 4)?,
            Money::new("0.00", "USD", 2)?,
        )],
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_NEG_QTY")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![acct],
        vec![],
        vec![],
    );
    assert!(matches!(res, Err(SnapshotError::NegativePosition { .. })));
    Ok(())
}

#[test]
fn invalid_snapshot_negative_cash_long_only() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let acct = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("-0.01", "USD", 2)?,
        vec![],
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_NEG_CASH")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![acct],
        vec![],
        vec![],
    );
    assert!(matches!(res, Err(SnapshotError::NegativeCash { .. })));
    Ok(())
}

#[test]
fn invalid_snapshot_future_evidence_by_1ns() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let ev = make_evidence(
        "EVT_FUTURE",
        None,
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00.000000001Z",
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_FUTURE_EV")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![],
        vec![],
        vec![ev],
    );
    assert!(matches!(res, Err(SnapshotError::FutureEvidence { .. })));
    Ok(())
}

#[test]
fn invalid_snapshot_conflicting_evidence_same_event_id() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let ev_a = make_evidence(
        "EVT_SAME",
        Some("OBS_A"),
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:01:00Z",
    )?;
    let ev_b = make_evidence(
        "EVT_SAME",
        Some("OBS_B"),
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:01:00Z",
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_CONFLICT_EV")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![],
        vec![],
        vec![ev_a, ev_b],
    );
    assert!(matches!(
        res,
        Err(SnapshotError::ConflictingEvidence { .. })
    ));
    Ok(())
}

#[test]
fn invalid_snapshot_duplicate_account_id() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let a1 = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("100.00", "USD", 2)?,
        vec![],
    )?;
    let a2 = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("200.00", "USD", 2)?,
        vec![],
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_DUP_ACCT")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![a1, a2],
        vec![],
        vec![],
    );
    assert!(matches!(res, Err(SnapshotError::DuplicateAccount { .. })));
    Ok(())
}

#[test]
fn invalid_snapshot_duplicate_position_instrument() -> TestResult {
    let res = AccountSnapshot::new(
        AccountId::parse("ACCT_TAXABLE")?,
        Money::new("100.00", "USD", 2)?,
        vec![
            Position::new(
                InstrumentId::parse("ETF_US")?,
                Quantity::new("1.0000", 4)?,
                Money::new("100.00", "USD", 2)?,
            ),
            Position::new(
                InstrumentId::parse("ETF_US")?,
                Quantity::new("2.0000", 4)?,
                Money::new("200.00", "USD", 2)?,
            ),
        ],
    );
    assert!(matches!(res, Err(SnapshotError::DuplicatePosition { .. })));
    Ok(())
}

#[test]
fn invalid_snapshot_duplicate_allocation_parent() -> TestResult {
    let clocks = make_clocks(
        "2026-06-15T16:00:00Z",
        "2026-06-15T16:05:00Z",
        "2026-06-15T16:06:00Z",
    )?;
    let g1 = AllocationGroup::new(
        AllocationNodeId::parse("PORT_ROOT")?,
        vec![make_entry("SLV_A", "1.00", 2)?],
    )?;
    let g2 = AllocationGroup::new(
        AllocationNodeId::parse("PORT_ROOT")?,
        vec![make_entry("SLV_B", "1.00", 2)?],
    )?;
    let res = PortfolioSnapshot::new(
        SnapshotId::parse("SNAP_DUP_PARENT")?,
        CurrencyCode::parse("USD")?,
        clocks,
        PositionSignPolicy::LongOnly,
        vec![],
        vec![g1, g2],
        vec![],
    );
    assert!(matches!(
        res,
        Err(SnapshotError::DuplicateAllocationParent { .. })
    ));
    Ok(())
}

#[test]
fn invalid_snapshot_weight_group_sum() -> TestResult {
    let group_res = AllocationGroup::new(
        AllocationNodeId::parse("PORT_ROOT")?,
        vec![
            make_entry("SLV_US", "0.60", 2)?,
            make_entry("SLV_BOND", "0.39", 2)?,
        ],
    );
    assert!(matches!(
        group_res,
        Err(SnapshotError::WeightSumMismatch { .. })
    ));
    Ok(())
}

fn format_scaled(value: u64, scale: u8) -> String {
    if scale == 0 {
        return value.to_string();
    }
    let divisor = 10_u64.pow(u32::from(scale));
    let int_part = value / divisor;
    let frac_part = value % divisor;
    format!("{int_part}.{frac_part:0width$}", width = usize::from(scale))
}

proptest! {
    #[test]
    fn simplex_weights_accept_exact_sum_and_reject_plus_one_ulp(
        scale in 1u8..=6u8,
        raw_a in 0u64..=10_000u64,
        raw_b in 0u64..=10_000u64,
        perturb_idx in 0usize..3usize,
    ) {
        let total = 10_u64.pow(u32::from(scale));
        let a = raw_a % (total + 1);
        let rem = total - a;
        let b = raw_b % (rem + 1);
        let c = rem - b;
        let parts = [a, b, c];

        let mut entries = Vec::with_capacity(3);
        for (i, &p) in parts.iter().enumerate() {
            let child = AllocationNodeId::parse(&format!("SLV_{i}"));
            let weight = Weight::parse(&format_scaled(p, scale), scale);
            if let (Ok(child_id), Ok(w)) = (child, weight) {
                entries.push(AllocationEntry::new(child_id, w));
            }
        }
        prop_assert_eq!(entries.len(), 3);

        let parent = AllocationNodeId::parse("PORT_PROP");
        prop_assert!(parent.is_ok());
        if let Ok(parent_id) = parent {
            prop_assert!(AllocationGroup::new(parent_id.clone(), entries).is_ok());

            let mut perturbed = parts;
            perturbed[perturb_idx] += 1;
            let mut bad_entries = Vec::with_capacity(3);
            let mut weight_failed = false;
            for (i, &p) in perturbed.iter().enumerate() {
                let Ok(child_id) = AllocationNodeId::parse(&format!("SLV_{i}")) else {
                    prop_assert!(false, "synthetic child id must be valid");
                    return Ok(());
                };
                match Weight::parse(&format_scaled(p, scale), scale) {
                    Ok(w) => bad_entries.push(AllocationEntry::new(child_id, w)),
                    Err(SnapshotError::InvalidWeight { .. }) => {
                        weight_failed = true;
                        break;
                    }
                    Err(other) => {
                        prop_assert!(false, "unexpected error: {other:?}");
                        return Ok(());
                    }
                }
            }
            if !weight_failed {
                let res = AllocationGroup::new(parent_id, bad_entries);
                prop_assert!(
                    matches!(res, Err(SnapshotError::WeightSumMismatch { .. })),
                    "expected WeightSumMismatch, got {res:?}"
                );
            }
        }
    }

    #[test]
    fn future_evidence_beyond_availability_always_rejected(
        delta_nanos in 1i128..=1_000_000_000_000i128,
    ) {
        let base_nanos: i128 = 1_781_539_500_000_000_000;
        let Ok(avail) = Timestamp::from_unix_nanos(base_nanos) else {
            prop_assert!(false, "base timestamp must be valid");
            return Ok(());
        };
        let Ok(future_known) = Timestamp::from_unix_nanos(base_nanos + delta_nanos) else {
            prop_assert!(false, "future timestamp must be valid");
            return Ok(());
        };
        let Ok(snap_id) = SnapshotId::parse("SNAP_PROP_FUT") else {
            prop_assert!(false, "snapshot id must be valid");
            return Ok(());
        };
        let Ok(ccy) = CurrencyCode::parse("USD") else {
            prop_assert!(false, "currency must be valid");
            return Ok(());
        };
        let Ok(evt_id) = EventId::parse("EVT_PROP_FUT") else {
            prop_assert!(false, "event id must be valid");
            return Ok(());
        };

        let clocks = ReplayClocks::new(avail, avail, avail);
        let ev = EvidenceRef::new(evt_id, None, BiTemporalStamp::new(avail, future_known));
        let res = PortfolioSnapshot::new(
            snap_id,
            ccy,
            clocks,
            PositionSignPolicy::LongOnly,
            vec![],
            vec![],
            vec![ev],
        );
        prop_assert!(
            matches!(res, Err(SnapshotError::FutureEvidence { .. })),
            "expected FutureEvidence, got {res:?}"
        );
    }

    #[test]
    fn mismatched_cash_or_position_currency_always_rejected(
        in_position in any::<bool>(),
        alt_ccy in prop_oneof![Just("EUR"), Just("GBP"), Just("JPY"), Just("CAD")],
    ) {
        let Ok(ts) = Timestamp::parse_rfc3339("2026-06-15T16:00:00Z") else {
            prop_assert!(false, "timestamp must be valid");
            return Ok(());
        };
        let Ok(snap_id) = SnapshotId::parse("SNAP_PROP_CCY") else {
            prop_assert!(false, "snapshot id must be valid");
            return Ok(());
        };
        let Ok(base_ccy) = CurrencyCode::parse("USD") else {
            prop_assert!(false, "base currency must be valid");
            return Ok(());
        };
        let Ok(acct_id) = AccountId::parse("ACCT_PROP") else {
            prop_assert!(false, "account id must be valid");
            return Ok(());
        };

        let acct = if in_position {
            let (Ok(cash), Ok(inst), Ok(qty), Ok(mv)) = (
                Money::new("10.00", "USD", 2),
                InstrumentId::parse("ETF_US"),
                Quantity::new("1.0000", 4),
                Money::new("10.00", alt_ccy, 2),
            ) else {
                prop_assert!(false, "synthetic values must parse");
                return Ok(());
            };
            AccountSnapshot::new(acct_id, cash, vec![Position::new(inst, qty, mv)])
        } else {
            let Ok(cash) = Money::new("10.00", alt_ccy, 2) else {
                prop_assert!(false, "synthetic cash must parse");
                return Ok(());
            };
            AccountSnapshot::new(acct_id, cash, vec![])
        };

        let Ok(acct) = acct else {
            prop_assert!(false, "account snapshot must construct");
            return Ok(());
        };

        let res = PortfolioSnapshot::new(
            snap_id,
            base_ccy,
            ReplayClocks::at_single_instant(ts),
            PositionSignPolicy::LongOnly,
            vec![acct],
            vec![],
            vec![],
        );
        prop_assert!(
            matches!(res, Err(SnapshotError::CurrencyMismatch { .. })),
            "expected CurrencyMismatch, got {res:?}"
        );
    }
}
