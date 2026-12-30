"""Backend integration tests for M10a immutable plan authorization."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from pathlib import Path

import pytest
from maxfolio.db import Base, IntentionConsolidationRunRecord
from maxfolio.observability import (
    TriggerEmergencyStopRequest,
    trigger_emergency_stop,
)
from maxfolio.plan_authorization import (
    AuthorizationPolicyDTO,
    AuthorizePlanRequestDTO,
    BalanceBucketsInputDTO,
    CalendarDayEntryDTO,
    ExchangeSessionInputDTO,
    IssuePlanApprovalRequestDTO,
    PlanApprovalConflictError,
    PlanAuthorizationError,
    PlanOrderQuoteFreshnessDTO,
    RevokePlanApprovalRequestDTO,
    SessionWindowDTO,
    authorize_plan,
    compute_policy_hash,
    get_plan_authorization,
    issue_plan_approval,
    list_plan_approvals,
    list_plan_authorizations,
    revoke_plan_approval,
)
from sqlalchemy import create_engine
from sqlalchemy.orm import Session


def _has_m10a_native() -> bool:
    try:
        import maxfolio_native

        return hasattr(maxfolio_native, "evaluate_plan_authorization_json")
    except Exception:
        return False


pytestmark = pytest.mark.skipif(
    not _has_m10a_native(),
    reason="maxfolio_native not rebuilt with M10a functions in this environment",
)


@pytest.fixture()
def db_session(tmp_path: Path) -> Iterator[Session]:
    db_path = tmp_path / "m10a.sqlite"
    eng = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(eng)
    with Session(eng) as session:
        yield session
    eng.dispose()


def _seed_consolidation(
    session: Session,
    *,
    consolidation_id: str = "cons-1",
    plan_hash: str = "sha256:plan-1",
    environment: str = "simulated",
    account_id: str = "acct-sim-1",
) -> None:
    session.add(
        IntentionConsolidationRunRecord(
            consolidation_id=consolidation_id,
            environment=environment,
            account_id=account_id,
            selected_candidate="full_rebalance",
            input_hash="sha256:in-1",
            plan_hash=plan_hash,
            request_payload={},
            result_payload={},
            created_at=datetime(2026, 1, 15, 14, 59, tzinfo=UTC),
        )
    )
    session.flush()


def _base_policy() -> AuthorizationPolicyDTO:
    return AuthorizationPolicyDTO(
        policy_version="auth_v1",
        cash_only_mode=True,
        protected_symbols=[],
        protected_instrument_ids=[],
        max_price_age_s=300,
        max_future_skew_s=5,
        max_price_jump_bps=200,
        max_order_notional="25000.00",
        max_plan_turnover_notional="50000.00",
        max_order_count=10,
        require_open_exchange_session=True,
        allow_early_close_session=True,
        early_close_cutoff_buffer_s=900,
        require_preclearance=True,
        require_explicit_live_approval=True,
    )


def _sample_order() -> dict[str, object]:
    return {
        "environment": "simulated",
        "account_id": "acct-sim-1",
        "instrument_id": "inst-vti",
        "symbol": "VTI",
        "currency": "USD",
        "side": "buy",
        "quantity": "10",
        "reference_price": "250.00",
        "estimated_cost": {
            "model_version": "cost_v1",
            "side": "buy",
            "expected_notional": "2500.00",
            "spread_cost": "0.50",
            "impact_cost": "0.25",
            "fee_cost": "0.50",
            "total_cost": "1.25",
            "expected_fill_price": "250.125",
        },
        "contributing_sleeves": [
            {
                "sleeve_id": "sleeve-core",
                "decision_id": "dec-1",
                "quantity": "10",
            }
        ],
    }


def _sample_capability_request() -> dict[str, object]:
    env_caps = {
        "instruments": ["etf"],
        "market_data": ["end_of_day_prices"],
        "execution_features": [],
        "risk_models": ["basic_exposure"],
        "allowed_execution_modes": ["local_simulation"],
    }
    return {
        "manifest_version": "cap_v1",
        "required": {
            "required_instruments": ["etf"],
            "required_market_data": ["end_of_day_prices"],
            "required_execution_features": [],
            "required_risk_models": ["basic_exposure"],
            "allowed_execution_modes": ["local_simulation"],
        },
        "target_symbols": ["VTI"],
        "etf_wrappers": [],
        "broker": env_caps,
        "broker_template_version": "sim_v1",
        "account_permissions": env_caps,
        "account_read_only": False,
        "revoked_instruments": [],
        "revoked_execution_features": [],
        "user_config": env_caps,
        "user_allows_derivatives": False,
        "user_allows_leverage_or_shorting": False,
        "compliance_policy": {
            "policy_version": "comp_v1",
            "policy_hash": "sha256:comp1",
            "blocked_symbols": [],
            "blocked_instrument_classes": [],
            "restricted_wrapper_traits": [],
            "preclearance_required": True,
            "attestation_max_age_s": 3600,
            "require_verified_etf_wrappers": False,
        },
        "compliance_attestation": {
            "policy_version": "comp_v1",
            "policy_hash": "sha256:comp1",
            "age_s": 60,
            "preclearance_granted": True,
            "effective_active": True,
        },
        "market_data": ["end_of_day_prices"],
        "risk_models": ["basic_exposure"],
        "execution_mode": "local_simulation",
        "environment_allowed_modes": ["local_simulation"],
        "is_mutating": True,
    }


def _sample_auth_request(
    approval_id: str | None,
    policy: AuthorizationPolicyDTO,
    *,
    auth_id: str = "auth-1",
    consolidation_id: str = "cons-1",
    quote_as_of: str = "2026-01-15T15:04:00Z",
    preclearance_granted: bool = True,
) -> AuthorizePlanRequestDTO:
    return AuthorizePlanRequestDTO(
        authorization_id=auth_id,
        consolidation_id=consolidation_id,
        plan_hash="sha256:plan-1",
        environment="simulated",
        execution_mode="local_simulation",
        account_id="acct-sim-1",
        evaluated_at="2026-01-15T15:05:00Z",
        approval_id=approval_id,
        orders=[_sample_order()],
        selected_candidate_is_do_nothing=False,
        policy=policy,
        balance_buckets=BalanceBucketsInputDTO(
            settled_cash="10000.00",
            open_order_reserved="0",
            margin_debt="0",
            cash_reserve="500.00",
        ),
        quote_freshness=[
            PlanOrderQuoteFreshnessDTO(
                instrument_id="inst-vti",
                quote_price="250.00",
                quote_as_of=quote_as_of,
            )
        ],
        exchange_session=ExchangeSessionInputDTO(
            trading_date="2026-01-15",
            session_kind="regular",
            day_entry=CalendarDayEntryDTO(
                status="open",
                sessions=[
                    SessionWindowDTO(
                        kind="regular",
                        open_utc="2026-01-15T14:30:00Z",
                        close_utc="2026-01-15T21:00:00Z",
                    )
                ],
            ),
        ),
        capability_gate_request=_sample_capability_request(),
        preclearance_granted=preclearance_granted,
    )


def test_issue_authorize_revoke_and_export_manifest(db_session: Session) -> None:
    _seed_consolidation(db_session)
    policy = _base_policy()
    policy_hash = compute_policy_hash(policy)

    appr = issue_plan_approval(
        db_session,
        IssuePlanApprovalRequestDTO(
            approval_id="apr-1",
            plan_hash="sha256:plan-1",
            policy_version=policy.policy_version,
            policy_hash=policy_hash,
            environment="simulated",
            account_id="acct-sim-1",
            approved_by="operator",
            approval_kind="manual_plan",
            approved_at="2026-01-15T15:00:00Z",
            expires_at="2026-01-15T15:30:00Z",
        ),
    )
    db_session.commit()
    assert not appr.revoked

    # Duplicate conflicting approval_id fails closed
    with pytest.raises(PlanApprovalConflictError):
        issue_plan_approval(
            db_session,
            IssuePlanApprovalRequestDTO(
                approval_id="apr-1",
                plan_hash="sha256:different",
                policy_version=policy.policy_version,
                policy_hash=policy_hash,
                environment="simulated",
                account_id="acct-sim-1",
                approved_by="operator",
                approval_kind="manual_plan",
                approved_at="2026-01-15T15:00:00Z",
                expires_at="2026-01-15T15:30:00Z",
            ),
        )

    # Missing consolidation record fails closed
    with pytest.raises(PlanAuthorizationError, match="not found"):
        authorize_plan(
            db_session,
            _sample_auth_request(
                "apr-1", policy, auth_id="auth-missing", consolidation_id="cons-nope"
            ),
        )

    verdict = authorize_plan(db_session, _sample_auth_request("apr-1", policy))
    db_session.commit()
    assert verdict.authorized is True
    assert verdict.manual_export is not None
    assert verdict.manual_export.export_hash.startswith("sha256:")

    # Revoking approval causes subsequent authorization to fail closed
    revoked = revoke_plan_approval(
        db_session,
        "apr-1",
        RevokePlanApprovalRequestDTO(
            revoked_by="operator",
            reason="manual invalidation",
            revoked_at="2026-01-15T15:04:30Z",
        ),
    )
    db_session.commit()
    assert revoked.revoked is True

    verdict_after = authorize_plan(
        db_session, _sample_auth_request("apr-1", policy, auth_id="auth-2")
    )
    db_session.commit()
    assert verdict_after.authorized is False
    assert "approval_invalid_or_mismatch" in verdict_after.refusal_codes
    assert len(list_plan_approvals(db_session)) == 1
    assert len(list_plan_authorizations(db_session)) == 2
    fetched = get_plan_authorization(db_session, "auth-1")
    assert fetched.authorization_id == "auth-1"


def test_global_emergency_stop_persists_across_fresh_session(tmp_path: Path) -> None:
    db_path = tmp_path / "restart.sqlite"
    eng1 = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(eng1)
    policy = _base_policy()
    policy_hash = compute_policy_hash(policy)
    with Session(eng1) as s1:
        _seed_consolidation(s1)
        issue_plan_approval(
            s1,
            IssuePlanApprovalRequestDTO(
                approval_id="apr-r1",
                plan_hash="sha256:plan-1",
                policy_version=policy.policy_version,
                policy_hash=policy_hash,
                environment="simulated",
                account_id="acct-sim-1",
                approved_by="operator",
                approval_kind="manual_plan",
                approved_at="2026-01-15T15:00:00Z",
                expires_at="2026-01-15T15:30:00Z",
            ),
        )
        trigger_emergency_stop(
            s1,
            TriggerEmergencyStopRequest(
                scope="global",
                reason="operator halt",
                actor="operator",
            ),
        )
        s1.commit()
    eng1.dispose()

    # Simulate restart with brand-new engine & session
    eng2 = create_engine(f"sqlite:///{db_path}")
    with Session(eng2) as s2:
        verdict = authorize_plan(
            s2, _sample_auth_request("apr-r1", policy, auth_id="auth-restart")
        )
        s2.commit()
    eng2.dispose()

    assert verdict.authorized is False
    assert "global_emergency_stop_active" in verdict.refusal_codes
