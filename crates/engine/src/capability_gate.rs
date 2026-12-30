//! Deterministic, fail-closed 7-dimension Strategy Capability & Compliance Gate
//! (`M28a`, `Q635`-`Q639`, `Q659`-`Q662`, ADR 014, ADR 016).
//!
//! Validates every strategy capability declaration across:
//! 1. Broker capabilities & pinned adapter template version
//! 2. Account permissions (read-only, grants, revocations)
//! 3. User configuration (explicit allow/deny flags)
//! 4. Employer compliance policy & attestation freshness
//! 5. Market data availability
//! 6. Risk model availability
//! 7. Execution environment (10-mode isolation & Q635 derivatives/leverage guard)
//!
//! Plus explicit ETF wrapper verification (Q636).
//!
//! Pure and panic-free: zero I/O, zero ambient clocks, zero unsafe code.

use std::collections::{BTreeMap, BTreeSet};

use maxfolio_domain::{
    CapabilityDeclaration, EnvironmentCapabilities, EtfWrapperProfile, EtfWrapperTrait,
    ExecutionFeature, ExecutionMode, InstrumentClass, MarketDataCapability, RiskModelKind,
};
use serde::{Deserialize, Serialize};

/// The 7 capability validation dimensions (`Q639`) plus explicit ETF wrapper checks (`Q636`).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum CapabilityDimension {
    Broker,
    AccountPermissions,
    UserConfig,
    EmployerCompliance,
    MarketData,
    RiskModel,
    ExecutionEnvironment,
    EtfWrapper,
}

/// Structured fail-closed refusal reason referencing its dimension and requirement ID.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CapabilityGateRefusal {
    pub dimension: CapabilityDimension,
    pub code: String,
    pub message: String,
    pub requirement_id: String,
}

/// Data-only compliance policy inputs derived from an ADR 016 `CompliancePolicy` rule pack.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CompliancePolicyInput {
    pub policy_version: String,
    #[serde(default)]
    pub policy_hash: Option<String>,
    #[serde(default)]
    pub blocked_symbols: BTreeSet<String>,
    #[serde(default)]
    pub blocked_instrument_classes: BTreeSet<InstrumentClass>,
    #[serde(default)]
    pub restricted_wrapper_traits: BTreeSet<EtfWrapperTrait>,
    pub preclearance_required: bool,
    #[serde(default)]
    pub attestation_max_age_s: Option<i64>,
    #[serde(default = "default_true")]
    pub require_verified_etf_wrappers: bool,
}

fn default_true() -> bool {
    true
}

/// Freshness and verification attestation accompanying an employer compliance policy.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct ComplianceAttestation {
    pub policy_version: String,
    #[serde(default)]
    pub policy_hash: Option<String>,
    #[serde(default)]
    pub age_s: Option<i64>,
    pub preclearance_granted: bool,
    pub effective_active: bool,
}

/// Complete deterministic input for [`evaluate_capability_gate`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CapabilityGateRequest {
    pub manifest_version: String,
    pub required: CapabilityDeclaration,
    #[serde(default)]
    pub target_symbols: Vec<String>,
    #[serde(default)]
    pub etf_wrappers: Vec<EtfWrapperProfile>,
    pub broker: EnvironmentCapabilities,
    #[serde(default)]
    pub broker_template_version: Option<String>,
    pub account_permissions: EnvironmentCapabilities,
    pub account_read_only: bool,
    #[serde(default)]
    pub revoked_instruments: BTreeSet<InstrumentClass>,
    #[serde(default)]
    pub revoked_execution_features: BTreeSet<ExecutionFeature>,
    pub user_config: EnvironmentCapabilities,
    pub user_allows_derivatives: bool,
    pub user_allows_leverage_or_shorting: bool,
    #[serde(default)]
    pub compliance_policy: Option<CompliancePolicyInput>,
    #[serde(default)]
    pub compliance_attestation: Option<ComplianceAttestation>,
    #[serde(default)]
    pub market_data: BTreeSet<MarketDataCapability>,
    #[serde(default)]
    pub risk_models: BTreeSet<RiskModelKind>,
    pub execution_mode: ExecutionMode,
    #[serde(default)]
    pub environment_allowed_modes: BTreeSet<ExecutionMode>,
    pub is_mutating: bool,
}

/// Deterministic verdict returned by [`evaluate_capability_gate`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CapabilityGateVerdict {
    pub allowed: bool,
    pub manifest_version: String,
    #[serde(default)]
    pub compliance_policy_version: Option<String>,
    #[serde(default)]
    pub compliance_policy_hash: Option<String>,
    pub execution_mode: ExecutionMode,
    pub refusal_codes: Vec<String>,
    pub reasons: Vec<CapabilityGateRefusal>,
}

fn push_refusal(
    reasons: &mut Vec<CapabilityGateRefusal>,
    codes: &mut Vec<String>,
    dimension: CapabilityDimension,
    code: &str,
    message: impl Into<String>,
    requirement_id: &str,
) {
    codes.push(code.to_string());
    reasons.push(CapabilityGateRefusal {
        dimension,
        code: code.to_string(),
        message: message.into(),
        requirement_id: requirement_id.to_string(),
    });
}

fn normalize_symbol(symbol: &str) -> String {
    symbol.trim().to_ascii_uppercase()
}

/// Returns `true` when `mode` permits research-only derivative evaluation (`Q635`).
pub fn is_research_only_mode(mode: ExecutionMode) -> bool {
    matches!(
        mode,
        ExecutionMode::Backtest | ExecutionMode::Replay | ExecutionMode::Research
    )
}

/// Returns `true` when `mode` has live execution or live recommendation authority.
pub fn is_live_authority_mode(mode: ExecutionMode) -> bool {
    matches!(
        mode,
        ExecutionMode::LiveShadow
            | ExecutionMode::RecommendationOnly
            | ExecutionMode::ApprovalLive
            | ExecutionMode::AutomatedLive
    )
}

/// Returns `true` when a compliance attestation age fails freshness policy (`max_age_s`).
pub fn is_attestation_stale(age_s: Option<i64>, max_age_s: Option<i64>) -> bool {
    let Some(max_age) = max_age_s else {
        return false;
    };
    match age_s {
        None => true,
        Some(age) => age < 0 || max_age < 0 || age > max_age,
    }
}

/// Returns `true` only when all four ETF wrapper verification axes are explicitly verified (`Q636`).
pub fn is_etf_wrapper_verified(profile: &EtfWrapperProfile) -> bool {
    profile.compliance_verified
        && profile.suitability_verified
        && profile.liquidity_verified
        && profile.risk_equivalence_verified
}

/// Pure, fail-closed 7-dimension capability & compliance gate evaluator (`M28a`).
pub fn evaluate_capability_gate(req: &CapabilityGateRequest) -> CapabilityGateVerdict {
    let mut reasons = Vec::new();
    let mut refusal_codes = Vec::new();

    if req.manifest_version.trim().is_empty() {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            CapabilityDimension::ExecutionEnvironment,
            "manifest_version_missing",
            "Capability manifest version must be non-empty for reproducibility.",
            "Q638",
        );
    }

    // Dimension 1: Broker capabilities & pinned adapter template version (Q639).
    if req
        .broker_template_version
        .as_deref()
        .is_none_or(|v| v.trim().is_empty())
    {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            CapabilityDimension::Broker,
            "broker_missing_version",
            "Broker capability descriptor is missing a pinned template version.",
            "Q639",
        );
    }
    for &inst in &req.required.required_instruments {
        if !req.broker.instruments.contains(&inst) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::Broker,
                "broker_missing_instrument",
                format!("Broker does not support required instrument class {inst:?}."),
                "Q639",
            );
        }
    }
    for &feature in &req.required.required_execution_features {
        if !req.broker.execution_features.contains(&feature) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::Broker,
                "broker_missing_feature",
                format!("Broker does not support required execution feature {feature:?}."),
                "Q639",
            );
        }
    }

    // Dimension 2: Account permissions (read-only, revocations, grants) (Q639).
    if req.account_read_only && req.is_mutating {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            CapabilityDimension::AccountPermissions,
            "account_read_only",
            "Account is read-only and refuses mutating strategy actions.",
            "Q639",
        );
    }
    for &inst in &req.required.required_instruments {
        if req.revoked_instruments.contains(&inst) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::AccountPermissions,
                "account_permission_revoked",
                format!("Account permission for instrument class {inst:?} is revoked."),
                "Q639",
            );
        } else if !req.account_permissions.instruments.contains(&inst) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::AccountPermissions,
                "account_missing_instrument",
                format!("Account permissions do not include instrument class {inst:?}."),
                "Q639",
            );
        }
    }
    for &feature in &req.required.required_execution_features {
        if req.revoked_execution_features.contains(&feature) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::AccountPermissions,
                "account_permission_revoked",
                format!("Account permission for execution feature {feature:?} is revoked."),
                "Q639",
            );
        } else if !req
            .account_permissions
            .execution_features
            .contains(&feature)
        {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::AccountPermissions,
                "account_missing_feature",
                format!("Account permissions do not include execution feature {feature:?}."),
                "Q639",
            );
        }
    }

    // Dimension 3: User configuration (Q639, Q635).
    for &inst in &req.required.required_instruments {
        if !req.user_config.instruments.contains(&inst) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::UserConfig,
                "user_missing_instrument",
                format!("User configuration does not enable instrument class {inst:?}."),
                "Q639",
            );
        }
        if inst.is_derivative() && !req.user_allows_derivatives {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::UserConfig,
                "user_derivatives_disabled",
                format!("User configuration disables derivative instrument class {inst:?}."),
                "Q635",
            );
        }
    }
    for &feature in &req.required.required_execution_features {
        if !req.user_config.execution_features.contains(&feature) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::UserConfig,
                "user_missing_feature",
                format!("User configuration does not enable execution feature {feature:?}."),
                "Q639",
            );
        }
        if feature.is_leverage_or_shorting() && !req.user_allows_leverage_or_shorting {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::UserConfig,
                "user_leverage_or_shorting_disabled",
                format!("User configuration disables leverage/shorting feature {feature:?}."),
                "Q635",
            );
        }
    }

    // Dimension 4: Employer compliance policy & attestation freshness (Q639, Q659-Q662).
    let (
        compliance_policy_version,
        compliance_policy_hash,
        require_verified_etf,
        restricted_traits,
    ) = match &req.compliance_policy {
        None => {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::EmployerCompliance,
                "compliance_policy_missing",
                "No active employer compliance policy rule pack was provided; failing closed.",
                "Q639",
            );
            (None, None, true, BTreeSet::new())
        }
        Some(policy) => {
            if policy.policy_version.trim().is_empty() {
                push_refusal(
                    &mut reasons,
                    &mut refusal_codes,
                    CapabilityDimension::EmployerCompliance,
                    "compliance_policy_missing",
                    "Compliance policy version must be non-empty.",
                    "Q660",
                );
            }

            let blocked_symbols: BTreeSet<String> = policy
                .blocked_symbols
                .iter()
                .map(|s| normalize_symbol(s))
                .collect();
            for symbol in &req.target_symbols {
                let norm = normalize_symbol(symbol);
                if blocked_symbols.contains(&norm) {
                    push_refusal(
                        &mut reasons,
                        &mut refusal_codes,
                        CapabilityDimension::EmployerCompliance,
                        "compliance_symbol_blocked",
                        format!("Symbol {norm} is blocked by employer compliance policy."),
                        "Q639",
                    );
                }
            }
            for &inst in &req.required.required_instruments {
                if policy.blocked_instrument_classes.contains(&inst) {
                    push_refusal(
                        &mut reasons,
                        &mut refusal_codes,
                        CapabilityDimension::EmployerCompliance,
                        "compliance_instrument_blocked",
                        format!(
                            "Instrument class {inst:?} is blocked by employer compliance policy."
                        ),
                        "Q639",
                    );
                }
            }

            // Attestation verification (effective date, hash pin, preclearance, freshness).
            match &req.compliance_attestation {
                None => {
                    push_refusal(
                        &mut reasons,
                        &mut refusal_codes,
                        CapabilityDimension::EmployerCompliance,
                        "compliance_attestation_unverified",
                        "Compliance attestation is missing; failing closed.",
                        "Q639",
                    );
                }
                Some(att) => {
                    if !att.effective_active {
                        push_refusal(
                            &mut reasons,
                            &mut refusal_codes,
                            CapabilityDimension::EmployerCompliance,
                            "compliance_policy_inactive",
                            "Compliance policy is outside its active effective date range.",
                            "Q660",
                        );
                    }
                    let policy_hash_clean = policy
                        .policy_hash
                        .as_deref()
                        .map(str::trim)
                        .filter(|s| !s.is_empty());
                    let att_hash_clean = att
                        .policy_hash
                        .as_deref()
                        .map(str::trim)
                        .filter(|s| !s.is_empty());
                    if att.policy_version != policy.policy_version
                        || policy_hash_clean.is_none()
                        || att_hash_clean != policy_hash_clean
                    {
                        push_refusal(
                            &mut reasons,
                            &mut refusal_codes,
                            CapabilityDimension::EmployerCompliance,
                            "compliance_attestation_unverified",
                            "Compliance attestation version or pinned hash is missing or does not match the active policy.",
                            "Q661",
                        );
                    }
                    if policy.preclearance_required && !att.preclearance_granted {
                        push_refusal(
                            &mut reasons,
                            &mut refusal_codes,
                            CapabilityDimension::EmployerCompliance,
                            "compliance_preclearance_missing",
                            "Employer compliance requires preclearance, which has not been granted.",
                            "Q639",
                        );
                    }
                    if is_attestation_stale(att.age_s, policy.attestation_max_age_s) {
                        let msg = match (att.age_s, policy.attestation_max_age_s) {
                            (None, Some(_)) => {
                                "Compliance attestation age is missing while attestation_max_age_s is enforced.".to_string()
                            }
                            (Some(age_s), Some(max_age_s)) => format!(
                                "Compliance attestation age {age_s}s exceeds max allowed {max_age_s}s."
                            ),
                            _ => "Compliance attestation failed freshness validation.".to_string(),
                        };
                        push_refusal(
                            &mut reasons,
                            &mut refusal_codes,
                            CapabilityDimension::EmployerCompliance,
                            "compliance_attestation_stale",
                            msg,
                            "Q639",
                        );
                    }
                }
            }

            (
                Some(policy.policy_version.clone()),
                policy.policy_hash.clone(),
                policy.require_verified_etf_wrappers,
                policy.restricted_wrapper_traits.clone(),
            )
        }
    };

    // Dimension 5: Market data availability (Q639).
    for &feed in &req.required.required_market_data {
        if !req.market_data.contains(&feed) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::MarketData,
                "market_data_missing",
                format!("Required market data feed {feed:?} is unavailable."),
                "Q639",
            );
        }
    }

    // Dimension 6: Risk model availability (Q639).
    for &model in &req.required.required_risk_models {
        if !req.risk_models.contains(&model) {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::RiskModel,
                "risk_model_missing",
                format!("Required risk model {model:?} is unavailable."),
                "Q639",
            );
        }
    }

    // Dimension 7: Execution environment & Q635 derivatives/leverage guard.
    if !req
        .required
        .allowed_execution_modes
        .contains(&req.execution_mode)
    {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            CapabilityDimension::ExecutionEnvironment,
            "strategy_mode_disallowed",
            format!(
                "Strategy does not authorize execution mode {:?}.",
                req.execution_mode
            ),
            "Q639",
        );
    }
    if !req.environment_allowed_modes.contains(&req.execution_mode) {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            CapabilityDimension::ExecutionEnvironment,
            "environment_mode_disallowed",
            format!(
                "Execution environment does not permit mode {:?}.",
                req.execution_mode
            ),
            "Q639",
        );
    }
    if req
        .required
        .required_instruments
        .iter()
        .any(|inst| inst.is_derivative())
        && !is_research_only_mode(req.execution_mode)
    {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            CapabilityDimension::ExecutionEnvironment,
            "derivatives_non_research_forbidden",
            format!(
                "Options/futures strategies are research-only initially and refused in mode {:?}.",
                req.execution_mode
            ),
            "Q635",
        );
    }
    if req
        .required
        .required_execution_features
        .iter()
        .any(|feat| feat.is_leverage_or_shorting())
        && is_live_authority_mode(req.execution_mode)
    {
        push_refusal(
            &mut reasons,
            &mut refusal_codes,
            CapabilityDimension::ExecutionEnvironment,
            "short_or_leverage_live_forbidden",
            format!(
                "Short selling and margin borrowing are forbidden in live mode {:?}.",
                req.execution_mode
            ),
            "Q635",
        );
    }

    // Detect duplicate normalized ETF wrapper profiles fail-closed (Q636).
    let mut profiles_by_symbol: BTreeMap<String, &EtfWrapperProfile> = BTreeMap::new();
    let mut duplicate_wrapper_symbols: BTreeSet<String> = BTreeSet::new();
    for profile in &req.etf_wrappers {
        let norm = normalize_symbol(&profile.symbol);
        if profiles_by_symbol.insert(norm.clone(), profile).is_some()
            && duplicate_wrapper_symbols.insert(norm.clone())
        {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::EtfWrapper,
                "etf_wrapper_profile_duplicate",
                format!("Duplicate ETF wrapper profile supplied for symbol {norm}."),
                "Q636",
            );
        }
    }

    // Always enforce restricted wrapper traits on any provided profile (Q636),
    // even when `require_verified_etf_wrappers` is false.
    if !restricted_traits.is_empty() {
        for profile in &req.etf_wrappers {
            let norm = normalize_symbol(&profile.symbol);
            for &trait_kind in &profile.wrapper_traits {
                if restricted_traits.contains(&trait_kind) {
                    push_refusal(
                        &mut reasons,
                        &mut refusal_codes,
                        CapabilityDimension::EtfWrapper,
                        "etf_wrapper_restricted_trait",
                        format!("ETF wrapper {norm} carries restricted trait {trait_kind:?}."),
                        "Q636",
                    );
                }
            }
        }
    }

    // ETF wrapper verification (Q636): never assume an ETF wrapper implies equivalence.
    if require_verified_etf
        && req
            .required
            .required_instruments
            .contains(&InstrumentClass::Etf)
    {
        if req.target_symbols.is_empty() {
            push_refusal(
                &mut reasons,
                &mut refusal_codes,
                CapabilityDimension::EtfWrapper,
                "etf_wrapper_profile_missing",
                "ETF strategy requires explicit target_symbols with verified wrapper profiles.",
                "Q636",
            );
        }

        for symbol in &req.target_symbols {
            let norm = normalize_symbol(symbol);
            match profiles_by_symbol.get(&norm) {
                None => {
                    push_refusal(
                        &mut reasons,
                        &mut refusal_codes,
                        CapabilityDimension::EtfWrapper,
                        "etf_wrapper_profile_missing",
                        format!("Missing ETF wrapper verification profile for symbol {norm}."),
                        "Q636",
                    );
                }
                Some(profile) => {
                    if !is_etf_wrapper_verified(profile) {
                        if !profile.compliance_verified {
                            push_refusal(
                                &mut reasons,
                                &mut refusal_codes,
                                CapabilityDimension::EtfWrapper,
                                "etf_wrapper_compliance_unverified",
                                format!("ETF wrapper {norm} has unverified compliance status."),
                                "Q636",
                            );
                        }
                        if !profile.suitability_verified {
                            push_refusal(
                                &mut reasons,
                                &mut refusal_codes,
                                CapabilityDimension::EtfWrapper,
                                "etf_wrapper_suitability_unverified",
                                format!("ETF wrapper {norm} has unverified suitability status."),
                                "Q636",
                            );
                        }
                        if !profile.liquidity_verified {
                            push_refusal(
                                &mut reasons,
                                &mut refusal_codes,
                                CapabilityDimension::EtfWrapper,
                                "etf_wrapper_liquidity_unverified",
                                format!("ETF wrapper {norm} has unverified liquidity status."),
                                "Q636",
                            );
                        }
                        if !profile.risk_equivalence_verified {
                            push_refusal(
                                &mut reasons,
                                &mut refusal_codes,
                                CapabilityDimension::EtfWrapper,
                                "etf_wrapper_risk_equivalence_unverified",
                                format!(
                                    "ETF wrapper {norm} has unverified risk equivalence status."
                                ),
                                "Q636",
                            );
                        }
                    }
                }
            }
        }
    }

    CapabilityGateVerdict {
        allowed: reasons.is_empty(),
        manifest_version: req.manifest_version.clone(),
        compliance_policy_version,
        compliance_policy_hash,
        execution_mode: req.execution_mode,
        refusal_codes,
        reasons,
    }
}
