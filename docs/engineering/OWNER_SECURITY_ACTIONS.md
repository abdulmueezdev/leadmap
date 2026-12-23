# Owner security actions: historical credential incident

**Status: OPEN.** This is an owner-controlled security incident. No historical credential value is reproduced here, retrieved for testing, or used. A passing current-worktree scan does not close the incident.

## Evidence to validate privately

The Phase 3C reconciler found 1,197 distinct reachable-history path/line/category matches across 1,314 raw pattern occurrences, grouped into 329 candidate-value/category pairs in memory. The prior 30-row inventory locations all overlap the current scan. Scanner patterns include JWT-shaped values, credential assignments, database URL credentials, Google API-key-shaped strings, and personal-email candidates. These are matches, not 329 confirmed credentials. Separately, the directive records a Supabase service-role credential and a test-account password incident. The credential validity, affected project/account, access, and remediation status remain unverified. See [incident record](SECURITY_INCIDENT.md) and [redacted reconciliation](HISTORICAL_SECRET_RECONCILIATION.md).

## Required owner sequence

1. Assign the project/security owner and privately identify the issuing Supabase project, Google Cloud project, database/Redis environment, identity provider, and affected test account. Reconcile each old inventory location to an actual credential, false positive, or unknown without copying values into source control, tickets, chat, or logs.
2. For every confirmed exposed credential, revoke or rotate it at its issuer. Prioritize the Supabase service-role/JWT signing material and related legacy keys; follow the issuer's supported rotation sequence so production can move to replacement secrets before retiring old keys. Rotate confirmed database, Redis, and Google keys at their respective issuers, with least-privilege restrictions.
3. Reset the exposed test-account password through the identity provider and revoke existing sessions/tokens where supported. Do not reuse the old password.
4. Review Supabase, Google, database, Redis, and identity-provider access logs from the plausible exposure window. Record suspicious use, affected records, and any required incident escalation in the private incident system.
5. Store replacement values only in the approved secret manager. Update authorized deployment secret stores and restart/reload only through the organization's approved release process. Never commit replacement values or include them in screenshots/evidence.
6. Revalidate authentication using replacement credentials in the authorized environment. Verify obsolete values no longer work without putting either old or new values in transcripts. Review role/privilege and tenant isolation.
7. Re-run `python3 scripts/secret_audit.py --worktree` after all authorized configuration changes. Record owner, date, issuer, rotation/reset outcome, log-review result, and auth-verification reference here using non-secret references only. Keep `--history` findings as a separate legacy gate; history rewriting requires its own authorization and does not revoke credentials.

## Closure gate

Close the incident only after private issuer validation, rotation/revocation of every confirmed secret, test-account reset, session handling, access-log review, deployment-secret replacement, successful live-auth verification, and a clean current-tree scan are documented by the owner. Until then production authentication and commercial release remain blocked. No account or credential was changed by Phase 3D.
