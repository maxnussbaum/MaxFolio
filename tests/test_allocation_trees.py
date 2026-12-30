"""Tests for M09a allocation tree compilation, cloning, YAML DSL, differential oracle, and API."""

from __future__ import annotations

import importlib.util
import json
import random
from decimal import Decimal
from pathlib import Path
from typing import Protocol, cast

import maxfolio_native
import pytest
from alembic.operations import Operations
from alembic.runtime.migration import MigrationContext
from maxfolio import api
from maxfolio.allocation_templates import load_canonical_three_fund_raw
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

_REPO_ROOT = Path(__file__).resolve().parents[1]


class _MigrationModule(Protocol):
    op: Operations

    def upgrade(self) -> None: ...
    def downgrade(self) -> None: ...


def _load_migration_0023() -> _MigrationModule:
    path = _REPO_ROOT / "migrations" / "versions" / "0023_allocation_templates.py"
    spec = importlib.util.spec_from_file_location("migration_0023", path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return cast(_MigrationModule, cast(object, mod))


def _oracle_flatten(
    children: list[dict[str, object]],
    parent_weight: Decimal = Decimal("1"),
    role_bindings: dict[str, dict[str, str]] | None = None,
) -> dict[tuple[str, str], Decimal]:
    """Independent pure-Python Decimal recursive tree flattener."""
    totals: dict[tuple[str, str], Decimal] = {}
    for child in children:
        w_obj = cast(dict[str, object], child["weight"])
        w = Decimal(str(w_obj["value"]))
        eff = parent_weight * w
        node = cast(dict[str, object], child["node"])
        kind = str(node["kind"])
        if kind == "subtree":
            sub = _oracle_flatten(
                cast(list[dict[str, object]], node["children"]),
                eff,
                role_bindings,
            )
            for k, v in sub.items():
                totals[k] = totals.get(k, Decimal("0")) + v
        elif kind == "instrument":
            sym = str(node["symbol"]).strip().upper()
            k = ("instrument", sym)
            totals[k] = totals.get(k, Decimal("0")) + eff
        elif kind == "cash_reserve":
            key = f"cash:{node['currency']}:{str(node['reserve_label']).strip()}"
            k = ("cash_reserve", key)
            totals[k] = totals.get(k, Decimal("0")) + eff
        elif kind == "role":
            r = str(node["role"])
            if role_bindings and r in role_bindings:
                sym = role_bindings[r]["symbol"].strip().upper()
                k = ("instrument", sym)
            else:
                k = ("role", f"role:{r}")
            totals[k] = totals.get(k, Decimal("0")) + eff
    return totals


def _oracle_largest_remainder(
    items: list[tuple[str, Decimal]], target_scale: int
) -> dict[str, Decimal]:
    """Independent pure-Python Decimal largest-remainder (Hamilton) rounding."""
    quanta = Decimal(10) ** target_scale
    floors: list[tuple[str, int, Decimal]] = []
    floor_sum = 0
    for key, val in items:
        scaled = val * quanta
        fl = int(scaled)
        rem = scaled - Decimal(fl)
        floor_sum += fl
        floors.append((key, fl, rem))
    residual = int(quanta) - floor_sum
    order = sorted(range(len(floors)), key=lambda i: (-floors[i][2], floors[i][0]))
    counts = {key: fl for key, fl, _ in floors}
    for idx in order[:residual]:
        counts[floors[idx][0]] += 1
    return {
        k: (Decimal(v) / quanta).quantize(Decimal(10) ** -target_scale)
        for k, v in counts.items()
    }


def test_canonical_three_fund_fixture_is_purely_role_based() -> None:
    raw = load_canonical_three_fund_raw()
    compiled = cast(
        dict[str, object],
        json.loads(maxfolio_native.compile_allocation_tree_json(raw, "toml")),
    )
    assert compiled["template_id"] == "three_fund_passive"
    assert compiled["version"] == "1.0.0"
    assert compiled["sleeve_default"] is True
    assert compiled["is_synthetic_template"] is True
    unbound = cast(list[str], compiled["unbound_roles"])
    assert sorted(unbound) == [
        "broad_bond",
        "intl_equity",
        "us_equity",
    ]
    exposures = cast(list[dict[str, object]], compiled["exposures"])
    assert all(e["kind"] == "role" for e in exposures)
    weights = {
        str(e["key"]): Decimal(str(cast(dict[str, object], e["weight"])["value"]))
        for e in exposures
    }
    assert weights == {
        "role:us_equity": Decimal("0.6000"),
        "role:intl_equity": Decimal("0.2000"),
        "role:broad_bond": Decimal("0.2000"),
    }


def test_differential_oracle_nested_exact_and_largest_remainder() -> None:
    rng = random.Random(43)
    bindings = {
        "us_equity": {"symbol": "SYNT_US", "instrument_class": "etf"},
        "intl_equity": {"symbol": "SYNT_INTL", "instrument_class": "etf"},
        "broad_bond": {"symbol": "SYNT_BOND", "instrument_class": "etf"},
    }
    for trial in range(25):
        p1 = rng.randint(0, 100)
        p2 = 100 - p1
        c1 = rng.randint(0, 100)
        c2 = 100 - c1
        tpl = {
            "schema_version": "1.0.0",
            "template_id": f"diff_trial_{trial}",
            "version": "1.0.0",
            "name": f"Diff Trial {trial}",
            "is_synthetic_template": True,
            "sleeve_default": True,
            "provenance_source": "differential-oracle",
            "root_children": [
                {
                    "node_id": "eq",
                    "label": "Equities",
                    "weight": {"value": f"{p1 // 100}.{p1 % 100:02d}", "scale": 2},
                    "node": {
                        "kind": "subtree",
                        "children": [
                            {
                                "node_id": "us",
                                "label": "US",
                                "weight": {
                                    "value": f"{c1 // 100}.{c1 % 100:02d}",
                                    "scale": 2,
                                },
                                "node": {"kind": "role", "role": "us_equity"},
                            },
                            {
                                "node_id": "intl",
                                "label": "Intl",
                                "weight": {
                                    "value": f"{c2 // 100}.{c2 % 100:02d}",
                                    "scale": 2,
                                },
                                "node": {"kind": "role", "role": "intl_equity"},
                            },
                        ],
                    },
                },
                {
                    "node_id": "bond",
                    "label": "Bond",
                    "weight": {"value": f"{p2 // 100}.{p2 % 100:02d}", "scale": 2},
                    "node": {"kind": "role", "role": "broad_bond"},
                },
            ],
        }
        raw = json.dumps(tpl)
        rust_exact = cast(
            dict[str, object],
            json.loads(
                maxfolio_native.compile_allocation_tree_json(
                    raw, "json", json.dumps(bindings)
                )
            ),
        )
        root_children = cast(list[dict[str, object]], tpl["root_children"])
        oracle_exact = _oracle_flatten(root_children, role_bindings=bindings)
        rust_exps = cast(list[dict[str, object]], rust_exact["exposures"])
        rust_map = {
            (str(e["kind"]), str(e["key"])): Decimal(
                str(cast(dict[str, object], e["weight"])["value"])
            )
            for e in rust_exps
        }
        assert rust_map == oracle_exact

        # Verify largest-remainder rounding matches oracle identically.
        rust_rounded = cast(
            dict[str, object],
            json.loads(
                maxfolio_native.compile_allocation_tree_json(
                    raw,
                    "json",
                    json.dumps(bindings),
                    json.dumps({"kind": "largest_remainder", "target_scale": 2}),
                )
            ),
        )
        items_sorted = sorted((k[1], v) for k, v in oracle_exact.items())
        oracle_rounded = _oracle_largest_remainder(items_sorted, 2)
        rust_rounded_exps = cast(list[dict[str, object]], rust_rounded["exposures"])
        rust_rounded_map = {
            str(e["key"]): Decimal(str(cast(dict[str, object], e["weight"])["value"]))
            for e in rust_rounded_exps
        }
        assert rust_rounded_map == oracle_rounded
        assert sum(rust_rounded_map.values()) == Decimal("1.00")


def test_yaml_strategy_dsl_matches_json_hash() -> None:
    dsl_dict = {
        "schema_version": "1.0.0",
        "strategy_id": "strat-yaml-parity",
        "version": "1.0.0",
        "universe": {
            "kind": "static_list",
            "symbols": ["SYNT_US", "SYNT_INTL", "SYNT_BOND"],
            "allowed_instrument_classes": ["etf"],
        },
        "capabilities": {
            "required_instruments": ["etf"],
            "required_market_data": ["end_of_day_prices"],
            "required_execution_features": ["limit_orders"],
            "required_risk_models": ["basic_exposure"],
            "allowed_execution_modes": ["local_simulation"],
        },
        "signals": [{"kind": "equal_weight"}],
        "construction": {"kind": "equal_weight", "min_cash_buffer_bps": 0},
        "rebalance_trigger": {"kind": "calendar", "cadence": "monthly"},
        "preferences": {
            "tax_awareness_mode": "tax_aware",
            "max_turnover_annual_bps": 1500,
        },
    }
    yaml_raw = """
schema_version: "1.0.0"
strategy_id: "strat-yaml-parity"
version: "1.0.0"
universe:
  kind: static_list
  symbols: ["SYNT_US", "SYNT_INTL", "SYNT_BOND"]
  allowed_instrument_classes: ["etf"]
capabilities:
  required_instruments: ["etf"]
  required_market_data: ["end_of_day_prices"]
  required_execution_features: ["limit_orders"]
  required_risk_models: ["basic_exposure"]
  allowed_execution_modes: ["local_simulation"]
signals:
  - kind: equal_weight
construction:
  kind: equal_weight
  min_cash_buffer_bps: 0
rebalance_trigger:
  kind: calendar
  cadence: monthly
preferences:
  tax_awareness_mode: tax_aware
  max_turnover_annual_bps: 1500
"""
    ir_json = cast(
        dict[str, object],
        json.loads(maxfolio_native.compile_strategy_dsl(json.dumps(dsl_dict), "json")),
    )
    ir_yaml = cast(
        dict[str, object],
        json.loads(maxfolio_native.compile_strategy_dsl(yaml_raw, "yaml")),
    )
    assert ir_json["content_hash"] == ir_yaml["content_hash"]


def test_api_list_compile_clone_and_fail_closed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_file = tmp_path / "m09a.sqlite"
    url = f"sqlite:///{db_file}"
    eng = create_engine(url, future=True, connect_args={"check_same_thread": False})
    mig = _load_migration_0023()
    with eng.begin() as conn:
        ctx = MigrationContext.configure(conn)
        op_proxy = Operations(ctx)
        monkeypatch.setattr(mig, "op", op_proxy)
        mig.upgrade()  # type: ignore[attr-defined]

    monkeypatch.setattr(api, "engine", lambda: eng)

    from fastapi import HTTPException
    from maxfolio.allocation_templates import (
        AllocationTreeCloneRequest,
        AllocationTreeCompileRequest,
    )

    # First list seeds the canonical role-based three-fund template.
    items = api.list_allocation_templates_route()
    assert len(items) == 1
    base = items[0]
    assert base.template_id == "three_fund_passive"
    assert base.version == "1.0.0"

    # Fetch exact version.
    fetched = api.get_allocation_template_route("three_fund_passive", "1.0.0")
    assert fetched.content_hash == base.content_hash

    # Compile dry-run endpoint succeeds without persistence.
    raw_canon = load_canonical_three_fund_raw()
    dry = api.compile_allocation_template_route(
        AllocationTreeCompileRequest(raw=raw_canon, format="toml", persist=False)
    )
    assert dry.content_hash == base.content_hash

    # Clone with modified 70/20/10 role weights.
    override_children: list[dict[str, object]] = [
        {
            "node_id": "us_equity",
            "label": "US Equity",
            "weight": {"value": "0.7000", "scale": 4},
            "node": {"kind": "role", "role": "us_equity", "description": "US equity"},
        },
        {
            "node_id": "intl_equity",
            "label": "International Equity",
            "weight": {"value": "0.2000", "scale": 4},
            "node": {
                "kind": "role",
                "role": "intl_equity",
                "description": "Intl equity",
            },
        },
        {
            "node_id": "broad_bond",
            "label": "Broad Bond",
            "weight": {"value": "0.1000", "scale": 4},
            "node": {"kind": "role", "role": "broad_bond", "description": "Bond"},
        },
    ]
    cloned = api.clone_allocation_template_route(
        AllocationTreeCloneRequest(
            source_template_id="three_fund_passive",
            source_version="1.0.0",
            new_template_id="three_fund_growth",
            new_version="1.1.0",
            new_name="Three-Fund Growth 70/20/10",
            override_children=override_children,
            persist=True,
        )
    )
    assert cloned.cloned_from_hash == base.content_hash
    assert cloned.content_hash != base.content_hash

    # Duplicate version fails closed with 409.
    with pytest.raises(HTTPException) as exc_dup:
        api.clone_allocation_template_route(
            AllocationTreeCloneRequest(
                source_template_id="three_fund_passive",
                source_version="1.0.0",
                new_template_id="three_fund_growth",
                new_version="1.1.0",
                persist=True,
            )
        )
    assert exc_dup.value.status_code == 409

    # Invalid weight sum fails closed with 422.
    bad_children = list(override_children)
    bad_children[0] = {
        **bad_children[0],
        "weight": {"value": "0.8000", "scale": 4},
    }
    with pytest.raises(HTTPException) as exc_bad:
        api.clone_allocation_template_route(
            AllocationTreeCloneRequest(
                source_template_id="three_fund_passive",
                source_version="1.0.0",
                new_template_id="three_fund_bad",
                new_version="1.0.0",
                override_children=bad_children,
                persist=True,
            )
        )
    assert exc_bad.value.status_code == 422

    # Downgrade and re-upgrade roundtrip smoke check.
    with Session(eng) as session:
        session.close()
    with eng.begin() as conn:
        ctx = MigrationContext.configure(conn)
        op_proxy = Operations(ctx)
        monkeypatch.setattr(mig, "op", op_proxy)
        mig.downgrade()  # type: ignore[attr-defined]
        mig.upgrade()  # type: ignore[attr-defined]
