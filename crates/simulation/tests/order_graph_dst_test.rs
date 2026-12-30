//! Seeded DST test suite for durable order graphs (`M10b`, `Q173`, `Q673`).

use maxfolio_simulation::{OrderGraphDstConfig, run_order_graph_dst};

type TestResult = Result<(), Box<dyn std::error::Error>>;

#[test]
fn seeded_order_graph_dst_passes_across_many_seeds() -> TestResult {
    for seed in 1..=64 {
        let cfg = OrderGraphDstConfig {
            seed,
            drop_submit_bps: 5_000,
            duplicate_fill_bps: 5_000,
            cancel_partial_bps: 5_000,
            stale_fence_attempt_bps: 5_000,
        };
        let report = run_order_graph_dst(&cfg)?;
        assert!(
            report.passed,
            "seed {seed} failed: {:?}",
            report.failure_reason
        );
        assert!(report.independent_branch_filled);
    }
    Ok(())
}

#[test]
fn seeded_order_graph_dst_is_reproducible() -> TestResult {
    let cfg = OrderGraphDstConfig {
        seed: 42,
        drop_submit_bps: 10_000,
        duplicate_fill_bps: 10_000,
        cancel_partial_bps: 10_000,
        stale_fence_attempt_bps: 10_000,
    };
    let r1 = run_order_graph_dst(&cfg)?;
    let r2 = run_order_graph_dst(&cfg)?;
    assert_eq!(r1, r2);
    assert!(r1.passed);
    assert_eq!(r1.submit_acks_dropped, 1);
    assert_eq!(r1.blind_retries_blocked, 1);
    assert_eq!(r1.replan_blocked_before_reconcile, 1);
    assert_eq!(r1.fills_deduplicated, 1);
    assert_eq!(r1.stale_fences_rejected, 1);
    assert!(r1.replan_emitted);
    Ok(())
}
