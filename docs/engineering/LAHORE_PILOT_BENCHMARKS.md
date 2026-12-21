# Lahore pilot benchmarks — Phase 3G

**Evidence type:** disposable local PostgreSQL, DuckDB, and application
fixtures. No measurement below represents Lahore businesses or a live Overture
extract.

## Targets and current results

| Target | Result |
| --- | --- |
| Local index query within 5 seconds | Synthetic service calls were below the target in all reported runs. |
| End-to-end 20 eligible real records within 10 seconds | Not measured. There are no authorized real rows, and the benchmark does not exercise a live API/worker discovery flow. |
| At least five cold-process and five warm-process runs | Completed: five new Python processes and five searches in one warm process. No OS, filesystem, or database cache reset. |
| No remote calls during local indexed search | Zero Overture requests from the synthetic local search calls. No live indexed-product request was made. |
| No duplicates or denied-source persistence | Synthetic assertions passed. No real source rows were queried or persisted. |
| Restart recovery | Synthetic index state was read in a new database session. Application/worker recovery with real rows is unverified. |
| Real ingestion, transfer, memory, and storage | Not measured. |

## Synthetic regional index

The sanitized benchmark is
[synthetic-regional-benchmark.json](evidence/phase3g/regression/synthetic-regional-benchmark.json).
It exercises 25 explicitly synthetic active-index rows, including two rows
suppressed for the test tenant.

| Measure | Result |
| --- | ---: |
| Requested per run | 20 |
| Returned per run | 20 synthetic rows |
| Suppressed per run | 2 |
| Duplicate identities per run | 0 |
| Overture requests from local search | 0 |
| Cold-process runs | 5 |
| Cold-process index-call median / maximum | 0.10644 s / 0.10920 s |
| Whole cold-process median / maximum | 0.74829 s / 0.75551 s |
| Warm-process runs | 5 |
| Warm index-call median / maximum | 0.00706 s / 0.10627 s |
| Warm process total | 0.76746 s |

“Cold process” means a new Python interpreter and connection pool. It does not
mean that system or database caches were cleared. Returning 20 fixture rows is
not evidence of 20 eligible real businesses.

The full integration suite additionally checked interrupted staging, atomic
activation, rollback boundaries, expiration, deletion, and preservation of
unrelated tenant data. These checks use synthetic fixtures.

## Provider and storage preflight

The current sanitized no-query result is
[preflight-2026-12-21.json](evidence/phase3g/preflight-2026-12-21.json).
Its material results:

- Pinned release 2026-11-18.0 / schema v2.0.0; source-policy bundle verified.
- Owner authorization remains blocked by two unresolved data-handling
  conditions. The current request was recorded in the private approval record,
  but the blockers remain.
- FileVault and the resolved internal APFS data volume verified.
- All seven pilot directories exist, are private, symlink-free, and resolve to
  the verified volume.
- The pilot directory is excluded from Time Machine. No destination or local
  snapshots were detected; retention-copy status is verified.
- Bundled PostgreSQL 16.16 is running on loopback port 48471. Database
  connectivity, identity, restricted role, RLS, and storage attestation are
  verified. Alembic reports no new upgrade operations.
- The regional index is missing and contains zero records. DuckDB 2.0.1
  successfully loaded the locally installed `httpfs` extension with automatic
  downloads disabled; the smoke check made no provider request.
- No query started; zero real records persisted; preflight exited 2.

The database setup and current verification are documented in
[PHASE_3G_LOCAL_POSTGRES_SETUP.md](PHASE_3G_LOCAL_POSTGRES_SETUP.md). No real
Overture request was made because the owner authorization conditions remain
unresolved.

The previous Phase 3F remote query timed out for a 20-result request at
90 seconds. Phase 3G did not repeat the live query. No current live result
count, row-level source distribution, transfer volume, ingestion latency,
eligible-result latency, or real index footprint is available. See
[OVERTURE_PROVIDER_ROOT_CAUSE.md](OVERTURE_PROVIDER_ROOT_CAUSE.md).

## Verification

The full local verifier passed with 139 backend tests, 18 frontend tests across
seven files, all 18 integration scenarios, browser checks, migration checks,
lint, build, and compile steps. The browser run reported 188 responses, 47
unique paths, and no page or console errors.

Reproduce with:

    LEADMAP_PGPORT=63232 LEADMAP_REDISPORT=63279 LEADMAP_APIPORT=63210 LEADMAP_FRONTEND_PORT=63217 LEADMAP_AUTHPORT=63218 ./scripts/verify_local.sh

The exact command and run summaries are in
[evidence/phase3g/regression](evidence/phase3g/regression).
