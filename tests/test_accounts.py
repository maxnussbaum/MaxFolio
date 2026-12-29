from __future__ import annotations

from datetime import UTC, datetime

import pytest
from maxfolio.accounts import (
    AccountCreateRequest,
    AccountEligibilityCheckRequest,
    AccountGroupCreateRequest,
    AccountValidationError,
    AggregateAccountsRequest,
    CashBalanceItem,
    HouseholdOwnerCreateRequest,
    OnboardingDraftCreateRequest,
    OnboardingDraftUpdateRequest,
    PositionUpsertRequest,
    aggregate_accounts,
    check_account_order_eligibility,
    complete_onboarding_draft,
    create_account,
    create_account_group,
    create_household_owner,
    create_onboarding_draft,
    list_household_owners,
    list_onboarding_drafts,
    load_tax_type_pack,
    update_onboarding_draft,
    upsert_position,
)
from maxfolio.db import Base
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

_FIXED_NOW = datetime(2026, 1, 15, 16, 0, tzinfo=UTC)


def _make_session() -> Session:
    eng = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(eng)
    return Session(eng)


def test_tax_type_pack_loads_with_content_hash() -> None:
    pack = load_tax_type_pack()
    assert pack.pack_id == "account_types_v1"
    assert pack.is_synthetic is True
    assert len(pack.content_hash) == 64
    ids = {t.tax_type_id for t in pack.tax_types}
    assert {"taxable_individual", "401k", "manual_tracking"} <= ids


def test_owner_visibility_masking_and_group_readonly_constraint() -> None:
    session = _make_session()
    create_household_owner(
        session,
        HouseholdOwnerCreateRequest(
            owner_id="owner-a",
            display_label="Household Member A",
            visibility="masked",
        ),
        now=_FIXED_NOW,
    )
    owners = list_household_owners(session)
    assert owners[0].display_label == "••••"

    create_account_group(
        session,
        AccountGroupCreateRequest(
            group_id="grp-ro",
            name="External Read-Only",
            read_only_constraint=True,
            default_environment="shadow",
        ),
        now=_FIXED_NOW,
    )

    with pytest.raises(AccountValidationError, match="read_only_constraint"):
        create_account(
            session,
            AccountCreateRequest(
                account_id="acct-bad",
                owner_id="owner-a",
                group_id="grp-ro",
                provider_id="alpaca_paper_v1",
                label="Disallowed Sim",
                tax_type_id="taxable_individual",
                permission_level="paper_simulation",
                environment="simulated",
            ),
            now=_FIXED_NOW,
        )


def test_onboarding_draft_resume_and_hash_mismatch_rejected() -> None:
    session = _make_session()
    draft = create_onboarding_draft(
        session,
        OnboardingDraftCreateRequest(
            schema_id="account_onboarding",
            current_step_id="identity",
            completed_step_ids=[],
            draft_values={"account_label": "Draft A"},
        ),
        now=_FIXED_NOW,
    )
    assert draft.status == "in_progress"

    with pytest.raises(AccountValidationError, match="schema_content_hash"):
        update_onboarding_draft(
            session,
            draft.draft_id,
            OnboardingDraftUpdateRequest(
                schema_content_hash="0" * 64,
                current_step_id="mode",
                completed_step_ids=["identity"],
                draft_values={"account_label": "Draft A"},
            ),
            now=_FIXED_NOW,
        )

    updated = update_onboarding_draft(
        session,
        draft.draft_id,
        OnboardingDraftUpdateRequest(
            schema_content_hash=draft.schema_content_hash,
            current_step_id="mode",
            completed_step_ids=["identity"],
            draft_values={"account_label": "Draft A", "account_mode": "read_only"},
        ),
        now=_FIXED_NOW,
    )
    assert updated.current_step_id == "mode"
    assert updated.completed_step_ids == ["identity"]

    completed = complete_onboarding_draft(session, draft.draft_id, now=_FIXED_NOW)
    assert completed.status == "completed"
    assert len(list_onboarding_drafts(session)) == 1


def test_aggregate_readonly_account_emits_zero_orders_and_eligibility_rejects() -> None:
    session = _make_session()
    create_household_owner(
        session,
        HouseholdOwnerCreateRequest(
            owner_id="owner-1", display_label="Primary Operator", is_primary=True
        ),
        now=_FIXED_NOW,
    )
    create_account(
        session,
        AccountCreateRequest(
            account_id="acct-ro-ext",
            owner_id="owner-1",
            provider_id="public_shadow_v1",
            label="External Shadow",
            tax_type_id="401k",
            permission_level="read_only",
            environment="shadow",
            history_completeness="partial",
        ),
        now=_FIXED_NOW,
    )
    upsert_position(
        session,
        "acct-ro-ext",
        PositionUpsertRequest(
            symbol="EQ_CORE",
            quantity="10",
            market_value="1500.00",
            currency="USD",
            as_of_date="2026-01-15",
        ),
        now=_FIXED_NOW,
    )

    agg = aggregate_accounts(
        session,
        AggregateAccountsRequest(
            account_ids=["acct-ro-ext"],
            base_currency="USD",
            cash_balances=[
                CashBalanceItem(
                    account_id="acct-ro-ext", amount="250.00", currency="USD"
                )
            ],
        ),
    )
    assert agg.total_positions_value == "1500.00"
    assert agg.total_cash_value == "250.00"
    assert agg.total_value == "1750.00"
    assert agg.excluded_from_orders == ["acct-ro-ext"]
    assert agg.eligible_for_orders == []
    assert agg.proposed_orders_count == 0
    assert agg.completeness_warnings

    chk = check_account_order_eligibility(
        session,
        "acct-ro-ext",
        AccountEligibilityCheckRequest(
            symbol="EQ_CORE",
            quantity="1",
            expected_price="150",
            execution_mode="live_shadow",
        ),
        now=_FIXED_NOW,
    )
    assert chk.eligible is False
    assert chk.manual_fallback_guidance is not None


def test_create_account_rejects_disallowed_environment_and_upsert_rejects_invalid_decimal() -> (
    None
):
    session = _make_session()
    create_household_owner(
        session,
        HouseholdOwnerCreateRequest(
            owner_id="owner-1", display_label="Primary Operator", is_primary=True
        ),
        now=_FIXED_NOW,
    )
    with pytest.raises(AccountValidationError, match="not allowed for provider"):
        create_account(
            session,
            AccountCreateRequest(
                account_id="acct-live-bad",
                owner_id="owner-1",
                provider_id="alpaca_paper_v1",
                label="Bad Live Env",
                tax_type_id="taxable_individual",
                permission_level="paper_simulation",
                environment="live",
            ),
            now=_FIXED_NOW,
        )

    create_account(
        session,
        AccountCreateRequest(
            account_id="acct-ro-dec",
            owner_id="owner-1",
            provider_id="manual_direct_v1",
            label="Decimal Guard Test",
            tax_type_id="manual_tracking",
            permission_level="read_only",
            environment="shadow",
        ),
        now=_FIXED_NOW,
    )
    for bad_qty in ("abc", "NaN", "Infinity"):
        with pytest.raises(AccountValidationError, match="decimal"):
            upsert_position(
                session,
                "acct-ro-dec",
                PositionUpsertRequest(
                    symbol="EQ_CORE",
                    quantity=bad_qty,
                    currency="USD",
                    as_of_date="2026-01-15",
                ),
                now=_FIXED_NOW,
            )
