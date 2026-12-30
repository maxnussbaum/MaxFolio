//! Declarative, versioned, account-agnostic allocation tree templates (`M09a`, `Q22`, `Q23`,
//! `Q605`, `Q610`, `Q630`, `Q663`-`Q666`).
//!
//! Pure, zero-I/O data model supporting nested subtrees, instrument leaves, cash reserves,
//! and ticker-agnostic role placeholders. Enforces simplex weight sums per parent via
//! [`AllocationGroup`], rejects duplicate node IDs (preventing aliasing/cycles), forbids
//! hardcoded account bindings fail-closed, and pins canonical SHA-256 content hashes.

use std::collections::BTreeSet;
use std::fmt;

use serde::{Deserialize, Serialize};

use crate::capability::InstrumentClass;
use crate::identity::{AllocationNodeId, ContentHash, sha256_hex};
use crate::snapshot::{AllocationEntry, AllocationGroup, SnapshotError, Weight};
use crate::units::CurrencyCode;

/// Supported declarative template input formats (ADR 017, Q663).
#[derive(Copy, Clone, Debug, PartialEq, Eq, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum TemplateFormat {
    Toml,
    Json,
    Yaml,
}

/// Abstract asset-class or strategy role for ticker-agnostic templates (Q27, Q610, Q630).
#[derive(Clone, Debug, PartialEq, Eq, PartialOrd, Ord, Hash, Serialize, Deserialize)]
#[serde(rename_all = "snake_case")]
pub enum NodeRole {
    UsEquity,
    IntlEquity,
    BroadBond,
    ShortDurationBond,
    CashEquivalent,
    Custom(String),
}

impl NodeRole {
    /// Canonical lowercase key string used in exposure aggregation and bindings.
    pub fn as_key(&self) -> String {
        match self {
            Self::UsEquity => "us_equity".to_string(),
            Self::IntlEquity => "intl_equity".to_string(),
            Self::BroadBond => "broad_bond".to_string(),
            Self::ShortDurationBond => "short_duration_bond".to_string(),
            Self::CashEquivalent => "cash_equivalent".to_string(),
            Self::Custom(name) => format!("custom:{name}"),
        }
    }
}

impl fmt::Display for NodeRole {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        f.write_str(&self.as_key())
    }
}

/// Kind of node inside a nested [`AllocationTreeTemplate`].
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(tag = "kind", rename_all = "snake_case", deny_unknown_fields)]
pub enum AllocationNodeKind {
    /// Nested allocation subtree whose children must sum strictly to `1`.
    Subtree { children: Vec<AllocationTreeNode> },
    /// Concrete instrument leaf (e.g., synthetic ticker in tests or private external config).
    Instrument {
        symbol: String,
        #[serde(default)]
        role: Option<NodeRole>,
        instrument_class: InstrumentClass,
    },
    /// Explicit cash reserve or cash-equivalent leaf (Q31).
    CashReserve {
        currency: CurrencyCode,
        reserve_label: String,
    },
    /// Ticker-agnostic role placeholder leaf bound at compile time (Q27, Q610, Q630).
    Role {
        role: NodeRole,
        #[serde(default)]
        description: Option<String>,
    },
}

/// Single node in a nested allocation tree.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AllocationTreeNode {
    pub node_id: AllocationNodeId,
    pub label: String,
    pub weight: Weight,
    pub node: AllocationNodeKind,
}

fn default_true() -> bool {
    true
}

/// Versioned, cloneable, account-agnostic allocation tree template.
#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct AllocationTreeTemplate {
    pub schema_version: String,
    pub template_id: String,
    pub version: String,
    pub name: String,
    #[serde(default)]
    pub is_synthetic_template: bool,
    /// Defaults to `true` so simple passive portfolios use the hidden 100% single sleeve (Q605).
    #[serde(default = "default_true")]
    pub sleeve_default: bool,
    pub root_children: Vec<AllocationTreeNode>,
    #[serde(default)]
    pub cloned_from_template_id: Option<String>,
    #[serde(default)]
    pub cloned_from_version: Option<String>,
    #[serde(default)]
    pub cloned_from_hash: Option<ContentHash>,
    pub provenance_source: String,
    #[serde(default)]
    pub declared_content_hash: Option<ContentHash>,
}

/// Fail-closed validation errors for allocation tree templates.
#[derive(Debug, Clone, PartialEq, Eq)]
pub enum AllocationTreeError {
    ParseError(String),
    EmptyField {
        field: &'static str,
    },
    EmptyGroup {
        parent_id: AllocationNodeId,
    },
    DuplicateNodeId {
        node_id: AllocationNodeId,
    },
    HardcodedAccountRejected {
        location: String,
        value: String,
    },
    Snapshot(SnapshotError),
    InvalidRole {
        reason: String,
    },
    ContentHashMismatch {
        declared: ContentHash,
        computed: ContentHash,
    },
    Serialization(String),
}

impl fmt::Display for AllocationTreeError {
    fn fmt(&self, f: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::ParseError(msg) => write!(f, "allocation tree parse error: {msg}"),
            Self::EmptyField { field } => {
                write!(f, "allocation tree field {field} must not be empty")
            }
            Self::EmptyGroup { parent_id } => {
                write!(f, "allocation tree group {parent_id} must not be empty")
            }
            Self::DuplicateNodeId { node_id } => {
                write!(f, "duplicate allocation tree node_id: {node_id}")
            }
            Self::HardcodedAccountRejected { location, value } => write!(
                f,
                "hardcoded account reference rejected at {location}: {value}"
            ),
            Self::Snapshot(err) => write!(f, "allocation weight error: {err}"),
            Self::InvalidRole { reason } => write!(f, "invalid allocation role: {reason}"),
            Self::ContentHashMismatch { declared, computed } => write!(
                f,
                "allocation template content hash mismatch: declared {declared}, computed {computed}"
            ),
            Self::Serialization(msg) => write!(f, "allocation tree serialization error: {msg}"),
        }
    }
}

impl std::error::Error for AllocationTreeError {}

/// Disallowed raw field names indicating hardcoded account coupling.
const FORBIDDEN_ACCOUNT_KEYS: &[&str] = &[
    "account_id",
    "account_ids",
    "account_number",
    "brokerage_account",
    "physical_account",
    "account_ref",
];

fn contains_forbidden_account_pattern(value: &str) -> bool {
    let lower = value.trim().to_ascii_lowercase();
    lower.starts_with("acct-")
        || lower.starts_with("acct_")
        || lower.starts_with("acc-")
        || lower.starts_with("acc_")
        || lower.starts_with("brokerage-")
        || lower.starts_with("brokerage_")
}

fn scan_raw_value_for_account_keys(
    value: &serde_json::Value,
    path: &str,
) -> Result<(), AllocationTreeError> {
    match value {
        serde_json::Value::Object(map) => {
            for (k, v) in map {
                let lower_key = k.to_ascii_lowercase();
                let next_path = if path.is_empty() {
                    k.clone()
                } else {
                    format!("{path}.{k}")
                };
                if FORBIDDEN_ACCOUNT_KEYS.contains(&lower_key.as_str()) {
                    return Err(AllocationTreeError::HardcodedAccountRejected {
                        location: next_path,
                        value: k.clone(),
                    });
                }
                scan_raw_value_for_account_keys(v, &next_path)?;
            }
        }
        serde_json::Value::Array(items) => {
            for (idx, item) in items.iter().enumerate() {
                scan_raw_value_for_account_keys(item, &format!("{path}[{idx}]"))?;
            }
        }
        _ => {}
    }
    Ok(())
}

/// Parses a declarative TOML, JSON, or YAML allocation template fail-closed.
///
/// Explicitly rejects any forbidden account-binding keys before typed deserialization.
pub fn parse_allocation_template(
    raw: &str,
    format: TemplateFormat,
) -> Result<AllocationTreeTemplate, AllocationTreeError> {
    let generic: serde_json::Value = match format {
        TemplateFormat::Toml => {
            let val: toml::Value =
                toml::from_str(raw).map_err(|e| AllocationTreeError::ParseError(e.to_string()))?;
            serde_json::to_value(val).map_err(|e| AllocationTreeError::ParseError(e.to_string()))?
        }
        TemplateFormat::Json => {
            serde_json::from_str(raw).map_err(|e| AllocationTreeError::ParseError(e.to_string()))?
        }
        TemplateFormat::Yaml => {
            let val: serde_yaml_ng::Value = serde_yaml_ng::from_str(raw)
                .map_err(|e| AllocationTreeError::ParseError(e.to_string()))?;
            serde_json::to_value(val).map_err(|e| AllocationTreeError::ParseError(e.to_string()))?
        }
    };
    scan_raw_value_for_account_keys(&generic, "")?;

    match format {
        TemplateFormat::Toml => {
            toml::from_str(raw).map_err(|e| AllocationTreeError::ParseError(e.to_string()))
        }
        TemplateFormat::Json => {
            serde_json::from_str(raw).map_err(|e| AllocationTreeError::ParseError(e.to_string()))
        }
        TemplateFormat::Yaml => {
            serde_yaml_ng::from_str(raw).map_err(|e| AllocationTreeError::ParseError(e.to_string()))
        }
    }
}

fn validate_role(role: &NodeRole) -> Result<(), AllocationTreeError> {
    if let NodeRole::Custom(name) = role {
        let trimmed = name.trim();
        if trimmed.is_empty() {
            return Err(AllocationTreeError::InvalidRole {
                reason: "custom role name must not be empty".to_string(),
            });
        }
        if contains_forbidden_account_pattern(trimmed) {
            return Err(AllocationTreeError::HardcodedAccountRejected {
                location: "node.role".to_string(),
                value: name.clone(),
            });
        }
    }
    Ok(())
}

fn validate_group(
    parent_id: &AllocationNodeId,
    children: &[AllocationTreeNode],
    seen_ids: &mut BTreeSet<AllocationNodeId>,
) -> Result<(), AllocationTreeError> {
    if children.is_empty() {
        return Err(AllocationTreeError::EmptyGroup {
            parent_id: parent_id.clone(),
        });
    }

    let mut entries = Vec::with_capacity(children.len());
    for child in children {
        let node_id_str = child.node_id.as_str();
        if contains_forbidden_account_pattern(node_id_str) {
            return Err(AllocationTreeError::HardcodedAccountRejected {
                location: "node.node_id".to_string(),
                value: node_id_str.to_string(),
            });
        }
        if child.label.trim().is_empty() {
            return Err(AllocationTreeError::EmptyField {
                field: "node.label",
            });
        }
        if contains_forbidden_account_pattern(&child.label) {
            return Err(AllocationTreeError::HardcodedAccountRejected {
                location: "node.label".to_string(),
                value: child.label.clone(),
            });
        }
        if !seen_ids.insert(child.node_id.clone()) {
            return Err(AllocationTreeError::DuplicateNodeId {
                node_id: child.node_id.clone(),
            });
        }
        entries.push(AllocationEntry::new(child.node_id.clone(), child.weight));

        match &child.node {
            AllocationNodeKind::Subtree {
                children: sub_children,
            } => {
                validate_group(&child.node_id, sub_children, seen_ids)?;
            }
            AllocationNodeKind::Instrument {
                symbol,
                role,
                instrument_class: _,
            } => {
                if symbol.trim().is_empty() {
                    return Err(AllocationTreeError::EmptyField {
                        field: "node.instrument.symbol",
                    });
                }
                if contains_forbidden_account_pattern(symbol) {
                    return Err(AllocationTreeError::HardcodedAccountRejected {
                        location: "node.instrument.symbol".to_string(),
                        value: symbol.clone(),
                    });
                }
                if let Some(r) = role {
                    validate_role(r)?;
                }
            }
            AllocationNodeKind::CashReserve {
                currency: _,
                reserve_label,
            } => {
                if reserve_label.trim().is_empty() {
                    return Err(AllocationTreeError::EmptyField {
                        field: "node.cash_reserve.reserve_label",
                    });
                }
                if contains_forbidden_account_pattern(reserve_label) {
                    return Err(AllocationTreeError::HardcodedAccountRejected {
                        location: "node.cash_reserve.reserve_label".to_string(),
                        value: reserve_label.clone(),
                    });
                }
            }
            AllocationNodeKind::Role { role, description } => {
                validate_role(role)?;
                if let Some(desc) = description
                    && contains_forbidden_account_pattern(desc)
                {
                    return Err(AllocationTreeError::HardcodedAccountRejected {
                        location: "node.role.description".to_string(),
                        value: desc.clone(),
                    });
                }
            }
        }
    }

    AllocationGroup::new(parent_id.clone(), entries).map_err(AllocationTreeError::Snapshot)?;
    Ok(())
}

/// Computes the canonical SHA-256 content hash of a template (ignoring `declared_content_hash`).
pub fn compute_allocation_template_hash(
    template: &AllocationTreeTemplate,
) -> Result<ContentHash, AllocationTreeError> {
    let mut hashable = template.clone();
    hashable.declared_content_hash = None;
    let canonical = serde_json::to_string(&hashable)
        .map_err(|e| AllocationTreeError::Serialization(e.to_string()))?;
    Ok(sha256_hex(canonical.as_bytes()))
}

/// Validates an [`AllocationTreeTemplate`] fail-closed and returns its pinned [`ContentHash`].
pub fn validate_allocation_template(
    template: &AllocationTreeTemplate,
) -> Result<ContentHash, AllocationTreeError> {
    if template.schema_version.trim().is_empty() {
        return Err(AllocationTreeError::EmptyField {
            field: "schema_version",
        });
    }
    if template.template_id.trim().is_empty() {
        return Err(AllocationTreeError::EmptyField {
            field: "template_id",
        });
    }
    if contains_forbidden_account_pattern(&template.template_id) {
        return Err(AllocationTreeError::HardcodedAccountRejected {
            location: "template_id".to_string(),
            value: template.template_id.clone(),
        });
    }
    if template.version.trim().is_empty() {
        return Err(AllocationTreeError::EmptyField { field: "version" });
    }
    if template.name.trim().is_empty() {
        return Err(AllocationTreeError::EmptyField { field: "name" });
    }
    if template.provenance_source.trim().is_empty() {
        return Err(AllocationTreeError::EmptyField {
            field: "provenance_source",
        });
    }

    let root_id = AllocationNodeId::parse("root")
        .map_err(|e| AllocationTreeError::Serialization(e.to_string()))?;
    let mut seen_ids = BTreeSet::new();
    seen_ids.insert(root_id.clone());
    validate_group(&root_id, &template.root_children, &mut seen_ids)?;

    let computed = compute_allocation_template_hash(template)?;
    if let Some(ref declared) = template.declared_content_hash
        && declared != &computed
    {
        return Err(AllocationTreeError::ContentHashMismatch {
            declared: declared.clone(),
            computed,
        });
    }
    Ok(computed)
}

/// Clones an existing validated template into a new immutable version with lineage pinned
/// to the source template's ID, version, and validated [`ContentHash`].
pub fn clone_allocation_template(
    source: &AllocationTreeTemplate,
    new_template_id: String,
    new_version: String,
    new_name: Option<String>,
    override_children: Option<Vec<AllocationTreeNode>>,
) -> Result<AllocationTreeTemplate, AllocationTreeError> {
    let source_hash = validate_allocation_template(source)?;
    let cloned = AllocationTreeTemplate {
        schema_version: source.schema_version.clone(),
        template_id: new_template_id,
        version: new_version,
        name: new_name.unwrap_or_else(|| source.name.clone()),
        is_synthetic_template: source.is_synthetic_template,
        sleeve_default: source.sleeve_default,
        root_children: override_children.unwrap_or_else(|| source.root_children.clone()),
        cloned_from_template_id: Some(source.template_id.clone()),
        cloned_from_version: Some(source.version.clone()),
        cloned_from_hash: Some(source_hash),
        provenance_source: source.provenance_source.clone(),
        declared_content_hash: None,
    };
    let _ = validate_allocation_template(&cloned)?;
    Ok(cloned)
}

#[cfg(test)]
mod tests {
    use proptest::prelude::*;

    use super::*;

    fn node_id(s: &str) -> Result<AllocationNodeId, Box<dyn std::error::Error>> {
        Ok(AllocationNodeId::parse(s)?)
    }

    fn w(s: &str, scale: u8) -> Result<Weight, Box<dyn std::error::Error>> {
        Ok(Weight::parse(s, scale)?)
    }

    fn role_three_fund() -> Result<AllocationTreeTemplate, Box<dyn std::error::Error>> {
        Ok(AllocationTreeTemplate {
            schema_version: "1.0.0".to_string(),
            template_id: "three_fund_passive".to_string(),
            version: "1.0.0".to_string(),
            name: "Three-Fund Passive (Role-Based)".to_string(),
            is_synthetic_template: true,
            sleeve_default: true,
            root_children: vec![
                AllocationTreeNode {
                    node_id: node_id("us_eq")?,
                    label: "US Equity".to_string(),
                    weight: w("0.6000", 4)?,
                    node: AllocationNodeKind::Role {
                        role: NodeRole::UsEquity,
                        description: Some("Broad US equity exposure".to_string()),
                    },
                },
                AllocationTreeNode {
                    node_id: node_id("intl_eq")?,
                    label: "International Equity".to_string(),
                    weight: w("0.2000", 4)?,
                    node: AllocationNodeKind::Role {
                        role: NodeRole::IntlEquity,
                        description: Some("Broad ex-US equity exposure".to_string()),
                    },
                },
                AllocationTreeNode {
                    node_id: node_id("bond")?,
                    label: "Broad Bond".to_string(),
                    weight: w("0.2000", 4)?,
                    node: AllocationNodeKind::Role {
                        role: NodeRole::BroadBond,
                        description: Some("Broad investment-grade fixed income".to_string()),
                    },
                },
            ],
            cloned_from_template_id: None,
            cloned_from_version: None,
            cloned_from_hash: None,
            provenance_source: "maxfolio-canonical-fixture".to_string(),
            declared_content_hash: None,
        })
    }

    #[test]
    fn validates_and_hashes_role_based_three_fund() -> Result<(), Box<dyn std::error::Error>> {
        let tpl = role_three_fund()?;
        let h1 = validate_allocation_template(&tpl)?;
        let h2 = validate_allocation_template(&tpl)?;
        assert_eq!(h1, h2);
        Ok(())
    }

    #[test]
    fn rejects_invalid_weight_sum() -> Result<(), Box<dyn std::error::Error>> {
        let mut tpl = role_three_fund()?;
        tpl.root_children[0].weight = w("0.7000", 4)?;
        let err = validate_allocation_template(&tpl);
        assert!(matches!(
            err,
            Err(AllocationTreeError::Snapshot(
                SnapshotError::WeightSumMismatch { .. }
            ))
        ));
        Ok(())
    }

    #[test]
    fn rejects_duplicate_node_ids_across_levels() -> Result<(), Box<dyn std::error::Error>> {
        let mut tpl = role_three_fund()?;
        tpl.root_children[0] = AllocationTreeNode {
            node_id: node_id("eq_bucket")?,
            label: "Equity Bucket".to_string(),
            weight: w("0.6000", 4)?,
            node: AllocationNodeKind::Subtree {
                children: vec![AllocationTreeNode {
                    node_id: node_id("bond")?, // duplicates root sibling
                    label: "Shadow Bond".to_string(),
                    weight: w("1.0000", 4)?,
                    node: AllocationNodeKind::Role {
                        role: NodeRole::UsEquity,
                        description: None,
                    },
                }],
            },
        };
        let err = validate_allocation_template(&tpl);
        assert!(matches!(
            err,
            Err(AllocationTreeError::DuplicateNodeId { .. })
        ));
        Ok(())
    }

    #[test]
    fn rejects_hardcoded_account_key_in_raw_json_and_yaml() {
        let json = r#"{
            "schema_version": "1.0.0",
            "template_id": "bad",
            "version": "1.0.0",
            "name": "Bad",
            "account_id": "acct-123",
            "provenance_source": "test",
            "root_children": []
        }"#;
        let err = parse_allocation_template(json, TemplateFormat::Json);
        assert!(matches!(
            err,
            Err(AllocationTreeError::HardcodedAccountRejected { .. })
        ));

        let yaml = "schema_version: '1.0.0'\ntemplate_id: bad\naccount_id: acct-123\n";
        let err_yaml = parse_allocation_template(yaml, TemplateFormat::Yaml);
        assert!(matches!(
            err_yaml,
            Err(AllocationTreeError::HardcodedAccountRejected { .. })
        ));
    }

    #[test]
    fn rejects_hardcoded_account_pattern_in_node_id() -> Result<(), Box<dyn std::error::Error>> {
        let mut tpl = role_three_fund()?;
        tpl.root_children[0].node_id = node_id("acct-401k-us")?;
        let err = validate_allocation_template(&tpl);
        assert!(matches!(
            err,
            Err(AllocationTreeError::HardcodedAccountRejected { .. })
        ));
        Ok(())
    }

    #[test]
    fn clone_pins_lineage_and_changes_hash_when_modified() -> Result<(), Box<dyn std::error::Error>>
    {
        let src = role_three_fund()?;
        let src_hash = validate_allocation_template(&src)?;

        let mut override_children = src.root_children.clone();
        override_children[0].weight = w("0.7000", 4)?;
        override_children[2].weight = w("0.1000", 4)?;

        let cloned = clone_allocation_template(
            &src,
            "three_fund_growth".to_string(),
            "1.1.0".to_string(),
            Some("Growth 70/20/10".to_string()),
            Some(override_children),
        )?;

        assert_eq!(
            cloned.cloned_from_template_id.as_deref(),
            Some("three_fund_passive")
        );
        assert_eq!(cloned.cloned_from_version.as_deref(), Some("1.0.0"));
        assert_eq!(cloned.cloned_from_hash.as_ref(), Some(&src_hash));

        let clone_hash = validate_allocation_template(&cloned)?;
        assert_ne!(src_hash, clone_hash);
        Ok(())
    }

    #[test]
    fn json_toml_and_yaml_parse_to_identical_hash() -> Result<(), Box<dyn std::error::Error>> {
        let tpl = role_three_fund()?;
        let json = serde_json::to_string(&tpl)?;
        let toml_str = toml::to_string(&tpl)?;
        let yaml_str = serde_yaml_ng::to_string(&tpl)?;

        let p_json = parse_allocation_template(&json, TemplateFormat::Json)?;
        let p_toml = parse_allocation_template(&toml_str, TemplateFormat::Toml)?;
        let p_yaml = parse_allocation_template(&yaml_str, TemplateFormat::Yaml)?;

        let h_json = validate_allocation_template(&p_json)?;
        let h_toml = validate_allocation_template(&p_toml)?;
        let h_yaml = validate_allocation_template(&p_yaml)?;
        assert_eq!(h_json, h_toml);
        assert_eq!(h_json, h_yaml);
        Ok(())
    }

    proptest! {
        #[test]
        fn prop_three_child_simplex_always_validates(a in 0u32..=10_000u32, b in 0u32..=10_000u32) {
            prop_assume!(a + b <= 10_000);
            let c = 10_000 - a - b;
            let Ok(mut tpl) = role_three_fund() else {
                prop_assert!(false, "fixture failed");
                return Ok(());
            };
            let Ok(wa) = Weight::parse(&format!("{}.{:04}", a / 10_000, a % 10_000), 4) else {
                prop_assert!(false, "wa failed");
                return Ok(());
            };
            let Ok(wb) = Weight::parse(&format!("{}.{:04}", b / 10_000, b % 10_000), 4) else {
                prop_assert!(false, "wb failed");
                return Ok(());
            };
            let Ok(wc) = Weight::parse(&format!("{}.{:04}", c / 10_000, c % 10_000), 4) else {
                prop_assert!(false, "wc failed");
                return Ok(());
            };
            tpl.root_children[0].weight = wa;
            tpl.root_children[1].weight = wb;
            tpl.root_children[2].weight = wc;
            prop_assert!(validate_allocation_template(&tpl).is_ok());
        }
    }
}
