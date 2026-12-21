# Regional data lifecycle — Phase 3G

## Scope and current state

The internal Lahore pilot uses Overture Places release 2026-11-18.0, schema
v2.0.0, and the source records and fields that pass the pinned source policy.
The two conditions in the private owner authorization record were resolved
through the approved process using independently verified storage evidence
and a bounded transient record-level source check.

The successful persistent refresh activated 1,995 eligible records and rejected
17 candidates under source policy. No raw mixed-source Parquet file was kept.
The regional derivative resides in the isolated local PostgreSQL database
under the authorized 30-day pilot clock. Refresh does not restart that clock.
The index was verified after PostgreSQL restart and remains available only
while authorization, storage, and expiry checks pass.

See the [activation report](PHASE_3G_ACTIVATION_REPORT.md), [sanitized
authorization review](evidence/phase3g/authorization-review-2026-12-21.json),
[ingestion evidence](evidence/phase3g/ingestion-2026-12-21.json), and
[restart evidence](evidence/phase3g/live-discovery-2026-12-21.json).

## Storage strategy and tradeoffs

- The regional derivative uses an isolated local PostgreSQL 16.16 pilot
  database on loopback port 48471, a dedicated restricted operator, staged
  revisions, checksums, and atomic activation. The normal application role
  cannot read the storage attestation or join the ingestion capability.
- DuckDB is transient and reads selected Overture Parquet objects during a
  manual refresh. The raw mixed-source files are not retained as the index.
- The observed first refresh selected one file with 747,530,276 declared bytes
  and transferred 13,941,371 bytes in 57 requests. The activated index tables
  and indexes used 6,242,304 bytes at the post-restart measurement. The whole
  pilot database used 15,801,367 bytes and WAL used 33,554,432 bytes at that
  snapshot. These local sizes are measurements, not cost forecasts.
- No hosted database or paid service was introduced. A regional hosted
  extraction would add storage, refresh transfer, network exposure, operational
  controls, and cost and would need a separate reviewed design.
- Per-record source provenance, applicable licenses, and attribution are
  retained with permitted records. Unknown sources, missing provenance,
  mismatched licenses, and sources outside the conservative allowlist are
  rejected. See the [Places guide](https://docs.overturemaps.org/guides/places/)
  and [attribution requirements](https://docs.overturemaps.org/attribution/).

## Verified gates

Before the persistent refresh, the complete no-query preflight verified the
pinned release and source policy, resolved owner authorization, database
identity, restricted roles, RLS, fresh storage attestation, FileVault, the
internal APFS data volume, all seven private same-volume paths, Time Machine
exclusion, no configured destination, zero local snapshots, and retention-copy
status. It returned real-ingestion-ready without starting a query. After the
database restart, the attestation was refreshed and the complete no-query
preflight passed again. The current index status was ready with the expected
release, schema, and 1,995-record manifest-consistent count.

The sanitized condition review describes both conditions and their evidence.
It does not include the private authorization record or credentials.

## Operator sequence and guardrails

The authorized initial refresh is complete. Further refreshes remain manual,
pinned to an approved release, and must verify schema compatibility, per-row
source rights, aggregate rejection counts, checksums, and the remaining pilot
retention window before activation. Do not treat the 30-day clock as renewable
by refresh.

Discovery rechecks authorization, storage, pilot expiry, record checksums,
source policy, and tenant suppressions. It reads only the local regional index;
it does not silently fall back to a remote query. The observed service-level
searches used an ephemeral request scope and did not establish authenticated
HTTP/worker behavior for a real account.

## Retention, rollback, and deletion

- The first authorized activation started the fixed 30-day expiry.
- Keep at most one previous valid revision for up to seven days, and delete it
  earlier if the pilot expires. The first activation had no prior revision to
  retain.
- If authorization is revoked or the pilot expires, block discovery and
  refresh, delete pilot-tagged active, staged, temporary, and rollback copies,
  and verify deletion while preserving unrelated tenant data and suppression
  entries.
- Database backups, WAL, filesystem snapshots, temporary work, and any
  explicitly approved backup copy must obey the same deletion clock. No backup
  destination or local snapshots were present at the recorded verification.
- Failed refreshes must leave the prior active revision intact. Cancellation
  must terminate the worker and its child process and remove partial staged
  data. The observed pre-query cancellation returned no rows, and staging was
  empty after the completed checks; active user-facing worker interruption
  latency remains unmeasured.
- Expiry and authorization checks fail closed. Scheduled production deletion
  and deletion evidence remain operational follow-up.

This is an internal, manual, time-limited technical pilot. It does not establish
production readiness, representativeness, or commercial accuracy.
