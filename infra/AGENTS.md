# Deployment
Keep all exposed development ports loopback-only. Use disposable volumes for destructive tests. Never use real secrets or a personal runner in public CI. Preserve both AMD64 and ARM64 builds. Test recovery and document irreversible migrations before release.
