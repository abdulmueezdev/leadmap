# LeadMap Phase 1B Report

**Date:** 2026-12-16
**Scope:** Infrastructure recovery, security hardening, migrations, tenant isolation, real worker execution, browser verification and data-provider rights.

## Executive outcome

The system now passes a reproducible local integration run against isolated PostgreSQL, Redis, a separate Celery worker, FastAPI, a local Supabase-compatible auth fixture and Chrome. The run exercises 11 backend/browser scenarios and passes fresh and upgrade migration paths. It found and repaired frontend auth-cache behavior and migration/RLS issues during the verification work.

This is a local fixture-based acceptance result. It does not approve production or Phase 2. Two owner-controlled gates remain open: rotate/revoke any exposed credentials after privately confirming which historical candidates are real, and obtain authorization for any live commercial provider use. No production credentials, Supabase project, Google API, existing database, deployment or remote repository were used or changed.

## Repository identity

- Checkout: /Users/macbook/Documents/ChatGPT/leadmap/checkout
- Branch: codex/phase1-core-recovery
- Original HEAD before this repair: 66603aa2c4807031bcbf44a6a5079ec5823bba5e
- Changes from both the prior implementation and this recovery are preserved.
- No history rewrite, push or deploy was performed.
- Local review commit is created after the final staged-file secret audit; its ID is provided in the handoff.

## Changed-file inventory and diff size

The staged repair diff from original HEAD touches 145 paths and contains 5,968 insertions and 3,161 deletions, including 25 tracked Python cache removals.

- Backend API, auth, settings, dashboard, scan, export, suppression, campaign, scoring and enrichment code.
- Four migrations, SQLAlchemy models, local Postgres/Redis Compose setup, fixtures and backend unit/integration tests.
- Frontend API hooks, auth/cache state, pages/components and regression tests.
- Credential redactions, environment templates, verification/browser/secret-scan/evidence scripts, Dockerfile and ignore rules.
- README, engineering reports, provider/security assessments and sanitized database/browser evidence.

## Runtime and isolation

The host is macOS arm64. The default system Python is 3.9.6, so verification used an isolated project Python 3.11.11 runtime. Node was v22.23.5. Docker, Homebrew, system psql and system Redis were not available. The runner therefore used pre-provisioned, ignored local toolchains for Python 3.11, PostgreSQL 16.16, Redis 8.12.2 and Chrome for Testing. It created a mode-700 temporary runtime, a fresh local PostgreSQL cluster with three disposable databases, a local Redis data directory, generated auth users/tokens and short-lived local ports. It stopped only the PostgreSQL and Redis processes it started.

The integration auth service is a local Supabase-compatible test fixture. It is not a real Supabase account or a live Supabase JWT/JWKS test. Live Google Places was not called. The fixture business provider and fixture website-enrichment provider were the only simulated service components; HTTP, API authorization, database transactions, RLS, Redis, Celery, the worker process and browser UI were real local processes.

For a fresh machine, install/provision Python 3.11, PostgreSQL client/server binaries, Redis and Chrome for Testing; create backend/.venv311 and install backend/requirements.txt; then run npm ci and scripts/verify_local.sh. See README for environment overrides and exact command.

## Changes

- Removed the unauthenticated mock-backed legacy API path; application endpoints now share the authenticated /v1 boundary.
- Added HS256 compatibility and Supabase asymmetric RS256/ES256 JWKS validation, claim checks, unknown-key refresh and a bounded key cache. HS256 is for legacy compatibility; EdDSA is not implemented.
- Scoped database reads/writes by authenticated user and added forced PostgreSQL RLS policies on 15 application tables. The test role is neither superuser nor BYPASSRLS. Per-transaction identity is set with transaction-local PostgreSQL configuration.
- Added durable scan membership, provider provenance, website evidence status, ownership constraints, tenant RLS, progress/error/cancellation state and traceable scoring snapshots.
- Made Celery delivery late-acknowledged and recoverable after worker loss. The provider adapter protocol supports Google and deterministic fixtures; no other commercial integration was added.
- Corrected account cache invalidation, dashboard query state, and unknown-vs-verified-missing website display.
- Added an isolated verification runner, browser automation, a redacted secret scanner and an allowlist-based sanitized evidence packager.

## Verification

The exact runner command, final exit status and sanitized check counts are recorded in docs/engineering/evidence/phase1b. The runner's temporary EVIDENCE_DIR contains more detailed local output but is not part of the shareable bundle.

| Check | Result |
| --- | --- |
| Clean frontend install with npm ci | PASS |
| Fresh migrations and Alembic drift check | PASS |
| Upgrade from prior revision with synthetic legacy rows preserved | PASS |
| Duplicate-row migration guard | PASS; expected failure left two rows and base revision intact |
| Backend unit tests on Python 3.11 | PASS; 13 tests |
| Python compile check | PASS |
| Frontend Vitest | PASS; 18 tests |
| Frontend lint and production build | PASS |
| PostgreSQL / Redis / real Celery integration | PASS |
| Backend/browser integration scenarios | PASS; 11 of 11 |
| Worker execution summary | 22 deliveries (including crash redelivery), 21 task completions, 6 expected provider-error events, 0 worker exception events |
| Browser evidence | 28 observed responses, 18 unique route/method/status combinations, 0 console errors, 0 page errors, 9 synthetic-data screenshots |
| Current worktree secret-pattern audit | PASS after reports and screenshots were packaged |
| Reachable Git-history scan | 30 redacted pattern findings; no candidate values were printed |
| Live provider request | Not run; authorization and data-rights gate |
| Docker image build | Not run; Docker is unavailable on this host |

### Migration and data evidence

The tested revision chain is 8cf9868b468c → f84c3d9a1e20 → c9e7a4f18d23 → e7ac1b60d29f → f2571c8d0a31. Fresh migration and upgrade databases both reached f2571c8d0a31 with no Alembic drift. A representative scan, user, place, score and unknown website status survived the old-schema upgrade. Duplicate legacy place rows caused the intended migration stop without deleting either row or advancing the migration revision.

The live integration catalog inspection reports 15 forced-RLS tables and 15 policies, with the application role superuser=false and bypassrls=false. Direct reads, attempted cross-tenant writes, rejected inserts and transaction identity reset were checked using that restricted role.

### Remaining limits

- Credential exposure in reachable history remains an open security incident until the owner verifies and rotates/revokes any real credentials and checks provider access logs.
- Live Google or other provider behavior, live Supabase authentication, account-wide production RLS, external billing, production retention rights and attribution are unverified.
- The application currently persists provider fields without field-level retention expiry. Google coordinates need a 30-day purge if that provider is used under terms granting the current Places cache exception. Business content and exports also need explicit rights; see DATA_PROVIDER_STRATEGY and SECURITY_INCIDENT.
- Enrichment checks DNS results but does not pin the validated address to the connection; DNS rebinding remains a known risk.
- A previous dependency audit reported 17 npm advisories (3 moderate, 14 high); this run confirms clean installation and tests but does not certify the registry advisories as resolved.
- The frontend production build emits an existing large-chunk advisory (627.64 KB JavaScript, about 178.3 KB gzip). No broad optimization was attempted.
- The local runtime binaries are ignored and not part of the patch. A reviewer must install/provision the prerequisites described in README.

## Phase 1B acceptance gates

| Gate | Status | Evidence / remaining condition |
| --- | --- | --- |
| G01 — Secret audit and containment | PARTIAL | Current worktree scan passes; reachable history has 30 redacted pattern candidates. Verify candidate validity, rotate real credentials and review usage. |
| G02 — Human credential rotation confirmation | BLOCKED | Human owner must confirm rotations/revocations. No remote account changes were authorized or made. |
| G03 — Supported Python runtime | PASS | Python 3.11.11 venv used for backend tests and integration. |
| G04 — Reproducible infrastructure | PASS | Runner creates and stops isolated PostgreSQL/Redis/API/worker/auth/browser services; no production endpoint. |
| G05 — Fresh PostgreSQL migrations | PASS | Fresh database reached head; Alembic check reports no drift. |
| G06 — Existing-schema upgrade | PASS | Prior revision upgraded; synthetic rows preserved; duplicate guard stops safely. |
| G07 — Real database persistence | PASS | Actual PostgreSQL records read through API and after process/service restarts. |
| G08 — Two-user API isolation | PASS | Locally signed fixture auth tokens for independent users; read/mutate/export/suppression/campaign/scan ownership checks passed. Real Supabase login is separate and unverified. |
| G09 — Database-level security verification | PASS | Restricted role; 15 forced-RLS tables and policies; no superuser/BYPASSRLS; read/update/insert and identity reset checked. |
| G10 — Real Redis and Celery integration | PASS | Separate Redis and non-eager Celery worker; killed-worker redelivery was observed. |
| G11 — Successful fixture-based end-to-end scan | PASS | HTTP submission, Redis queue, worker, PostgreSQL writes, membership, scoring and API responses passed. |
| G12 — Deduplication and scan membership | PASS | Repeated scans preserved unique businesses and correct distinct memberships/scores. |
| G13 — Restart persistence | PASS | API, worker, frontend and PostgreSQL were restarted; stored scan and membership remained available. |
| G14 — Cancellation and crash recovery | PASS | Pending/active cancellation, concurrent scans, worker kill/redelivery and idempotent recovery passed. |
| G15 — Correct scoring and enrichment | PASS | Absent/present/unknown website; low/missing rating and review count; disabled rules; enrichment success/failure; separate rule snapshots passed. |
| G16 — Browser end-to-end verification | PASS | Chrome login, empty state, policy error, fixture scan, polling, filters, details, refresh, process restart, logout and account switch; no console/page errors. |
| G17 — Provider policy enforcement | PASS | Storage/export approval stayed false; live Google request failed closed with safe policy error. This is technical enforcement, not a legal approval. |
| G18 — Authorized live-provider verification | BLOCKED | No provider authorization or live credentials were provided; no live request was made. |
| G19 — Build, lint and regression tests | PASS | npm ci, 18 frontend tests, lint/build, 13 Python tests and compile passed. Advisory findings are listed above. |
| G20 — Reproducibility and documentation | PASS | Reproducible runner, sanitized evidence bundle, README and engineering reports are included. |

**Verdict:** The local Phase 1B system checks pass. Overall release acceptance remains blocked by G01/G02 credential remediation and G18 live-provider authorization/rights. No claim is made that production is ready.

## Handoff

- Detailed scenario evidence: docs/engineering/INTEGRATION_TEST_REPORT.md.
- Incident checklist: docs/engineering/SECURITY_INCIDENT.md.
- Provider analysis: docs/engineering/DATA_PROVIDER_STRATEGY.md.
- Runtime design: docs/engineering/ARCHITECTURE_CURRENT.md.
- Endpoint contract: docs/engineering/API_CONTRACT.md.
- Sanitized data-only browser and database evidence: docs/engineering/evidence/phase1b.
- Review patch and shareable evidence archive are provided separately in the final handoff.
