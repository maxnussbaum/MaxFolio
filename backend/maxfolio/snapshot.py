from __future__ import annotations

from typing import Literal, Self

from maxfolio_native import (
    AccountId,
    AccountSnapshot,
    AllocationEntry,
    AllocationGroup,
    AllocationNodeId,
    BiTemporalStamp,
    EventId,
    EvidenceRef,
    InstrumentId,
    Money,
    ObservationId,
    PortfolioSnapshot,
    Position,
    Quantity,
    ReplayClocks,
    SnapshotId,
    Timestamp,
    Weight,
)
from pydantic import BaseModel, ConfigDict, model_validator

from maxfolio.clocks import BiTemporalStampDTO, ReplayClocksDTO
from maxfolio.units import MoneyDTO, QuantityDTO

SignPolicy = Literal["long_only", "allow_signed"]


class WeightDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    value: str
    scale: int

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = Weight(self.value, self.scale)
        object.__setattr__(self, "value", native.value)
        object.__setattr__(self, "scale", native.scale)
        return self


class PositionDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    instrument_id: str
    quantity: QuantityDTO
    market_value: MoneyDTO

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = Position(
            InstrumentId(self.instrument_id),
            Quantity(self.quantity.value, self.quantity.scale),
            Money(
                self.market_value.amount,
                self.market_value.currency,
                self.market_value.scale,
            ),
        )
        object.__setattr__(self, "instrument_id", native.instrument_id.value)
        return self


class AccountSnapshotDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    account_id: str
    cash: MoneyDTO
    positions: tuple[PositionDTO, ...]

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = AccountSnapshot(
            AccountId(self.account_id),
            Money(self.cash.amount, self.cash.currency, self.cash.scale),
            [_position_to_native(p) for p in self.positions],
        )
        object.__setattr__(self, "account_id", native.account_id.value)
        return self


class AllocationEntryDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    child_id: str
    weight: str
    scale: int

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = AllocationEntry(
            AllocationNodeId(self.child_id),
            Weight(self.weight, self.scale),
        )
        object.__setattr__(self, "child_id", native.child_id.value)
        object.__setattr__(self, "weight", native.weight.value)
        object.__setattr__(self, "scale", native.weight.scale)
        return self


class AllocationGroupDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    parent_id: str
    entries: tuple[AllocationEntryDTO, ...]

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = AllocationGroup(
            AllocationNodeId(self.parent_id),
            [_allocation_entry_to_native(e) for e in self.entries],
        )
        object.__setattr__(self, "parent_id", native.parent_id.value)
        return self


class EvidenceRefDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_id: str
    stamp: BiTemporalStampDTO
    observation_id: str | None = None

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        obs_id = (
            ObservationId(self.observation_id)
            if self.observation_id is not None
            else None
        )
        native = EvidenceRef(
            EventId(self.event_id),
            BiTemporalStamp(
                Timestamp(self.stamp.effective_at),
                Timestamp(self.stamp.known_at),
            ),
            obs_id,
        )
        object.__setattr__(self, "event_id", native.event_id.value)
        object.__setattr__(
            self,
            "observation_id",
            native.observation_id.value if native.observation_id is not None else None,
        )
        return self


class PortfolioSnapshotDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    snapshot_id: str
    base_currency: str
    clocks: ReplayClocksDTO
    accounts: tuple[AccountSnapshotDTO, ...]
    allocation_groups: tuple[AllocationGroupDTO, ...]
    evidence: tuple[EvidenceRefDTO, ...]
    sign_policy: SignPolicy = "long_only"

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        native = PortfolioSnapshot(
            SnapshotId(self.snapshot_id),
            self.base_currency,
            ReplayClocks(
                Timestamp(self.clocks.event_time),
                Timestamp(self.clocks.availability_time),
                Timestamp(self.clocks.processing_time),
            ),
            [_account_to_native(a) for a in self.accounts],
            [_allocation_group_to_native(g) for g in self.allocation_groups],
            [_evidence_to_native(e) for e in self.evidence],
            self.sign_policy,
        )
        object.__setattr__(self, "snapshot_id", native.snapshot_id.value)
        object.__setattr__(self, "base_currency", native.base_currency)
        object.__setattr__(self, "sign_policy", native.sign_policy)
        object.__setattr__(
            self,
            "evidence",
            tuple(_evidence_from_native(e) for e in native.evidence),
        )
        return self


def _position_to_native(dto: PositionDTO) -> Position:
    return Position(
        InstrumentId(dto.instrument_id),
        Quantity(dto.quantity.value, dto.quantity.scale),
        Money(
            dto.market_value.amount,
            dto.market_value.currency,
            dto.market_value.scale,
        ),
    )


def _account_to_native(dto: AccountSnapshotDTO) -> AccountSnapshot:
    return AccountSnapshot(
        AccountId(dto.account_id),
        Money(dto.cash.amount, dto.cash.currency, dto.cash.scale),
        [_position_to_native(p) for p in dto.positions],
    )


def _allocation_entry_to_native(dto: AllocationEntryDTO) -> AllocationEntry:
    return AllocationEntry(
        AllocationNodeId(dto.child_id),
        Weight(dto.weight, dto.scale),
    )


def _allocation_group_to_native(dto: AllocationGroupDTO) -> AllocationGroup:
    return AllocationGroup(
        AllocationNodeId(dto.parent_id),
        [_allocation_entry_to_native(e) for e in dto.entries],
    )


def _evidence_to_native(dto: EvidenceRefDTO) -> EvidenceRef:
    obs_id = (
        ObservationId(dto.observation_id) if dto.observation_id is not None else None
    )
    return EvidenceRef(
        EventId(dto.event_id),
        BiTemporalStamp(
            Timestamp(dto.stamp.effective_at),
            Timestamp(dto.stamp.known_at),
        ),
        obs_id,
    )


def _evidence_from_native(native: EvidenceRef) -> EvidenceRefDTO:
    return EvidenceRefDTO(
        event_id=native.event_id.value,
        observation_id=(
            native.observation_id.value if native.observation_id is not None else None
        ),
        stamp=BiTemporalStampDTO(
            effective_at=native.stamp.effective_at.to_rfc3339(),
            known_at=native.stamp.known_at.to_rfc3339(),
        ),
    )
