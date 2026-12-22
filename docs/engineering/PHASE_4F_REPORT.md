# Phase 4F — Product Stabilization

## Status

| Area | Status | Evidence |
| --- | --- | --- |
| Route loading and frontend stability | **Complete** | Lazy route components, responsive and keyboard checks, accessible field controls, and a synthetic browser workflow passed. |
| Dashboard and workspace data | **Complete** | Dashboard counts come from tenant-scoped prospect data; empty states and load/error states were exercised. |
| Existing Lahore discovery | **Passed** | The authorized 1,995-record local index returned 20 attributed records in each of five fresh and five warm UI trials. |
| Discovery performance | **Passed locally** | Fresh median 1.902 s; warm median 1.808 s; all 10 trials displayed 20 results within 10 s. |
| Persistence, restart, cancellation, tenant isolation | **Passed** | Live local pilot checks and 19 synthetic integration/browser scenarios passed. |
| Worker timing regression | **Root cause found and test harness corrected** | Five-second test visibility setting caused long active audit tasks to be redelivered. Ordinary test workers now use a visibility period above their task limits; bounded recovery tests retain explicit redelivery coverage. See [worker report](WORKER_RELIABILITY_REPORT.md). |
| Commercial accuracy | **Deferred** | Independent human review remains unavailable. No commercial accuracy or buying-intent claim is made. |
| Production readiness | **Not claimed** | Historical credential findings and administrator-owned branch protection remain open. |

## Starting point and scope

- Repository: `abdulmueezdev/leadmap`
- Phase 4E base: `f6c798b8ad5e504a36dedcfc4ed7df0013288b4d`
- Development branch: `codex/phase4f-product-stabilization`
- First Phase 4F checkpoint: `2204f3adff1fcf9b4087901bd0beb2f24ae487bf`

This work stabilizes the existing LeadMap workflow. It does not add a CRM, outreach, billing, proposal delivery, or new provider. The Phase 3I frozen commercial study and its predictions were not changed.

## Product changes

- Split page routes into lazy-loaded components so the initial workspace does not bundle every page.
- Removed the duplicate legacy navigation component and obsolete roadmap cards.
- Added a tenant-scoped prospect dashboard endpoint and replaced placeholder dashboard metrics with actual workspace counts.
- Preserved list filters and return context when moving between the leads/prospects lists and a lead detail page.
- Improved labels, keyboard focus, responsive navigation, login messaging, empty/error states, and mobile layout.
- Expanded the local browser runner to wait for lazy login and discovery controls to mount before acting. Timeout evidence now records only allowlisted progress and aggregate results, and browser cleanup is bounded.

## Existing local pilot

The full no-query preflight passed before discovery. It verified the active local Lahore index contains 1,995 records and confirmed the disposable authenticated UI reached ready discovery controls. The preflight submitted no scan, persisted no records, and did not re-ingest Overture.

The subsequent bounded run used the existing authorized index and source release `2026-11-18.0`. It performed five fresh-process and five warm-process Discover trials, requesting 20 results each. All 10 runs completed with source and license attribution. See [preflight evidence](evidence/phase4f/live-discovery-preflight.json) and [live aggregate](evidence/phase4f/live-discovery.json).

| Measure | Phase 4E baseline | Phase 4F |
| --- | ---: | ---: |
| Fresh-process median, submit to 20 visible lead links | 1.897 s | 1.902 s; range 1.873–1.957 s; 5/5 within 10 s |
| Warm-process median, submit to 20 visible lead links | 1.829 s | 1.808 s; range 1.793–1.952 s; 5/5 within 10 s |

The first Phase 4F runner attempt timed out before it submitted a scan: the harness acted before the lazy login and authenticated discovery controls were mounted. The sanitized record shows zero observed submissions and zero persisted result links for that attempt. After adding explicit UI readiness waits, the no-query preflight and all ten discovery trials passed. This earlier harness timeout is not reported as a provider timeout.

The live runner also verified restart recovery of 20 persisted results, lead detail/source attribution, conservative `research_needed` qualification, cross-tenant denial, per-tenant suppression and replenishment, active cancellation with no persisted partial results, and queue cleanup. Website auditing was intentionally excluded from discovery timing. No buying interest, independent human review, real proposal, plan, or quotation was created.

## Full local verification

Command: `LEADMAP_EVIDENCE_PHASE=phase4f ./scripts/verify_local.sh`

- Backend: **196 passed**; Python compile check passed.
- Frontend: **35 passed across 13 files**; lint passed.
- Build: passed; entry chunk **240.63 kB minified / 77.22 kB gzip**.
- Migrations: fresh, previous-revision upgrade, duplicate-row guard, and schema drift checks passed.
- Integration/browser: **19/19 passed**, including RLS, tenant isolation, cancellations, restart recovery, outages, suppression and the browser workspace flow.
- Offline owner-review workflow: passed using synthetic data only; no human labels were created.
- Current-tree secret audit: passed. Reachable-history audit reported **1,197 redacted inherited findings** and remains an owner incident gate.
- Sanitized evidence contains no credentials, environment files, raw logs, browser profiles, or real business-level fields.

Detailed results are in [sanitized verification evidence](evidence/phase4f/regression/verification-summary.txt) and [test counts](evidence/phase4f/regression/test-summary.txt).

## Remaining limits and owner gates

- The inherited secret incident and 1,197 reachable-history findings still require owner security review and credential remediation. No history was rewritten.
- Branch-protection policy remains an administrator-owned repository setting.
- Independent commercial reference review remains deferred; synthetic tests and live discovery do not establish commercial accuracy or buying intent.
- Existing pilot controls remain in force: 30-day retention, the seven-day rollback window, and the January 20, 2027 pilot expiry. This work does not extend them.
- Final GitHub synchronization and CI must be checked against the final pushed commit; this report does not claim a merge or deployment.

See [complete product acceptance](COMPLETE_PRODUCT_ACCEPTANCE.md), [frontend performance](FRONTEND_PERFORMANCE_REPORT.md), [worker reliability](WORKER_RELIABILITY_REPORT.md), and the [production-readiness backlog](PRODUCTION_READINESS_BACKLOG.md).
