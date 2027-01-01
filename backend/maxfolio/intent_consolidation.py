"""Service layer and Pydantic v2 contracts for M09b intention consolidation."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from maxfolio.db import IntentionConsolidationRunRecord
from maxfolio.sql_transactions import ensure_outer_transaction

EnvironmentLiteral = Literal["research", "simulated", "shadow", "live"]
CandidateKindLiteral = Literal[
    "do_nothing",
    "cash_only_deposit",
    "drift_band_minimal_turnover",
    "full_rebalance",
]
PrecedenceLiteral = Literal[
    "compliance",
    "capability",
    "emergency_stop",
    "hard_risk",
    "cash_reservation",
    "protected_holding",
    "wash_sale",
    "mandatory_policy",
    "discretionary_objective",
]


class ConsolidationError(Exception):
    """Raised when intention consolidation fails validation or engine execution."""


class ConsolidationInputError(ConsolidationError):
    """Raised when the native engine rejects an otherwise valid DTO input."""


class ConsolidationConflictError(Exception):
    """Raised when a consolidation_id already exists with different input/plan hashes."""


class ConsolidationNotFoundError(Exception):
    """Raised when a persisted consolidation run cannot be found."""


class CostModelConfigDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    model_version: str = Field(default="cost_v1", min_length=1, max_length=64)
    half_spread_bps: int = Field(default=2, ge=0, le=10_000)
    impact_bps_per_pct_adv: int = Field(default=10, ge=0, le=10_000)
    fixed_fee: str = Field(default="0.50", min_length=1, max_length=64)


class MarketQuoteInputDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str = Field(min_length=1, max_length=128)
    symbol: str = Field(min_length=1, max_length=64)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    quote_price: str = Field(min_length=1, max_length=64)
    adv_quantity: str = Field(min_length=1, max_length=64)
    cost_model: CostModelConfigDTO = Field(default_factory=CostModelConfigDTO)


class AssetRiskProfileDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str = Field(min_length=1, max_length=128)
    volatility_bps: int = Field(ge=0, le=100_000)
    tail_loss_bps_at_confidence: int = Field(ge=0, le=100_000)


class CorrelationEntryDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_a: str = Field(min_length=1, max_length=128)
    instrument_b: str = Field(min_length=1, max_length=128)
    correlation_bps: int = Field(ge=-10_000, le=10_000)


class TaxLotInputDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lot_id: str = Field(min_length=1, max_length=128)
    sleeve_id: str = Field(min_length=1, max_length=128)
    instrument_id: str = Field(min_length=1, max_length=128)
    acquired_day: int = Field(ge=-100_000, le=1_000_000)
    quantity: str = Field(min_length=1, max_length=64)
    cost_basis_per_unit: str = Field(min_length=1, max_length=64)
    short_term_tax_rate_bps: int = Field(default=3000, ge=0, le=10_000)
    long_term_tax_rate_bps: int = Field(default=1500, ge=0, le=10_000)
    long_term_threshold_days: int = Field(default=365, ge=0, le=36_500)


class SleeveTargetWeightDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str = Field(min_length=1, max_length=128)
    target_weight_bps: int = Field(ge=0, le=10_000)


class LotMethodDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    method: Literal["fifo", "hifo", "specific_lot"] = "fifo"
    lot_ids: list[str] | None = None

    @model_validator(mode="after")
    def _validate_lot_ids(self) -> LotMethodDTO:
        if self.method == "specific_lot":
            if not self.lot_ids:
                raise ValueError(
                    "specific_lot method requires a non-empty lot_ids list"
                )
        elif self.lot_ids:
            raise ValueError(
                f"lot_ids must be omitted or empty when method={self.method}"
            )
        return self


class ConsolidationLimitsDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_turnover_bps: int = Field(default=20_000, ge=0, le=100_000)
    max_single_weight_bps: int = Field(default=10_000, ge=0, le=10_000)
    max_portfolio_volatility_bps: int = Field(default=2_500, ge=0, le=100_000)
    max_expected_shortfall_bps: int = Field(default=5_000, ge=0, le=100_000)
    drift_band_bps: int = Field(default=100, ge=0, le=10_000)
    cash_only: bool = False
    allow_implicit_borrowing: bool = False
    wash_sale_window_days: int = Field(default=30, ge=0, le=365)
    lot_method: LotMethodDTO = Field(default_factory=LotMethodDTO)


class SleeveIntentInputDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sleeve_id: str = Field(min_length=1, max_length=128)
    environment: EnvironmentLiteral = "simulated"
    account_id: str = Field(min_length=1, max_length=128)
    decision_id: str = Field(min_length=1, max_length=128)
    currency: str = Field(default="USD", min_length=3, max_length=3)
    unreserved_cash: str = Field(default="0", min_length=1, max_length=64)
    deposit_budget: str | None = Field(default=None, min_length=1, max_length=64)
    reserved_cash: str = Field(default="0", min_length=1, max_length=64)
    positions: dict[str, str] = Field(default_factory=dict)
    targets: list[SleeveTargetWeightDTO] = Field(default_factory=list, max_length=500)
    protected_instruments: list[str] = Field(default_factory=list, max_length=500)
    tax_lots: list[TaxLotInputDTO] = Field(default_factory=list, max_length=2_000)
    compliance_blocked: bool = False
    capability_allowed: bool = True
    emergency_stopped: bool = False
    is_withdrawal: bool = False
    recent_loss_sale_instruments: dict[str, int] = Field(default_factory=dict)
    recent_buy_instruments: dict[str, int] = Field(default_factory=dict)


class ConsolidationRequestDTO(BaseModel):
    model_config = ConfigDict(extra="forbid")

    consolidation_id: str = Field(min_length=1, max_length=128)
    evaluation_day: int = Field(ge=-100_000, le=1_000_000)
    limits: ConsolidationLimitsDTO = Field(default_factory=ConsolidationLimitsDTO)
    quotes: list[MarketQuoteInputDTO] = Field(min_length=1, max_length=500)
    risk_profiles: list[AssetRiskProfileDTO] = Field(
        default_factory=list, max_length=500
    )
    correlations: list[CorrelationEntryDTO] = Field(
        default_factory=list, max_length=5_000
    )
    sleeves: list[SleeveIntentInputDTO] = Field(default_factory=list, max_length=500)
    persist: bool = True


class PredictedCostDTO(BaseModel):
    model_version: str
    side: Literal["buy", "sell"]
    expected_notional: str
    spread_cost: str
    impact_cost: str
    fee_cost: str
    total_cost: str
    expected_fill_price: str


class SleeveContributionDTO(BaseModel):
    sleeve_id: str
    decision_id: str
    quantity: str


class NettedExternalOrderDTO(BaseModel):
    environment: EnvironmentLiteral
    account_id: str
    instrument_id: str
    symbol: str
    currency: str
    side: Literal["buy", "sell"]
    quantity: str
    reference_price: str
    estimated_cost: PredictedCostDTO
    contributing_sleeves: list[SleeveContributionDTO]


class InternalTransferLegDTO(BaseModel):
    from_sleeve_id: str
    to_sleeve_id: str
    environment: EnvironmentLiteral
    account_id: str
    instrument_id: str
    currency: str
    quantity: str
    reference_price: str
    estimated_cost_saved: str


class ConflictRecordDTO(BaseModel):
    conflict_id: str
    kind: str
    precedence: PrecedenceLiteral
    resolution: Literal["netted_internally", "merged", "rejected_fail_closed"]
    affected_sleeves: list[str]
    instrument_id: str | None = None
    explanation: str


class RejectionReasonDTO(BaseModel):
    code: str
    precedence: PrecedenceLiteral
    explanation: str


class TaxEstimateSummaryDTO(BaseModel):
    estimated_st_gain: str
    estimated_lt_gain: str
    estimated_st_loss: str
    estimated_lt_loss: str
    estimated_tax_cost: str
    lots_used: list[str]


class RiskEstimateSummaryDTO(BaseModel):
    model_name: str
    portfolio_variance_bps_sq: str
    portfolio_volatility_bps: str
    expected_shortfall_bps: str
    max_single_weight_bps: int
    breached_limits: list[str]


class CandidateEvaluationDTO(BaseModel):
    candidate_kind: CandidateKindLiteral
    solver_name: str
    is_feasible: bool
    total_turnover_notional: str
    gross_order_count: int
    net_external_order_count: int
    internal_transfer_count: int
    estimated_trading_cost: str
    estimated_tax_cost: str
    estimated_total_after_cost: str
    residual_drift_bps: int
    risk: RiskEstimateSummaryDTO
    tax: TaxEstimateSummaryDTO
    netted_orders: list[NettedExternalOrderDTO]
    internal_transfers: list[InternalTransferLegDTO]
    conflicts: list[ConflictRecordDTO]
    rejection_reasons: list[RejectionReasonDTO]


class ConsolidationResultDTO(BaseModel):
    schema_version: str
    consolidation_id: str
    input_hash: str
    plan_hash: str
    selected_candidate: CandidateKindLiteral
    selected: CandidateEvaluationDTO
    rejected_candidates: list[CandidateEvaluationDTO]
    conflicts: list[ConflictRecordDTO]
    hard_blocked_sleeves: list[str]
    warnings: list[str]


class ConsolidationRunSummaryDTO(BaseModel):
    consolidation_id: str
    environment: str
    account_id: str
    selected_candidate: str
    input_hash: str
    plan_hash: str
    created_at: datetime


def _serialize_engine_payload(request: ConsolidationRequestDTO) -> dict[str, object]:
    payload: dict[str, object] = request.model_dump(exclude={"persist"})
    limits_payload: dict[str, object] = request.limits.model_dump()
    if request.limits.lot_method.method == "specific_lot":
        limits_payload["lot_method"] = {
            "method": "specific_lot",
            "lot_ids": request.limits.lot_method.lot_ids or [],
        }
    else:
        limits_payload["lot_method"] = {"method": request.limits.lot_method.method}
    payload["limits"] = limits_payload
    return payload


def _derive_scope_metadata(request: ConsolidationRequestDTO) -> tuple[str, str]:
    if not request.sleeves:
        return ("simulated", "none")
    sorted_sleeves = sorted(request.sleeves, key=lambda s: s.sleeve_id)
    envs = {s.environment for s in sorted_sleeves}
    accts = {s.account_id for s in sorted_sleeves}
    env = sorted_sleeves[0].environment if len(envs) == 1 else "multi"
    acct = sorted_sleeves[0].account_id if len(accts) == 1 else "multi"
    return (env, acct)


def run_intention_consolidation(
    request: ConsolidationRequestDTO,
    session: Session | None = None,
    *,
    commit: bool = True,
    at: datetime | None = None,
) -> ConsolidationResultDTO:
    """Execute deterministic Rust consolidation engine and optionally persist the run.

    ``commit=False`` flushes a persisted run into the caller's transaction so that
    callers holding transaction-scoped locks can keep them through later pipeline
    stages.
    """
    try:
        import maxfolio_native
    except ImportError as exc:
        raise ConsolidationError("consolidation native engine is unavailable") from exc

    engine_payload = _serialize_engine_payload(request)
    try:
        raw_out = maxfolio_native.consolidate_intentions_json(
            json.dumps(engine_payload)
        )
    except (ValueError, TypeError) as exc:
        raise ConsolidationInputError(str(exc)) from exc

    try:
        result = ConsolidationResultDTO.model_validate_json(raw_out)
    except ValidationError as exc:
        raise ConsolidationError(f"engine returned invalid result: {exc}") from exc

    if request.persist and session is not None:
        env, acct = _derive_scope_metadata(request)
        existing = session.get(
            IntentionConsolidationRunRecord, request.consolidation_id
        )
        if existing is not None:
            if (
                existing.input_hash != result.input_hash
                or existing.plan_hash != result.plan_hash
            ):
                raise ConsolidationConflictError(
                    f"consolidation_id {request.consolidation_id} already exists with different input/plan hash"
                )
            try:
                return ConsolidationResultDTO.model_validate(existing.result_payload)
            except ValidationError as exc:
                raise ConsolidationError(
                    f"persisted consolidation result is invalid: {exc}"
                ) from exc

        record = IntentionConsolidationRunRecord(
            consolidation_id=result.consolidation_id,
            environment=env,
            account_id=acct,
            selected_candidate=result.selected_candidate,
            input_hash=result.input_hash,
            plan_hash=result.plan_hash,
            request_payload=engine_payload,
            result_payload=result.model_dump(mode="json"),
            created_at=at if at is not None else datetime.now(UTC),
        )
        try:
            if not commit:
                ensure_outer_transaction(session)
            with session.begin_nested():
                session.add(record)
                session.flush()
            if commit:
                session.commit()
        except IntegrityError as exc:
            if not commit:
                raise ConsolidationError(
                    "consolidation persistence conflicted in the caller transaction"
                ) from exc
            session.rollback()
            raced = session.get(
                IntentionConsolidationRunRecord, request.consolidation_id
            )
            if raced is None:
                raise exc
            if (
                raced.input_hash != result.input_hash
                or raced.plan_hash != result.plan_hash
            ):
                raise ConsolidationConflictError(
                    f"consolidation_id {request.consolidation_id} already exists with different input/plan hash"
                ) from exc
            try:
                return ConsolidationResultDTO.model_validate(raced.result_payload)
            except ValidationError as exc2:
                raise ConsolidationError(
                    f"persisted consolidation result is invalid: {exc2}"
                ) from exc2

    return result


def list_consolidation_runs(
    session: Session,
    limit: int = 50,
) -> list[ConsolidationRunSummaryDTO]:
    stmt = (
        select(IntentionConsolidationRunRecord)
        .order_by(
            IntentionConsolidationRunRecord.created_at.desc(),
            IntentionConsolidationRunRecord.consolidation_id.desc(),
        )
        .limit(max(1, min(limit, 200)))
    )
    rows = session.scalars(stmt).all()
    return [
        ConsolidationRunSummaryDTO(
            consolidation_id=r.consolidation_id,
            environment=r.environment,
            account_id=r.account_id,
            selected_candidate=r.selected_candidate,
            input_hash=r.input_hash,
            plan_hash=r.plan_hash,
            created_at=r.created_at,
        )
        for r in rows
    ]


def get_consolidation_run(
    session: Session,
    consolidation_id: str,
) -> ConsolidationResultDTO:
    row = session.get(IntentionConsolidationRunRecord, consolidation_id)
    if row is None:
        raise ConsolidationNotFoundError(
            f"consolidation run not found: {consolidation_id}"
        )
    try:
        return ConsolidationResultDTO.model_validate(row.result_payload)
    except ValidationError as exc:
        raise ConsolidationError(
            f"persisted consolidation result is invalid: {exc}"
        ) from exc
