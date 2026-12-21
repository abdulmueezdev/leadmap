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

## Phase 3G follow-up

Phase 3G retained the measured Phase 3F diagnosis: wide remote object access
caused latency-sensitive request fan-out, and STAC file selection reduced the
scope without making a 20-result remote query reliable. No Phase 3G live query
was run, so the Phase 3F timings, selected-file schema result, object sizes,
query profile, and request counts remain the last measured provider evidence.
They must not be presented as a Phase 3G recheck.

The sanitized 2026-12-21 no-query preflight stopped before STAC or object
access. It reports two unresolved data-handling conditions in the private
owner authorization record; FileVault and the resolved internal APFS volume
verified; all seven pilot directories present, private, symlink-free, and on
that volume; and the Time Machine exclusion, no destination, zero local
snapshots, and retention-copy status verified. The repository-bundled
PostgreSQL 16.16 runtime is provisioned on loopback port 48471. Database
identity, restricted role, RLS, and storage attestation are verified, and
Alembic reports no new upgrade operations. The regional index is missing and
contains zero rows. The private `LEADMAP_DUCKDB_EXTENSIONS` setting now points
to the local DuckDB extension cache; a no-network smoke check loaded `httpfs`
in DuckDB 2.0.1 with auto-install disabled. The preflight exited 2 with `query_started=false` and
`records_persisted=0`.

The Time Machine exclusion was applied and verified. The local PostgreSQL
database setup is documented in
[PHASE_3G_LOCAL_POSTGRES_SETUP.md](PHASE_3G_LOCAL_POSTGRES_SETUP.md). The
current user request is reflected in the private authorization flag, but the
two existing data-handling blockers were retained. No STAC lookup, object
request, or real record persistence has occurred in Phase 3G.

Phase 3G added a source-filtered local regional index path with bounded DuckDB
extraction and PostgreSQL staging/activation controls. Its extraction and
search tests used only local synthetic fixtures; these establish the tested
software behavior, not successful Overture access or live discovery. The UI
uses the local path for Lahore and fails closed if no authorized index is
available; it does not silently fall back to the unreliable remote request.
The local derivative remains unpopulated with real records.

The provider recovery is therefore **not complete**. The measured Phase 3F
root cause remains remote range-request fan-out. The Phase 3G local path is
implemented and its software behavior is covered with synthetic fixtures, but
it is not populated or validated with real data. The prior 90-second timeout
remains a failure; no timeout increase or retry count is claimed as a remedy.
See [PHASE_3G_REPORT.md](PHASE_3G_REPORT.md),
[PHASE_3G_ACTIVATION_REPORT.md](PHASE_3G_ACTIVATION_REPORT.md), and the
[sanitized preflight](evidence/phase3g/preflight-2026-12-21.json).

## Remaining blockers

- The normal 20-result request has not completed within 90 seconds; one-result calls exceed the 45-second default.
- Website, phone and social enrichment fields are omitted from the efficient projection.
- Phase 3G still has two unresolved private data-handling authorization blockers. No real row was persisted or used for restart/persistence testing.
- No eligible commercial cohort, independent labels, qualified opportunities or commercial accuracy result exists for Phase 3F.
- The local/regional derivative still requires resolution of the private study blockers before any refresh.
