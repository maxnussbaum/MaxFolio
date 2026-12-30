//! Deterministic local brokerage & fault-injection simulator (`M06a`, `Q173`, `Q488`).

pub mod broker;
pub mod dst;
pub mod faults;
#[cfg(kani)]
pub mod kani_proofs;
pub mod order_graph_dst;
pub mod rng;

pub use broker::{LocalBrokerSimulator, SimulatorConfig};
pub use dst::{DstConfig, DstReport, DstStepRecord, run_dst_scenario};
pub use faults::{FaultAction, FaultEvent, FaultProfile};
pub use order_graph_dst::{OrderGraphDstConfig, OrderGraphDstReport, run_order_graph_dst};
pub use rng::DeterministicRng;
