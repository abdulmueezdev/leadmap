# Phase 3G — regional discovery recovery

**Status: implementation complete; real-data activation blocked.** The local
Lahore regional index, product integration, authorization checks, storage
attestation, lifecycle controls, and synthetic regressions are implemented.
The pilot database is now provisioned and verified. No Phase 3G Overture
request or real business-record persistence has occurred because the private
authorization record retains two unresolved data-handling conditions.

## Checkpoint and branch

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: `codex/phase3g-regional-discovery`
- Remote/local checkpoint before this continuation: `c76abd5441acb4429a86096dd8bbe9e00b43c055`
- Synchronization of the updated handoff is recorded after the final push.

## Implementation

- The manual Lahore refresh pins Overture release `2026-11-18.0` and schema
  `v2.0.0`, selects Place files through STAC, and validates normalized rows
  against source and field policy before persistence.
- The local PostgreSQL index supports staged revisions, checksums, atomic
  activation, a seven-day rollback window, 30-day pilot expiry, tenant
  suppression, cancellation, and scoped deletion.
- Lahore discovery uses the local index and fails closed when authorization
  or readiness checks fail. It does not silently fall back to the unreliable
  remote query.
- New guards cover leads, scans, qualification, website intelligence, and
  their workers. A separate restricted operator role and boolean storage
  attestor keep the normal application role outside the ingestion capability.
- DuckDB is transient for extraction. No paid service or persistent DuckDB
  store was introduced.
- Phase 3F's immutable enrollment and prediction manifest checks and separate
  conditional recall, end-to-end qualification recall, abstention, and
  positive-reference coverage metrics remain in place.

## Database and authorization preflight

The pilot uses the repository-bundled PostgreSQL 16.16 runtime under the
approved encrypted, Time Machine-excluded local root. It listens only on
`127.0.0.1:48471`. The database `leadmap_phase3g_pilot` is at Alembic head
`d9734f2b0a65`; `alembic check` reports no new upgrade operations. Database
identity, restricted operator and ingestor roles, RLS, fresh storage
attestation, and all seven private same-volume paths verify. FileVault, the
internal APFS volume, Time Machine exclusion, and retention-copy status also
verify. Private connection values are outside Git in a mode-`0600` runtime
file. Exact non-secret steps are in
[PHASE_3G_LOCAL_POSTGRES_SETUP.md](PHASE_3G_LOCAL_POSTGRES_SETUP.md).

The current sanitized no-query preflight is
[preflight-2026-12-21.json](evidence/phase3g/preflight-2026-12-21.json). The
user's current request is reflected in the private approval record, but two
existing data-handling blockers remain. The private runtime configuration
points to the locally installed DuckDB extension directory; a local smoke
check loaded `httpfs` with automatic downloads disabled and made no provider
request. The index is missing and contains zero rows. The preflight reports
`real_ingestion_ready=false`, `query_started=false`, and `records_persisted=0`.

The pinned policy bundle is verified for the selected release. This is not a
row-level rights result: no real rows were read, so per-record source
provenance and field rights have not been evaluated. Overture Places has
source-specific licensing obligations; see the [Places guide](https://docs.overturemaps.org/guides/places/)
and [attribution documentation](https://docs.overturemaps.org/attribution/).

## Provider finding

The Phase 3F root cause remains remote range-request fan-out against selected
remote Parquet files. STAC selection and query changes enabled repeatable
one-result queries, but a 20-result query still timed out at 90 seconds. Phase
3G has not repeated a live request because the study authorization is not
clear. The local extract path aims to avoid repeated remote range latency but
has not been populated with real data. See
[OVERTURE_PROVIDER_ROOT_CAUSE.md](OVERTURE_PROVIDER_ROOT_CAUSE.md).

## Measured development results

The last verified synthetic regional benchmark used 25 fixture rows. Five
new-process and five warm-process runs each returned 20 synthetic rows,
suppressed two rows, and produced no duplicate identities. Cold-process
index-call median and maximum were 0.10644 s and 0.10920 s; whole-process
median and maximum were 0.74829 s and 0.75551 s. Warm index-call median and
maximum were 0.00706 s and 0.10627 s. Operating-system, filesystem, and
database caches were not cleared. These are not live business discovery
measurements or end-to-end API/worker benchmarks.

The full local verifier was rerun and exited 0 with 139 backend tests, 18 frontend
tests across seven files, and 18 integration scenarios. Migration checks,
lint, build, compile, browser checks, and the offline synthetic owner-review
flow passed. These software checks do not establish real provider access or
commercial performance. The browser run reported 188 responses, 47 unique
paths, and zero console or page errors. The reachable-history scan still found
1,197 redacted inherited findings; current, staged, and outgoing scans passed.
The current branch's commit-specific Actions result is linked in the final
handoff.

No live ingestion time, bytes transferred, real source-policy counts, real
index size, staging/rollback footprint, eligible real-result count, or live
discovery latency has been measured. No commercial accuracy result exists.

## Acceptance gates

| Gate | Status | Evidence or blocker |
| --- | --- | --- |
| Pinned release and source policy | PARTIAL | Policy bundle verified for `2026-11-18.0` / `v2.0.0`; no real row-level rights checked. |
| Local database and storage | PASS | PostgreSQL, migration state, roles/RLS, attestation, seven private paths, FileVault/APFS, and Time Machine exclusion verified. |
| Owner authorization | BLOCKED | Two unresolved data-handling conditions remain in the private authorization record. |
| Extraction runtime | PASS | Local `httpfs` extension loaded in DuckDB 2.0.1 with automatic downloads disabled. |
| Real provider query and persistence | BLOCKED | No Phase 3G query started; zero real records persisted. |
| Local indexed search and lifecycle | PASS, synthetic only | Bounded search, suppression, staging, rollback, expiry, and deletion tested with fixtures. |
| Real 20-result performance target | BLOCKED | No real index or Phase 3G provider results. |
| Local regression suite | PASS | Current full local verifier passed with 139 backend tests, 18 frontend tests, and 18 integration scenarios. |
| GitHub CI and synchronization | SYNCHRONIZED | Final branch commit and its Actions status are included in the handoff. |
| Commercial evaluation | BLOCKED | No approved service/frame, enrolled real cohort, independent labels, or qualified opportunities. |
| Historical credential incident | BLOCKED | Prior reachable-history scan found 1,197 redacted findings; owner remediation remains unresolved. |

## Next steps

1. Resolve both data-handling blockers in the private authorization record.
2. Rerun the no-query preflight. Only when every gate passes, run the bounded
   manual refresh and report aggregate source-policy counts, query completion,
   persistence, restart recovery, cancellation, cleanup, and storage
   footprint.
3. Resolve the inherited credential incident and obtain administrator
   confirmation of branch protection.

This report does not declare production readiness, merge to `main`, or deploy.
