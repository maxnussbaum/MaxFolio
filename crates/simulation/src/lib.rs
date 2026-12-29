//! Deterministic local brokerage & fault-injection simulator (`M06a`, `Q173`, `Q488`).

pub mod broker;
pub mod faults;
#[cfg(kani)]
pub mod kani_proofs;
pub mod rng;

pub use broker::{LocalBrokerSimulator, SimulatorConfig};
pub use faults::{FaultAction, FaultEvent, FaultProfile};
pub use rng::DeterministicRng;
