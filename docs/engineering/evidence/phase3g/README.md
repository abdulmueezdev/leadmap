# Phase 3G sanitized evidence

This directory contains aggregate or synthetic evidence only. It contains no
business-level provider rows, contact values, credentials, private owner
authorization contents, database files, raw provider responses, or reviewer
manifests.

- baseline/ is the sanitized verification snapshot from the Phase 3F starting
  checkpoint.
- regression/ is the Phase 3G local verifier output, including synthetic
  regional lifecycle and cold-process/warm-process benchmark data.
- preflight-2026-12-21-pre-database.json preserves the earlier state before
  local PostgreSQL provisioning.
- preflight-2026-12-21.json records the complete no-query preflight after both
  authorization conditions were resolved and before the first provider query.
- source-eligibility-check-2026-12-21.json records aggregate-only results from
  the transient real-provider source-rights check. It retained no row values.
- authorization-review-2026-12-21.json contains sanitized explanations and
  references for both legitimate condition resolutions.
- ingestion-2026-12-21.json records the bounded persistent refresh using
  aggregate policy, transfer, resource, and index counts.
- preflight-post-restart-2026-12-21.json records the refreshed attestation and
  second complete no-query readiness check after database restart.
- live-discovery-2026-12-21.json contains aggregate-only repeated search,
  cancellation, restart-recovery, and storage-size evidence.

The pilot database was restarted successfully. The post-restart check reports
the approved index ready with 1,995 records, matching its validated revision
manifest. The local search benchmark uses a temporary request scope and
emits no provider row values or per-user discovery rows. It is a service-layer
measurement, not an authenticated API or worker-queue benchmark.
