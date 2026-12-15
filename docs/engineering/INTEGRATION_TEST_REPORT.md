# LeadMap Phase 1B Integration Test Report

## Test boundary

The integration used disposable local infrastructure only:

- PostgreSQL 16.16 in a new temporary data directory, with separate fresh, upgrade, duplicate-guard and end-to-end databases.
- Redis 8.12.2 in an isolated data directory.
- FastAPI, a separate Celery worker with eager mode explicitly disabled, a disposable Supabase-compatible auth fixture, Vite preview and Chrome for Testing.
- Four randomly generated test user UUIDs and synthetic example-domain identities, with deterministic business and website fixtures.
- Google Places approval set false for the full run; no live external provider call.

The API, queue, worker, database transactions, persistent records and browser were real. Only external auth/provider responses and fixture website responses were simulated.

## Commands

From the repository root, after installing the prerequisites in README:

    python3.11 -m venv backend/.venv311
    backend/.venv311/bin/pip install -r backend/requirements.txt
    npm ci
    ./scripts/verify_local.sh

The runner performs migration checks, unit tests, lint/build, API/Redis/worker/browser integration, schema inspection and secret audits. It checks ports before binding, uses an isolated PostgreSQL data directory, and stops only services it started. Set LEADMAP_PYTHON_BIN, LEADMAP_PG_BIN, LEADMAP_REDIS_BIN and PUPPETEER_EXECUTABLE_PATH when local binaries are not under the ignored .toolchains directory. Set LEADMAP_PGPORT, LEADMAP_REDISPORT, LEADMAP_APIPORT, LEADMAP_FRONTEND_PORT and LEADMAP_AUTHPORT to avoid port collisions.

The exact executed command and successful runner exit are in docs/engineering/evidence/phase1b/exact-command.txt and runner-result.txt. Detailed full local logs remain in the private temporary directory printed as EVIDENCE_DIR. The shareable allowlisted package is docs/engineering/evidence/phase1b.

## Results

| Scenario | Result | What was exercised |
| --- | --- | --- |
| Auth boundary | PASS | Missing, malformed, bad-signature, expired, wrong-issuer, wrong-audience, absent/malformed subject, unsupported algorithm and wrong-role tokens were rejected. Public health/readiness remained separate. Legacy path did not bypass middleware. |
| A — Fresh user | PASS | New users loaded genuine empty dashboard and leads responses. No fixture lead appeared until a fixture scan was submitted. |
| B — Successful scan | PASS | Authenticated HTTP scan request queued a real Celery job through Redis. A separate worker fetched deterministic fixture rows, committed records and scan membership, ran enrichment/scoring and returned terminal counts to the API. |
| C — Persistence | PASS | Scan membership remained available after API and worker restarts. PostgreSQL was stopped and restarted using the same disposable data directory; data remained available. Browser page state also survived frontend process restart and refresh. |
| D — Deduplication | PASS | Repeated scans retained one place row per user/provider identity and independent membership rows for each scan. Scoring and enrichment upserts were repeat-safe. |
| E — Provider/infrastructure failures | PASS | Timeout, rate limit, invalid credentials, malformed provider response, empty results and website-enrichment failure reached truthful states. Google live scanning/export was blocked by the false approval gate. Redis was stopped/restarted and queue processing recovered. PostgreSQL outage returned an error; restart restored prior data. |
| F — Cancellation/concurrency | PASS | Simultaneous scans for the same and different users, pending cancellation and active cancellation completed with correct membership and terminal states. |
| G — Worker crash recovery | PASS | A worker process was killed after accepting work. Redis visibility-timeout redelivery let a restarted worker finish without duplicate records or misleading terminal state. |
| G08 — Two-user API isolation | PASS | Separate signed local fixture identities could not read or mutate one another's scans, leads, rule sets, campaigns, suppressions or exports. Cross-user rule-set references were rejected. This does not verify a real Supabase project. |
| G09 — Database RLS | PASS | Restricted application role performed allowed and prohibited reads/writes. Catalog inspection verified the role is non-superuser and does not bypass RLS. Fifteen tables had forced RLS and fifteen tenant policies. Transaction-local identity did not leak across a commit on a reused pooled connection. |
| H — Browser flow | PASS | Real Chrome login, empty dashboard, Discover, live-provider policy error, fixture submission/progress, leads filter, lead detail, refresh, frontend restart, logout and account switch. The browser saw 28 responses across 18 unique route/method/status combinations, no console errors and no page errors. Nine screenshots are included. |

The saved fixture scoring checks cover verified absent, present and unknown website states; low and missing rating/review counts; disabled rules; failed and successful enrichment; two rule-set snapshots; fired-rule explanations; weight normalization and score bounds. A missing website/provider value does not trigger a false negative signal. The UI differentiates verified absence from unknown.

The worker evidence records 22 deliveries including crash redelivery, 21 task completions, six expected provider-error events and zero worker exception events. The scenario list contains 11 PASS rows. See integration-results.json, verification-summary.txt, database-catalog.txt, database-schema.txt, schema-catalog.txt, upgrade-inspection.txt, browser-network.json and browser-screenshots in the sanitized evidence directory.

## Migration checks

- Fresh database: full migration chain to f2571c8d0a31; Alembic check found no drift.
- Upgrade database: stopped at prior revision 8cf9868b468c, loaded representative synthetic rows, upgraded to f2571c8d0a31, and confirmed rows/foreign relationships/status values survived.
- Duplicate-guard database: intentionally inserted two legacy rows that conflict with the new uniqueness requirement. Migration failed at the guard; both rows remained and the database stayed at revision 8cf9868b468c.
- Both successful migration paths passed Alembic drift check.

## Automated checks

- Backend: 13 Python 3.11 unit tests passed; compile check passed.
- Frontend: npm ci, 18 Vitest tests, lint and production build passed.
- Current-tree secret scan: passed after reports and evidence were generated.
- Reachable-history secret scan: 30 redacted findings remain, so the incident is not closed.
- The frontend build still reports a large JavaScript chunk advisory; current output is 627.64 KB (about 178.3 KB gzip).
- Docker image build was skipped because Docker is unavailable. The local tests used verified native PostgreSQL/Redis/Chrome binaries.

## Scope of the result

This report verifies local application behavior with a mock identity provider and deterministic external data. It does not verify live Supabase project settings, production connection pooling, live Google API behavior/billing, commercial data rights, vendor-specific rate limits, production deployment, or credential rotations. G18 remains BLOCKED. See PHASE_1B_REPORT and SECURITY_INCIDENT for independent gate statuses.
