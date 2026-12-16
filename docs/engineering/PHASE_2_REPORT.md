# LeadMap Phase 2 Report

## Decision summary

Phase 2 adds a modular static website intelligence pipeline on the existing Overture discovery and Celery foundation. It persists page observations, findings, public contact channels, analyzer states and deterministic evidence-linked recommendations. Manual URL association remains a candidate until page identity evidence corroborates it. Missing provider websites remain unknown.

The local implementation and full regression suite pass. The real live website pilot is **partial**: 12 sites were selected, 11 audits stopped at DNS/robots/TLS checks, and one returned a partial homepage audit. Six real records with missing websites returned HTTP 409 without creating audits. Two public pages were manually checked; that review found a static-shell false negative, now corrected to unknown when relevant markup cannot be observed. Browser-based analysis and automated website resolution are unavailable. Production remains blocked by the open credential incident and owner-controlled verification gates.

This report records local development only. No push or deployment was performed. The starting checkpoint was `a75160fe4637bbdea18cc9b4b54ade874fd260a4`; the branch is `codex/phase2-website-intelligence`.

## Implementation

- Added migration `4c6a82d91f30_website_intelligence` for website association and audit, page, finding, contact and recommendation tables. Child rows use composite tenant/audit/place keys and forced RLS policies. Fresh install, upgrade fixture and duplicate-row guard were exercised.
- Added `backend/app/services/website_intelligence/` modules for public URL/identity handling, SSRF-safe bounded HTTP, robots/redirect/TLS/DNS checks, HTML parsing, independent analyzers, recommendations, queue control and orchestration.
- Added manual website association and create/list/get/cancel audit API routes, audit history, progress, worker recovery and audit filters in the leads list.
- Added a lead-detail panel for website status, audit progress/history, evidence, contacts, technologies and recommendations.
- Added static shell detection so missing headings/features in sparse script-driven HTML remain unknown. No recommendations are generated when identity is uncertain.
- Added an allowlisted evidence packager. It removes business names, contact values, IDs, auth details and raw logs. Real pilot hosts/paths and coarse observations are retained; browser screenshots are from local synthetic fixtures.

### Implemented analyzers

Availability; identity corroboration; same-site page discovery; static mobile markup indicators; HTTP/HTML performance indicators; technical SEO markup; business capabilities; public contact extraction; technology signatures; evidence-linked deterministic service recommendations.

### Unavailable or partial capabilities

No authorized website search provider is configured. Browser analysis remains disabled until browser networking/subresources, internal services, credentials and local files can be isolated. Therefore there is no rendered mobile overflow/readability audit, browser performance timing, total resource-transfer measurement, LCP/CLS or Lighthouse score. Static markup does not fetch external assets. Raw network bytes and DuckDB allocator use are not directly measured.

## Verification

Exact command: [sanitized command](evidence/phase2/exact-command.txt).

- Fresh migrations and no schema drift: PASS.
- Upgrade from `8cf9868b468c` to `4c6a82d91f30` with legacy rows preserved: PASS.
- Duplicate legacy guard preserved rows and prior revision: PASS.
- Backend unit tests: 43 passed.
- Frontend tests: 18 passed across 7 files; lint and build passed.
- Browser build output: 647.65 kB JavaScript / 183.65 kB gzip. Vite reports a chunk-size advisory above 500 kB.
- Integration/browser: 14 scenarios passed, 0 failed. Browser network evidence contains 46 requests, 28 unique responses, 0 console errors and 0 page errors; screenshots use local synthetic fixtures.
- Current worktree secret scan: PASS. Reachable Git history still has 30 redacted candidate findings; owner review/rotation remains open.
- Real Overture and website pilot: detailed in [the pilot report](WEBSITE_AUDIT_PILOT.md).
- Resource measurements and limits: detailed in [resource benchmarks](RESOURCE_BENCHMARKS.md).

## Acceptance gates

| Gate | Status | Evidence/limit |
| --- | --- | --- |
| W01 Previous baseline preserved | PASS | All previous local test and integration paths remained green; live Overture repeat remained idempotent. |
| W02 Website identity resolution | PARTIAL | Manual candidate association and name/location/phone corroboration exist; no authorized automated resolver is configured and sparse rendered identity remains uncertain. |
| W03 Safe network inspection | PARTIAL | SSRF/DNS pinning, redirect, TLS, robots, byte/time and rate/concurrency controls are tested. Browser subresource isolation is unavailable and browser analysis is disabled. |
| W04 Website availability analysis | PARTIAL | Actual outcomes are categorized and timestamped; 11 of 12 live sample requests stopped at DNS/robots/TLS checks. A temporary/access outcome is not called permanent failure. |
| W05 Page discovery | PARTIAL | Same-site discovery is bounded to five pages; one live page returned HTML, most sample domains stopped before retrieval. |
| W06 Mobile usability analysis | PARTIAL | Viewport/fixed-width static indicators exist. Rendered overflow, readability and interaction checks need isolated browser execution. |
| W07 Performance analysis | PARTIAL | HTTP response time/HTML size/resource references are real measurements; no browser timing, LCP/CLS, Lighthouse or field data. |
| W08 Technical SEO analysis | PARTIAL | Real markup checks and fixtures exist; only one live page returned analyzable HTML, and static-shell omissions are unknown. |
| W09 Business capability detection | PARTIAL | Static link/form/menu/booking detection is tested; manual review exposed dynamic content, now treated as unknown when static markup is sparse. |
| W10 Evidence-based technology detection | PARTIAL | Supported public signatures and unknown status are implemented; the live accessible page exposed no supported signature. |
| W11 Public business contact discovery | PARTIAL | Source-page provenance, normalization and tests exist; the live crawler obtained no contact page bodies in this sample. |
| W12 Persistent structured audit evidence | PASS | Migration, audit/page/finding/contact/recommendation persistence, partial status, restart and tenant checks passed. |
| W13 Explainable opportunity recommendations | PARTIAL | Deterministic recommendations reference finding IDs and are fixture-tested; live recommendation was correctly withheld because identity stayed uncertain. |
| W14 Audit history and re-auditing | PASS | Predecessor references, history retrieval and repeated audit paths passed. |
| W15 Worker reliability and cancellation | PASS | Progress/cancellation, killed-worker redelivery and terminal persistence passed. |
| W16 Tenant isolation | PASS | Composite tenant relationships, forced RLS and cross-tenant API/database checks passed locally. |
| W17 Frontend audit workflow | PASS | Browser flow covered association, audit progress, evidence, refresh and tenant switch; 0 console/page errors. |
| W18 Real website pilot | PARTIAL | Twelve provider URLs were attempted; one was partial and eleven were blocked by request failures. Six real unknown-website records returned 409 with no audit. No representative success/accuracy rate is claimed. |
| W19 Manual accuracy validation | PARTIAL | Two public pages were checked; the static shell false negative was corrected to unknown, but this is a small sample and exact provider-name match remains partly redacted. |
| W20 Resource/concurrency measurements | PARTIAL | Sequential cold/warm-ish scan time, whole-worker RSS/CPU and query-end temp bytes were measured. Raw network bytes, allocator usage, temp peak and concurrent discovery scans remain unmeasured. |
| W21 Data governance | PASS | Overture provenance/licensing and provider analysis policy remain enforced; website evidence is separate, minimized, tenant-scoped and retained with configured limits. |
| W22 Security regression verification | PARTIAL | SSRF/security fixtures and worktree scan passed. Historical candidates and production identity/credential verification remain open owner gates. |
| W23 Full regression suite | PASS | 43 backend tests, 18 frontend tests, 14 integration/browser scenarios and migration checks passed. |
| W24 Documentation and reproducibility | PASS | Six Phase 2 documents, API/data-policy/current architecture/README/security updates, exact runner and sanitized evidence included. |
| W25 Owner-controlled production security gates | BLOCKED | Credential exposure review/rotation and live Supabase/deployment verification remain outstanding. No production access was used. |

## Remaining work and operating constraints

1. Keep production blocked until the owner privately classifies/revokes real historical credentials, replaces dependent configuration and verifies provider logs. No credential values belong in this repository.
2. Establish the approved isolated browser environment before enabling rendered analysis.
3. Review whether robots/access failure policy should accept safe same-origin robots redirects; current behavior fails closed.
4. Run concurrent scan/audit benchmarks under an enforced memory limit, measure direct DuckDB allocator and temporary-disk high-water values, and measure network transfer at the transport layer.
5. Expand manual accuracy review beyond two pages and test more JS shells, subdomains and identity edge cases.
6. Reassess default retention and process-memory requirements on the intended hosting environment.

## Review artifacts

- [Sanitized verification bundle](evidence/phase2/)
- [Website pilot and accuracy checklist](WEBSITE_AUDIT_PILOT.md)
- [Resource benchmark](RESOURCE_BENCHMARKS.md)
- [Architecture](WEBSITE_INTELLIGENCE_ARCHITECTURE.md)
- [Analyzer reference](ANALYZER_REFERENCE.md)
- [Evidence model](EVIDENCE_MODEL.md)
- [Credential incident status](SECURITY_INCIDENT.md)

The final local commit and review patch are supplied with the handoff. The workspace is not pushed or deployed.
