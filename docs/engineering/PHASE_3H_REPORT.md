# Phase 3H — Real Product Validation

## Outcome

The existing authorized Lahore index was exercised through the LeadMap Discover
screen using the real local Overture regional index. Ten UI-submitted scans each
returned and displayed 20 persisted, source-attributed businesses. The median
request-to-20-visible time was 1.863 seconds in five fresh API/worker/browser
runs and 1.800 seconds in five warm runs. All ten runs met the 10-second target.

This is a bounded local workflow validation. It is not a commercial accuracy
result, a production-readiness claim, or an endorsement of business demand.

## Checkpoint and pilot readiness

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Branch: `codex/phase3h-product-validation`
- Starting checkpoint: `016781684aff409f76b13f7d80152e7248b9e175`
- Provider release/schema: Overture `2026-11-18.0`, `v2.0.0`
- Fresh storage attestation and complete no-query authorization preflight both
  passed before product queries. The preflight started no provider query and
  persisted zero records.
- The existing active Lahore index contained 1,995 records before and after
  testing. No provider ingestion or index refresh was performed.
- The existing 30-day authorization/retention conditions and seven-day rollback
  policy were preserved. There was no previous revision available for rollback.
- Sanitized evidence: [pilot readiness](evidence/phase3h/pilot_readiness.json).

## User-facing workflow and performance

The test launched the actual Vite frontend, FastAPI backend, Celery worker,
Redis, local PostgreSQL pilot database, and disposable local authentication.
Using the Discover UI, a disposable account selected `new_website_development`,
Lahore, and restaurants and submitted 20-result live scans. No mock-data mode,
direct database timing, or service-layer timing was used as the end-to-end
acceptance measure.

| Measurement | Five fresh API/worker/browser runs | Five warm runs |
| --- | ---: | ---: |
| 20 results persisted and displayed | 5/5 | 5/5 |
| Request to 20 visible, median | 1,863 ms | 1,800 ms |
| Request to 20 visible, range | 1,856–1,950 ms | 1,783–1,854 ms |
| API scan submission, median | 111 ms | 80 ms |
| Queue delay, median | 120 ms | 54 ms |
| Worker execution, median | 403 ms | 377 ms |
| Browser rendering after opening results, median | 164 ms | 133 ms |
| Authenticated result readback after completion, median | 79 ms | 78 ms |
| Runs at or below 10 seconds | 5/5 | 5/5 |

End-to-end timing begins when the user submits from Discover and ends when all
20 lead links are visible. Website audits are excluded. Persistence is measured
by authenticated API readback after completion; the underlying database write
transaction was not instrumented separately.

Lead details rendered website intelligence and source attribution. The source
website remained a provider candidate with uncertain official identity. A
permitted website-audit action was started from the UI, but the attempted host
failed DNS resolution; no website content was fetched and no identity was
upgraded. Qualification returned `research_needed` and displayed buying
interest as not assessed. No human reviews were created.

The completed scan and its 20 results remained available through the
authenticated API after API/worker restart and on browser reload. PostgreSQL and
Redis remained running during these application-process restarts; the database
was not restarted a second time during Phase 3H. The existing Phase 3G evidence
records database restart recovery for the active index.

## Tenant and worker safeguards

- The owning account read its lead; a second isolated account received HTTP 404
  for both the lead and scan.
- A suppression created by the first account removed that provider record from
  its next scan. The scan replenished to 20. The other account had no suppression
  entries and could discover the same provider record.
- An active worker was observed, cancellation was requested while it was
  gathering, and the scan ended cancelled with no partial records. Celery active
  and reserved work drained to zero.
- Disposable test-owned database rows and scan memberships were removed after
  testing. Aggregate verification found zero remaining test owners/rows and the
  original 1,995-row index intact.
- Live expiry or revocation was not simulated by changing the private pilot
  authorization. Existing regression coverage exercises expiry and mid-run
  revocation gates; the full suite result is recorded below.

## Aggregate availability and commercial sampling proposal

The aggregate-only query includes no business-level rows, names, URLs, contact
values, or identifiers. Across 1,995 indexed records, 682 have a website field
with field-level provenance, 1,313 have unknown website status, 1,772 have a
phone field with provenance, 636 have both website and phone fields, and 177
have neither. Email is not collected, contact consent is not inferred, and all
1,995 operating statuses are unknown. A website field or candidate is not proof
that it is the official site; an unknown field is not proof of absence.

| Supported category | Eligible records | Website field present | Website unknown | Phone field present |
| --- | ---: | ---: | ---: | ---: |
| Restaurants | 841 | 241 | 600 | 730 |
| Beauty salons | 309 | 99 | 210 | 279 |
| Real estate agencies | 274 | 144 | 130 | 258 |
| Cafes | 189 | 60 | 129 | 151 |
| Gyms | 151 | 47 | 104 | 135 |
| Auto repair | 116 | 40 | 76 | 110 |
| Dentists | 105 | 46 | 59 | 100 |
| Electricians | 8 | 3 | 5 | 7 |
| Plumbers | 2 | 2 | 0 | 2 |
| Roofers | 0 | 0 | 0 | 0 |

The strongest initial test hypothesis is `new_website_development` for
restaurants: restaurants are the largest supported category (841), with 600
unknown website statuses and 241 records with website fields available for
assessment. Those counts establish a reviewable pool, not unmet need, demand,
or buying intent. The test did not establish that any listed business lacks a
website or is operating.

**Enrollment and scoring are blocked pending owner approval of the frame.** The
proposed frame is approximately 30 representative restaurants stratified by
provider website status/confidence and phone-field presence, plus 15–20
challenge restaurants selected to exercise uncertain website association and
missing or sparse provider fields. Reviewers must first confirm current business
eligibility and independently assess evidence. The service hypothesis, strata,
eligibility rules, and challenge oversampling must be approved before selection.
After approval, freeze the enrollment and prediction manifest before any
independent labels are collected or scores are calculated. No manifest, labels,
or commercial score were created in Phase 3H.

See the [aggregate evidence](evidence/phase3h/index_aggregate.json) and the
[validation protocol and observations](REAL_PRODUCT_VALIDATION.md).

## Acceptance gates

| Gate | Result | Evidence / limitation |
| --- | --- | --- |
| Correct checkpoint and branch | PASS | Exact starting SHA recorded above. |
| Fresh storage and no-query authorization preflight | PASS | Sanitized readiness evidence; no query from preflight. |
| Preserve index and pilot policy | PASS | No re-ingestion; index remains at 1,995; test rows cleaned. |
| Discover UI, real provider-backed local data, 20 results | PASS | 10/10 live scans persisted and displayed 20 attributed results. |
| 10-second end-to-end target | PASS | 10/10 runs; fresh median 1.863 s, warm median 1.800 s. |
| Lead detail, website intelligence, provenance | PASS WITH LIMIT | Provider candidate shown with uncertain identity; attribution visible. |
| Website investigation | PARTIAL | UI request ran but DNS failed; no page content or verified identity. |
| Qualification | PASS WITH LIMIT | `research_needed`; buying interest not assessed; no labels or qualified opportunities. |
| Tenant isolation, suppression, replenishment | PASS | Cross-tenant reads denied; tenant-specific suppression behavior observed. |
| Active worker cancellation and queue cleanup | PASS | Cancelled with zero partial rows and zero active/reserved tasks. |
| Restart persistence | PASS WITH LIMIT | API/worker restart and UI reload passed; PostgreSQL/Redis were not restarted in this phase. |
| Live authorization expiry/revocation | NOT MUTATED | Regression coverage only; private authorization preserved. |
| Commercial frame approval and scoring | BLOCKED | Owner approval required; no enrollment or scoring performed. |
| Production readiness | NOT CLAIMED | Local time-limited pilot; inherited credential incident remains unresolved. |

## Verification, security, and synchronization

The full local verifier passed with exit code 0. It reported 140 backend tests,
18 frontend tests across seven files, frontend lint and build, fresh and upgrade
migrations with no drift, duplicate-row guard, all 18 integration scenarios,
and 22 synthetic-fixture browser screenshots across 47 unique paths with zero
browser console/page errors. The existing JavaScript bundle-size advisory
remains (679.28 kB minified, 192.31 kB gzip); it did not fail the build.

The current-worktree and staged secret scans passed. The reachable-history scan
still exits 1 with 1,197 redacted path/line/category findings from the inherited
credential incident. These are scanner findings, not proof of current
credentials, and are not part of the new Phase 3H files. The Phase 3H branch was
absent before publication; a fresh fetch confirmed that the remote Phase 3G
checkpoint matched the requested starting SHA. Remote branch protection was
observed disabled. The final commit SHA, push command/exit code, post-push
remote comparison, outgoing scan, and commit-specific GitHub Actions URL are
included in the completion handoff. The inherited credential incident and
branch protection remain unresolved. No merge to `main` or deployment is
included in this work.

### Final engineering handoff

The detailed post-push synchronization result and final Actions run are
provided with the completion handoff for this report.
