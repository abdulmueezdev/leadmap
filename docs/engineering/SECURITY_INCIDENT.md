# LeadMap Credential Exposure Incident

**Status:** OPEN — owner verification and rotation remain outstanding.
**Date:** 2026-12-16
**Scope:** Reachable Git history and current repair checkout.

## Summary

The CTO directive identifies a Supabase service-role credential and a test-account password in the starting commit. The redacted scanner also found credential-shaped candidates in reachable historical blobs, including a compact JWT-shaped value, database-URL credential patterns, Google API-key-shaped patterns, credential assignments and personal-email candidates. There are 30 unique redacted findings. The scanner does not establish whether every candidate is live, real or privileged; the owner must verify them privately.

The current worktree scan passes after removing literals and redacting old outputs. No candidate value was printed to the terminal, written into these reports, used for testing, or included in the sanitized evidence bundle. No production credentials were rotated, no remote account was changed, and Git history was not rewritten. The incident therefore remains open.

## Evidence and scan limits

The repository scanner checks current files, including tracked and untracked project files, environment templates, scripts, fixtures, generated reports, build output and logs within the checkout. It separately scans reachable Git blobs. Its pattern coverage includes common token formats, credential assignments, database URL credentials and non-example email addresses.

Reproduce the worktree scan with:

    python3 scripts/secret_audit.py --worktree

Reproduce the reachable-history scan with:

    python3 scripts/secret_audit.py --history

The history command exits nonzero while historical candidate findings remain. Phase 1C rechecked the reachable-history scan and found the same redacted candidate count; its output contains only origin path, line number and category, never values. None of the 30 candidates can be confirmed live or classified as false positive from pattern output alone, so all 30 remain unresolved for owner-side private review. The current worktree scan passes. The scanner excludes Git internals from the worktree walk, toolchains, Python virtual environments, dependency/cache directories and files larger than 32 MiB; binary files containing NUL bytes are skipped. It is a pattern scanner, not proof that every secret has been found. Review external secret stores and provider audit logs separately.

## Containment achieved in this checkout

- Removed literal credentials and password values from the current code and generated text artifacts.
- Application configuration takes keys from environment variables. The browser uses only public Supabase configuration. No service-role key is embedded in frontend code.
- The privileged user-provisioning helper reads a server-side service-role value from its environment; it is not imported by the application or browser bundle.
- Environment files and Python/Node/build artifacts are ignored; templates contain placeholders only.
- Added a reproducible redacted worktree/history scanner.
- Ran the scanner after the sanitized evidence screenshots and reports were written.

## Phase 2 and Phase 2B recheck

The Phase 2 local verification re-ran the reachable-history scan and current-worktree scan after implementation and evidence packaging. The reachable-history scan reported 30 redacted candidates. Phase 2B repeated both scans after implementation and sanitized evidence packaging: the current worktree passed, while the history scan again exited nonzero with the same 30 redacted candidates. Phase 2B did not use any candidate value, rotate/revoke credentials, alter production accounts or rewrite Git history. External website browser analysis remained disabled because isolation was not established. See the [Phase 2B secret-audit summary](evidence/phase2b/secret-audit-summary.txt), [Phase 2B report](PHASE_2B_REPORT.md) and [evidence manifest](evidence/phase2b/manifest.json). Re-run the scanner after all final documentation/evidence changes before commit; the owner verification/rotation gate remains open.

## Human-controlled remediation checklist

1. Privately inspect the affected Supabase project and determine whether a candidate is a legacy service_role key, a newer secret key, an anon key or a JWT signing secret. Do not paste keys into chat, tickets, logs or a terminal transcript.
2. Fix the leak source and verify every server/client deployment uses the replacement before retiring active keys. Use Supabase's current [leaked API key rotation guide](https://supabase.com/docs/guides/security/rotate-leaked-api-keys). If the exposed credential is a legacy service_role key, Supabase's current process also requires replacing the browser legacy anon key and revoking the legacy JWT secret as part of retirement. Prefer publishable/secret API keys and asymmetric signing keys where supported.
3. Privately determine whether any Google key-shaped historical candidate is valid. If so, rotate it in the owning Google Cloud project, restrict it to required APIs and origins/IPs, and review usage and billing records.
4. Reset the affected test-account password through its identity provider. Review sign-in history and invalidate sessions if the provider supports it.
5. Verify whether any of the 30 redacted database, Redis, JWT, encryption-key, API-key, credential-assignment or personal-email candidates were real. Rotate confirmed credentials and inspect access logs for unexpected use.
6. Record the rotation date, owner, affected environment, replacement deployment and audit-log review result in the organization's incident process. Keep replacement values only in the authorized secret manager.
7. Keep the history scan visible as a human gate. History rewriting was not performed and is not a substitute for revoking exposed credentials.

Supabase references: [API keys](https://supabase.com/docs/guides/getting-started/api-keys), [JWT signing keys](https://supabase.com/docs/guides/auth/signing-keys), and [RLS and secret-key privileges](https://supabase.com/docs/guides/database/postgres/row-level-security).

## Closure criteria

Close this incident only when the owner has:

- Verified which historical candidates were actual credentials and their privilege.
- Rotated/revoked each real exposed secret and affected password.
- Replaced dependent application configuration and verified successful sign-in/API operation.
- Reviewed provider/database access logs and recorded findings.
- Re-run the worktree scanner after any replacement and confirmed no new literal value entered the repository.

No credential value is required in this repository report or in the review bundle.

## Phase 2C classification

The [redacted classification inventory](evidence/phase2c/security-inventory.json) records the historical path, line, category, owner confirmation and disposition for each scanner finding. The directive identifies a privileged credential and a test-account password exposure. The password is tracked separately from scanner candidates. Address patterns are likely false positives as credentials and can still identify accounts. Other credential-shaped values need private issuer validation. Rotation, account reset, access review and retirement are unconfirmed. Production remains blocked.

## Phase 3

The historical credential incident remains an owner-controlled production gate. Qualification profiles, calculation history, assessments and batches receive forced PostgreSQL row-level security. The isolated runners use disposable accounts and restricted database roles. Restricted Google storage policy and public website transport safeguards continue to apply.

## Phase 3B recheck

On 2026-12-17, the full deterministic runner scanned reachable history and reported 1,197 redacted path/line/category findings (exit 1); it printed no candidate values. This is a broader current scanner count than the previously documented 30-candidate inventory and has not been reconciled item-by-item with the owner classification. The Phase 3B current-worktree scans passed before and after sanitized evidence packaging. The failed historical scan is a legacy-history gate, not evidence that the Phase 3B outgoing delta contains a new secret; the outgoing delta is separately reviewed before publication. No credential was tested, rotated, revoked or rewritten. The owner must privately reconcile the full redacted inventory and complete credential remediation; production remains blocked.

## Phase 3C reconciliation

The Phase 3C reproducible report reconciles the old 30 inventory rows with 1,197 distinct reachable-history path/line/category matches and 1,314 raw regex occurrences. It counted 329 distinct candidate value/category pairs in memory using a per-run ephemeral HMAC; no values, hashes or paths were added to the sanitized output. All 30 old inventory locations overlap the current scan. Most additional matches are personal-email candidates; scanner matches are not confirmed secrets. See [the Phase 3C reconciliation](HISTORICAL_SECRET_RECONCILIATION.md) and machine-readable [summary](evidence/phase3c/historical-secret-reconciliation.json). The test-account incident, credential validity, owner rotation/reset, access-log review and live Supabase verification remain unresolved.
