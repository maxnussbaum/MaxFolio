//! Shared provider-agnostic execution & brokerage contract (`Q488`, `M06a`).

pub mod approval;
pub mod cost_and_slice;
pub mod dag;
#[cfg(kani)]
pub mod kani_proofs;
pub mod port;
pub mod provider;
pub mod state_machine;
pub mod types;

pub use approval::{PlanApproval, verify_plan_approval};
pub use cost_and_slice::{
    CostModelConfig, PredictedCost, RealizedCost, SliceChild, SlicePlan, compare_costs,
    estimate_order_cost, plan_slices,
};
pub use dag::OrderDag;
pub use port::BrokerPort;
pub use provider::{
    EligibilityCheckResult, ProviderTemplate, builtin_provider_template,
    builtin_provider_templates, check_order_eligibility,
};
pub use state_machine::{apply_fill, confirm_cancel, replan_remainder, request_cancel};
pub use types::{
    CancelOutcome, CancelRequestId, ClientOrderId, EngineError, FillEvent, FillId, OrderId,
    OrderRequest, OrderSide, OrderSnapshot, OrderStatus, OrderType, SubmitAck, TimeInForce,
};
