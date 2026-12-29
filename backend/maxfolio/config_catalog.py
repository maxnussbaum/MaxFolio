"""Declarative, versioned, data-only configuration schema and template catalog (M05b).

Synthetic data only. No personal identifiers, credentials, embedded scripts, or I/O.
"""

from __future__ import annotations

import hashlib
import json
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

ConfigFieldType = Literal[
    "number",
    "integer",
    "percent_bps",
    "boolean",
    "select",
    "text",
    "symbol_list",
]

ConfigScalarValue = str | int | float | bool | list[str]


class _StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class GlossaryEntry(_StrictModel):
    id: str = Field(min_length=1)
    term: str = Field(min_length=1)
    plain_definition: str = Field(min_length=1)
    technical_note: str | None = None


class FormulaVariable(_StrictModel):
    symbol: str = Field(min_length=1)
    meaning: str = Field(min_length=1)


class FormulaSpec(_StrictModel):
    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    expression: str = Field(min_length=1)
    variables: list[FormulaVariable] = Field(default_factory=list)
    plain_summary: str = Field(min_length=1)
    uncertainty_note: str = Field(min_length=1)


class RiskExampleSpec(_StrictModel):
    id: str = Field(min_length=1)
    label: str = Field(min_length=1)
    description: str = Field(min_length=1)
    formula_id: str = Field(min_length=1)
    default_shock_pct: float = Field(ge=-60.0, le=0.0)
    reference_portfolio_value: float = Field(gt=0.0)
    baseline_output_label: str = Field(min_length=1)
    disclaimer: str = Field(min_length=1)


class ConfigFieldOption(_StrictModel):
    value: str = Field(min_length=1)
    label: str = Field(min_length=1)
    description: str | None = None


class ConfigFieldSchema(_StrictModel):
    key: str = Field(min_length=1)
    label: str = Field(min_length=1)
    field_type: ConfigFieldType
    required: bool = True
    default_value: ConfigScalarValue
    default_rationale: str = Field(min_length=1)
    uncertainty_note: str | None = None
    min_value: float | None = None
    max_value: float | None = None
    step: float | None = None
    min_length: int | None = None
    max_length: int | None = None
    pattern: str | None = None
    options: list[ConfigFieldOption] = Field(default_factory=list)
    plain_help: str = Field(min_length=1)
    technical_note: str | None = None
    glossary_ids: list[str] = Field(default_factory=list)
    formula_id: str | None = None
    section_id: str = Field(min_length=1)


class ConfigSectionSchema(_StrictModel):
    id: str = Field(min_length=1)
    title: str = Field(min_length=1)
    plain_summary: str = Field(min_length=1)
    order: int = Field(ge=0)


class ConfigSchemaDescriptor(_StrictModel):
    schema_id: str = Field(min_length=1)
    version: str = Field(min_length=1)
    title: str = Field(min_length=1)
    description: str = Field(min_length=1)
    effective_date: str = Field(min_length=1)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    sections: list[ConfigSectionSchema]
    fields: list[ConfigFieldSchema]
    formulas: list[FormulaSpec] = Field(default_factory=list)
    glossary: list[GlossaryEntry] = Field(default_factory=list)
    risk_examples: list[RiskExampleSpec] = Field(default_factory=list)


class ConfigTemplateDescriptor(_StrictModel):
    template_id: str = Field(min_length=1)
    schema_id: str = Field(min_length=1)
    schema_version: str = Field(min_length=1)
    version: str = Field(min_length=1)
    title: str = Field(min_length=1)
    summary: str = Field(min_length=1)
    effective_date: str = Field(min_length=1)
    content_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    values: dict[str, ConfigScalarValue]
    changelog_note: str = Field(min_length=1)


class ConfigSchemaListResponse(_StrictModel):
    schemas: list[ConfigSchemaDescriptor]


class ConfigTemplateListResponse(_StrictModel):
    templates: list[ConfigTemplateDescriptor]


def _compute_content_hash(payload: dict[str, object]) -> str:
    canonical: dict[str, object] = {
        k: v for k, v in payload.items() if k != "content_hash"
    }
    encoded = json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode(
        "utf-8"
    )
    return hashlib.sha256(encoded).hexdigest()


def _build_schema(payload: dict[str, object]) -> ConfigSchemaDescriptor:
    draft = {**payload, "content_hash": "0" * 64}
    validated = ConfigSchemaDescriptor.model_validate(draft)
    content_hash = _compute_content_hash(validated.model_dump(mode="json"))
    return validated.model_copy(update={"content_hash": content_hash})


def _build_template(payload: dict[str, object]) -> ConfigTemplateDescriptor:
    draft = {**payload, "content_hash": "0" * 64}
    validated = ConfigTemplateDescriptor.model_validate(draft)
    content_hash = _compute_content_hash(validated.model_dump(mode="json"))
    return validated.model_copy(update={"content_hash": content_hash})


_STRATEGY_ALLOCATION_SCHEMA = _build_schema(
    {
        "schema_id": "strategy_allocation",
        "version": "1.0.0",
        "title": "Synthetic Three-Sleeve Allocation Strategy",
        "description": (
            "Declarative configuration schema for a passive three-sleeve paper strategy. "
            "Controls target mix, drift bands, cash buffer, and rebalance policy."
        ),
        "effective_date": "2026-01-01",
        "sections": [
            {
                "id": "targets",
                "title": "Target Allocation",
                "plain_summary": "Choose the percentage target for each synthetic asset sleeve.",
                "order": 0,
            },
            {
                "id": "rebalance",
                "title": "Rebalance Rules",
                "plain_summary": "Decide how far weights may drift before flagging a rebalance.",
                "order": 1,
            },
            {
                "id": "safety",
                "title": "Cash Buffer & Tax Mode",
                "plain_summary": "Keep a small cash cushion and choose tax-awareness posture.",
                "order": 2,
            },
        ],
        "glossary": [
            {
                "id": "basis_points",
                "term": "Basis Points (bps)",
                "plain_definition": "One hundredth of one percent (100 bps = 1.00%).",
                "technical_note": "Stored as integer basis points to avoid floating-point rounding drift.",
            },
            {
                "id": "drift_band",
                "term": "Drift Band",
                "plain_definition": "How far a sleeve can move from its target before triggering a review.",
                "technical_note": "Evaluated as max_i |w_current,i - w_target,i| in basis points.",
            },
            {
                "id": "cash_buffer",
                "term": "Minimum Cash Buffer",
                "plain_definition": "Cash held aside to cover fees, rounding, or small outflows.",
                "technical_note": "Applied as a floor constraint prior to order sizing in the pipeline.",
            },
            {
                "id": "tax_awareness",
                "term": "Tax Awareness Mode",
                "plain_definition": "Controls whether rebalancing avoids short-term gains when possible.",
                "technical_note": "Does not fabricate lots or tax events; only guides candidate selection.",
            },
        ],
        "formulas": [
            {
                "id": "drift_abs",
                "label": "Absolute Allocation Drift",
                "expression": "drift_bps = max_i |w_current_i - w_target_i| * 10000",
                "variables": [
                    {
                        "symbol": "w_current_i",
                        "meaning": "Current portfolio weight of sleeve i",
                    },
                    {
                        "symbol": "w_target_i",
                        "meaning": "Configured target weight of sleeve i",
                    },
                    {
                        "symbol": "drift_bps",
                        "meaning": "Largest single-sleeve deviation in bps",
                    },
                ],
                "plain_summary": (
                    "Compares every sleeve's current share of the portfolio against its target "
                    "and reports the biggest gap."
                ),
                "uncertainty_note": (
                    "Intraday prices move continuously; drift computed from stale snapshots may "
                    "under- or over-state the live gap."
                ),
            },
            {
                "id": "drawdown_impact",
                "label": "Illustrative Equity Shock Impact",
                "expression": "impact_usd = V * (w_eq_us + w_eq_intl) / 100 * shock_pct / 100",
                "variables": [
                    {"symbol": "V", "meaning": "Synthetic reference portfolio value"},
                    {
                        "symbol": "w_eq_us",
                        "meaning": "Target weight for domestic equity sleeve (%)",
                    },
                    {
                        "symbol": "w_eq_intl",
                        "meaning": "Target weight for international equity sleeve (%)",
                    },
                    {
                        "symbol": "shock_pct",
                        "meaning": "Hypothetical percentage drawdown on equities",
                    },
                ],
                "plain_summary": (
                    "Estimates the first-order dollar move if equity sleeves fall by the selected "
                    "shock percentage while bond sleeves stay flat."
                ),
                "uncertainty_note": (
                    "Bonds can fall or rise during equity drawdowns; correlations shift across regimes. "
                    "This is an illustrative synthetic example, not a forecast."
                ),
            },
        ],
        "fields": [
            {
                "key": "strategy_label",
                "label": "Strategy Label",
                "field_type": "text",
                "required": True,
                "default_value": "Three-Sleeve Synthetic Baseline",
                "default_rationale": "Neutral placeholder label safe for synthetic paper testing.",
                "min_length": 3,
                "max_length": 60,
                "plain_help": "Human-readable name displayed in previews and revision diffs.",
                "section_id": "targets",
            },
            {
                "key": "us_equity_pct",
                "label": "Synthetic Core Equity (%)",
                "field_type": "number",
                "required": True,
                "default_value": 54.0,
                "default_rationale": "Common starting split representing 60% of a 90% equity sleeve.",
                "uncertainty_note": "Higher equity weight increases expected volatility and drawdown depth.",
                "min_value": 0.0,
                "max_value": 100.0,
                "step": 1.0,
                "plain_help": "Target share allocated to synthetic domestic equity (EQ_CORE).",
                "formula_id": "drawdown_impact",
                "section_id": "targets",
            },
            {
                "key": "intl_equity_pct",
                "label": "Synthetic International Equity (%)",
                "field_type": "number",
                "required": True,
                "default_value": 36.0,
                "default_rationale": "Common starting split representing 40% of a 90% equity sleeve.",
                "uncertainty_note": "Introduces currency translation variance alongside equity risk.",
                "min_value": 0.0,
                "max_value": 100.0,
                "step": 1.0,
                "plain_help": "Target share allocated to synthetic international equity (EQ_INTL).",
                "formula_id": "drawdown_impact",
                "section_id": "targets",
            },
            {
                "key": "bond_pct",
                "label": "Synthetic Core Bonds (%)",
                "field_type": "number",
                "required": True,
                "default_value": 10.0,
                "default_rationale": "Modest stabilizing sleeve for illustrative diversification.",
                "uncertainty_note": "Bond prices remain sensitive to interest-rate and inflation shocks.",
                "min_value": 0.0,
                "max_value": 100.0,
                "step": 1.0,
                "plain_help": "Target share allocated to synthetic investment-grade bonds (BOND_CORE).",
                "section_id": "targets",
            },
            {
                "key": "drift_band_bps",
                "label": "Drift Band (bps)",
                "field_type": "percent_bps",
                "required": True,
                "default_value": 500,
                "default_rationale": "5.00% band balances tracking accuracy against turnover.",
                "uncertainty_note": "Narrower bands trade more frequently; wider bands tolerate more drift.",
                "min_value": 50,
                "max_value": 2000,
                "step": 25,
                "plain_help": "Maximum sleeve deviation before proposing a rebalance review.",
                "technical_note": "Integer basis points (500 bps = 5.00%).",
                "glossary_ids": ["basis_points", "drift_band"],
                "formula_id": "drift_abs",
                "section_id": "rebalance",
            },
            {
                "key": "auto_rebalance_enabled",
                "label": "Flag drift reviews automatically",
                "field_type": "boolean",
                "required": True,
                "default_value": True,
                "default_rationale": "Surfaces drift proposals for operator review without submitting orders.",
                "plain_help": "When enabled, drift breaches create reviewable proposals only (execution remains disabled).",
                "glossary_ids": ["drift_band"],
                "section_id": "rebalance",
            },
            {
                "key": "min_cash_buffer_bps",
                "label": "Minimum Cash Buffer (bps)",
                "field_type": "percent_bps",
                "required": True,
                "default_value": 100,
                "default_rationale": "1.00% buffer reduces accidental rounding shortfalls in paper sizing.",
                "uncertainty_note": "Held cash creates modest performance drag during rising equity markets.",
                "min_value": 0,
                "max_value": 1500,
                "step": 25,
                "plain_help": "Percentage of portfolio value reserved as uninvested cash.",
                "glossary_ids": ["basis_points", "cash_buffer"],
                "section_id": "safety",
            },
            {
                "key": "tax_awareness_mode",
                "label": "Tax Awareness Mode",
                "field_type": "select",
                "required": True,
                "default_value": "tax_aware_soft",
                "default_rationale": "Balances tax lot awareness with keeping weights near target.",
                "uncertainty_note": "Actual tax impact depends on jurisdiction rules and verified lot history.",
                "options": [
                    {
                        "value": "ignore_taxes",
                        "label": "Ignore taxes (tax-advantaged)",
                        "description": "Use pure drift rules with no lot preference.",
                    },
                    {
                        "value": "tax_aware_soft",
                        "label": "Soft tax awareness",
                        "description": "Prefer tax-efficient lots when drift is within tolerance.",
                    },
                    {
                        "value": "tax_loss_priority",
                        "label": "Tax-loss priority",
                        "description": "Highlight unrealized losses first during rebalance review.",
                    },
                ],
                "plain_help": "Choose how strongly candidate proposals consider tax lot impacts.",
                "glossary_ids": ["tax_awareness"],
                "section_id": "safety",
            },
            {
                "key": "watchlist_symbols",
                "label": "Synthetic Symbols",
                "field_type": "symbol_list",
                "required": False,
                "default_value": ["EQ_CORE", "EQ_INTL", "BOND_CORE"],
                "default_rationale": "Generic synthetic identifiers used only for demonstration.",
                "plain_help": "Comma-separated uppercase synthetic ticker placeholders.",
                "section_id": "targets",
            },
        ],
        "risk_examples": [
            {
                "id": "equity_drawdown",
                "label": "Synthetic Equity Drawdown Sensitivity",
                "description": (
                    "Adjust the hypothetical equity market shock to see the first-order impact on "
                    "a synthetic reference portfolio using your current target weights."
                ),
                "formula_id": "drawdown_impact",
                "default_shock_pct": -20.0,
                "reference_portfolio_value": 100000.0,
                "baseline_output_label": "Illustrative equity shock impact",
                "disclaimer": (
                    "Synthetic educational example only. Assumes bonds are unchanged and ignores "
                    "fees, taxes, and correlation shifts."
                ),
            }
        ],
    }
)


_ACCOUNT_ONBOARDING_SCHEMA = _build_schema(
    {
        "schema_id": "account_onboarding",
        "version": "1.0.0",
        "title": "Plain-Language Account Profile (Synthetic)",
        "description": (
            "Resumable multi-step onboarding configuration schema demonstrating section "
            "revisiting and safe read-only defaults."
        ),
        "effective_date": "2026-01-01",
        "sections": [
            {
                "id": "identity",
                "title": "1. Profile Basics",
                "plain_summary": "Give this synthetic workspace account a recognizable nickname.",
                "order": 0,
            },
            {
                "id": "mode",
                "title": "2. Access Mode",
                "plain_summary": "Confirm whether the account is read-only or paper-simulation only.",
                "order": 1,
            },
            {
                "id": "preferences",
                "title": "3. Currency & Cadence",
                "plain_summary": "Select display currency and how often you plan to review statements.",
                "order": 2,
            },
        ],
        "glossary": [
            {
                "id": "read_only_authority",
                "term": "Read-Only Account",
                "plain_definition": "Tracked for visibility only; Maxfolio can never submit orders for it.",
                "technical_note": "Read-only holdings never confer execution authority (invariant).",
            },
            {
                "id": "base_currency",
                "term": "Base Currency",
                "plain_definition": "The currency used to summarize totals across sleeves.",
                "technical_note": "FX conversion requires explicit dated quotes in ledger reporting.",
            },
        ],
        "formulas": [],
        "fields": [
            {
                "key": "account_label",
                "label": "Account Nickname",
                "field_type": "text",
                "required": True,
                "default_value": "Synthetic Retirement Paper",
                "default_rationale": "Avoids personal institution names in local synthetic configs.",
                "min_length": 2,
                "max_length": 50,
                "plain_help": "Shown in overview tables and account summaries.",
                "section_id": "identity",
            },
            {
                "key": "account_mode",
                "label": "Authority Mode",
                "field_type": "select",
                "required": True,
                "default_value": "read_only",
                "default_rationale": "Least-privilege default: observation only with zero trading authority.",
                "options": [
                    {
                        "value": "read_only",
                        "label": "Read-only (no orders)",
                        "description": "Import and aggregate holdings without generating orders.",
                    },
                    {
                        "value": "paper_simulation",
                        "label": "Paper simulation",
                        "description": "Isolated simulated ledger using synthetic fills only.",
                    },
                ],
                "plain_help": "Execution remains disabled in all 0.1.0 modes.",
                "glossary_ids": ["read_only_authority"],
                "section_id": "mode",
            },
            {
                "key": "read_only_acknowledged",
                "label": "I understand this account is synthetic and read-only",
                "field_type": "boolean",
                "required": True,
                "default_value": True,
                "default_rationale": "Explicit acknowledgement keeps execution expectations clear.",
                "plain_help": "Confirms no live brokerage credentials or transfers are configured.",
                "glossary_ids": ["read_only_authority"],
                "section_id": "mode",
            },
            {
                "key": "base_currency",
                "label": "Base Currency",
                "field_type": "select",
                "required": True,
                "default_value": "USD",
                "default_rationale": "Default reporting currency for US English synthetic fixtures.",
                "options": [
                    {"value": "USD", "label": "USD — US Dollar"},
                    {"value": "EUR", "label": "EUR — Euro"},
                    {"value": "GBP", "label": "GBP — British Pound"},
                ],
                "plain_help": "Controls currency symbol formatting across summary views.",
                "glossary_ids": ["base_currency"],
                "section_id": "preferences",
            },
            {
                "key": "review_cadence_days",
                "label": "Review Cadence (days)",
                "field_type": "integer",
                "required": True,
                "default_value": 30,
                "default_rationale": "Monthly review avoids over-trading noise for passive allocations.",
                "min_value": 1,
                "max_value": 365,
                "step": 1,
                "plain_help": "How frequently you want to revisit this account configuration.",
                "section_id": "preferences",
            },
        ],
        "risk_examples": [],
    }
)


_SCHEMAS: tuple[ConfigSchemaDescriptor, ...] = (
    _STRATEGY_ALLOCATION_SCHEMA,
    _ACCOUNT_ONBOARDING_SCHEMA,
)

_SCHEMA_INDEX: dict[str, ConfigSchemaDescriptor] = {
    schema.schema_id: schema for schema in _SCHEMAS
}

_TEMPLATES: tuple[ConfigTemplateDescriptor, ...] = (
    _build_template(
        {
            "template_id": "three_sleeve_growth",
            "schema_id": "strategy_allocation",
            "schema_version": "1.0.0",
            "version": "1.0.0",
            "title": "Three-Sleeve Growth (90/10)",
            "summary": "Synthetic equity-tilted passive mix with 5.00% drift band.",
            "effective_date": "2026-01-01",
            "values": {
                "strategy_label": "Three-Sleeve Growth (Synthetic)",
                "us_equity_pct": 54.0,
                "intl_equity_pct": 36.0,
                "bond_pct": 10.0,
                "drift_band_bps": 500,
                "auto_rebalance_enabled": True,
                "min_cash_buffer_bps": 100,
                "tax_awareness_mode": "tax_aware_soft",
                "watchlist_symbols": ["EQ_CORE", "EQ_INTL", "BOND_CORE"],
            },
            "changelog_note": "Initial synthetic v1.0.0 baseline template.",
        }
    ),
    _build_template(
        {
            "template_id": "three_sleeve_balanced",
            "schema_id": "strategy_allocation",
            "schema_version": "1.0.0",
            "version": "1.0.0",
            "title": "Three-Sleeve Balanced (60/40)",
            "summary": "Synthetic balanced mix with tighter 3.00% drift band and 2.00% cash buffer.",
            "effective_date": "2026-01-01",
            "values": {
                "strategy_label": "Three-Sleeve Balanced (Synthetic)",
                "us_equity_pct": 36.0,
                "intl_equity_pct": 24.0,
                "bond_pct": 40.0,
                "drift_band_bps": 300,
                "auto_rebalance_enabled": True,
                "min_cash_buffer_bps": 200,
                "tax_awareness_mode": "tax_loss_priority",
                "watchlist_symbols": ["EQ_CORE", "EQ_INTL", "BOND_CORE"],
            },
            "changelog_note": "Initial synthetic balanced preset for risk-example comparisons.",
        }
    ),
    _build_template(
        {
            "template_id": "readonly_manual_starter",
            "schema_id": "account_onboarding",
            "schema_version": "1.0.0",
            "version": "1.0.0",
            "title": "Read-Only Manual Account Starter",
            "summary": "Safe default for tracking holdings without execution authority.",
            "effective_date": "2026-01-01",
            "values": {
                "account_label": "Synthetic Manual Tracking",
                "account_mode": "read_only",
                "read_only_acknowledged": True,
                "base_currency": "USD",
                "review_cadence_days": 30,
            },
            "changelog_note": "Initial safe read-only onboarding preset.",
        }
    ),
)


def list_config_schemas() -> ConfigSchemaListResponse:
    return ConfigSchemaListResponse(schemas=list(_SCHEMAS))


def get_config_schema(schema_id: str) -> ConfigSchemaDescriptor | None:
    return _SCHEMA_INDEX.get(schema_id)


def list_config_templates(schema_id: str | None = None) -> ConfigTemplateListResponse:
    if schema_id is None:
        return ConfigTemplateListResponse(templates=list(_TEMPLATES))
    return ConfigTemplateListResponse(
        templates=[t for t in _TEMPLATES if t.schema_id == schema_id]
    )
