# Phase 3I — Commercial Validation

## Outcome

The Phase 3I sample and automated predictions were frozen, and a private blinded review packet was prepared. This phase did **not** establish commercial accuracy, positive-opportunity yield, buying intent, or production readiness: no independent reviewer has been appointed and there are no independent labels.

The study used the retained Lahore regional index. It issued no Overture request, performed no re-ingestion, and wrote no application business rows. Fifty authorized cases were rechecked against the active index and source policy before website review and scoring.

## Checkpoint and pilot controls

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Branch: `codex/phase3i-commercial-validation`
- Starting checkpoint: `a7e5b6ee85a1707dc9f82f7f1f778c74e9ce412c`
- Index: Lahore, release `2026-11-18.0`, schema `v2.0.0`, 1,995 retained records.
- Fresh storage attestation and the no-query authorization gates passed. The database identity was verified as the isolated loopback-only pilot; source policy, active release, selected-record rights, suppression ledger and storage attestation were rechecked before the study.
- The pilot remains within its original retention and deletion deadline, `2027-01-20T14:18:32.700772Z`. No retention extension or provider refresh was performed. The verified Time Machine exclusion and empty local snapshot/destination checks remain in effect.
- The application database had zero users and zero suppression entries. No user account was created; no tenant state was inferred from an empty ledger.
- Sanitized gates: [readiness status](evidence/phase3i/readiness-status.json), [enrollment status](evidence/phase3i/enrollment-status.json), and [index aggregates](evidence/phase3i/index-aggregate.json).

## Frozen sampling frame

The approved service/category/location frame is `new_website_development` / restaurants / Lahore, internal evaluation only. Selection was seeded and stratified using provider website-field status, phone-field availability and provider confidence band. Predictions and website audit outcomes were not used to select cases.

| Cohort | Enrolled | Website field unknown | Website field present | Phone field available |
| --- | ---: | ---: | ---: | ---: |
| Representative | 30 | 21 | 9 | 26 |
| Challenge | 20 | 15 | 5 | 17 |

Enrollment commitment: `d371022d4890e4a960a223a6bded07a67fcb0522e2a65ad70d59e3a46001bcf1`. The exact case manifest and source map are owner-only files in the protected, backup-excluded pilot folder; neither is in Git. The separate 20-case challenge cohort is a stratified exploratory draw. Its current selection does not prove that all eight predeclared challenge dimensions are represented; those dimensions remain to be checked through independent review.

## Website research and qualification

The runner used bounded public DNS checks and the existing SSRF-safe, robots-aware static website auditor. It made GET requests only. Per-site audit time was capped at 30 seconds and total study time at 600 seconds. Raw page bodies and raw contact values were not written to artifacts. Website field `unknown` was kept distinct from website absence.

| Measure | Result |
| --- | ---: |
| Sampled businesses with a provider URL candidate | 14 / 50 |
| Candidate URL records passing the public-DNS gate | 8 |
| Candidate URL records failing DNS resolution | 6 |
| Website audits completed | 3 |
| Website audits failed within the bounded path | 5 |
| Sampled businesses without a provider URL field | 36 |
| Pages inspected / total requests including robots checks | 14 / 64 |
| Pages disallowed by robots | 1 |
| Audit-result cases with published business email / phone / social profile observed | 1 / 2 / 3 |

Among all 1,995 retained records, 1,772 have a source-attributed phone field, 682 have a source-attributed website field, and 1,313 have website field status unknown. Provider email is not collected. Public phone or website presence is not evidence of deliverability, outreach consent, operating status, website identity, business need or buying intent. All 1,995 operating-status fields are unknown. See [website audit aggregates](evidence/phase3i/website-audit-aggregate.json).

All 50 automated predictions were `research_needed` under `qualification-v2`; therefore automated binary coverage was 0/30 representative and 0/20 challenge, and the automated abstention rate was 100% in both cohorts. The service model did not produce a qualified opportunity in this study. A missing provider URL, DNS failure, robots restriction, inaccessible page or incomplete audit was retained as unknown, not scored as proof that a business lacks a website.

The private review packet contains 50 pseudonymous cases, no cohort assignment or model prediction, and only source references to pages confirmed successful and robots-allowed. It is owner-only (`0400`) under a `0700` excluded directory and has not been shared. The packet is not a label set.

## Commercial metrics and recommendation

Conditional recall, end-to-end qualification recall, positive-reference coverage, precision and accuracy are `null` for both cohorts because the independent-reference denominators are zero. There are 0 independent labels and 0 positive reference cases. See [commercial validation results](COMMERCIAL_VALIDATION_RESULTS.md) and the machine-readable [qualification status](evidence/phase3i/qualification-status.json).

The strongest **validation hypothesis** remains new-website development for restaurants because restaurants are the largest supported category (841 records) and 600 restaurant records have an unknown provider website field. This is only a sampling hypothesis: unknown does not mean no website, and the audit/qualification result did not establish unmet need. Do not interpret these counts as a prospect list, demand, market size or sales opportunity.

## Acceptance gates

| Gate | Result | Evidence / limitation |
| --- | --- | --- |
| Approved starting checkpoint and development branch | PASS | Starting SHA recorded above. |
| Fresh storage attestation, source policy and authorization | PASS | Readiness evidence; isolated local database and backup exclusion verified. |
| Existing active Lahore index preserved | PASS | 1,995 records; no Overture request or re-ingestion. |
| Rights and suppression recheck before scoring | PASS WITH LIMIT | 50 selected source records passed rights checks; the database had zero users and zero suppression entries, so no tenant ledger existed. |
| Pre-score representative enrollment | PASS | Exactly 30 cases with the approved 21/9 website-field split; immutable checksum recorded. |
| Separate challenge cohort | PASS WITH LIMIT | 20 disjoint cases frozen before scoring; named-dimension coverage is not established. |
| Bounded website investigation | PARTIAL | 3 audits completed, 5 failed, 6 DNS failures, 36 records had no provider URL. |
| Qualification outcomes frozen | PASS | 50/50 `research_needed`; 100% automated abstention. |
| Blinded independent-review packet | PASS WITH LIMIT | Validated, filtered to successful robots-allowed sources and kept private; no reviewer appointed or labels entered. |
| Commercial recall/accuracy | NOT MEASURED | Zero independent labels and positive references; metrics are null. |
| Production readiness | NOT CLAIMED | Local time-limited study only. |

## Verification and synchronization

Verification command: `LEADMAP_EVIDENCE_PHASE=phase3i ./scripts/verify_local.sh`.

- Backend unit tests: 147 passed; Python compile check passed.
- Frontend tests: 18 passed across 7 files; lint and production build passed. The existing bundle-size notice remains (679.28 kB minified, 192.31 kB gzip).
- Migrations: fresh install and previous-revision upgrade passed with no drift; duplicate-row migration guard passed.
- Integration: 18/18 scenarios passed, including tenant isolation, suppression, cancellation, recovery, forced RLS, outage recovery and restart persistence.
- Browser: 22 synthetic screenshots, 187 network responses over 47 unique local paths, zero console or page errors; offline review flow passed.
- Focused Phase 3I tests: 7 passed, including frozen-frame matching, null-without-label metrics and robots-permitted blinded citations.
- The first full verifier attempt had one scheduling-sensitive audit/discovery overlap failure. A complete rerun passed all 18 integration scenarios without a code change.
- Current-worktree secret scans passed before and after evidence packaging. The reachable-history scan exits 1 on findings from the inherited credential incident; staged and outgoing scans and final GitHub CI are tracked in the completion handoff.

The sanitized verifier bundle is [under `evidence/phase3i/regression`](evidence/phase3i/regression). It includes synthetic test screenshots only. No private manifests, case maps, business-level records, real source URLs, contact values or screenshots exposing real businesses are included in the Phase 3I Git evidence.

## Remaining blockers

- **Independent review:** no independent reviewer has been appointed. The owner must identify a reviewer and authorize sharing the private, filtered packet through an approved restricted channel. Until then, commercial metrics stay `null`.
- **Credential history:** the full reachable-history scanner reports 1,197 redacted inherited findings. Current-worktree, staged and outgoing scans for this phase passed with no matches. The existing incident still needs the repository/security owner's remediation decision; history was not rewritten.
- **Branch protection:** GitHub reports this development branch as unprotected. Repository administration is needed to enable the agreed rules before any future merge.
- **CI record:** GitHub Actions run 50862289487 passed on the implementation commit. The latest branch run is available in [GitHub Actions](https://github.com/abdulmueezdev/leadmap/actions?query=branch%3Acodex%2Fphase3i-commercial-validation); the final report-only commit is checked before handoff.

This phase does not merge to `main`, deploy, or claim production readiness.
