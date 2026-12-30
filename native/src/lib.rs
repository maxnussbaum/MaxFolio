//! PyO3 bindings exposing exact domain unit types to Python.

use maxfolio_domain::{
    AccountId as DomainAccountId, AccountSnapshot as DomainAccountSnapshot,
    AllocationEntry as DomainAllocationEntry, AllocationGroup as DomainAllocationGroup,
    AllocationNodeId as DomainAllocationNodeId, BiTemporalStamp as DomainBiTemporalStamp,
    CurrencyCode as DomainCurrencyCode, DomainError, EventId as DomainEventId,
    EvidenceRef as DomainEvidenceRef, IdentityError, InstrumentId as DomainInstrumentId,
    Money as DomainMoney, ObservationId as DomainObservationId,
    PortfolioSnapshot as DomainPortfolioSnapshot, Position as DomainPosition, PositionSignPolicy,
    Quantity as DomainQuantity, ReplayClocks as DomainReplayClocks,
    RoundedMoney as DomainRoundedMoney, RoundedQuantity as DomainRoundedQuantity, RoundingMode,
    RoundingPolicy, SleeveId as DomainSleeveId, SnapshotError, SnapshotId as DomainSnapshotId,
    StrategyId as DomainStrategyId, TimeError, Timestamp as DomainTimestamp,
    Weight as DomainWeight, deduplicate_by_id,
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

fn snapshot_err(err: SnapshotError) -> PyErr {
    PyValueError::new_err(err.to_string())
}

fn parse_sign_policy(raw: &str) -> PyResult<PositionSignPolicy> {
    match raw {
        "long_only" => Ok(PositionSignPolicy::LongOnly),
        "allow_signed" => Ok(PositionSignPolicy::AllowSigned),
        _ => Err(PyValueError::new_err(format!(
            "invalid sign_policy {raw:?}: expected 'long_only' or 'allow_signed'"
        ))),
    }
}

fn sign_policy_str(policy: PositionSignPolicy) -> &'static str {
    match policy {
        PositionSignPolicy::LongOnly => "long_only",
        PositionSignPolicy::AllowSigned => "allow_signed",
    }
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
define_py_id!(
    InstrumentId,
    DomainInstrumentId,
    "Validated identifier for a tradable instrument."
);
define_py_id!(
    AllocationNodeId,
    DomainAllocationNodeId,
    "Validated identifier for an allocation hierarchy node."
);

/// Exact allocation weight constrained to `[0, 1]`.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Weight {
    inner: DomainWeight,
}

#[pymethods]
impl Weight {
    #[new]
    fn new(value: &str, scale: i64) -> PyResult<Self> {
        let parsed_scale = parse_scale(scale)?;
        let inner = DomainWeight::parse(value, parsed_scale).map_err(snapshot_err)?;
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

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("value", self.value())?;
        dict.set_item("scale", self.scale())?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!("Weight(value={:?}, scale={})", self.value(), self.scale())
    }
}

/// Immutable position holding within an account snapshot.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct Position {
    inner: DomainPosition,
}

#[pymethods]
impl Position {
    #[new]
    fn new(instrument_id: &InstrumentId, quantity: &Quantity, market_value: &Money) -> Self {
        Self {
            inner: DomainPosition::new(
                instrument_id.inner.clone(),
                quantity.inner,
                market_value.inner,
            ),
        }
    }

    #[getter]
    fn instrument_id(&self) -> InstrumentId {
        InstrumentId {
            inner: self.inner.instrument_id().clone(),
        }
    }

    #[getter]
    fn quantity(&self) -> Quantity {
        Quantity {
            inner: *self.inner.quantity(),
        }
    }

    #[getter]
    fn market_value(&self) -> Money {
        Money {
            inner: *self.inner.market_value(),
        }
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("instrument_id", self.inner.instrument_id().as_str())?;
        dict.set_item("quantity", self.quantity().to_dict(py)?)?;
        dict.set_item("market_value", self.market_value().to_dict(py)?)?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "Position(instrument_id={}, quantity={}, market_value={})",
            self.instrument_id().__repr__(),
            self.quantity().__repr__(),
            self.market_value().__repr__()
        )
    }
}

/// Immutable snapshot of a single physical brokerage account.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AccountSnapshot {
    inner: DomainAccountSnapshot,
}

#[pymethods]
impl AccountSnapshot {
    #[new]
    fn new(
        account_id: &AccountId,
        cash: &Money,
        positions: Vec<PyRef<'_, Position>>,
    ) -> PyResult<Self> {
        let domain_positions = positions.into_iter().map(|p| p.inner.clone()).collect();
        let inner =
            DomainAccountSnapshot::new(account_id.inner.clone(), cash.inner, domain_positions)
                .map_err(snapshot_err)?;
        Ok(Self { inner })
    }

    #[getter]
    fn account_id(&self) -> AccountId {
        AccountId {
            inner: self.inner.account_id().clone(),
        }
    }

    #[getter]
    fn cash(&self) -> Money {
        Money {
            inner: *self.inner.cash(),
        }
    }

    #[getter]
    fn positions(&self) -> Vec<Position> {
        self.inner
            .positions()
            .iter()
            .cloned()
            .map(|inner| Position { inner })
            .collect()
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("account_id", self.inner.account_id().as_str())?;
        dict.set_item("cash", self.cash().to_dict(py)?)?;
        let positions: Vec<Py<PyDict>> = self
            .positions()
            .iter()
            .map(|p| p.to_dict(py))
            .collect::<PyResult<_>>()?;
        dict.set_item("positions", positions)?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "AccountSnapshot(account_id={}, cash={}, positions={:?})",
            self.account_id().__repr__(),
            self.cash().__repr__(),
            self.positions()
        )
    }
}

/// Single child weight entry within an [`AllocationGroup`].
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AllocationEntry {
    inner: DomainAllocationEntry,
}

#[pymethods]
impl AllocationEntry {
    #[new]
    fn new(child_id: &AllocationNodeId, weight: &Weight) -> Self {
        Self {
            inner: DomainAllocationEntry::new(child_id.inner.clone(), weight.inner),
        }
    }

    #[getter]
    fn child_id(&self) -> AllocationNodeId {
        AllocationNodeId {
            inner: self.inner.child_id().clone(),
        }
    }

    #[getter]
    fn weight(&self) -> Weight {
        Weight {
            inner: self.inner.weight(),
        }
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("child_id", self.inner.child_id().as_str())?;
        dict.set_item("weight", self.weight().value())?;
        dict.set_item("scale", self.weight().scale())?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "AllocationEntry(child_id={}, weight={})",
            self.child_id().__repr__(),
            self.weight().__repr__()
        )
    }
}

/// Simplex-validated allocation group whose child weights sum to exactly `1`.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct AllocationGroup {
    inner: DomainAllocationGroup,
}

#[pymethods]
impl AllocationGroup {
    #[new]
    fn new(
        parent_id: &AllocationNodeId,
        entries: Vec<PyRef<'_, AllocationEntry>>,
    ) -> PyResult<Self> {
        let domain_entries = entries.into_iter().map(|e| e.inner.clone()).collect();
        let inner = DomainAllocationGroup::new(parent_id.inner.clone(), domain_entries)
            .map_err(snapshot_err)?;
        Ok(Self { inner })
    }

    #[getter]
    fn parent_id(&self) -> AllocationNodeId {
        AllocationNodeId {
            inner: self.inner.parent_id().clone(),
        }
    }

    #[getter]
    fn entries(&self) -> Vec<AllocationEntry> {
        self.inner
            .entries()
            .iter()
            .cloned()
            .map(|inner| AllocationEntry { inner })
            .collect()
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("parent_id", self.inner.parent_id().as_str())?;
        let entries: Vec<Py<PyDict>> = self
            .entries()
            .iter()
            .map(|e| e.to_dict(py))
            .collect::<PyResult<_>>()?;
        dict.set_item("entries", entries)?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "AllocationGroup(parent_id={}, entries={:?})",
            self.parent_id().__repr__(),
            self.entries()
        )
    }
}

/// Provenance reference linking a snapshot to an immutable domain event and bitemporal stamp.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct EvidenceRef {
    inner: DomainEvidenceRef,
}

#[pymethods]
impl EvidenceRef {
    #[new]
    #[pyo3(signature = (event_id, stamp, observation_id = None))]
    fn new(
        event_id: &EventId,
        stamp: &BiTemporalStamp,
        observation_id: Option<&ObservationId>,
    ) -> Self {
        Self {
            inner: DomainEvidenceRef::new(
                event_id.inner.clone(),
                observation_id.map(|id| id.inner.clone()),
                stamp.inner,
            ),
        }
    }

    #[getter]
    fn event_id(&self) -> EventId {
        EventId {
            inner: self.inner.event_id().clone(),
        }
    }

    #[getter]
    fn observation_id(&self) -> Option<ObservationId> {
        self.inner
            .observation_id()
            .cloned()
            .map(|inner| ObservationId { inner })
    }

    #[getter]
    fn stamp(&self) -> BiTemporalStamp {
        BiTemporalStamp {
            inner: self.inner.stamp(),
        }
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("event_id", self.inner.event_id().as_str())?;
        dict.set_item(
            "observation_id",
            self.inner.observation_id().map(|id| id.as_str()),
        )?;
        let stamp_dict = PyDict::new(py);
        stamp_dict.set_item("effective_at", self.inner.stamp().effective_at.to_rfc3339())?;
        stamp_dict.set_item("known_at", self.inner.stamp().known_at.to_rfc3339())?;
        dict.set_item("stamp", stamp_dict)?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "EvidenceRef(event_id={}, observation_id={:?}, stamp={})",
            self.event_id().__repr__(),
            self.observation_id(),
            self.stamp().__repr__()
        )
    }
}

/// Immutable, point-in-time portfolio snapshot validated fail-closed on construction.
#[pyclass(frozen, eq)]
#[derive(Clone, Debug, PartialEq, Eq)]
pub struct PortfolioSnapshot {
    inner: DomainPortfolioSnapshot,
}

#[pymethods]
impl PortfolioSnapshot {
    #[new]
    #[pyo3(signature = (snapshot_id, base_currency, clocks, accounts, allocation_groups, evidence, sign_policy = "long_only"))]
    fn new(
        snapshot_id: &SnapshotId,
        base_currency: &str,
        clocks: &ReplayClocks,
        accounts: Vec<PyRef<'_, AccountSnapshot>>,
        allocation_groups: Vec<PyRef<'_, AllocationGroup>>,
        evidence: Vec<PyRef<'_, EvidenceRef>>,
        sign_policy: &str,
    ) -> PyResult<Self> {
        let currency = DomainCurrencyCode::parse(base_currency).map_err(domain_err)?;
        let policy = parse_sign_policy(sign_policy)?;
        let domain_accounts = accounts.into_iter().map(|a| a.inner.clone()).collect();
        let domain_groups = allocation_groups
            .into_iter()
            .map(|g| g.inner.clone())
            .collect();
        let domain_evidence = evidence.into_iter().map(|e| e.inner.clone()).collect();
        let inner = DomainPortfolioSnapshot::new(
            snapshot_id.inner.clone(),
            currency,
            clocks.inner,
            policy,
            domain_accounts,
            domain_groups,
            domain_evidence,
        )
        .map_err(snapshot_err)?;
        Ok(Self { inner })
    }

    #[getter]
    fn snapshot_id(&self) -> SnapshotId {
        SnapshotId {
            inner: self.inner.snapshot_id().clone(),
        }
    }

    #[getter]
    fn base_currency(&self) -> String {
        self.inner.base_currency().as_str().to_string()
    }

    #[getter]
    fn clocks(&self) -> ReplayClocks {
        ReplayClocks {
            inner: self.inner.clocks(),
        }
    }

    #[getter]
    fn sign_policy(&self) -> String {
        sign_policy_str(self.inner.sign_policy()).to_string()
    }

    #[getter]
    fn accounts(&self) -> Vec<AccountSnapshot> {
        self.inner
            .accounts()
            .iter()
            .cloned()
            .map(|inner| AccountSnapshot { inner })
            .collect()
    }

    #[getter]
    fn allocation_groups(&self) -> Vec<AllocationGroup> {
        self.inner
            .allocation_groups()
            .iter()
            .cloned()
            .map(|inner| AllocationGroup { inner })
            .collect()
    }

    #[getter]
    fn evidence(&self) -> Vec<EvidenceRef> {
        self.inner
            .evidence()
            .iter()
            .cloned()
            .map(|inner| EvidenceRef { inner })
            .collect()
    }

    fn to_dict(&self, py: Python<'_>) -> PyResult<Py<PyDict>> {
        let dict = PyDict::new(py);
        dict.set_item("snapshot_id", self.inner.snapshot_id().as_str())?;
        dict.set_item("base_currency", self.base_currency())?;
        dict.set_item("clocks", self.clocks().to_dict(py)?)?;
        dict.set_item("sign_policy", self.sign_policy())?;
        let accounts: Vec<Py<PyDict>> = self
            .accounts()
            .iter()
            .map(|a| a.to_dict(py))
            .collect::<PyResult<_>>()?;
        dict.set_item("accounts", accounts)?;
        let allocation_groups: Vec<Py<PyDict>> = self
            .allocation_groups()
            .iter()
            .map(|g| g.to_dict(py))
            .collect::<PyResult<_>>()?;
        dict.set_item("allocation_groups", allocation_groups)?;
        let evidence: Vec<Py<PyDict>> = self
            .evidence()
            .iter()
            .map(|e| e.to_dict(py))
            .collect::<PyResult<_>>()?;
        dict.set_item("evidence", evidence)?;
        Ok(dict.unbind())
    }

    fn __repr__(&self) -> String {
        format!(
            "PortfolioSnapshot(snapshot_id={}, base_currency={:?}, sign_policy={:?}, accounts={}, allocation_groups={}, evidence={})",
            self.snapshot_id().__repr__(),
            self.base_currency(),
            self.sign_policy(),
            self.inner.accounts().len(),
            self.inner.allocation_groups().len(),
            self.inner.evidence().len()
        )
    }
}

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

/// Validates a portfolio JSON config and returns a JSON object with `canonical_json` and `content_hash`.
#[pyfunction]
fn validate_portfolio_json(json_str: &str) -> PyResult<String> {
    let portfolio: maxfolio_domain::Portfolio = serde_json::from_str(json_str)
        .map_err(|e| PyValueError::new_err(format!("invalid portfolio JSON: {e}")))?;
    portfolio
        .validate()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let canonical = portfolio
        .canonical_json()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let hash = portfolio
        .content_hash()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&serde_json::json!({
        "canonical_json": canonical,
        "content_hash": hash.as_str(),
    }))
    .map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Builds a hidden 100%-capital single-sleeve passive default portfolio and returns `canonical_json` + `content_hash`.
#[pyfunction]
#[allow(clippy::too_many_arguments)]
fn passive_default_portfolio_json(
    owner_id: &str,
    portfolio_id: &str,
    base_currency: &str,
    sleeve_id: &str,
    instance_id: &str,
    strategy_id: &str,
    dsl_hash: &str,
) -> PyResult<String> {
    let portfolio = maxfolio_domain::Portfolio::single_passive_default(
        maxfolio_domain::PortfolioId::parse(portfolio_id).map_err(identity_err)?,
        maxfolio_domain::OwnerId::parse(owner_id).map_err(identity_err)?,
        DomainCurrencyCode::parse(base_currency).map_err(domain_err)?,
        DomainSleeveId::parse(sleeve_id).map_err(identity_err)?,
        maxfolio_domain::StrategyInstanceId::parse(instance_id).map_err(identity_err)?,
        DomainStrategyId::parse(strategy_id).map_err(identity_err)?,
        maxfolio_domain::ContentHash::parse(dsl_hash).map_err(identity_err)?,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let canonical = portfolio
        .canonical_json()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let hash = portfolio
        .content_hash()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&serde_json::json!({
        "canonical_json": canonical,
        "content_hash": hash.as_str(),
    }))
    .map_err(|e| PyValueError::new_err(e.to_string()))
}

fn parse_execution_mode_str(raw: &str) -> PyResult<maxfolio_domain::ExecutionMode> {
    serde_json::from_value(serde_json::Value::String(raw.to_string()))
        .map_err(|e| PyValueError::new_err(format!("invalid execution_mode {raw:?}: {e}")))
}

/// Validates required capabilities against granted environment capabilities and execution mode (fail-closed).
#[pyfunction]
fn validate_capabilities_json(
    required_json: &str,
    granted_json: &str,
    execution_mode: &str,
) -> PyResult<String> {
    let required: maxfolio_domain::CapabilityDeclaration = serde_json::from_str(required_json)
        .map_err(|e| PyValueError::new_err(format!("invalid required capabilities JSON: {e}")))?;
    let granted: maxfolio_domain::EnvironmentCapabilities = serde_json::from_str(granted_json)
        .map_err(|e| PyValueError::new_err(format!("invalid granted capabilities JSON: {e}")))?;
    let mode = parse_execution_mode_str(execution_mode)?;
    maxfolio_domain::validate_capabilities(&required, &granted, mode)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&serde_json::json!({
        "valid": true,
        "execution_mode": mode,
    }))
    .map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Evaluates the 7-dimension fail-closed Capability & Compliance Gate (M28a).
#[pyfunction]
fn evaluate_capability_gate_json(request_json: &str) -> PyResult<String> {
    let req: maxfolio_engine::CapabilityGateRequest = serde_json::from_str(request_json)
        .map_err(|e| PyValueError::new_err(format!("invalid capability gate request JSON: {e}")))?;
    let verdict = maxfolio_engine::evaluate_capability_gate(&req);
    serde_json::to_string(&verdict).map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Parses and validates an ADR 016 declarative TOML or JSON rule pack from in-memory text.
#[pyfunction]
fn parse_rule_pack(raw: &str, format: &str) -> PyResult<String> {
    let fmt = match format {
        "toml" => maxfolio_domain::RulePackFormat::Toml,
        "json" => maxfolio_domain::RulePackFormat::Json,
        _ => {
            return Err(PyValueError::new_err(format!(
                "unsupported rule pack format {format:?}: expected 'toml' or 'json'"
            )));
        }
    };
    let validated = maxfolio_domain::parse_rule_pack(raw, fmt)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&validated).map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Validates that a JSON list of validated rule packs has no overlapping effective date ranges.
#[pyfunction]
fn validate_rule_pack_set(packs_json: &str) -> PyResult<bool> {
    let packs: Vec<maxfolio_domain::ValidatedRulePack> = serde_json::from_str(packs_json)
        .map_err(|e| PyValueError::new_err(format!("invalid rule pack set JSON: {e}")))?;
    maxfolio_domain::validate_non_overlapping_packs(&packs)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    Ok(true)
}

/// Compiles a declarative TOML or JSON Strategy DSL document into typed IR JSON with pinned hash.
#[pyfunction]
#[pyo3(signature = (raw, format, granted_caps_json=None, execution_mode=None))]
fn compile_strategy_dsl(
    raw: &str,
    format: &str,
    granted_caps_json: Option<&str>,
    execution_mode: Option<&str>,
) -> PyResult<String> {
    let fmt = match format {
        "toml" => maxfolio_domain::DslFormat::Toml,
        "json" => maxfolio_domain::DslFormat::Json,
        "yaml" => maxfolio_domain::DslFormat::Yaml,
        _ => {
            return Err(PyValueError::new_err(format!(
                "unsupported DSL format {format:?}: expected 'toml', 'json', or 'yaml'"
            )));
        }
    };
    let granted = match granted_caps_json {
        Some(s) => Some(
            serde_json::from_str::<maxfolio_domain::EnvironmentCapabilities>(s).map_err(|e| {
                PyValueError::new_err(format!("invalid granted capabilities JSON: {e}"))
            })?,
        ),
        None => None,
    };
    let mode = match execution_mode {
        Some(m) => Some(parse_execution_mode_str(m)?),
        None => None,
    };
    let ir = maxfolio_domain::compile_strategy_dsl(raw, fmt, granted.as_ref(), mode)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&ir).map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Builds a canonical, hash-pinned `ProposedDecisionEnvelope` from input JSON (without `content_hash` / `schema_version`).
#[pyfunction]
fn build_decision_envelope_json(payload_json: &str) -> PyResult<String> {
    #[derive(serde::Deserialize)]
    #[serde(deny_unknown_fields)]
    struct DecisionDraft {
        decision_id: maxfolio_domain::DecisionId,
        execution_mode: maxfolio_domain::ExecutionMode,
        owner_id: maxfolio_domain::OwnerId,
        portfolio_id: maxfolio_domain::PortfolioId,
        sleeve_id: DomainSleeveId,
        instance_id: maxfolio_domain::StrategyInstanceId,
        strategy_id: DomainStrategyId,
        model_version: String,
        input_snapshot_id: DomainSnapshotId,
        input_snapshot_hash: maxfolio_domain::ContentHash,
        strategy_dsl_hash: maxfolio_domain::ContentHash,
        rule_pack_hashes:
            std::collections::BTreeMap<maxfolio_domain::RulePackId, maxfolio_domain::ContentHash>,
        clocks: DomainReplayClocks,
        decision: maxfolio_domain::DecisionKind,
    }
    let draft: DecisionDraft = serde_json::from_str(payload_json)
        .map_err(|e| PyValueError::new_err(format!("invalid decision draft JSON: {e}")))?;
    let env = maxfolio_domain::ProposedDecisionEnvelope::new(
        draft.decision_id,
        draft.execution_mode,
        draft.owner_id,
        draft.portfolio_id,
        draft.sleeve_id,
        draft.instance_id,
        draft.strategy_id,
        &draft.model_version,
        draft.input_snapshot_id,
        draft.input_snapshot_hash,
        draft.strategy_dsl_hash,
        draft.rule_pack_hashes,
        draft.clocks,
        draft.decision,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    env.canonical_json()
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Validates and hash-verifies a full `ProposedDecisionEnvelope` JSON string, returning canonical JSON.
#[pyfunction]
fn validate_decision_envelope_json(envelope_json: &str) -> PyResult<String> {
    let env: maxfolio_domain::ProposedDecisionEnvelope = serde_json::from_str(envelope_json)
        .map_err(|e| PyValueError::new_err(format!("invalid decision envelope JSON: {e}")))?;
    env.verify_hash()
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    env.canonical_json()
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

#[derive(serde::Deserialize)]
struct NativeJournalLineInput {
    account_id: String,
    account_type: String,
    side: String,
    amount: String,
    currency: String,
    scale: u8,
    memo: Option<String>,
}

#[derive(serde::Deserialize)]
struct NativeQuantityInput {
    account_id: String,
    instrument_id: String,
    quantity: String,
    scale: u8,
}

#[derive(serde::Deserialize)]
struct NativeJournalDraftInput {
    entry_id: String,
    environment: String,
    idempotency_key: String,
    external_event_id: Option<String>,
    effective_at: String,
    recorded_at: String,
    reverses_entry_id: Option<String>,
    description: String,
    lines: Vec<NativeJournalLineInput>,
    quantities: Option<Vec<NativeQuantityInput>>,
}

fn accounting_err(err: maxfolio_accounting::AccountingError) -> PyErr {
    PyValueError::new_err(err.to_string())
}

fn parse_entry_from_canonical(
    raw: &maxfolio_accounting::CanonicalJournalEntry,
) -> PyResult<maxfolio_accounting::JournalEntry> {
    let mut lines = Vec::with_capacity(raw.lines.len());
    for l in &raw.lines {
        let amount =
            DomainMoney::new(&l.amount, l.currency.as_str(), l.scale).map_err(domain_err)?;
        lines.push(maxfolio_accounting::JournalLine {
            account_id: l.account_id.clone(),
            account_type: l.account_type,
            side: l.side,
            amount,
            memo: l.memo.clone(),
        });
    }
    let mut quantities = Vec::with_capacity(raw.quantities.len());
    for q in &raw.quantities {
        let quantity = DomainQuantity::new(&q.quantity, q.scale).map_err(domain_err)?;
        quantities.push(maxfolio_accounting::QuantityMovement {
            account_id: q.account_id.clone(),
            instrument_id: q.instrument_id.clone(),
            quantity,
        });
    }
    let entry = maxfolio_accounting::post_journal(maxfolio_accounting::JournalEntryDraft {
        entry_id: raw.entry_id.clone(),
        environment: raw.environment,
        idempotency_key: raw.idempotency_key.clone(),
        external_event_id: raw.external_event_id.clone(),
        effective_at: raw.effective_at,
        recorded_at: raw.recorded_at,
        reverses_entry_id: raw.reverses_entry_id.clone(),
        description: raw.description.clone(),
        lines,
        quantities,
    })
    .map_err(accounting_err)?;
    if entry.content_hash != raw.content_hash {
        return Err(PyValueError::new_err(format!(
            "content_hash mismatch: expected {}, got {}",
            raw.content_hash, entry.content_hash
        )));
    }
    Ok(entry)
}

/// Validates a draft journal entry JSON string and returns canonical hash-pinned entry JSON.
#[pyfunction]
fn validate_and_post_journal_json(payload_json: &str) -> PyResult<String> {
    let input: NativeJournalDraftInput = serde_json::from_str(payload_json)
        .map_err(|e| PyValueError::new_err(format!("invalid journal draft JSON: {e}")))?;

    let mut lines = Vec::with_capacity(input.lines.len());
    for l in input.lines {
        let account_id =
            maxfolio_domain::LedgerAccountId::parse(&l.account_id).map_err(identity_err)?;
        let account_type =
            maxfolio_accounting::AccountType::parse(&l.account_type).map_err(accounting_err)?;
        let side = maxfolio_accounting::EntrySide::parse(&l.side).map_err(accounting_err)?;
        let amount = DomainMoney::new(&l.amount, &l.currency, l.scale).map_err(domain_err)?;
        lines.push(maxfolio_accounting::JournalLine {
            account_id,
            account_type,
            side,
            amount,
            memo: l.memo,
        });
    }

    let raw_quantities = input.quantities.unwrap_or_default();
    let mut quantities = Vec::with_capacity(raw_quantities.len());
    for q in raw_quantities {
        let account_id =
            maxfolio_domain::LedgerAccountId::parse(&q.account_id).map_err(identity_err)?;
        let instrument_id = DomainInstrumentId::parse(&q.instrument_id).map_err(identity_err)?;
        let quantity = DomainQuantity::new(&q.quantity, q.scale).map_err(domain_err)?;
        quantities.push(maxfolio_accounting::QuantityMovement {
            account_id,
            instrument_id,
            quantity,
        });
    }

    let reverses_entry_id = match input.reverses_entry_id {
        Some(raw) => Some(maxfolio_domain::JournalEntryId::parse(&raw).map_err(identity_err)?),
        None => None,
    };

    let entry = maxfolio_accounting::post_journal(maxfolio_accounting::JournalEntryDraft {
        entry_id: maxfolio_domain::JournalEntryId::parse(&input.entry_id).map_err(identity_err)?,
        environment: maxfolio_accounting::LedgerEnvironment::parse(&input.environment)
            .map_err(accounting_err)?,
        idempotency_key: input.idempotency_key,
        external_event_id: input.external_event_id,
        effective_at: DomainTimestamp::parse_rfc3339(&input.effective_at).map_err(time_err)?,
        recorded_at: DomainTimestamp::parse_rfc3339(&input.recorded_at).map_err(time_err)?,
        reverses_entry_id,
        description: input.description,
        lines,
        quantities,
    })
    .map_err(accounting_err)?;

    let canonical = maxfolio_accounting::to_canonical_entry(&entry);
    serde_json::to_string(&canonical)
        .map_err(|e| PyValueError::new_err(format!("serialization error: {e}")))
}

/// Builds a linked reversal entry from an existing canonical journal entry JSON string.
#[pyfunction]
fn build_reversal_journal_json(
    original_json: &str,
    reversal_id: &str,
    idempotency_key: &str,
    effective_at: &str,
    recorded_at: &str,
    description: &str,
) -> PyResult<String> {
    let raw: maxfolio_accounting::CanonicalJournalEntry = serde_json::from_str(original_json)
        .map_err(|e| PyValueError::new_err(format!("invalid journal entry JSON: {e}")))?;
    let original = parse_entry_from_canonical(&raw)?;
    let rev = maxfolio_accounting::build_reversal(
        &original,
        maxfolio_domain::JournalEntryId::parse(reversal_id).map_err(identity_err)?,
        idempotency_key.to_owned(),
        DomainTimestamp::parse_rfc3339(effective_at).map_err(time_err)?,
        DomainTimestamp::parse_rfc3339(recorded_at).map_err(time_err)?,
        description.to_owned(),
    )
    .map_err(accounting_err)?;
    let canonical = maxfolio_accounting::to_canonical_entry(&rev);
    serde_json::to_string(&canonical)
        .map_err(|e| PyValueError::new_err(format!("serialization error: {e}")))
}

/// Computes signed running balances (`Debit - Credit`) from a JSON array of canonical entries.
#[pyfunction]
fn compute_ledger_balances_json(entries_json: &str) -> PyResult<String> {
    let raw_entries: Vec<maxfolio_accounting::CanonicalJournalEntry> =
        serde_json::from_str(entries_json)
            .map_err(|e| PyValueError::new_err(format!("invalid journal entries JSON: {e}")))?;
    let mut entries = Vec::with_capacity(raw_entries.len());
    for raw in &raw_entries {
        entries.push(parse_entry_from_canonical(raw)?);
    }
    let balances =
        maxfolio_accounting::compute_account_balances(&entries).map_err(accounting_err)?;
    #[derive(serde::Serialize)]
    struct BalanceRow {
        account_id: String,
        currency: String,
        net_balance: String,
        scale: u8,
    }
    let rows: Vec<BalanceRow> = balances
        .into_iter()
        .map(|((account_id, currency), money)| BalanceRow {
            account_id: account_id.as_str().to_owned(),
            currency: currency.as_str().to_owned(),
            net_balance: money.to_decimal_string(),
            scale: money.scale(),
        })
        .collect();
    serde_json::to_string(&rows)
        .map_err(|e| PyValueError::new_err(format!("serialization error: {e}")))
}

/// Re-validates every entry and asserts cumulative net balance is zero per currency.
#[pyfunction]
fn verify_ledger_balanced_json(entries_json: &str) -> PyResult<bool> {
    let raw_entries: Vec<maxfolio_accounting::CanonicalJournalEntry> =
        serde_json::from_str(entries_json)
            .map_err(|e| PyValueError::new_err(format!("invalid journal entries JSON: {e}")))?;
    let mut entries = Vec::with_capacity(raw_entries.len());
    for raw in &raw_entries {
        entries.push(parse_entry_from_canonical(raw)?);
    }
    maxfolio_accounting::verify_ledger_balanced(&entries).map_err(accounting_err)?;
    Ok(true)
}

/// Converts `source` amount into `quote_currency` via direct multiplication (`source * rate`).
#[pyfunction]
#[pyo3(signature = (
    amount,
    source_currency,
    source_scale,
    quote_currency,
    rate,
    rate_scale,
    target_scale,
    rounding_mode,
    policy_version = "1",
))]
#[allow(clippy::too_many_arguments)]
fn convert_fx_quote(
    py: Python<'_>,
    amount: &str,
    source_currency: &str,
    source_scale: i64,
    quote_currency: &str,
    rate: &str,
    rate_scale: i64,
    target_scale: i64,
    rounding_mode: &str,
    policy_version: &str,
) -> PyResult<Py<PyDict>> {
    let s_scale = parse_scale(source_scale)?;
    let r_scale = parse_scale(rate_scale)?;
    let source = DomainMoney::new(amount, source_currency, s_scale).map_err(domain_err)?;
    let base_ccy = DomainCurrencyCode::parse(source_currency).map_err(domain_err)?;
    let quote_ccy = DomainCurrencyCode::parse(quote_currency).map_err(domain_err)?;
    let rate_dec = maxfolio_domain::FixedDecimal::parse(rate, r_scale).map_err(domain_err)?;
    let fx_rate =
        maxfolio_accounting::FxRate::new(base_ccy, quote_ccy, rate_dec).map_err(accounting_err)?;
    let policy = build_policy(target_scale, rounding_mode, policy_version)?;
    let result =
        maxfolio_accounting::convert_fx(&source, &fx_rate, &policy).map_err(accounting_err)?;

    let dict = PyDict::new(py);
    dict.set_item("source_amount", result.source.to_decimal_string())?;
    dict.set_item("source_currency", result.source.currency().as_str())?;
    dict.set_item("target_amount", result.target.to_decimal_string())?;
    dict.set_item("target_currency", result.target.currency().as_str())?;
    dict.set_item("target_scale", result.target.scale())?;
    dict.set_item("residual_quote", result.residual_quote)?;
    dict.set_item("residual_scale", result.residual_scale)?;
    dict.set_item("rate", result.rate.rate().to_decimal_string())?;
    dict.set_item("policy_version", result.policy_version)?;
    dict.set_item("rounding_mode", result.mode.as_str())?;
    Ok(dict.unbind())
}

fn parse_position_event_from_canonical(
    raw: &maxfolio_accounting::CanonicalPositionEvent,
) -> PyResult<maxfolio_accounting::PositionEvent> {
    use maxfolio_accounting::{
        CanonicalPositionEventPayload as CP, PositionEvent, PositionEventPayload as P,
        TransferredLot,
    };
    let payload = match &raw.payload {
        CP::BuyFill {
            lot_id,
            quantity,
            quantity_scale,
            total_cost_basis,
            money_scale,
            currency,
            fees,
            tax_term_origin,
            hold_flag,
        } => P::BuyFill {
            lot_id: lot_id.clone(),
            quantity: DomainQuantity::new(quantity, *quantity_scale).map_err(domain_err)?,
            total_cost_basis: match total_cost_basis {
                Some(b) => {
                    Some(DomainMoney::new(b, currency.as_str(), *money_scale).map_err(domain_err)?)
                }
                None => None,
            },
            fees: DomainMoney::new(fees, currency.as_str(), *money_scale).map_err(domain_err)?,
            tax_term_origin: *tax_term_origin,
            hold_flag: *hold_flag,
        },
        CP::SellFill {
            quantity,
            quantity_scale,
            proceeds,
            fees,
            money_scale,
            currency,
            method,
            specific_lot_ids,
        } => {
            let mut spec = Vec::with_capacity(specific_lot_ids.len());
            for (lot_id, q_str) in specific_lot_ids {
                spec.push((
                    lot_id.clone(),
                    DomainQuantity::new(q_str, *quantity_scale).map_err(domain_err)?,
                ));
            }
            P::SellFill {
                quantity: DomainQuantity::new(quantity, *quantity_scale).map_err(domain_err)?,
                proceeds: DomainMoney::new(proceeds, currency.as_str(), *money_scale)
                    .map_err(domain_err)?,
                fees: DomainMoney::new(fees, currency.as_str(), *money_scale)
                    .map_err(domain_err)?,
                method: *method,
                specific_lot_ids: spec,
            }
        }
        CP::Split {
            numerator,
            denominator,
            cash_in_lieu,
            money_scale,
            currency,
            fractional_share_policy,
        } => P::Split {
            numerator: *numerator,
            denominator: *denominator,
            cash_in_lieu: DomainMoney::new(cash_in_lieu, currency.as_str(), *money_scale)
                .map_err(domain_err)?,
            fractional_share_policy: *fractional_share_policy,
        },
        CP::Distribution {
            distribution_kind,
            gross_amount,
            withholding,
            money_scale,
            currency,
            reinvested_lot_id,
            reinvested_quantity,
            reinvested_quantity_scale,
        } => {
            let rq = match (reinvested_quantity, reinvested_quantity_scale) {
                (Some(q_str), Some(q_scale)) => {
                    Some(DomainQuantity::new(q_str, *q_scale).map_err(domain_err)?)
                }
                (None, None) => None,
                _ => {
                    return Err(PyValueError::new_err(
                        "reinvested_quantity and reinvested_quantity_scale must both be set or omitted",
                    ));
                }
            };
            P::Distribution {
                kind: *distribution_kind,
                gross_amount: DomainMoney::new(gross_amount, currency.as_str(), *money_scale)
                    .map_err(domain_err)?,
                withholding: DomainMoney::new(withholding, currency.as_str(), *money_scale)
                    .map_err(domain_err)?,
                reinvested_lot_id: reinvested_lot_id.clone(),
                reinvested_quantity: rq,
            }
        }
        CP::TransferOut {
            transfer_id,
            to_account_id,
            quantity,
            quantity_scale,
            method,
            specific_lot_ids,
        } => {
            let mut spec = Vec::with_capacity(specific_lot_ids.len());
            for (lot_id, q_str) in specific_lot_ids {
                spec.push((
                    lot_id.clone(),
                    DomainQuantity::new(q_str, *quantity_scale).map_err(domain_err)?,
                ));
            }
            P::TransferOut {
                transfer_id: transfer_id.clone(),
                to_account_id: to_account_id.clone(),
                quantity: DomainQuantity::new(quantity, *quantity_scale).map_err(domain_err)?,
                method: *method,
                specific_lot_ids: spec,
            }
        }
        CP::TransferIn {
            transfer_id,
            from_account_id,
            transferred_lots,
        } => {
            let mut lots = Vec::with_capacity(transferred_lots.len());
            for tl in transferred_lots {
                lots.push(TransferredLot {
                    lot_id: tl.lot_id.clone(),
                    transferred_from_lot_id: tl.transferred_from_lot_id.clone(),
                    acquired_at: tl.acquired_at,
                    quantity: DomainQuantity::new(&tl.quantity, tl.quantity_scale)
                        .map_err(domain_err)?,
                    cost_basis: DomainMoney::new(
                        &tl.cost_basis,
                        tl.currency.as_str(),
                        tl.money_scale,
                    )
                    .map_err(domain_err)?,
                    hold_flag: tl.hold_flag,
                });
            }
            P::TransferIn {
                transfer_id: transfer_id.clone(),
                from_account_id: from_account_id.clone(),
                transferred_lots: lots,
            }
        }
        CP::SetLotHold { lot_id, hold_flag } => P::SetLotHold {
            lot_id: lot_id.clone(),
            hold_flag: *hold_flag,
        },
    };

    Ok(PositionEvent {
        event_id: raw.event_id.clone(),
        environment: raw.environment,
        sequence_no: raw.sequence_no,
        effective_at: raw.effective_at,
        settlement_at: raw.settlement_at,
        recorded_at: raw.recorded_at,
        linked_journal_entry_id: raw.linked_journal_entry_id.clone(),
        account_id: raw.account_id.clone(),
        instrument_id: raw.instrument_id.clone(),
        currency: raw.currency,
        payload,
    })
}

/// Computes the canonical SHA-256 content hash of a single position event JSON string.
#[pyfunction]
fn hash_position_event_json(event_json: &str) -> PyResult<String> {
    let raw: maxfolio_accounting::CanonicalPositionEvent = serde_json::from_str(event_json)
        .map_err(|e| PyValueError::new_err(format!("invalid position event JSON: {e}")))?;
    let event = parse_position_event_from_canonical(&raw)?;
    let hash = maxfolio_accounting::hash_position_event(&event).map_err(accounting_err)?;
    Ok(hash.as_str().to_owned())
}

/// Replays a JSON array of canonical position events under `policy_json` into rebuilt projections.
#[pyfunction]
fn replay_positions_json(events_json: &str, policy_json: &str) -> PyResult<String> {
    let raw_events: Vec<maxfolio_accounting::CanonicalPositionEvent> =
        serde_json::from_str(events_json)
            .map_err(|e| PyValueError::new_err(format!("invalid position events JSON: {e}")))?;
    let policy_raw: maxfolio_accounting::ReplayPolicy = serde_json::from_str(policy_json)
        .map_err(|e| PyValueError::new_err(format!("invalid replay policy JSON: {e}")))?;
    let policy = maxfolio_accounting::ReplayPolicy::new(
        &policy_raw.policy_version,
        policy_raw.rounding_mode,
        policy_raw.money_scale,
        policy_raw.quantity_scale,
        policy_raw.default_lot_method,
    )
    .map_err(accounting_err)?;

    let mut events = Vec::with_capacity(raw_events.len());
    for raw in &raw_events {
        events.push(parse_position_event_from_canonical(raw)?);
    }
    let result = maxfolio_accounting::replay_positions(&events, &policy).map_err(accounting_err)?;
    let canonical = maxfolio_accounting::to_canonical_replay_result(&result);
    serde_json::to_string(&canonical)
        .map_err(|e| PyValueError::new_err(format!("serialization error: {e}")))
}

/// Independently verifies conservation invariants on a canonical replay result JSON string.
#[pyfunction]
fn verify_replay_conservation_json(result_json: &str) -> PyResult<bool> {
    let raw: maxfolio_accounting::CanonicalReplayResult = serde_json::from_str(result_json)
        .map_err(|e| PyValueError::new_err(format!("invalid replay result JSON: {e}")))?;

    let mut positions = Vec::with_capacity(raw.positions.len());
    for p in &raw.positions {
        positions.push(maxfolio_accounting::PositionProjection {
            account_id: p.account_id.clone(),
            instrument_id: p.instrument_id.clone(),
            currency: p.currency,
            quantity: DomainQuantity::new(&p.quantity, p.quantity_scale).map_err(domain_err)?,
            total_cost_basis: DomainMoney::new(
                &p.total_cost_basis,
                p.currency.as_str(),
                p.money_scale,
            )
            .map_err(domain_err)?,
            has_unknown_basis: p.has_unknown_basis,
            has_discrepancy_hold: p.has_discrepancy_hold,
            open_lot_count: p.open_lot_count,
            closed_lot_count: p.closed_lot_count,
        });
    }

    let mut lots = Vec::with_capacity(raw.lots.len());
    for l in &raw.lots {
        lots.push(maxfolio_accounting::TaxLot {
            lot_id: l.lot_id.clone(),
            account_id: l.account_id.clone(),
            instrument_id: l.instrument_id.clone(),
            currency: l.currency,
            source_event_id: l.source_event_id.clone(),
            acquired_at: l.acquired_at,
            quantity_open: DomainQuantity::new(&l.quantity_open, l.quantity_scale)
                .map_err(domain_err)?,
            quantity_closed: DomainQuantity::new(&l.quantity_closed, l.quantity_scale)
                .map_err(domain_err)?,
            cost_basis_remaining: DomainMoney::new(
                &l.cost_basis_remaining,
                l.currency.as_str(),
                l.money_scale,
            )
            .map_err(domain_err)?,
            cost_basis_closed: DomainMoney::new(
                &l.cost_basis_closed,
                l.currency.as_str(),
                l.money_scale,
            )
            .map_err(domain_err)?,
            status: l.status,
            hold_flag: l.hold_flag,
            transferred_from_lot_id: l.transferred_from_lot_id.clone(),
            adjustment_chain: l.adjustment_chain.clone(),
        });
    }

    let mut residual_cash = Vec::with_capacity(raw.residual_cash.len());
    for r in &raw.residual_cash {
        residual_cash.push(maxfolio_accounting::ResidualCashBalance {
            account_id: r.account_id.clone(),
            currency: r.currency,
            balance: DomainMoney::new(&r.balance, r.currency.as_str(), r.money_scale)
                .map_err(domain_err)?,
        });
    }

    let mut realized_events = Vec::with_capacity(raw.realized_events.len());
    for ev in &raw.realized_events {
        realized_events.push(maxfolio_accounting::RealizedEventRecord {
            event_id: ev.event_id.clone(),
            account_id: ev.account_id.clone(),
            instrument_id: ev.instrument_id.clone(),
            currency: ev.currency,
            lot_id: ev.lot_id.clone(),
            quantity_disposed: DomainQuantity::new(&ev.quantity_disposed, ev.quantity_scale)
                .map_err(domain_err)?,
            basis_disposed: DomainMoney::new(
                &ev.basis_disposed,
                ev.currency.as_str(),
                ev.money_scale,
            )
            .map_err(domain_err)?,
            proceeds: DomainMoney::new(&ev.proceeds, ev.currency.as_str(), ev.money_scale)
                .map_err(domain_err)?,
            realized_gain_loss: DomainMoney::new(
                &ev.realized_gain_loss,
                ev.currency.as_str(),
                ev.money_scale,
            )
            .map_err(domain_err)?,
        });
    }

    let result = maxfolio_accounting::ReplayResult {
        environment: raw.environment,
        policy_version: raw.policy_version,
        positions,
        lots,
        residual_cash,
        realized_events,
        event_count: raw.event_count,
        content_hash: raw.content_hash,
    };
    maxfolio_accounting::verify_replay_conservation(&result).map_err(accounting_err)?;
    Ok(true)
}

#[pyfunction]
fn hash_virtual_event_json(event_json: &str) -> PyResult<String> {
    let event: maxfolio_accounting::VirtualOwnershipEvent = serde_json::from_str(event_json)
        .map_err(|err| PyValueError::new_err(format!("invalid virtual event JSON: {err}")))?;
    let hash = maxfolio_accounting::hash_virtual_event(&event).map_err(accounting_err)?;
    Ok(hash.as_str().to_owned())
}

#[pyfunction]
fn allocate_virtual_json(
    total_amount: &str,
    currency: &str,
    scale: i64,
    weights_json: &str,
    policy_json: &str,
) -> PyResult<String> {
    let parsed_scale = parse_scale(scale)?;
    let total = DomainMoney::new(total_amount, currency, parsed_scale).map_err(domain_err)?;
    let weights: Vec<maxfolio_accounting::SleeveAllocationWeight> =
        serde_json::from_str(weights_json)
            .map_err(|err| PyValueError::new_err(format!("invalid weights JSON: {err}")))?;
    let policy: maxfolio_accounting::VirtualAllocationPolicy = serde_json::from_str(policy_json)
        .map_err(|err| PyValueError::new_err(format!("invalid policy JSON: {err}")))?;
    let (shares, residual) =
        maxfolio_accounting::allocate_across_sleeves(&total, &weights, &policy)
            .map_err(accounting_err)?;
    let payload = serde_json::json!({
        "allocations": shares
            .into_iter()
            .map(|(sleeve_id, money)| serde_json::json!({
                "sleeve_id": sleeve_id.as_str(),
                "amount": money.to_decimal_string(),
                "currency": money.currency().as_str(),
                "scale": money.scale(),
            }))
            .collect::<Vec<_>>(),
        "residual": {
            "amount": residual.to_decimal_string(),
            "currency": residual.currency().as_str(),
            "scale": residual.scale(),
        }
    });
    serde_json::to_string(&payload)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize allocation JSON: {err}")))
}

#[pyfunction]
fn replay_virtual_ownership_json(events_json: &str, policy_json: &str) -> PyResult<String> {
    let events: Vec<maxfolio_accounting::VirtualOwnershipEvent> = serde_json::from_str(events_json)
        .map_err(|err| PyValueError::new_err(format!("invalid virtual events JSON: {err}")))?;
    let policy: maxfolio_accounting::VirtualAllocationPolicy = serde_json::from_str(policy_json)
        .map_err(|err| PyValueError::new_err(format!("invalid policy JSON: {err}")))?;
    let result =
        maxfolio_accounting::replay_virtual_ownership(&events, &policy).map_err(accounting_err)?;
    serde_json::to_string(&result)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize replay JSON: {err}")))
}

#[pyfunction]
fn verify_virtual_reconciliation_json(
    replay_json: &str,
    physical_cash_json: &str,
    physical_positions_json: &str,
    policy_json: &str,
) -> PyResult<bool> {
    let result: maxfolio_accounting::VirtualOwnershipReplayResult =
        serde_json::from_str(replay_json)
            .map_err(|err| PyValueError::new_err(format!("invalid replay JSON: {err}")))?;
    let physical_cash: Vec<maxfolio_accounting::PhysicalCashBalance> =
        serde_json::from_str(physical_cash_json)
            .map_err(|err| PyValueError::new_err(format!("invalid physical cash JSON: {err}")))?;
    let physical_positions: Vec<maxfolio_accounting::PhysicalPositionBalance> =
        serde_json::from_str(physical_positions_json).map_err(|err| {
            PyValueError::new_err(format!("invalid physical positions JSON: {err}"))
        })?;
    let policy: maxfolio_accounting::VirtualAllocationPolicy = serde_json::from_str(policy_json)
        .map_err(|err| PyValueError::new_err(format!("invalid policy JSON: {err}")))?;
    maxfolio_accounting::verify_virtual_reconciliation(
        &result,
        &physical_cash,
        &physical_positions,
        &policy,
    )
    .map_err(accounting_err)?;
    Ok(true)
}

#[pyfunction]
fn reconcile_external_snapshot_json(request_json: &str) -> PyResult<String> {
    let req: maxfolio_accounting::ReconciliationRequest = serde_json::from_str(request_json)
        .map_err(|err| {
            PyValueError::new_err(format!("invalid reconciliation request JSON: {err}"))
        })?;
    let result = maxfolio_accounting::reconcile_external_snapshot(&req).map_err(accounting_err)?;
    serde_json::to_string(&result).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize reconciliation JSON: {err}"))
    })
}

#[pyfunction]
fn check_financial_invariants_json(request_json: &str) -> PyResult<String> {
    let req: maxfolio_accounting::ReconciliationRequest = serde_json::from_str(request_json)
        .map_err(|err| {
            PyValueError::new_err(format!("invalid reconciliation request JSON: {err}"))
        })?;
    let results = maxfolio_accounting::check_financial_invariants(&req);
    serde_json::to_string(&results)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize invariants JSON: {err}")))
}

#[pyfunction]
fn evaluate_operation_block_json(discrepancies_json: &str, target_scope: &str) -> PyResult<String> {
    let discrepancies: Vec<maxfolio_accounting::DiscrepancyRecord> =
        serde_json::from_str(discrepancies_json)
            .map_err(|err| PyValueError::new_err(format!("invalid discrepancies JSON: {err}")))?;
    let decision = maxfolio_accounting::evaluate_operation_block(&discrepancies, target_scope);
    serde_json::to_string(&decision).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize block decision JSON: {err}"))
    })
}

#[pyfunction]
fn evaluate_decision_freshness_json(
    snapshot_as_of: &str,
    now: &str,
    policy_json: &str,
    decision_type: &str,
) -> PyResult<String> {
    let as_of_ts = maxfolio_domain::Timestamp::parse_rfc3339(snapshot_as_of)
        .map_err(|err| PyValueError::new_err(format!("invalid snapshot_as_of timestamp: {err}")))?;
    let now_ts = maxfolio_domain::Timestamp::parse_rfc3339(now)
        .map_err(|err| PyValueError::new_err(format!("invalid now timestamp: {err}")))?;
    let policy: maxfolio_accounting::ReconciliationPolicy = serde_json::from_str(policy_json)
        .map_err(|err| {
            PyValueError::new_err(format!("invalid reconciliation policy JSON: {err}"))
        })?;
    let dt: maxfolio_accounting::DecisionType =
        serde_json::from_value(serde_json::Value::String(decision_type.to_owned()))
            .map_err(|err| PyValueError::new_err(format!("invalid decision_type: {err}")))?;
    let result = maxfolio_accounting::evaluate_decision_freshness(as_of_ts, now_ts, &policy, dt);
    serde_json::to_string(&result)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize freshness JSON: {err}")))
}

#[pyfunction]
fn get_execution_mode_policy_json(mode: &str) -> PyResult<String> {
    let parsed: maxfolio_domain::ExecutionMode =
        serde_json::from_value(serde_json::Value::String(mode.to_owned()))
            .map_err(|err| PyValueError::new_err(format!("invalid execution_mode: {err}")))?;
    let policy = maxfolio_domain::policy_for_mode(parsed);
    serde_json::to_string(&policy)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize mode policy: {err}")))
}

#[pyfunction]
fn list_execution_mode_policies_json() -> PyResult<String> {
    let policies = maxfolio_domain::list_mode_policies();
    serde_json::to_string(&policies)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize mode policies: {err}")))
}

#[pyfunction]
fn validate_mode_transition_json(request_json: &str) -> PyResult<String> {
    let req: maxfolio_domain::ModeTransitionRequest = serde_json::from_str(request_json)
        .map_err(|err| PyValueError::new_err(format!("invalid transition request JSON: {err}")))?;
    maxfolio_domain::validate_mode_transition(&req)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    let payload = serde_json::json!({
        "allowed": true,
        "from_mode": req.from_mode,
        "to_mode": req.to_mode,
    });
    serde_json::to_string(&payload).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize transition result: {err}"))
    })
}

#[pyfunction]
fn check_execution_port_access_json(mode: &str, requested_port: &str) -> PyResult<String> {
    let parsed_mode: maxfolio_domain::ExecutionMode =
        serde_json::from_value(serde_json::Value::String(mode.to_owned()))
            .map_err(|err| PyValueError::new_err(format!("invalid execution_mode: {err}")))?;
    let parsed_port: maxfolio_domain::ExecutionPortKind =
        serde_json::from_value(serde_json::Value::String(requested_port.to_owned()))
            .map_err(|err| PyValueError::new_err(format!("invalid execution_port: {err}")))?;
    maxfolio_domain::assert_port_access(parsed_mode, parsed_port)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    let payload = serde_json::json!({
        "allowed": true,
        "mode": parsed_mode,
        "requested_port": parsed_port,
    });
    serde_json::to_string(&payload)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize port check: {err}")))
}

#[pyfunction]
fn validate_intraday_schedule_json(policy_json: &str, mode: &str) -> PyResult<String> {
    let policy: maxfolio_domain::IntradaySchedulePolicy = serde_json::from_str(policy_json)
        .map_err(|err| PyValueError::new_err(format!("invalid intraday schedule JSON: {err}")))?;
    let parsed_mode: maxfolio_domain::ExecutionMode =
        serde_json::from_value(serde_json::Value::String(mode.to_owned()))
            .map_err(|err| PyValueError::new_err(format!("invalid execution_mode: {err}")))?;
    maxfolio_domain::validate_intraday_schedule(&policy, parsed_mode)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    let payload = serde_json::json!({
        "valid": true,
        "mode": parsed_mode,
    });
    serde_json::to_string(&payload)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize schedule check: {err}")))
}

fn parse_calendar_kind(raw: &str) -> PyResult<maxfolio_domain::CalendarKind> {
    match raw {
        "trading" => Ok(maxfolio_domain::CalendarKind::Trading),
        "settlement" => Ok(maxfolio_domain::CalendarKind::Settlement),
        "bank" => Ok(maxfolio_domain::CalendarKind::Bank),
        "exceptional_override" => Ok(maxfolio_domain::CalendarKind::ExceptionalOverride),
        _ => Err(PyValueError::new_err(format!(
            "invalid calendar_kind {raw:?}"
        ))),
    }
}

#[pyfunction]
fn parse_calendar_layer_json(raw: &str, format: &str) -> PyResult<String> {
    let fmt = match format {
        "toml" => maxfolio_domain::RulePackFormat::Toml,
        "json" => maxfolio_domain::RulePackFormat::Json,
        _ => {
            return Err(PyValueError::new_err(format!(
                "invalid calendar format {format:?}: expected 'toml' or 'json'"
            )));
        }
    };
    let layer = maxfolio_domain::parse_calendar_layer(raw, fmt)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&layer)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize calendar layer: {err}")))
}

#[pyfunction]
fn validate_and_hash_calendar_layer_json(layer_input_json: &str) -> PyResult<String> {
    let input: maxfolio_domain::CalendarLayerInput = serde_json::from_str(layer_input_json)
        .map_err(|err| PyValueError::new_err(format!("invalid calendar layer input: {err}")))?;
    let layer = maxfolio_domain::validate_calendar_layer_input(input)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&layer)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize calendar layer: {err}")))
}

#[pyfunction]
fn validate_symbol_mappings_json(mappings_json: &str) -> PyResult<String> {
    let mappings: Vec<maxfolio_domain::SymbolMapping> = serde_json::from_str(mappings_json)
        .map_err(|err| PyValueError::new_err(format!("invalid symbol mappings JSON: {err}")))?;
    maxfolio_domain::validate_non_overlapping_symbol_mappings(&mappings)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&serde_json::json!({ "valid": true, "count": mappings.len() }))
        .map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
fn resolve_symbol_mapping_json(
    mappings_json: &str,
    symbol: &str,
    venue_mic: &str,
    effective_at: &str,
    as_of_known_at: &str,
) -> PyResult<Option<String>> {
    let mappings: Vec<maxfolio_domain::SymbolMapping> = serde_json::from_str(mappings_json)
        .map_err(|err| PyValueError::new_err(format!("invalid symbol mappings JSON: {err}")))?;
    let sym = maxfolio_domain::Symbol::parse(symbol)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    let mic = maxfolio_domain::VenueMic::parse(venue_mic)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    let eff = DomainTimestamp::parse_rfc3339(effective_at).map_err(time_err)?;
    let known = DomainTimestamp::parse_rfc3339(as_of_known_at).map_err(time_err)?;
    let resolved = maxfolio_domain::resolve_symbol(&mappings, &sym, &mic, eff, known)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    match resolved {
        Some(m) => Ok(Some(serde_json::to_string(m).map_err(|err| {
            PyValueError::new_err(format!("failed to serialize mapping: {err}"))
        })?)),
        None => Ok(None),
    }
}

#[pyfunction]
fn validate_calendar_bindings_json(bindings_json: &str) -> PyResult<String> {
    let bindings: Vec<maxfolio_domain::CalendarBinding> = serde_json::from_str(bindings_json)
        .map_err(|err| PyValueError::new_err(format!("invalid calendar bindings JSON: {err}")))?;
    maxfolio_domain::validate_non_overlapping_calendar_bindings(&bindings)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&serde_json::json!({ "valid": true, "count": bindings.len() }))
        .map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
fn resolve_calendar_binding_json(
    bindings_json: &str,
    instrument_id: &str,
    effective_at: &str,
    as_of_known_at: &str,
) -> PyResult<String> {
    let bindings: Vec<maxfolio_domain::CalendarBinding> = serde_json::from_str(bindings_json)
        .map_err(|err| PyValueError::new_err(format!("invalid calendar bindings JSON: {err}")))?;
    let inst = DomainInstrumentId::parse(instrument_id).map_err(identity_err)?;
    let eff = DomainTimestamp::parse_rfc3339(effective_at).map_err(time_err)?;
    let known = DomainTimestamp::parse_rfc3339(as_of_known_at).map_err(time_err)?;
    let binding = maxfolio_domain::resolve_calendar_binding(&bindings, &inst, eff, known)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(binding).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize calendar binding: {err}"))
    })
}

#[pyfunction]
fn resolve_calendar_day_json(
    layers_json: &str,
    calendar_id: &str,
    calendar_kind: &str,
    date_str: &str,
) -> PyResult<String> {
    let layers: Vec<maxfolio_domain::CalendarLayer> = serde_json::from_str(layers_json)
        .map_err(|err| PyValueError::new_err(format!("invalid calendar layers JSON: {err}")))?;
    let kind = parse_calendar_kind(calendar_kind)?;
    let resolved = maxfolio_domain::resolve_day(&layers, calendar_id, kind, date_str)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&resolved)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize resolved day: {err}")))
}

#[pyfunction]
fn resolve_instrument_day_json(
    binding_json: &str,
    layers_json: &str,
    date_str: &str,
) -> PyResult<String> {
    let binding: maxfolio_domain::CalendarBinding = serde_json::from_str(binding_json)
        .map_err(|err| PyValueError::new_err(format!("invalid calendar binding JSON: {err}")))?;
    let layers: Vec<maxfolio_domain::CalendarLayer> = serde_json::from_str(layers_json)
        .map_err(|err| PyValueError::new_err(format!("invalid calendar layers JSON: {err}")))?;
    let ctx = maxfolio_domain::resolve_instrument_day(&binding, &layers, date_str)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&ctx)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize instrument day: {err}")))
}

#[pyfunction]
fn compute_settlement_date_json(
    trade_date: &str,
    cycle_days: u8,
    layers_json: &str,
    settlement_calendar_id: &str,
) -> PyResult<String> {
    let layers: Vec<maxfolio_domain::CalendarLayer> = serde_json::from_str(layers_json)
        .map_err(|err| PyValueError::new_err(format!("invalid calendar layers JSON: {err}")))?;
    let res = maxfolio_domain::compute_settlement_date(
        trade_date,
        cycle_days,
        &layers,
        settlement_calendar_id,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&res)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize settlement date: {err}")))
}

#[pyfunction]
fn validate_price_bar_json(raw_json: &str, expected_schema_version: &str) -> PyResult<String> {
    let res =
        maxfolio_domain::price_history::validate_price_bar_json(raw_json, expected_schema_version);
    serde_json::to_string(&res).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize validation result: {err}"))
    })
}

#[pyfunction]
fn validate_granularity_policy_json(
    granularity: &str,
    intraday_justification: Option<&str>,
) -> PyResult<String> {
    let gran: maxfolio_domain::price_history::BarGranularity =
        serde_json::from_value(serde_json::Value::String(granularity.to_string()))
            .map_err(|err| PyValueError::new_err(format!("invalid granularity: {err}")))?;
    maxfolio_domain::price_history::validate_granularity_policy(gran, intraday_justification)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&serde_json::json!({ "valid": true, "granularity": gran.as_str() }))
        .map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
fn compute_dataset_content_hash_json(bar_hashes_json: &str) -> PyResult<String> {
    let hashes: Vec<String> = serde_json::from_str(bar_hashes_json)
        .map_err(|err| PyValueError::new_err(format!("invalid bar_hashes JSON: {err}")))?;
    Ok(maxfolio_domain::price_history::compute_dataset_content_hash(&hashes))
}

#[pyfunction]
fn detect_price_bar_conflict_json(existing_json: &str, candidate_json: &str) -> PyResult<String> {
    let existing: maxfolio_domain::price_history::RawPriceBarInput =
        serde_json::from_str(existing_json)
            .map_err(|err| PyValueError::new_err(format!("invalid existing bar JSON: {err}")))?;
    let candidate: maxfolio_domain::price_history::RawPriceBarInput =
        serde_json::from_str(candidate_json)
            .map_err(|err| PyValueError::new_err(format!("invalid candidate bar JSON: {err}")))?;
    let res = maxfolio_domain::price_history::detect_bar_conflict(&existing, &candidate)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&res)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize conflict result: {err}")))
}

#[pyfunction]
fn compute_split_adjustment_factors_json(
    session_closes_json: &str,
    actions_json: &str,
    basis_date: &str,
) -> PyResult<String> {
    let closes: Vec<maxfolio_domain::price_history::SessionClose> =
        serde_json::from_str(session_closes_json)
            .map_err(|err| PyValueError::new_err(format!("invalid session_closes JSON: {err}")))?;
    let actions: Vec<maxfolio_domain::price_history::CorporateActionInput> =
        serde_json::from_str(actions_json)
            .map_err(|err| PyValueError::new_err(format!("invalid actions JSON: {err}")))?;
    let factors = maxfolio_domain::price_history::compute_split_adjustment_factors(
        &closes, &actions, basis_date,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&factors)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize factors: {err}")))
}

#[pyfunction]
fn classify_price_gaps_json(
    days_json: &str,
    observed_dates_json: &str,
    halted_dates_json: &str,
    synthetic_dates_json: &str,
    inception_date: Option<&str>,
) -> PyResult<String> {
    let days: Vec<maxfolio_domain::price_history::CalendarDayExpectation> =
        serde_json::from_str(days_json)
            .map_err(|err| PyValueError::new_err(format!("invalid days JSON: {err}")))?;
    let observed: Vec<String> = serde_json::from_str(observed_dates_json)
        .map_err(|err| PyValueError::new_err(format!("invalid observed_dates JSON: {err}")))?;
    let halted: Vec<String> = serde_json::from_str(halted_dates_json)
        .map_err(|err| PyValueError::new_err(format!("invalid halted_dates JSON: {err}")))?;
    let synthetic: Vec<String> = serde_json::from_str(synthetic_dates_json)
        .map_err(|err| PyValueError::new_err(format!("invalid synthetic_dates JSON: {err}")))?;
    let gaps = maxfolio_domain::price_history::classify_price_gaps(
        &days,
        &observed,
        &halted,
        &synthetic,
        inception_date,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&gaps)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize gaps: {err}")))
}

#[pyfunction]
fn validate_proxy_links_json(links_json: &str) -> PyResult<String> {
    let links: Vec<maxfolio_domain::price_history::ProxyLinkInput> =
        serde_json::from_str(links_json)
            .map_err(|err| PyValueError::new_err(format!("invalid proxy_links JSON: {err}")))?;
    maxfolio_domain::price_history::validate_proxy_links(&links)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&serde_json::json!({ "valid": true, "count": links.len() }))
        .map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
fn evaluate_retention_policy_json(
    policy_json: &str,
    as_of_date: &str,
    session_date: &str,
    request_kind: &str,
) -> PyResult<String> {
    let policy: maxfolio_domain::price_history::RetentionPolicyInput =
        serde_json::from_str(policy_json).map_err(|err| {
            PyValueError::new_err(format!("invalid retention policy JSON: {err}"))
        })?;
    let kind: maxfolio_domain::price_history::RetentionRequestKind =
        serde_json::from_value(serde_json::Value::String(request_kind.to_string()))
            .map_err(|err| PyValueError::new_err(format!("invalid request_kind: {err}")))?;
    let decision = maxfolio_domain::price_history::evaluate_retention_policy(
        &policy,
        as_of_date,
        session_date,
        kind,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&decision).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize retention decision: {err}"))
    })
}

#[pyfunction]
fn compute_adaptive_poll_interval_json(
    health_status: &str,
    consecutive_failures: u32,
    base_seconds: u64,
    max_seconds: u64,
) -> PyResult<String> {
    let decision = maxfolio_domain::price_history::compute_adaptive_poll_interval(
        health_status,
        consecutive_failures,
        base_seconds,
        max_seconds,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&decision)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize poll decision: {err}")))
}

#[pyfunction]
fn validate_holdings_snapshot_json(payload_json: &str) -> PyResult<String> {
    let input: maxfolio_domain::holdings_macro::HoldingsSnapshotInput =
        serde_json::from_str(payload_json).map_err(|err| {
            PyValueError::new_err(format!("invalid holdings snapshot JSON: {err}"))
        })?;
    let validated = maxfolio_domain::holdings_macro::validate_holdings_snapshot(&input)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&validated).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize holdings snapshot: {err}"))
    })
}

#[pyfunction]
#[pyo3(signature = (root_instrument_id, snapshots_json, as_of_known_at, max_depth = 16))]
fn resolve_look_through_json(
    root_instrument_id: &str,
    snapshots_json: &str,
    as_of_known_at: &str,
    max_depth: usize,
) -> PyResult<String> {
    let snapshots: Vec<maxfolio_domain::holdings_macro::ValidatedHoldingsSnapshot> =
        serde_json::from_str(snapshots_json).map_err(|err| {
            PyValueError::new_err(format!("invalid holdings snapshots JSON: {err}"))
        })?;
    let result = maxfolio_domain::holdings_macro::resolve_look_through(
        root_instrument_id,
        &snapshots,
        as_of_known_at,
        max_depth,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&result).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize look-through result: {err}"))
    })
}

#[pyfunction]
fn compute_holdings_coverage_json(
    instrument_ids_json: &str,
    snapshots_json: &str,
    as_of_known_at: &str,
) -> PyResult<String> {
    let instrument_ids: Vec<String> = serde_json::from_str(instrument_ids_json)
        .map_err(|err| PyValueError::new_err(format!("invalid instrument_ids JSON: {err}")))?;
    let snapshots: Vec<maxfolio_domain::holdings_macro::ValidatedHoldingsSnapshot> =
        serde_json::from_str(snapshots_json).map_err(|err| {
            PyValueError::new_err(format!("invalid holdings snapshots JSON: {err}"))
        })?;
    let report = maxfolio_domain::holdings_macro::compute_holdings_coverage(
        &instrument_ids,
        &snapshots,
        as_of_known_at,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&report)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize coverage report: {err}")))
}

#[pyfunction]
fn validate_macro_series_json(payload_json: &str) -> PyResult<String> {
    let input: maxfolio_domain::holdings_macro::MacroSeriesDefinitionInput =
        serde_json::from_str(payload_json)
            .map_err(|err| PyValueError::new_err(format!("invalid macro series JSON: {err}")))?;
    let validated = maxfolio_domain::holdings_macro::validate_macro_series_definition(&input)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&validated)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize macro series: {err}")))
}

#[pyfunction]
fn resolve_macro_vintages_json(
    observations_json: &str,
    as_of_known_at: &str,
    mode: &str,
) -> PyResult<String> {
    let observations: Vec<maxfolio_domain::holdings_macro::MacroObservationRecord> =
        serde_json::from_str(observations_json).map_err(|err| {
            PyValueError::new_err(format!("invalid macro observations JSON: {err}"))
        })?;
    let parsed_mode = maxfolio_domain::holdings_macro::VintageMode::parse(mode)
        .map_err(|err| PyValueError::new_err(err.to_string()))?;
    let result = maxfolio_domain::holdings_macro::resolve_macro_vintages(
        &observations,
        as_of_known_at,
        parsed_mode,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&result)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize macro vintages: {err}")))
}

#[pyfunction]
fn resolve_yield_curve_json(
    series_defs_json: &str,
    observations_json: &str,
    curve_date: &str,
    as_of_known_at: &str,
) -> PyResult<String> {
    let series_defs: Vec<maxfolio_domain::holdings_macro::ValidatedMacroSeriesDefinition> =
        serde_json::from_str(series_defs_json)
            .map_err(|err| PyValueError::new_err(format!("invalid series_defs JSON: {err}")))?;
    let observations: Vec<maxfolio_domain::holdings_macro::MacroObservationRecord> =
        serde_json::from_str(observations_json).map_err(|err| {
            PyValueError::new_err(format!("invalid macro observations JSON: {err}"))
        })?;
    let result = maxfolio_domain::holdings_macro::resolve_yield_curve_snapshot(
        &series_defs,
        &observations,
        curve_date,
        as_of_known_at,
    )
    .map_err(|err| PyValueError::new_err(err.to_string()))?;
    serde_json::to_string(&result).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize yield curve snapshot: {err}"))
    })
}

fn engine_err(err: maxfolio_engine::EngineError) -> PyErr {
    let code = match err {
        maxfolio_engine::EngineError::OrderNotFound { .. }
        | maxfolio_engine::EngineError::ProviderNotFound { .. } => "NOT_FOUND",
        maxfolio_engine::EngineError::DuplicateClientOrderId { .. }
        | maxfolio_engine::EngineError::ConflictingFill { .. }
        | maxfolio_engine::EngineError::OverfillRejected { .. }
        | maxfolio_engine::EngineError::InvalidStateTransition { .. }
        | maxfolio_engine::EngineError::UnknownSubmissionBlocked { .. } => "CONFLICT",
        maxfolio_engine::EngineError::EnvironmentDenied { .. } => "ENV_DENIED",
        _ => "INVALID",
    };
    PyValueError::new_err(format!("[{code}] {err}"))
}

fn parse_py_decimal(raw: &str, label: &str) -> PyResult<rust_decimal::Decimal> {
    raw.parse::<rust_decimal::Decimal>()
        .map_err(|err| PyValueError::new_err(format!("invalid decimal {label}: {err}")))
}

#[pyfunction]
fn sim_list_provider_templates_json() -> PyResult<String> {
    let templates = maxfolio_engine::builtin_provider_templates();
    serde_json::to_string(&templates).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize provider templates: {err}"))
    })
}

#[pyfunction]
#[pyo3(signature = (order_json, template_id, mode, day_context_json = None))]
fn sim_check_order_eligibility_json(
    order_json: &str,
    template_id: &str,
    mode: &str,
    day_context_json: Option<&str>,
) -> PyResult<String> {
    let order: maxfolio_engine::OrderRequest = serde_json::from_str(order_json)
        .map_err(|err| PyValueError::new_err(format!("invalid order_json: {err}")))?;
    let template = maxfolio_engine::builtin_provider_template(template_id).map_err(engine_err)?;
    let parsed_mode: maxfolio_domain::ExecutionMode = serde_json::from_str(&format!("\"{mode}\""))
        .map_err(|err| PyValueError::new_err(format!("invalid execution mode: {err}")))?;
    let day_ctx: Option<maxfolio_domain::InstrumentDayContext> = match day_context_json {
        Some(raw) => Some(
            serde_json::from_str(raw)
                .map_err(|err| PyValueError::new_err(format!("invalid day_context_json: {err}")))?,
        ),
        None => None,
    };
    let result =
        maxfolio_engine::check_order_eligibility(&order, &template, parsed_mode, day_ctx.as_ref());
    serde_json::to_string(&result).map_err(|err| {
        PyValueError::new_err(format!("failed to serialize eligibility result: {err}"))
    })
}

#[pyfunction]
fn sim_estimate_order_cost_json(
    order_json: &str,
    quote_price: &str,
    adv_qty: &str,
    cost_config_json: &str,
) -> PyResult<String> {
    let order: maxfolio_engine::OrderRequest = serde_json::from_str(order_json)
        .map_err(|err| PyValueError::new_err(format!("invalid order_json: {err}")))?;
    let quote = parse_py_decimal(quote_price, "quote_price")?;
    let adv = parse_py_decimal(adv_qty, "adv_qty")?;
    let cfg: maxfolio_engine::CostModelConfig = serde_json::from_str(cost_config_json)
        .map_err(|err| PyValueError::new_err(format!("invalid cost_config_json: {err}")))?;
    let pred =
        maxfolio_engine::estimate_order_cost(&order, quote, adv, &cfg).map_err(engine_err)?;
    serde_json::to_string(&pred)
        .map_err(|err| PyValueError::new_err(format!("failed to serialize predicted cost: {err}")))
}

#[pyfunction]
fn sim_validate_order_dag_json(orders_json: &str) -> PyResult<String> {
    let orders: Vec<maxfolio_engine::OrderRequest> = serde_json::from_str(orders_json)
        .map_err(|err| PyValueError::new_err(format!("invalid orders_json: {err}")))?;
    let dag = maxfolio_engine::OrderDag::new(orders).map_err(engine_err)?;
    serde_json::to_string(&dag.topo_order())
        .map_err(|err| PyValueError::new_err(format!("failed to serialize topo order: {err}")))
}

#[pyfunction]
fn sim_create_broker_json(config_json: &str) -> PyResult<String> {
    let cfg: maxfolio_simulation::SimulatorConfig = serde_json::from_str(config_json)
        .map_err(|err| PyValueError::new_err(format!("invalid config_json: {err}")))?;
    let sim = maxfolio_simulation::LocalBrokerSimulator::new(cfg).map_err(engine_err)?;
    sim.export_checkpoint().map_err(engine_err)
}

#[pyfunction]
#[pyo3(signature = (checkpoint_json, order_json, quote_price, adv_qty, cost_config_json, fault_profile_json = None))]
fn sim_submit_order_json(
    checkpoint_json: &str,
    order_json: &str,
    quote_price: &str,
    adv_qty: &str,
    cost_config_json: &str,
    fault_profile_json: Option<&str>,
) -> PyResult<String> {
    let mut sim = maxfolio_simulation::LocalBrokerSimulator::from_checkpoint(checkpoint_json)
        .map_err(engine_err)?;
    if let Some(fp_raw) = fault_profile_json {
        let fp: maxfolio_simulation::FaultProfile = serde_json::from_str(fp_raw)
            .map_err(|err| PyValueError::new_err(format!("invalid fault_profile_json: {err}")))?;
        sim.set_fault_profile(fp);
    }
    let order: maxfolio_engine::OrderRequest = serde_json::from_str(order_json)
        .map_err(|err| PyValueError::new_err(format!("invalid order_json: {err}")))?;
    let quote = parse_py_decimal(quote_price, "quote_price")?;
    let adv = parse_py_decimal(adv_qty, "adv_qty")?;
    let cfg: maxfolio_engine::CostModelConfig = serde_json::from_str(cost_config_json)
        .map_err(|err| PyValueError::new_err(format!("invalid cost_config_json: {err}")))?;
    let (ack, fault_event) = sim
        .submit_order_with_quote(&order, quote, adv, &cfg)
        .map_err(engine_err)?;
    let order_snap =
        maxfolio_engine::BrokerPort::get_order(&sim, &ack.order_id).map_err(engine_err)?;
    let pred = sim.predicted_costs.get(ack.order_id.as_str()).cloned();
    let next_checkpoint = sim.export_checkpoint().map_err(engine_err)?;
    let payload = serde_json::json!({
        "checkpoint": serde_json::from_str::<serde_json::Value>(&next_checkpoint)
            .map_err(|err| PyValueError::new_err(err.to_string()))?,
        "ack": ack,
        "order": order_snap,
        "predicted_cost": pred,
        "fault_event": fault_event,
    });
    serde_json::to_string(&payload).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
#[pyo3(signature = (checkpoint_json, order_id, fill_qty, fill_price, fee, executed_at, fill_id = None))]
fn sim_fill_order_json(
    checkpoint_json: &str,
    order_id: &str,
    fill_qty: &str,
    fill_price: &str,
    fee: &str,
    executed_at: &str,
    fill_id: Option<&str>,
) -> PyResult<String> {
    let mut sim = maxfolio_simulation::LocalBrokerSimulator::from_checkpoint(checkpoint_json)
        .map_err(engine_err)?;
    let oid = maxfolio_engine::OrderId::new(order_id).map_err(engine_err)?;
    let qty = parse_py_decimal(fill_qty, "fill_qty")?;
    let price = parse_py_decimal(fill_price, "fill_price")?;
    let parsed_fee = parse_py_decimal(fee, "fee")?;
    let ts = DomainTimestamp::parse_rfc3339(executed_at).map_err(time_err)?;
    let fid = match fill_id {
        Some(raw) => Some(maxfolio_engine::FillId::new(raw).map_err(engine_err)?),
        None => None,
    };
    let (order_snap, fill, applied, fault_event) = sim
        .execute_fill(&oid, qty, price, parsed_fee, ts, fid)
        .map_err(engine_err)?;
    let realized_cost = match sim.predicted_costs.get(order_id) {
        Some(pred) => {
            Some(maxfolio_engine::compare_costs(pred, &order_snap.fills).map_err(engine_err)?)
        }
        None => None,
    };
    let next_checkpoint = sim.export_checkpoint().map_err(engine_err)?;
    let payload = serde_json::json!({
        "checkpoint": serde_json::from_str::<serde_json::Value>(&next_checkpoint)
            .map_err(|err| PyValueError::new_err(err.to_string()))?,
        "order": order_snap,
        "fill": fill,
        "applied": applied,
        "realized_cost": realized_cost,
        "fault_event": fault_event,
    });
    serde_json::to_string(&payload).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
fn sim_cancel_order_json(
    checkpoint_json: &str,
    order_id: &str,
    cancel_id: &str,
    canceled_at: &str,
) -> PyResult<String> {
    let mut sim = maxfolio_simulation::LocalBrokerSimulator::from_checkpoint(checkpoint_json)
        .map_err(engine_err)?;
    let oid = maxfolio_engine::OrderId::new(order_id).map_err(engine_err)?;
    let cid = maxfolio_engine::CancelRequestId::new(cancel_id).map_err(engine_err)?;
    let ts = DomainTimestamp::parse_rfc3339(canceled_at).map_err(time_err)?;
    let outcome =
        maxfolio_engine::BrokerPort::cancel_order(&mut sim, &oid, &cid, ts).map_err(engine_err)?;
    let order_snap = maxfolio_engine::BrokerPort::get_order(&sim, &oid).map_err(engine_err)?;
    let next_checkpoint = sim.export_checkpoint().map_err(engine_err)?;
    let payload = serde_json::json!({
        "checkpoint": serde_json::from_str::<serde_json::Value>(&next_checkpoint)
            .map_err(|err| PyValueError::new_err(err.to_string()))?,
        "outcome": outcome,
        "order": order_snap,
    });
    serde_json::to_string(&payload).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
fn sim_reconcile_snapshot_json(checkpoint_json: &str, as_of: &str) -> PyResult<String> {
    let mut sim = maxfolio_simulation::LocalBrokerSimulator::from_checkpoint(checkpoint_json)
        .map_err(engine_err)?;
    let ts = DomainTimestamp::parse_rfc3339(as_of).map_err(time_err)?;
    let reconciled_order_ids = sim.reconcile_unknown_orders(ts);
    let snapshot = maxfolio_engine::BrokerPort::snapshot(&sim, ts).map_err(engine_err)?;
    let next_checkpoint = sim.export_checkpoint().map_err(engine_err)?;
    let payload = serde_json::json!({
        "checkpoint": serde_json::from_str::<serde_json::Value>(&next_checkpoint)
            .map_err(|err| PyValueError::new_err(err.to_string()))?,
        "reconciled_order_ids": reconciled_order_ids,
        "snapshot": snapshot,
    });
    serde_json::to_string(&payload).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
#[pyo3(signature = (checkpoint_json, reorder = false))]
fn sim_flush_pending_fills_json(checkpoint_json: &str, reorder: bool) -> PyResult<String> {
    let mut sim = maxfolio_simulation::LocalBrokerSimulator::from_checkpoint(checkpoint_json)
        .map_err(engine_err)?;
    let applied_count = sim.flush_pending_fills(reorder).map_err(engine_err)?;
    let next_checkpoint = sim.export_checkpoint().map_err(engine_err)?;
    let payload = serde_json::json!({
        "checkpoint": serde_json::from_str::<serde_json::Value>(&next_checkpoint)
            .map_err(|err| PyValueError::new_err(err.to_string()))?,
        "applied_count": applied_count,
    });
    serde_json::to_string(&payload).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[pyfunction]
fn sim_run_dst_json(config_json: &str) -> PyResult<String> {
    let cfg: maxfolio_simulation::DstConfig = serde_json::from_str(config_json)
        .map_err(|err| PyValueError::new_err(format!("invalid dst config_json: {err}")))?;
    let report = maxfolio_simulation::run_dst_scenario(&cfg).map_err(engine_err)?;
    serde_json::to_string(&report).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[derive(serde::Deserialize)]
struct AccountClassifyImportInput {
    candidates: Vec<maxfolio_engine::account::ImportCandidateRow>,
    #[serde(default)]
    existing_fingerprints: std::collections::BTreeSet<String>,
}

#[pyfunction]
fn account_classify_import_json(payload_json: &str) -> PyResult<String> {
    let input: AccountClassifyImportInput = serde_json::from_str(payload_json)
        .map_err(|err| PyValueError::new_err(format!("invalid import payload: {err}")))?;
    let summary = maxfolio_engine::account::classify_import_batch(
        &input.candidates,
        &input.existing_fingerprints,
    );
    serde_json::to_string(&summary).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[derive(serde::Deserialize)]
struct AccountEligibilityPayload {
    account: maxfolio_engine::account::AccountRecordLite,
    order: maxfolio_engine::types::OrderRequest,
    provider_id: String,
    mode: maxfolio_domain::ExecutionMode,
    #[serde(default)]
    day_context: Option<maxfolio_domain::InstrumentDayContext>,
}

#[pyfunction]
fn account_evaluate_order_eligibility_json(payload_json: &str) -> PyResult<String> {
    let input: AccountEligibilityPayload = serde_json::from_str(payload_json)
        .map_err(|err| PyValueError::new_err(format!("invalid eligibility payload: {err}")))?;
    let template = maxfolio_engine::provider::builtin_provider_template(&input.provider_id)
        .map_err(engine_err)?;
    let result = maxfolio_engine::account::evaluate_account_order_eligibility(
        maxfolio_engine::account::AccountOrderEligibilityInput {
            account: &input.account,
            order: &input.order,
            template: &template,
            mode: input.mode,
            day_context: input.day_context.as_ref(),
        },
    );
    serde_json::to_string(&result).map_err(|err| PyValueError::new_err(err.to_string()))
}

#[derive(serde::Deserialize)]
struct AccountAggregatePayload {
    accounts: Vec<maxfolio_engine::account::AccountRecordLite>,
    positions: Vec<maxfolio_engine::account::AggregationPositionInput>,
    cash_balances: Vec<maxfolio_engine::account::AggregationCashInput>,
    base_currency: String,
}

#[pyfunction]
fn account_aggregate_json(payload_json: &str) -> PyResult<String> {
    let input: AccountAggregatePayload = serde_json::from_str(payload_json)
        .map_err(|err| PyValueError::new_err(format!("invalid aggregate payload: {err}")))?;
    let result = maxfolio_engine::account::aggregate_accounts_for_reporting(
        &input.accounts,
        &input.positions,
        &input.cash_balances,
        &input.base_currency,
    )
    .map_err(PyValueError::new_err)?;
    serde_json::to_string(&result).map_err(|err| PyValueError::new_err(err.to_string()))
}

/// Evaluates provider policy fail-closed rules (M08b: permissions, pins, outage, freshness, rate limits, buckets/FX).
#[pyfunction]
fn evaluate_provider_policy_json(payload_json: &str) -> PyResult<String> {
    let req: maxfolio_engine::provider_policy::ProviderPolicyRequest =
        serde_json::from_str(payload_json).map_err(|err| {
            PyValueError::new_err(format!("invalid provider policy payload: {err}"))
        })?;
    let verdict = maxfolio_engine::provider_policy::evaluate_provider_policy(&req);
    serde_json::to_string(&verdict).map_err(|err| PyValueError::new_err(err.to_string()))
}

fn parse_template_format_str(format: &str) -> PyResult<maxfolio_domain::TemplateFormat> {
    match format {
        "toml" => Ok(maxfolio_domain::TemplateFormat::Toml),
        "json" => Ok(maxfolio_domain::TemplateFormat::Json),
        "yaml" => Ok(maxfolio_domain::TemplateFormat::Yaml),
        _ => Err(PyValueError::new_err(format!(
            "unsupported template format {format:?}: expected 'toml', 'json', or 'yaml'"
        ))),
    }
}

/// Parses, validates, and compiles a declarative TOML/JSON/YAML allocation tree template
/// into account-agnostic target exposures JSON (M09a).
#[pyfunction]
#[pyo3(signature = (raw, format, role_bindings_json=None, rounding_json=None, max_depth=8, look_through_json=None))]
fn compile_allocation_tree_json(
    raw: &str,
    format: &str,
    role_bindings_json: Option<&str>,
    rounding_json: Option<&str>,
    max_depth: u16,
    look_through_json: Option<&str>,
) -> PyResult<String> {
    let fmt = parse_template_format_str(format)?;
    let tpl = maxfolio_domain::parse_allocation_template(raw, fmt)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let role_bindings: Option<maxfolio_engine::RoleBindingMap> = match role_bindings_json {
        Some(s) => Some(
            serde_json::from_str(s)
                .map_err(|e| PyValueError::new_err(format!("invalid role_bindings JSON: {e}")))?,
        ),
        None => None,
    };
    let rounding: maxfolio_engine::TreeRoundingPolicy = match rounding_json {
        Some(s) => serde_json::from_str(s)
            .map_err(|e| PyValueError::new_err(format!("invalid rounding JSON: {e}")))?,
        None => maxfolio_engine::TreeRoundingPolicy::Exact,
    };
    let look_through: Option<maxfolio_engine::LookThroughMap> = match look_through_json {
        Some(s) => Some(
            serde_json::from_str(s)
                .map_err(|e| PyValueError::new_err(format!("invalid look_through JSON: {e}")))?,
        ),
        None => None,
    };
    let compiled = maxfolio_engine::compile_allocation_tree(
        &tpl,
        role_bindings.as_ref(),
        rounding,
        max_depth,
        look_through.as_ref(),
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&compiled).map_err(|e| PyValueError::new_err(e.to_string()))
}

/// Clones an existing validated allocation template into a new immutable version with lineage
/// pinned to the source template's content hash (M09a).
#[pyfunction]
#[pyo3(signature = (source_raw, source_format, new_template_id, new_version, new_name=None, override_children_json=None))]
fn clone_allocation_template_json(
    source_raw: &str,
    source_format: &str,
    new_template_id: &str,
    new_version: &str,
    new_name: Option<&str>,
    override_children_json: Option<&str>,
) -> PyResult<String> {
    let fmt = parse_template_format_str(source_format)?;
    let source = maxfolio_domain::parse_allocation_template(source_raw, fmt)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    let override_children: Option<Vec<maxfolio_domain::AllocationTreeNode>> =
        match override_children_json {
            Some(s) => Some(serde_json::from_str(s).map_err(|e| {
                PyValueError::new_err(format!("invalid override_children JSON: {e}"))
            })?),
            None => None,
        };
    let cloned = maxfolio_domain::clone_allocation_template(
        &source,
        new_template_id.to_string(),
        new_version.to_string(),
        new_name.map(str::to_string),
        override_children,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&cloned).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
fn consolidate_intentions_json(request_json: &str) -> PyResult<String> {
    let request: maxfolio_engine::ConsolidationRequest = serde_json::from_str(request_json)
        .map_err(|e| PyValueError::new_err(format!("invalid consolidation request JSON: {e}")))?;
    let result = maxfolio_engine::consolidate_intentions(&request)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&result).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
fn compute_authorization_policy_hash_json(policy_json: &str) -> PyResult<String> {
    let policy: maxfolio_engine::AuthorizationPolicy = serde_json::from_str(policy_json)
        .map_err(|e| PyValueError::new_err(format!("invalid authorization policy JSON: {e}")))?;
    maxfolio_engine::compute_authorization_policy_hash(&policy)
        .map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
fn evaluate_plan_authorization_json(request_json: &str) -> PyResult<String> {
    let request: maxfolio_engine::PlanAuthorizationRequest = serde_json::from_str(request_json)
        .map_err(|e| {
            PyValueError::new_err(format!("invalid plan authorization request JSON: {e}"))
        })?;
    let verdict = maxfolio_engine::evaluate_plan_authorization(&request)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&verdict).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[derive(serde::Deserialize)]
struct OrderGraphCreateInput {
    graph_id: maxfolio_engine::OrderGraphId,
    #[serde(default)]
    parent_graph_id: Option<maxfolio_engine::OrderGraphId>,
    plan_hash: String,
    plan_version: u64,
    environment: maxfolio_accounting::LedgerEnvironment,
    account_id: maxfolio_domain::LedgerAccountId,
    fencing_token: u64,
    requests: Vec<maxfolio_engine::OrderRequest>,
    available_cash: std::collections::BTreeMap<String, rust_decimal::Decimal>,
    available_lots: std::collections::BTreeMap<String, rust_decimal::Decimal>,
    created_at: maxfolio_domain::Timestamp,
}

#[derive(serde::Deserialize)]
struct OrderGraphSubmitAttemptInput {
    client_order_id: maxfolio_engine::ClientOrderId,
    idempotency_key: String,
    fence_token: u64,
    at: maxfolio_domain::Timestamp,
}

#[derive(serde::Deserialize)]
struct OrderGraphSubmitAckInput {
    ack: maxfolio_engine::SubmitAck,
    fence_token: u64,
}

#[derive(serde::Deserialize)]
struct OrderGraphFillInput {
    fill: maxfolio_engine::FillEvent,
    fence_token: u64,
}

#[derive(serde::Deserialize)]
struct OrderGraphCancelInput {
    client_order_id: maxfolio_engine::ClientOrderId,
    cancel_id: maxfolio_engine::CancelRequestId,
    idempotency_key: String,
    fence_token: u64,
    at: maxfolio_domain::Timestamp,
}

#[derive(serde::Deserialize)]
struct OrderGraphReconcileInput {
    broker_snapshot: maxfolio_engine::OrderSnapshot,
    idempotency_key: String,
    fence_token: u64,
    at: maxfolio_domain::Timestamp,
}

#[derive(serde::Deserialize)]
struct OrderGraphReplanInput {
    fence_token: u64,
    next_version: u64,
}

fn graph_step_json(state: maxfolio_engine::OrderGraphState, changed: bool) -> PyResult<String> {
    serde_json::to_string(&serde_json::json!({
        "state": state,
        "changed": changed,
    }))
    .map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
fn order_graph_create_json(payload_json: &str) -> PyResult<String> {
    let input: OrderGraphCreateInput = serde_json::from_str(payload_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph create JSON: {e}")))?;
    let state = maxfolio_engine::create_order_graph(
        input.graph_id,
        input.parent_graph_id,
        input.plan_hash,
        input.plan_version,
        input.environment,
        input.account_id,
        input.fencing_token,
        input.requests,
        input.available_cash,
        input.available_lots,
        input.created_at,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&state).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
fn order_graph_ready_to_submit_json(state_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let ready = maxfolio_engine::ready_to_submit(&state);
    serde_json::to_string(&ready).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
fn order_graph_record_submit_attempt_json(state_json: &str, cmd_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let cmd: OrderGraphSubmitAttemptInput = serde_json::from_str(cmd_json)
        .map_err(|e| PyValueError::new_err(format!("invalid submit attempt JSON: {e}")))?;
    let (next, changed) = maxfolio_engine::record_submit_attempt(
        &state,
        &cmd.client_order_id,
        &cmd.idempotency_key,
        cmd.fence_token,
        cmd.at,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    graph_step_json(next, changed)
}

#[pyfunction]
fn order_graph_record_submit_ack_json(state_json: &str, cmd_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let cmd: OrderGraphSubmitAckInput = serde_json::from_str(cmd_json)
        .map_err(|e| PyValueError::new_err(format!("invalid submit ack JSON: {e}")))?;
    let (next, changed) = maxfolio_engine::record_submit_ack(&state, &cmd.ack, cmd.fence_token)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    graph_step_json(next, changed)
}

#[pyfunction]
fn order_graph_apply_fill_json(state_json: &str, cmd_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let cmd: OrderGraphFillInput = serde_json::from_str(cmd_json)
        .map_err(|e| PyValueError::new_err(format!("invalid fill command JSON: {e}")))?;
    let (next, changed) = maxfolio_engine::apply_graph_fill(&state, &cmd.fill, cmd.fence_token)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    graph_step_json(next, changed)
}

#[pyfunction]
fn order_graph_request_cancel_json(state_json: &str, cmd_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let cmd: OrderGraphCancelInput = serde_json::from_str(cmd_json)
        .map_err(|e| PyValueError::new_err(format!("invalid cancel command JSON: {e}")))?;
    let (next, changed) = maxfolio_engine::request_graph_cancel(
        &state,
        &cmd.client_order_id,
        cmd.cancel_id,
        &cmd.idempotency_key,
        cmd.fence_token,
        cmd.at,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    graph_step_json(next, changed)
}

#[pyfunction]
fn order_graph_confirm_cancel_json(state_json: &str, cmd_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let cmd: OrderGraphCancelInput = serde_json::from_str(cmd_json)
        .map_err(|e| PyValueError::new_err(format!("invalid confirm cancel command JSON: {e}")))?;
    let (next, changed) = maxfolio_engine::confirm_graph_cancel(
        &state,
        &cmd.client_order_id,
        cmd.cancel_id,
        &cmd.idempotency_key,
        cmd.fence_token,
        cmd.at,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    graph_step_json(next, changed)
}

#[pyfunction]
fn order_graph_reconcile_unknown_json(state_json: &str, cmd_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let cmd: OrderGraphReconcileInput = serde_json::from_str(cmd_json)
        .map_err(|e| PyValueError::new_err(format!("invalid reconcile command JSON: {e}")))?;
    let (next, changed) = maxfolio_engine::reconcile_unknown_order(
        &state,
        &cmd.broker_snapshot,
        &cmd.idempotency_key,
        cmd.fence_token,
        cmd.at,
    )
    .map_err(|e| PyValueError::new_err(e.to_string()))?;
    graph_step_json(next, changed)
}

#[pyfunction]
fn order_graph_propose_replan_json(state_json: &str, cmd_json: &str) -> PyResult<String> {
    let state: maxfolio_engine::OrderGraphState = serde_json::from_str(state_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph state JSON: {e}")))?;
    let cmd: OrderGraphReplanInput = serde_json::from_str(cmd_json)
        .map_err(|e| PyValueError::new_err(format!("invalid replan command JSON: {e}")))?;
    let proposal =
        maxfolio_engine::propose_remainder_replan(&state, cmd.fence_token, cmd.next_version)
            .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&proposal).map_err(|e| PyValueError::new_err(e.to_string()))
}

#[pyfunction]
fn run_order_graph_dst_json(config_json: &str) -> PyResult<String> {
    let config: maxfolio_simulation::OrderGraphDstConfig = serde_json::from_str(config_json)
        .map_err(|e| PyValueError::new_err(format!("invalid order graph DST config JSON: {e}")))?;
    let report = maxfolio_simulation::run_order_graph_dst(&config)
        .map_err(|e| PyValueError::new_err(e.to_string()))?;
    serde_json::to_string(&report).map_err(|e| PyValueError::new_err(e.to_string()))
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
    m.add_class::<InstrumentId>()?;
    m.add_class::<AllocationNodeId>()?;
    m.add_class::<Weight>()?;
    m.add_class::<Position>()?;
    m.add_class::<AccountSnapshot>()?;
    m.add_class::<AllocationEntry>()?;
    m.add_class::<AllocationGroup>()?;
    m.add_class::<EvidenceRef>()?;
    m.add_class::<PortfolioSnapshot>()?;
    m.add_function(wrap_pyfunction!(deduplicate_ids, m)?)?;
    m.add_function(wrap_pyfunction!(validate_portfolio_json, m)?)?;
    m.add_function(wrap_pyfunction!(passive_default_portfolio_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_capabilities_json, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_capability_gate_json, m)?)?;
    m.add_function(wrap_pyfunction!(parse_rule_pack, m)?)?;
    m.add_function(wrap_pyfunction!(validate_rule_pack_set, m)?)?;
    m.add_function(wrap_pyfunction!(compile_strategy_dsl, m)?)?;
    m.add_function(wrap_pyfunction!(build_decision_envelope_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_decision_envelope_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_and_post_journal_json, m)?)?;
    m.add_function(wrap_pyfunction!(build_reversal_journal_json, m)?)?;
    m.add_function(wrap_pyfunction!(compute_ledger_balances_json, m)?)?;
    m.add_function(wrap_pyfunction!(verify_ledger_balanced_json, m)?)?;
    m.add_function(wrap_pyfunction!(convert_fx_quote, m)?)?;
    m.add_function(wrap_pyfunction!(hash_position_event_json, m)?)?;
    m.add_function(wrap_pyfunction!(replay_positions_json, m)?)?;
    m.add_function(wrap_pyfunction!(verify_replay_conservation_json, m)?)?;
    m.add_function(wrap_pyfunction!(hash_virtual_event_json, m)?)?;
    m.add_function(wrap_pyfunction!(allocate_virtual_json, m)?)?;
    m.add_function(wrap_pyfunction!(replay_virtual_ownership_json, m)?)?;
    m.add_function(wrap_pyfunction!(verify_virtual_reconciliation_json, m)?)?;
    m.add_function(wrap_pyfunction!(reconcile_external_snapshot_json, m)?)?;
    m.add_function(wrap_pyfunction!(check_financial_invariants_json, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_operation_block_json, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_decision_freshness_json, m)?)?;
    m.add_function(wrap_pyfunction!(get_execution_mode_policy_json, m)?)?;
    m.add_function(wrap_pyfunction!(list_execution_mode_policies_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_mode_transition_json, m)?)?;
    m.add_function(wrap_pyfunction!(check_execution_port_access_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_intraday_schedule_json, m)?)?;
    m.add_function(wrap_pyfunction!(parse_calendar_layer_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_and_hash_calendar_layer_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_symbol_mappings_json, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_symbol_mapping_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_calendar_bindings_json, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_calendar_binding_json, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_calendar_day_json, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_instrument_day_json, m)?)?;
    m.add_function(wrap_pyfunction!(compute_settlement_date_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_price_bar_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_granularity_policy_json, m)?)?;
    m.add_function(wrap_pyfunction!(compute_dataset_content_hash_json, m)?)?;
    m.add_function(wrap_pyfunction!(detect_price_bar_conflict_json, m)?)?;
    m.add_function(wrap_pyfunction!(compute_split_adjustment_factors_json, m)?)?;
    m.add_function(wrap_pyfunction!(classify_price_gaps_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_proxy_links_json, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_retention_policy_json, m)?)?;
    m.add_function(wrap_pyfunction!(compute_adaptive_poll_interval_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_holdings_snapshot_json, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_look_through_json, m)?)?;
    m.add_function(wrap_pyfunction!(compute_holdings_coverage_json, m)?)?;
    m.add_function(wrap_pyfunction!(validate_macro_series_json, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_macro_vintages_json, m)?)?;
    m.add_function(wrap_pyfunction!(resolve_yield_curve_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_list_provider_templates_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_check_order_eligibility_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_estimate_order_cost_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_validate_order_dag_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_create_broker_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_submit_order_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_fill_order_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_cancel_order_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_reconcile_snapshot_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_flush_pending_fills_json, m)?)?;
    m.add_function(wrap_pyfunction!(sim_run_dst_json, m)?)?;
    m.add_function(wrap_pyfunction!(account_classify_import_json, m)?)?;
    m.add_function(wrap_pyfunction!(
        account_evaluate_order_eligibility_json,
        m
    )?)?;
    m.add_function(wrap_pyfunction!(account_aggregate_json, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_provider_policy_json, m)?)?;
    m.add_function(wrap_pyfunction!(compile_allocation_tree_json, m)?)?;
    m.add_function(wrap_pyfunction!(clone_allocation_template_json, m)?)?;
    m.add_function(wrap_pyfunction!(consolidate_intentions_json, m)?)?;
    m.add_function(wrap_pyfunction!(compute_authorization_policy_hash_json, m)?)?;
    m.add_function(wrap_pyfunction!(evaluate_plan_authorization_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_create_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_ready_to_submit_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_record_submit_attempt_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_record_submit_ack_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_apply_fill_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_request_cancel_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_confirm_cancel_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_reconcile_unknown_json, m)?)?;
    m.add_function(wrap_pyfunction!(order_graph_propose_replan_json, m)?)?;
    m.add_function(wrap_pyfunction!(run_order_graph_dst_json, m)?)?;
    Ok(())
}
