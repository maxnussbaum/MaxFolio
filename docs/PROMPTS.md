# Agent prompts

## Continue
Read AGENTS.md and PROJECT_CONTEXT.md. Run make roadmap-next. Inspect the highest eligible incomplete feature from `make roadmap-next` and its Q references. Implement one independently verifiable acceptance slice using TDD. Update evidence and run make roadmap and make verify build. Preserve the disabled financial boundary.

## Feature
Read the feature by ID with make feature FEATURE=M01a. Identify dependencies and policy constraints. Show the failing test, implementation, relevant validations, limitations and next eligible task.

## Architecture
Trace one request across the typed frontend, API and worker. Report duplicate implementations, improper dependencies, missing trust boundaries and changes that measurably reduce complexity.

## Defect
Reproduce the defect using synthetic data. Isolate the cause, retain a regression, and test duplicate and interrupted execution before claiming recovery.

## Performance
Use the same immutable data and seed. Measure cold, warm and incremental behavior, peak memory and decision equivalence before changing the implementation.

## Security
Review staged content, distribution paths, workflow permissions, logs and network bindings without accessing real credentials. Use synthetic negative tests.

## Release
Review each dependency and required gate. Report implemented versus planned functionality and skipped tests. Never deploy or publish as part of validation.
