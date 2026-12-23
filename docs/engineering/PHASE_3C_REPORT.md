# Phase 3C engineering handoff

## Scope and checkpoint

Repository: `https://github.com/abdulmueezdev/leadmap`
Development branch: `codex/phase3c-research-integrity`
Verified starting checkpoint: `d2fb734195c3b65f84cb82049c7bd9de40996e93` (`codex/phase3b-commercial-recovery`). GitHub's branch API confirmed this exact remote head before implementation. The local phase branch is rooted at this checkpoint; Phase 3B was not changed. Direct `git fetch` cannot resolve `github.com` in this runtime, so remote inspection used the connected GitHub API.
Phase 4, merge to `main`, and deployment are not authorized and were not performed.

## Defects reproduced and repairs

- Manual website research could assert independently verified status; API input is now constrained to user-attested states and labels preserve source and actor provenance.
- Weak or older investigation rows could displace stronger association evidence; investigation history is retained and canonical association changes require documented rationale. Creation time is server-controlled, future dates are rejected, and stale/replayed observations cannot take over.
- A website association change could leave old-domain audit evidence in qualification; the current URL and audit URL must agree and stale evidence is excluded from the current qualification projection.
- Opportunity result requests above the supported maximum were silently clamped; the API rejects unsupported limits and the UI communicates the limit. Option behavior is exposed and documented instead of implying unsupported filtering.
- Manual opportunity assessment could conflate technical findings with buying interest; qualification model v2 keeps evidence strength and `buying_interest=not_assessed` distinct.

Coverage includes PostgreSQL/RLS and API scenarios for forged claims, weak-after-strong evidence, contradictory evidence, timestamp replay/future values, deliberate replacement, direct-attestation provenance, cross-tenant access, stale audit projection, and result-limit behavior, plus browser coverage proving self-attestation does not replace the stronger website association.

## Commercial study state

The protocol and metrics are frozen, but no new cohort was enrolled. The only available historical set remains 30 representative businesses and 4 challenge businesses, expanded into 227 representative and 28 challenge service-decision rows. The owner-review sheet contains 255 pseudonymous rows; automated predictions are frozen and all owner label, rationale, identity, and timestamp columns are blank. It is a review aid, not a new representative sample or an expanded challenge cohort. No new live Overture query was run.

Independent determinate labels: 0 representative, 0 challenge. Independent positive labels: 0. Qualified automated decisions: 0. Independently supportable TP/FP/TN/FN: none. Precision, recall, and accuracy are undefined (`null`); coverage is 0/227 and 0/28. The prior developer self-review (23 negative, 232 ambiguous decisions) is not independent reference truth and is not scored. Commercial sensitivity remains unproven; no positive quota was forced.

See [the frozen protocol](COMMERCIAL_VALIDATION_PROTOCOL.md), [owner workflow](COMMERCIAL_OWNER_REVIEW.md), and sanitized [metrics JSON](evidence/phase3c/commercial-metrics.json). The review sheet is [owner-review-sheet.csv](evidence/phase3c/owner-review-sheet.csv); use the authorized tenant to resolve its references and keep completed identifying review data out of Git.

## Security reconciliation

The safe historical reconciliation deduplicated reachable Git blobs by object SHA and grouped candidate values only in memory with a per-run random HMAC key. It found 1,197 distinct path/line/category matches across 1,314 raw regex occurrences, grouped into 329 category/value pairs: 319 personal-email candidates, 3 compact JWT candidates, 4 credential-assignment candidates, 2 database URL candidates, and 1 Google API key candidate. This explains why the earlier 30-row inventory is not equivalent to a distinct credential count: all 30 old inventory locations overlap, while expanded reachable history includes many repeated or newly classified email-like candidates and repeated regex occurrences. These are scanner candidates, not confirmed valid credentials. No values or fingerprints were persisted.

Current worktree secret scanning passed twice, including after evidence packaging. Reachable-history scanning still exits 1 for historical findings; this is an unresolved owner security gate, not a current-worktree finding. Credential rotation/reset, session handling, audit-log inspection, and live Supabase authentication verification require owner confirmation before production. See [reconciliation](HISTORICAL_SECRET_RECONCILIATION.md) and [security incident status](SECURITY_INCIDENT.md).

## Verification

Baseline at the Phase 3B checkpoint: 87 backend tests, 18 frontend tests, 17 integration/browser scenarios (reported by the prior verified handoff).

Final local command:

```sh
LEADMAP_PGPORT=55592 LEADMAP_REDISPORT=56592 LEADMAP_APIPORT=18192 LEADMAP_FRONTEND_PORT=14710 LEADMAP_AUTHPORT=14711 ./scripts/verify_local.sh
```

Exit code: **0**. Results: 98 backend tests; 18 frontend tests; frontend lint and build pass; Python compile pass; fresh migration and populated legacy upgrade reach `c3a7f1d8b204` with no Alembic drift; duplicate legacy guard preserves rows; all 17 API/integration/browser scenarios pass; browser run reports 0 console and page errors; current-worktree secret scan passes before and after evidence packaging. History scan returns 1 as the expected incident gate and does not expose candidate values. The frontend build emits a non-blocking large-chunk advisory (677.68 kB minified JS).

The focused secret/metrics test command also passed 7 tests; `git diff --check` passed before this report was added. Re-run hygiene checks after staging.

## GitHub CI and synchronization

`.github/workflows/ci.yml` adds pinned-action CI with Python 3.11.11, Node 22.23.5, disposable PostgreSQL and Redis, migration/drift checks, backend tests, compile, frontend lint/tests/build, and current-tree secret scan. It uses placeholder-only test credentials and does not require external provider credentials. The final code commit's Actions run [#49939263927](https://github.com/abdulmueezdev/leadmap/actions/runs/49939263927) completed successfully (job `verify`, all verification steps passed). CI omits the full local multi-process/browser/legacy-upgrade coverage.

The first fast-forward push was rejected because the Git credential lacks the `workflow` scope required to create `.github/workflows/ci.yml` (Git exit 1). The branch was not updated by that push. GitHub API write access was then used to create the development branch from the Phase 3B checkpoint and add the exact, locally verified workflow as commit `6000957e7cc8d5a100758da9fcc75694bd4c53cf`. The local Phase 3C tree was replayed on top of that remote commit without changing remote history; its staged tree SHA matched the previously regression-tested tree. The Phase 3C code commit `e540847b081132056489768121603d97531e629c` was pushed with `git push --set-upstream origin codex/phase3c-research-integrity` (exit 0). GitHub's branch API and fetched remote-tracking ref both matched that local SHA (0 ahead, 0 behind); its Actions run succeeded. This report-only verification update will be committed and pushed separately, then remote equality checked again. No force-push, remote history rewrite, merge to `main`, or deployment occurred.

## Acceptance gates

| Gate | Status | Evidence / remaining condition |
| --- | --- | --- |
| C01 — Baseline and remote branch preserved | PASS | Phase branch starts at the exact remote Phase 3B checkpoint; Phase 3B untouched. |
| C02 — Attestation distinguished from independent verification | PASS | API validation, provenance, UI labels, forged-claim regression. |
| C03 — Weak evidence cannot silently erase stronger association | PASS | Explicit documented transitions and weak-after-strong regression. |
| C04 — Association change invalidates stale qualification | PASS | URL-matched audit projection and old-domain regression. |
| C05 — Cross-tenant research isolation | PASS | PostgreSQL/RLS/API integration passed. |
| C06 — Discovery settings truthful and tested | PASS | Behavior mapping, no unsupported-filter claims, integration/browser coverage. |
| C07 — Result limits enforced and communicated | PASS | API rejects unsupported limit; UI caps/disables with explanation. |
| C08 — Qualification evidence explainable and proportionate | PASS | Qualification v2 separates material evidence, attestations, uncertainty, and buying interest. |
| C09 — Representative cohort protocol established | PARTIAL | Protocol frozen; new representative cohort not enrolled. |
| C10 — Challenge cohort expanded and frozen | BLOCKED | Existing 4 cases only; 15–20 new independent challenge cases require authorized licensed source selection. |
| C11 — Owner-review process ready | PASS | Sanitized pseudonymous sheet prepared; labels remain blank. |
| C12 — Metrics correct when labels exist | PASS | Cohort-separated evaluator tests null metrics and determinate labels. |
| C13 — Serial audit safety verified | PASS | Backpressure, serial retries, recovery, stale task and worker redelivery checks passed. |
| C14 — Provider failures bounded | PASS | Provider/database/Redis outage scenarios and retained-lead behavior passed. |
| C15 — Historical secret counts reconciled safely | PASS | Deduplicated and sanitized reconciliation produced; incident remediation remains open. |
| C16 — GitHub CI runs successfully | PASS | Actions run #49939263927 succeeded for the final code commit. |
| C17 — Complete local regression passed | PASS | `verify_local.sh` exit 0; 98 backend, 18 frontend, 17 integration/browser. |
| C18 — Development branch pushed and SHA verified | PASS | Code commit push succeeded; API and fetched tracking ref matched local SHA. Recheck after report-only commit. |
| C19 — Production credential and live-authentication gates | BLOCKED | Owner-controlled remediation and live checks are unconfirmed. |
| C20 — Independent commercial validation | BLOCKED | No independent labels or new cohort; commercial sensitivity unproven. |

## Changed-file inventory

The staged Phase 3C change set contains these paths:

- `.github/workflows/ci.yml`
- `README.md`
- `backend/alembic/versions/c3a7f1d8b204_phase3c_research_integrity.py`
- `backend/app/api/v1/scans.py`
- `backend/app/api/v1/website_intelligence.py`
- `backend/app/api/v1/website_research.py`
- `backend/app/models/all_models.py`
- `backend/app/services/qualification.py`
- `backend/app/services/qualification_store.py`
- `backend/tests/integration_e2e.py`
- `backend/tests/test_commercial_metrics.py`
- `backend/tests/test_phase3b_workflow.py`
- `backend/tests/test_qualification.py`
- `backend/tests/test_secret_audit.py`
- `docs/engineering/API_CONTRACT.md`
- `docs/engineering/COMMERCIAL_OWNER_REVIEW.md`
- `docs/engineering/COMMERCIAL_VALIDATION_PROTOCOL.md`
- `docs/engineering/GITHUB_CI_REPORT.md`
- `docs/engineering/HISTORICAL_SECRET_RECONCILIATION.md`
- `docs/engineering/OPPORTUNITY_FIRST_DISCOVERY.md`
- `docs/engineering/PHASE_3C_REPORT.md`
- `docs/engineering/QUALIFICATION_ARCHITECTURE.md`
- `docs/engineering/RESEARCH_CANDIDATE_WORKFLOW.md`
- `docs/engineering/RESEARCH_INTEGRITY_AUDIT.md`
- `docs/engineering/SCORING_MODEL_REFERENCE.md`
- `docs/engineering/SECURITY_INCIDENT.md`
- `docs/engineering/WEBSITE_INTELLIGENCE_ARCHITECTURE.md`
- `docs/engineering/evidence/phase3/regression/browser-network.json`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/04-scan-filtered-leads.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05-lead-detail.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05b-website-audit-complete.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05c-robots-restriction.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05d-transient-error-retry.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05e-missing-website.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05f-partial-static.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05g-recommendation-evidence.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05h-audit-history.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05i-human-assessment.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05j-uncertain-association.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05k-qualified-lead.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/05m-user-attested-preserved.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/06-detail-after-refresh.png`
- `docs/engineering/evidence/phase3/regression/browser-screenshots/06b-detail-after-frontend-restart.png`
- `docs/engineering/evidence/phase3/regression/database-catalog.txt`
- `docs/engineering/evidence/phase3/regression/database-schema.txt`
- `docs/engineering/evidence/phase3/regression/exact-command.txt`
- `docs/engineering/evidence/phase3/regression/manifest.json`
- `docs/engineering/evidence/phase3/regression/schema-catalog.txt`
- `docs/engineering/evidence/phase3/regression/test-inventory.json`
- `docs/engineering/evidence/phase3/regression/test-summary.txt`
- `docs/engineering/evidence/phase3/regression/upgrade-inspection.txt`
- `docs/engineering/evidence/phase3/regression/verification-summary.txt`
- `docs/engineering/evidence/phase3c/commercial-metrics.json`
- `docs/engineering/evidence/phase3c/historical-secret-reconciliation.json`
- `docs/engineering/evidence/phase3c/owner-review-sheet.csv`
- `scripts/browser_e2e.mjs`
- `scripts/build_phase3c_owner_review.py`
- `scripts/evaluate_commercial_labels.py`
- `scripts/package_evidence.py`
- `scripts/recheck_qualification_upgrade.py`
- `scripts/reconcile_historical_secrets.py`
- `scripts/secret_audit.py`
- `scripts/verify_local.sh`
- `src/components/QualificationPanel.jsx`
- `src/components/WebsiteAuditPanel.jsx`
- `src/components/WebsiteInvestigationPanel.jsx`
- `src/hooks/useWebsiteAudits.js`
- `src/pages/DiscoverPage.jsx`
- `src/pages/LeadDetailPage.jsx`
