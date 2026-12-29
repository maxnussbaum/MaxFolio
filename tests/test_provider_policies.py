from __future__ import annotations

import json
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from maxfolio.accounts import (
    AccountCreateRequest,
    HouseholdOwnerCreateRequest,
    create_account,
    create_household_owner,
)
from maxfolio.db import Base
from maxfolio.providers import policy
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


@pytest.fixture()
def db_session() -> Iterator[Session]:
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    with Session(eng) as session:
        yield session


def _seed_alpaca_account(db: Session) -> str:
    owner = create_household_owner(
        db,
        HouseholdOwnerCreateRequest(
            owner_id="owner-primary",
            display_label="Primary Operator",
            relationship="self",
            visibility="visible",
            is_primary=True,
        ),
    )
    acct = create_account(
        db,
        AccountCreateRequest(
            account_id="acct-alpaca-sim-1",
            owner_id=owner.owner_id,
            provider_id="alpaca_paper_v1",
            label="Paper Core",
            tax_type_id="taxable_individual",
            permission_level="paper_simulation",
            environment="simulated",
            base_currency="USD",
        ),
    )
    return acct.account_id


def test_load_provider_template_pack_and_hash() -> None:
    pack = policy.load_provider_template_pack()
    assert pack.pack_id == "provider_templates_v1"
    assert pack.is_synthetic is True
    assert len(pack.content_hash) == 64
    by_id = {p.provider_id: p for p in pack.providers}
    assert set(by_id.keys()) == {
        "manual_direct_v1",
        "alpaca_paper_v1",
        "public_shadow_v1",
    }
    assert by_id["alpaca_paper_v1"].requests_per_minute == 60
    assert by_id["alpaca_paper_v1"].critical_reserve == 15
    assert by_id["public_shadow_v1"].requests_per_minute == 20
    assert by_id["public_shadow_v1"].critical_reserve == 5
    assert by_id["manual_direct_v1"].requests_per_minute == 0
    for tpl in pack.providers:
        assert "bank_transfer" not in tpl.granted_operations
        assert "deposit" not in tpl.granted_operations
        assert "withdraw" not in tpl.granted_operations
        assert "margin_borrow" not in tpl.granted_operations


def test_sanitize_source_record_strips_secrets_and_unknown_keys() -> None:
    raw: dict[str, object] = {
        "symbol": "VTI",
        "quantity": "10.50",
        "designation": "PROTECTED",
        "api_secret": "super-secret",
        "account_number": "123456789",
        "authorization": "Bearer xyz",
        "unknown_field": "drop-me",
        "is_synthetic": True,
    }
    clean = policy.sanitize_source_record(raw)
    assert clean.record["symbol"] == "VTI"
    assert clean.record["quantity"] == "10.50"
    assert clean.record["designation"] == "protected"
    assert "api_secret" not in clean.record
    assert "account_number" not in clean.record
    assert "authorization" not in clean.record
    assert "unknown_field" not in clean.record
    assert set(clean.stripped_keys) == {
        "account_number",
        "api_secret",
        "authorization",
        "unknown_field",
    }
    assert len(clean.content_hash) == 64


def test_contract_fixtures_replay_all_pass() -> None:
    report = policy.replay_contract_fixtures()
    assert report.total >= 15
    failed = [o for o in report.outcomes if not o.passed]
    assert report.all_passed, f"failed scenarios: {failed}"
    assert report.failed == 0
    assert report.passed == report.total


def test_unpinned_account_refused_until_explicit_pin_with_replay_gate(
    db_session: Session,
) -> None:
    account_id = _seed_alpaca_account(db_session)
    assert policy.get_adapter_pin(db_session, account_id) is None

    # Evaluating before pinning fails closed with pin_missing.
    ev_unpinned = policy.evaluate_account_provider_policy(
        db_session,
        account_id,
        policy.ProviderPolicyEvaluateRequest(
            operation="submit_order",
            decision_type="rebalance",
            lots_age_s=10,
        ),
    )
    assert ev_unpinned.allowed is False
    assert "pin_missing" in ev_unpinned.refusal_codes
    assert ev_unpinned.manual_fallback_guidance is not None

    # Pinning succeeds because server-side contract fixture replay passes.
    pin = policy.set_adapter_pin(
        db_session,
        account_id,
        policy.AdapterPinRequest(pinned_by="operator"),
    )
    assert pin.pinned_version == "1.0.0"
    assert len(pin.fixture_replay_hash) == 64

    # Now the valid evaluation passes and persists.
    ev_ok = policy.evaluate_account_provider_policy(
        db_session,
        account_id,
        policy.ProviderPolicyEvaluateRequest(
            operation="submit_order",
            decision_type="rebalance",
            lots_age_s=10,
            balance_buckets=policy.BalanceBucketsInput(
                settled_cash="5000.00",
                open_order_reserved="250.00",
                cash_reserve="500.00",
            ),
            raw_source_record={"symbol": "VTI", "api_key": "should-strip"},
        ),
    )
    assert ev_ok.allowed is True
    assert ev_ok.spendable_cash == "4250.00"
    assert ev_ok.sanitized_payload_hash is not None

    history = policy.list_policy_evaluations(db_session, account_id)
    assert len(history) == 2


def test_set_adapter_pin_blocks_when_fixture_replay_fails(
    db_session: Session, tmp_path: Path
) -> None:
    account_id = _seed_alpaca_account(db_session)
    broken_fixture = tmp_path / "broken_fixtures.json"
    broken_fixture.write_text(
        json.dumps(
            {
                "schema_version": "1.0",
                "fixture_pack_id": "broken_v1",
                "scenarios": [
                    {
                        "scenario_id": "impossible_bank_transfer",
                        "provider_id": "alpaca_paper_v1",
                        "template_version": "1.0.0",
                        "pinned_version": "1.0.0",
                        "account_read_only": False,
                        "account_environment": "simulated",
                        "requested_environment": "simulated",
                        "operation": "bank_transfer",
                        "revoked_operations": [],
                        "decision_type": "rebalance",
                        "lots_age_s": 0,
                        "rate_limit_used": 0,
                        "priority": "normal",
                        "provider_outage": False,
                        "expect_allowed": True,
                        "expect_stale_analytics": False,
                        "expect_refusal_codes": [],
                    }
                ],
            }
        ),
        encoding="utf-8",
    )
    with pytest.raises(policy.ProviderPolicyValidationError, match="replay failed"):
        policy.set_adapter_pin(
            db_session,
            account_id,
            policy.AdapterPinRequest(),
            fixtures_path=broken_fixture,
        )
    assert policy.get_adapter_pin(db_session, account_id) is None


def test_health_state_revocation_stale_lots_and_rate_limit(
    db_session: Session,
) -> None:
    account_id = _seed_alpaca_account(db_session)
    now = datetime(2026, 12, 29, 12, 0, 0, tzinfo=UTC)
    policy.set_adapter_pin(db_session, account_id, policy.AdapterPinRequest(), now=now)

    health = policy.update_account_provider_health(
        db_session,
        account_id,
        policy.ProviderHealthUpdateRequest(
            outage_active=False,
            last_lots_as_of=(now - timedelta(minutes=20)).isoformat(),
            revoked_operations=["submit_order"],
            rate_limit_used=45,
        ),
        now=now,
    )
    assert health.stale_analytics is True
    assert health.revoked_operations == ["submit_order"]
    assert health.rate_limit_used == 45

    ev = policy.evaluate_account_provider_policy(
        db_session,
        account_id,
        policy.ProviderPolicyEvaluateRequest(
            operation="submit_order",
            decision_type="rebalance",
            priority="normal",
        ),
        now=now,
    )
    assert ev.allowed is False
    assert ev.stale_analytics is True
    assert "permission_revoked" in ev.refusal_codes
    assert "stale_lots" in ev.refusal_codes
    assert "rate_limit_reserve_exhausted" in ev.refusal_codes


def test_set_adapter_pin_rejects_mismatched_provider_id(
    db_session: Session,
) -> None:
    account_id = _seed_alpaca_account(db_session)
    with pytest.raises(policy.ProviderPolicyValidationError, match="does not match"):
        policy.set_adapter_pin(
            db_session,
            account_id,
            policy.AdapterPinRequest(
                provider_id="manual_direct_v1", pinned_by="operator"
            ),
        )


def test_malformed_template_pack_and_fixture_fail_closed(tmp_path: Path) -> None:
    bad_toml = tmp_path / "bad.toml"
    bad_toml.write_text("schema_version = [unclosed", encoding="utf-8")
    with pytest.raises(policy.ProviderPolicyValidationError, match="invalid provider"):
        policy.load_provider_template_pack(bad_toml)

    missing_toml = tmp_path / "missing.toml"
    missing_toml.write_text('schema_version = "1.0"\n', encoding="utf-8")
    with pytest.raises(policy.ProviderPolicyValidationError, match="missing required"):
        policy.load_provider_template_pack(missing_toml)

    bad_fixture = tmp_path / "bad_fixture.json"
    bad_fixture.write_text(json.dumps({"scenarios": [{}]}), encoding="utf-8")
    with pytest.raises(policy.ProviderPolicyValidationError, match="missing required"):
        policy.replay_contract_fixtures(fixtures_path=bad_fixture)

    with pytest.raises(policy.ProviderPolicyValidationError, match="cannot read"):
        policy.load_provider_template_pack(tmp_path / "missing_pack.toml")
    with pytest.raises(policy.ProviderPolicyValidationError, match="cannot read"):
        policy.replay_contract_fixtures(fixtures_path=tmp_path / "missing_fix.json")

    sanitized = policy.sanitize_source_record(
        {"schema_version": "0.9", "symbol": "EQ_CORE"},
        schema_version="1.0",
    )
    assert sanitized.record["schema_version"] == "1.0"
    assert "schema_version" in sanitized.stripped_keys
