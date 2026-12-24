import os
from datetime import datetime
from typing import Literal
from uuid import UUID

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict
from starlette.middleware.trustedhost import TrustedHostMiddleware

from .db import lookup


def validate_profile(value: str) -> None:
    if value not in ("local", "test"):
        raise ValueError("Only local and test profiles are available")


validate_profile(os.getenv("MAXFOLIO_PROFILE", "local"))
app: FastAPI = FastAPI(title="Maxfolio", version="0.1.0")
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)


class Status(BaseModel):
    model_config = ConfigDict(frozen=True)
    version: str
    execution: Literal["disabled"]


class Check(BaseModel):
    id: UUID
    created_at: datetime


@app.get("/api/v1/status", operation_id="getStatus")
def status() -> Status:
    return Status(version=app.version, execution="disabled")


@app.get("/api/v1/checks/{key}", operation_id="getVerification")
def verification(key: UUID) -> Check:
    created = lookup(key)
    if created is None:
        raise HTTPException(404, "Unknown verification")
    return Check(id=key, created_at=created)
