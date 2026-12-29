//! Lightweight deterministic plan-approval binding (`Q162`).
//!
//! Full multi-step workflow plan authorization lives in downstream `M10a`; this
//! helper lets the engine and DST harness fail closed on expired, tampered, or
//! cross-environment/cross-account approvals.

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{LedgerAccountId, Timestamp};
use serde::{Deserialize, Serialize};

use crate::types::EngineError;

/// Explicit approval record bound to an immutable plan hash, scope, and expiry (`Q162`).
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct PlanApproval {
    pub approval_id: String,
    pub plan_hash: String,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub approved_at: Timestamp,
    pub expires_at: Timestamp,
}

/// Verify that `approval` authorizes the exact plan, environment, account, and clock.
pub fn verify_plan_approval(
    approval: &PlanApproval,
    expected_plan_hash: &str,
    expected_environment: LedgerEnvironment,
    expected_account_id: &LedgerAccountId,
    now: Timestamp,
) -> Result<(), EngineError> {
    if approval.approval_id.trim().is_empty() {
        return Err(EngineError::ApprovalInvalid {
            reason: "approval_id must be non-empty".to_string(),
        });
    }
    if approval.plan_hash.trim().is_empty() || expected_plan_hash.trim().is_empty() {
        return Err(EngineError::ApprovalInvalid {
            reason: "plan_hash must be non-empty".to_string(),
        });
    }
    if approval.expires_at <= approval.approved_at {
        return Err(EngineError::ApprovalInvalid {
            reason: "expires_at must be strictly after approved_at".to_string(),
        });
    }
    if now < approval.approved_at {
        return Err(EngineError::ApprovalInvalid {
            reason: format!(
                "approval {} not yet valid until {} (now {})",
                approval.approval_id, approval.approved_at, now
            ),
        });
    }
    if now >= approval.expires_at {
        return Err(EngineError::ApprovalInvalid {
            reason: format!(
                "approval {} expired at {} (now {})",
                approval.approval_id, approval.expires_at, now
            ),
        });
    }
    if approval.plan_hash != expected_plan_hash {
        return Err(EngineError::ApprovalInvalid {
            reason: format!(
                "approval {} plan_hash mismatch: expected {expected_plan_hash}, got {}",
                approval.approval_id, approval.plan_hash
            ),
        });
    }
    if approval.environment != expected_environment {
        return Err(EngineError::ApprovalInvalid {
            reason: format!(
                "approval {} environment mismatch: expected {expected_environment:?}, got {:?}",
                approval.approval_id, approval.environment
            ),
        });
    }
    if approval.account_id != *expected_account_id {
        return Err(EngineError::ApprovalInvalid {
            reason: format!(
                "approval {} account_id mismatch: expected {expected_account_id}, got {}",
                approval.approval_id, approval.account_id
            ),
        });
    }
    Ok(())
}
