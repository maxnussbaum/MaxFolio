"""Offline/synthetic read-only shadow adapter for Public (M08a, Q107-Q110).

Enforces read_only=True and shadow environment unconditionally.
No live credentials, network calls, or order generation are permitted before M23a.
"""

from __future__ import annotations

from .alpaca import LiveProviderDisabledError, ProviderDescriptor

PROVIDER_ID = "public_shadow_v1"


def assert_offline_shadow_only(
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    base_url: str | None = None,
    allow_network: bool = False,
) -> None:
    """Fail closed if any live credential, URL, or network call is requested."""
    if api_key or api_secret or allow_network:
        raise LiveProviderDisabledError(
            "Public live/network access is disabled before M23a; offline shadow mode only."
        )
    if base_url and not base_url.startswith("offline://"):
        raise LiveProviderDisabledError(
            f"Non-offline base_url {base_url!r} rejected; only 'offline://' synthetic URLs are allowed."
        )


def get_provider_descriptor() -> ProviderDescriptor:
    return ProviderDescriptor(
        provider_id=PROVIDER_ID,
        template_version="1.0.0",
        display_name="Public Shadow (Read-Only Synthetic)",
        adapter_kind="synthetic_shadow",
        read_only=True,
        supports_live_credentials=False,
        allowed_environments=["shadow"],
        supported_import_formats=["csv", "xlsx", "json", "ofx"],
        summary=(
            "Read-only shadow adapter backed by public_shadow_v1 template. "
            "Aggregates synthetic holdings without generating executable orders."
        ),
    )


def fetch_synthetic_shadow_snapshot(
    account_id: str,
    *,
    api_key: str | None = None,
    api_secret: str | None = None,
    base_url: str | None = None,
    allow_network: bool = False,
) -> dict[str, object]:
    """Return a deterministic read-only synthetic shadow snapshot."""
    assert_offline_shadow_only(
        api_key=api_key,
        api_secret=api_secret,
        base_url=base_url,
        allow_network=allow_network,
    )
    return {
        "account_id": account_id,
        "provider_id": PROVIDER_ID,
        "environment": "shadow",
        "read_only": True,
        "base_currency": "USD",
        "cash": "250.00",
        "positions": [
            {
                "symbol": "BOND_CORE",
                "quantity": "20",
                "market_value": "2000.00",
                "currency": "USD",
            }
        ],
        "is_synthetic": True,
    }
