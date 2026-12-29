//! Minimal validated dependency DAG supporting dependent orders and parallel independent branches (`Q156`).

use std::collections::{BTreeMap, BTreeSet, VecDeque};

use serde::{Deserialize, Serialize};

use crate::types::{ClientOrderId, EngineError, OrderRequest, OrderStatus};

#[derive(Clone, Debug, PartialEq, Eq, Serialize, Deserialize)]
pub struct OrderDag {
    orders: BTreeMap<ClientOrderId, OrderRequest>,
    topo_order: Vec<ClientOrderId>,
}

impl OrderDag {
    pub fn new(requests: Vec<OrderRequest>) -> Result<Self, EngineError> {
        let mut orders: BTreeMap<ClientOrderId, OrderRequest> = BTreeMap::new();
        for req in requests {
            req.validate()?;
            if orders.contains_key(&req.client_order_id) {
                return Err(EngineError::DuplicateClientOrderId {
                    client_order_id: req.client_order_id.to_string(),
                });
            }
            orders.insert(req.client_order_id.clone(), req);
        }

        let mut indegree: BTreeMap<ClientOrderId, usize> =
            orders.keys().map(|id| (id.clone(), 0)).collect();
        let mut dependents: BTreeMap<ClientOrderId, Vec<ClientOrderId>> = BTreeMap::new();

        for (id, req) in &orders {
            let unique_deps: BTreeSet<&ClientOrderId> = req.depends_on.iter().collect();
            for dep in unique_deps {
                if !orders.contains_key(dep) {
                    return Err(EngineError::DagUnknownDependency {
                        order_id: id.to_string(),
                        depends_on: dep.to_string(),
                    });
                }
                if let Some(d) = indegree.get_mut(id) {
                    *d = d.saturating_add(1);
                }
                dependents.entry(dep.clone()).or_default().push(id.clone());
            }
        }

        // Kahn's topological sort for deterministic cycle detection.
        let mut queue: VecDeque<ClientOrderId> = indegree
            .iter()
            .filter_map(|(id, deg)| if *deg == 0 { Some(id.clone()) } else { None })
            .collect();
        let mut topo_order = Vec::with_capacity(orders.len());

        while let Some(node) = queue.pop_front() {
            topo_order.push(node.clone());
            if let Some(children) = dependents.get(&node) {
                for child in children {
                    if let Some(deg) = indegree.get_mut(child) {
                        *deg = deg.saturating_sub(1);
                        if *deg == 0 {
                            queue.push_back(child.clone());
                        }
                    }
                }
            }
        }

        if topo_order.len() != orders.len() {
            return Err(EngineError::DagCycleDetected);
        }

        Ok(Self { orders, topo_order })
    }

    pub fn topo_order(&self) -> &[ClientOrderId] {
        &self.topo_order
    }

    /// Returns all not-yet-completed orders whose dependencies have all reached `Filled`.
    /// Independent branches are returned together for parallel execution.
    pub fn ready_orders(
        &self,
        statuses: &BTreeMap<ClientOrderId, OrderStatus>,
    ) -> Vec<ClientOrderId> {
        self.topo_order
            .iter()
            .filter(|id| {
                let status = statuses.get(*id).copied();
                if matches!(
                    status,
                    Some(
                        OrderStatus::Accepted
                            | OrderStatus::PartiallyFilled
                            | OrderStatus::Filled
                            | OrderStatus::CancelPending
                            | OrderStatus::Canceled
                            | OrderStatus::Rejected
                            | OrderStatus::SubmittedUnknown
                    )
                ) {
                    return false;
                }
                self.orders.get(*id).is_some_and(|req| {
                    req.depends_on
                        .iter()
                        .all(|dep| statuses.get(dep) == Some(&OrderStatus::Filled))
                })
            })
            .cloned()
            .collect()
    }
}
