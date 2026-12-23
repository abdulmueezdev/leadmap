# Phase 4C — Intelligent Opportunity Discovery and Prioritization

**Status: Partial.** The deterministic research-priority engine, pre-cap regional ordering, service guidance, result filters, pagination, and lead-detail summary are implemented. Focused tests and the complete local synthetic verifier pass. Real Lahore validation and five fresh plus five warm end-to-end timing runs remain blocked because the current runtime fails the pilot's storage and database preflight. GitHub push and CI are not yet verified. No real pilot query was run in this phase.

## Checkpoint and scope

- Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: `codex/phase4c-opportunity-intelligence`
- Verified base: `d8587a778714c0835fc93e2f771e58f255e0da32` on `codex/phase4b-real-product-validation`
- Phase 3I frozen study and predictions were not changed.
- The existing Lahore index was not re-ingested, read for live validation, or otherwise modified.
- The existing January 20, 2027 pilot expiry and seven-day rollback policy were not extended or changed.
- No business was contacted; no record was sent to an external service.

## Implementation

`backend/app/services/opportunity_research.py` defines the nine existing services, their research signals, evidence needs, uncertainty, conflicts, next actions, and the current qualification rule boundary. It returns readable research states without a numeric score or probability. Category is a relevance cue only for the existing booking and ordering guidance; other web services remain category-neutral. The supported Overture `coffee_shop` category is included under the cafes research cue. Missing URLs and failed audits never count as website absence or service demand.

Regional opportunity scans evaluate the bounded, permitted category set before applying the requested 10 or 20 result limit. The existing keyset query, 256-row pages, 100,000-candidate hard bound, record-integrity checks, source-rights filter, tenant suppression, deduplication, authorization rechecks, expiry checks, and cancellation checks remain in the path. Normal non-opportunity searches retain their prior early-stop behavior. If the hard candidate bound is exceeded, the scan fails closed without returning a partial ranking.

The Discover results now separate research priority from the unchanged qualification status. Users can filter by research priority, qualification, and website evidence; sort by evidence freshness, business name, or category; and page through ten displayed results at a time. Lead details repeat the service research summary beside the existing qualification, website investigation, and bounded audit workflows. Raw evidence IDs are not rendered in the candidate interface. Source attribution remains visible.

## Current pilot preflight

The latest no-query preflight is recorded in [current-preflight.json](evidence/phase4c/current-preflight.json). Owner authorization and source policy were verified. The current process could not verify FileVault or that the retained pilot directories share the encrypted data volume; the pilot's admin and restricted-writer database connections were not configured in this runtime. The full preflight therefore failed closed. It started no provider query and persisted zero records.

Because this required gate did not pass, no live index query, real-data Discover session, restart recovery check, real-result cancellation run, or 5+5 timing experiment was performed. The 10/10 under-ten-second measurements in the Phase 4B report are historical baseline evidence and are not Phase 4C acceptance results.

## Synthetic performance evidence

The complete verifier's regional-search microbenchmark used synthetic rows only: 25 temporary fixture rows, 20 results requested and returned, two fixture suppressions per run, and zero remote Overture requests. Five fresh Python processes had a median total process-plus-search time of 0.71774 seconds (maximum 0.72523 seconds); the measured index search median was 0.10281 seconds (maximum 0.10321 seconds). Five runs in one warm process had a median index search of 0.00681 seconds (maximum 0.10303 seconds). These timings cover the bounded service call and synthetic in-process index only. They do not measure HTTP/API queueing, worker execution, database persistence, browser rendering, a cold hardware cache, or the Lahore pilot, and they cannot establish the 10-second product target.

## Website DNS investigation

The sanitized Phase 4B report records one `dns_failure`, with no page content fetched and no identity or qualification promotion. The current safety classifier distinguishes a no-address/name response (`dns_failure`), temporary resolver errors, DNS timeout, resolver failure, and a local network path error. The sanitized prior result does not include the resolver error number or a separate resolver-health probe, so it cannot distinguish a negative domain answer from a local resolver condition with confidence. The website audit was not repeated. The UI does not offer an automatic retry for this `dns_failure`; transient resolver/network errors remain bounded, explicit user retries under the existing request safeguards.

No successful website audit or live connectivity-failure observation is claimed. An authorized owner-supervised lookup can use existing local workflows after the pilot runtime gate is restored; do not contact the business or repeat the same failed audit without new evidence or a changed condition.

## Verification and acceptance

| Gate | Status | Evidence |
| --- | --- | --- |
| Service guidance and deterministic synthetic rules | Passed | 9 focused backend tests |
| Ranking before the result cap | Passed | Synthetic regional-search test ranks two eligible rows before a limit of one |
| Discover and lead-detail priority, filters, pagination, attribution, and readable identifiers | Passed | 6 focused frontend tests across Discover and lead detail |
| Qualification thresholds and model | Preserved | `qualification.py` and existing qualification tests were not changed |
| Full local verifier | Passed | 166 backend tests; 29 frontend tests across 11 files; all migrations and duplicate guard; 18 integration scenarios; browser flow; build, lint, Python compile, and evidence packaging |
| Browser runtime errors | Passed | 172 recorded HTTP requests; 0 console errors; 0 page errors; synthetic accounts and records |
| Synthetic regional-search benchmark | Passed | 5 fresh processes and 5 warm runs; measurements and scope above, not end-to-end product timing |
| Current-tree secret scan | Passed | Clean before and after sanitized evidence packaging |
| Reachable-history secret scan | Blocked | 1,197 inherited redacted findings remain an owner-controlled historical incident gate |
| Current no-query storage and database preflight | Blocked | FileVault/same-volume facts unverified; local database connections not configured |
| Real Lahore results and 5 fresh + 5 warm end-to-end timings | Blocked | Must wait for a passing host preflight |
| GitHub synchronization and CI | Passed for the verified code checkpoint | Commit `a4e1013f10b6f84fd0094608060cb534bb49d13d` was pushed without force; a fresh fetch and GitHub branch record matched that SHA; Actions run [#28](https://github.com/abdulmueezdev/leadmap/actions/runs/50944741200) passed |

The exact owner action to unblock real validation is to make the existing pilot PostgreSQL admin and restricted-writer connections available through private runtime configuration and run the no-query preflight in the approved macOS environment where FileVault and the encrypted, same-volume pilot storage are verifiable. Do not send credentials in chat. The Phase 3I commercial study remains deferred; the historical credential incident and branch-protection requirements remain owner-controlled blockers.

## GitHub synchronization and CI

Repository: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap). Development branch: [codex/phase4c-opportunity-intelligence](https://github.com/abdulmueezdev/leadmap/tree/codex/phase4c-opportunity-intelligence). The verified implementation checkpoint is `a4e1013f10b6f84fd0094608060cb534bb49d13d`, pushed with `git push -u origin codex/phase4c-opportunity-intelligence` (exit code 0). A subsequent fetch and GitHub branch lookup confirmed the same local and remote SHA. GitHub Actions run [#28](https://github.com/abdulmueezdev/leadmap/actions/runs/50944741200) passed on that checkpoint. No merge to `main` or deployment was performed.

The current-tree, staged-index, and outgoing-commit secret scans passed. The reachable-history scan still reports the inherited 1,197 redacted findings noted above; no new outgoing blob matched the scanner.

## Limitations

Research priority is a deterministic triage heuristic over permitted provider fields and current saved research state. It does not measure unmet demand, sales probability, buying intent, actual service fit, or independent commercial accuracy. Real result quality and Phase 4C end-to-end latency remain unverified until the pilot gate passes.
