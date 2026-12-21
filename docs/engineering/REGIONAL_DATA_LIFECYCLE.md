# Regional data lifecycle — Phase 3G

## Scope and current state

The Lahore pilot is internal and manual. It is scoped to the approved area,
pinned release and schema, permitted source records and fields, and the
authorized evaluation purpose. The intended retention window is 30 days from
the first authorized ingestion. Refreshes do not restart that clock. Keep at
most one previous valid revision for seven days, never beyond pilot expiry.

No real records have been ingested. The current preflight is
[preflight-2026-12-21.json](evidence/phase3g/preflight-2026-12-21.json):
authorization is blocked, database connectivity is not configured, and the
temporary and WAL paths are missing. FileVault, the data volume, and the
Time Machine exclusion are verified. The preflight made no provider request
and persisted zero real rows.

## Implemented storage strategy and tradeoffs

- The regional derivative is designed for an isolated local PostgreSQL pilot
  database with a dedicated restricted operator role, staged revisions,
  checksums, and atomic activation. No PostgreSQL runtime or database is
  currently configured for this pilot. The normal application role is not a
  member of the ingestion role and cannot read the storage-attestation table.
- DuckDB is transient and reads only selected Overture Parquet objects during a
  manual refresh. The raw mixed-source files are not retained as the regional
  index.
- This approach avoids adding a separate hosted regional database or paid
  service. It still consumes local database space for active, staging, and
  rollback revisions; temporary work files; WAL; and any manual backup. Peak
  space and live extract size are unmeasured.
- Refreshes are pinned to a release and schema. The operator must review schema
  compatibility, allowed source provenance, aggregate acceptance/rejection
  counts, and checksums before activating a new revision.
- There is no dollar cost estimate: the active database, extraction volume,
  and backup footprint have not been measured. A future hosted or regional
  extraction option would add storage, refresh transfer, and operational cost
  and requires a separate reviewed design.
- Preserve per-record provenance and applicable source and Overture
  attribution wherever records are used or displayed. Overture Places includes
  source-specific licenses; unknown sources, missing provenance, mismatched
  licenses, and sources outside the conservative allowlist are rejected.
  See the [Places guide](https://docs.overturemaps.org/guides/places/) and
  [attribution requirements](https://docs.overturemaps.org/attribution/).

## Required preflight

Do not fetch, stage, or store real rows until all gates pass:

1. The private owner authorization permits this specific ingestion and
   evaluation now.
2. The pinned release/schema and per-record source and field provenance match
   the allowlist. Policy-bundle verification alone does not establish rights
   for an unobserved row.
3. FileVault is on and the PostgreSQL data directory, staging, temporary files,
   WAL, backups, and snapshots reside on the approved encrypted local volume.
4. The pilot root is excluded from Time Machine, or another approved deletion
   plan is verified. Current status is excluded, with no destination and zero
   local snapshots; retention-copy status is verified.
5. The expected private temporary and WAL directories exist with restricted
   permissions. The current preflight found these two paths missing or
   unverified; only five of seven expected paths passed.
6. A local administrator has applied the regional storage migration and run
   scripts/provision_regional_index_role.sql against the intended non-production
   local database. The storage attestor must return a fresh verified result.
7. The writer connection comes from private runtime configuration and points to
   the intended loopback-only database. Do not place the value in source,
   command arguments, shell history, or evidence.
8. The sanitized status check confirms the expected local release, scope,
   role, storage, and authorization.

The owner authorization is currently blocked and the database is unconfigured.
The private authorization contents were not changed.

## Backup exclusion verification

The prior root-only change is now verified: tmutil isexcluded returned
[Excluded] for the pilot root, and the elevated no-query preflight confirmed
the exclusion, encrypted data volume, and retention-copy status. This does not
resolve the missing temporary/WAL directories, unconfigured database, or
blocked owner authorization. Overall storage remains unverified.

## Operator sequence after gates pass

Load the writer connection only from a private environment manager. First run
the no-query refresh check and sanitized status command. Confirm the expected
release, owner authorization, local volume, paths, database identity, role,
RLS, and storage attestation. Only then may the owner/operator run one bounded
manual refresh for release 2026-11-18.0.

Reject unapproved rows before persistent storage. Record only sanitized
aggregate counts and checksums. Verify the staged schema and row count before
atomic activation. Measure query completion, persistence, restart recovery,
cancellation, memory, temporary files, WAL, and storage footprint. Stop on
expiry, rights mismatch, schema drift, storage-attestation failure, or
authorization revocation.

## Retention, rollback, and deletion

- First authorized ingestion starts the fixed 30-day expiry.
- Refresh does not extend expiry. Keep one previous valid revision for up to
  seven days, and delete it earlier if the pilot expires.
- If authorization is revoked, or the pilot expires, block discovery and
  refresh, delete pilot-tagged active, staged, temporary, and rollback copies,
  and verify the deletion while preserving unrelated tenant data and
  suppression entries.
- Database backups, WAL, filesystem snapshots, temporary work, and any
  explicitly approved backup copy must obey the same deletion clock. Document
  and verify the resulting deletion evidence.
- Failed refreshes must leave the prior active revision intact. Cancellation
  must terminate the worker and its child process and remove partial staged
  data.

Synthetic tests cover these lifecycle rules. No real rows exist yet, so no
real-data retention, restart, rollback, or deletion has been demonstrated.
