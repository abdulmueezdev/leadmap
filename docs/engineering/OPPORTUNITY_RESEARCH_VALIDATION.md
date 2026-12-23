# Opportunity Research Validation

## Synthetic engineering coverage

Focused backend tests cover all nine service definitions; category relevance; missing website handling; unverified URLs; unknown operating state; conflicting investigation; stale evidence; DNS audit failure; deterministic tie-breaking; result-limit ordering; unknown-service rejection; and separation from qualification. The regional search test gives a synthetic provider page in stable provider-ID order, requests one result, and verifies that the website-candidate row is selected only after both eligible rows were evaluated.

The focused Discover and lead-detail tests verify readable priority and qualification labels, evidence and attribution presentation, hidden backend IDs, priority and URL filters, qualification filtering, ten-row pagination, and that ordinary scans do not request opportunity results. Synthetic records and test assertions are software regression evidence only. They are not commercial accuracy or real-business validation.

Focused results: 9 backend and 6 frontend tests passed. The complete local verifier passed with 166 backend tests, 29 frontend tests across 11 files, clean migration and duplicate-guard checks, 18 integration scenarios, a successful synthetic browser flow, frontend lint/build, Python compilation, and sanitized evidence packaging. Browser evidence records 172 HTTP requests with zero console errors and zero page errors. See the sanitized [regression evidence](evidence/phase4c/regression/).

The fixture-only regional-search benchmark ran five fresh Python processes and five runs in one warm process. It returned 20 of 20 requested synthetic rows per run with two synthetic suppressions per run and no remote Overture requests. Fresh process-plus-search median was 0.71774 seconds (maximum 0.72523); index-search median was 0.10281 seconds (maximum 0.10321); warm index-search median was 0.00681 seconds (maximum 0.10303). These are service/index microbenchmarks and do not measure user-facing API, queue, worker, persistence, or browser latency.

## Current real-data gate

The current no-query preflight confirms owner authorization and source policy but fails storage and database readiness. The active host facts available to this run do not establish FileVault status or that the pilot's retained directories share the encrypted internal data volume. The admin and restricted-writer PostgreSQL connections are not configured in this runtime. The check returned `real_ingestion_ready=false`, `query_started=false`, and `records_persisted=0`.

Accordingly, no real index scan, actual Discover/API/worker run, restart recovery, real-result cancellation, result persistence check, website audit, or Phase 4C latency measurement was performed. The Phase 4B ten-run results are prior baseline evidence, not a substitute for Phase 4C measurements. Once the approved host runtime and database connections are available, refresh the storage attestation, pass the complete no-query preflight, then perform the 5 fresh-session and 5 warm-session UI/API/worker runs against the existing index only.

## DNS failure investigation

The Phase 4B sanitized record reports one `dns_failure`; no business page was fetched and identity/qualification stayed unchanged. In the current classifier, `dns_failure` represents a no-address/name-not-found resolver result; separate results cover temporary resolver failure, timeout, resolver exception, and local network unavailability. The sanitized result does not retain a distinct resolver code or current local-resolver diagnostic, so it cannot determine whether the historical failure was a negative domain answer or a resolver/environment issue. Repeating the same live audit was intentionally avoided. No current successful website audit or real connectivity-failure case is claimed.

## Outstanding evidence and blockers

- Current host storage attestation and complete no-query preflight.
- Real-data UI/API/worker behavior, five fresh and five warm timings, restart/cancellation/persistence checks.
- Reachable-history secret findings: 1,197 inherited redacted findings; the current-tree secret scan passed.
- The implementation checkpoint was pushed without force to the Phase 4C branch; local and remote both matched `a4e1013f10b6f84fd0094608060cb534bb49d13d`, and GitHub Actions run [#28](https://github.com/abdulmueezdev/leadmap/actions/runs/50944741200) passed. Current-tree, staged, and outgoing secret scans passed; the inherited reachable-history findings remain unresolved.
- Independent commercial reference evidence remains deferred under Phase 3I; no reviewer or labels were created.
