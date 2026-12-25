from __future__ import annotations

from decimal import Decimal
from pathlib import Path
from typing import Literal

import pytest
from hypothesis import given
from hypothesis import strategies as st
from maxfolio.units import (
    MoneyDTO,
    QuantityDTO,
    RoundedMoneyDTO,
    RoundedQuantityDTO,
    add_money,
    add_quantity,
    round_money,
    round_quantity,
    sub_money,
    sub_quantity,
)
from maxfolio_native import MAX_SCALE, Money, Quantity, RoundedMoney, RoundedQuantity
from pydantic import BaseModel, ValidationError

RoundingMode = Literal["half_even", "half_up", "toward_zero", "floor", "ceil"]

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "decimal_roundtrip.json"


class MoneyVectorInput(BaseModel):
    amount: str
    currency: str
    scale: int


class MoneyVector(BaseModel):
    input: MoneyVectorInput
    canonical: MoneyVectorInput


class QuantityVectorInput(BaseModel):
    value: str
    scale: int


class QuantityVector(BaseModel):
    input: QuantityVectorInput
    canonical: QuantityVectorInput


class DecimalFixtures(BaseModel):
    money: list[MoneyVector]
    quantity: list[QuantityVector]


def _load_fixtures() -> DecimalFixtures:
    return DecimalFixtures.model_validate_json(FIXTURE_PATH.read_text(encoding="utf-8"))


FIXTURES = _load_fixtures()


def test_max_scale_constant() -> None:
    assert MAX_SCALE == 12


@pytest.mark.parametrize("vector", FIXTURES.money)
def test_money_golden_roundtrip(vector: MoneyVector) -> None:
    native = Money(vector.input.amount, vector.input.currency, vector.input.scale)
    assert native.amount == vector.canonical.amount
    assert native.currency == vector.canonical.currency
    assert native.scale == vector.canonical.scale

    dto = MoneyDTO(
        amount=vector.input.amount,
        currency=vector.input.currency,
        scale=vector.input.scale,
    )
    assert dto.amount == vector.canonical.amount
    assert dto.currency == vector.canonical.currency
    assert dto.scale == vector.canonical.scale

    reparsed = MoneyDTO.model_validate_json(dto.model_dump_json())
    assert reparsed == dto


@pytest.mark.parametrize("vector", FIXTURES.quantity)
def test_quantity_golden_roundtrip(vector: QuantityVector) -> None:
    native = Quantity(vector.input.value, vector.input.scale)
    assert native.value == vector.canonical.value
    assert native.scale == vector.canonical.scale

    dto = QuantityDTO(value=vector.input.value, scale=vector.input.scale)
    assert dto.value == vector.canonical.value
    assert dto.scale == vector.canonical.scale

    reparsed = QuantityDTO.model_validate_json(dto.model_dump_json())
    assert reparsed == dto


def test_money_add_and_sub() -> None:
    a = MoneyDTO(amount="12.34", currency="USD", scale=2)
    b = MoneyDTO(amount="0.66", currency="USD", scale=2)
    assert add_money(a, b) == MoneyDTO(amount="13.00", currency="USD", scale=2)
    assert sub_money(a, b) == MoneyDTO(amount="11.68", currency="USD", scale=2)


def test_money_cross_currency_rejected() -> None:
    usd = MoneyDTO(amount="10.00", currency="USD", scale=2)
    eur = MoneyDTO(amount="10.00", currency="EUR", scale=2)
    with pytest.raises(ValueError):
        _ = add_money(usd, eur)
    with pytest.raises(ValueError):
        _ = sub_money(usd, eur)


def test_money_cross_scale_rejected() -> None:
    s2 = MoneyDTO(amount="10.00", currency="USD", scale=2)
    s4 = MoneyDTO(amount="10.0000", currency="USD", scale=4)
    with pytest.raises(ValueError):
        _ = add_money(s2, s4)
    with pytest.raises(ValueError):
        _ = sub_money(s2, s4)


@pytest.mark.parametrize("bad_scale", [-1, 13])
def test_invalid_scales_rejected(bad_scale: int) -> None:
    with pytest.raises(ValueError):
        _ = Money("1", "USD", bad_scale)
    with pytest.raises(ValueError):
        _ = Quantity("1", bad_scale)
    with pytest.raises(ValidationError):
        _ = MoneyDTO(amount="1", currency="USD", scale=bad_scale)
    with pytest.raises(ValidationError):
        _ = QuantityDTO(value="1", scale=bad_scale)


def test_excess_fractional_digits_rejected() -> None:
    with pytest.raises(ValueError):
        _ = Money("1.234", "USD", 2)
    with pytest.raises(ValueError):
        _ = Quantity("1.23456", 4)
    with pytest.raises(ValidationError):
        _ = MoneyDTO(amount="1.234", currency="USD", scale=2)
    with pytest.raises(ValidationError):
        _ = QuantityDTO(value="1.23456", scale=4)


@pytest.mark.parametrize(
    "bad_decimal",
    ["1e-5", "+1.00", " 1.00", "1.00 ", "1..2", "", "abc", ".5", "5."],
)
def test_invalid_decimal_formats_rejected(bad_decimal: str) -> None:
    with pytest.raises(ValueError):
        _ = Money(bad_decimal, "USD", 2)
    with pytest.raises(ValueError):
        _ = Quantity(bad_decimal, 2)
    with pytest.raises(ValidationError):
        _ = MoneyDTO(amount=bad_decimal, currency="USD", scale=2)
    with pytest.raises(ValidationError):
        _ = QuantityDTO(value=bad_decimal, scale=2)


@pytest.mark.parametrize("bad_currency", ["usd", "US", "USDD", "12A", ""])
def test_invalid_currencies_rejected(bad_currency: str) -> None:
    with pytest.raises(ValueError):
        _ = Money("1.00", bad_currency, 2)
    with pytest.raises(ValidationError):
        _ = MoneyDTO(amount="1.00", currency=bad_currency, scale=2)


def test_money_dto_rejects_non_string_json_amount() -> None:
    with pytest.raises(ValidationError):
        _ = MoneyDTO.model_validate_json(
            '{"amount": 12.34, "currency": "USD", "scale": 2}'
        )


@pytest.mark.parametrize(
    ("amount", "mode", "expected_rounded"),
    [
        # Positive midpoint ties
        ("1.25", "half_even", "1.2"),
        ("1.35", "half_even", "1.4"),
        ("1.25", "half_up", "1.3"),
        ("1.35", "half_up", "1.4"),
        ("1.25", "toward_zero", "1.2"),
        ("1.25", "floor", "1.2"),
        ("1.25", "ceil", "1.3"),
        # Negative midpoint ties
        ("-1.25", "half_even", "-1.2"),
        ("-1.35", "half_even", "-1.4"),
        ("-1.25", "half_up", "-1.3"),
        ("-1.35", "half_up", "-1.4"),
        ("-1.25", "toward_zero", "-1.2"),
        ("-1.25", "floor", "-1.3"),
        ("-1.25", "ceil", "-1.2"),
    ],
)
def test_money_rounding_modes_and_conservation(
    amount: str,
    mode: RoundingMode,
    expected_rounded: str,
) -> None:
    orig_dto = MoneyDTO(amount=amount, currency="USD", scale=2)
    result = round_money(orig_dto, 1, mode)
    assert isinstance(result, RoundedMoneyDTO)
    assert result.rounded == MoneyDTO(amount=expected_rounded, currency="USD", scale=1)
    assert result.residual.currency == orig_dto.currency
    assert result.residual.scale == orig_dto.scale
    assert Decimal(result.rounded.amount) + Decimal(result.residual.amount) == Decimal(
        orig_dto.amount
    )

    orig_native = Money(amount, "USD", 2)
    native_result = orig_native.round(1, mode)
    assert isinstance(native_result, RoundedMoney)
    assert native_result.rounded.amount == expected_rounded
    assert native_result.rounded.scale == 1
    assert Decimal(native_result.rounded.amount) + Decimal(
        native_result.residual.amount
    ) == Decimal(orig_native.amount)


def test_quantity_arithmetic_and_scale_mismatch() -> None:
    a = QuantityDTO(value="10.2500", scale=4)
    b = QuantityDTO(value="2.7500", scale=4)
    assert add_quantity(a, b) == QuantityDTO(value="13.0000", scale=4)
    assert sub_quantity(a, b) == QuantityDTO(value="7.5000", scale=4)

    other_scale = QuantityDTO(value="1.00", scale=2)
    with pytest.raises(ValueError):
        _ = add_quantity(a, other_scale)
    with pytest.raises(ValueError):
        _ = sub_quantity(a, other_scale)


@pytest.mark.parametrize(
    ("value", "mode", "expected_rounded"),
    [
        ("2.25", "half_even", "2.2"),
        ("2.35", "half_even", "2.4"),
        ("2.25", "half_up", "2.3"),
        ("2.25", "toward_zero", "2.2"),
        ("2.25", "floor", "2.2"),
        ("2.25", "ceil", "2.3"),
        ("-2.25", "half_even", "-2.2"),
        ("-2.25", "half_up", "-2.3"),
        ("-2.25", "toward_zero", "-2.2"),
        ("-2.25", "floor", "-2.3"),
        ("-2.25", "ceil", "-2.2"),
    ],
)
def test_quantity_rounding_modes_and_conservation(
    value: str,
    mode: RoundingMode,
    expected_rounded: str,
) -> None:
    orig_dto = QuantityDTO(value=value, scale=2)
    result = round_quantity(orig_dto, 1, mode)
    assert isinstance(result, RoundedQuantityDTO)
    assert result.rounded == QuantityDTO(value=expected_rounded, scale=1)
    assert result.residual.scale == orig_dto.scale
    assert Decimal(result.rounded.value) + Decimal(result.residual.value) == Decimal(
        orig_dto.value
    )

    orig_native = Quantity(value, 2)
    native_result = orig_native.round(1, mode)
    assert isinstance(native_result, RoundedQuantity)
    assert native_result.rounded.value == expected_rounded
    assert native_result.rounded.scale == 1
    assert Decimal(native_result.rounded.value) + Decimal(
        native_result.residual.value
    ) == Decimal(orig_native.value)


def _format_scaled_int(unscaled: int, scale: int) -> str:
    sign = "-" if unscaled < 0 else ""
    digits = str(abs(unscaled))
    if scale == 0:
        return f"{sign}{digits}"
    padded = digits.zfill(scale + 1)
    return f"{sign}{padded[:-scale]}.{padded[-scale:]}"


@given(
    unscaled=st.integers(min_value=-(10**24), max_value=10**24),
    scale=st.integers(min_value=0, max_value=12),
)
def test_money_dto_roundtrip_property(unscaled: int, scale: int) -> None:
    formatted = _format_scaled_int(unscaled, scale)
    dto = MoneyDTO(amount=formatted, currency="USD", scale=scale)
    reparsed = MoneyDTO.model_validate_json(dto.model_dump_json())
    assert reparsed == dto
    assert Decimal(reparsed.amount) == Decimal(formatted)
