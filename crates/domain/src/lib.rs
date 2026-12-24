//! Reserved boundary for domain. See the feature registry.
pub const VERSION: &str = env!("CARGO_PKG_VERSION");

#[cfg(test)]
mod tests {
    #[test]
    fn version_matches_workspace_release() {
        assert_eq!(super::VERSION, "0.1.0");
    }
}
