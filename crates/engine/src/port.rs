//! Shared provider-agnostic brokerage port trait (`Q488`).

use maxfolio_accounting::ExternalBrokerSnapshot;
use maxfolio_domain::Timestamp;

use crate::types::{
    CancelOutcome, CancelRequestId, EngineError, FillEvent, OrderId, OrderRequest, OrderSnapshot,
    SubmitAck,
};

/// Single contract implemented by `LocalBrokerSimulator` and future paper/live broker adapters.
pub trait BrokerPort {
    fn submit_order(&mut self, request: &OrderRequest) -> Result<SubmitAck, EngineError>;

    fn cancel_order(
        &mut self,
        order_id: &OrderId,
        cancel_id: &CancelRequestId,
        now: Timestamp,
    ) -> Result<CancelOutcome, EngineError>;

    fn get_order(&self, order_id: &OrderId) -> Result<OrderSnapshot, EngineError>;

    fn list_fills(&self, order_id: &OrderId) -> Vec<FillEvent>;

    fn snapshot(&self, as_of: Timestamp) -> Result<ExternalBrokerSnapshot, EngineError>;
}
