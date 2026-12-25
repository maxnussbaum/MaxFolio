from __future__ import annotations

from typing import Literal, Self

from maxfolio_native import Money, Quantity
from pydantic import BaseModel, ConfigDict, model_validator

RoundingMode = Literal["half_even", "half_up", "toward_zero", "floor", "ceil"]


class MoneyDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    amount: str
    currency: str
    scale: int

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = Money(self.amount, self.currency, self.scale)
        object.__setattr__(self, "amount", native.amount)
        object.__setattr__(self, "currency", native.currency)
        object.__setattr__(self, "scale", native.scale)
        return self


class QuantityDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    value: str
    scale: int

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = Quantity(self.value, self.scale)
        object.__setattr__(self, "value", native.value)
        object.__setattr__(self, "scale", native.scale)
        return self


class RoundedMoneyDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    rounded: MoneyDTO
    residual: MoneyDTO


class RoundedQuantityDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    rounded: QuantityDTO
    residual: QuantityDTO


def _money_to_native(dto: MoneyDTO) -> Money:
    return Money(dto.amount, dto.currency, dto.scale)


def _money_from_native(native: Money) -> MoneyDTO:
    return MoneyDTO(amount=native.amount, currency=native.currency, scale=native.scale)


def _quantity_to_native(dto: QuantityDTO) -> Quantity:
    return Quantity(dto.value, dto.scale)


def _quantity_from_native(native: Quantity) -> QuantityDTO:
    return QuantityDTO(value=native.value, scale=native.scale)


def add_money(lhs: MoneyDTO, rhs: MoneyDTO) -> MoneyDTO:
    return _money_from_native(_money_to_native(lhs).add(_money_to_native(rhs)))


def sub_money(lhs: MoneyDTO, rhs: MoneyDTO) -> MoneyDTO:
    return _money_from_native(_money_to_native(lhs).sub(_money_to_native(rhs)))


def round_money(
    value: MoneyDTO,
    target_scale: int,
    mode: RoundingMode,
) -> RoundedMoneyDTO:
    result = _money_to_native(value).round(target_scale, mode)
    return RoundedMoneyDTO(
        rounded=_money_from_native(result.rounded),
        residual=_money_from_native(result.residual),
    )


def add_quantity(lhs: QuantityDTO, rhs: QuantityDTO) -> QuantityDTO:
    return _quantity_from_native(_quantity_to_native(lhs).add(_quantity_to_native(rhs)))


def sub_quantity(lhs: QuantityDTO, rhs: QuantityDTO) -> QuantityDTO:
    return _quantity_from_native(_quantity_to_native(lhs).sub(_quantity_to_native(rhs)))


def round_quantity(
    value: QuantityDTO,
    target_scale: int,
    mode: RoundingMode,
) -> RoundedQuantityDTO:
    result = _quantity_to_native(value).round(target_scale, mode)
    return RoundedQuantityDTO(
        rounded=_quantity_from_native(result.rounded),
        residual=_quantity_from_native(result.residual),
    )
