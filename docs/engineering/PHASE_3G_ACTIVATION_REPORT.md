# Phase 3G activation report

**Result: blocked before provider access.** This activation attempt performed
only a no-query local preflight. It did not contact Overture or persist real
business records.

## Run identity

- Date: 2026-12-19
- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Branch: codex/phase3g-regional-discovery
- Starting local checkpoint: 1d25b843681c9cb2308e19878d09ed750c78cb73
- Requested source: Overture Places, release 2026-11-18.0, schema v2.0.0
- Preflight: exit code 2, mode dry_run_no_provider_query
- Evidence: [sanitized preflight JSON](evidence/phase3g/preflight-2026-12-19.json)

## Gate results

| Gate | Measured result |
| --- | --- |
| Pinned release policy | Verified for configured release/schema; no real record provenance was observed. |
| Owner authorization | Blocked. Private authorization contents were not read or changed. |
| FileVault and volume | FileVault verified; resolved data volume verified. |
| Pilot paths | Five of seven expected paths exist and are private. Temporary and WAL paths are missing or unverified. |
| Time Machine | No destination; zero local snapshots; pilot root is included, not excluded; retention-copy status blocked. |
| Database | Connectivity not configured; identity, role, RLS, and storage attestation not verified. |
| Provider activity | No STAC or object request started. |
| Persistence | Zero real records persisted. |

The user explicitly approved a persistent Time Machine exclusion. The direct
attempt returned exit code 80: tmutil requires root privileges. A
non-interactive sudo retry returned exit code 1 because a password is
required. This execution environment has no administrator credentials, so the
exclusion remains unapplied. The exact administrator action and verification command are in
[REGIONAL_DATA_LIFECYCLE.md](REGIONAL_DATA_LIFECYCLE.md).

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

An administrator must apply the previously approved Time Machine exclusion and
verify it. The owner/operator must then provide the two missing restricted
storage paths, provision and verify the local database identity, role, RLS, and
storage attestation, and confirm that the private study authorization permits
the pinned ingestion. Rerun the no-query preflight and proceed only when every
gate passes.

After a successful preflight, run one bounded manual refresh and report
aggregate policy counts, completion, persistence, restart recovery,
cancellation, resource cleanup, and storage footprint. Do not infer these
results from the synthetic fixtures.

Commercial evaluation remains separate and blocked: no eligible real cohort,
independent labels, qualified opportunities, or commercial accuracy result was
created. This report does not declare production readiness, merge to main, or
deploy.
