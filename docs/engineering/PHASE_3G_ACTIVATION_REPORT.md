# Phase 3G activation and recovery report

**Result: the authorized Lahore technical pilot completed a bounded live Overture
refresh, persisted permitted records to the local regional index, and recovered
the same index after a PostgreSQL restart.** This verifies the local extraction
and discovery service for the pinned release. It does not declare production
readiness or commercial validation.

## Run identity

- Date: 2026-12-21
- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: codex/phase3g-regional-discovery
- Starting checkpoint: f842259b474a93d5882f1525419ea72f22117526
- Source: Overture Places, release 2026-11-18.0, schema v2.0.0
- Sanitized evidence: [authorization review](evidence/phase3g/authorization-review-2026-12-21.json), [pre-ingestion no-query preflight](evidence/phase3g/preflight-2026-12-21.json), [post-restart preflight](evidence/phase3g/preflight-post-restart-2026-12-21.json), [source eligibility](evidence/phase3g/source-eligibility-check-2026-12-21.json), [ingestion](evidence/phase3g/ingestion-2026-12-21.json), and [live discovery and recovery](evidence/phase3g/live-discovery-2026-12-21.json).

## Review of the two authorization conditions

The private authorization record was inspected locally. Its contents and sensitive
values are not included here. The two conditions were resolved through the
approved authorization process with the following independent evidence:

| Sanitized condition | Why it was open | Evidence that satisfied it |
| --- | --- | --- |
| Host disk-encryption state had not been verified. | The earlier approval record still carried this condition after the storage checks became available. | FileVault and the internal APFS data volume were verified. All seven pilot paths were private, symlink-free, and on that volume. Time Machine exclusion, no configured destination, no local snapshots, and the retention-copy check were verified. The private record now references this evidence. |
| Per-record source eligibility for Lahore data had not been observed. | A pinned policy bundle alone did not prove the actual records' source and license provenance. | A bounded transient query against the approved release completed schema validation and source-policy evaluation. It classified 2,012 candidates: 1,995 eligible and 17 policy-rejected. Only aggregate source/license counts and sanitized metrics were retained from this check. No row values or Parquet files were retained. The private record now references this evidence. |

After both conditions were resolved, the OS-backed storage attestation was
refreshed and the complete no-query preflight passed before ingestion.
The preflight reported every authorization, source-policy, database identity,
scoped-role, RLS, storage, retention, and feature gate ready; it started no
provider request and persisted no records.

## Live extraction and persistence

The transient source check completed in 14.043 seconds. It selected one file
with 747,530,276 declared bytes, made 57 HTTP GET requests, transferred
13,941,371 bytes, reported zero server errors, used 224,256 KiB peak process
memory, and ended with zero temporary bytes. Schema v2.0.0 was validated.
Source attribution counts were 1 AllThePlaces, 1,958 Meta, 36 Microsoft, and
1,995 Overture associations; these counts can overlap by record. License
counts were 1 CC0-1.0 and 1,995 CDLA-Permissive-2.0. The 17 policy-rejected
candidates were not persisted.

After preflight, the approved persistent refresh completed and atomically
activated 1,995 eligible real records for Lahore. It completed in 13.971
seconds with the same one-file selection, 57 GET requests, 13,941,371
transferred bytes, zero server errors, 225,680 KiB peak process memory, and
zero temporary bytes. The application stores the permitted normalized index
and per-record provenance in the isolated local PostgreSQL database; it does
not retain the raw mixed-source Parquet file. Sanitized status checks validated
the active revision manifest and confirmed the table row count matched the
revision count.

## Discovery, cancellation, and restart recovery

The application-role discovery service was exercised with the pinned index and
a strict 20-result limit. Every query completed and returned 20 eligible rows.
The harness emitted only aggregate metrics and discarded all result values.
It used an ephemeral, unpersisted request scope; it did not create users, scan
sessions, or per-user place rows.

| Measurement | Before restart | After restart |
| --- | ---: | ---: |
| New-process searches | 5 of 5 returned 20 | 5 of 5 returned 20 |
| Cold query median / maximum | 0.0236 / 0.0251 s | 0.0232 / 0.0268 s |
| Cold process wall median / maximum | 0.1159 / 0.1194 s | 0.1197 / 0.1219 s |
| Warm searches | 5 of 5 returned 20 | 5 of 5 returned 20 |
| Warm query median / maximum | 0.0130 / 0.0239 s | 0.0153 / 0.0389 s |
| Warm call wall median / maximum | 0.0184 / 0.1261 s | 0.0215 / 0.1357 s |

The database restart returned exit code 0. Afterward, a refreshed storage
attestation and complete no-query preflight passed, and the index status
reported ready with 1,995 records at the approved release and schema. The
post-restart searches confirmed that the persisted index was readable through
the application role. Operating-system and database caches were not cleared.

An application-service cancellation check returned zero rows when cancellation
was signaled before reading a page. The staging directory contained zero files
and zero bytes afterward. This was a pre-query cancellation check; it does not
claim to measure interruption latency during an active user-facing HTTP or
worker scan. The source extraction and refresh completed without leftover
staging data.

## Storage, retention, and lifecycle

At the post-restart measurement, the pilot database used 15,801,367 bytes; the
regional index tables and their indexes used 6,242,304 bytes; the entries table
and its indexes used 6,152,192 bytes; WAL used 33,554,432 bytes; and staging
used zero bytes. These are local snapshots, not forecast capacity. The 30-day
pilot expiry began at the first authorized activation; refresh does not extend
it. The database remains loopback-only under the encrypted, Time Machine-
excluded local pilot root. No backup destination or local snapshots were
present at verification time.

## Local verification

The correctly labeled Phase 3G full local verifier exited 0 with 140 backend
tests, 18 frontend tests across seven files, 18 integration scenarios, and
passing migrations, lint, build, compile, browser checks, and evidence packaging.
The browser run recorded 187 responses across 47 paths and zero console or page
errors. The current-worktree secret audit passed. The reachable-history scan
reported 1,197 redacted inherited findings; the owner remediation remains open.

## Limits and remaining blockers

- This is an application-service benchmark, not a full authenticated HTTP,
  browser, or worker-queue scan. It used an ephemeral request scope with no
  user-specific suppression entries; tenant-specific suppression behavior
  remains covered by the existing synthetic regression suite.
- The source query and persistent refresh were bounded to one approved release
  and the authorized Lahore scope. They do not establish completeness or
  commercial usefulness of the area.
- The original remote 20-result query timeout remains a failure. Phase 3G
  provides a local filtered index for the pilot; it does not claim the remote
  adapter timeout was repaired.
- No independent labels, representative service frame, qualified commercial
  opportunities, recall, or conversion result exists.
- The 30-day deletion clock is active. Expiry and revocation checks fail closed;
  scheduled production deletion, backup recovery, and deletion evidence remain
  operational follow-up.
- The historical credential incident and administrator branch-protection
  review remain separate repository-security follow-ups.

This report does not merge to main, deploy, or declare production readiness.
