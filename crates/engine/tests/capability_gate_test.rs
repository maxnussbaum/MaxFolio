//! TDD tests for the 7-dimension fail-closed Capability & Compliance Gate (`M28a`, `Q635`-`Q639`, `Q659`-`Q662`).

use std::collections::BTreeSet;

use maxfolio_domain::{
    CapabilityDeclaration, EnvironmentCapabilities, EtfWrapperProfile, EtfWrapperTrait,
    ExecutionFeature, ExecutionMode, InstrumentClass, MarketDataCapability, RiskModelKind,
    RulePackFormat, RulePackKind, RulePackPayload, parse_rule_pack,
};
use maxfolio_engine::{
    CapabilityDimension, CapabilityGateRequest, ComplianceAttestation, CompliancePolicyInput,
    evaluate_capability_gate,
};
use proptest::prelude::*;

fn all_basic_instruments() -> BTreeSet<InstrumentClass> {
    [
        InstrumentClass::Etf,
        InstrumentClass::Equity,
        InstrumentClass::CashEquivalent,
    ]
    .into_iter()
    .collect()
}

fn base_caps() -> EnvironmentCapabilities {
    EnvironmentCapabilities {
        instruments: all_basic_instruments(),
        market_data: [MarketDataCapability::EndOfDayPrices].into_iter().collect(),
        execution_features: [
            ExecutionFeature::MarketOrders,
            ExecutionFeature::LimitOrders,
        ]
        .into_iter()
        .collect(),
        risk_models: [RiskModelKind::BasicExposure].into_iter().collect(),
        allowed_execution_modes: [ExecutionMode::Backtest, ExecutionMode::BrokerPaper]
            .into_iter()
            .collect(),
    }
}

fn base_required() -> CapabilityDeclaration {
    CapabilityDeclaration {
        required_instruments: [InstrumentClass::Etf].into_iter().collect(),
        required_market_data: [MarketDataCapability::EndOfDayPrices].into_iter().collect(),
        required_execution_features: [ExecutionFeature::MarketOrders].into_iter().collect(),
        required_risk_models: [RiskModelKind::BasicExposure].into_iter().collect(),
        allowed_execution_modes: [ExecutionMode::Backtest, ExecutionMode::BrokerPaper]
            .into_iter()
            .collect(),
    }
}

fn verified_etf(symbol: &str) -> EtfWrapperProfile {
    EtfWrapperProfile {
        symbol: symbol.to_string(),
        wrapper_traits: BTreeSet::new(),
        compliance_verified: true,
        suitability_verified: true,
        liquidity_verified: true,
        risk_equivalence_verified: true,
    }
}

fn base_compliance_policy() -> CompliancePolicyInput {
    CompliancePolicyInput {
        policy_version: "1.0.0".to_string(),
        policy_hash: Some("a".repeat(64)),
        blocked_symbols: ["RESTRICTED_SYNTH".to_string()].into_iter().collect(),
        blocked_instrument_classes: [InstrumentClass::Option, InstrumentClass::Future]
            .into_iter()
            .collect(),
        restricted_wrapper_traits: [
            EtfWrapperTrait::Leveraged,
            EtfWrapperTrait::Inverse,
            EtfWrapperTrait::Volatility,
            EtfWrapperTrait::DerivativeLinked,
        ]
        .into_iter()
        .collect(),
        preclearance_required: true,
        attestation_max_age_s: Some(86_400),
        require_verified_etf_wrappers: true,
    }
}

fn valid_attestation() -> ComplianceAttestation {
    ComplianceAttestation {
        policy_version: "1.0.0".to_string(),
        policy_hash: Some("a".repeat(64)),
        age_s: Some(600),
        preclearance_granted: true,
        effective_active: true,
    }
}

fn base_request() -> CapabilityGateRequest {
    CapabilityGateRequest {
        manifest_version: "1.0.0".to_string(),
        required: base_required(),
        target_symbols: vec!["VTI_SYNTH".to_string()],
        etf_wrappers: vec![verified_etf("VTI_SYNTH")],
        broker: base_caps(),
        broker_template_version: Some("1.0.0".to_string()),
        account_permissions: base_caps(),
        account_read_only: false,
        revoked_instruments: BTreeSet::new(),
        revoked_execution_features: BTreeSet::new(),
        user_config: base_caps(),
        user_allows_derivatives: false,
        user_allows_leverage_or_shorting: false,
        compliance_policy: Some(base_compliance_policy()),
        compliance_attestation: Some(valid_attestation()),
        market_data: [MarketDataCapability::EndOfDayPrices].into_iter().collect(),
        risk_models: [RiskModelKind::BasicExposure].into_iter().collect(),
        execution_mode: ExecutionMode::BrokerPaper,
        environment_allowed_modes: [ExecutionMode::Backtest, ExecutionMode::BrokerPaper]
            .into_iter()
            .collect(),
        is_mutating: true,
    }
}

#[test]
fn valid_etf_request_passes_all_seven_dimensions() {
    let verdict = evaluate_capability_gate(&base_request());
    assert!(
        verdict.allowed,
        "expected allowed, got {:?}",
        verdict.reasons
    );
    assert!(verdict.refusal_codes.is_empty());
    assert_eq!(verdict.manifest_version, "1.0.0");
    assert_eq!(verdict.compliance_policy_version.as_deref(), Some("1.0.0"));
    assert_eq!(
        verdict.compliance_policy_hash.as_deref(),
        Some("a".repeat(64).as_str())
    );
}

#[test]
fn dimension_1_broker_missing_capability_or_version_refuses() {
    let mut req = base_request();
    req.broker_template_version = None;
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"broker_missing_version".to_string())
    );

    let mut req = base_request();
    req.broker.instruments.remove(&InstrumentClass::Etf);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"broker_missing_instrument".to_string())
    );

    let mut req = base_request();
    req.broker
        .execution_features
        .remove(&ExecutionFeature::MarketOrders);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"broker_missing_feature".to_string())
    );
}

#[test]
fn dimension_2_account_read_only_missing_or_revoked_refuses() {
    let mut req = base_request();
    req.account_read_only = true;
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(v.refusal_codes.contains(&"account_read_only".to_string()));

    let mut req = base_request();
    req.revoked_instruments.insert(InstrumentClass::Etf);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"account_permission_revoked".to_string())
    );

    let mut req = base_request();
    req.revoked_execution_features
        .insert(ExecutionFeature::MarketOrders);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"account_permission_revoked".to_string())
    );

    let mut req = base_request();
    req.account_permissions
        .instruments
        .remove(&InstrumentClass::Etf);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"account_missing_instrument".to_string())
    );
}

#[test]
fn dimension_3_user_config_refuses_disallowed_capabilities() {
    let mut req = base_request();
    req.user_config.instruments.remove(&InstrumentClass::Etf);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"user_missing_instrument".to_string())
    );

    let mut req = base_request();
    req.required
        .required_instruments
        .insert(InstrumentClass::Option);
    req.user_allows_derivatives = false;
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"user_derivatives_disabled".to_string())
    );

    let mut req = base_request();
    req.required
        .required_execution_features
        .insert(ExecutionFeature::ShortSelling);
    req.user_allows_leverage_or_shorting = false;
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"user_leverage_or_shorting_disabled".to_string())
    );
}

#[test]
fn dimension_4_employer_compliance_rules_and_attestation_refuse() {
    let mut req = base_request();
    req.compliance_policy = None;
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"compliance_policy_missing".to_string())
    );

    let mut req = base_request();
    req.target_symbols = vec!["RESTRICTED_SYNTH".to_string()];
    req.etf_wrappers = vec![verified_etf("RESTRICTED_SYNTH")];
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"compliance_symbol_blocked".to_string())
    );

    let mut req = base_request();
    req.required
        .required_instruments
        .insert(InstrumentClass::Option);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"compliance_instrument_blocked".to_string())
    );

    let mut req = base_request();
    req.compliance_attestation = Some(ComplianceAttestation {
        effective_active: false,
        ..valid_attestation()
    });
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"compliance_policy_inactive".to_string())
    );

    let mut req = base_request();
    req.compliance_attestation = Some(ComplianceAttestation {
        preclearance_granted: false,
        ..valid_attestation()
    });
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"compliance_preclearance_missing".to_string())
    );

    let mut req = base_request();
    req.compliance_attestation = Some(ComplianceAttestation {
        age_s: Some(90_000),
        ..valid_attestation()
    });
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"compliance_attestation_stale".to_string())
    );

    let mut req = base_request();
    req.compliance_attestation = Some(ComplianceAttestation {
        policy_hash: Some("b".repeat(64)),
        ..valid_attestation()
    });
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"compliance_attestation_unverified".to_string())
    );
}

#[test]
fn dimension_5_and_6_missing_market_data_and_risk_model_refuse() {
    let mut req = base_request();
    req.market_data.clear();
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(v.refusal_codes.contains(&"market_data_missing".to_string()));
    assert!(
        v.reasons
            .iter()
            .any(|r| r.dimension == CapabilityDimension::MarketData)
    );

    let mut req = base_request();
    req.risk_models.clear();
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(v.refusal_codes.contains(&"risk_model_missing".to_string()));
    assert!(
        v.reasons
            .iter()
            .any(|r| r.dimension == CapabilityDimension::RiskModel)
    );
}

#[test]
fn dimension_7_execution_environment_and_q635_derivatives_gate() {
    let mut req = base_request();
    req.execution_mode = ExecutionMode::AutomatedLive;
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"strategy_mode_disallowed".to_string())
    );
    assert!(
        v.refusal_codes
            .contains(&"environment_mode_disallowed".to_string())
    );

    let mut req = base_request();
    req.required
        .required_instruments
        .insert(InstrumentClass::Future);
    req.required
        .allowed_execution_modes
        .insert(ExecutionMode::BrokerPaper);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"derivatives_non_research_forbidden".to_string())
    );

    let mut req = base_request();
    req.required
        .required_execution_features
        .insert(ExecutionFeature::MarginBorrowing);
    req.execution_mode = ExecutionMode::ApprovalLive;
    req.required
        .allowed_execution_modes
        .insert(ExecutionMode::ApprovalLive);
    req.environment_allowed_modes
        .insert(ExecutionMode::ApprovalLive);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"short_or_leverage_live_forbidden".to_string())
    );
}

#[test]
fn etf_wrapper_unverified_or_restricted_traits_refuse_fail_closed() {
    // Missing wrapper profile entirely
    let mut req = base_request();
    req.etf_wrappers.clear();
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"etf_wrapper_profile_missing".to_string())
    );

    // Individual unverified axes (Q636)
    let mut req = base_request();
    req.etf_wrappers[0].compliance_verified = false;
    assert!(
        evaluate_capability_gate(&req)
            .refusal_codes
            .contains(&"etf_wrapper_compliance_unverified".to_string())
    );

    let mut req = base_request();
    req.etf_wrappers[0].suitability_verified = false;
    assert!(
        evaluate_capability_gate(&req)
            .refusal_codes
            .contains(&"etf_wrapper_suitability_unverified".to_string())
    );

    let mut req = base_request();
    req.etf_wrappers[0].liquidity_verified = false;
    assert!(
        evaluate_capability_gate(&req)
            .refusal_codes
            .contains(&"etf_wrapper_liquidity_unverified".to_string())
    );

    let mut req = base_request();
    req.etf_wrappers[0].risk_equivalence_verified = false;
    assert!(
        evaluate_capability_gate(&req)
            .refusal_codes
            .contains(&"etf_wrapper_risk_equivalence_unverified".to_string())
    );

    // Restricted wrapper traits: leveraged, inverse, volatility
    for trait_kind in [
        EtfWrapperTrait::Leveraged,
        EtfWrapperTrait::Inverse,
        EtfWrapperTrait::Volatility,
        EtfWrapperTrait::DerivativeLinked,
    ] {
        let mut req = base_request();
        req.etf_wrappers[0].wrapper_traits.insert(trait_kind);
        let v = evaluate_capability_gate(&req);
        assert!(!v.allowed, "expected trait {trait_kind:?} to be rejected");
        assert!(
            v.refusal_codes
                .contains(&"etf_wrapper_restricted_trait".to_string())
        );
    }
}

#[test]
fn review_regressions_duplicate_wrapper_restricted_trait_and_blank_hash_fail_closed() {
    // 1. Duplicate normalized ETF wrapper symbols must fail closed
    let mut req = base_request();
    let mut unverified = verified_etf("vti_synth");
    unverified.compliance_verified = false;
    req.etf_wrappers = vec![unverified, verified_etf("VTI_SYNTH")];
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"etf_wrapper_profile_duplicate".to_string())
    );

    // 2. restricted_wrapper_traits enforced even when require_verified_etf_wrappers = false
    let mut req = base_request();
    if let Some(ref mut policy) = req.compliance_policy {
        policy.require_verified_etf_wrappers = false;
    }
    req.etf_wrappers[0]
        .wrapper_traits
        .insert(EtfWrapperTrait::Leveraged);
    let v = evaluate_capability_gate(&req);
    assert!(!v.allowed);
    assert!(
        v.refusal_codes
            .contains(&"etf_wrapper_restricted_trait".to_string())
    );

    // 3. Unpinned (None) or blank policy_hash must fail closed
    for bad_hash in [None, Some("".to_string()), Some("   ".to_string())] {
        let mut req = base_request();
        if let Some(ref mut policy) = req.compliance_policy {
            policy.policy_hash = bad_hash.clone();
        }
        if let Some(ref mut att) = req.compliance_attestation {
            att.policy_hash = bad_hash;
        }
        let v = evaluate_capability_gate(&req);
        assert!(!v.allowed);
        assert!(
            v.refusal_codes
                .contains(&"compliance_attestation_unverified".to_string())
        );
    }
}

#[test]
fn compliance_rule_pack_toml_parses_extended_fields_and_defaults_strict()
-> Result<(), Box<dyn std::error::Error>> {
    let raw = r#"
schema_version = "1.0.0"
pack_id = "compliance-synth-v1"
kind = "compliance_policy"
effective_from = "2026-01-01T00:00:00Z"
provenance_source = "maxfolio-synthetic"
is_synthetic_template = true

[payload]
kind = "compliance_policy"
policy_name = "synthetic_employer_policy"
blocked_symbols = ["RESTRICTED_SYNTH"]
preclearance_required = true
blocked_instrument_classes = ["option", "future"]
restricted_wrapper_traits = ["leveraged", "inverse", "volatility"]
attestation_max_age_s = 86400
"#;
    let pack = parse_rule_pack(raw, RulePackFormat::Toml)?;
    assert_eq!(pack.envelope.kind, RulePackKind::CompliancePolicy);
    match pack.envelope.payload {
        RulePackPayload::CompliancePolicy {
            require_verified_etf_wrappers,
            attestation_max_age_s,
            blocked_instrument_classes,
            restricted_wrapper_traits,
            ..
        } => {
            assert!(
                require_verified_etf_wrappers,
                "must default to true fail-closed"
            );
            assert_eq!(attestation_max_age_s, Some(86_400));
            assert!(blocked_instrument_classes.contains(&InstrumentClass::Option));
            assert!(restricted_wrapper_traits.contains(&EtfWrapperTrait::Leveraged));
        }
        other => return Err(format!("unexpected payload: {other:?}").into()),
    }
    Ok(())
}

proptest! {
    #[test]
    fn fail_closed_monotonicity_never_produces_false_positive(
        account_read_only in any::<bool>(),
        broker_has_etf in any::<bool>(),
        account_has_etf in any::<bool>(),
        user_has_etf in any::<bool>(),
        has_market_data in any::<bool>(),
        has_risk_model in any::<bool>(),
        preclearance_granted in any::<bool>(),
        wrapper_compliance_ok in any::<bool>(),
        wrapper_suitability_ok in any::<bool>(),
        wrapper_liquidity_ok in any::<bool>(),
        wrapper_risk_ok in any::<bool>(),
        is_leveraged in any::<bool>(),
    ) {
        let mut req = base_request();
        req.account_read_only = account_read_only;
        if !broker_has_etf {
            req.broker.instruments.remove(&InstrumentClass::Etf);
        }
        if !account_has_etf {
            req.account_permissions.instruments.remove(&InstrumentClass::Etf);
        }
        if !user_has_etf {
            req.user_config.instruments.remove(&InstrumentClass::Etf);
        }
        if !has_market_data {
            req.market_data.clear();
        }
        if !has_risk_model {
            req.risk_models.clear();
        }
        if let Some(ref mut att) = req.compliance_attestation {
            att.preclearance_granted = preclearance_granted;
        }
        req.etf_wrappers[0].compliance_verified = wrapper_compliance_ok;
        req.etf_wrappers[0].suitability_verified = wrapper_suitability_ok;
        req.etf_wrappers[0].liquidity_verified = wrapper_liquidity_ok;
        req.etf_wrappers[0].risk_equivalence_verified = wrapper_risk_ok;
        if is_leveraged {
            req.etf_wrappers[0].wrapper_traits.insert(EtfWrapperTrait::Leveraged);
        }

        let verdict = evaluate_capability_gate(&req);
        let expected_allowed = !account_read_only
            && broker_has_etf
            && account_has_etf
            && user_has_etf
            && has_market_data
            && has_risk_model
            && preclearance_granted
            && wrapper_compliance_ok
            && wrapper_suitability_ok
            && wrapper_liquidity_ok
            && wrapper_risk_ok
            && !is_leveraged;
        prop_assert_eq!(verdict.allowed, expected_allowed);
        prop_assert_eq!(verdict.refusal_codes.is_empty(), expected_allowed);
    }
}
