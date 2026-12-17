# Lahore pilot benchmarks — Phase 3G

**Evidence type:** Disposable PostgreSQL, DuckDB, and application fixtures only.
These figures do not represent Lahore businesses or a live Overture extract.

## Acceptance targets

| Target | Phase 3G result |
| --- | --- |
| Local index query ≤ 5 seconds | Synthetic `search_many` calls pass in all measured runs. The data set has 25 synthetic fixture rows; real-data performance is unverified. |
| Complete discovery of 20 eligible records ≤ 10 seconds | Not demonstrated. The benchmark calls the local index service, not a real end-to-end HTTP/API/worker path, and there are zero authorized real rows. |
| At least five cold-process and five warm-process runs | Completed: five new Python processes, then five searches in one warm Python process. No operating-system or database cache reset. |
| No remote Overture calls in normal indexed search | The exercised local `search_many` function made zero Overture requests. No live indexed-product request was made. |
| No duplicates or denied-source persistence | Synthetic assertions pass. No real source rows were queried or persisted. |
| Verified restart recovery | A new database session read the same synthetic active revision. Application/worker restart with real index rows is blocked by the owner gate. |
| Ingestion time/network/memory/index and stage storage | Only a local synthetic Parquet fixture was measured. Real ingestion, transfer, peak process RSS, index size, and active/staged/rollback storage remain unmeasured. |

## Synthetic extraction fixture

The Phase 3G unit suite created local Parquet fixtures and exercised the real
DuckDB extraction query while intercepting STAC selection and HTTP log setup.
It ran five times:

| Measure | Result |
| --- | ---: |
| Synthetic input rows | 2/run |
| Rows accepted after source policy | 1/run |
| Denied-source rows rejected | 1/run |
| Median extraction time | 0.0183 s |
| Maximum extraction time | 0.0271 s |
| HTTP GETs | 0 |
| Spill bytes at query end | 0 |

These are fixture timings, not an Overture download or production-ingestion
measurement. The test does not report peak RSS or persistent database size.

## Synthetic regional index search

The integration scenario staged and searched 25 clearly synthetic index rows.
Two leading rows were suppressed for one synthetic tenant.

| Measure | Result |
| --- | ---: |
| Requested | 20 |
| Returned in each measured run | 20 synthetic rows |
| Suppressed per run | 2 |
| Duplicate identities per run | 0 |
| Overture requests from `search_many` | 0 |
| Request for 30 after suppression | 23 returned, genuine exhaustion reported |
| Candidates examined for request 20 | 22 |

The 20/20 result is **not** a successful 20-business result. It only verifies
that the local service continues after tenant suppressions and fills a count
from a synthetic fixture.

## Process timing

Five cold-process runs each launched a new Python interpreter, engine, and
database connection pool, then made one local index search. The parent timing
includes Python process launch and exit; the child index-call timing includes
creating the first database connection. Five warm runs used one interpreter and
engine, with a new session per call and a reusable local connection pool.

| Measure | Cold process, 5 runs | Warm process, 5 runs |
| --- | ---: | ---: |
| Index-call median | 0.10349 s | 0.00577 s |
| Index-call maximum | 0.10669 s | 0.10482 s |
| Process median / total | 0.73803 s median per process | 0.75650 s total for the one process and five searches |
| Process maximum | 0.78254 s | Included in the one-process total |
| Cache cleared | No | No |

“Cold process” means a new Python process and connection pool. File-system,
PostgreSQL, and operating-system caches were not cleared; these are not hardware
cold-cache results. The warm process reuses imported code and a connection pool.

## Real provider and storage results

The no-query refresh preflight returned:

```json
{
  "authorization_status": "authorization_blocked",
  "storage_status": "verified",
  "real_ingestion_ready": false,
  "query_started": false,
  "real_records_persisted": 0,
  "exit_code": 2
}
```

FileVault status was verified On. The owner authorization contents were not
read or changed; the private record still blocks ingestion. The owner’s actual
application database, database role, backup path, and volume were not connected
or verified. Therefore Phase 3G made zero live Overture requests and persisted
zero real records. No live eligible/rejected counts, website/phone availability,
network bytes, transfer time, database size, disk footprint, or real
20-result/API completion time exists.

For the previous bounded remote measurements and timeout diagnosis, see
[`OVERTURE_PROVIDER_ROOT_CAUSE.md`](OVERTURE_PROVIDER_ROOT_CAUSE.md). Its normal
20-result remote query timed out at 90 seconds; Phase 3G did not repeat it
because the local owner record reports blocked.

## Reproduction

The process benchmark and synthetic extraction run as part of:

```sh
LEADMAP_EVIDENCE_PHASE=phase3g ./scripts/verify_local.sh regression
```

The full verifier passed with 136 backend tests, 18 frontend tests across seven
files, and 18/18 integration scenarios. Sanitized outputs and exact measured
values are in [`evidence/phase3g/regression`](evidence/phase3g/regression).
