from __future__ import annotations

from pathlib import Path

import pytest
from hypothesis import given
from hypothesis import strategies as st
from maxfolio.clocks import (
    BiTemporalStampDTO,
    ReplayClocksDTO,
    deduplicate_event_ids,
)
from maxfolio_native import (
    AccountId,
    BiTemporalStamp,
    EventId,
    ObservationId,
    ReplayClocks,
    SleeveId,
    SnapshotId,
    StrategyId,
    Timestamp,
    deduplicate_ids,
)
from pydantic import BaseModel, ValidationError

FIXTURE_PATH = Path(__file__).parent / "fixtures" / "clocks_and_ids.json"

ID_TYPES: tuple[
    type[AccountId]
    | type[SleeveId]
    | type[StrategyId]
    | type[EventId]
    | type[ObservationId]
    | type[SnapshotId],
    ...,
] = (
    AccountId,
    SleeveId,
    StrategyId,
    EventId,
    ObservationId,
    SnapshotId,
)


class ValidTimestampVector(BaseModel):
    input: str
    canonical_utc: str
    unix_nanos: str


class InvalidTimestampVector(BaseModel):
    input: str
    reason: str


class DedupCase(BaseModel):
    input: list[tuple[str, str]]
    expected: list[tuple[str, str]]


class ClocksAndIdsFixtures(BaseModel):
    valid_timestamps: list[ValidTimestampVector]
    invalid_timestamps: list[InvalidTimestampVector]
    valid_ids: list[str]
    invalid_ids: list[str]
    dedup_cases: list[DedupCase]


def _load_fixtures() -> ClocksAndIdsFixtures:
    return ClocksAndIdsFixtures.model_validate_json(
        FIXTURE_PATH.read_text(encoding="utf-8")
    )


FIXTURES = _load_fixtures()


@pytest.mark.parametrize("vector", FIXTURES.valid_timestamps)
def test_native_timestamp_valid_roundtrip(vector: ValidTimestampVector) -> None:
    ts = Timestamp(vector.input)
    expected_nanos = int(vector.unix_nanos)

    assert ts.to_rfc3339() == vector.canonical_utc
    assert ts.as_unix_nanos() == expected_nanos
    assert str(ts) == vector.canonical_utc
    assert vector.canonical_utc in repr(ts)

    from_nanos = Timestamp.from_unix_nanos(expected_nanos)
    assert from_nanos == ts
    assert from_nanos.to_rfc3339() == vector.canonical_utc


@pytest.mark.parametrize("vector", FIXTURES.invalid_timestamps)
def test_native_timestamp_invalid_rejected(vector: InvalidTimestampVector) -> None:
    with pytest.raises(ValueError):
        _ = Timestamp(vector.input)


def test_native_replay_clocks_getters_and_to_dict() -> None:
    event_time = Timestamp("2025-01-15T14:30:00Z")
    availability_time = Timestamp("2025-01-15T14:30:05Z")
    processing_time = Timestamp("2025-01-15T14:30:10Z")

    clocks = ReplayClocks(event_time, availability_time, processing_time)

    assert clocks.event_time == event_time
    assert clocks.availability_time == availability_time
    assert clocks.processing_time == processing_time
    assert clocks.to_dict() == {
        "event_time": event_time.to_rfc3339(),
        "availability_time": availability_time.to_rfc3339(),
        "processing_time": processing_time.to_rfc3339(),
    }


def test_native_bitemporal_stamp_availability() -> None:
    effective_at = Timestamp("2025-01-15T00:00:00Z")
    known_at = Timestamp("2025-01-15T12:00:00Z")
    stamp = BiTemporalStamp(effective_at, known_at)

    assert stamp.effective_at == effective_at
    assert stamp.known_at == known_at
    assert stamp.is_available_at(Timestamp("2025-01-15T11:59:59.999999999Z")) is False
    assert stamp.is_available_at(Timestamp("2025-01-15T12:00:00Z")) is True
    assert stamp.is_available_at(Timestamp("2025-01-15T12:00:00.000000001Z")) is True


@pytest.mark.parametrize("id_cls", ID_TYPES)
def test_native_typed_ids_valid(
    id_cls: type[AccountId]
    | type[SleeveId]
    | type[StrategyId]
    | type[EventId]
    | type[ObservationId]
    | type[SnapshotId],
) -> None:
    for raw in FIXTURES.valid_ids:
        first = id_cls(raw)
        second = id_cls(raw)
        assert first.value == raw
        assert str(first) == raw
        assert raw in repr(first)
        assert first == second

    if len(FIXTURES.valid_ids) >= 2:
        assert id_cls(FIXTURES.valid_ids[0]) != id_cls(FIXTURES.valid_ids[1])


@pytest.mark.parametrize("id_cls", ID_TYPES)
@pytest.mark.parametrize("bad_id", FIXTURES.invalid_ids)
def test_native_typed_ids_invalid_rejected(
    id_cls: type[AccountId]
    | type[SleeveId]
    | type[StrategyId]
    | type[EventId]
    | type[ObservationId]
    | type[SnapshotId],
    bad_id: str,
) -> None:
    with pytest.raises(ValueError):
        _ = id_cls(bad_id)


@pytest.mark.parametrize("case", FIXTURES.dedup_cases)
def test_native_deduplicate_ids(case: DedupCase) -> None:
    assert deduplicate_ids([pair[0] for pair in case.input]) == [
        pair[0] for pair in case.expected
    ]


@pytest.mark.parametrize("bad_id", FIXTURES.invalid_ids)
def test_native_deduplicate_ids_rejects_invalid(bad_id: str) -> None:
    with pytest.raises(ValueError):
        _ = deduplicate_ids([bad_id])


@pytest.mark.parametrize("vector", FIXTURES.valid_timestamps)
def test_replay_clocks_dto_canonicalizes_and_roundtrips(
    vector: ValidTimestampVector,
) -> None:
    dto = ReplayClocksDTO(
        event_time=vector.input,
        availability_time=vector.input,
        processing_time=vector.input,
    )
    assert dto.event_time == vector.canonical_utc
    assert dto.availability_time == vector.canonical_utc
    assert dto.processing_time == vector.canonical_utc

    reparsed = ReplayClocksDTO.model_validate_json(dto.model_dump_json())
    assert reparsed == dto


def test_replay_clocks_dto_strict_frozen_and_forbid_extra() -> None:
    dto = ReplayClocksDTO(
        event_time="2025-01-15T14:30:00Z",
        availability_time="2025-01-15T14:30:05Z",
        processing_time="2025-01-15T14:30:10Z",
    )
    field_name = "event_time"
    with pytest.raises(ValidationError):
        setattr(dto, field_name, "2025-01-16T00:00:00Z")

    with pytest.raises(ValidationError):
        _ = ReplayClocksDTO.model_validate(
            {
                "event_time": "2025-01-15T14:30:00Z",
                "availability_time": "2025-01-15T14:30:05Z",
                "processing_time": "2025-01-15T14:30:10Z",
                "extra_field": "nope",
            }
        )

    with pytest.raises(ValidationError):
        _ = ReplayClocksDTO.model_validate_json(
            '{"event_time": 1736951400, '
            '"availability_time": "2025-01-15T14:30:05Z", '
            '"processing_time": "2025-01-15T14:30:10Z"}'
        )


@pytest.mark.parametrize("vector", FIXTURES.invalid_timestamps)
def test_replay_clocks_dto_rejects_invalid_timestamp(
    vector: InvalidTimestampVector,
) -> None:
    with pytest.raises(ValidationError):
        _ = ReplayClocksDTO(
            event_time=vector.input,
            availability_time="2025-01-15T14:30:05Z",
            processing_time="2025-01-15T14:30:10Z",
        )


def test_bitemporal_stamp_dto_availability_and_validation() -> None:
    stamp = BiTemporalStampDTO(
        effective_at="2025-01-15T00:00:00+00:00",
        known_at="2025-01-15T14:00:00+02:00",
    )
    assert stamp.effective_at == "2025-01-15T00:00:00Z"
    assert stamp.known_at == "2025-01-15T12:00:00Z"

    reparsed = BiTemporalStampDTO.model_validate_json(stamp.model_dump_json())
    assert reparsed == stamp

    assert stamp.is_available_at("2025-01-15T11:59:59Z") is False
    assert stamp.is_available_at("2025-01-15T12:00:00Z") is True
    assert stamp.is_available_at("2025-01-15T12:00:01Z") is True

    with pytest.raises(ValueError):
        _ = stamp.is_available_at("2025-01-15T12:00:00")

    with pytest.raises(ValidationError):
        _ = BiTemporalStampDTO.model_validate(
            {
                "effective_at": "2025-01-15T00:00:00Z",
                "known_at": "2025-01-15T12:00:00Z",
                "extra": True,
            }
        )


@pytest.mark.parametrize("case", FIXTURES.dedup_cases)
def test_deduplicate_event_ids_dto(case: DedupCase) -> None:
    assert deduplicate_event_ids([pair[0] for pair in case.input]) == [
        pair[0] for pair in case.expected
    ]


@pytest.mark.parametrize("bad_id", FIXTURES.invalid_ids)
def test_deduplicate_event_ids_rejects_invalid(bad_id: str) -> None:
    with pytest.raises(ValueError):
        _ = deduplicate_event_ids([bad_id])


@given(
    availability_nanos=st.integers(
        min_value=1_577_836_800_000_000_000,  # 2020-01-01T00:00:00Z
        max_value=1_893_456_000_000_000_000,  # 2030-01-01T00:00:00Z
    ),
    base_offsets=st.lists(
        st.integers(min_value=-86_400_000_000_000, max_value=86_400_000_000_000),
        max_size=20,
    ),
    future_offsets=st.lists(
        st.integers(min_value=1, max_value=86_400_000_000_000),
        max_size=20,
    ),
)
def test_future_perturbation_invariance(
    availability_nanos: int,
    base_offsets: list[int],
    future_offsets: list[int],
) -> None:
    availability = Timestamp.from_unix_nanos(availability_nanos).to_rfc3339()

    base_stamps = [
        BiTemporalStampDTO(
            effective_at=Timestamp.from_unix_nanos(
                availability_nanos - 3_600_000_000_000
            ).to_rfc3339(),
            known_at=Timestamp.from_unix_nanos(
                availability_nanos + offset
            ).to_rfc3339(),
        )
        for offset in base_offsets
    ]
    future_stamps = [
        BiTemporalStampDTO(
            effective_at=Timestamp.from_unix_nanos(
                availability_nanos - 3_600_000_000_000
            ).to_rfc3339(),
            known_at=Timestamp.from_unix_nanos(
                availability_nanos + offset
            ).to_rfc3339(),
        )
        for offset in future_offsets
    ]

    filtered_base = [s for s in base_stamps if s.is_available_at(availability)]
    filtered_perturbed = [
        s for s in (*base_stamps, *future_stamps) if s.is_available_at(availability)
    ]

    assert filtered_perturbed == filtered_base
