# Phase 3I — Commercial Validation

## Outcome

The Phase 3I sample and automated predictions were frozen, and a private blinded review packet was prepared. This phase did **not** establish commercial accuracy, positive-opportunity yield, buying intent, or production readiness: no independent reviewer has been appointed and there are no independent labels.

The study used the retained Lahore regional index. It issued no Overture request, performed no re-ingestion, and wrote no application business rows. Fifty authorized cases were rechecked against the active index and source policy before website review and scoring.

## Checkpoint and pilot controls

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Branch: `codex/phase3i-commercial-validation`
- Starting checkpoint: `a7e5b6ee85a1707dc9f82f7f1f778c74e9ce412c`
- Independent-review checkpoint: `c8c33d56b865588e000c18bb20bf386627922c7f`.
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

The model requires a fresh completed/partial audit, `identity_current`, and an audit identity state of `verified_official` before it uses scoped website findings. The frozen study input sets `identity_current=false` and represents website association as uncertain or unavailable. The corroboration gate therefore remains closed even for successfully inspected pages. The observed abstention rate is an evidence bottleneck, not proof of low opportunity. Original predictions and thresholds remain unchanged. Proposed evidence improvements are recorded separately in the [abstention analysis](evidence/phase3i/abstention-analysis.json).

### Evidence adequacy and human-review workflow

The existing evidence is not sufficient to make determinate judgments for all four required dimensions. The owner-only case map contains business names for 50 cases, but the website audit has only three uncertain identity observations; no business is independently confirmed as currently operating; candidate provider URLs do not establish official website association; and static page checks do not establish an actual need for website-development work. The aggregate gaps are 14 provider URL candidates, 8 passing the public-DNS gate, 6 DNS failures, 3 completed audits, 5 failed audits, and 36 cases with no provider URL field. Missing evidence must remain unknown or ambiguous. See the [evidence adequacy review](evidence/phase3i/review-evidence-adequacy.json).

The local workflow is the [reviewer page](review/phase3i-reviewer.html) and [appointment form](PHASE_3I_REVIEWER_APPOINTMENT.md). It requests name or pseudonym, role, experience, project relationship, willingness, independence, owner appointment, and acceptance of local handling and retention restrictions. It shows one randomized alias at a time, records identity, operating status, website association, and service fit separately, allows an owner-supervised local-lookup request, and exports to a reviewer-selected location. It makes no background network request and uses no browser storage. The owner-side binder validates the complete submission against both pinned manifests before calculating separate cohort metrics. No reviewer labels exist; this workflow has not been used to create labels.

No further owner-supervised lookup was performed because no reviewer has been appointed and any lookup must remain within the approved local scope. The interface requests local evidence from the owner; it does not submit business information to search services or contact businesses.

The former packet used enrollment order and exposed a selection label. It was replaced by 50 random one-use aliases in an order shuffled independently from both frozen manifests. The packet contains no cohort, prediction, model, sampling, stratum, audit-status, DNS-status, or page-count fields. A separate owner-only support file holds the alias map, local business names, and citations only to successful robots-allowed pages. Both files are `0400` in the existing `0700` Time Machine-excluded pilot directory. The obsolete packet was removed after verifying the replacement. Neither file has been shared. Uneven source evidence can still suggest sample characteristics; order and non-evidence metadata are masked, but perfect blindness is not claimed. See [packet status](evidence/phase3i/review-packet-status.json).

The frozen enrollment checksum remains `d371022d4890e4a960a223a6bded07a67fcb0522e2a65ad70d59e3a46001bcf1`; the frozen prediction checksum remains `c2b7e853436e6a0ba4ffb44403a8eae5323e1288ac16bc08da38d6aaa984120c`. Both validators passed with 50 cases each, and both original manifest files remain `0400` and unchanged.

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
| Randomized cohort-blinded packet presentation | PASS WITH LIMIT | Independent random order and aliases; non-evidence metadata removed; uneven source evidence can still suggest sample characteristics. |
| Reviewer appointment and evidence adequacy | BLOCKED / PARTIAL | Local workflow prepared; current evidence does not establish operation, official site association, or actual service need for all cases. No reviewer appointed. |
| Packet sharing and independent labels | NOT STARTED | Packet remains private; no owner appointment or human review submission. |
| Commercial recall/accuracy | NOT MEASURED | Zero independent labels and positive references; metrics are null. |
| Production readiness | NOT CLAIMED | Local time-limited study only. |

## Verification and synchronization

Verification command: `LEADMAP_EVIDENCE_PHASE=phase3i ./scripts/verify_local.sh`.

- Backend unit tests: 152 passed; Python compile check passed.
- Frontend tests: 18 passed across 7 files; lint and production build passed. The existing bundle-size notice remains (679.28 kB minified, 192.31 kB gzip).
- Migrations: fresh install and previous-revision upgrade passed with no drift; duplicate-row migration guard passed.
- Integration: 18/18 scenarios passed, including tenant isolation, suppression, cancellation, recovery, forced RLS, outage recovery and restart persistence.
- Browser: 22 synthetic screenshots, 189 network responses over 47 unique local paths, zero console or page errors; offline review flow passed.
- Focused Phase 3I tests: 12 passed across enrollment immutability, randomized aliases/order, forbidden packet metadata, permitted-citation filtering, appointment gates, and both-manifest binding/rejection cases.
- This review's full local verifier passed. The reachable-history scanner still exits 1 on inherited, redacted findings; current-worktree and staged scans passed. The outgoing scan and final GitHub CI are checked before handoff.
- The first full verifier attempt had one scheduling-sensitive audit/discovery overlap failure. A complete rerun passed all 18 integration scenarios without a code change. This is not evidence that the timing failure is fixed; see the [sanitized failure timeline](evidence/phase3i/overlap-failure.json) and [audit concurrency report](AUDIT_CONCURRENCY_REPORT.md).

The sanitized verifier bundle is [under `evidence/phase3i/regression`](evidence/phase3i/regression). It includes synthetic test screenshots only. No private manifests, case maps, business-level records, real source URLs, contact values or screenshots exposing real businesses are included in the Phase 3I Git evidence.

## Remaining blockers

- **Independent review:** no independent reviewer has been appointed. The owner must appoint a real, willing reviewer and confirm the private local session before sharing either owner-only file. Until then, the packet remains private and commercial metrics stay `null`.
- **Evidence sufficiency:** current local evidence cannot independently establish current operation, official website association, or actual service need across all cases. Any additional review must use permitted owner-supervised local lookups; no external record upload or business contact is authorized.
- **Credential history:** the full reachable-history scanner reports 1,197 redacted inherited findings. Current-worktree, staged and outgoing scans for this phase passed with no matches. The existing incident still needs the repository/security owner's remediation decision; history was not rewritten.
- **Branch protection:** GitHub reports this development branch as unprotected. Repository administration is needed to enable the agreed rules before any future merge.
- **CI record:** GitHub Actions run 50862289487 passed on the implementation commit. The latest branch run is available in [GitHub Actions](https://github.com/abdulmueezdev/leadmap/actions?query=branch%3Acodex%2Fphase3i-commercial-validation); the final report-only commit is checked before handoff.

This phase does not merge to `main`, deploy, or claim production readiness.
