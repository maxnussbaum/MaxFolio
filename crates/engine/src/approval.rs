//! Deterministic immutable plan-approval binding (`Q162`, `Q163`, `Q169`, `Q172`).

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{LedgerAccountId, Timestamp};
use serde::{Deserialize, Serialize};

use crate::types::EngineError;

/// Authority class granted by an approval record (`Q169`).
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ApprovalKind {
    ManualPlan,
    PaperAuto,
    LiveExplicit,
    ResearchPromotion,
}

/// Explicit approval record bound to an immutable plan hash, policy version/hash, scope, and expiry.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct PlanApproval {
    pub approval_id: String,
    pub plan_hash: String,
    pub policy_version: String,
    pub policy_hash: String,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub approved_by: String,
    pub approval_kind: ApprovalKind,
    pub approved_at: Timestamp,
    pub expires_at: Timestamp,
}

/// Verify that `approval` authorizes the exact plan, policy, environment, account, revocation state, and clock.
#[allow(clippy::too_many_arguments)]
pub fn verify_plan_approval(
    approval: &PlanApproval,
    expected_plan_hash: &str,
    expected_policy_version: &str,
    expected_policy_hash: &str,
    expected_environment: LedgerEnvironment,
    expected_account_id: &LedgerAccountId,
    now: Timestamp,
    revoked: bool,
) -> Result<(), EngineError> {
    if approval.approval_id.trim().is_empty() {
        return Err(EngineError::ApprovalInvalid {
            reason: "approval_id must be non-empty".to_string(),
        });
    }
    if approval.approved_by.trim().is_empty() {
        return Err(EngineError::ApprovalInvalid {
            reason: "approved_by must be non-empty".to_string(),
        });
    }
    if approval.plan_hash.trim().is_empty() || expected_plan_hash.trim().is_empty() {
        return Err(EngineError::ApprovalInvalid {
            reason: "plan_hash must be non-empty".to_string(),
        });
    }
    if approval.policy_version.trim().is_empty() || expected_policy_version.trim().is_empty() {
        return Err(EngineError::ApprovalInvalid {
            reason: "policy_version must be non-empty".to_string(),
        });
    }
    if approval.policy_hash.trim().is_empty() || expected_policy_hash.trim().is_empty() {
        return Err(EngineError::ApprovalInvalid {
            reason: "policy_hash must be non-empty".to_string(),
        });
    }
    if revoked {
        return Err(EngineError::ApprovalInvalid {
            reason: format!("approval {} has been revoked", approval.approval_id),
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
    if approval.policy_version != expected_policy_version {
        return Err(EngineError::ApprovalInvalid {
            reason: format!(
                "approval {} policy_version mismatch: expected {expected_policy_version}, got {}",
                approval.approval_id, approval.policy_version
            ),
        });
    }
    if approval.policy_hash != expected_policy_hash {
        return Err(EngineError::ApprovalInvalid {
            reason: format!(
                "approval {} policy_hash mismatch: expected {expected_policy_hash}, got {}",
                approval.approval_id, approval.policy_hash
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
