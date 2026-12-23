# Prospect Workflow Validation

## Synthetic application workflow

The full local verifier exercised canonical save, duplicate-save idempotency, default user-selected priority, manual stage transitions, invalid transition rejection, timezone-aware follow-up scheduling, service validation, notes, source labeling, search/filter, dashboard counts, stale-version conflict, suppression, tenant isolation, restart persistence, archive/restore/delete, and pilot cleanup. Frontend tests cover list/Kanban states and recovery after a failed optimistic update.

All 19 backend/API/worker/browser integration scenarios passed. The browser run exercised local sign-in, fixture discovery, lead detail, website evidence UI, qualification, refresh, application/frontend restart, logout/account switching and suppression. It recorded zero browser console/page errors. Its business examples are synthetic.

## Authorized real Lahore Discover workflow

The live runner used the existing authorized index only; no provider re-ingestion, website audit, public upload or business contact occurred. Ten actual Discover UI sessions requested service-aware research for Lahore restaurants. Each completed and showed 20 attributed Overture records. See [live-discovery.json](evidence/phase4d/live-discovery.json) for per-run timing arrays and sanitized state results.

The real workflow also checked that result persistence remained visible through authenticated API and after API/worker restart; cross-tenant access was denied; one tenant’s temporary suppression filtered and replenished only that tenant’s results; and active worker cancellation produced no partial results and drained the queue. The temporary test suppression was removed after verification.

Website identity remained uncertain; qualification returned `research_needed`; buying interest was not assessed; and zero independent review labels were created. The product test does not establish an actual sales opportunity or commercial accuracy.

## Timing-sensitive checks

The full verifier repeated its audit/discovery concurrency barrier three times on synthetic fixtures and recorded maximum start wait of 74.2 ms and minimum overlap of 296.1 ms. This establishes those repetitions only. A prior browser timeout was traced to obsolete assertions for dashboard labels replaced by Phase 4D; the regional test also contained a three-digit expected ID after moving to four-digit synthetic fixtures. Updating those assertions made the rerun pass. Neither finding proves that other historical flakiness is resolved.

## Test counts

| Suite | Result |
|---|---:|
| Backend unittest suite | 177 passed |
| Frontend tests | 33 passed across 12 files |
| API/worker/browser integration scenarios | 19 passed, 0 failed |
| Migration fresh install / previous-revision upgrade | Passed; head `aa21b847c30d`; schema drift none |
| Frontend lint / build | Passed |
| Offline reviewer browser flow | Passed |
| Current worktree secret scan | Passed, no matches |
| Reachable-history secret scan | Exit 1; inherited findings remain an owner incident gate |

The detailed allowlisted verifier output is under [evidence/phase4d/regression](evidence/phase4d/regression/). Synthetic ranking timing there is not represented as real-provider performance.
