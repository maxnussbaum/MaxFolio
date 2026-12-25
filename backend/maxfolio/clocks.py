from __future__ import annotations

from collections.abc import Sequence
from typing import Self

from maxfolio_native import BiTemporalStamp, Timestamp, deduplicate_ids
from pydantic import BaseModel, ConfigDict, model_validator


class ReplayClocksDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    event_time: str
    availability_time: str
    processing_time: str

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        object.__setattr__(self, "event_time", Timestamp(self.event_time).to_rfc3339())
        object.__setattr__(
            self, "availability_time", Timestamp(self.availability_time).to_rfc3339()
        )
        object.__setattr__(
            self, "processing_time", Timestamp(self.processing_time).to_rfc3339()
        )
        return self


class BiTemporalStampDTO(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid", strict=True)

    effective_at: str
    known_at: str

    @model_validator(mode="after")
    def _validate_and_canonicalize(self) -> Self:
        object.__setattr__(
            self, "effective_at", Timestamp(self.effective_at).to_rfc3339()
        )
        object.__setattr__(self, "known_at", Timestamp(self.known_at).to_rfc3339())
        return self

    def is_available_at(self, as_of: str) -> bool:
        stamp = BiTemporalStamp(Timestamp(self.effective_at), Timestamp(self.known_at))
        return stamp.is_available_at(Timestamp(as_of))


def deduplicate_event_ids(ids: Sequence[str]) -> list[str]:
    return deduplicate_ids(list(ids))
