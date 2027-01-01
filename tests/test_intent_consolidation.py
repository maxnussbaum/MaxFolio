"""Differential Python Decimal oracle, Hypothesis fuzzing, and API/persistence tests for M09b."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from decimal import ROUND_HALF_UP, Decimal
from types import SimpleNamespace
from typing import cast

import maxfolio_native
import pytest
from fastapi.testclient import TestClient
from hypothesis import given, settings
from hypothesis import strategies as st
from maxfolio import api as api_module
from maxfolio.db import Base, IntentionConsolidationRunRecord
from maxfolio.intent_consolidation import (
    AssetRiskProfileDTO,
    ConsolidationError,
    ConsolidationLimitsDTO,
    ConsolidationRequestDTO,
    ConsolidationResultDTO,
    ConsolidationRunSummaryDTO,
    CorrelationEntryDTO,
    CostModelConfigDTO,
    EnvironmentLiteral,
    LotMethodDTO,
    MarketQuoteInputDTO,
    SleeveIntentInputDTO,
    SleeveTargetWeightDTO,
    TaxLotInputDTO,
    get_consolidation_run,
    list_consolidation_runs,
    run_intention_consolidation,
)
from pydantic import TypeAdapter
from sqlalchemy import create_engine
from sqlalchemy.engine import Engine
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

_RUN_LIST_ADAPTER = TypeAdapter(list[ConsolidationRunSummaryDTO])


def _oracle_order_cost(
    qty: Decimal,
    price: Decimal,
    adv: Decimal,
    half_spread_bps: int,
    impact_bps_per_pct_adv: int,
    fixed_fee: Decimal,
) -> Decimal:
    notional = qty * price
    spread_cost = (notional * Decimal(half_spread_bps) / Decimal(10_000)).quantize(
        Decimal("0.000001"), rounding=ROUND_HALF_UP
    )
    participation_pct = (qty / adv) * Decimal(100)
    impact_rate = participation_pct * Decimal(impact_bps_per_pct_adv) / Decimal(10_000)
    impact_cost = (notional * impact_rate).quantize(
        Decimal("0.000001"), rounding=ROUND_HALF_UP
    )
    return spread_cost + impact_cost + fixed_fee


def _oracle_net_and_tax(
    dto: ConsolidationRequestDTO,
) -> tuple[Decimal, Decimal, Decimal]:
    """Pure-Python Decimal oracle for FullRebalance netting and ST/LT tax cost."""
    quotes = {q.instrument_id: q for q in dto.quotes}
    eval_day = dto.evaluation_day
    raw_by_key: dict[tuple[str, str, str, str], dict[str, Decimal]] = {}
    est_tax = Decimal("0")

    for s in dto.sleeves:
        if s.compliance_blocked or not s.capability_allowed or s.emergency_stopped:
            continue
        equity = Decimal(s.unreserved_cash) + sum(
            Decimal(qty) * Decimal(quotes[inst].quote_price)
            for inst, qty in s.positions.items()
            if inst in quotes
        )
        if equity <= 0:
            continue
        targets = {t.instrument_id: t.target_weight_bps for t in s.targets}
        for inst_id in set(s.positions) | set(targets):
            if inst_id not in quotes:
                continue
            price = Decimal(quotes[inst_id].quote_price)
            cur_qty = Decimal(s.positions.get(inst_id, "0"))
            target_mv = equity * Decimal(targets.get(inst_id, 0)) / Decimal(10_000)
            delta_mv = target_mv - (cur_qty * price)
            raw_qty = (delta_mv / price).quantize(
                Decimal("0.000001"), rounding="ROUND_DOWN"
            )
            if raw_qty == 0:
                continue
            key = (s.environment, s.account_id, inst_id, s.currency)
            bucket = raw_by_key.setdefault(
                key, {"buy": Decimal("0"), "sell": Decimal("0")}
            )
            if raw_qty > 0:
                bucket["buy"] += raw_qty
            else:
                sell_qty = abs(raw_qty)
                bucket["sell"] += sell_qty
                lots = sorted(
                    [lot for lot in s.tax_lots if lot.instrument_id == inst_id],
                    key=lambda x: (x.acquired_day, x.lot_id),
                )
                rem = sell_qty
                for lot in lots:
                    if rem <= 0:
                        break
                    take = min(rem, Decimal(lot.quantity))
                    gain = take * (price - Decimal(lot.cost_basis_per_unit))
                    if gain > 0:
                        held = eval_day - lot.acquired_day
                        rate_bps = (
                            lot.long_term_tax_rate_bps
                            if held >= lot.long_term_threshold_days
                            else lot.short_term_tax_rate_bps
                        )
                        est_tax += gain * Decimal(rate_bps) / Decimal(10_000)
                    rem -= take

    internal_netted = Decimal("0")
    external_cost = Decimal("0")
    for (_, _, inst_id, _), bs in raw_by_key.items():
        netted = min(bs["buy"], bs["sell"])
        internal_netted += netted
        net_ext = abs(bs["buy"] - bs["sell"])
        if net_ext > 0:
            q = quotes[inst_id]
            cm = q.cost_model
            external_cost += _oracle_order_cost(
                net_ext,
                Decimal(q.quote_price),
                Decimal(q.adv_quantity),
                cm.half_spread_bps,
                cm.impact_bps_per_pct_adv,
                Decimal(cm.fixed_fee),
            )
    return (
        internal_netted,
        external_cost.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP),
        est_tax.quantize(Decimal("0.000001"), rounding=ROUND_HALF_UP),
    )


def _sample_opposing_dto(
    *,
    consolidation_id: str = "cons_py_1",
    account_b: str = "acct_sim_1",
    env_b: EnvironmentLiteral = "simulated",
    acquired_day: int = 0,
    persist: bool = False,
) -> ConsolidationRequestDTO:
    cost_model = CostModelConfigDTO(
        model_version="cost_v1",
        half_spread_bps=2,
        impact_bps_per_pct_adv=10,
        fixed_fee="1.00",
    )
    return ConsolidationRequestDTO(
        consolidation_id=consolidation_id,
        evaluation_day=500,
        limits=ConsolidationLimitsDTO(
            max_turnover_bps=20_000,
            max_single_weight_bps=10_000,
            max_portfolio_volatility_bps=2_500,
            max_expected_shortfall_bps=5_000,
            drift_band_bps=100,
            cash_only=False,
            allow_implicit_borrowing=False,
            wash_sale_window_days=30,
            lot_method=LotMethodDTO(method="fifo"),
        ),
        quotes=[
            MarketQuoteInputDTO(
                instrument_id="VTI_SYN",
                symbol="VTI_SYN",
                currency="USD",
                quote_price="100",
                adv_quantity="1000000",
                cost_model=cost_model,
            ),
            MarketQuoteInputDTO(
                instrument_id="BND_SYN",
                symbol="BND_SYN",
                currency="USD",
                quote_price="100",
                adv_quantity="1000000",
                cost_model=cost_model,
            ),
        ],
        risk_profiles=[
            AssetRiskProfileDTO(
                instrument_id="VTI_SYN",
                volatility_bps=1600,
                tail_loss_bps_at_confidence=3500,
            ),
            AssetRiskProfileDTO(
                instrument_id="BND_SYN",
                volatility_bps=500,
                tail_loss_bps_at_confidence=900,
            ),
        ],
        correlations=[
            CorrelationEntryDTO(
                instrument_a="VTI_SYN",
                instrument_b="BND_SYN",
                correlation_bps=-1000,
            )
        ],
        sleeves=[
            SleeveIntentInputDTO(
                sleeve_id="sleeve_a",
                environment="simulated",
                account_id="acct_sim_1",
                decision_id="dec_a",
                currency="USD",
                unreserved_cash="0",
                reserved_cash="0",
                positions={"VTI_SYN": "0", "BND_SYN": "10"},
                targets=[
                    SleeveTargetWeightDTO(
                        instrument_id="VTI_SYN", target_weight_bps=10_000
                    )
                ],
                tax_lots=[
                    TaxLotInputDTO(
                        lot_id="lot_a_bnd",
                        sleeve_id="sleeve_a",
                        instrument_id="BND_SYN",
                        acquired_day=acquired_day,
                        quantity="10",
                        cost_basis_per_unit="90",
                        short_term_tax_rate_bps=3000,
                        long_term_tax_rate_bps=1500,
                        long_term_threshold_days=365,
                    )
                ],
            ),
            SleeveIntentInputDTO(
                sleeve_id="sleeve_b",
                environment=env_b,
                account_id=account_b,
                decision_id="dec_b",
                currency="USD",
                unreserved_cash="0",
                reserved_cash="0",
                positions={"VTI_SYN": "10", "BND_SYN": "0"},
                targets=[
                    SleeveTargetWeightDTO(
                        instrument_id="BND_SYN", target_weight_bps=10_000
                    )
                ],
                tax_lots=[
                    TaxLotInputDTO(
                        lot_id="lot_b_vti",
                        sleeve_id="sleeve_b",
                        instrument_id="VTI_SYN",
                        acquired_day=acquired_day,
                        quantity="10",
                        cost_basis_per_unit="80",
                        short_term_tax_rate_bps=3000,
                        long_term_tax_rate_bps=1500,
                        long_term_threshold_days=365,
                    )
                ],
            ),
        ],
        persist=persist,
    )


def test_differential_oracle_matches_rust_native_exact_opposing_netting() -> None:
    dto = _sample_opposing_dto()
    res = run_intention_consolidation(dto)

    all_candidates = [res.selected, *res.rejected_candidates]
    full = next(c for c in all_candidates if c.candidate_kind == "full_rebalance")

    oracle_netted, oracle_cost, oracle_tax = _oracle_net_and_tax(dto)
    rust_netted = sum(
        (Decimal(t.quantity) for t in full.internal_transfers), Decimal("0")
    )

    assert rust_netted == oracle_netted == Decimal("20")
    assert Decimal(full.estimated_trading_cost) == oracle_cost == Decimal("0")
    assert Decimal(full.estimated_tax_cost) == oracle_tax == Decimal("45.000000")


def test_differential_oracle_cross_account_no_netting() -> None:
    dto = _sample_opposing_dto(account_b="acct_sim_2", acquired_day=400)
    res = run_intention_consolidation(dto)
    full = next(
        c
        for c in [res.selected, *res.rejected_candidates]
        if c.candidate_kind == "full_rebalance"
    )
    oracle_netted, oracle_cost, oracle_tax = _oracle_net_and_tax(dto)
    rust_netted = sum(
        (Decimal(t.quantity) for t in full.internal_transfers), Decimal("0")
    )
    assert rust_netted == oracle_netted == Decimal("0")
    assert Decimal(full.estimated_trading_cost) == oracle_cost
    assert Decimal(full.estimated_tax_cost) == oracle_tax == Decimal("90.000000")


@given(
    vti_a=st.integers(min_value=0, max_value=25),
    bnd_a=st.integers(min_value=0, max_value=25),
    vti_b=st.integers(min_value=0, max_value=25),
    bnd_b=st.integers(min_value=0, max_value=25),
)
@settings(max_examples=25, deadline=None)
def test_hypothesis_differential_oracle_netting_and_cost(
    vti_a: int, bnd_a: int, vti_b: int, bnd_b: int
) -> None:
    base = _sample_opposing_dto()
    s0 = base.sleeves[0].model_copy(
        update={
            "positions": {"VTI_SYN": str(vti_a), "BND_SYN": str(bnd_a)},
            "tax_lots": [],
        }
    )
    s1 = base.sleeves[1].model_copy(
        update={
            "positions": {"VTI_SYN": str(vti_b), "BND_SYN": str(bnd_b)},
            "tax_lots": [],
        }
    )
    dto = base.model_copy(update={"sleeves": [s0, s1]})

    raw_payload: dict[str, object] = dto.model_dump(exclude={"persist"})
    raw_payload["limits"] = {
        **dto.limits.model_dump(),
        "lot_method": {"method": dto.limits.lot_method.method},
    }
    raw = maxfolio_native.consolidate_intentions_json(json.dumps(raw_payload))
    data = ConsolidationResultDTO.model_validate_json(raw)
    full = next(
        c
        for c in [data.selected, *data.rejected_candidates]
        if c.candidate_kind == "full_rebalance"
    )
    oracle_netted, oracle_cost, _ = _oracle_net_and_tax(dto)
    rust_netted = sum(
        (Decimal(t.quantity) for t in full.internal_transfers), Decimal("0")
    )
    assert rust_netted == oracle_netted
    assert Decimal(full.estimated_trading_cost) == oracle_cost


def test_invalid_specific_lot_raises_consolidation_error() -> None:
    base = _sample_opposing_dto()
    limits = base.limits.model_copy(
        update={"lot_method": LotMethodDTO(method="specific_lot", lot_ids=["missing"])}
    )
    dto = base.model_copy(update={"limits": limits})
    with pytest.raises(ConsolidationError, match="specific lot"):
        run_intention_consolidation(dto)


def test_deposit_budget_selects_cash_only_plan_and_caps_selected_spend() -> None:
    base = _sample_opposing_dto()
    dto = base.model_copy(
        update={
            "limits": base.limits.model_copy(update={"cash_only": True}),
            "sleeves": [
                base.sleeves[0].model_copy(
                    update={"unreserved_cash": "1000", "deposit_budget": "100"}
                ),
                base.sleeves[1].model_copy(update={"deposit_budget": "0"}),
            ],
        }
    )

    result = run_intention_consolidation(dto)

    assert result.selected_candidate == "cash_only_deposit"
    assert result.selected.netted_orders
    selected_spend = sum(
        (
            Decimal(order.quantity) * Decimal(order.reference_price)
            for order in result.selected.netted_orders
        ),
        Decimal("0"),
    ) + Decimal(result.selected.estimated_trading_cost)
    assert selected_spend <= Decimal("100")


def test_persistence_and_fastapi_round_trip(monkeypatch: pytest.MonkeyPatch) -> None:
    db_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(db_engine)
    monkeypatch.setattr(api_module, "engine", lambda: db_engine)

    client = TestClient(api_module.app)
    dto = _sample_opposing_dto(consolidation_id="cons_api_1", persist=True)
    resp = client.post(
        "/api/v1/intentions/consolidate", json=dto.model_dump(mode="json")
    )
    assert resp.status_code == 200, resp.text
    body = ConsolidationResultDTO.model_validate_json(resp.text)
    assert body.consolidation_id == "cons_api_1"
    assert len(body.plan_hash) == 64

    list_resp = client.get("/api/v1/intentions/consolidations")
    assert list_resp.status_code == 200
    rows = _RUN_LIST_ADAPTER.validate_json(list_resp.text)
    assert len(rows) == 1
    assert rows[0].consolidation_id == "cons_api_1"

    get_resp = client.get("/api/v1/intentions/consolidations/cons_api_1")
    assert get_resp.status_code == 200
    fetched = ConsolidationResultDTO.model_validate_json(get_resp.text)
    assert fetched.plan_hash == body.plan_hash

    missing_resp = client.get("/api/v1/intentions/consolidations/does_not_exist")
    assert missing_resp.status_code == 404

    with Session(db_engine) as session:
        assert len(list_consolidation_runs(session)) == 1
        loaded = get_consolidation_run(session, "cons_api_1")
        assert loaded.plan_hash == body.plan_hash

    # Idempotent replay with identical payload returns 200 with same plan_hash.
    replay_resp = client.post(
        "/api/v1/intentions/consolidate", json=dto.model_dump(mode="json")
    )
    assert replay_resp.status_code == 200
    assert (
        ConsolidationResultDTO.model_validate_json(replay_resp.text).plan_hash
        == body.plan_hash
    )

    # Reusing consolidation_id with different payload fails closed with 409 Conflict.
    mutated = dto.model_copy(
        update={"limits": dto.limits.model_copy(update={"drift_band_bps": 250})}
    )
    conflict_resp = client.post(
        "/api/v1/intentions/consolidate", json=mutated.model_dump(mode="json")
    )
    assert conflict_resp.status_code == 409


def test_persistence_can_flush_without_releasing_outer_transaction() -> None:
    db_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(db_engine)
    dto = _sample_opposing_dto(consolidation_id="cons_flush_only", persist=True)

    with Session(db_engine) as session:
        result = run_intention_consolidation(dto, session, commit=False)

        assert session.in_transaction()
        assert (
            session.get(IntentionConsolidationRunRecord, "cons_flush_only") is not None
        )
        assert result.consolidation_id == "cons_flush_only"
        session.rollback()

    with Session(db_engine) as session:
        assert session.get(IntentionConsolidationRunRecord, "cons_flush_only") is None


def test_persisted_consolidation_uses_explicit_created_at() -> None:
    db_engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(db_engine)
    dto = _sample_opposing_dto(
        consolidation_id="cons_explicit_created_at", persist=True
    )
    created_at = datetime(2026, 7, 7, 13, 31, tzinfo=UTC)

    with Session(db_engine) as session:
        run_intention_consolidation(dto, session, commit=False, at=created_at)
        record = session.get(
            IntentionConsolidationRunRecord, "cons_explicit_created_at"
        )

        assert record is not None
        assert record.created_at.replace(tzinfo=UTC) == created_at


def test_failed_noncommitting_persistence_rolls_back_only_its_savepoint() -> None:
    dto = _sample_opposing_dto(consolidation_id="cons_flush_conflict", persist=True)

    class FakeNestedTransaction:
        def __init__(self, session: FakeConflictSession) -> None:
            self.session = session

        def __enter__(self) -> FakeNestedTransaction:
            self.session.nested = True
            return self

        def __exit__(self, exc_type: object, _exc: object, _tb: object) -> bool:
            if exc_type is not None:
                self.session.outer_failed = False
            self.session.nested = False
            return False

    class FakeConflictSession:
        nested: bool
        outer_failed: bool
        rollback_count: int

        def __init__(self) -> None:
            self.nested = False
            self.outer_failed = False
            self.rollback_count = 0

        def get(self, _model: type[IntentionConsolidationRunRecord], _key: str) -> None:
            return None

        def get_bind(self) -> Engine:
            return cast(
                Engine,
                SimpleNamespace(dialect=SimpleNamespace(name="postgresql")),
            )

        def begin_nested(self) -> FakeNestedTransaction:
            return FakeNestedTransaction(self)

        def add(self, _record: IntentionConsolidationRunRecord) -> None:
            return None

        def flush(self) -> None:
            self.outer_failed = True
            raise IntegrityError("insert", {}, RuntimeError("duplicate key"))

        def rollback(self) -> None:
            self.rollback_count += 1
            self.outer_failed = False

    session = FakeConflictSession()
    with pytest.raises(ConsolidationError, match="caller transaction"):
        run_intention_consolidation(dto, session=cast(Session, session), commit=False)

    assert session.nested is False
    assert session.outer_failed is False
    assert session.rollback_count == 0


def test_lot_method_dto_rejects_mismatched_lot_ids() -> None:
    with pytest.raises(ValueError, match="lot_ids must be omitted"):
        LotMethodDTO(method="fifo", lot_ids=["lot_1"])
    with pytest.raises(ValueError, match="requires a non-empty lot_ids"):
        LotMethodDTO(method="specific_lot", lot_ids=[])
