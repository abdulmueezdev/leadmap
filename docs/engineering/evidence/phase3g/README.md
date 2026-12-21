# Phase 3G sanitized evidence

This directory contains only aggregate or synthetic evidence. It contains no
business-level provider records, contact values, credentials, private owner
authorization contents, database files, raw provider responses, or reviewer
manifests.

- `baseline/` is the sanitized verification snapshot from the Phase 3F starting
  checkpoint.
- `regression/` is the completed Phase 3G local verifier output, including
  synthetic regional lifecycle and cold-process/warm-process benchmark data.
- `preflight-2026-12-21-pre-database.json` preserves the earlier state before
  local PostgreSQL provisioning.
- `preflight-2026-12-21.json` records the current no-query database,
  authorization, and storage preflight.

The current preflight verifies the bundled PostgreSQL 16.16 pilot database,
current migration state, scoped roles/RLS, storage attestation, all seven
private same-volume paths, FileVault, APFS, Time Machine exclusion, and
retention-copy status. A no-network check loaded the configured DuckDB 2.0.1
`httpfs` extension with automatic downloads disabled. The private
authorization record still has two unresolved data-handling conditions. The
regional index is missing and has zero records. The preflight made no provider
request and persisted zero real records. Local regression tests use
disposable credentials and synthetic fixtures only.
