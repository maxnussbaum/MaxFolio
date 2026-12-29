//! Declarative deterministic fault-injection profiles and audit events (`Q173`).

use maxfolio_domain::Timestamp;
use serde::{Deserialize, Serialize};

#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum FaultAction {
    #[default]
    None,
    DropSubmitResponse,
    DropCancelResponse,
    DelayFill,
    DuplicateFill,
    ReorderFills,
    CrashAfterAccept,
    PartialFillOnly {
        max_bps: u32,
    },
}

/// Fault-injection profile controlling scripted and seeded boundary faults (`Q173`).
#[derive(Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
pub struct FaultProfile {
    #[serde(default)]
    pub next_submit_fault: FaultAction,
    #[serde(default)]
    pub next_cancel_fault: FaultAction,
    #[serde(default)]
    pub next_fill_fault: FaultAction,
    #[serde(default)]
    pub drop_submit_bps: u32,
    #[serde(default)]
    pub duplicate_fill_bps: u32,
    #[serde(default)]
    pub delay_fill_bps: u32,
}

impl FaultProfile {
    pub fn none() -> Self {
        Self::default()
    }

    pub fn crash_after_next_accept() -> Self {
        Self {
            next_submit_fault: FaultAction::CrashAfterAccept,
            ..Self::default()
        }
    }

    pub fn drop_next_submit_response() -> Self {
        Self {
            next_submit_fault: FaultAction::DropSubmitResponse,
            ..Self::default()
        }
    }

    pub fn drop_next_cancel_response() -> Self {
        Self {
            next_cancel_fault: FaultAction::DropCancelResponse,
            ..Self::default()
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct FaultEvent {
    pub sequence: u64,
    pub boundary: String,
    pub action: FaultAction,
    pub order_id: Option<String>,
    pub detail: String,
    pub recorded_at: Timestamp,
}
