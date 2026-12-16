# Phase 2B Live Website Retest

## Two separate cohorts

The Phase 2 original twelve and the Phase 2B validation cohort are reported separately. The original cohort was directly re-run through `inspect_website` with strict TLS and robots checks, but was not persisted: the sanitized starting evidence had removed the original database/audit IDs and the temporary Phase 2 database and logs were unavailable. Its row-by-row results are in the [failure matrix](LIVE_AUDIT_FAILURE_MATRIX.md) and [sanitized retest evidence](evidence/phase2b/original-live-retest.json).

The Phase 2B validation cohort used Overture Places release `2026-11-18.0`. Selection was pinned and stable by provider order. Twenty-two candidates received an access preflight; fourteen were eligible (seven Manchester plumbers and seven Manchester roofers), while eight were ineligible for DNS, response-size, robots-content or TLS reasons. The two Lahore strata had no eligible provider websites. Twelve eligible Manchester businesses were selected before audit analysis; no site was selected based on analyzer results. This is a regional limitation, not a representative international sample.

## Results

| Cohort | Audits/sites | Completed | Partial | Failed/restricted | Persistence |
| --- | ---: | ---: | ---: | ---: | --- |
| Original Phase 2 twelve, direct retest | 12 | 2 | 1 | 9 | Direct analyzer results only; not persisted, and cannot be joined to original database rows |
| Phase 2B validation | 12 | 9 | 3 | 0 | All 12 audit outcomes were persisted and survived worker/API restart checks |

The original retest's nine non-completions comprise five repeat DNS failures, one remote TLS handshake failure, one static client-rendered shell, one robots HTTP 403 unavailable response, one HTTP 200 HTML response in place of robots text, and one explicit robots disallow. Two prior HTTP 301 robots failures now completed after redirects were followed and each destination was revalidated. The explicit restriction stayed restricted.

The new cohort's three partial records were:

- One `page_inspection_incomplete`: a discovered page returned HTTP 200 but exceeded the one-megabyte inspection limit. The other observations were retained.
- Two `static_markup_incomplete`: the pages returned successful static HTTP responses, but the pages appeared to depend on client-side rendering. Static-only findings were retained and marked partial; no browser fallback ran.

There were no `running`, `poll_failed`, `not_queued`, or worker-persistence-error records in the final cohort. Four missing-website checks returned HTTP 409 and created no audits. These remain unknown-website outcomes, not evidence that the businesses have no website.

## Persistence and interface verification

The live API/worker path persisted the 12 validation records, their findings, and the concurrent Overture scan; membership and audit state were checked after process restart. The browser-level E2E flow passed with synthetic fixture data, including completed audit evidence, robots restriction, retry, account switching and refresh. Its 13 screenshots are explicitly synthetic. The live validation records were **not** individually opened in the browser UI during this run; therefore the interface gate is partial even though API persistence and fixture-based browser flows passed.

## Remaining target gap

The directive's target was ten completed supported audits from twelve selected eligible sites. The result was nine. The remaining partials have concrete, distinct causes above; they must not be counted as complete or replaced after observing analyzer outcomes. A future cohort should add eligible locations/niches before selection and preserve the same predeclared eligibility and completion denominator.

## Subsequent live-run status

A later `run_real_overture_pilot.sh` recheck after the static analyzer corrections timed out during the Overture phase after its one configured retry. It exited 1 before producing a new website cohort; it did not change or replace the prior successful cohort artifact. The worker log showed no duplicate-key or audit-persistence error. The deterministic full runner subsequently passed on the final code, but it intentionally did not repeat the external Overture request. See [the bounded live recheck record](evidence/phase2b/live-overture-recheck.txt).
