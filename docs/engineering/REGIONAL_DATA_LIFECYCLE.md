# Regional data lifecycle — Phase 3G

## Scope and current state

The Lahore pilot is internal and manual. It is scoped to the pinned release and
schema, permitted source records and fields, and the authorized evaluation
purpose. The retention window is 30 days from the first authorized ingestion.
Refreshes do not restart that clock. Keep at most one previous valid revision
for seven days, never beyond pilot expiry.

No real records have been ingested. The current sanitized
[preflight](evidence/phase3g/preflight-2026-12-21.json) verifies the local
PostgreSQL database, current migration head, restricted role, RLS, storage
attestation, all seven private pilot paths, FileVault, APFS, the Time Machine
exclusion, and retention-copy status. The regional index is missing and has
zero records. The private authorization record still has two unresolved
data-handling blockers, so the no-query preflight reports
`authorization_conditions_unresolved`, `real_ingestion_ready=false`, and
`query_started=false`. The compatible local `httpfs` extension directory is
configured; a no-network smoke check loaded it with autoinstall disabled.

## Implemented storage strategy and tradeoffs

- The regional derivative uses an isolated local PostgreSQL 16.16 pilot
  database, a dedicated restricted operator, staged revisions, checksums, and
  atomic activation. The bundled runtime listens only on loopback port 48471.
  The normal application role cannot read the storage attestation or join the
  ingestion capability.
- DuckDB is transient and reads only selected Overture Parquet objects during
  a manual refresh. The raw mixed-source files are not retained as the
  regional index.
- This approach avoids adding a hosted regional database or paid service. It
  uses local disk for active, staging, rollback, temporary work, and WAL. Live
  extract size and the peak footprint have not been measured.
- Refreshes are pinned to a release and schema. The operator must review
  compatibility, allowed source provenance, aggregate acceptance/rejection
  counts, and checksums before activating a revision.
- There is no dollar cost estimate: the active index, extract size, and
  retained footprint have not been measured. A hosted or regional extraction
  option would add storage, refresh transfer, and operational cost and needs a
  separate reviewed design.
- Preserve per-record provenance and applicable source and Overture
  attribution wherever records are used or displayed. Overture Places includes
  source-specific licenses; unknown sources, missing provenance, mismatched
  licenses, and sources outside the conservative allowlist are rejected. See
  the [Places guide](https://docs.overturemaps.org/guides/places/) and
  [attribution requirements](https://docs.overturemaps.org/attribution/).

## Current preflight

The current no-query preflight verifies:

1. The pinned release/schema and source-policy bundle.
2. The owner authorization flag reflecting the user's current request, while
   retaining two existing data-handling blockers in the private record.
3. FileVault and the internal APFS data volume.
4. The database, WAL, temporary, socket, stage, logs, and credentials paths as
   private, symlink-free, and on the same encrypted volume.
5. The Time Machine exclusion, no configured destination, zero local
   snapshots, and retention-copy status.
6. PostgreSQL identity, restricted operator/ingestor roles, RLS, and a fresh
   storage attestation.
7. Zero real index rows and no provider request.

The private authorization blockers are not cleared based on a general
directive. They require the owner to resolve the stated data-handling
conditions. The worker's local extension dependency is configured and its
load was verified without triggering a download or provider request.

The database setup sequence, exact `initdb` flags, private connection-file
location, and safe status commands are documented in
[PHASE_3G_LOCAL_POSTGRES_SETUP.md](PHASE_3G_LOCAL_POSTGRES_SETUP.md). No
credentials or database files are committed.

## Operator sequence after gates pass

Do not fetch, stage, or store real rows until both the unresolved owner
conditions are resolved and the no-query preflight reports every gate ready.
Then run one bounded manual
refresh for release `2026-11-18.0`. Reject unapproved rows before persistent
storage. Record only sanitized aggregate counts and checksums. Verify the
staged schema and row count before atomic activation. Measure query completion,
persistence, restart recovery, cancellation, memory, temporary files, WAL, and
storage footprint. Stop on expiry, rights mismatch, schema drift,
storage-attestation failure, or authorization revocation.

## Retention, rollback, and deletion

- First authorized ingestion starts the fixed 30-day expiry.
- Refresh does not extend expiry. Keep one previous valid revision for up to
  seven days, and delete it earlier if the pilot expires.
- If authorization is revoked, or the pilot expires, block discovery and
  refresh, delete pilot-tagged active, staged, temporary, and rollback copies,
  and verify deletion while preserving unrelated tenant data and suppression
  entries.
- Database backups, WAL, filesystem snapshots, temporary work, and any
  explicitly approved backup copy must obey the same deletion clock. Document
  and verify the resulting deletion evidence.
- Failed refreshes must leave the prior active revision intact. Cancellation
  must terminate the worker and its child process and remove partial staged
  data.

Synthetic tests cover these lifecycle rules. No real rows exist yet, so no
real-data retention, restart, rollback, cancellation, or deletion has been
demonstrated.
