from __future__ import annotations

import json
from pathlib import Path
from typing import Literal

import pytest
from hypothesis import given
from hypothesis import strategies as st
from maxfolio.clocks import BiTemporalStampDTO, ReplayClocksDTO
from maxfolio.snapshot import (
    AccountSnapshotDTO,
    AllocationEntryDTO,
    AllocationGroupDTO,
    EvidenceRefDTO,
    PortfolioSnapshotDTO,
    PositionDTO,
    WeightDTO,
)
from maxfolio.units import MoneyDTO, QuantityDTO
from maxfolio_native import Timestamp
from pydantic import BaseModel, ConfigDict, ValidationError

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "portfolio_snapshot.json"

SignPolicy = Literal["long_only", "allow_signed"]


class ValidWeightVector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw: str
    scale: int
    canonical: str


class InvalidWeightVector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    raw: str
    scale: int
    reason: str


class WeightEntryFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    child_id: str
    weight: str
    scale: int


class ValidWeightGroupVector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    parent_id: str
    entries: list[WeightEntryFixture]


class InvalidWeightGroupVector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    parent_id: str
    entries: list[WeightEntryFixture]
    reason: str


class MoneyFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    amount: str
    currency: str
    scale: int


class QuantityFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    value: str
    scale: int


class ClocksFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_time: str
    availability_time: str
    processing_time: str


class StampFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    effective_at: str
    known_at: str


class PositionFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    instrument_id: str
    quantity: QuantityFixture
    market_value: MoneyFixture


class AccountFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    account_id: str
    cash: MoneyFixture
    positions: list[PositionFixture]


class EvidenceFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    event_id: str
    observation_id: str | None
    stamp: StampFixture


class SnapshotPayloadFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")

    snapshot_id: str
    base_currency: str
    clocks: ClocksFixture
    sign_policy: str
    accounts: list[AccountFixture]
    allocation_groups: list[ValidWeightGroupVector]
    evidence: list[EvidenceFixture]


class ValidSnapshotVector(SnapshotPayloadFixture):
    name: str
    expected_evidence_count: int


class InvalidSnapshotVector(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str
    reason: str
    snapshot: SnapshotPayloadFixture


class PortfolioSnapshotFixtures(BaseModel):
    model_config = ConfigDict(extra="forbid")

    valid_weights: list[ValidWeightVector]
    invalid_weights: list[InvalidWeightVector]
    valid_weight_groups: list[ValidWeightGroupVector]
    invalid_weight_groups: list[InvalidWeightGroupVector]
    valid_snapshots: list[ValidSnapshotVector]
    invalid_snapshots: list[InvalidSnapshotVector]


def _load_fixtures() -> PortfolioSnapshotFixtures:
    return PortfolioSnapshotFixtures.model_validate_json(
        FIXTURE_PATH.read_text(encoding="utf-8")
    )


FIXTURES = _load_fixtures()


@pytest.mark.parametrize("vector", FIXTURES.valid_weights)
def test_weight_dto_valid_canonicalizes_and_roundtrips(
    vector: ValidWeightVector,
) -> None:
    dto = WeightDTO(value=vector.raw, scale=vector.scale)
    assert dto.value == vector.canonical
    assert dto.scale == vector.scale

    reparsed = WeightDTO.model_validate_json(dto.model_dump_json())
    assert reparsed == dto


@pytest.mark.parametrize("vector", FIXTURES.invalid_weights)
def test_weight_dto_invalid_rejected(vector: InvalidWeightVector) -> None:
    with pytest.raises((ValidationError, ValueError)):
        _ = WeightDTO(value=vector.raw, scale=vector.scale)


def test_weight_dto_strict_frozen_and_forbid_extra() -> None:
    dto = WeightDTO(value="0.5000", scale=4)
    field_name = "value"
    with pytest.raises(ValidationError):
        setattr(dto, field_name, "0.2500")

    with pytest.raises(ValidationError):
        _ = WeightDTO.model_validate({"value": "0.5000", "scale": 4, "extra": True})


@pytest.mark.parametrize("group", FIXTURES.valid_weight_groups)
def test_allocation_group_dto_valid(group: ValidWeightGroupVector) -> None:
    dto = AllocationGroupDTO.model_validate_json(group.model_dump_json())
    assert dto.parent_id == group.parent_id
    assert len(dto.entries) == len(group.entries)
    for parsed_entry, raw_entry in zip(dto.entries, group.entries, strict=True):
        assert isinstance(parsed_entry, AllocationEntryDTO)
        assert parsed_entry.child_id == raw_entry.child_id
        assert parsed_entry.scale == raw_entry.scale

    reparsed = AllocationGroupDTO.model_validate_json(dto.model_dump_json())
    assert reparsed == dto


def _invalid_group_id(group: InvalidWeightGroupVector) -> str:
    return group.name


def _valid_snapshot_id(vector: ValidSnapshotVector) -> str:
    return vector.name


def _invalid_snapshot_id(vector: InvalidSnapshotVector) -> str:
    return vector.name


@pytest.mark.parametrize("group", FIXTURES.invalid_weight_groups, ids=_invalid_group_id)
def test_allocation_group_dto_invalid_rejected(
    group: InvalidWeightGroupVector,
) -> None:
    payload = group.model_dump(exclude={"name", "reason"})
    with pytest.raises((ValidationError, ValueError)):
        _ = AllocationGroupDTO.model_validate_json(json.dumps(payload))


@pytest.mark.parametrize("vector", FIXTURES.valid_snapshots, ids=_valid_snapshot_id)
def test_portfolio_snapshot_dto_valid_and_immutable(
    vector: ValidSnapshotVector,
) -> None:
    payload = vector.model_dump(exclude={"name", "expected_evidence_count"})
    snap = PortfolioSnapshotDTO.model_validate_json(json.dumps(payload))

    assert snap.snapshot_id == vector.snapshot_id
    assert snap.base_currency == vector.base_currency
    assert isinstance(snap.clocks, ReplayClocksDTO)
    assert snap.sign_policy == vector.sign_policy
    assert len(snap.evidence) == vector.expected_evidence_count
    assert len(snap.accounts) == len(vector.accounts)
    for account in snap.accounts:
        assert isinstance(account, AccountSnapshotDTO)
        assert isinstance(account.cash, MoneyDTO)
        for position in account.positions:
            assert isinstance(position, PositionDTO)
            assert isinstance(position.quantity, QuantityDTO)
            assert isinstance(position.market_value, MoneyDTO)
    for evidence in snap.evidence:
        assert isinstance(evidence, EvidenceRefDTO)
        assert isinstance(evidence.stamp, BiTemporalStampDTO)

    reparsed = PortfolioSnapshotDTO.model_validate_json(snap.model_dump_json())
    assert reparsed == snap

    field_name = "base_currency"
    with pytest.raises(ValidationError):
        setattr(snap, field_name, "EUR")


@pytest.mark.parametrize("vector", FIXTURES.invalid_snapshots, ids=_invalid_snapshot_id)
def test_portfolio_snapshot_dto_invalid_rejected(
    vector: InvalidSnapshotVector,
) -> None:
    with pytest.raises((ValidationError, ValueError)):
        _ = PortfolioSnapshotDTO.model_validate_json(vector.snapshot.model_dump_json())


@given(
    availability_nanos=st.integers(
        min_value=1_577_836_800_000_000_000,  # 2020-01-01T00:00:00Z
        max_value=1_893_456_000_000_000_000,  # 2030-01-01T00:00:00Z
    ),
    future_offset_nanos=st.integers(min_value=1, max_value=86_400_000_000_000),
)
def test_future_evidence_known_at_rejected(
    availability_nanos: int,
    future_offset_nanos: int,
) -> None:
    event_time = Timestamp.from_unix_nanos(
        availability_nanos - 1_000_000_000
    ).to_rfc3339()
    availability_time = Timestamp.from_unix_nanos(availability_nanos).to_rfc3339()
    processing_time = Timestamp.from_unix_nanos(
        availability_nanos + 1_000_000_000
    ).to_rfc3339()
    known_at = Timestamp.from_unix_nanos(
        availability_nanos + future_offset_nanos
    ).to_rfc3339()

    payload: dict[str, object] = {
        "snapshot_id": "snap-future-001",
        "base_currency": "USD",
        "clocks": {
            "event_time": event_time,
            "availability_time": availability_time,
            "processing_time": processing_time,
        },
        "sign_policy": "long_only",
        "accounts": [
            {
                "account_id": "acct-001",
                "cash": {"amount": "1000.00", "currency": "USD", "scale": 2},
                "positions": [],
            }
        ],
        "allocation_groups": [],
        "evidence": [
            {
                "event_id": "evt-future-001",
                "observation_id": None,
                "stamp": {
                    "effective_at": event_time,
                    "known_at": known_at,
                },
            }
        ],
    }

    with pytest.raises((ValidationError, ValueError)):
        _ = PortfolioSnapshotDTO.model_validate_json(json.dumps(payload))
