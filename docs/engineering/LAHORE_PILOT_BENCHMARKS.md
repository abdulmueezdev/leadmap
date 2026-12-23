# Lahore pilot benchmarks — Phase 3G

**Evidence type:** one bounded live Overture source check, one authorized
persistent refresh, and application-role queries against the local real-data
index. All reported discovery outputs are aggregate only. No provider row
values are included.

## Targets and current results

| Measure | Result |
| --- | --- |
| Pinned real source query completes | Pass: transient source check in 14.043 s; persistent refresh in 13.971 s. |
| Schema and per-record source policy | Pass for release 2026-11-18.0 / schema v2.0.0: 2,012 candidates, 1,995 eligible, 17 rejected. |
| Persistent index | Pass: 1,995 records activated; current manifest and row count verified after restart. |
| Twenty-result local discovery | Pass at the service layer: five fresh-process and five warm queries before and after restart each returned 20 eligible records. |
| End-to-end authenticated API/worker within 10 seconds | Not measured: the benchmark called the application service directly using an ephemeral, unpersisted request scope. |
| Restart recovery | Pass for the isolated pilot database: restart exit code 0, index status ready, and post-restart discovery completed. |
| Cancellation and cleanup | Pre-query application-service cancellation returned zero records; staging remained empty. Active HTTP/worker interruption latency was not measured. |
| Raw provider file retention | None: zero raw Parquet retained; temporary bytes at query end were zero. |

## Live extraction and index size

The provider selected one file with 747,530,276 declared bytes and made 57 HTTP
GET requests. The refresh transferred 13,941,371 bytes and reported zero server
errors. Peak process memory was 224,256 KiB during the transient source check
and 225,680 KiB during persistent refresh. Source attribution counts were 1
AllThePlaces, 1,958 Meta, 36 Microsoft, and 1,995 Overture associations;
counts can overlap by record. License counts were 1 CC0-1.0 and 1,995
CDLA-Permissive-2.0. The 17 source-policy rejected candidates were not
persisted.

At the post-restart sample, the full pilot database used 15,801,367 bytes,
regional index tables and indexes used 6,242,304 bytes, the entries table and
its indexes used 6,152,192 bytes, WAL used 33,554,432 bytes, and staging used
zero bytes. These are point-in-time local measurements. They do not include
cost projections or growth estimates.

## Live service discovery timings

Five new-process and five warm 20-result searches completed before restart.
The same ten-search set completed after restart. No operating-system or
database caches were cleared.

| Measurement | Before restart | After restart |
| --- | ---: | ---: |
| Cold query median / maximum | 0.0236 / 0.0251 s | 0.0232 / 0.0268 s |
| Cold-process wall median / maximum | 0.1159 / 0.1194 s | 0.1197 / 0.1219 s |
| Warm query median / maximum | 0.0130 / 0.0239 s | 0.0153 / 0.0389 s |
| Warm-call wall median / maximum | 0.0184 / 0.1261 s | 0.0215 / 0.1357 s |

The ephemeral request scope had no matching suppression rows, so the measured
suppression count was zero. Existing synthetic regression tests continue to
verify tenant suppression with explicit fixtures. These query timings exclude
HTTP authentication, scan-session persistence, queue delay, worker startup,
and browser rendering; they are not full product end-to-end timings.

Sanitized per-run evidence is in
[live-discovery-2026-12-21.json](evidence/phase3g/live-discovery-2026-12-21.json).

## Synthetic regional index

The prior sanitized benchmark is
[synthetic-regional-benchmark.json](evidence/phase3g/regression/synthetic-regional-benchmark.json).
It uses 25 explicitly synthetic active-index rows, including two rows
suppressed for its test tenant. Five new-process and five warm-process runs
returned 20 synthetic rows, suppressed two, and found no duplicate identities.
Those fixture timings remain separate from the live measurements above.

## Authorization and preflight

The two prior owner conditions were not cleared by presumption. Independent
FileVault/APFS, path, Time Machine, retention, and transient row-level
source-policy evidence satisfied them through the approved process. The full
no-query preflight passed before ingestion and again after the database
restart. It starts no provider query itself.

See the sanitized
[authorization review](evidence/phase3g/authorization-review-2026-12-21.json),
[pre-ingestion preflight](evidence/phase3g/preflight-2026-12-21.json), and
[post-restart preflight](evidence/phase3g/preflight-post-restart-2026-12-21.json).
The application-service search used the local index and made no Overture
request. The original Phase 3F remote 20-result timeout remains unresolved;
Phase 3G avoids repeating that path during normal Lahore discovery.

## Verification

The full local verifier, current-tree/staged/outgoing secret scans, repository
hygiene checks, push, and commit-specific GitHub Actions result are recorded in
the final handoff. Earlier synthetic regression artifacts are retained under
[evidence/phase3g/regression](evidence/phase3g/regression).
