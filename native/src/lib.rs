//! PyO3 bindings exposing exact domain unit types to Python.

use maxfolio_domain::{
    DomainError, Money as DomainMoney, Quantity as DomainQuantity,
    RoundedMoney as DomainRoundedMoney, RoundedQuantity as DomainRoundedQuantity, RoundingMode,
    RoundingPolicy,
};
use pyo3::exceptions::PyValueError;
use pyo3::prelude::*;
use pyo3::types::PyDict;

fn domain_err(err: DomainError) -> PyErr {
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

#[pymodule]
fn maxfolio_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("VERSION", maxfolio_domain::VERSION)?;
    m.add("MAX_SCALE", maxfolio_domain::MAX_SCALE)?;
    m.add_class::<Money>()?;
    m.add_class::<RoundedMoney>()?;
    m.add_class::<Quantity>()?;
    m.add_class::<RoundedQuantity>()?;
    Ok(())
}
