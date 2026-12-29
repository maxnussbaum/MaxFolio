from __future__ import annotations

import pytest
from maxfolio.providers import alpaca, manual, public
from maxfolio.providers.alpaca import LiveProviderDisabledError


def test_alpaca_rejects_live_credentials_and_network() -> None:
    with pytest.raises(LiveProviderDisabledError):
        alpaca.fetch_synthetic_account_snapshot("acct-1", api_key="live-key")
    with pytest.raises(LiveProviderDisabledError):
        alpaca.fetch_synthetic_account_snapshot("acct-1", api_secret="secret")
    with pytest.raises(LiveProviderDisabledError):
        alpaca.fetch_synthetic_account_snapshot("acct-1", allow_network=True)
    with pytest.raises(LiveProviderDisabledError):
        alpaca.fetch_synthetic_account_snapshot(
            "acct-1", base_url="https://api.alpaca.markets"
        )


def test_alpaca_returns_offline_synthetic_snapshot() -> None:
    snap = alpaca.fetch_synthetic_account_snapshot(
        "acct-sim-1", base_url="offline://synthetic"
    )
    assert snap["is_synthetic"] is True
    assert snap["environment"] == "simulated"
    assert snap["provider_id"] == "alpaca_paper_v1"


def test_public_enforces_readonly_shadow_and_rejects_live() -> None:
    desc = public.get_provider_descriptor()
    assert desc.read_only is True
    assert desc.supports_live_credentials is False
    assert desc.allowed_environments == ["shadow"]

    with pytest.raises(LiveProviderDisabledError):
        public.fetch_synthetic_shadow_snapshot("acct-sh-1", api_key="k")
    with pytest.raises(LiveProviderDisabledError):
        public.fetch_synthetic_shadow_snapshot("acct-sh-1", allow_network=True)

    snap = public.fetch_synthetic_shadow_snapshot("acct-sh-1")
    assert snap["read_only"] is True
    assert snap["environment"] == "shadow"


def test_manual_registry_lists_all_three_providers() -> None:
    ids = {p.provider_id for p in manual.list_provider_descriptors()}
    assert ids == {"manual_direct_v1", "alpaca_paper_v1", "public_shadow_v1"}
    m = manual.get_provider_descriptor()
    assert m.read_only is True
    assert set(m.supported_import_formats) == {"csv", "xlsx", "json", "ofx"}
