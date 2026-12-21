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
| Candidates examined | 22 |
| Suppressed per run | 2 |
| Duplicate identities per run | 0 |
| Overture requests from local search | 0 |
| Request for 30 after suppression | 23 synthetic rows; true exhaustion reported |
| Cold-process runs | 5 |
| Cold-process index-call median / maximum | 0.11978 s / 0.13536 s |
| Whole cold-process median / maximum | 0.87048 s / 0.89948 s |
| Warm-process runs | 5 |
| Warm index-call median / maximum | 0.00779 s / 0.12207 s |
| Warm process total | 0.8833 s |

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
- Owner authorization blocked.
- FileVault and the resolved internal APFS data volume verified.
- Five of seven pilot directories exist, are private, and resolve to the
  verified volume; temporary and WAL paths are missing.
- The pilot directory is excluded from Time Machine. No destination or local
  snapshots were detected; retention-copy status is verified.
- Database connectivity is not configured; identity, role, RLS, and storage
  attestation are unverified.
- No query started; zero real records persisted; preflight exited 2.

The Time Machine exclusion is verified, but overall storage is still
unverified until the database-created temporary and WAL paths exist on the
approved volume. The admin attestation command returned
admin_database_not_configured; the writer status returned
regional_index_writer_not_configured. No PostgreSQL binary was found in PATH
or the checked common locations, and the checked loopback ports 48471, 5432,
and 63232 had no listener. The owner authorization remains blocked. No real
Overture request was made.

The previous Phase 3F remote query timed out for a 20-result request at
90 seconds. Phase 3G did not repeat the live query. No current live result
count, row-level source distribution, transfer volume, ingestion latency,
eligible-result latency, or real index footprint is available. See
[OVERTURE_PROVIDER_ROOT_CAUSE.md](OVERTURE_PROVIDER_ROOT_CAUSE.md).

## Verification

The full local verifier passed with 139 backend tests, 18 frontend tests across
seven files, all 18 integration scenarios, browser checks, migration checks,
lint, build, and compile steps. The sanitized evidence also records 187 browser
network responses, 47 unique paths, and no page or console errors.

Reproduce with:

    LEADMAP_PGPORT=63232 LEADMAP_REDISPORT=63279 LEADMAP_APIPORT=63210 LEADMAP_FRONTEND_PORT=63217 LEADMAP_AUTHPORT=63218 ./scripts/verify_local.sh

The exact command and run summaries are in
[evidence/phase3g/regression](evidence/phase3g/regression).
