//! Typed, provider-agnostic order, fill, cancel, and error contracts (`Q488`, `Q149`, `Q152`).

use std::fmt;

use maxfolio_accounting::LedgerEnvironment;
use maxfolio_domain::{
    CurrencyCode, DecisionId, InstrumentClass, InstrumentId, LedgerAccountId, MAX_ID_LEN, SleeveId,
    Timestamp,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

macro_rules! define_engine_id {
    ($name:ident, $label:literal) => {
        #[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
        #[serde(try_from = "String", into = "String")]
        pub struct $name(String);

        impl $name {
            pub fn new(raw: impl Into<String>) -> Result<Self, EngineError> {
                let value = raw.into();
                let trimmed = value.trim();
                if trimmed.is_empty() {
                    return Err(EngineError::InvalidIdentifier {
                        kind: $label,
                        reason: "must be non-empty",
                    });
                }
                if trimmed.len() > MAX_ID_LEN {
                    return Err(EngineError::InvalidIdentifier {
                        kind: $label,
                        reason: "exceeds max length",
                    });
                }
                if !trimmed
                    .bytes()
                    .all(|b| b.is_ascii_alphanumeric() || matches!(b, b'-' | b'_' | b'.' | b':'))
                {
                    return Err(EngineError::InvalidIdentifier {
                        kind: $label,
                        reason: "contains disallowed characters",
                    });
                }
                Ok(Self(trimmed.to_string()))
            }

            pub fn as_str(&self) -> &str {
                &self.0
            }
        }

        impl TryFrom<String> for $name {
            type Error = EngineError;

            fn try_from(value: String) -> Result<Self, Self::Error> {
                Self::new(value)
            }
        }

        impl From<$name> for String {
            fn from(value: $name) -> Self {
                value.0
            }
        }

        impl fmt::Display for $name {
            fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
                f.write_str(&self.0)
            }
        }
    };
}

define_engine_id!(OrderId, "order_id");
define_engine_id!(ClientOrderId, "client_order_id");
define_engine_id!(FillId, "fill_id");
define_engine_id!(CancelRequestId, "cancel_request_id");

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OrderSide {
    Buy,
    Sell,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OrderType {
    Market,
    Limit,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TimeInForce {
    Day,
    Gtc,
}

#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum OrderStatus {
    PendingSubmit,
    SubmittedUnknown,
    Accepted,
    PartiallyFilled,
    Filled,
    CancelPending,
    Canceled,
    Rejected,
}

impl OrderStatus {
    pub const fn is_terminal(self) -> bool {
        matches!(self, Self::Filled | Self::Canceled | Self::Rejected)
    }

    pub const fn is_open(self) -> bool {
        matches!(
            self,
            Self::Accepted | Self::PartiallyFilled | Self::CancelPending
        )
    }
}

/// Provider-agnostic order intent submitted to any `BrokerPort` implementation.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderRequest {
    pub client_order_id: ClientOrderId,
    pub environment: LedgerEnvironment,
    pub account_id: LedgerAccountId,
    pub sleeve_id: SleeveId,
    pub decision_id: DecisionId,
    pub instrument_id: InstrumentId,
    pub symbol: String,
    pub instrument_class: InstrumentClass,
    pub side: OrderSide,
    pub order_type: OrderType,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
    #[serde(default, with = "rust_decimal::serde::str_option")]
    pub limit_price: Option<Decimal>,
    pub currency: CurrencyCode,
    pub time_in_force: TimeInForce,
    #[serde(with = "rust_decimal::serde::str")]
    pub expected_price: Decimal,
    pub max_slippage_bps: u32,
    #[serde(default)]
    pub depends_on: Vec<ClientOrderId>,
    pub submitted_at: Timestamp,
}

impl OrderRequest {
    pub fn validate(&self) -> Result<(), EngineError> {
        if self.symbol.trim().is_empty() {
            return Err(EngineError::InvalidOrder {
                reason: "symbol must be non-empty".to_string(),
            });
        }
        if self.quantity <= Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: "quantity must be strictly positive".to_string(),
            });
        }
        if self.expected_price <= Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: "expected_price must be strictly positive".to_string(),
            });
        }
        match (self.order_type, self.limit_price) {
            (OrderType::Limit, Some(price)) if price > Decimal::ZERO => Ok(()),
            (OrderType::Limit, _) => Err(EngineError::InvalidOrder {
                reason: "limit orders require a strictly positive limit_price".to_string(),
            }),
            (OrderType::Market, None) => Ok(()),
            (OrderType::Market, Some(_)) => Err(EngineError::InvalidOrder {
                reason: "market orders must not specify limit_price".to_string(),
            }),
        }
    }
}

/// Confirmed fill event returned by a broker or local simulator.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct FillEvent {
    pub fill_id: FillId,
    pub order_id: OrderId,
    pub client_order_id: ClientOrderId,
    pub sequence: u64,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub price: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub fee: Decimal,
    pub currency: CurrencyCode,
    pub executed_at: Timestamp,
    pub idempotency_key: String,
}

impl FillEvent {
    pub fn validate(&self) -> Result<(), EngineError> {
        if self.quantity <= Decimal::ZERO {
            return Err(EngineError::InvalidFill {
                reason: "fill quantity must be strictly positive".to_string(),
            });
        }
        if self.price <= Decimal::ZERO {
            return Err(EngineError::InvalidFill {
                reason: "fill price must be strictly positive".to_string(),
            });
        }
        if self.fee < Decimal::ZERO {
            return Err(EngineError::InvalidFill {
                reason: "fill fee must be non-negative".to_string(),
            });
        }
        if self.idempotency_key.trim().is_empty() {
            return Err(EngineError::InvalidFill {
                reason: "idempotency_key must be non-empty".to_string(),
            });
        }
        Ok(())
    }

    pub fn matches_payload(&self, other: &Self) -> bool {
        self.order_id == other.order_id
            && self.client_order_id == other.client_order_id
            && self.quantity == other.quantity
            && self.price == other.price
            && self.fee == other.fee
            && self.currency == other.currency
            && self.executed_at == other.executed_at
            && self.idempotency_key == other.idempotency_key
    }
}

/// Immutable snapshot of an order's lifecycle state and exact fill quantities.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderSnapshot {
    pub order_id: OrderId,
    pub client_order_id: ClientOrderId,
    pub request: OrderRequest,
    pub status: OrderStatus,
    #[serde(with = "rust_decimal::serde::str")]
    pub ordered_qty: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub filled_qty: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub remaining_qty: Decimal,
    pub fills: Vec<FillEvent>,
    pub cancel_request_id: Option<CancelRequestId>,
    pub submission_unknown: bool,
    pub rejection_reason: Option<String>,
    pub updated_at: Timestamp,
}

impl OrderSnapshot {
    pub fn new_accepted(
        order_id: OrderId,
        request: OrderRequest,
        accepted_at: Timestamp,
    ) -> Result<Self, EngineError> {
        request.validate()?;
        let ordered_qty = request.quantity;
        Ok(Self {
            order_id,
            client_order_id: request.client_order_id.clone(),
            request,
            status: OrderStatus::Accepted,
            ordered_qty,
            filled_qty: Decimal::ZERO,
            remaining_qty: ordered_qty,
            fills: Vec::new(),
            cancel_request_id: None,
            submission_unknown: false,
            rejection_reason: None,
            updated_at: accepted_at,
        })
    }

    pub fn new_submitted_unknown(
        order_id: OrderId,
        request: OrderRequest,
        submitted_at: Timestamp,
    ) -> Result<Self, EngineError> {
        request.validate()?;
        let ordered_qty = request.quantity;
        Ok(Self {
            order_id,
            client_order_id: request.client_order_id.clone(),
            request,
            status: OrderStatus::SubmittedUnknown,
            ordered_qty,
            filled_qty: Decimal::ZERO,
            remaining_qty: ordered_qty,
            fills: Vec::new(),
            cancel_request_id: None,
            submission_unknown: true,
            rejection_reason: None,
            updated_at: submitted_at,
        })
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SubmitAck {
    pub order_id: OrderId,
    pub client_order_id: ClientOrderId,
    pub status: OrderStatus,
    pub accepted_at: Timestamp,
    pub response_dropped: bool,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CancelOutcome {
    pub order_id: OrderId,
    pub cancel_request_id: CancelRequestId,
    pub status: OrderStatus,
    #[serde(with = "rust_decimal::serde::str")]
    pub confirmed_filled_qty: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub canceled_remainder_qty: Decimal,
    pub resolved_at: Timestamp,
    pub response_dropped: bool,
}

#[derive(Clone, Debug, PartialEq, Eq)]
pub enum EngineError {
    InvalidIdentifier {
        kind: &'static str,
        reason: &'static str,
    },
    InvalidOrder {
        reason: String,
    },
    InvalidFill {
        reason: String,
    },
    ArithmeticOverflow {
        context: &'static str,
    },
    EnvironmentDenied {
        reason: String,
    },
    ProviderNotFound {
        provider_id: String,
    },
    OrderNotFound {
        order_id: String,
    },
    DuplicateClientOrderId {
        client_order_id: String,
    },
    ConflictingFill {
        fill_id: String,
    },
    OverfillRejected {
        order_id: String,
        ordered: String,
        attempted_filled: String,
    },
    InvalidStateTransition {
        from: OrderStatus,
        action: &'static str,
    },
    UnknownSubmissionBlocked {
        order_id: String,
    },
    InsufficientCash {
        required: String,
        available: String,
    },
    InsufficientPosition {
        instrument_id: String,
        required: String,
        available: String,
    },
    DagCycleDetected,
    DagUnknownDependency {
        order_id: String,
        depends_on: String,
    },
    StaleFenceToken {
        expected_min: u64,
        got: u64,
    },
    StalePlanVersion {
        expected_after: u64,
        got: u64,
    },
    GraphNotReconciled {
        reason: String,
    },
    ReservationConflict {
        reason: String,
    },
    ApprovalInvalid {
        reason: String,
    },
    SerializationError {
        reason: String,
    },
}

impl fmt::Display for EngineError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::InvalidIdentifier { kind, reason } => write!(f, "invalid {kind}: {reason}"),
            Self::InvalidOrder { reason } => write!(f, "invalid order: {reason}"),
            Self::InvalidFill { reason } => write!(f, "invalid fill: {reason}"),
            Self::ArithmeticOverflow { context } => write!(f, "arithmetic overflow: {context}"),
            Self::EnvironmentDenied { reason } => write!(f, "environment denied: {reason}"),
            Self::ProviderNotFound { provider_id } => {
                write!(f, "provider template not found: {provider_id}")
            }
            Self::OrderNotFound { order_id } => write!(f, "order not found: {order_id}"),
            Self::DuplicateClientOrderId { client_order_id } => {
                write!(f, "duplicate client_order_id: {client_order_id}")
            }
            Self::ConflictingFill { fill_id } => write!(f, "conflicting fill payload: {fill_id}"),
            Self::OverfillRejected {
                order_id,
                ordered,
                attempted_filled,
            } => write!(
                f,
                "overfill rejected for {order_id}: ordered {ordered}, attempted {attempted_filled}"
            ),
            Self::InvalidStateTransition { from, action } => {
                write!(f, "cannot {action} order in state {from:?}")
            }
            Self::UnknownSubmissionBlocked { order_id } => {
                write!(
                    f,
                    "order {order_id} is in submitted_unknown; reconcile before retrying"
                )
            }
            Self::InsufficientCash {
                required,
                available,
            } => write!(
                f,
                "insufficient cash: required {required}, available {available}"
            ),
            Self::InsufficientPosition {
                instrument_id,
                required,
                available,
            } => write!(
                f,
                "insufficient position for {instrument_id}: required {required}, available {available}"
            ),
            Self::DagCycleDetected => write!(f, "order dependency DAG contains a cycle"),
            Self::DagUnknownDependency {
                order_id,
                depends_on,
            } => write!(f, "order {order_id} depends on unknown order {depends_on}"),
            Self::StaleFenceToken { expected_min, got } => write!(
                f,
                "stale fence token: expected >= {expected_min}, got {got}"
            ),
            Self::StalePlanVersion {
                expected_after,
                got,
            } => write!(
                f,
                "stale plan version: expected > {expected_after}, got {got}"
            ),
            Self::GraphNotReconciled { reason } => {
                write!(f, "order graph not reconciled: {reason}")
            }
            Self::ReservationConflict { reason } => write!(f, "reservation conflict: {reason}"),
            Self::ApprovalInvalid { reason } => write!(f, "approval invalid: {reason}"),
            Self::SerializationError { reason } => write!(f, "serialization error: {reason}"),
        }
    }
}

impl std::error::Error for EngineError {}
