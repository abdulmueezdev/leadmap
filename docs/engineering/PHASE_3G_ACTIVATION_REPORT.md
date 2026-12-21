# Phase 3G activation report

**Result: blocked before provider access.** The isolated local PostgreSQL pilot
database and storage safeguards are now verified. The current private
authorization record still has two unresolved data-handling conditions, so no
Overture request was started and no real business records were persisted.

## Run identity

- Date: 2026-12-21
- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Branch: `codex/phase3g-regional-discovery`
- Resumed checkpoint: `c76abd5441acb4429a86096dd8bbe9e00b43c055`
- Requested source: Overture Places, release `2026-11-18.0`, schema `v2.0.0`
- Preflight: no-query dry run; exit code 2 because authorization conditions
  remain unresolved
- Evidence: [sanitized current preflight](evidence/phase3g/preflight-2026-12-21.json)
- Earlier pre-database snapshot: [sanitized preflight](evidence/phase3g/preflight-2026-12-21-pre-database.json)

## Gate results

| Gate | Measured result |
| --- | --- |
| Pinned release policy | Verified for the configured release/schema; no real row provenance was observed. |
| Owner authorization | Blocked with two unresolved data-handling conditions. The current user instruction was recorded in the private approval record, but the conditions were preserved and not cleared. |
| PostgreSQL runtime | Bundled PostgreSQL 16.16 is running locally on loopback port 48471; isolated database `leadmap_phase3g_pilot` is reachable. |
| Database schema and roles | Alembic head is `d9734f2b0a65`; `alembic check` reports no new upgrade operations. Database identity, restricted operator/ingestor role, RLS, and storage attestation all verify. |
| Private runtime configuration | Admin, migrator, and restricted writer connections are stored outside Git in `~/Library/Application Support/LeadMap/phase3g-pilot/credentials/regional-db.env`, mode `0600`; values are not in evidence. |
| FileVault and volume | FileVault and the resolved internal APFS data volume are verified. |
| Pilot paths | All seven required paths exist, are private, symlink-free, and on the approved volume. |
| Time Machine and retention copies | Pilot directory is excluded; no destination or local snapshots; retention-copy status is verified. |
| Worker runtime | Private `LEADMAP_DUCKDB_EXTENSIONS` is configured. DuckDB 2.0.1 loaded the local `httpfs` extension with automatic downloads disabled; no provider network request was made by this smoke check. |
| Regional index | Missing; status check reports zero records. |
| Provider activity | No STAC or object request started. |
| Persistence | Zero real records persisted. |

The user explicitly asked for real Lahore ingestion and live discovery testing.
That request was recorded as the current permission in the private local
authorization file, without changing its other fields. The preflight then
reported `authorization_conditions_unresolved` because two existing
data-handling blockers remain. Those conditions were not removed or inferred
from the request. The ingestion gate therefore remains closed.

## Database provisioning

The machine did not have a system PostgreSQL installation, but the repository
bundles PostgreSQL 16.16. The pilot database was initialized under the approved
Time Machine-excluded directory, bound only to `127.0.0.1:48471`, and configured
with peer authentication for the local socket and SCRAM authentication for
loopback TCP. Roles were scoped so the normal application role cannot assume
the ingestion capability or read storage attestation. Migrations and the
regional role provisioning script were applied; the OS-derived storage
attestation passed.

See [PHASE_3G_LOCAL_POSTGRES_SETUP.md](PHASE_3G_LOCAL_POSTGRES_SETUP.md) for
the exact non-secret provisioning steps and safe local configuration names.

## Local validation

The Phase 3G full local verifier was rerun and exited 0. It reported
139 backend tests, 18 frontend tests across seven files, and 18/18 integration
scenarios passing. Migration checks, lint, build, compile, browser checks, and
the offline synthetic owner-review flow passed. The browser run reported 188
responses, 47 unique paths, and zero console or page errors.

The synthetic regional benchmark used 25 fixture rows. Five new-process and
five warm-process runs each returned 20 synthetic rows, suppressed two rows,
and produced no duplicate identities. The current cold-process index-call
median/maximum was 0.10644/0.10920 seconds and the whole-process
median/maximum was 0.74829/0.75551 seconds. The warm index-call
median/maximum was 0.00706/0.10627 seconds. These are software checks, not live
Lahore business results or end-to-end API/worker measurements.
See [LAHORE_PILOT_BENCHMARKS.md](LAHORE_PILOT_BENCHMARKS.md) and the sanitized
[regression evidence](evidence/phase3g/regression).

No Phase 3G provider request, live record schema validation, real-index restart
recovery, real-row cancellation, or real-data resource measurement has been
demonstrated. No commercial accuracy result was created. The historical
credential scan still reports inherited findings; see
[PHASE_3G_REPORT.md](PHASE_3G_REPORT.md).

## Acceptance gates

| Gate | Status | Evidence or blocker |
| --- | --- | --- |
| Pinned release and source policy | PARTIAL | Policy bundle verified for `2026-11-18.0` / `v2.0.0`; no real row-level provenance checked. |
| Local database and storage | PASS | Bundled PostgreSQL, migrations, roles/RLS, attestation, seven private paths, FileVault/APFS, and Time Machine exclusion verified. |
| Owner authorization | BLOCKED | Two unresolved data-handling conditions remain in the private authorization record. |
| Extraction runtime | PASS | Local `httpfs` extension load verified with autoinstall disabled. |
| Real provider query and persistence | BLOCKED | No query started; zero real records persisted. |
| Lahore discovery uses local index | PASS | Existing Discover path uses the index and fails closed when not ready. |
| Synthetic local search and lifecycle | PASS | Bounded synthetic search, suppression, staging, rollback, expiry, and deletion scenarios passed. |
| Real 20-result performance target | BLOCKED | No real index or real provider results. |
| Full local regression | PASS | 139 backend, 18 frontend, and 18 integration scenarios passed; browser and offline review checks passed. |
| GitHub CI and synchronization | SYNCHRONIZED | Commit-specific Actions status is reported in the final handoff. |
| Commercial evaluation | BLOCKED | No approved service/frame, enrolled real cohort, independent labels, or qualified opportunities. |
| Historical credential incident | BLOCKED | Reachable-history scan has 1,197 redacted findings; owner remediation remains unresolved. |

## Required next actions

1. Resolve both data-handling blockers in the private authorization record. Do
   not clear them without the required owner review/evidence.
2. Rerun the no-query preflight after resolving authorization conditions. Only
   after every gate passes, run the bounded
   manual refresh and report aggregate source-policy counts, query completion,
   persistence, restart recovery, cancellation, cleanup, and storage footprint.
3. Reconcile the inherited credential incident and obtain administrator
   confirmation of branch protection.

This report does not declare production readiness, merge to `main`, or deploy.
