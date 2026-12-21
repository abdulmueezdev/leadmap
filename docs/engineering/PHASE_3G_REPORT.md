# Phase 3G — regional discovery recovery

**Status: PARTIAL; activation is blocked.** The Lahore regional index path,
product integration, authorization checks, storage attestation, lifecycle
controls, and synthetic regressions are implemented. The real-business
discovery objective is not complete: this run made no live Overture request
and persisted zero real business records.

## Checkpoint and branch

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: codex/phase3g-regional-discovery
- Starting checkpoint for this activation work: 1d25b843681c9cb2308e19878d09ed750c78cb73
- The remote branch matched that checkpoint when checked before implementation.
  A fresh fetch later failed because github.com did not resolve in the shell
  environment. Final remote synchronization must be verified after the changes
  are committed and pushed.

## Implementation

- The manual Lahore refresh pins Overture release 2026-11-18.0 and schema
  v2.0.0, selects Place files through STAC, and validates each normalized row
  against the source and field policy before persistence.
- A shared PostgreSQL index supports staged revisions, checksums, atomic
  activation, a seven-day rollback window, 30-day pilot expiry, tenant
  suppression, cancellation, and scoped deletion.
- Lahore discovery uses the local index and fails closed when its authorization
  or readiness checks fail. It does not fall back silently to the unreliable
  remote query.
- New guards cover leads, scans, qualification, website intelligence, and their
  workers. A separate restricted operator role and boolean storage attestor
  keep the normal application role outside the ingestion role.
- DuckDB is transient for extraction. No paid service or persistent DuckDB
  store was introduced.
- Phase 3F's immutable enrollment and prediction manifest checks and the
  separate conditional recall, end-to-end qualification recall, abstention,
  and positive-reference coverage metrics remain in place.

## Rights and activation preflight

The pinned policy bundle is verified for the selected release. This is not a
row-level rights result: no real rows were read, so source-specific provenance
and field rights have not been evaluated. The Overture Places guide and
attribution documentation describe source-specific licensing obligations:
[Places guide](https://docs.overturemaps.org/guides/places/) and
[attribution](https://docs.overturemaps.org/attribution/).

The current sanitized no-query preflight is
[preflight-2026-12-21.json](evidence/phase3g/preflight-2026-12-21.json).
It reports:

- Owner authorization: blocked.
- FileVault and the resolved internal APFS data volume: verified.
- Pilot directories: five of seven exist, are private, and resolve to the
  approved volume; temporary and WAL paths are missing.
- Time Machine: the pilot directory is excluded; no destination or local
  snapshots; retention-copy status verified.
- Database connectivity: not configured. Database identity, role, RLS, and
  storage attestation are unverified.
- Real ingestion readiness: false. No provider query started; zero real records
  persisted; preflight exit code 2.

The initial attempt to add the approved Time Machine exclusion required root
privileges. On 2026-12-21, the user reported it was applied and a live
read-only check returned [Excluded]. The elevated no-query preflight now
verifies that exclusion and the encrypted volume. The exclusion closes one
retention gate, but the missing temporary and WAL paths still leave overall
storage unverified.

No local PostgreSQL binary or listener was found in the checked locations and
ports; neither the admin database connection nor the restricted writer
connection is configured. The private owner authorization remains blocked.
Do not query or persist real records until these remaining gates are resolved.

## Measured development results

The regression integration suite passed all 18 scenarios. Synthetic regional
fixtures exercised suppression, a 20-result bounded search, exhaustion,
interrupted staging, activation, rollback, expiry, deletion, and preservation
of unrelated tenant data. These are software checks with synthetic rows, not
real Lahore business results.

The sanitized regional benchmark reports five new-process searches and five
warm-process searches against 25 synthetic rows. Each run returned 20 fixture
rows, examined 22 candidates, suppressed two rows, and reported no duplicate
identities. Cold-process index-call median and maximum were 0.11978 s and
0.13536 s; whole-process median and maximum were 0.87048 s and 0.89948 s.
Warm index-call median and maximum were 0.00779 s and 0.12207 s. Operating
system, filesystem, and database caches were not cleared. These measurements
are not a hardware cold-cache or end-to-end API/worker benchmark.

No live ingestion time, bytes transferred, real source-policy counts, real
index size, stage/rollback footprint, eligible real-result count, or live
discovery latency was measured. The last remote provider measurement remains
Phase 3F's 20-result timeout at 90 seconds; Phase 3G did not repeat it because
authorization and storage gates blocked provider access. See
[OVERTURE_PROVIDER_ROOT_CAUSE.md](OVERTURE_PROVIDER_ROOT_CAUSE.md).

## Verification

The full local verifier exited 0:

- Fresh and upgrade migrations, Alembic drift, duplicate guard, Python compile,
  and workflow policy checks passed.
- 139 backend tests passed.
- 18 frontend tests across seven files, lint, and production build passed.
- All 18 API, worker, database, regional, and browser integration scenarios
  passed. Browser checks recorded 187 network responses, 47 unique paths, and
  zero console or page errors.
- The offline owner-review browser flow passed using synthetic fixtures.
- Current-worktree secret scan passed after evidence packaging.
- Reachable-history secret scan reported 1,197 redacted findings from the
  inherited credential incident. This remains an unresolved security gate.

Exact command and sanitized evidence are under
[evidence/phase3g/regression](evidence/phase3g/regression). The frontend build
retains an existing large-chunk advisory: 679.28 kB JavaScript and 192.31 kB
gzip. No live Overture or website pilot ran.

## Acceptance gates

| Gate | Status | Evidence or blocker |
| --- | --- | --- |
| Pinned release and source policy | PARTIAL | Policy bundle verified for 2026-11-18.0 / v2.0.0; no real row-level rights checked. |
| Local storage and authorization | BLOCKED | Time Machine exclusion and encrypted volume verified; two paths missing; database is not configured; private owner authorization is blocked. |
| Real provider query and persistence | BLOCKED | No query started; zero real records persisted. |
| Lahore discovery uses local index | PASS | Existing Discover path uses the index and fails closed when not ready. |
| Synthetic local search and lifecycle | PASS | Bounded synthetic search, suppression, staging, rollback, expiry, and deletion scenarios passed. |
| Real 20-result performance target | BLOCKED | No real index or real provider results. |
| Full local regression | PASS | 139 backend, 18 frontend, and 18 integration scenarios passed; browser and offline review checks passed. |
| GitHub CI and synchronization | PENDING | Must be verified for the final pushed commit. |
| Commercial evaluation | BLOCKED | No approved service/frame, enrolled real cohort, independent labels, or qualified opportunities. |
| Historical credential incident | BLOCKED | Reachable-history scan has 1,197 redacted findings. |

## Required owner actions

1. Provide an approved local PostgreSQL runtime for the isolated pilot
   database, configure the admin and restricted writer connections through
   private runtime configuration, and provision the missing temporary and WAL
   paths with the database data directory.
2. Update the private authorization record to permit the specific pinned
   ingestion and evaluation purpose. Keep it private.
3. Rerun the no-query preflight. Only after every gate passes, run one bounded
   manual refresh, inspect aggregate source-policy counts, and measure query
   completion,
   persistence, restart recovery, cancellation, and resource cleanup.
4. Resolve the inherited credential incident and obtain an administrator
   confirmation of branch protection.

This report does not declare production readiness, merge to main, or deploy.
