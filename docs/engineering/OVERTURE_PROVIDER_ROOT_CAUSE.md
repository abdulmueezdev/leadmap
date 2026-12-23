# Overture Provider Root Cause — Phase 3F

**Status:** Root cause is measured and partially mitigated. The remote provider remains unreliable for ordinary multi-result discovery. Do not treat this phase as production readiness.

## Finding

The recurring timeout is not caused by DNS, an invalid release, schema binding, S3 authorization, DuckDB memory exhaustion or a leaked child process. The original adapter opened a release-wide wildcard covering 16 Place objects totaling 12,045,633,732 declared compressed bytes, then relied on DuckDB's row-group filters. It also sorted the matching remote rows by ID and ran a nested source-license predicate in SQL. Those choices made each query issue many latency-sensitive object-store range reads before returning a small result.

Spatial file selection through the official pinned-release STAC index reduces Manchester to one Place object (771,529,616 declared bytes). The optimized one-result query then reads about 9.7–10.1 MB and scans 6 of that file's 411 row groups, but still performs 36–42 HTTP GETs and takes 51.758–53.290 seconds. A normal 20-result query still times out at 90 seconds. The 45-second adapter default is below the measured one-result latency.

The strongest root-cause signal is request fan-out and latency rather than total payload size: two 64 KiB range probes each took about 1.5 seconds, and a successful one-result query read only about 10 MB while performing dozens of requests. The query profile recorded 127.7 seconds of aggregate remote read time across concurrent operations, 51.9 seconds total query time, 50.4 seconds CPU time, 25.4 MB peak buffer memory, and no spill. A four-thread experiment was slower and read more data than the two-thread runs.

## Bounded experiments

All evidence below is sanitized. No business name, address, provider identifier, contact value, URL, raw response row or reviewer information is included.

| Experiment | Result |
| --- | --- |
| Pinned STAC index and release lookup | Completed in 0.565 s; selected 1 of 16 Place objects for the Manchester bbox, 771,529,616 declared bytes. |
| S3 connectivity and object access | DNS and public S3 access succeeded. Two 65,536-byte range responses returned HTTP 206 with valid Content-Range in 1.561 s and 1.525 s. No 5xx responses were observed in completed query runs. |
| Release schema | Full pinned-file schema bound successfully. The final projected result schema is validated at runtime: 11 expected columns covering ID, name, taxonomy, confidence, address, provenance, operating status and approximate coordinates. |
| Query plan | DuckDB `EXPLAIN` showed `READ_PARQUET`, `FILTER`, `LIMIT` and `PROJECTION`; the repaired plan has no `ORDER_BY`. Completed profile data confirmed row-group pruning: 6/411 groups and 2,652 rows scanned for one result. |
| Original ordered request | The selected-file diagnostic with `ORDER BY id LIMIT 1` was still running after roughly 120 seconds and was manually interrupted. It was not used as a successful query result. |
| Repaired one-result smoke | Three consecutive 90-second bounded production-child runs completed in 52.619 s, 53.290 s and 51.758 s. Each returned one real provider row transiently, passed the source-rights policy and schema validation, and persisted nothing. |
| Normal 20-result request | Timed out at the existing 90-second bound in `remote_query`; child was reaped. No rows or profile were returned by the timed-out child. |
| Cancellation and cleanup | A two-second cancellation returned `scan_cancelled` in 2.04 s. The child was reaped and the temporary query-directory count was unchanged. |
| Four query threads | Completed in 68.013 s with 48 GETs, 13,568,912 bytes read and 11 row groups scanned. The implementation remains at two threads. |

The detailed sanitized values and schema are in [`provider-diagnostics.json`](evidence/phase3f/provider-diagnostics.json). The historical Phase 3E smoke made two 90-second attempts and returned zero businesses; it is retained as the pre-fix baseline in [`provider-attempt.json`](evidence/phase3e/provider-attempt.json).

## Repairs made

- Replaced the global Place wildcard with a pinned-release STAC lookup and bbox intersection.
- Validated selected object paths against the exact AWS bucket, release and Places theme; capped selection at four files and 2.5 GB; failed closed on index, schema, path or size errors.
- Removed full-result remote sorting. DuckDB applies the requested limit first; only that bounded subset is sorted in memory. This order is not a reproducible commercial sampling frame.
- Removed the nested SQL source-list predicate that was part of the expensive plan. Each candidate still passes the existing source/license policy inside the isolated child before any normalized row can be returned. Unknown or denied provenance is dropped and counted.
- Reduced projection to core discovery fields and added an explicit column/type contract. Website, phone and social fields are not fetched and remain `unknown`; they are not inferred.
- Kept the existing memory/temp caps, HTTP timeout/retry, tenant persistence boundaries, scan cancellation and child-process cleanup behavior.

These changes materially reduce scope and produce repeatable one-result completion, but they do not satisfy reliable 20-result discovery or the default 45-second deadline. The result is a partial recovery with a documented blocker.

## Regional extract evaluation

An encrypted local or regional derivative could avoid repeated public-object range latency. It has **not** been introduced. The official [DuckDB guide](https://docs.overturemaps.org/getting-data/duckdb/) documents remote GeoParquet access; the official [Python client guide](https://docs.overturemaps.org/getting-data/overturemaps-py/) uses STAC to select bbox-relevant files, and the [Places guide](https://docs.overturemaps.org/guides/places/) documents the Places theme and release schema.

Trade-offs measured or known from this investigation:

- **Storage:** one observed Manchester-intersecting raw Place object is 771.5 MB compressed; the entire pinned Place theme is 12.05 GB. The eventual policy-filtered derivative size is unmeasured. A safe release swap needs temporary space for the active and staged extracts at once.
- **Refresh:** pin each release and schema, select objects via STAC, build a derivative, verify schema and source policy, compare aggregate counts/checksums, then atomically activate it. Keep the prior version only for a short rollback window and delete it under a documented retention policy. Release cadence and refresh timing must be chosen by the owner.
- **Source rights and attribution:** the raw tile is mixed-source. A cache must be derived only from records whose every source is approved by the current policy; it must exclude Foursquare and other denied/unknown sources before storage. Preserve per-record provenance, applicable license IDs and Overture/source attribution in exports. Retaining the raw mixed-source Parquet file would conflict with the present no-retention rule for denied sources.
- **Cost:** no hosting region or storage vendor was selected, so no dollar estimate is claimed. Cost depends on filtered extract size, active plus staged copies, refresh transfer/egress, backups and monitoring. The observed raw-object size supplies a storage/transfer bound, not a price quote.
- **Operations:** local queries trade repeated request latency for disk use, a release-aware ingestion job, schema/source-policy monitoring, atomic refresh and rollback, encryption at rest, access controls and deletion evidence. A cached extract could make repeated discovery predictable, but it increases retained-data and incident scope.
- **Authorization:** applicable Overture source rights were checked for transient returned rows. No study authorization was available to persist real records or a derivative. Owner approval and an approved retention location are required before implementation or persistence.

Until those decisions are recorded, do not persist real provider records. The
Phase 3G Lahore workflow fails closed when its local index is unauthorized or
unavailable; it does not silently fall back to the remote request.

## Phase 3G follow-up — live pilot result

The earlier Phase 3F diagnosis remains: the remote 20-result adapter suffered
latency-sensitive remote range-request fan-out and did not meet its timeout.
The 2026-12-21 Phase 3G continuation resolved the two pilot authorization
conditions through the approved process, refreshed the storage attestation,
and passed the full no-query preflight before fetching or persisting records.

A bounded transient source check on release 2026-11-18.0 completed schema
v2.0.0 validation and per-record policy evaluation. It classified 2,012
candidates as 1,995 eligible and 17 rejected. The subsequent authorized refresh
selected one Place file with 747,530,276 declared bytes, transferred
13,941,371 bytes in 57 HTTP GETs, completed in 13.971 seconds, and activated
1,995 permitted records. It reported zero server errors and zero temporary
bytes; raw mixed-source Parquet was not retained. These results are Phase 3G
measurements and do not revise the old Phase 3F timeout measurements.

Lahore's normal path now reads the local filtered PostgreSQL index. Five
fresh-process and five warm 20-result service searches completed before and
after a successful local database restart. After restart, the refreshed
attestation and full no-query preflight passed, and the manifest-consistent
index remained ready with 1,995 entries. The post-restart cold-query median and
maximum were 0.0232 and 0.0268 seconds; the warm-query median and maximum were
0.0153 and 0.0389 seconds. These service-level timings exclude authentication,
HTTP handling, scan-session persistence, queue delay, worker startup, and
browser rendering. The ephemeral request scope had no user-specific suppression
rows, so the measurement does not replace the synthetic tenant-suppression
regression tests or a full authenticated flow.

The local measured footprint after restart was 15,801,367 bytes for the pilot
database, 6,242,304 bytes for the regional tables and indexes, 33,554,432
bytes for WAL, and zero bytes in staging. This is one local snapshot, not a
capacity or cost forecast. The pilot uses a fixed 30-day retention window and
seven-day rollback policy; refresh does not extend expiry.

The original remote 20-result timeout remains unresolved. The local strategy
avoids remote range requests during normal Lahore discovery by materializing
only policy-eligible records for this internal pilot. It does not establish
full-area completeness, commercial accuracy, or production readiness. The
sanitized reports are [PHASE_3G_REPORT.md](PHASE_3G_REPORT.md),
[PHASE_3G_ACTIVATION_REPORT.md](PHASE_3G_ACTIVATION_REPORT.md), and the
[live evidence directory](evidence/phase3g).

## Remaining blockers and limits

- The Phase 3F remote 20-result request still failed to complete within its
  90-second bound; one-result calls exceeded the 45-second default.
- Website, phone, and social enrichment fields remain outside the optimized
  remote projection. The local pilot's source-provenance fields are retained
  only where the row-level policy permits them.
- No approved commercial service frame, independent labels, qualified
  opportunities, or commercial accuracy result exists.
- Authenticated HTTP and worker-queue latency, tenant-specific live
  suppression, scheduled production deletion, and production deployment
  behavior were not tested by the service-level pilot benchmark.
- The inherited historical credential incident and administrator branch
  protection review remain open repository-security follow-ups.

Phase 3G verifies the authorized internal local pilot only. Do not merge to
main, deploy, or call it production-ready.
