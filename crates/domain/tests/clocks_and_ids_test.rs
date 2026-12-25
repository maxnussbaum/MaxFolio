use maxfolio_domain::clock::{
    BiTemporalStamp, Clock, FixedClock, ReplayClocks, TimeError, Timestamp, VersionedRecord,
    select_available,
};
use maxfolio_domain::identity::{
    AccountId, EventId, IdentityError, MAX_ID_LEN, ObservationId, SleeveId, SnapshotId, StrategyId,
    deduplicate_by_id,
};
use proptest::prelude::*;
use std::collections::BTreeSet;

type TestResult = Result<(), Box<dyn std::error::Error>>;

const VALID_TIMESTAMPS: &[(&str, &str, i128)] = &[
    ("1970-01-01T00:00:00Z", "1970-01-01T00:00:00Z", 0),
    (
        "1969-12-31T23:59:59Z",
        "1969-12-31T23:59:59Z",
        -1_000_000_000,
    ),
    (
        "1969-12-31T23:59:59.999999999Z",
        "1969-12-31T23:59:59.999999999Z",
        -1,
    ),
    (
        "2024-02-29T12:34:56Z",
        "2024-02-29T12:34:56Z",
        1_709_210_096_000_000_000,
    ),
    (
        "2000-02-29T00:00:00Z",
        "2000-02-29T00:00:00Z",
        951_782_400_000_000_000,
    ),
    (
        "2026-06-15T14:30:00+02:00",
        "2026-06-15T12:30:00Z",
        1_781_526_600_000_000_000,
    ),
    (
        "2026-06-15T08:30:00-04:00",
        "2026-06-15T12:30:00Z",
        1_781_526_600_000_000_000,
    ),
    (
        "2026-01-01T00:30:00+02:00",
        "2025-12-31T22:30:00Z",
        1_767_220_200_000_000_000,
    ),
    (
        "2025-12-31T22:30:00-03:00",
        "2026-01-01T01:30:00Z",
        1_767_231_000_000_000_000,
    ),
    (
        "2026-06-15T12:30:00.123000000Z",
        "2026-06-15T12:30:00.123Z",
        1_781_526_600_123_000_000,
    ),
    (
        "2026-06-15T12:30:00.000000001Z",
        "2026-06-15T12:30:00.000000001Z",
        1_781_526_600_000_000_001,
    ),
    (
        "2026-06-15T12:30:00.000Z",
        "2026-06-15T12:30:00Z",
        1_781_526_600_000_000_000,
    ),
    (
        "2026-06-15T12:30:00.5+00:00",
        "2026-06-15T12:30:00.5Z",
        1_781_526_600_500_000_000,
    ),
    (
        "0001-01-01T00:00:00Z",
        "0001-01-01T00:00:00Z",
        -62_135_596_800_000_000_000,
    ),
    (
        "9999-12-31T23:59:59.999999999Z",
        "9999-12-31T23:59:59.999999999Z",
        253_402_300_799_999_999_999,
    ),
];

const VALID_IDS: &[&str] = &[
    "evt-0001",
    "acct_paper_1",
    "550e8400-e29b-41d4-a716-446655440000",
    "obs:2026.06.15-1",
    "A",
];

#[test]
fn crate_root_reexports_clock_and_identity_types() -> TestResult {
    let ts: maxfolio_domain::Timestamp =
        maxfolio_domain::Timestamp::parse_rfc3339("2026-06-15T12:00:00Z")?;
    let clk = maxfolio_domain::FixedClock::new(ts);
    let dyn_clk: &dyn maxfolio_domain::Clock = &clk;
    assert_eq!(dyn_clk.now(), ts);
    let _clocks = maxfolio_domain::ReplayClocks::at_single_instant(ts);
    let _stamp = maxfolio_domain::BiTemporalStamp::new(ts, ts);
    let id: maxfolio_domain::EventId = maxfolio_domain::EventId::parse("evt-root")?;
    let _acct = maxfolio_domain::AccountId::parse("acct-root")?;
    let _sleeve = maxfolio_domain::SleeveId::parse("sleeve-root")?;
    let _strat = maxfolio_domain::StrategyId::parse("strat-root")?;
    let _obs = maxfolio_domain::ObservationId::parse("obs-root")?;
    let _snap = maxfolio_domain::SnapshotId::parse("snap-root")?;
    let _rec: maxfolio_domain::VersionedRecord<u32> = maxfolio_domain::VersionedRecord {
        id,
        stamp: maxfolio_domain::BiTemporalStamp::new(ts, ts),
        payload: 1,
    };
    let _ = maxfolio_domain::select_available::<u32>(&[], ts);
    let _ = maxfolio_domain::deduplicate_by_id::<maxfolio_domain::EventId, u32>(Vec::new());
    assert_eq!(maxfolio_domain::MAX_ID_LEN, 128);
    let _: Result<maxfolio_domain::Timestamp, maxfolio_domain::TimeError> =
        maxfolio_domain::Timestamp::from_unix_nanos(0);
    let _: Result<maxfolio_domain::AccountId, maxfolio_domain::IdentityError> =
        maxfolio_domain::AccountId::parse("acct-1");
    Ok(())
}

#[test]
fn timestamp_min_and_max_bounds_and_out_of_range() -> TestResult {
    assert_eq!(Timestamp::MIN_UNIX_NANOS, -62_135_596_800_000_000_000);
    assert_eq!(Timestamp::MAX_UNIX_NANOS, 253_402_300_799_999_999_999);

    let min_ts = Timestamp::from_unix_nanos(Timestamp::MIN_UNIX_NANOS)?;
    let max_ts = Timestamp::from_unix_nanos(Timestamp::MAX_UNIX_NANOS)?;
    assert_eq!(min_ts.to_rfc3339(), "0001-01-01T00:00:00Z");
    assert_eq!(max_ts.to_rfc3339(), "9999-12-31T23:59:59.999999999Z");
    assert!(min_ts < max_ts);

    let below = Timestamp::from_unix_nanos(Timestamp::MIN_UNIX_NANOS - 1);
    assert!(matches!(below, Err(TimeError::OutOfRange)));
    let above = Timestamp::from_unix_nanos(Timestamp::MAX_UNIX_NANOS + 1);
    assert!(matches!(above, Err(TimeError::OutOfRange)));

    let shift_below = Timestamp::parse_rfc3339("0001-01-01T00:00:00+02:00");
    assert!(matches!(shift_below, Err(TimeError::OutOfRange)));
    let shift_above = Timestamp::parse_rfc3339("9999-12-31T23:59:59-02:00");
    assert!(matches!(shift_above, Err(TimeError::OutOfRange)));
    Ok(())
}

#[test]
fn timestamp_parses_golden_valid_vectors_and_normalizes_to_utc() -> TestResult {
    for &(input, expected_utc, expected_nanos) in VALID_TIMESTAMPS {
        let ts = Timestamp::parse_rfc3339(input)?;
        assert_eq!(ts.as_unix_nanos(), expected_nanos, "input={input}");
        assert_eq!(ts.to_rfc3339(), expected_utc, "input={input}");
        assert_eq!(ts.to_string(), expected_utc, "display input={input}");
        let from_nanos = Timestamp::from_unix_nanos(expected_nanos)?;
        assert_eq!(from_nanos, ts, "from_unix_nanos input={input}");
    }
    Ok(())
}

#[test]
fn timestamp_rejects_ambiguous_naive_and_unknown_offset() {
    for input in [
        "2026-06-15T12:30:00",
        "2026-06-15T12:30:00.123",
        "2026-06-15T12:30:00-00:00",
    ] {
        let err = Timestamp::parse_rfc3339(input);
        assert!(
            matches!(err, Err(TimeError::AmbiguousTimestamp(_))),
            "expected AmbiguousTimestamp for {input:?}, got {err:?}"
        );
    }
}

#[test]
fn timestamp_rejects_invalid_syntax_calendar_and_offsets() {
    let invalid_cases = [
        "",
        "2026-06-15t12:30:00Z",
        "2026-06-15T12:30:00z",
        " 2026-06-15T12:30:00Z",
        "2026-06-15T12:30:00Z ",
        "2026-06-15 12:30:00Z",
        "2026-02-29T00:00:00Z",
        "1900-02-29T00:00:00Z",
        "2026-13-01T00:00:00Z",
        "2026-00-01T00:00:00Z",
        "2026-01-32T00:00:00Z",
        "2026-01-00T00:00:00Z",
        "2026-06-15T24:00:00Z",
        "2026-06-15T12:60:00Z",
        "2026-06-30T23:59:60Z",
        "2026-06-15T12:30:00.Z",
        "2026-06-15T12:30:00.1234567890Z",
        "2026-06-15T12:30:00+24:00",
        "2026-06-15T12:30:00+02:60",
    ];
    for input in invalid_cases {
        let err = Timestamp::parse_rfc3339(input);
        assert!(
            matches!(
                err,
                Err(TimeError::InvalidTimestamp(_)) | Err(TimeError::InvalidOffset(_))
            ),
            "expected InvalidTimestamp or InvalidOffset for {input:?}, got {err:?}"
        );
    }
}

#[test]
fn fixed_clock_and_replay_clocks_preserve_distinct_instants() -> TestResult {
    let event = Timestamp::parse_rfc3339("2026-06-15T12:00:00Z")?;
    let available = Timestamp::parse_rfc3339("2026-06-15T12:05:00Z")?;
    let processing = Timestamp::parse_rfc3339("2026-06-15T13:00:00Z")?;

    let fixed = FixedClock::new(available);
    assert_eq!(fixed.now(), available);
    assert_eq!(fixed.now(), available);

    let replay = ReplayClocks::new(event, available, processing);
    assert_eq!(replay.event_time, event);
    assert_eq!(replay.availability_time, available);
    assert_eq!(replay.processing_time, processing);

    let single = ReplayClocks::at_single_instant(event);
    assert_eq!(single.event_time, event);
    assert_eq!(single.availability_time, event);
    assert_eq!(single.processing_time, event);
    Ok(())
}

#[test]
fn bitemporal_stamp_boundary_and_forward_effective_date() -> TestResult {
    let t_before = Timestamp::parse_rfc3339("2026-06-15T11:59:59.999999999Z")?;
    let t_known = Timestamp::parse_rfc3339("2026-06-15T12:00:00Z")?;
    let t_after = Timestamp::parse_rfc3339("2026-06-15T12:00:00.000000001Z")?;
    let t_future_effective = Timestamp::parse_rfc3339("2026-07-01T00:00:00Z")?;

    let stamp = BiTemporalStamp::new(t_future_effective, t_known);
    assert_eq!(stamp.effective_at, t_future_effective);
    assert_eq!(stamp.known_at, t_known);
    assert!(!stamp.is_available_at(t_before));
    assert!(stamp.is_available_at(t_known));
    assert!(stamp.is_available_at(t_after));
    Ok(())
}

#[test]
fn q517_select_available_excludes_future_and_dedups_stably() -> TestResult {
    let t1 = Timestamp::parse_rfc3339("2026-06-15T10:00:00Z")?;
    let t2 = Timestamp::parse_rfc3339("2026-06-15T11:00:00Z")?;
    let cutoff = Timestamp::parse_rfc3339("2026-06-15T12:00:00Z")?;
    let t_future = Timestamp::parse_rfc3339("2026-06-15T12:00:00.000000001Z")?;

    let id_b = EventId::parse("evt-b")?;
    let id_a = EventId::parse("evt-a")?;
    let id_c = EventId::parse("evt-c")?;

    let baseline = vec![
        VersionedRecord {
            id: id_b.clone(),
            stamp: BiTemporalStamp::new(t1, t1),
            payload: "first-b",
        },
        VersionedRecord {
            id: id_a.clone(),
            stamp: BiTemporalStamp::new(t1, cutoff),
            payload: "first-a",
        },
        VersionedRecord {
            id: id_b.clone(),
            stamp: BiTemporalStamp::new(t2, t2),
            payload: "dup-b",
        },
    ];

    let mut perturbed = baseline.clone();
    perturbed.push(VersionedRecord {
        id: id_c,
        stamp: BiTemporalStamp::new(t1, t_future),
        payload: "future-c",
    });
    perturbed.push(VersionedRecord {
        id: id_b.clone(),
        stamp: BiTemporalStamp::new(t1, t_future),
        payload: "future-b-override",
    });

    let base_out = select_available(&baseline, cutoff);
    let pert_out = select_available(&perturbed, cutoff);
    assert_eq!(base_out, pert_out);
    assert_eq!(base_out.len(), 2);
    assert_eq!(base_out[0].id, id_b);
    assert_eq!(base_out[0].payload, "first-b");
    assert_eq!(base_out[1].id, id_a);
    assert_eq!(base_out[1].payload, "first-a");
    Ok(())
}

#[test]
fn q490_deduplicate_by_id_matches_fixture_cases() -> TestResult {
    let empty: Vec<(EventId, &str)> = Vec::new();
    assert!(deduplicate_by_id(empty).is_empty());

    let cases: Vec<(EventId, &str)> = vec![
        (EventId::parse("evt-2")?, "first-2"),
        (EventId::parse("evt-1")?, "first-1"),
        (EventId::parse("evt-2")?, "dup-2"),
        (EventId::parse("evt-3")?, "first-3"),
        (EventId::parse("evt-1")?, "dup-1"),
    ];
    let deduped = deduplicate_by_id(cases);
    let expected = vec![
        (EventId::parse("evt-2")?, "first-2"),
        (EventId::parse("evt-1")?, "first-1"),
        (EventId::parse("evt-3")?, "first-3"),
    ];
    assert_eq!(deduped, expected);

    let single_key: Vec<(EventId, &str)> = vec![
        (EventId::parse("evt-a")?, "only-a"),
        (EventId::parse("evt-a")?, "dup-a-1"),
        (EventId::parse("evt-a")?, "dup-a-2"),
    ];
    let deduped_single = deduplicate_by_id(single_key);
    assert_eq!(deduped_single, vec![(EventId::parse("evt-a")?, "only-a")]);
    Ok(())
}

#[test]
fn typed_ids_accept_valid_and_max_len_boundary() -> TestResult {
    let max_len_id = "a".repeat(MAX_ID_LEN);
    let mut all_valid: Vec<&str> = VALID_IDS.to_vec();
    all_valid.push(&max_len_id);

    for raw in all_valid {
        let a = AccountId::parse(raw)?;
        let s = SleeveId::parse(raw)?;
        let st = StrategyId::parse(raw)?;
        let e = EventId::parse(raw)?;
        let o = ObservationId::parse(raw)?;
        let sn = SnapshotId::parse(raw)?;
        assert_eq!(a.as_str(), raw);
        assert_eq!(a.to_string(), raw);
        assert_eq!(s.as_str(), raw);
        assert_eq!(st.as_str(), raw);
        assert_eq!(e.as_str(), raw);
        assert_eq!(o.as_str(), raw);
        assert_eq!(sn.as_str(), raw);
    }
    Ok(())
}

#[test]
fn typed_ids_reject_invalid_values_with_expected_kind() {
    let too_long = "a".repeat(MAX_ID_LEN + 1);
    let invalid = [
        "",
        "   ",
        "-leading-dash",
        ".leading-dot",
        "_leading-underscore",
        ":leading-colon",
        "has space",
        "non-ascii-\u{00e9}",
        too_long.as_str(),
        "line\nbreak",
        "tab\there",
        "with/slash",
    ];
    for raw in invalid {
        let err = AccountId::parse(raw);
        let ok = matches!(
            &err,
            Err(IdentityError::InvalidId { kind, value }) if *kind == "AccountId" && value == raw
        );
        assert!(ok, "AccountId::parse({raw:?}) returned {err:?}");

        assert!(matches!(
            SleeveId::parse(raw),
            Err(IdentityError::InvalidId { .. })
        ));
        assert!(matches!(
            StrategyId::parse(raw),
            Err(IdentityError::InvalidId { .. })
        ));
        assert!(matches!(
            EventId::parse(raw),
            Err(IdentityError::InvalidId { .. })
        ));
        assert!(matches!(
            ObservationId::parse(raw),
            Err(IdentityError::InvalidId { .. })
        ));
        assert!(matches!(
            SnapshotId::parse(raw),
            Err(IdentityError::InvalidId { .. })
        ));
    }
}

#[test]
fn typed_ids_are_ordered_hashable_and_distinct_types() -> TestResult {
    let mut set = BTreeSet::new();
    let e2 = EventId::parse("evt-2")?;
    let e1 = EventId::parse("evt-1")?;
    set.insert(e2.clone());
    set.insert(e1.clone());
    set.insert(e2.clone());
    assert_eq!(set.len(), 2);
    let ordered: Vec<&str> = set.iter().map(EventId::as_str).collect();
    assert_eq!(ordered, vec!["evt-1", "evt-2"]);
    Ok(())
}

proptest! {
    #[test]
    fn proptest_timestamp_roundtrip_full_range(
        nanos in Timestamp::MIN_UNIX_NANOS..=Timestamp::MAX_UNIX_NANOS
    ) {
        let ts_res = Timestamp::from_unix_nanos(nanos);
        let is_ok = ts_res.is_ok();
        prop_assert!(is_ok);
        if let Ok(ts) = ts_res {
            let formatted = ts.to_rfc3339();
            let parsed_res = Timestamp::parse_rfc3339(&formatted);
            let parsed_ok = matches!(parsed_res, Ok(p) if p == ts && p.as_unix_nanos() == nanos);
            prop_assert!(parsed_ok);
        }
    }

    #[test]
    fn proptest_q517_future_perturbation_invariance(
        cutoff_secs in 0i64..2_000_000_000i64,
        base_items in prop::collection::vec((0u16..20, -1000i64..1000i64, any::<i32>()), 0..40),
        future_items in prop::collection::vec((0u16..20, 1i64..1000i64, any::<i32>()), 0..20),
    ) {
        let cutoff = Timestamp::from_unix_nanos(i128::from(cutoff_secs) * 1_000_000_000);
        prop_assert!(cutoff.is_ok());
        if let Ok(cutoff_ts) = cutoff {
            let mut records = Vec::with_capacity(base_items.len());
            for (k, delta, payload) in base_items {
                let id = EventId::parse(&format!("evt-{k}"));
                let known = Timestamp::from_unix_nanos(
                    cutoff_ts.as_unix_nanos() + i128::from(delta) * 1_000_000_000
                );
                if let (Ok(id_val), Ok(known_ts)) = (id, known) {
                    records.push(VersionedRecord {
                        id: id_val,
                        stamp: BiTemporalStamp::new(known_ts, known_ts),
                        payload,
                    });
                }
            }
            let base_out = select_available(&records, cutoff_ts);

            let mut perturbed = records;
            for (k, pos_delta, payload) in future_items {
                let id = EventId::parse(&format!("evt-{k}"));
                let known = Timestamp::from_unix_nanos(
                    cutoff_ts.as_unix_nanos() + i128::from(pos_delta) * 1_000_000_000
                );
                if let (Ok(id_val), Ok(known_ts)) = (id, known) {
                    perturbed.push(VersionedRecord {
                        id: id_val,
                        stamp: BiTemporalStamp::new(known_ts, known_ts),
                        payload,
                    });
                }
            }
            let pert_out = select_available(&perturbed, cutoff_ts);
            prop_assert_eq!(base_out, pert_out);
        }
    }

    #[test]
    fn proptest_q490_deduplicate_by_id_is_stable_and_unique(
        pairs in prop::collection::vec((0u16..15, any::<i32>()), 0..60),
    ) {
        let mut input = Vec::with_capacity(pairs.len());
        for (k, v) in pairs {
            if let Ok(id) = EventId::parse(&format!("id-{k}")) {
                input.push((id, v));
            }
        }
        let output = deduplicate_by_id(input.clone());

        let mut seen = BTreeSet::new();
        for (id, _) in &output {
            let inserted = seen.insert(id.clone());
            prop_assert!(inserted);
        }

        let mut expected = Vec::new();
        let mut seen_expected = BTreeSet::new();
        for (id, v) in input {
            if seen_expected.insert(id.clone()) {
                expected.push((id, v));
            }
        }
        prop_assert_eq!(output, expected);
    }
}
