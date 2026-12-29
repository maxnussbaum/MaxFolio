"""Offline/synthetic contract adapter for Alpaca Paper (M08a, Q107-Q110).

No live credentials, network calls, or real brokerage access are permitted before M23a.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict


class LiveProviderDisabledError(RuntimeError):
    """Raised when live credentials, URLs, or network flags are passed before M23a."""


class ProviderDescriptor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider_id: str
    template_version: str
    display_name: str
    adapter_kind: Literal["manual_direct", "synthetic_paper", "synthetic_shadow"]
    read_only: bool
    supports_live_credentials: bool
    allowed_environments: list[str]
    supported_import_formats: list[str]
    summary: str


PROVIDER_ID = "alpaca_paper_v1"


def assert_offline_synthetic_only(
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    base_url: str | None = None,
    allow_network: bool = False,
) -> None:
    """Fail closed if any live credential, URL, or network call is requested."""
    if api_key or api_secret or allow_network:
        raise LiveProviderDisabledError(
            "Alpaca live/network access is disabled before M23a; synthetic offline mode only."
        )
    if base_url and not base_url.startswith("offline://"):
        raise LiveProviderDisabledError(
            f"Non-offline base_url {base_url!r} rejected; only 'offline://' synthetic URLs are allowed."
        )


def get_provider_descriptor() -> ProviderDescriptor:
    return ProviderDescriptor(
        provider_id=PROVIDER_ID,
        template_version="1.0.0",
        display_name="Alpaca Paper (Offline Synthetic)",
        adapter_kind="synthetic_paper",
        read_only=False,
        supports_live_credentials=False,
        allowed_environments=["simulated"],
        supported_import_formats=["csv", "xlsx", "json", "ofx"],
        summary=(
            "Offline contract adapter for Alpaca Paper templates. "
            "Rejects live credentials and network calls fail-closed before M23a."
        ),
    )


def fetch_synthetic_account_snapshot(
    account_id: str,
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    base_url: str | None = None,
    allow_network: bool = False,
) -> dict[str, object]:
    """Return a deterministic synthetic account snapshot for offline onboarding previews."""
    assert_offline_synthetic_only(
        api_key=api_key,
        api_secret=api_secret,
        base_url=base_url,
        allow_network=allow_network,
    )
    return {
        "account_id": account_id,
        "provider_id": PROVIDER_ID,
        "environment": "simulated",
        "read_only": False,
        "base_currency": "USD",
        "cash": "5000.00",
        "positions": [
            {
                "symbol": "EQ_CORE",
                "quantity": "10",
                "market_value": "1500.00",
                "currency": "USD",
            }
        ],
        "is_synthetic": True,
    }
