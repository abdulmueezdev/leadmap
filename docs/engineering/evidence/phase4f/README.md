# Phase 4F Sanitized Evidence

This folder contains aggregate evidence for local product stabilization.

- `live-discovery-preflight.json` records the no-query UI readiness check against the authorized 1,995-record local index.
- `live-discovery.json` records 10 bounded discovery trials and aggregate persistence, attribution, restart, isolation, suppression, cancellation, and cleanup checks.
- `live-discovery-attempt-01.json` records the initial 900-second harness timeout, which occurred before query submission. It contains no business-level fields.
- `live-discovery-preflight-attempt-*.json` records the early UI readiness attempts and corrective preflight; these attempts submitted no query and persisted no records.
- `worker-visibility-diagnosis.json` records redacted task-receipt and duration aggregates from the isolated test failure and the fixture-only correction.
- `regression/` contains sanitized verifier status, test counts, browser response paths/statuses, schema counts, and synthetic browser screenshots.

No credentials, environment files, private authorization records, raw logs, browser profiles, business names, contact fields, or record-level screenshots are included. Synthetic browser screenshots are not evidence of real commercial findings. See the [Phase 4F report](../../PHASE_4F_REPORT.md) for interpretation and limitations.
