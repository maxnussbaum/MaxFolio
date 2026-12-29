//! Liquidity-aware cost estimation, realized cost comparison, and conditional slicing (`Q150`, `Q153`, `Q154`).

use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

use crate::types::{EngineError, FillEvent, OrderRequest, OrderSide};

const BPS_DIVISOR: i64 = 10_000;

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct CostModelConfig {
    pub model_version: String,
    pub half_spread_bps: u32,
    pub impact_bps_per_pct_adv: u32,
    #[serde(with = "rust_decimal::serde::str")]
    pub fixed_fee: Decimal,
}

impl CostModelConfig {
    pub fn default_synthetic() -> Self {
        Self {
            model_version: "cost_v1".to_string(),
            half_spread_bps: 2,
            impact_bps_per_pct_adv: 10,
            fixed_fee: Decimal::new(50, 2), // $0.50
        }
    }
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct PredictedCost {
    pub model_version: String,
    pub side: OrderSide,
    #[serde(with = "rust_decimal::serde::str")]
    pub expected_notional: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub spread_cost: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub impact_cost: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub fee_cost: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_cost: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub expected_fill_price: Decimal,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct RealizedCost {
    #[serde(with = "rust_decimal::serde::str")]
    pub filled_qty: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub filled_notional: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub avg_fill_price: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub realized_fee: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub realized_slippage: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub total_realized_cost: Decimal,
    #[serde(with = "rust_decimal::serde::str")]
    pub cost_variance_vs_predicted: Decimal,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SlicePlan {
    pub was_sliced: bool,
    pub reason: String,
    pub slices: Vec<SliceChild>,
}

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct SliceChild {
    pub slice_index: usize,
    #[serde(with = "rust_decimal::serde::str")]
    pub quantity: Decimal,
}

pub fn estimate_order_cost(
    order: &OrderRequest,
    quote_price: Decimal,
    adv_quantity: Decimal,
    config: &CostModelConfig,
) -> Result<PredictedCost, EngineError> {
    order.validate()?;
    if quote_price <= Decimal::ZERO {
        return Err(EngineError::InvalidOrder {
            reason: "quote_price must be strictly positive".to_string(),
        });
    }
    if adv_quantity <= Decimal::ZERO {
        return Err(EngineError::InvalidOrder {
            reason: "adv_quantity must be strictly positive".to_string(),
        });
    }
    if config.fixed_fee < Decimal::ZERO {
        return Err(EngineError::InvalidOrder {
            reason: "fixed_fee must be non-negative".to_string(),
        });
    }

    let bps_div = Decimal::from(BPS_DIVISOR);
    let expected_notional =
        order
            .quantity
            .checked_mul(quote_price)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "expected_notional",
            })?;

    let half_spread_rate = Decimal::from(config.half_spread_bps)
        .checked_div(bps_div)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "half_spread_rate",
        })?;
    let spread_cost = expected_notional
        .checked_mul(half_spread_rate)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "spread_cost",
        })?
        .round_dp_with_strategy(6, rust_decimal::RoundingStrategy::MidpointAwayFromZero);

    // Participation percentage: (qty / adv) * 100
    let participation_ratio =
        order
            .quantity
            .checked_div(adv_quantity)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "participation_ratio",
            })?;
    let participation_pct = participation_ratio.checked_mul(Decimal::from(100)).ok_or(
        EngineError::ArithmeticOverflow {
            context: "participation_pct",
        },
    )?;
    let impact_rate = participation_pct
        .checked_mul(Decimal::from(config.impact_bps_per_pct_adv))
        .and_then(|v| v.checked_div(bps_div))
        .ok_or(EngineError::ArithmeticOverflow {
            context: "impact_rate",
        })?;
    let impact_cost = expected_notional
        .checked_mul(impact_rate)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "impact_cost",
        })?
        .round_dp_with_strategy(6, rust_decimal::RoundingStrategy::MidpointAwayFromZero);

    let fee_cost = config.fixed_fee;
    let total_cost = spread_cost
        .checked_add(impact_cost)
        .and_then(|v| v.checked_add(fee_cost))
        .ok_or(EngineError::ArithmeticOverflow {
            context: "total_cost",
        })?;

    let per_share_friction = spread_cost
        .checked_add(impact_cost)
        .and_then(|v| v.checked_div(order.quantity))
        .ok_or(EngineError::ArithmeticOverflow {
            context: "per_share_friction",
        })?;
    let expected_fill_price = match order.side {
        OrderSide::Buy => quote_price.checked_add(per_share_friction),
        OrderSide::Sell => quote_price.checked_sub(per_share_friction),
    }
    .ok_or(EngineError::ArithmeticOverflow {
        context: "expected_fill_price",
    })?
    .round_dp_with_strategy(6, rust_decimal::RoundingStrategy::MidpointAwayFromZero);

    Ok(PredictedCost {
        model_version: config.model_version.clone(),
        side: order.side,
        expected_notional,
        spread_cost,
        impact_cost,
        fee_cost,
        total_cost,
        expected_fill_price,
    })
}

pub fn compare_costs(
    predicted: &PredictedCost,
    fills: &[FillEvent],
) -> Result<RealizedCost, EngineError> {
    let mut filled_qty = Decimal::ZERO;
    let mut filled_notional = Decimal::ZERO;
    let mut realized_fee = Decimal::ZERO;

    for fill in fills {
        fill.validate()?;
        filled_qty =
            filled_qty
                .checked_add(fill.quantity)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "filled_qty",
                })?;
        let leg = fill
            .quantity
            .checked_mul(fill.price)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "fill_notional",
            })?;
        filled_notional =
            filled_notional
                .checked_add(leg)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "filled_notional",
                })?;
        realized_fee =
            realized_fee
                .checked_add(fill.fee)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "realized_fee",
                })?;
    }

    if filled_qty == Decimal::ZERO {
        return Ok(RealizedCost {
            filled_qty: Decimal::ZERO,
            filled_notional: Decimal::ZERO,
            avg_fill_price: Decimal::ZERO,
            realized_fee: Decimal::ZERO,
            realized_slippage: Decimal::ZERO,
            total_realized_cost: Decimal::ZERO,
            cost_variance_vs_predicted: Decimal::ZERO.checked_sub(predicted.total_cost).ok_or(
                EngineError::ArithmeticOverflow {
                    context: "cost_variance",
                },
            )?,
        });
    }

    let avg_fill_price = filled_notional
        .checked_div(filled_qty)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "avg_fill_price",
        })?
        .round_dp_with_strategy(6, rust_decimal::RoundingStrategy::MidpointAwayFromZero);

    let predicted_friction = predicted
        .spread_cost
        .checked_add(predicted.impact_cost)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "predicted_friction",
        })?;
    let benchmark_notional = predicted
        .expected_fill_price
        .checked_mul(filled_qty)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "benchmark_notional",
        })?;
    let execution_delta = match predicted.side {
        OrderSide::Buy => filled_notional.checked_sub(benchmark_notional),
        OrderSide::Sell => benchmark_notional.checked_sub(filled_notional),
    }
    .ok_or(EngineError::ArithmeticOverflow {
        context: "realized_slippage",
    })?;
    let realized_slippage = execution_delta;
    let total_realized_cost = predicted_friction
        .checked_add(execution_delta)
        .and_then(|v| v.checked_add(realized_fee))
        .ok_or(EngineError::ArithmeticOverflow {
            context: "total_realized_cost",
        })?;
    let cost_variance_vs_predicted = total_realized_cost
        .checked_sub(predicted.total_cost)
        .ok_or(EngineError::ArithmeticOverflow {
            context: "cost_variance_vs_predicted",
        })?;

    Ok(RealizedCost {
        filled_qty,
        filled_notional,
        avg_fill_price,
        realized_fee,
        realized_slippage,
        total_realized_cost,
        cost_variance_vs_predicted,
    })
}

/// Conditional order slicing (`Q150`, `Q154`): slices only when order quantity
/// exceeds `max_participation_bps` of `adv_quantity` and resulting slices meet `min_slice_notional`.
pub fn plan_slices(
    order: &OrderRequest,
    adv_quantity: Decimal,
    max_participation_bps: u32,
    min_slice_notional: Decimal,
) -> Result<SlicePlan, EngineError> {
    order.validate()?;
    if adv_quantity <= Decimal::ZERO
        || max_participation_bps == 0
        || max_participation_bps > 10_000
        || min_slice_notional < Decimal::ZERO
    {
        return Err(EngineError::InvalidOrder {
            reason: "invalid liquidity parameters for slicing".to_string(),
        });
    }

    let max_slice_qty = adv_quantity
        .checked_mul(Decimal::from(max_participation_bps))
        .and_then(|v| v.checked_div(Decimal::from(BPS_DIVISOR)))
        .ok_or(EngineError::ArithmeticOverflow {
            context: "max_slice_qty",
        })?;
    if max_slice_qty <= Decimal::ZERO {
        return Err(EngineError::InvalidOrder {
            reason: "derived max_slice_qty must be positive".to_string(),
        });
    }

    let ref_price = order.limit_price.unwrap_or(order.expected_price);
    let max_slice_notional =
        max_slice_qty
            .checked_mul(ref_price)
            .ok_or(EngineError::ArithmeticOverflow {
                context: "max_slice_notional",
            })?;

    if order.quantity <= max_slice_qty || max_slice_notional < min_slice_notional {
        return Ok(SlicePlan {
            was_sliced: false,
            reason: "order within liquidity cap; single execution avoids extra overhead"
                .to_string(),
            slices: vec![SliceChild {
                slice_index: 0,
                quantity: order.quantity,
            }],
        });
    }

    const MAX_SLICES: usize = 10_000;
    let mut remaining = order.quantity;
    let mut slices = Vec::new();
    let mut idx = 0usize;
    while remaining > Decimal::ZERO {
        if idx >= MAX_SLICES {
            return Err(EngineError::InvalidOrder {
                reason: format!("slice plan exceeds maximum slice count ({MAX_SLICES})"),
            });
        }
        let take = if remaining > max_slice_qty {
            max_slice_qty
        } else {
            remaining
        };
        if take <= Decimal::ZERO {
            return Err(EngineError::InvalidOrder {
                reason: "slice quantity must be strictly positive".to_string(),
            });
        }
        slices.push(SliceChild {
            slice_index: idx,
            quantity: take,
        });
        let next_remaining =
            remaining
                .checked_sub(take)
                .ok_or(EngineError::ArithmeticOverflow {
                    context: "slice_remaining",
                })?;
        if next_remaining >= remaining {
            return Err(EngineError::InvalidOrder {
                reason: "slicing failed to reduce remaining quantity".to_string(),
            });
        }
        remaining = next_remaining;
        idx = idx.checked_add(1).ok_or(EngineError::ArithmeticOverflow {
            context: "slice_index",
        })?;
    }

    Ok(SlicePlan {
        was_sliced: slices.len() > 1,
        reason: format!(
            "order exceeds {max_participation_bps} bps ADV cap; split into {} deterministic slices",
            slices.len()
        ),
        slices,
    })
}
