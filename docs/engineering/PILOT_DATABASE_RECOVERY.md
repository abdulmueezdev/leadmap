# Phase 4B — Pilot Database Recovery

**Result: Passed.** The existing local Lahore pilot was available and was reused without reinitializing, restarting, refreshing, or downloading provider data.

## Recovery checks

- The existing PostgreSQL 16.16 cluster, bundled runtime, private runtime configuration, and protected pilot directories were present.
- Ownership and restrictive directory/file modes were verified. The private runtime configuration was loaded only into the local command process and its values were not printed, copied to reports, or committed.
- The original database process was already running against the expected pilot cluster and loopback listener. No server start or restart was necessary. No `initdb`, credential reset, PID-file removal, or new cluster was used.
- PostgreSQL reported the expected isolated pilot database and loopback-only listener. The schema was current through migration `d9734f2b0a65`; Alembic reported no pending migration operation.
- The restricted application/writer roles, row-level security, and regional ingestion capability boundary were verified. The ordinary application identity does not receive the regional ingestion capability.
- FileVault, APFS, all scoped pilot storage paths, Time Machine exclusion, and retention-copy status passed the storage attestation. No backup destination or local snapshot was configured at the time checked; the pilot directory was excluded from Time Machine.

The first check from the restricted shell could not inspect the protected host storage or private database process. The authorized local administrative run completed the attestation successfully. This was a permission boundary in the execution context, not a failed pilot condition.

## Fresh no-query authorization preflight

After the full verifier completed, the storage attestation was refreshed again and the complete dry-run preflight was repeated at approximately 2026-12-22 00:44 UTC for Overture release `2026-11-18.0`:

- Owner authorization: verified.
- Source policy: verified.
- Storage and retention-copy conditions: verified.
- Database connectivity and isolated identity: verified.
- Scoped operator/ingestor roles and forced row-level security: verified.
- Storage attestation: verified and fresh.
- Real-ingestion-ready status: true.
- Provider query started: no.
- Records persisted by preflight: zero.

The final check reconfirmed FileVault, APFS, same-volume private paths,
Time Machine exclusion, retention-copy status, source-policy authorization,
loopback database identity, scoped writer roles, and forced row-level
security. No ingestion or provider refresh was run.

This command was a no-query readiness check. It did not execute a provider request. The 15-minute attestation lifetime is intentional; the owner-approved preflight must be refreshed before any later ingestion if its attestation has expired.

## Existing index status

The active index was checked after the real UI trials and remained:

- Location: Lahore, Pakistan.
- Provider release: `2026-11-18.0`.
- Schema: `v2.0.0`.
- Record count: 1,995.
- Status: ready and authorized.
- Original expiry: `2027-01-20T14:18:32.700772`.
- Previous rollback revision: unavailable at the time checked.
- Last post-verification status check: ready, 1,995 records, authorization valid.

The index count and expiry were not changed. No provider ingestion, Overture request, or refresh was performed. Temporary application test data was removed; zero synthetic test owners remained, and the 1,995 protected index rows were preserved. The sanitized gate record is [pilot readiness evidence](evidence/phase4b/pilot-readiness.json).
