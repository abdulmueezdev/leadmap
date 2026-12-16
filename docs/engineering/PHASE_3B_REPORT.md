# Phase 3B engineering report

Phase 3 checkpoint `de66cc5bb3ea4b60d7622bad10b3578096af1344` was preserved on `codex/phase3b-commercial-recovery`, which was published before implementation. The Phase 3 funnel reconciles to 34 qualification rows, 23 audits, 12 complete, 1 partial, 10 failed, 11 missing-URL/no-audit, 7 corroborated identities, and 0 qualified leads. Results and caveats are in `COMMERCIAL_FUNNEL_DIAGNOSTICS.md` and `COMMERCIAL_VALIDATION_V2.md`.

Phase 3B adds service-intent capture to existing discovery, bounded multi-category Overture lookup, persisted opportunity profile association, an opportunity result projection, append-only tenant-scoped website investigation records, manual verification integration with qualification, and a lead-detail research form. New Alembic revision: `8b73e0a4c1d9`, parent `64e052a19c3b`.

## Implemented workflow

Phase 3B adds opportunity-first service intent to the existing discovery path, bounded multi-category Overture queries, persisted profile association, separate discovery/qualification/audit counts, and a tenant-scoped append-only website investigation history. Users can record source, scope, check date, candidate URL, rationale, uncertainty and business confirmation. Missing provider URL remains unknown; only direct business confirmation supports an absence claim. Research candidates carry known/missing evidence and contact channel types without being counted as qualified prospects. No separate search provider or automated outreach was added.

## Commercial evidence

The historical evaluation remains exploratory, not an independent validation study. It contains 30 representative and 4 challenge businesses, each projected over 9 services (306 rows). Every reference label is `unlabeled`; all review rationales identify developer self-review, and no independent human or business confirmation was performed. There are 4 automated `promising` classifications (2 per cohort), but those are performance/investigation signals, not determinate reference positives. The applicable determinate human-reference-positive denominator is zero; precision and recall are undefined. Cohort B is below the requested 15–20 cases and no ten supported real positive decisions were established. The sanitized service decision file and six-row owner review sheet are in `evidence/phase3b/`.

The reconciled Phase 3 funnel remains 34 qualification records, 23 audit records, 22 distinct audited candidate URLs, 11 representative records without provider URL/audit, and zero qualified businesses. The 34 records are not 34 unique audited businesses. See `COMMERCIAL_FUNNEL_DIAGNOSTICS.md` for the category/status counts, exact eligibility reasons and root-cause evidence. The commercial failure is primarily limited/heterogeneous selection and product mismatch (one nine-service profile across varied businesses), missing/uncertain identity and incomplete observations. No evidence supports lowering thresholds or calling missing provider URLs website absence. The repeated Overture timeouts still have no confirmed infrastructure cause.

## Verification

Command: `LEADMAP_PGPORT=55582 LEADMAP_REDISPORT=56582 LEADMAP_APIPORT=18182 LEADMAP_FRONTEND_PORT=14682 LEADMAP_AUTHPORT=14683 ./scripts/verify_local.sh` — exit code **0**. It ran fresh and populated-upgrade migrations with no drift, 87 backend tests, 18 frontend tests across 7 files, lint, production build, Python compile, and 17/17 real-process integration/browser scenarios. The Phase 3B API integration test checks service-specific discovery and tenant-scoped website research. Forced RLS, two-user isolation, recovery and the serial audit lane passed. The build retains the existing chunk-size advisory (675.17 kB JavaScript, 190.95 kB gzip). The history audit reported 1,197 redacted historical matches; current-worktree scans passed both before and after packaging. Those historical matches remain an owner-review gate and are not included as new outgoing content.

## Acceptance gates

| Gate | Verdict | Evidence / reason |
|---|---|---|
| B01 Phase 3 baseline preserved | PASS | Full checkpoint SHA preserved as branch parent. |
| B02 GitHub identity verified | PASS | Configured remote is the required repository. |
| B03 Safe baseline synchronization | PASS | Development branch baseline pushed; no history rewrite. |
| B04 Funnel reconciled | PASS | 34 qualification rows, 23 audit rows, separate distinct URL counts documented. |
| B05 Zero-positive causes investigated | PARTIAL | Persisted evidence and exact eligibility reasons reviewed; independent commercial adjudication absent. |
| B06 Opportunity-first discovery | PASS | Service, categories, indicators, contact channels and cap use the existing discovery path. |
| B07 Research candidate workflow | PASS | Known/missing evidence, provenance and research actions remain distinct from qualification. |
| B08 Website status investigation | PASS | Tenant-scoped history distinguishes unknown, candidate, not-found scope and confirmed absence. |
| B09 Service-specific policy | PASS | Existing capability and minor findings stay proportionate; targeted regressions pass. |
| B10 Representative cohort evaluated | PARTIAL | 30 persisted cases reviewed, but not a fresh frozen independent study. |
| B11 Challenge cohort evaluated | PARTIAL | 4 cases only; target 15–20 unmet and labels remain unreviewed. |
| B12 Real positive decisions | FAIL | Zero determinate reference positives; no ten supported positives established. |
| B13 Precision and recall | BLOCKED | Reference labels are all unlabeled; metrics are undefined. |
| B14 Qualification evidence traceability | PASS | Per-service evidence references/reasons are retained and sanitized. |
| B15 Overlap defect | PARTIAL | Safe serial lane and backpressure/recovery verified; concurrent execution is not certified. |
| B16 Stale task recovery | PASS | Real worker interruption/recovery regression passed. |
| B17 Provider timeout behavior | PARTIAL | Bounded failure path passes; repeat Overture query timed out twice previously, root cause unresolved. |
| B18 Frontend workflow | PASS | Browser service-specific discovery and manual research flow passed. |
| B19 Tenant/security/data policy | PASS | RLS/isolation and provider policy gates passed; restricted Google storage stayed disabled. |
| B20 Deterministic regression | PASS | Full runner exit 0, 87 backend, 18 frontend, 17 scenarios. |
| B21 Final GitHub push | PASS | Implementation commit `f261a9a67dd505c74a024d5445979261d789111d` pushed; remote SHA matched after fetch. The final documentation update is being synchronized. |
| B22 Documentation/reproducibility | PASS | Required reports, migration and sanitized evidence are present. |
| B23 Owner-controlled security gates | BLOCKED | Historical credential incident, private review/rotation and live authentication remain owner controlled. |

Production remains blocked by B23. Phase 4, deployment and main-branch merge were not started. The development branch is [codex/phase3b-commercial-recovery](https://github.com/abdulmueezdev/leadmap/tree/codex/phase3b-commercial-recovery); the implementation milestone is [f261a9a](https://github.com/abdulmueezdev/leadmap/commit/f261a9a67dd505c74a024d5445979261d789111d).

Overture timeout root cause remains unconfirmed; the previous bounded repeat timed out twice and left no persisted records. The existing one-at-a-time audit lane remains the safe mode; concurrent execution is not claimed. The historical 30-finding credential incident and production remediation/authentication remain owner-controlled blockers.
