# Phase 3G — regional discovery recovery

**Status: the authorized internal Lahore pilot is activated and verified for
the pinned Overture release.** A bounded real-provider refresh completed,
1,995 source-eligible records were persisted to the isolated local index, and
application-role discovery recovered after a database restart. The pilot is
not production-ready and has no commercial-validation result.

## Checkpoint and branch

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: codex/phase3g-regional-discovery
- Starting checkpoint for this continuation: f842259b474a93d5882f1525419ea72f22117526
- The final pushed commit, CI run, secret scans, and remote synchronization are
  recorded in the engineering handoff.

## Implementation

- Manual refresh is pinned to Overture release 2026-11-18.0 and schema v2.0.0.
  STAC file selection and row-level source/field policy run before activation.
- The local PostgreSQL index uses staged revisions, checksums, atomic
  activation, a seven-day rollback window, a 30-day pilot expiry, tenant
  suppression, cancellation, and scoped deletion.
- Lahore discovery reads the local index and fails closed if authorization,
  storage, or index readiness fails. It does not fall back to the unreliable
  remote query.
- The normal application role remains outside the ingestion capability. The
  operator role and storage attestor are separately scoped.
- DuckDB is transient for extraction. No raw mixed-source Parquet file or
  persistent DuckDB store was introduced.
- Phase 3F's immutable enrollment/prediction manifest checks and separate
  conditional recall, end-to-end qualification recall, abstention, and
  positive-reference coverage metrics remain in place.

## Authorization and preflight

The two private authorization conditions were independently satisfied and
resolved through the approved process. The sanitized review explains the
conditions, why they remained open, and the evidence used without disclosing
the private record. The full no-query preflight passed after the resolutions
and before the first persistent refresh. A refreshed attestation and a second
no-query preflight also passed after the database restart.

See the [activation report](PHASE_3G_ACTIVATION_REPORT.md), [sanitized
authorization review](evidence/phase3g/authorization-review-2026-12-21.json),
[pre-ingestion preflight](evidence/phase3g/preflight-2026-12-21.json), and
[post-restart preflight](evidence/phase3g/preflight-post-restart-2026-12-21.json).

## Measured results

- Transient source check: 2,012 candidates; 1,995 eligible; 17 rejected by
  source policy; schema validated; no provider row values retained.
- Persistent refresh: 1,995 records activated. One selected file, 57 HTTP GETs,
  13,941,371 transferred bytes, zero server errors, 13.971 seconds, 225,680
  KiB peak RSS, and zero temporary bytes.
- Local discovery: twenty 20-result service queries completed across five
  fresh-process and five warm runs both before and after the database restart.
  The post-restart cold-query median/maximum was 0.0232/0.0268 seconds; the
  warm-query median/maximum was 0.0153/0.0389 seconds.
- Restart recovery: PostgreSQL restart exit code 0; the approved index remained
  ready with 1,995 rows, and 20-result application-role queries completed.
- Storage snapshot after restart: whole database 15,801,367 bytes; regional
  index tables and indexes 6,242,304 bytes; WAL 33,554,432 bytes; staging
  zero bytes.
- Cancellation returned no rows when requested before page reading. The
  staging area was empty after extraction and discovery checks.

Detailed timings, constraints, and sanitized evidence are in
[LAHORE_PILOT_BENCHMARKS.md](LAHORE_PILOT_BENCHMARKS.md) and
[evidence/phase3g](evidence/phase3g).

## Acceptance gates

| Gate | Status | Evidence or limit |
| --- | --- | --- |
| Pinned release and record-level source policy | PASS for the approved release | 1,995 eligible; 17 policy-rejected; unknown/denied sources were not persisted. |
| Local database and storage safeguards | PASS | Scoped roles/RLS, fresh attestation, seven private same-volume paths, FileVault/APFS, Time Machine exclusion, and retention checks. |
| Owner authorization | PASS for internal Lahore pilot scope | Both conditions were resolved with independent evidence through the approved process. |
| Real-provider extraction and persistence | PASS for this bounded pilot | Query completed and 1,995 eligible records activated; raw Parquet was not retained. |
| Local application-service discovery | PASS | Twenty bounded 20-result queries completed before and after restart. No result values were written by the benchmark. |
| Authenticated HTTP and worker-queue discovery | NOT MEASURED | The service-level harness used an ephemeral request scope; it did not create an authenticated user or scan session. |
| Cancellation and cleanup | PARTIAL | Pre-query cancellation returned zero records; staging was empty. Active user-facing worker interruption latency was not measured here. |
| Commercial evaluation | BLOCKED | No approved service frame, independent labels, qualified opportunities, or commercial accuracy result. |
| Historical credential incident | BLOCKED | Prior reachable-history scan found 1,197 redacted findings; owner remediation remains unresolved. |
| Production readiness | NOT CLAIMED | Internal, manual, time-limited local pilot only. |

## Local verification and repository hygiene

The correctly labeled Phase 3G full local verifier exited 0: 140 backend tests,
18 frontend tests across seven files, all 18 integration scenarios, migrations,
lint, build, compile, browser checks, and sanitized evidence packaging passed.
The browser run recorded 187 responses across 47 unique paths and zero console
or page errors. The current-worktree secret audit passed. The reachable-history
scan still reports 1,197 redacted inherited findings; these remain a separate
owner remediation item and are not represented as new findings from this change.
Staged/outgoing scans, push, and commit-specific GitHub Actions results are
recorded in the final handoff.

No merge to main or deployment was performed.
