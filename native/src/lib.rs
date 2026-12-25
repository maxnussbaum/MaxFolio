//! PyO3 bindings exposing exact domain unit types to Python.

use maxfolio_domain::{
    AccountId as DomainAccountId, BiTemporalStamp as DomainBiTemporalStamp, DomainError,
    EventId as DomainEventId, IdentityError, Money as DomainMoney,
    ObservationId as DomainObservationId, Quantity as DomainQuantity,
    ReplayClocks as DomainReplayClocks, RoundedMoney as DomainRoundedMoney,
    RoundedQuantity as DomainRoundedQuantity, RoundingMode, RoundingPolicy,
    SleeveId as DomainSleeveId, SnapshotId as DomainSnapshotId, StrategyId as DomainStrategyId,
    TimeError, Timestamp as DomainTimestamp, deduplicate_by_id,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;

fn domain_err(err: DomainError) -> PyErr {
    PyValueError::new_err(err.to_string())
}

fn time_err(err: TimeError) -> PyErr {
    PyValueError::new_err(err.to_string())
}

fn identity_err(err: IdentityError) -> PyErr {
    PyValueError::new_err(err.to_string())
}

fn parse_scale(scale: i64) -> PyResult<u8> {
    u8::try_from(scale).map_err(|_| {
        PyValueError::new_err(format!(
            "invalid scale {scale}: maximum allowed is {}",
            maxfolio_domain::MAX_SCALE
        ))
    })
}

fn build_policy(target_scale: i64, mode: &str, policy_version: &str) -> PyResult<RoundingPolicy> {
    let scale = parse_scale(target_scale)?;
    let parsed_mode = RoundingMode::parse(mode).map_err(domain_err)?;
    RoundingPolicy::new(policy_version, parsed_mode, scale).map_err(domain_err)
}

/// Monetary amount with explicit currency and fixed fractional scale.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Money {
    inner: DomainMoney,
}

#[pymethods]
impl Money {
    #[new]
    fn new(amount: &str, currency: &str, scale: i64) -> PyResult<Self> {
        let parsed_scale = parse_scale(scale)?;
        let inner = DomainMoney::new(amount, currency, parsed_scale).map_err(domain_err)?;
        Ok(Self { inner })
    }

    #[getter]
    fn amount(&self) -> String {
        self.inner.to_decimal_string()
    }

    #[getter]
    fn currency(&self) -> String {
        self.inner.currency().as_str().to_string()
    }

    #[getter]
    fn scale(&self) -> u8 {
        self.inner.scale()
    }

    fn add(&self, other: &Self) -> PyResult<Self> {
        let inner = self.inner.checked_add(&other.inner).map_err(domain_err)?;
        Ok(Self { inner })
    }

    fn sub(&self, other: &Self) -> PyResult<Self> {
        let inner = self.inner.checked_sub(&other.inner).map_err(domain_err)?;
        Ok(Self { inner })
    }

    #[pyo3(signature = (target_scale, mode, policy_version = "1"))]
    fn round(&self, target_scale: i64, mode: &str, policy_version: &str) -> PyResult<RoundedMoney> {
        let policy = build_policy(target_scale, mode, policy_version)?;
        let inner = self.inner.round(&policy).map_err(domain_err)?;
        Ok(RoundedMoney { inner })
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("amount", self.amount())?;
        dict.set_item("currency", self.currency())?;
        dict.set_item("scale", self.scale())?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "Money(amount={:?}, currency={:?}, scale={})",
            self.amount(),
            self.currency(),
            self.scale()
        )
    }
}

/// Result of rounding a [`Money`] value, preserving residual and policy metadata.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RoundedMoney {
    inner: DomainRoundedMoney,
}

#[pymethods]
impl RoundedMoney {
    #[getter]
    fn rounded(&self) -> Money {
        Money {
            inner: self.inner.value,
        }
    }

    #[getter]
    fn residual(&self) -> Money {
        Money {
            inner: self.inner.residual,
        }
    }

    #[getter]
    fn policy_version(&self) -> String {
        self.inner.policy_version.clone()
    }

    #[getter]
    fn mode(&self) -> String {
        self.inner.mode.as_str().to_string()
    }

    fn __repr__(&self) -> String {
        format!(
            "RoundedMoney(rounded={}, residual={}, policy_version={:?}, mode={:?})",
            self.rounded().__repr__(),
            self.residual().__repr__(),
            self.inner.policy_version,
            self.inner.mode.as_str()
        )
    }
}

/// Non-currency quantity with fixed fractional scale.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Quantity {
    inner: DomainQuantity,
}

#[pymethods]
impl Quantity {
    #[new]
    fn new(value: &str, scale: i64) -> PyResult<Self> {
        let parsed_scale = parse_scale(scale)?;
        let inner = DomainQuantity::new(value, parsed_scale).map_err(domain_err)?;
        Ok(Self { inner })
    }

    #[getter]
    fn value(&self) -> String {
        self.inner.to_decimal_string()
    }

    #[getter]
    fn scale(&self) -> u8 {
        self.inner.scale()
    }

    fn add(&self, other: &Self) -> PyResult<Self> {
        let inner = self.inner.checked_add(&other.inner).map_err(domain_err)?;
        Ok(Self { inner })
    }

    fn sub(&self, other: &Self) -> PyResult<Self> {
        let inner = self.inner.checked_sub(&other.inner).map_err(domain_err)?;
        Ok(Self { inner })
    }

    #[pyo3(signature = (target_scale, mode, policy_version = "1"))]
    fn round(
        &self,
        target_scale: i64,
        mode: &str,
        policy_version: &str,
    ) -> PyResult<RoundedQuantity> {
        let policy = build_policy(target_scale, mode, policy_version)?;
        let inner = self.inner.round(&policy).map_err(domain_err)?;
        Ok(RoundedQuantity { inner })
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("value", self.value())?;
        dict.set_item("scale", self.scale())?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!("Quantity(value={:?}, scale={})", self.value(), self.scale())
    }
}

/// Result of rounding a [`Quantity`] value, preserving residual and policy metadata.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct RoundedQuantity {
    inner: DomainRoundedQuantity,
}

#[pymethods]
impl RoundedQuantity {
    #[getter]
    fn rounded(&self) -> Quantity {
        Quantity {
            inner: self.inner.value,
        }
    }

    #[getter]
    fn residual(&self) -> Quantity {
        Quantity {
            inner: self.inner.residual,
        }
    }

    #[getter]
    fn policy_version(&self) -> String {
        self.inner.policy_version.clone()
    }

    #[getter]
    fn mode(&self) -> String {
        self.inner.mode.as_str().to_string()
    }

    fn __repr__(&self) -> String {
        format!(
            "RoundedQuantity(rounded={}, residual={}, policy_version={:?}, mode={:?})",
            self.rounded().__repr__(),
            self.residual().__repr__(),
            self.inner.policy_version,
            self.inner.mode.as_str()
        )
    }
}

/// Canonical UTC instant with nanosecond precision.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Timestamp {
    inner: DomainTimestamp,
}

#[pymethods]
impl Timestamp {
    #[new]
    fn new(raw: &str) -> PyResult<Self> {
        let inner = DomainTimestamp::parse_rfc3339(raw).map_err(time_err)?;
        Ok(Self { inner })
    }

    #[staticmethod]
    fn from_unix_nanos(nanos: i128) -> PyResult<Self> {
        let inner = DomainTimestamp::from_unix_nanos(nanos).map_err(time_err)?;
        Ok(Self { inner })
    }

    fn as_unix_nanos(&self) -> i128 {
        self.inner.as_unix_nanos()
    }

    fn to_rfc3339(&self) -> String {
        self.inner.to_rfc3339()
    }

    fn __str__(&self) -> String {
        self.inner.to_rfc3339()
    }

    fn __repr__(&self) -> String {
        format!("Timestamp({:?})", self.inner.to_rfc3339())
    }
}

/// Explicit event, availability, and processing clocks for deterministic replay.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct ReplayClocks {
    inner: DomainReplayClocks,
}

#[pymethods]
impl ReplayClocks {
    #[new]
    fn new(
        event_time: &Timestamp,
        availability_time: &Timestamp,
        processing_time: &Timestamp,
    ) -> Self {
        Self {
            inner: DomainReplayClocks::new(
                event_time.inner,
                availability_time.inner,
                processing_time.inner,
            ),
        }
    }

    #[getter]
    fn event_time(&self) -> Timestamp {
        Timestamp {
            inner: self.inner.event_time,
        }
    }

    #[getter]
    fn availability_time(&self) -> Timestamp {
        Timestamp {
            inner: self.inner.availability_time,
        }
    }

    #[getter]
    fn processing_time(&self) -> Timestamp {
        Timestamp {
            inner: self.inner.processing_time,
        }
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("event_time", self.inner.event_time.to_rfc3339())?;
        dict.set_item(
            "availability_time",
            self.inner.availability_time.to_rfc3339(),
        )?;
        dict.set_item("processing_time", self.inner.processing_time.to_rfc3339())?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "ReplayClocks(event_time={}, availability_time={}, processing_time={})",
            self.event_time().__repr__(),
            self.availability_time().__repr__(),
            self.processing_time().__repr__()
        )
    }
}

/// Bitemporal stamp separating when a fact is effective from when it became known.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct BiTemporalStamp {
    inner: DomainBiTemporalStamp,
}

#[pymethods]
impl BiTemporalStamp {
    #[new]
    fn new(effective_at: &Timestamp, known_at: &Timestamp) -> Self {
        Self {
            inner: DomainBiTemporalStamp::new(effective_at.inner, known_at.inner),
        }
    }

    #[getter]
    fn effective_at(&self) -> Timestamp {
        Timestamp {
            inner: self.inner.effective_at,
        }
    }

    #[getter]
    fn known_at(&self) -> Timestamp {
        Timestamp {
            inner: self.inner.known_at,
        }
    }

    fn is_available_at(&self, as_of: &Timestamp) -> bool {
        self.inner.is_available_at(as_of.inner)
    }

    fn __repr__(&self) -> String {
        format!(
            "BiTemporalStamp(effective_at={}, known_at={})",
            self.effective_at().__repr__(),
            self.known_at().__repr__()
        )
    }
}

macro_rules! define_py_id {
    ($py_name:ident, $domain_name:ident, $doc:literal) => {
        #[doc = $doc]
        #[pyclass(frozen, eq)]
        #[derive(Clone, Debug, PartialEq, Eq)]
        pub struct $py_name {
            inner: $domain_name,
        }

        #[pymethods]
        impl $py_name {
            #[new]
            fn new(value: &str) -> PyResult<Self> {
                let inner = $domain_name::parse(value).map_err(identity_err)?;
                Ok(Self { inner })
            }

            #[getter]
            fn value(&self) -> String {
                self.inner.as_str().to_string()
            }

            fn __str__(&self) -> String {
                self.inner.as_str().to_string()
            }

            fn __repr__(&self) -> String {
                format!("{}({:?})", stringify!($py_name), self.inner.as_str())
            }
        }
    };
}

define_py_id!(
    AccountId,
    DomainAccountId,
    "Validated identifier for a physical brokerage account."
);
define_py_id!(
    SleeveId,
    DomainSleeveId,
    "Validated identifier for a logical strategy sleeve."
);
define_py_id!(
    StrategyId,
    DomainStrategyId,
    "Validated identifier for an investment strategy."
);
define_py_id!(
    EventId,
    DomainEventId,
    "Validated identifier for an immutable domain event."
);
define_py_id!(
    ObservationId,
    DomainObservationId,
    "Validated identifier for a market or data observation."
);
define_py_id!(
    SnapshotId,
    DomainSnapshotId,
    "Validated identifier for a point-in-time snapshot."
);

/// Validates and stably deduplicates event identifiers, preserving first-seen order.
#[pyfunction]
fn deduplicate_ids(ids: Vec<String>) -> PyResult<Vec<String>> {
    let mut parsed = Vec::with_capacity(ids.len());
    for raw in ids {
        let id = DomainEventId::parse(&raw).map_err(identity_err)?;
        parsed.push((id, ()));
    }
    Ok(deduplicate_by_id(parsed)
        .into_iter()
        .map(|(id, ())| id.as_str().to_string())
        .collect())
}

#[pymodule]
fn maxfolio_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("VERSION", maxfolio_domain::VERSION)?;
    m.add("MAX_SCALE", maxfolio_domain::MAX_SCALE)?;
    m.add_class::<Money>()?;
    m.add_class::<RoundedMoney>()?;
    m.add_class::<Quantity>()?;
    m.add_class::<RoundedQuantity>()?;
    m.add_class::<Timestamp>()?;
    m.add_class::<ReplayClocks>()?;
    m.add_class::<BiTemporalStamp>()?;
    m.add_class::<AccountId>()?;
    m.add_class::<SleeveId>()?;
    m.add_class::<StrategyId>()?;
    m.add_class::<EventId>()?;
    m.add_class::<ObservationId>()?;
    m.add_class::<SnapshotId>()?;
    m.add_function(wrap_pyfunction!(deduplicate_ids, m)?)?;
    Ok(())
}
