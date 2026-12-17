# Regional data lifecycle — Phase 3G

## Scope and clock

The Lahore Overture pilot is internal and manual. Its authorization is limited
to Lahore, the pinned release/schema allowlist, permitted sources and fields,
and the approved evaluation purpose. The 30-day retention clock starts with the
first authorized ingestion. A later refresh never resets or extends it. Keep at
most one previous valid index revision for seven days, and never beyond the
pilot's expiry.

No real ingestion occurred during Phase 3G. The sanitized preflight reported
`authorization_blocked`, `storage_status=verified`, `query_started=false`, and
zero real records persisted. The private authorization contents remain private.

## Required preflight

Before the first refresh, the owner/operator must verify all of the following:

1. The private authorization record permits ingestion now and has the required
   narrow file/directory permissions.
2. The selected release/schema and each returned row's source provenance pass
   the allowlist. Unknown sources, missing source lists, mismatched licenses,
   and Foursquare remain denied.
3. FileVault is on; the PostgreSQL data directory, temporary/staging directory,
   database backups, snapshots, and any container volumes are on the approved
   encrypted local storage and have restricted access.
4. The local admin has applied migrations and run
   `scripts/provision_regional_index_role.sql` against the local application
   database. This provisions the `NOLOGIN` ingestor and boolean storage
   attestor. The attestor alone receives `pg_read_all_settings`; the app and
   ingestor get no direct settings access. A separate restricted operator login
   may be granted membership to the ingestor role; do not grant it to the normal
   app login.
5. `LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL` comes from a private runtime
   configuration and points to the intended loopback-only, non-production
   database. Do not put the value in a command argument, source file, shell
   history, or evidence.
6. `scripts/refresh_regional_index.py status` reports the expected local,
   scoped, authorized index state before discovery is enabled.

The authorization record currently reports blocked, so the commands below must
not be used to fetch or store real records until the owner resolves that state
and confirms the actual database and backup volumes.

## Operator commands

Load the writer connection only from a private environment manager, then run
commands from the repository root. Command output is aggregate/status-only.

```sh
# No --execute: checks owner authorization and FileVault; performs no query.
python scripts/refresh_regional_index.py refresh --release 2026-11-18.0

# Inspect sanitized readiness and freshness through the restricted local writer.
python scripts/refresh_regional_index.py status

# After all gates are satisfied, perform one manual pinned refresh.
python scripts/refresh_regional_index.py refresh --release 2026-11-18.0 --execute

# Return to the last valid revision (only inside its seven-day window).
python scripts/refresh_regional_index.py rollback

# Remove expired rollback revisions and abandoned staging revisions, or delete
# the entire pilot when the 30-day pilot deadline has passed.
python scripts/refresh_regional_index.py prune

# Immediately shut down and verify deletion of all pilot-tagged copies.
python scripts/refresh_regional_index.py shutdown
```

The current no-query dry run returned `authorization_blocked`,
`storage_status=verified`, `query_started=false`, `records_persisted=0`, exit
code 2. The sanitized result is in
[`evidence/phase3g/preflight.json`](evidence/phase3g/preflight.json).

## Refresh state changes

| Event | Result |
| --- | --- |
| Before any authorized ingestion | No index; normal real Overture discovery is unavailable. |
| Manual refresh starts | Create a `building` revision and a private temporary workspace; previous active revision remains readable. |
| Validation succeeds | Write normalized eligible rows and checksums; validate schema, source policy, counts, uniqueness and manifest. |
| Activation succeeds | Atomically point the control row to the new revision; the old revision becomes rollback-eligible for up to seven days. The original pilot expiry is unchanged. |
| Refresh fails or is cancelled | Delete the incomplete `building` revision and temporary workspace; leave the previous active pointer intact. |
| Rollback requested before its deadline | Validate prior manifest and every record digest, then atomically restore that revision. |
| Rollback deadline passes | `prune` deletes expired rollback/stale staging revisions and removes the old pointer. |
| Pilot deadline passes or authorization is revoked | Discovery/refresh is blocked. `prune` or `shutdown` deletes pilot-tagged copies and the shared index. |

The database shutdown operation deletes the pilot's search sessions, export
jobs, audit rows, qualification profiles, tenant-owned place copies, shared
regional entries, revisions, and active pointers. It preserves tenant
suppression entries and records belonging to another pilot/tenant. The
synthetic integration verified `deletion_verified=true`, preservation of
suppression rows, and no deletion of an unrelated tenant fixture.

## Storage and temporary copies

- Persistent regional records reside only in the existing PostgreSQL database;
  there is no persistent DuckDB file or raw Parquet cache.
- Extraction reads approved fields from STAC-selected remote objects into
  memory. DuckDB memory is capped at 512 MiB, disk spill is disabled, the
  object cache is disabled, and the worker sets its core-dump limit to zero.
- The per-refresh staging directory is private and removed on success, error, or
  cancellation. The worker's temp directory is checked for zero spill bytes.
- The default CLI workspace is under the user's Library/Application Support
  directory; the operator must verify the resolved path is on the encrypted
  internal volume before use.
- The application cannot delete external database backups, OS snapshots, or
  copies taken outside its control. The owner must include those in the same
  30-day deletion plan before authorization.

## Verification evidence and limits

Synthetic integration covered an interrupted refresh, concurrent local search
while a revision was staged, no automatic 30-day extension on refresh,
rollback inside seven days, rollback rejection after expiry, pilot expiry
cleanup, suppression preservation, and unrelated-tenant retention. No real
record has been created, so actual database growth, active-plus-rollback size,
backup cleanup, and real retention/deletion evidence remain unavailable.
