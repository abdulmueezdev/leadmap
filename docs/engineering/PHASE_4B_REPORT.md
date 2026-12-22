# Phase 4B — Pilot Recovery and Real Product Validation

**Status: Partial.** The existing Lahore index was recovered in place and validated through the real local Discover workflow. Ten UI searches displayed 20 permitted, attributed records within the 10-second target. Website research remained inconclusive: the attempted live audit stopped at DNS resolution, and no page content or verified website identity was obtained. The independent commercial review remains deferred.

## Checkpoint and scope

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: `codex/phase4b-real-product-validation`
- Expected base: `45ca9a37e3ad3aba859935ce0fd37d48aaf45177`
- The branch starts from the expected Phase 4A commit. An initial `git fetch origin` attempt was blocked by local DNS resolution; before final synchronization, `git fetch --prune origin` succeeded and confirmed the remote Phase 4A head still matched the expected SHA and was an ancestor of this branch. No Phase 4B remote branch existed at that check. No Phase 3I manifest or prediction was modified.
- No provider refresh, Overture download, commercial scoring, external upload, or business contact was performed.

## Pilot and real-data workflow

The pre-existing PostgreSQL 16.16 cluster was already running from the approved pilot data directory. It was not reinitialized or restarted. The private runtime settings were loaded only into the local process environment. Migration state, database identity, scoped writer roles, forced row-level security, application connectivity, source policy, storage, and retention-copy checks passed.

The storage attestation was refreshed, then the full no-query preflight passed for the pinned Overture release `2026-11-18.0`. It confirmed the existing owner authorization and source policy, isolated loopback database, required roles and RLS, fresh storage attestation, and enabled pilot configuration. The preflight started no provider query and persisted zero records. The active local index remained ready at 1,995 records, schema `v2.0.0`, for Lahore. Its original expiry remains `2027-01-20T14:18:32.700772`.

The actual Vite frontend, FastAPI API, Celery worker, Redis, PostgreSQL pilot, and disposable local authentication were used. Ten searches submitted from Discover selected Lahore, restaurants, new-website-development research, and a 20-result cap. All ten displayed and authenticated API readback confirmed 20 persisted, attributed results. The detailed latency ranges are in [discovery performance evidence](evidence/phase4b/discovery-performance.json).

Application API and worker restarts plus browser reload preserved the completed results. A second account could not read the first account's lead or scan (HTTP 404). Suppression was account-specific; suppressing one result replenished the first account's search to 20 while leaving the second account's result available. Cancelling an active worker left no partial rows, and the worker queue drained to zero. Temporary test accounts and their child rows were removed; the pilot index remained intact.

The 10-second target measures UI submission through all 20 result links becoming visible. Website audits are excluded. Authenticated result readback verified persistence; the individual PostgreSQL write transaction was not separately timed. Live expiry/revocation was not simulated by altering the private authorization record; existing regression coverage verifies those gates. Duplicate/idempotent worker handling was exercised by synthetic integration scenarios, not by deliberately duplicating real business records.

## Real research and user experience

Across the reviewed 20-result set, six records had provider website candidates and 14 had unknown website status. Six website associations remained uncertain; 14 were unavailable. All 20 operating-status fields remained unknown. A permitted UI audit attempt failed with `dns_failure`: no page was fetched, the website association stayed uncertain, and no qualification was promoted. A further bounded browser attempt timed out before producing useful audit evidence. No successful live website observation or live connectivity-failure observation was obtained. These outcomes do not prove that any business lacks a website or needs a service.

The workflow showed source attribution, license/release provenance, candidate website information, and uncertainty in lead details. The qualification remained research-needed and buying interest was not assessed. The live audit limitation and aggregate evidence are in [real research validation](REAL_RESEARCH_VALIDATION.md) and [research evidence](evidence/phase4b/real-research-aggregate.json).

The workflow review also found internal underscore-separated status names in discovery and qualification screens. Those displays now use readable labels, and unknown error codes fall back to a plain-language explanation while structured API diagnostics remain unchanged. The website audit action is disabled while an edited candidate URL is unsaved or its save request is pending. A focused component test covers this guard.

## Verification and evidence

The final complete local verifier passed. It reported 157 backend tests, 23 frontend tests across nine files, lint and production build success, fresh and upgrade migrations with no drift, the duplicate-row guard, all 18 integration scenarios, the offline owner-review browser flow, and 22 synthetic-fixture browser screenshots with zero console or page errors. Its sanitized bundle is in [regression evidence](evidence/phase4b/regression/). Those browser screenshots are synthetic fixtures and are separate from the real-data UI measurements above. The build retains a large JavaScript bundle advisory (683.28 kB minified; 193.46 kB gzip).

The verification sequence exposed stale browser-test expectations after user-facing labels changed: one test still searched for lowercase `completed` in audit history and another selected the lowercase `technical seo` accessible name. The failing screenshots showed the partial audit and completed audit recommendation rendered successfully. The test now matches the readable history label case-insensitively, uses the current accessible name, and reports separate stages; the final complete run passed. A separate earlier browser protocol error occurred during login before an API/auth request was observed; its cause remains unknown. A passing run does not resolve that transient error or prove the historical audit/discovery queue-delay issue fixed. The deterministic audit/discovery barrier passed three synthetic repetitions, but the historical timing issue's root cause remains unestablished; see [bounded flake analysis](evidence/phase4b/browser-and-timing-analysis.json).

The full verifier's current-worktree scan passed before and after evidence packaging. It also reported 1,197 redacted findings in reachable history from the inherited credential incident. Staged and outgoing scans, push result, and commit-specific GitHub Actions status are recorded in the synchronization section after the commit.

The reachable-history audit continues to report 1,197 redacted inherited findings associated with the historical credential incident. This Phase 4B work does not add exposed credentials, and no history rewrite was performed. Administrator branch protection remains unresolved. Neither issue is treated as cleared by the current-worktree scan.

## GitHub synchronization

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: [codex/phase4b-real-product-validation](https://github.com/abdulmueezdev/leadmap/tree/codex/phase4b-real-product-validation)
- The implementation checkpoint `d5b817222d743a4932ff2278f3f72ea08ef6f6fa` was pushed with `git push -u origin codex/phase4b-real-product-validation` (exit code 0). A subsequent exact-ref fetch confirmed the remote SHA matched.
- GitHub Actions [LeadMap CI run 26](https://github.com/abdulmueezdev/leadmap/actions/runs/50938302494) completed successfully for that commit and the `push` event.
- The worktree, staged index, and outgoing-commit secret scans passed. The reachable-history scan still reports 1,197 redacted inherited findings from the earlier credential incident; remediation and administrator branch protection remain owner blockers.
- This report and evidence were then added as a documentation follow-up on the same branch. The final follow-up SHA and its commit-specific CI result are recorded in the final handoff.

## Acceptance gates

| Gate | Result | Evidence and limitation |
| --- | --- | --- |
| Verified starting checkpoint and development branch | Passed | Phase 4A base SHA verified; a final fetch confirmed the remote base and branch ancestry. |
| Existing pilot restored without re-ingestion | Passed | Running database reused; active index remains 1,995 records. |
| Fresh storage attestation and complete no-query preflight | Passed | Attestation refreshed; preflight made no provider query and persisted zero records. |
| Real Discover workflow, 20 records | Passed | Ten UI-submitted searches; 20 attributed persisted records displayed each time. |
| Ten-second display target | Passed | 10/10 runs under 10 seconds; see aggregate measurements. |
| Tenant isolation, suppression, cancellation, restart recovery | Passed | Verified through the actual local application with disposable accounts. |
| Complete synthetic regression verifier | Passed | 157 backend, 23 frontend, 18 integration scenarios, browser E2E and offline review flow. |
| Implementation commit push and GitHub CI | Passed | Exact remote SHA confirmed; Actions run 26 succeeded. A report-only follow-up is verified separately. |
| Historical audit/discovery timing root cause | Unresolved | Three synthetic barrier repetitions passed; they do not establish the historical or production cause. |
| Live expiry/revocation exercise | Not verified | Private authorization was not mutated; regression coverage remains. |
| Successful live website observation | Deferred | DNS resolution failed; no page content was fetched. |
| Live connectivity-failure classification | Not verified | No distinct connectivity-failure result was observed. |
| Commercial independent review | Deferred | No willing independent reviewer or labels; Phase 3I remains incomplete. |
| Credential-history remediation and branch protection | Blocked | Requires repository/security owner action. |
| Production readiness, merge, or deployment | Not claimed | This remains a local, time-limited pilot. |

## Retention and limitations

The existing January 20, 2027 expiry and seven-day rollback policy were not extended or changed. The current index reports no previous revision available for rollback. The 15-minute storage-attestation freshness requirement means the attestation and no-query preflight must be refreshed again before any future authorized ingestion. This phase performed no ingestion.

This validation establishes that the existing local-index discovery path works through the user interface under the measured conditions. It does not establish website coverage, operating status, unmet need, buying intent, independent commercial accuracy, or production reliability.
