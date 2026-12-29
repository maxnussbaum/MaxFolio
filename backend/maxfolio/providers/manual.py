"""Manual and direct-file import provider descriptor (M08a, Q116-Q118).

Zero network access, read-only by default, direct file ingestion only (CSV, XLSX, JSON, OFX).
"""

from __future__ import annotations

from .alpaca import ProviderDescriptor

PROVIDER_ID = "manual_direct_v1"
SUPPORTED_FORMATS: tuple[str, ...] = ("csv", "xlsx", "json", "ofx")


def get_provider_descriptor() -> ProviderDescriptor:
    return ProviderDescriptor(
        provider_id=PROVIDER_ID,
        template_version="1.0.0",
        display_name="Manual / Direct File Import (Read-Only)",
        adapter_kind="manual_direct",
        read_only=True,
        supports_live_credentials=False,
        allowed_environments=["shadow", "simulated", "research"],
        supported_import_formats=list(SUPPORTED_FORMATS),
        summary=(
            "Direct-only manual account tracking with CSV, XLSX, JSON, and OFX import preview "
            "and deduplication. Read-only by default with zero order execution authority."
        ),
    )


def list_provider_descriptors() -> list[ProviderDescriptor]:
    from . import alpaca, public

    return [
        get_provider_descriptor(),
        alpaca.get_provider_descriptor(),
        public.get_provider_descriptor(),
    ]
