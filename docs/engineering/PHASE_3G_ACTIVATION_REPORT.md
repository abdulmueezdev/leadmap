# Phase 3G activation report

**Result: blocked before provider access.** This activation attempt performed
only a no-query local preflight. It did not contact Overture or persist real
business records.

## Run identity

- Date: 2026-12-21
- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Branch: codex/phase3g-regional-discovery
- Starting local checkpoint: 1d25b843681c9cb2308e19878d09ed750c78cb73
- Requested source: Overture Places, release 2026-11-18.0, schema v2.0.0
- Preflight: exit code 2, no-query dry run
- Evidence: [sanitized preflight JSON](evidence/phase3g/preflight-2026-12-21.json)

## Gate results

| Gate | Measured result |
| --- | --- |
| Pinned release policy | Verified for configured release/schema; no real record provenance was observed. |
| Owner authorization | Blocked. The preflight evaluated the private record without displaying its fields; the record was not changed. |
| FileVault and volume | FileVault verified; resolved internal APFS data volume verified. |
| Pilot paths | Five of seven expected paths exist and are private. Temporary and WAL paths are missing or unverified. |
| Time Machine | User-reported [Excluded] was independently verified. No destination or local snapshots; retention-copy status verified. |
| Database | Connectivity not configured; identity, role, RLS, and storage attestation not verified. No database service, expected local listener, or configured admin/writer connection was found. |
| Provider activity | No STAC or object request started. |
| Persistence | Zero real records persisted. |

The initial attempt to apply the approved Time Machine exclusion failed because
tmutil required root privileges and non-interactive sudo required a password.
On 2026-12-21, `tmutil isexcluded` returned [Excluded], and an elevated
no-query preflight verified the exclusion, FileVault, the APFS volume, and
retention-copy status. This closes the backup-exclusion subgate.

The same preflight still found only five of seven pilot paths. The temporary
and WAL paths are missing, so overall storage remains unverified. It also
reported owner authorization blocked and database connectivity unconfigured.
The no-query database attestation returned
`admin_database_not_configured`; index status returned
`regional_index_writer_not_configured`. No PostgreSQL binary was found in
PATH or the checked common installation locations, and the checked loopback
ports 48471, 5432, and 63232 had no listener.

## Local validation

The full local verifier exited 0. It reported 139 backend tests, 18 frontend
tests across seven files, and 18/18 integration scenarios passing. Migration
checks, lint, build, compile, browser checks, and the offline synthetic
owner-review flow also passed. Browser evidence records 187 responses, 47
unique paths, and zero console or page errors.

The synthetic regional benchmark used 25 fixture rows. Five new-process and
five warm-process runs each returned 20 synthetic rows, examined 22 candidates,
suppressed two rows, and produced no duplicate identities. It is not a live
business discovery result or an end-to-end API/worker measurement. See
[LAHORE_PILOT_BENCHMARKS.md](LAHORE_PILOT_BENCHMARKS.md) and the sanitized
[regression evidence](evidence/phase3g/regression).

Current-worktree and staged secret scans passed. The reachable-history scan
reported 1,197 redacted findings associated with the inherited credential
incident; that historical security issue remains unresolved. The outgoing
scan, push status, and GitHub CI must be recorded in the handoff after
synchronization.

## Required next steps

The owner/operator must provide an approved local PostgreSQL runtime for the
isolated pilot database, configure the admin and restricted writer connections
through private runtime configuration, and provision the two missing paths
with the database data directory. The private study authorization must permit
the pinned ingestion and evaluation purpose. Rerun the no-query preflight and
proceed only when every gate passes.

After a successful preflight, run one bounded manual refresh and report
aggregate policy counts, completion, persistence, restart recovery,
cancellation, resource cleanup, and storage footprint. Do not infer these
results from the synthetic fixtures.

Commercial evaluation remains separate and blocked: no eligible real cohort,
independent labels, qualified opportunities, or commercial accuracy result was
created. This report does not declare production readiness, merge to main, or
deploy.
