//! Unit and property-based tests for M04d execution-mode isolation policy.

use maxfolio_domain::{
    EnvironmentTier, ExecutionMode, ExecutionModeError, ExecutionPortKind, IntradaySchedulePolicy,
    MIN_INTRADAY_INTERVAL_SECONDS, ModeTransitionRequest, assert_port_access, list_mode_policies,
    policy_for_mode, validate_intraday_schedule, validate_mode_transition,
};
use proptest::prelude::*;

const ALL_MODES: [ExecutionMode; 10] = [
    ExecutionMode::Disabled,
    ExecutionMode::Backtest,
    ExecutionMode::Replay,
    ExecutionMode::Research,
    ExecutionMode::LocalSimulation,
    ExecutionMode::BrokerPaper,
    ExecutionMode::LiveShadow,
    ExecutionMode::RecommendationOnly,
    ExecutionMode::ApprovalLive,
    ExecutionMode::AutomatedLive,
];

const ALL_PORTS: [ExecutionPortKind; 6] = [
    ExecutionPortKind::None,
    ExecutionPortKind::SimulatedBroker,
    ExecutionPortKind::PaperBroker,
    ExecutionPortKind::RecommendationOnly,
    ExecutionPortKind::ApprovalLive,
    ExecutionPortKind::AutomatedLive,
];

const VALID_EVIDENCE_HASH: &str =
    "0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef";

#[test]
fn all_ten_modes_have_deterministic_policies() {
    let policies = list_mode_policies();
    assert_eq!(policies.len(), 10);
    for (idx, mode) in ALL_MODES.iter().enumerate() {
        let p = policy_for_mode(*mode);
        assert_eq!(p.mode, *mode);
        assert_eq!(policies[idx], p);
    }
}

#[test]
fn non_live_modes_never_grant_live_authority() {
    for mode in [
        ExecutionMode::Disabled,
        ExecutionMode::Backtest,
        ExecutionMode::Replay,
        ExecutionMode::Research,
        ExecutionMode::LocalSimulation,
        ExecutionMode::BrokerPaper,
        ExecutionMode::LiveShadow,
    ] {
        let p = policy_for_mode(mode);
        assert!(
            !p.allows_live_credentials,
            "{mode:?} must not access live creds"
        );
        assert!(
            !p.allows_live_reservations,
            "{mode:?} must not access live reservations"
        );
        assert!(
            !p.allows_live_state_mutation,
            "{mode:?} must not mutate live state"
        );
    }

    assert_eq!(policy_for_mode(ExecutionMode::Disabled).environment, None);
    assert_eq!(policy_for_mode(ExecutionMode::Disabled).task_queue, None);
    assert_eq!(policy_for_mode(ExecutionMode::Disabled).priority, 0);

    for mode in [
        ExecutionMode::Backtest,
        ExecutionMode::Replay,
        ExecutionMode::Research,
    ] {
        let p = policy_for_mode(mode);
        assert_eq!(p.environment, Some(EnvironmentTier::Research));
        assert_eq!(p.task_queue, Some("maxfolio-research-v1"));
        assert_eq!(p.execution_port, ExecutionPortKind::None);
        assert!(p.requires_immutable_partition_ref);
    }

    assert_eq!(
        policy_for_mode(ExecutionMode::LocalSimulation).execution_port,
        ExecutionPortKind::SimulatedBroker
    );
    assert_eq!(
        policy_for_mode(ExecutionMode::BrokerPaper).execution_port,
        ExecutionPortKind::PaperBroker
    );
    assert_eq!(
        policy_for_mode(ExecutionMode::LiveShadow).execution_port,
        ExecutionPortKind::None
    );
}

#[test]
fn port_access_fails_closed_for_unauthorized_ports() {
    for mode in ALL_MODES {
        let p = policy_for_mode(mode);
        for requested in ALL_PORTS {
            let res = assert_port_access(mode, requested);
            if requested == ExecutionPortKind::None || requested == p.execution_port {
                assert!(res.is_ok(), "{mode:?} should allow {requested:?}");
            } else {
                assert_eq!(
                    res,
                    Err(ExecutionModeError::PortAccessDenied {
                        mode,
                        requested_port: requested,
                        granted_port: p.execution_port,
                    })
                );
            }
        }
    }
}

#[test]
fn mode_transitions_gate_live_promotion_and_allow_disable() {
    // Emergency stop to disabled is always allowed without evidence.
    for from in ALL_MODES {
        let req = ModeTransitionRequest {
            from_mode: from,
            to_mode: ExecutionMode::Disabled,
            authorization_ref: None,
            evidence_hash: None,
            approved_target_mode: None,
        };
        assert!(
            validate_mode_transition(&req).is_ok(),
            "{from:?} -> Disabled must succeed"
        );
    }

    // Promotion from non-live or recommendation_only to approval_live/automated_live fails closed.
    for from in [
        ExecutionMode::Research,
        ExecutionMode::Backtest,
        ExecutionMode::LocalSimulation,
        ExecutionMode::BrokerPaper,
        ExecutionMode::LiveShadow,
        ExecutionMode::RecommendationOnly,
    ] {
        for to in [ExecutionMode::ApprovalLive, ExecutionMode::AutomatedLive] {
            let missing_auth = ModeTransitionRequest {
                from_mode: from,
                to_mode: to,
                authorization_ref: None,
                evidence_hash: None,
                approved_target_mode: None,
            };
            assert!(matches!(
                validate_mode_transition(&missing_auth),
                Err(ExecutionModeError::PromotionAuthorizationRequired { .. })
            ));

            let bad_hash = ModeTransitionRequest {
                from_mode: from,
                to_mode: to,
                authorization_ref: Some("auth-001".to_string()),
                evidence_hash: Some("not-a-sha256".to_string()),
                approved_target_mode: Some(to),
            };
            assert!(matches!(
                validate_mode_transition(&bad_hash),
                Err(ExecutionModeError::InvalidEvidenceHash { .. })
            ));

            let mismatched_target = ModeTransitionRequest {
                from_mode: from,
                to_mode: to,
                authorization_ref: Some("auth-001".to_string()),
                evidence_hash: Some(VALID_EVIDENCE_HASH.to_string()),
                approved_target_mode: Some(ExecutionMode::BrokerPaper),
            };
            assert!(matches!(
                validate_mode_transition(&mismatched_target),
                Err(ExecutionModeError::ApprovedTargetMismatch { .. })
            ));

            let authorized = ModeTransitionRequest {
                from_mode: from,
                to_mode: to,
                authorization_ref: Some("auth-001".to_string()),
                evidence_hash: Some(VALID_EVIDENCE_HASH.to_string()),
                approved_target_mode: Some(to),
            };
            assert!(validate_mode_transition(&authorized).is_ok());
        }
    }

    // Downgrade from automated_live to broker_paper succeeds without new promotion evidence.
    let downgrade = ModeTransitionRequest {
        from_mode: ExecutionMode::AutomatedLive,
        to_mode: ExecutionMode::BrokerPaper,
        authorization_ref: None,
        evidence_hash: None,
        approved_target_mode: None,
    };
    assert!(validate_mode_transition(&downgrade).is_ok());
}

#[test]
fn intraday_schedule_enforces_non_hft_floor_and_mode_eligibility() {
    let valid = IntradaySchedulePolicy {
        enabled: true,
        min_interval_seconds: MIN_INTRADAY_INTERVAL_SECONDS,
        max_runs_per_day: 24,
    };
    assert!(validate_intraday_schedule(&valid, ExecutionMode::LocalSimulation).is_ok());
    assert!(validate_intraday_schedule(&valid, ExecutionMode::LiveShadow).is_ok());
    assert!(validate_intraday_schedule(&valid, ExecutionMode::ApprovalLive).is_ok());

    let hft = IntradaySchedulePolicy {
        enabled: true,
        min_interval_seconds: 5,
        max_runs_per_day: 1000,
    };
    assert!(matches!(
        validate_intraday_schedule(&hft, ExecutionMode::LocalSimulation),
        Err(ExecutionModeError::HftIntervalRejected { .. })
    ));

    assert!(matches!(
        validate_intraday_schedule(&valid, ExecutionMode::Disabled),
        Err(ExecutionModeError::IntradayNotPermitted { .. })
    ));
    assert!(matches!(
        validate_intraday_schedule(&valid, ExecutionMode::Research),
        Err(ExecutionModeError::IntradayNotPermitted { .. })
    ));

    let disabled_sched = IntradaySchedulePolicy {
        enabled: false,
        min_interval_seconds: 0,
        max_runs_per_day: 0,
    };
    assert!(validate_intraday_schedule(&disabled_sched, ExecutionMode::Disabled).is_ok());
}

proptest! {
    #[test]
    fn concurrent_non_live_modes_never_bleed_into_live_authority(
        non_live_idx in 0usize..7,
        live_idx in 7usize..10,
    ) {
        let non_live = ALL_MODES[non_live_idx];
        let live = ALL_MODES[live_idx];
        let p_nl = policy_for_mode(non_live);
        let p_live = policy_for_mode(live);

        prop_assert!(!p_nl.allows_live_credentials);
        prop_assert!(!p_nl.allows_live_reservations);
        prop_assert!(!p_nl.allows_live_state_mutation);
        prop_assert_ne!(p_nl.task_queue, p_live.task_queue);
        prop_assert!(p_nl.priority < p_live.priority);
        prop_assert!(assert_port_access(non_live, ExecutionPortKind::ApprovalLive).is_err());
        prop_assert!(assert_port_access(non_live, ExecutionPortKind::AutomatedLive).is_err());
    }
}
