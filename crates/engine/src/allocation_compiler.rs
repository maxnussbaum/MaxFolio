//! Deterministic allocation tree compiler (`M09a`, `Q22`, `Q25`, `Q31`, `Q605`, `Q630`).
//!
//! Compiles validated [`AllocationTreeTemplate`] documents into account-agnostic target
//! exposures using exact [`FixedDecimal`] arithmetic by default (fail-closed on scale
//! overflow). Callers may explicitly opt in to [`TreeRoundingPolicy::LargestRemainder`]
//! to round flattened leaf weights deterministically while conserving the exact unit sum.

use std::collections::BTreeMap;
use std::fmt;

use maxfolio_domain::{
    AllocationNodeId, AllocationNodeKind, AllocationTreeError, AllocationTreeNode,
    AllocationTreeTemplate, CompiledStrategyIr, ContentHash, DomainError, FixedDecimal,
    InstrumentClass, MAX_SCALE, NodeRole, SnapshotError, UniverseSelector, Weight,
    validate_allocation_template,
};
use rust_decimal::Decimal;
use serde::{Deserialize, Serialize};

/// Explicit rounding policy for flattening nested allocation weights.
#[derive(Copy, Clone, Debug, Default, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum TreeRoundingPolicy {
    /// Zero rounding: exact `FixedDecimal` multiplication; fails closed if scale > `MAX_SCALE`.
    #[default]
    Exact,
    /// Deterministic largest-remainder (Hamilton) rounding to `target_scale`, breaking ties
    /// lexicographically by exposure key so leaf weights always sum strictly to `1`.
    LargestRemainder { target_scale: u8 },
}

/// Kind of flattened target exposure.
#[derive(Copy, Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum ExposureKind {
    Instrument,
    CashReserve,
    Role,
}

/// Flattened, account-agnostic target exposure entry.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct TargetExposure {
    pub key: String,
    pub kind: ExposureKind,
    pub weight: Weight,
    pub source_node_ids: Vec<AllocationNodeId>,
    #[serde(default)]
    pub role: Option<NodeRole>,
    #[serde(default)]
    pub instrument_class: Option<InstrumentClass>,
}

/// Concrete instrument binding for a ticker-agnostic [`NodeRole`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct RoleBinding {
    pub symbol: String,
    pub instrument_class: InstrumentClass,
}

/// Optional map binding abstract roles to concrete instruments at compile time.
pub type RoleBindingMap = BTreeMap<NodeRole, RoleBinding>;

/// Optional account-agnostic look-through constituent table: symbol -> [(constituent, weight)].
pub type LookThroughMap = BTreeMap<String, Vec<(String, Weight)>>;

/// Compiled, immutable, account-agnostic allocation tree with flattened target exposures.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct CompiledAllocationTree {
    pub template_id: String,
    pub version: String,
    pub content_hash: ContentHash,
    pub sleeve_default: bool,
    pub is_synthetic_template: bool,
    pub effective_scale: u8,
    pub rounding_policy: TreeRoundingPolicy,
    pub max_depth: u16,
    pub exposures: Vec<TargetExposure>,
    #[serde(default)]
    pub look_through_exposures: Option<Vec<TargetExposure>>,
    #[serde(default)]
    pub cash_buffer_weight: Option<Weight>,
    #[serde(default)]
    pub unbound_roles: Vec<NodeRole>,
    #[serde(default)]
    pub cloned_from_template_id: Option<String>,
    #[serde(default)]
    pub cloned_from_version: Option<String>,
    #[serde(default)]
    pub cloned_from_hash: Option<ContentHash>,
}

/// Fail-closed allocation tree compilation errors.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AllocationCompileError {
    Template(AllocationTreeError),
    Domain(DomainError),
    Snapshot(SnapshotError),
    MaxDepthExceeded { depth: u16, limit: u16 },
    PrecisionOverflow { required_scale: u8, max_scale: u8 },
    InvalidRoundingScale { target_scale: u8, max_scale: u8 },
    InvalidLookThrough { symbol: String, reason: String },
    UnboundRolesPresent { roles: Vec<NodeRole> },
    UniverseViolation { symbol: String, reason: String },
}

impl fmt::Display for AllocationCompileError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Template(e) => write!(f, "template error: {e}"),
            Self::Domain(e) => write!(f, "decimal error: {e}"),
            Self::Snapshot(e) => write!(f, "weight error: {e}"),
            Self::MaxDepthExceeded { depth, limit } => {
                write!(f, "allocation tree depth {depth} exceeds limit {limit}")
            }
            Self::PrecisionOverflow {
                required_scale,
                max_scale,
            } => write!(
                f,
                "exact allocation weight scale {required_scale} exceeds MAX_SCALE {max_scale}; opt in to largest_remainder rounding"
            ),
            Self::InvalidRoundingScale {
                target_scale,
                max_scale,
            } => write!(
                f,
                "rounding target_scale {target_scale} exceeds MAX_SCALE {max_scale}"
            ),
            Self::InvalidLookThrough { symbol, reason } => {
                write!(f, "invalid look-through weights for {symbol}: {reason}")
            }
            Self::UnboundRolesPresent { roles } => {
                let names: Vec<String> = roles.iter().map(NodeRole::as_key).collect();
                write!(
                    f,
                    "unbound role leaves remain and must be bound before strategy validation: {}",
                    names.join(", ")
                )
            }
            Self::UniverseViolation { symbol, reason } => {
                write!(
                    f,
                    "instrument {symbol} violates strategy universe: {reason}"
                )
            }
        }
    }
}

impl std::error::Error for AllocationCompileError {}

#[derive(Clone, Debug)]
struct RawLeaf {
    key: String,
    kind: ExposureKind,
    weight_dec: Decimal,
    scale: u8,
    node_ids: Vec<AllocationNodeId>,
    role: Option<NodeRole>,
    instrument_class: Option<InstrumentClass>,
}

fn format_exact_decimal(value: Decimal, scale: u8) -> Result<Weight, AllocationCompileError> {
    let target = value.round_dp(u32::from(scale));
    if target != value {
        return Err(AllocationCompileError::PrecisionOverflow {
            required_scale: scale.saturating_add(1),
            max_scale: MAX_SCALE,
        });
    }
    let s = format!("{:.*}", usize::from(scale), target);
    Weight::parse(&s, scale).map_err(AllocationCompileError::Snapshot)
}

fn weight_from_i128_mantissa(mantissa: i128, scale: u8) -> Result<Weight, AllocationCompileError> {
    let dec = Decimal::try_from_i128_with_scale(mantissa, u32::from(scale))
        .map_err(|_| AllocationCompileError::Domain(DomainError::Overflow))?;
    let s = dec.to_string();
    Weight::parse(&s, scale).map_err(AllocationCompileError::Snapshot)
}

#[allow(clippy::too_many_arguments)]
fn walk_node(
    node: &AllocationTreeNode,
    parent_weight: Decimal,
    parent_scale: u8,
    depth: u16,
    max_depth_limit: u16,
    role_bindings: Option<&RoleBindingMap>,
    rounding: TreeRoundingPolicy,
    max_depth_seen: &mut u16,
    leaves: &mut Vec<RawLeaf>,
) -> Result<(), AllocationCompileError> {
    if depth > max_depth_limit {
        return Err(AllocationCompileError::MaxDepthExceeded {
            depth,
            limit: max_depth_limit,
        });
    }
    if depth > *max_depth_seen {
        *max_depth_seen = depth;
    }

    let child_scale = node.weight.scale();
    let combined_scale = parent_scale
        .checked_add(child_scale)
        .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
    if matches!(rounding, TreeRoundingPolicy::Exact) && combined_scale > MAX_SCALE {
        return Err(AllocationCompileError::PrecisionOverflow {
            required_scale: combined_scale,
            max_scale: MAX_SCALE,
        });
    }

    let child_dec =
        Decimal::try_from_i128_with_scale(node.weight.value().mantissa(), u32::from(child_scale))
            .map_err(|_| AllocationCompileError::Domain(DomainError::Overflow))?;
    let eff_weight = parent_weight
        .checked_mul(child_dec)
        .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;

    match &node.node {
        AllocationNodeKind::Subtree { children } => {
            for child in children {
                walk_node(
                    child,
                    eff_weight,
                    combined_scale,
                    depth.saturating_add(1),
                    max_depth_limit,
                    role_bindings,
                    rounding,
                    max_depth_seen,
                    leaves,
                )?;
            }
        }
        AllocationNodeKind::Instrument {
            symbol,
            role,
            instrument_class,
        } => {
            leaves.push(RawLeaf {
                key: symbol.trim().to_ascii_uppercase(),
                kind: ExposureKind::Instrument,
                weight_dec: eff_weight,
                scale: combined_scale,
                node_ids: vec![node.node_id.clone()],
                role: role.clone(),
                instrument_class: Some(*instrument_class),
            });
        }
        AllocationNodeKind::CashReserve {
            currency,
            reserve_label,
        } => {
            leaves.push(RawLeaf {
                key: format!("cash:{}:{}", currency.as_str(), reserve_label.trim()),
                kind: ExposureKind::CashReserve,
                weight_dec: eff_weight,
                scale: combined_scale,
                node_ids: vec![node.node_id.clone()],
                role: Some(NodeRole::CashEquivalent),
                instrument_class: None,
            });
        }
        AllocationNodeKind::Role { role, .. } => {
            if let Some(binding) = role_bindings.and_then(|m| m.get(role)) {
                leaves.push(RawLeaf {
                    key: binding.symbol.trim().to_ascii_uppercase(),
                    kind: ExposureKind::Instrument,
                    weight_dec: eff_weight,
                    scale: combined_scale,
                    node_ids: vec![node.node_id.clone()],
                    role: Some(role.clone()),
                    instrument_class: Some(binding.instrument_class),
                });
            } else {
                leaves.push(RawLeaf {
                    key: format!("role:{}", role.as_key()),
                    kind: ExposureKind::Role,
                    weight_dec: eff_weight,
                    scale: combined_scale,
                    node_ids: vec![node.node_id.clone()],
                    role: Some(role.clone()),
                    instrument_class: None,
                });
            }
        }
    }
    Ok(())
}

/// Applies deterministic largest-remainder (Hamilton) rounding to `items` so their integer
/// mantissas at `target_scale` sum strictly to `10^target_scale`.
pub fn round_largest_remainder(
    items: &[(String, Decimal)],
    target_scale: u8,
) -> Result<Vec<(String, i128)>, AllocationCompileError> {
    if target_scale > MAX_SCALE {
        return Err(AllocationCompileError::InvalidRoundingScale {
            target_scale,
            max_scale: MAX_SCALE,
        });
    }
    let quanta = 10i128
        .checked_pow(u32::from(target_scale))
        .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
    let quanta_dec = Decimal::from(quanta);

    let mut floors: Vec<(String, i128, Decimal)> = Vec::with_capacity(items.len());
    let mut floor_sum: i128 = 0;

    for (key, weight) in items {
        let scaled = weight
            .checked_mul(quanta_dec)
            .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
        let floored_dec = scaled.floor();
        let floored = floored_dec
            .trunc()
            .to_string()
            .parse::<i128>()
            .map_err(|_| AllocationCompileError::Domain(DomainError::Overflow))?;
        if floored < 0 {
            return Err(AllocationCompileError::Snapshot(
                SnapshotError::InvalidWeight {
                    reason: "negative weight in largest_remainder".to_string(),
                },
            ));
        }
        let remainder = scaled
            .checked_sub(floored_dec)
            .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
        floor_sum = floor_sum
            .checked_add(floored)
            .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
        floors.push((key.clone(), floored, remainder));
    }

    let residual = quanta
        .checked_sub(floor_sum)
        .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
    if residual < 0 {
        return Err(AllocationCompileError::Domain(DomainError::Overflow));
    }

    // Sort indices by largest remainder descending, then key ascending for determinism.
    let mut order: Vec<usize> = (0..floors.len()).collect();
    order.sort_by(|&a, &b| {
        floors[b]
            .2
            .cmp(&floors[a].2)
            .then_with(|| floors[a].0.cmp(&floors[b].0))
    });

    let residual_usize = usize::try_from(residual)
        .map_err(|_| AllocationCompileError::Domain(DomainError::Overflow))?;
    for (idx, &pos) in order.iter().enumerate() {
        if idx < residual_usize {
            floors[pos].1 = floors[pos]
                .1
                .checked_add(1)
                .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
        }
    }

    Ok(floors.into_iter().map(|(k, m, _)| (k, m)).collect())
}

fn aggregate_exposures(
    leaves: Vec<RawLeaf>,
    rounding: TreeRoundingPolicy,
) -> Result<(Vec<TargetExposure>, u8), AllocationCompileError> {
    #[derive(Default)]
    struct Bucket {
        kind: Option<ExposureKind>,
        sum: Decimal,
        scale: u8,
        node_ids: Vec<AllocationNodeId>,
        role: Option<NodeRole>,
        instrument_class: Option<InstrumentClass>,
    }

    let mut map: BTreeMap<(ExposureKind, String), Bucket> = BTreeMap::new();
    let mut effective_scale: u8 = 0;

    for leaf in leaves {
        effective_scale = effective_scale.max(leaf.scale);
        let entry = map.entry((leaf.kind, leaf.key)).or_default();
        entry.kind = Some(leaf.kind);
        entry.sum = entry
            .sum
            .checked_add(leaf.weight_dec)
            .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
        entry.scale = entry.scale.max(leaf.scale);
        entry.node_ids.extend(leaf.node_ids);
        if entry.role.is_none() {
            entry.role = leaf.role;
        }
        if entry.instrument_class.is_none() {
            entry.instrument_class = leaf.instrument_class;
        }
    }

    match rounding {
        TreeRoundingPolicy::Exact => {
            if effective_scale > MAX_SCALE {
                return Err(AllocationCompileError::PrecisionOverflow {
                    required_scale: effective_scale,
                    max_scale: MAX_SCALE,
                });
            }
            let mut out = Vec::with_capacity(map.len());
            for ((kind, key), mut bucket) in map {
                bucket.node_ids.sort();
                bucket.node_ids.dedup();
                let weight = format_exact_decimal(bucket.sum, effective_scale)?;
                out.push(TargetExposure {
                    key,
                    kind,
                    weight,
                    source_node_ids: bucket.node_ids,
                    role: bucket.role,
                    instrument_class: bucket.instrument_class,
                });
            }
            Ok((out, effective_scale))
        }
        TreeRoundingPolicy::LargestRemainder { target_scale } => {
            let items: Vec<(String, Decimal)> =
                map.iter().map(|((_, k), b)| (k.clone(), b.sum)).collect();
            let rounded = round_largest_remainder(&items, target_scale)?;
            let mut out = Vec::with_capacity(map.len());
            for (((kind, key), mut bucket), (_, mantissa)) in map.into_iter().zip(rounded) {
                bucket.node_ids.sort();
                bucket.node_ids.dedup();
                let weight = weight_from_i128_mantissa(mantissa, target_scale)?;
                out.push(TargetExposure {
                    key,
                    kind,
                    weight,
                    source_node_ids: bucket.node_ids,
                    role: bucket.role,
                    instrument_class: bucket.instrument_class,
                });
            }
            Ok((out, target_scale))
        }
    }
}

/// Compiles a validated [`AllocationTreeTemplate`] into flattened, account-agnostic target
/// exposures with optional role bindings, explicit rounding policy, and optional look-through.
pub fn compile_allocation_tree(
    template: &AllocationTreeTemplate,
    role_bindings: Option<&RoleBindingMap>,
    rounding: TreeRoundingPolicy,
    max_depth_limit: u16,
    look_through: Option<&LookThroughMap>,
) -> Result<CompiledAllocationTree, AllocationCompileError> {
    let content_hash =
        validate_allocation_template(template).map_err(AllocationCompileError::Template)?;

    if let TreeRoundingPolicy::LargestRemainder { target_scale } = rounding
        && target_scale > MAX_SCALE
    {
        return Err(AllocationCompileError::InvalidRoundingScale {
            target_scale,
            max_scale: MAX_SCALE,
        });
    }

    let one = Decimal::ONE;
    let mut max_depth_seen: u16 = 0;
    let mut leaves: Vec<RawLeaf> = Vec::new();
    for child in &template.root_children {
        walk_node(
            child,
            one,
            0,
            1,
            max_depth_limit,
            role_bindings,
            rounding,
            &mut max_depth_seen,
            &mut leaves,
        )?;
    }

    let (exposures, effective_scale) = aggregate_exposures(leaves, rounding)?;

    let mut unbound_roles: Vec<NodeRole> = exposures
        .iter()
        .filter(|e| e.kind == ExposureKind::Role)
        .filter_map(|e| e.role.clone())
        .collect();
    unbound_roles.sort();
    unbound_roles.dedup();

    let mut cash_sum =
        FixedDecimal::zero(effective_scale).map_err(AllocationCompileError::Domain)?;
    let mut has_cash = false;
    for exp in &exposures {
        if exp.kind == ExposureKind::CashReserve {
            has_cash = true;
            cash_sum = cash_sum
                .checked_add(exp.weight.value())
                .map_err(AllocationCompileError::Domain)?;
        }
    }
    let cash_buffer_weight = if has_cash {
        Some(Weight::from_decimal(cash_sum).map_err(AllocationCompileError::Snapshot)?)
    } else {
        None
    };

    let look_through_exposures = match look_through {
        None => None,
        Some(table) => Some(resolve_look_through_exposures(&exposures, table, rounding)?),
    };

    Ok(CompiledAllocationTree {
        template_id: template.template_id.clone(),
        version: template.version.clone(),
        content_hash,
        sleeve_default: template.sleeve_default,
        is_synthetic_template: template.is_synthetic_template,
        effective_scale,
        rounding_policy: rounding,
        max_depth: max_depth_seen,
        exposures,
        look_through_exposures,
        cash_buffer_weight,
        unbound_roles,
        cloned_from_template_id: template.cloned_from_template_id.clone(),
        cloned_from_version: template.cloned_from_version.clone(),
        cloned_from_hash: template.cloned_from_hash.clone(),
    })
}

fn resolve_look_through_exposures(
    exposures: &[TargetExposure],
    table: &LookThroughMap,
    rounding: TreeRoundingPolicy,
) -> Result<Vec<TargetExposure>, AllocationCompileError> {
    let mut expanded: Vec<RawLeaf> = Vec::new();
    for exp in exposures {
        if exp.kind == ExposureKind::Instrument
            && let Some(constituents) = table.get(&exp.key)
        {
            if constituents.is_empty() {
                return Err(AllocationCompileError::InvalidLookThrough {
                    symbol: exp.key.clone(),
                    reason: "constituent list must not be empty".to_string(),
                });
            }
            let c_scale = constituents[0].1.scale();
            let mut c_sum = FixedDecimal::zero(c_scale).map_err(AllocationCompileError::Domain)?;
            for (_, cw) in constituents {
                c_sum = c_sum
                    .checked_add(cw.value())
                    .map_err(AllocationCompileError::Domain)?;
            }
            let one = FixedDecimal::one(c_scale).map_err(AllocationCompileError::Domain)?;
            if c_sum
                .checked_cmp(&one)
                .map_err(AllocationCompileError::Domain)?
                != std::cmp::Ordering::Equal
            {
                return Err(AllocationCompileError::InvalidLookThrough {
                    symbol: exp.key.clone(),
                    reason: format!(
                        "constituent weights sum to {}, expected 1",
                        c_sum.to_decimal_string()
                    ),
                });
            }

            let combined_scale = exp
                .weight
                .scale()
                .checked_add(c_scale)
                .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
            if matches!(rounding, TreeRoundingPolicy::Exact) && combined_scale > MAX_SCALE {
                return Err(AllocationCompileError::PrecisionOverflow {
                    required_scale: combined_scale,
                    max_scale: MAX_SCALE,
                });
            }
            let exp_dec = Decimal::try_from_i128_with_scale(
                exp.weight.value().mantissa(),
                u32::from(exp.weight.scale()),
            )
            .map_err(|_| AllocationCompileError::Domain(DomainError::Overflow))?;
            for (const_key, cw) in constituents {
                let cw_dec =
                    Decimal::try_from_i128_with_scale(cw.value().mantissa(), u32::from(cw.scale()))
                        .map_err(|_| AllocationCompileError::Domain(DomainError::Overflow))?;
                let w_dec = exp_dec
                    .checked_mul(cw_dec)
                    .ok_or(AllocationCompileError::Domain(DomainError::Overflow))?;
                let node_ids = if exp.source_node_ids.is_empty() {
                    let fallback_id = AllocationNodeId::parse("look_through").map_err(|e| {
                        AllocationCompileError::Template(AllocationTreeError::Serialization(
                            e.to_string(),
                        ))
                    })?;
                    vec![fallback_id]
                } else {
                    exp.source_node_ids.clone()
                };
                expanded.push(RawLeaf {
                    key: const_key.trim().to_ascii_uppercase(),
                    kind: ExposureKind::Instrument,
                    weight_dec: w_dec,
                    scale: combined_scale,
                    node_ids,
                    role: exp.role.clone(),
                    instrument_class: exp.instrument_class,
                });
            }
        } else {
            let exp_dec = Decimal::try_from_i128_with_scale(
                exp.weight.value().mantissa(),
                u32::from(exp.weight.scale()),
            )
            .map_err(|_| AllocationCompileError::Domain(DomainError::Overflow))?;
            let node_ids = if exp.source_node_ids.is_empty() {
                let fallback_id = AllocationNodeId::parse("leaf").map_err(|e| {
                    AllocationCompileError::Template(AllocationTreeError::Serialization(
                        e.to_string(),
                    ))
                })?;
                vec![fallback_id]
            } else {
                exp.source_node_ids.clone()
            };
            expanded.push(RawLeaf {
                key: exp.key.clone(),
                kind: exp.kind,
                weight_dec: exp_dec,
                scale: exp.weight.scale(),
                node_ids,
                role: exp.role.clone(),
                instrument_class: exp.instrument_class,
            });
        }
    }
    let (res, _) = aggregate_exposures(expanded, rounding)?;
    Ok(res)
}

/// Validates a compiled allocation tree against a compiled Strategy DSL document fail-closed.
///
/// Rejects any tree with unbound `Role` leaves and verifies every concrete `Instrument`
/// satisfies the DSL's [`UniverseSelector`].
pub fn validate_tree_against_strategy_dsl(
    tree: &CompiledAllocationTree,
    dsl: &CompiledStrategyIr,
) -> Result<(), AllocationCompileError> {
    if !tree.unbound_roles.is_empty() {
        return Err(AllocationCompileError::UnboundRolesPresent {
            roles: tree.unbound_roles.clone(),
        });
    }

    for exp in &tree.exposures {
        if exp.kind != ExposureKind::Instrument {
            continue;
        }
        let class =
            exp.instrument_class
                .ok_or_else(|| AllocationCompileError::UniverseViolation {
                    symbol: exp.key.clone(),
                    reason: "missing instrument_class".to_string(),
                })?;
        match &dsl.universe {
            UniverseSelector::StaticList {
                symbols,
                allowed_instrument_classes,
            } => {
                if !symbols
                    .iter()
                    .any(|s| s.trim().eq_ignore_ascii_case(&exp.key))
                {
                    return Err(AllocationCompileError::UniverseViolation {
                        symbol: exp.key.clone(),
                        reason: "symbol not in strategy static universe".to_string(),
                    });
                }
                if !allowed_instrument_classes.contains(&class) {
                    return Err(AllocationCompileError::UniverseViolation {
                        symbol: exp.key.clone(),
                        reason: "instrument class not permitted by strategy universe".to_string(),
                    });
                }
            }
            UniverseSelector::ByInstrumentClass {
                allowed_instrument_classes,
            } => {
                if !allowed_instrument_classes.contains(&class) {
                    return Err(AllocationCompileError::UniverseViolation {
                        symbol: exp.key.clone(),
                        reason: "instrument class not permitted by strategy universe".to_string(),
                    });
                }
            }
        }
    }
    Ok(())
}

#[cfg(test)]
mod tests {
    use maxfolio_domain::{
        AllocationTreeNode, Cadence, CapabilityDeclaration, CurrencyCode, ExecutionFeature,
        MarketDataCapability, RebalanceTrigger, RiskModelKind, SignalOp, StrategyDslDocument,
        StrategyId, StrategyPreferences, TaxAwarenessMode, WeightingBlock, compile_strategy_doc,
    };
    use proptest::prelude::*;

    use super::*;

    fn node_id(s: &str) -> Result<AllocationNodeId, Box<dyn std::error::Error>> {
        Ok(AllocationNodeId::parse(s)?)
    }

    fn w(s: &str, scale: u8) -> Result<Weight, Box<dyn std::error::Error>> {
        Ok(Weight::parse(s, scale)?)
    }

    fn three_fund_role_template() -> Result<AllocationTreeTemplate, Box<dyn std::error::Error>> {
        Ok(AllocationTreeTemplate {
            schema_version: "1.0.0".to_string(),
            template_id: "three_fund_passive".to_string(),
            version: "1.0.0".to_string(),
            name: "Three-Fund Passive".to_string(),
            is_synthetic_template: true,
            sleeve_default: true,
            root_children: vec![
                AllocationTreeNode {
                    node_id: node_id("us_eq")?,
                    label: "US Equity".to_string(),
                    weight: w("0.6000", 4)?,
                    node: AllocationNodeKind::Role {
                        role: NodeRole::UsEquity,
                        description: None,
                    },
                },
                AllocationTreeNode {
                    node_id: node_id("intl_eq")?,
                    label: "Intl Equity".to_string(),
                    weight: w("0.2000", 4)?,
                    node: AllocationNodeKind::Role {
                        role: NodeRole::IntlEquity,
                        description: None,
                    },
                },
                AllocationTreeNode {
                    node_id: node_id("bond")?,
                    label: "Broad Bond".to_string(),
                    weight: w("0.2000", 4)?,
                    node: AllocationNodeKind::Role {
                        role: NodeRole::BroadBond,
                        description: None,
                    },
                },
            ],
            cloned_from_template_id: None,
            cloned_from_version: None,
            cloned_from_hash: None,
            provenance_source: "test".to_string(),
            declared_content_hash: None,
        })
    }

    fn synth_bindings() -> RoleBindingMap {
        let mut m = RoleBindingMap::new();
        m.insert(
            NodeRole::UsEquity,
            RoleBinding {
                symbol: "SYNT_US".to_string(),
                instrument_class: InstrumentClass::Etf,
            },
        );
        m.insert(
            NodeRole::IntlEquity,
            RoleBinding {
                symbol: "SYNT_INTL".to_string(),
                instrument_class: InstrumentClass::Etf,
            },
        );
        m.insert(
            NodeRole::BroadBond,
            RoleBinding {
                symbol: "SYNT_BOND".to_string(),
                instrument_class: InstrumentClass::Etf,
            },
        );
        m
    }

    #[test]
    fn compiles_role_based_three_fund_unbound_and_bound() -> Result<(), Box<dyn std::error::Error>>
    {
        let tpl = three_fund_role_template()?;
        let unbound = compile_allocation_tree(&tpl, None, TreeRoundingPolicy::Exact, 6, None)?;
        assert_eq!(unbound.unbound_roles.len(), 3);
        assert_eq!(unbound.exposures.len(), 3);
        assert_eq!(unbound.cash_buffer_weight, None);

        let bound = compile_allocation_tree(
            &tpl,
            Some(&synth_bindings()),
            TreeRoundingPolicy::Exact,
            6,
            None,
        )?;
        assert!(bound.unbound_roles.is_empty());
        assert_eq!(bound.exposures.len(), 3);
        assert_eq!(bound.exposures[0].key, "SYNT_BOND");
        assert_eq!(bound.exposures[0].weight.to_decimal_string(), "0.2000");
        assert_eq!(bound.exposures[2].key, "SYNT_US");
        assert_eq!(bound.exposures[2].weight.to_decimal_string(), "0.6000");
        Ok(())
    }

    #[test]
    fn nested_tree_exact_mul_and_cash_buffer() -> Result<(), Box<dyn std::error::Error>> {
        let tpl = AllocationTreeTemplate {
            schema_version: "1.0.0".to_string(),
            template_id: "nested_synth".to_string(),
            version: "1.0.0".to_string(),
            name: "Nested".to_string(),
            is_synthetic_template: true,
            sleeve_default: true,
            root_children: vec![
                AllocationTreeNode {
                    node_id: node_id("equities")?,
                    label: "Equities".to_string(),
                    weight: w("0.8000", 4)?,
                    node: AllocationNodeKind::Subtree {
                        children: vec![
                            AllocationTreeNode {
                                node_id: node_id("eq_us")?,
                                label: "US".to_string(),
                                weight: w("0.7500", 4)?,
                                node: AllocationNodeKind::Instrument {
                                    symbol: "SYNT_US".to_string(),
                                    role: Some(NodeRole::UsEquity),
                                    instrument_class: InstrumentClass::Etf,
                                },
                            },
                            AllocationTreeNode {
                                node_id: node_id("eq_intl")?,
                                label: "Intl".to_string(),
                                weight: w("0.2500", 4)?,
                                node: AllocationNodeKind::Instrument {
                                    symbol: "SYNT_INTL".to_string(),
                                    role: Some(NodeRole::IntlEquity),
                                    instrument_class: InstrumentClass::Etf,
                                },
                            },
                        ],
                    },
                },
                AllocationTreeNode {
                    node_id: node_id("cash")?,
                    label: "Reserve".to_string(),
                    weight: w("0.2000", 4)?,
                    node: AllocationNodeKind::CashReserve {
                        currency: CurrencyCode::parse("USD")?,
                        reserve_label: "operating".to_string(),
                    },
                },
            ],
            cloned_from_template_id: None,
            cloned_from_version: None,
            cloned_from_hash: None,
            provenance_source: "test".to_string(),
            declared_content_hash: None,
        };
        let compiled = compile_allocation_tree(&tpl, None, TreeRoundingPolicy::Exact, 6, None)?;
        assert_eq!(compiled.max_depth, 2);
        assert_eq!(compiled.effective_scale, 8);
        assert_eq!(
            compiled
                .cash_buffer_weight
                .map(|c| c.to_decimal_string())
                .as_deref(),
            Some("0.20000000")
        );
        let us = compiled
            .exposures
            .iter()
            .find(|e| e.key == "SYNT_US")
            .ok_or("missing SYNT_US exposure")?;
        assert_eq!(us.weight.to_decimal_string(), "0.60000000");
        Ok(())
    }

    #[test]
    fn exact_mode_fails_closed_when_scale_exceeds_max_scale()
    -> Result<(), Box<dyn std::error::Error>> {
        // Depth 4 * scale 4 = scale 16 > MAX_SCALE (12)
        let leaf = AllocationTreeNode {
            node_id: node_id("l4")?,
            label: "Leaf".to_string(),
            weight: w("1.0000", 4)?,
            node: AllocationNodeKind::Role {
                role: NodeRole::UsEquity,
                description: None,
            },
        };
        let l3 = AllocationTreeNode {
            node_id: node_id("l3")?,
            label: "L3".to_string(),
            weight: w("1.0000", 4)?,
            node: AllocationNodeKind::Subtree {
                children: vec![leaf],
            },
        };
        let l2 = AllocationTreeNode {
            node_id: node_id("l2")?,
            label: "L2".to_string(),
            weight: w("1.0000", 4)?,
            node: AllocationNodeKind::Subtree { children: vec![l3] },
        };
        let l1 = AllocationTreeNode {
            node_id: node_id("l1")?,
            label: "L1".to_string(),
            weight: w("1.0000", 4)?,
            node: AllocationNodeKind::Subtree { children: vec![l2] },
        };
        let tpl = AllocationTreeTemplate {
            schema_version: "1.0.0".to_string(),
            template_id: "deep".to_string(),
            version: "1.0.0".to_string(),
            name: "Deep".to_string(),
            is_synthetic_template: true,
            sleeve_default: true,
            root_children: vec![l1],
            cloned_from_template_id: None,
            cloned_from_version: None,
            cloned_from_hash: None,
            provenance_source: "test".to_string(),
            declared_content_hash: None,
        };
        let err = compile_allocation_tree(&tpl, None, TreeRoundingPolicy::Exact, 8, None);
        assert!(matches!(
            err,
            Err(AllocationCompileError::PrecisionOverflow { .. })
        ));

        // Opt-in largest-remainder succeeds!
        let rounded = compile_allocation_tree(
            &tpl,
            None,
            TreeRoundingPolicy::LargestRemainder { target_scale: 4 },
            8,
            None,
        )?;
        assert_eq!(rounded.exposures[0].weight.to_decimal_string(), "1.0000");
        Ok(())
    }

    #[test]
    fn strategy_dsl_validation_fails_closed_on_unbound_roles()
    -> Result<(), Box<dyn std::error::Error>> {
        let tpl = three_fund_role_template()?;
        let dsl_doc = StrategyDslDocument {
            schema_version: "1.0.0".to_string(),
            strategy_id: StrategyId::parse("strat-three-fund")?,
            version: "1.0.0".to_string(),
            universe: UniverseSelector::StaticList {
                symbols: vec![
                    "SYNT_US".to_string(),
                    "SYNT_INTL".to_string(),
                    "SYNT_BOND".to_string(),
                ],
                allowed_instrument_classes: vec![InstrumentClass::Etf],
            },
            capabilities: CapabilityDeclaration {
                required_instruments: [InstrumentClass::Etf].into_iter().collect(),
                required_market_data: [MarketDataCapability::EndOfDayPrices].into_iter().collect(),
                required_execution_features: [ExecutionFeature::LimitOrders].into_iter().collect(),
                required_risk_models: [RiskModelKind::BasicExposure].into_iter().collect(),
                allowed_execution_modes: [maxfolio_domain::ExecutionMode::LocalSimulation]
                    .into_iter()
                    .collect(),
            },
            signals: vec![SignalOp::EqualWeight],
            construction: WeightingBlock::FixedWeights {
                min_cash_buffer_bps: 0,
            },
            rebalance_trigger: RebalanceTrigger::Calendar {
                cadence: Cadence::Monthly,
            },
            preferences: StrategyPreferences {
                tax_awareness_mode: TaxAwarenessMode::TaxAware,
                max_turnover_annual_bps: 2000,
            },
            declared_content_hash: None,
        };
        let dsl_ir = compile_strategy_doc(dsl_doc, None, None)?;

        let unbound = compile_allocation_tree(&tpl, None, TreeRoundingPolicy::Exact, 6, None)?;
        assert!(matches!(
            validate_tree_against_strategy_dsl(&unbound, &dsl_ir),
            Err(AllocationCompileError::UnboundRolesPresent { .. })
        ));

        let bound = compile_allocation_tree(
            &tpl,
            Some(&synth_bindings()),
            TreeRoundingPolicy::Exact,
            6,
            None,
        )?;
        assert!(validate_tree_against_strategy_dsl(&bound, &dsl_ir).is_ok());
        Ok(())
    }

    proptest! {
        #[test]
        fn prop_largest_remainder_conserves_unit_sum(a in 0u32..=10_000u32, b in 0u32..=10_000u32) {
            prop_assume!(a + b <= 10_000);
            let c = 10_000 - a - b;
            let (Ok(da), Ok(db), Ok(dc)) = (
                Decimal::try_from_i128_with_scale(i128::from(a), 4),
                Decimal::try_from_i128_with_scale(i128::from(b), 4),
                Decimal::try_from_i128_with_scale(i128::from(c), 4),
            ) else {
                prop_assert!(false, "decimal conversion failed");
                return Ok(());
            };
            let items = vec![
                ("a".to_string(), da),
                ("b".to_string(), db),
                ("c".to_string(), dc),
            ];
            let Ok(rounded) = round_largest_remainder(&items, 2) else {
                prop_assert!(false, "round_largest_remainder failed");
                return Ok(());
            };
            let sum: i128 = rounded.iter().map(|(_, m)| *m).sum();
            prop_assert_eq!(sum, 100);
            prop_assert!(rounded.iter().all(|(_, m)| *m >= 0));
        }

        #[test]
        fn prop_two_level_exact_flattening_sums_to_one(
            p1 in 0u32..=100u32,
            c1 in 0u32..=100u32,
            c2 in 0u32..=100u32,
        ) {
            let p2 = 100 - p1;
            let make_w = |v: u32| Weight::parse(&format!("{}.{:02}", v / 100, v % 100), 2);
            let (
                Ok(id_p1), Ok(id_c1a), Ok(id_c1b),
                Ok(id_p2), Ok(id_c2a), Ok(id_c2b),
                Ok(wp1), Ok(wc1a), Ok(wc1b),
                Ok(wp2), Ok(wc2a), Ok(wc2b),
            ) = (
                node_id("p1"), node_id("c1a"), node_id("c1b"),
                node_id("p2"), node_id("c2a"), node_id("c2b"),
                make_w(p1), make_w(c1), make_w(100 - c1),
                make_w(p2), make_w(c2), make_w(100 - c2),
            ) else {
                prop_assert!(false, "fixture construction failed");
                return Ok(());
            };
            let tpl = AllocationTreeTemplate {
                schema_version: "1.0.0".to_string(),
                template_id: "prop_nested".to_string(),
                version: "1.0.0".to_string(),
                name: "Prop Nested".to_string(),
                is_synthetic_template: true,
                sleeve_default: true,
                root_children: vec![
                    AllocationTreeNode {
                        node_id: id_p1,
                        label: "P1".to_string(),
                        weight: wp1,
                        node: AllocationNodeKind::Subtree {
                            children: vec![
                                AllocationTreeNode {
                                    node_id: id_c1a,
                                    label: "C1A".to_string(),
                                    weight: wc1a,
                                    node: AllocationNodeKind::Role { role: NodeRole::UsEquity, description: None },
                                },
                                AllocationTreeNode {
                                    node_id: id_c1b,
                                    label: "C1B".to_string(),
                                    weight: wc1b,
                                    node: AllocationNodeKind::Role { role: NodeRole::IntlEquity, description: None },
                                },
                            ],
                        },
                    },
                    AllocationTreeNode {
                        node_id: id_p2,
                        label: "P2".to_string(),
                        weight: wp2,
                        node: AllocationNodeKind::Subtree {
                            children: vec![
                                AllocationTreeNode {
                                    node_id: id_c2a,
                                    label: "C2A".to_string(),
                                    weight: wc2a,
                                    node: AllocationNodeKind::Role { role: NodeRole::BroadBond, description: None },
                                },
                                AllocationTreeNode {
                                    node_id: id_c2b,
                                    label: "C2B".to_string(),
                                    weight: wc2b,
                                    node: AllocationNodeKind::Role { role: NodeRole::ShortDurationBond, description: None },
                                },
                            ],
                        },
                    },
                ],
                cloned_from_template_id: None,
                cloned_from_version: None,
                cloned_from_hash: None,
                provenance_source: "proptest".to_string(),
                declared_content_hash: None,
            };
            let Ok(compiled) = compile_allocation_tree(&tpl, None, TreeRoundingPolicy::Exact, 6, None) else {
                prop_assert!(false, "compile failed");
                return Ok(());
            };
            let Ok(mut sum) = FixedDecimal::zero(compiled.effective_scale) else {
                prop_assert!(false, "zero failed");
                return Ok(());
            };
            for e in &compiled.exposures {
                let Ok(next) = sum.checked_add(e.weight.value()) else {
                    prop_assert!(false, "checked_add failed");
                    return Ok(());
                };
                sum = next;
            }
            let Ok(one) = FixedDecimal::one(compiled.effective_scale) else {
                prop_assert!(false, "one failed");
                return Ok(());
            };
            prop_assert_eq!(sum, one);
        }
    }
}
