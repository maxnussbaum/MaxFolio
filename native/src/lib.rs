//! Infrastructure smoke test, no financial routines.
use pyo3::prelude::*;
#[pymodule]
fn maxfolio_native(m: &Bound<'_, PyModule>) -> PyResult<()> {
    m.add("VERSION", maxfolio_domain::VERSION)
}
