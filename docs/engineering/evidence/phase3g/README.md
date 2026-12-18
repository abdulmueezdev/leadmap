# Phase 3G sanitized evidence

This directory contains only aggregate or synthetic evidence. It contains no
business-level provider records, contact values, credentials, owner authorization
contents, database files, raw provider responses, or private reviewer manifests.

- `baseline/` is the sanitized verification snapshot from the Phase 3F starting
  checkpoint.
- `regression/` is the complete Phase 3G local verifier output, including the
  synthetic regional lifecycle and cold-process/warm-process benchmark.
- `preflight-2026-12-19.json` records this activation attempt's no-query
  owner, database, and storage preflight result. The older `preflight.json`
  file is retained as the earlier Phase 3G preflight snapshot.

The current preflight returned `authorization_blocked` and
`real_ingestion_ready=false`; it started no provider query and persisted
zero real records. The local regression tests used disposable credentials and
synthetic fixtures only.
