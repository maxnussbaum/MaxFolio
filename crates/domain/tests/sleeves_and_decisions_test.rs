use std::collections::{BTreeMap, BTreeSet};

use maxfolio_domain::{
    AccountId, ApprovalPolicy, BenchmarkConfig, Cadence, CapabilityDeclaration, CapabilityError,
    CapitalBudget, CashConfig, ConcentrationConfig, ContentHash, CostAndTaxConfig, CurrencyCode,
    DecisionId, DecisionKind, DoNothingReason, DriftConfig, DslFormat, EnvironmentCapabilities,
    ExecutionFeature, ExecutionMode, ExposureConfig, GovernanceConfig, InstrumentClass,
    LeverageAndShortingConfig, LiquidityConfig, MarketDataCapability, Owner, OwnerId, Portfolio,
    PortfolioId, ProposedDecisionEnvelope, ReplayClocks, RiskBudget, RiskConfig, RiskModelKind,
    RulePackError, RulePackFormat, RulePackId, RulePackKind, ScheduleConfig, SleeveConfig,
    SleeveError, SleeveId, SnapshotId, StrategyDslError, StrategyId, StrategyInstance,
    StrategyInstanceId, StrategySleeve, TargetAllocation, TaxAwarenessMode, Timestamp, Weight,
    compile_strategy_dsl, parse_rule_pack, sha256_hex, validate_capabilities,
    validate_non_overlapping_packs,
};
use proptest::prelude::*;

type TestResult = Result<(), Box<dyn std::error::Error>>;

fn sample_clocks() -> Result<ReplayClocks, Box<dyn std::error::Error>> {
    Ok(ReplayClocks::new(
        Timestamp::parse_rfc3339("2026-01-15T14:30:00Z")?,
        Timestamp::parse_rfc3339("2026-01-15T14:31:00Z")?,
        Timestamp::parse_rfc3339("2026-01-15T14:32:00Z")?,
    ))
}

fn sample_hash(tag: &str) -> ContentHash {
    sha256_hex(tag.as_bytes())
}

fn sample_caps() -> CapabilityDeclaration {
    CapabilityDeclaration {
        required_instruments: BTreeSet::from([
            InstrumentClass::Etf,
            InstrumentClass::CashEquivalent,
        ]),
        required_market_data: BTreeSet::from([MarketDataCapability::EndOfDayPrices]),
        required_execution_features: BTreeSet::from([ExecutionFeature::MarketOrders]),
        required_risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
        allowed_execution_modes: BTreeSet::from([
            ExecutionMode::Disabled,
            ExecutionMode::Backtest,
            ExecutionMode::Replay,
            ExecutionMode::LocalSimulation,
        ]),
    }
}

fn sample_granted() -> EnvironmentCapabilities {
    EnvironmentCapabilities {
        instruments: BTreeSet::from([
            InstrumentClass::Etf,
            InstrumentClass::Equity,
            InstrumentClass::CashEquivalent,
        ]),
        market_data: BTreeSet::from([MarketDataCapability::EndOfDayPrices]),
        execution_features: BTreeSet::from([
            ExecutionFeature::MarketOrders,
            ExecutionFeature::LimitOrders,
        ]),
        risk_models: BTreeSet::from([RiskModelKind::BasicExposure]),
        allowed_execution_modes: BTreeSet::from([
            ExecutionMode::Disabled,
            ExecutionMode::Backtest,
            ExecutionMode::Replay,
            ExecutionMode::LocalSimulation,
            ExecutionMode::BrokerPaper,
        ]),
    }
}

#[test]
fn content_hash_validates_lowercase_sha256_hex() {
    let valid = sha256_hex(b"maxfolio");
    assert_eq!(valid.as_str().len(), 64);
    assert!(ContentHash::parse(valid.as_str()).is_ok());
    assert!(ContentHash::parse("not-a-hash").is_err());
    assert!(ContentHash::parse(&valid.as_str().to_uppercase()).is_err());
}

#[test]
fn passive_default_creates_hidden_single_sleeve_at_full_capital() -> TestResult {
    let owner = Owner::new(OwnerId::parse("owner-synth-1")?, "Synthetic Owner")?;
    let portfolio = Portfolio::single_passive_default(
        PortfolioId::parse("pf-synth-1")?,
        owner.owner_id().clone(),
        CurrencyCode::parse("USD")?,
        SleeveId::parse("slv-default")?,
        StrategyInstanceId::parse("inst-default")?,
        StrategyId::parse("strat-passive-synth")?,
        sample_hash("dsl-v1"),
    )?;

    assert!(portfolio.hidden_default_mode());
    assert_eq!(portfolio.sleeves().len(), 1);
    let sleeve = &portfolio.sleeves()[0];
    assert!(sleeve.is_hidden_default());
    assert_eq!(
        sleeve
            .capital_budget()
            .allocation_weight
            .to_decimal_string(),
        "1.0000"
    );
    assert!(!sleeve.risk_budget().allow_borrowing);
    assert!(sleeve.risk_budget().max_gross_leverage_bps <= 10_000);
    assert!(!sleeve.config().leverage_and_shorting.allow_shorting);
    assert_eq!(
        sleeve.instances()[0].execution_mode(),
        ExecutionMode::Disabled
    );
    assert!(portfolio.account_bindings_empty());

    let j1 = portfolio.canonical_json()?;
    let j2 = portfolio.canonical_json()?;
    assert_eq!(j1, j2);
    assert_eq!(portfolio.content_hash()?, sha256_hex(j1.as_bytes()));
    Ok(())
}

#[test]
fn capital_budget_cannot_confer_unbounded_risk_or_borrowing() -> TestResult {
    let small_cap = CapitalBudget::new(
        Weight::parse("0.0500", 4)?,
        Weight::parse("0.1000", 4)?,
        Weight::parse("0.0100", 4)?,
    )?;
    let err = RiskBudget::new(1500, 2000, 1000, 12_000, 10_000, false)
        .err()
        .ok_or("expected borrowing guard error")?;
    assert!(matches!(err, SleeveError::LeverageRequiresBorrowing { .. }));

    let rb = RiskBudget::new(1500, 2000, 1000, 10_000, 10_000, false)?;
    let cfg = SleeveConfig::passive_default();
    let sleeve = StrategySleeve::new(
        SleeveId::parse("slv-small")?,
        PortfolioId::parse("pf-1")?,
        false,
        small_cap,
        rb.clone(),
        cfg,
        BTreeSet::from([AccountId::parse("acct-synth-a")?]),
        vec![],
    )?;
    assert_eq!(sleeve.risk_budget().max_drawdown_bps, rb.max_drawdown_bps);
    Ok(())
}

#[test]
fn sleeve_config_exposes_26_explicit_grouped_parameters_and_validates_invariants() {
    let mut cfg = SleeveConfig {
        risk: RiskConfig {
            max_volatility_bps: 1200,
            max_drawdown_bps: 2000,
            max_var_bps: 800,
        },
        exposure: ExposureConfig {
            max_gross_exposure_bps: 10_000,
            max_net_exposure_bps: 10_000,
        },
        concentration: ConcentrationConfig {
            max_single_instrument_bps: 6000,
            max_sector_bps: 10_000,
        },
        liquidity: LiquidityConfig {
            min_adv_coverage_bps: 500,
            max_illiquid_bps: 0,
        },
        leverage_and_shorting: LeverageAndShortingConfig {
            max_leverage_bps: 10_000,
            allow_shorting: false,
            allow_borrowing: false,
        },
        cash: CashConfig {
            min_cash_reserve_bps: 100,
            cash_sweep_enabled: true,
        },
        schedule: ScheduleConfig {
            signal_cadence: Cadence::Monthly,
            execution_cadence: Cadence::Monthly,
            rebalance_window_utc_hour: 15,
        },
        drift: DriftConfig {
            drift_threshold_bps: 500,
            min_trade_notional_bps: 50,
        },
        cost_and_tax: CostAndTaxConfig {
            max_turnover_annual_bps: 2500,
            cost_model_id: "zero_synth".to_string(),
            tax_awareness_mode: TaxAwarenessMode::TaxAware,
        },
        benchmark: BenchmarkConfig {
            benchmark_id: "bench_synth_global".to_string(),
        },
        governance: GovernanceConfig {
            compute_budget_ms: 5000,
            emergency_shutdown: false,
            approval_policy: ApprovalPolicy::ManualRequired,
        },
    };
    assert!(cfg.validate().is_ok());

    cfg.schedule.rebalance_window_utc_hour = 24;
    assert!(cfg.validate().is_err());
    cfg.schedule.rebalance_window_utc_hour = 15;

    cfg.leverage_and_shorting.max_leverage_bps = 15_000;
    assert!(cfg.validate().is_err());
}

#[test]
fn portfolio_rejects_total_capital_above_one_and_duplicate_sleeve_ids() -> TestResult {
    let owner_id = OwnerId::parse("owner-1")?;
    let portfolio_id = PortfolioId::parse("pf-1")?;
    let make_sleeve = |id: &str, w: &str| -> Result<StrategySleeve, Box<dyn std::error::Error>> {
        Ok(StrategySleeve::new(
            SleeveId::parse(id)?,
            portfolio_id.clone(),
            false,
            CapitalBudget::new(
                Weight::parse(w, 4)?,
                Weight::parse("1.0000", 4)?,
                Weight::parse("0.0000", 4)?,
            )?,
            RiskBudget::passive_default(),
            SleeveConfig::passive_default(),
            BTreeSet::from([AccountId::parse("acct-1")?]),
            vec![],
        )?)
    };

    let s1 = make_sleeve("slv-a", "0.6000")?;
    let s2 = make_sleeve("slv-b", "0.5000")?;
    let err = Portfolio::new(
        portfolio_id.clone(),
        owner_id.clone(),
        CurrencyCode::parse("USD")?,
        vec![s1, s2],
        false,
        false,
    )
    .err()
    .ok_or("expected total capital exceeded")?;
    assert!(matches!(
        err,
        SleeveError::TotalCapitalWeightExceeded { .. }
    ));

    let d1 = make_sleeve("slv-dup", "0.4000")?;
    let d2 = make_sleeve("slv-dup", "0.4000")?;
    let err = Portfolio::new(
        portfolio_id,
        owner_id,
        CurrencyCode::parse("USD")?,
        vec![d1, d2],
        false,
        false,
    )
    .err()
    .ok_or("expected duplicate sleeve error")?;
    assert!(matches!(err, SleeveError::DuplicateSleeve { .. }));
    Ok(())
}

#[test]
fn capability_validation_fails_closed_across_dimensions_and_execution_modes() -> TestResult {
    let required = sample_caps();
    let granted = sample_granted();

    assert!(validate_capabilities(&required, &granted, ExecutionMode::Backtest).is_ok());

    let err = validate_capabilities(&required, &granted, ExecutionMode::AutomatedLive)
        .err()
        .ok_or("expected disallowed execution mode")?;
    assert!(matches!(
        err,
        CapabilityError::DisallowedExecutionMode { .. }
    ));

    let mut opt_req = required.clone();
    opt_req.required_instruments.insert(InstrumentClass::Option);
    let err = validate_capabilities(&opt_req, &granted, ExecutionMode::Backtest)
        .err()
        .ok_or("expected missing instrument")?;
    assert!(matches!(err, CapabilityError::MissingInstrument { .. }));

    let mut risk_req = required;
    risk_req.required_risk_models.insert(RiskModelKind::TailVar);
    let err = validate_capabilities(&risk_req, &granted, ExecutionMode::Backtest)
        .err()
        .ok_or("expected missing risk model")?;
    assert!(matches!(err, CapabilityError::MissingRiskModel { .. }));
    Ok(())
}

#[test]
fn rule_pack_parses_toml_and_json_and_fails_closed_on_unknown_fields_and_overlap() -> TestResult {
    let toml_pack = r#"
schema_version = "1.0.0"
pack_id = "rp-stress-synth-2026"
kind = "stress_scenario"
effective_from = "2026-01-01T00:00:00Z"
effective_until = "2027-01-01T00:00:00Z"
provenance_source = "synthetic-unit-test"
provenance_citation = "internal-fixture"
is_synthetic_template = true

[payload]
kind = "stress_scenario"
scenario_name = "equity_drawdown_20pct"
equity_shock_bps = -2000
bond_shock_bps = 300
cash_shock_bps = 0
"#;

    let p1 = parse_rule_pack(toml_pack, RulePackFormat::Toml)?;
    assert_eq!(p1.envelope.pack_id.as_str(), "rp-stress-synth-2026");
    assert_eq!(p1.envelope.kind, RulePackKind::StressScenario);
    assert_eq!(p1.content_hash.as_str().len(), 64);

    let json_with_hash = serde_json::json!({
        "schema_version": "1.0.0",
        "pack_id": "rp-stress-synth-2026",
        "kind": "stress_scenario",
        "effective_from": "2027-01-01T00:00:00Z",
        "effective_until": "2028-01-01T00:00:00Z",
        "provenance_source": "synthetic-unit-test",
        "provenance_citation": null,
        "is_synthetic_template": true,
        "payload": {
            "kind": "stress_scenario",
            "scenario_name": "equity_drawdown_20pct",
            "equity_shock_bps": -2000,
            "bond_shock_bps": 300,
            "cash_shock_bps": 0
        }
    });
    let p2 = parse_rule_pack(&json_with_hash.to_string(), RulePackFormat::Json)?;
    assert!(validate_non_overlapping_packs(&[p1.clone(), p2]).is_ok());

    let overlapping_json = serde_json::json!({
        "schema_version": "1.0.0",
        "pack_id": "rp-stress-synth-2026",
        "kind": "stress_scenario",
        "effective_from": "2026-06-01T00:00:00Z",
        "effective_until": "2027-06-01T00:00:00Z",
        "provenance_source": "synthetic-unit-test",
        "is_synthetic_template": true,
        "payload": {
            "kind": "stress_scenario",
            "scenario_name": "overlap",
            "equity_shock_bps": -1000,
            "bond_shock_bps": 100,
            "cash_shock_bps": 0
        }
    });
    let p_overlap = parse_rule_pack(&overlapping_json.to_string(), RulePackFormat::Json)?;
    let err = validate_non_overlapping_packs(&[p1, p_overlap])
        .err()
        .ok_or("expected overlap error")?;
    assert!(matches!(
        err,
        RulePackError::OverlappingEffectiveRange { .. }
    ));

    let bad_toml = format!("{toml_pack}\nunknown_script = \"eval(1)\"\n");
    assert!(parse_rule_pack(&bad_toml, RulePackFormat::Toml).is_err());
    Ok(())
}

#[test]
fn strategy_dsl_compiles_data_only_toml_to_typed_ir_and_checks_capabilities() -> TestResult {
    let dsl_toml = r#"
schema_version = "1.0.0"
strategy_id = "strat-three-fund-synth"
version = "0.1.0"

[universe]
kind = "static_list"
symbols = ["SYNTH_EQ_A", "SYNTH_EQ_B", "SYNTH_BOND_A"]
allowed_instrument_classes = ["etf", "cash_equivalent"]

[capabilities]
required_instruments = ["etf", "cash_equivalent"]
required_market_data = ["end_of_day_prices"]
required_execution_features = ["market_orders"]
required_risk_models = ["basic_exposure"]
allowed_execution_modes = ["disabled", "backtest", "replay", "local_simulation"]

[[signals]]
kind = "constant_weight"
symbol = "SYNTH_EQ_A"
weight = "0.5000"
scale = 4

[[signals]]
kind = "constant_weight"
symbol = "SYNTH_EQ_B"
weight = "0.2000"
scale = 4

[[signals]]
kind = "constant_weight"
symbol = "SYNTH_BOND_A"
weight = "0.3000"
scale = 4

[construction]
kind = "fixed_weights"
min_cash_buffer_bps = 0

[rebalance_trigger]
kind = "drift_band"
threshold_bps = 500

[preferences]
tax_awareness_mode = "tax_aware"
max_turnover_annual_bps = 2500
"#;

    let ir = compile_strategy_dsl(
        dsl_toml,
        DslFormat::Toml,
        Some(&sample_granted()),
        Some(ExecutionMode::Backtest),
    )?;
    assert_eq!(ir.strategy_id.as_str(), "strat-three-fund-synth");
    assert_eq!(ir.signals.len(), 3);
    assert_eq!(ir.content_hash.as_str().len(), 64);

    let err = compile_strategy_dsl(
        dsl_toml,
        DslFormat::Toml,
        Some(&sample_granted()),
        Some(ExecutionMode::AutomatedLive),
    )
    .err()
    .ok_or("expected capability error")?;
    assert!(matches!(err, StrategyDslError::Capability(_)));

    let bad_dsl = format!("{dsl_toml}\nscript = \"os.system('echo hi')\"\n");
    assert!(compile_strategy_dsl(&bad_dsl, DslFormat::Toml, None, None).is_err());
    Ok(())
}

#[test]
fn decision_envelope_do_nothing_and_rebalance_are_reproducible_and_hash_verified() -> TestResult {
    let clocks = sample_clocks()?;
    let dsl_hash = sample_hash("dsl-v1");
    let snap_hash = sample_hash("snapshot-v1");
    let mut rp_hashes = BTreeMap::new();
    rp_hashes.insert(RulePackId::parse("rp-1")?, sample_hash("rp-1-v1"));

    let d1 = ProposedDecisionEnvelope::do_nothing(
        DecisionId::parse("dec-001")?,
        ExecutionMode::LocalSimulation,
        OwnerId::parse("owner-1")?,
        PortfolioId::parse("pf-1")?,
        SleeveId::parse("slv-default")?,
        StrategyInstanceId::parse("inst-1")?,
        StrategyId::parse("strat-1")?,
        "0.1.0",
        SnapshotId::parse("snap-1")?,
        snap_hash.clone(),
        dsl_hash.clone(),
        rp_hashes.clone(),
        clocks,
        DoNothingReason::WithinDriftBand,
        "all holdings within 500 bps drift band",
    )?;

    let d2 = ProposedDecisionEnvelope::do_nothing(
        DecisionId::parse("dec-001")?,
        ExecutionMode::LocalSimulation,
        OwnerId::parse("owner-1")?,
        PortfolioId::parse("pf-1")?,
        SleeveId::parse("slv-default")?,
        StrategyInstanceId::parse("inst-1")?,
        StrategyId::parse("strat-1")?,
        "0.1.0",
        SnapshotId::parse("snap-1")?,
        snap_hash,
        dsl_hash,
        rp_hashes,
        clocks,
        DoNothingReason::WithinDriftBand,
        "all holdings within 500 bps drift band",
    )?;

    assert_eq!(d1.canonical_json()?, d2.canonical_json()?);
    assert_eq!(d1.content_hash(), d2.content_hash());
    assert!(d1.verify_hash().is_ok());

    let roundtrip: ProposedDecisionEnvelope = serde_json::from_str(&d1.canonical_json()?)?;
    assert!(roundtrip.verify_hash().is_ok());
    assert_eq!(roundtrip.content_hash(), d1.content_hash());

    let mut tampered = serde_json::to_value(&d1)?;
    tampered["decision"]["explanation"] = serde_json::json!("tampered");
    let parsed_tampered: ProposedDecisionEnvelope = serde_json::from_value(tampered)?;
    assert!(parsed_tampered.verify_hash().is_err());

    let rebal = ProposedDecisionEnvelope::new(
        DecisionId::parse("dec-002")?,
        ExecutionMode::LocalSimulation,
        OwnerId::parse("owner-1")?,
        PortfolioId::parse("pf-1")?,
        SleeveId::parse("slv-default")?,
        StrategyInstanceId::parse("inst-1")?,
        StrategyId::parse("strat-1")?,
        "0.1.0",
        SnapshotId::parse("snap-1")?,
        sample_hash("snapshot-v1"),
        sample_hash("dsl-v1"),
        BTreeMap::new(),
        clocks,
        DecisionKind::ProposedRebalance {
            targets: vec![TargetAllocation {
                symbol: "SYNTH_EQ_A".to_string(),
                target_weight: Weight::parse("0.6000", 4)?,
            }],
            max_turnover_bps: 1000,
        },
    )?;
    assert!(rebal.verify_hash().is_ok());

    let _inst = StrategyInstance::new(
        StrategyInstanceId::parse("inst-1")?,
        SleeveId::parse("slv-default")?,
        StrategyId::parse("strat-1")?,
        "0.1.0",
        sample_hash("dsl-v1"),
        BTreeMap::new(),
        sample_caps(),
        ExecutionMode::Backtest,
    )?;
    Ok(())
}

#[test]
fn regression_review_findings_fail_closed() -> TestResult {
    // 1. RulePack hash covers full envelope metadata, not just payload
    let rp_2026 = serde_json::json!({
        "schema_version": "1.0.0",
        "pack_id": "rp-meta",
        "kind": "stress_scenario",
        "effective_from": "2026-01-01T00:00:00Z",
        "effective_until": "2027-01-01T00:00:00Z",
        "provenance_source": "src-a",
        "is_synthetic_template": true,
        "payload": {
            "kind": "stress_scenario",
            "scenario_name": "shock",
            "equity_shock_bps": -1000,
            "bond_shock_bps": 100,
            "cash_shock_bps": 0
        }
    });
    let mut rp_2027 = rp_2026.clone();
    rp_2027["effective_from"] = serde_json::json!("2027-01-01T00:00:00Z");
    rp_2027["effective_until"] = serde_json::json!("2028-01-01T00:00:00Z");
    let p1 = parse_rule_pack(&rp_2026.to_string(), RulePackFormat::Json)?;
    let p2 = parse_rule_pack(&rp_2027.to_string(), RulePackFormat::Json)?;
    assert_ne!(p1.content_hash, p2.content_hash);

    // 2. Coupled (granted_caps, execution_mode) must fail closed when only one is supplied
    let dsl_json = serde_json::json!({
        "schema_version": "1.0.0",
        "strategy_id": "strat-coupled",
        "version": "0.1.0",
        "universe": {
            "kind": "static_list",
            "symbols": ["SYNTH_A"],
            "allowed_instrument_classes": ["etf"]
        },
        "capabilities": {
            "required_instruments": ["etf"],
            "required_market_data": ["end_of_day_prices"],
            "required_execution_features": ["market_orders"],
            "required_risk_models": ["basic_exposure"],
            "allowed_execution_modes": ["backtest"]
        },
        "signals": [{ "kind": "equal_weight" }],
        "construction": { "kind": "equal_weight", "min_cash_buffer_bps": 0 },
        "rebalance_trigger": { "kind": "manual_only" },
        "preferences": { "tax_awareness_mode": "tax_aware", "max_turnover_annual_bps": 1000 }
    });
    assert!(
        compile_strategy_dsl(
            &dsl_json.to_string(),
            DslFormat::Json,
            None,
            Some(ExecutionMode::AutomatedLive)
        )
        .is_err()
    );
    assert!(
        compile_strategy_dsl(
            &dsl_json.to_string(),
            DslFormat::Json,
            Some(&sample_granted()),
            None
        )
        .is_err()
    );

    // Duplicate universe symbol fails closed
    let mut dup_sym = dsl_json.clone();
    dup_sym["universe"]["symbols"] = serde_json::json!(["SYNTH_A", "SYNTH_A"]);
    assert!(compile_strategy_dsl(&dup_sym.to_string(), DslFormat::Json, None, None).is_err());

    // Construction min_cash_buffer_bps > 10000 fails closed
    let mut bad_cash = dsl_json;
    bad_cash["construction"]["min_cash_buffer_bps"] = serde_json::json!(10_001);
    assert!(compile_strategy_dsl(&bad_cash.to_string(), DslFormat::Json, None, None).is_err());

    // 3. Portfolio::validate catches duplicate instances after deserialization
    let pf = Portfolio::single_passive_default(
        PortfolioId::parse("pf-val")?,
        OwnerId::parse("owner-val")?,
        CurrencyCode::parse("USD")?,
        SleeveId::parse("slv-val")?,
        StrategyInstanceId::parse("inst-val")?,
        StrategyId::parse("strat-val")?,
        sample_hash("dsl"),
    )?;
    let mut pf_json = serde_json::to_value(&pf)?;
    let inst_clone = pf_json["sleeves"][0]["instances"][0].clone();
    if let Some(arr) = pf_json["sleeves"][0]["instances"].as_array_mut() {
        arr.push(inst_clone);
    }
    let bad_pf: Portfolio = serde_json::from_value(pf_json)?;
    assert!(bad_pf.validate().is_err());

    // 4. ProposedRebalance rejects duplicate target symbols
    let dup_target = ProposedDecisionEnvelope::new(
        DecisionId::parse("dec-dup")?,
        ExecutionMode::LocalSimulation,
        OwnerId::parse("owner-1")?,
        PortfolioId::parse("pf-1")?,
        SleeveId::parse("slv-default")?,
        StrategyInstanceId::parse("inst-1")?,
        StrategyId::parse("strat-1")?,
        "0.1.0",
        SnapshotId::parse("snap-1")?,
        sample_hash("snap"),
        sample_hash("dsl"),
        BTreeMap::new(),
        sample_clocks()?,
        DecisionKind::ProposedRebalance {
            targets: vec![
                TargetAllocation {
                    symbol: "SYNTH_A".to_string(),
                    target_weight: Weight::parse("0.5000", 4)?,
                },
                TargetAllocation {
                    symbol: "SYNTH_A".to_string(),
                    target_weight: Weight::parse("0.5000", 4)?,
                },
            ],
            max_turnover_bps: 1000,
        },
    );
    assert!(dup_target.is_err());

    // 5. Unsupported schema_version returns DecisionError::UnsupportedSchemaVersion
    let mut bad_schema = ProposedDecisionEnvelope::do_nothing(
        DecisionId::parse("dec-ver")?,
        ExecutionMode::LocalSimulation,
        OwnerId::parse("owner-1")?,
        PortfolioId::parse("pf-1")?,
        SleeveId::parse("slv-default")?,
        StrategyInstanceId::parse("inst-1")?,
        StrategyId::parse("strat-1")?,
        "0.1.0",
        SnapshotId::parse("snap-1")?,
        sample_hash("snap"),
        sample_hash("dsl"),
        BTreeMap::new(),
        sample_clocks()?,
        DoNothingReason::ExplicitHold,
        "hold",
    )?;
    bad_schema.schema_version = "2.0.0".to_string();
    assert!(matches!(
        bad_schema.verify_hash(),
        Err(maxfolio_domain::DecisionError::UnsupportedSchemaVersion { .. })
    ));
    Ok(())
}

proptest! {
    #[test]
    fn scaling_capital_down_never_bypasses_borrowing_guard(
        cap_bps in 1u32..=10_000u32,
        leverage_bps in 10_001u32..=50_000u32,
    ) {
        let cap_str = format!("{:.4}", f64::from(cap_bps) / 10_000.0);
        let w = Weight::parse(&cap_str, 4).map_err(|e| TestCaseError::fail(e.to_string()))?;
        let one = Weight::parse("1.0000", 4).map_err(|e| TestCaseError::fail(e.to_string()))?;
        let zero = Weight::parse("0.0000", 4).map_err(|e| TestCaseError::fail(e.to_string()))?;
        let _cap = CapitalBudget::new(w, one, zero)
            .map_err(|e| TestCaseError::fail(e.to_string()))?;
        let rb = RiskBudget::new(1000, 2000, 500, leverage_bps, 10_000, false);
        prop_assert!(rb.is_err());
    }

    #[test]
    fn identical_do_nothing_inputs_yield_byte_identical_envelopes(
        reason_idx in 0usize..8usize,
        expl in "[a-zA-Z0-9][a-zA-Z0-9 _-]{0,39}",
    ) {
        let reasons = [
            DoNothingReason::WithinDriftBand,
            DoNothingReason::InsufficientCash,
            DoNothingReason::EmergencyShutdown,
            DoNothingReason::CapabilityBlocked,
            DoNothingReason::ScheduleInactive,
            DoNothingReason::ApprovalRequired,
            DoNothingReason::NoActionableSignal,
            DoNothingReason::ExplicitHold,
        ];
        let reason = reasons[reason_idx];
        let clocks = sample_clocks().map_err(|e| TestCaseError::fail(e.to_string()))?;
        let build = || -> Result<ProposedDecisionEnvelope, String> {
            ProposedDecisionEnvelope::do_nothing(
                DecisionId::parse("dec-prop").map_err(|e| e.to_string())?,
                ExecutionMode::Replay,
                OwnerId::parse("owner-p").map_err(|e| e.to_string())?,
                PortfolioId::parse("pf-p").map_err(|e| e.to_string())?,
                SleeveId::parse("slv-p").map_err(|e| e.to_string())?,
                StrategyInstanceId::parse("inst-p").map_err(|e| e.to_string())?,
                StrategyId::parse("strat-p").map_err(|e| e.to_string())?,
                "0.1.0",
                SnapshotId::parse("snap-p").map_err(|e| e.to_string())?,
                sample_hash("snap"),
                sample_hash("dsl"),
                BTreeMap::new(),
                clocks,
                reason,
                &expl,
            ).map_err(|e| e.to_string())
        };
        let a = build().map_err(TestCaseError::fail)?;
        let b = build().map_err(TestCaseError::fail)?;
        let ja = a.canonical_json().map_err(|e| TestCaseError::fail(e.to_string()))?;
        let jb = b.canonical_json().map_err(|e| TestCaseError::fail(e.to_string()))?;
        prop_assert_eq!(ja, jb);
        prop_assert_eq!(a.content_hash(), b.content_hash());
    }
}
