# Phase 2B Live Website Audit Failure Matrix

## Reconciliation limits

The Phase 2 verification package retained 12 site-level outcomes and public URLs, but had already removed the original lead IDs, business names, provider row IDs, audit IDs, full exception messages and per-audit worker logs. The repair checkout contained no original database. The Phase 2B direct retest therefore cannot be matched to the original persisted rows. In this matrix, the original error is the sanitized stored code/status; the new result is a direct, non-persisted `inspect_website` retest. It is not an exact database reconciliation. Provider provenance is recorded only as Overture in the pilot summary; the row-level provenance values were redacted.

No raw contact values or private identifiers are reproduced here. Analyzer names use the stable status fields from the retest evidence. **Core-only** means website resolution and availability ran; retrieval, page discovery and all later analyzers were skipped after the fail-closed access error. **Static pipeline** means the supported non-browser analyzers ran. Browser analysis was disabled for all rows.

| # | Original public host | Original outcome and recorded evidence | Phase 2B retest | Network / access evidence | Analyzer coverage and duration |
| ---: | --- | --- | --- | --- | --- |
| 1 | `www.dentologychorlton.co.uk` | Failed; `availability.access_blocked`, HTTP 301 | Completed; 40,692 ms; identity remained candidate-uncertain | Public IPv4 pinned; robots HTTP 200 allowed after three redirects; five HTML pages HTTP 200; TLS verified on HTTPS requests | Static pipeline; 12 analyzer groups attempted; browser disabled; recommendation withheld because identity was uncertain |
| 2 | `www.foggwhittinghamandcasserley.com` | Failed; `availability.dns_failure`; no HTTP response | Failed; `dns_failure`; 303 ms | Both host Python 3.9 and project Python 3.11 returned resolver `gaierror` (errno 8); no public address was resolved, so TLS/robots/page requests did not run | Core-only; downstream analyzers skipped |
| 3 | `mostondentalsurgery.co.uk` | Failed; `availability.certificate_error`; no HTTP response | Failed; `tls_handshake_failure`; 454 ms | Host and project Python resolved one public IPv4 address. TLS negotiation ended with a remote server alert (`internal_error`); no certificate bypass was attempted | Core-only; downstream analyzers skipped |
| 4 | `www.joyfulortho.co.uk` | Failed; `availability.access_blocked`, HTTP 301 | Completed; 12,510 ms; identity remained candidate-uncertain | Public IPv4 pinned; robots HTTP 200 allowed after one redirect; five HTML pages HTTP 200; TLS verified on HTTPS requests | Static pipeline; browser disabled; recommendation withheld because identity was uncertain |
| 5 | `haldiloungespicegrill.com` | Failed; `availability.dns_failure`; no HTTP response | Failed; `dns_failure`; 182 ms | Host and project Python returned resolver `gaierror` (errno 8); no public address was resolved | Core-only; downstream analyzers skipped |
| 6 | `www.dixyoxfordroad.com` | Partial; HTTP 200 / `availability.http_response.success` | Partial; `static_markup_incomplete`; 1,695 ms | Public IPv4 pinned; robots HTTP 200 allowed; TLS verified; one HTTP 200 HTML response of 9,344 bytes | Static analyzers ran on the one-page client-rendered shell. Page discovery, mobile, SEO, conversion/contact and supported-static statuses were marked partial; browser remained disabled |
| 7 | `www.woknmaki.co.uk` | Failed; `availability.access_blocked`, HTTP 403 | Failed; `robots_unavailable`; HTTP 403; 158 ms | Robots endpoint was reachable but returned 403. This is unavailable access under LeadMap's fail-closed policy, not an explicit `Disallow` directive | Core-only; downstream analyzers skipped; no bypass offered |
| 8 | `zumustreet.co.uk` | Failed; `availability.dns_failure`; no HTTP response | Failed; `dns_failure`; 4 ms | Host and project Python returned resolver `gaierror` (errno 8); no public address was resolved | Core-only; downstream analyzers skipped |
| 9 | `www.punjabdentalprofessionals.com` | Failed; `availability.dns_failure`; no HTTP response | Failed; `dns_failure`; 164 ms | Host and project Python returned resolver `gaierror` (errno 8); no public address was resolved | Core-only; downstream analyzers skipped |
| 10 | `www.idealsmile.pk` | Failed; `availability.dns_failure`; no HTTP response | Failed; `dns_failure`; 3 ms | Host and project Python returned resolver `gaierror` (errno 8); no public address was resolved | Core-only; downstream analyzers skipped |
| 11 | `www.confidental.com.pk` | Failed; `availability.access_blocked`, HTTP 301 | Failed; `robots_invalid_content_type`; robots HTTP 200; 3,007 ms | Robots redirect was followed and revalidated; final response was HTTP 200 but `text/html`, not a valid robots representation. Fail-closed; not classified as explicit disallow | Core-only; downstream analyzers skipped |
| 12 | `www.threads.net` | Failed; `availability.access_blocked`, HTTP 301 | Failed; `robots_disallowed`; robots HTTP 200; 821 ms | Redirect to the current host was followed and revalidated; the final robots policy explicitly disallowed this path | Core-only; downstream analyzers skipped; restriction respected |

## Root-cause classification

- **Application defects fixed:** robots redirects were previously treated as access blocks instead of being followed and validated; the TLS client used a project Python trust configuration missing a usable system CA bundle; duplicate `(finding_code, source_url)` findings on separate inspected pages could violate the audit uniqueness constraint and leave a job running; persistence exceptions had no terminal-state recovery. The concurrent runner also attempted to fill the queue before awaiting work, which produced avoidable 429s.
- **External resolver state:** five original hosts consistently failed DNS in both Python contexts. No application code can safely manufacture a public address for an unresolved host.
- **External TLS failure:** the Moston host resolved publicly, but its TLS handshake was rejected by the remote endpoint. Strict verification remained enabled.
- **External access policies:** one robots endpoint returned 403 unavailable, one returned HTML instead of robots text, and one explicitly disallowed inspection. These remain fail-closed.
- **Static-analysis limitation:** Dixy's reachable page was a client-rendered shell. No unsafe browser fallback was introduced.
- **Response bound:** one new-cohort page exceeded the configured one-megabyte HTML cap during an in-scope page inspection; its useful partial evidence was retained and the audit was not called complete.

## Evidence files

- [Sanitized original-cohort direct retest](evidence/phase2b/original-live-retest.json)
- [Sanitized persisted validation cohort](evidence/phase2b/website-audit-pilot.json)
- [Host and project-runtime network probes](evidence/phase2b/host-runtime-preflight.json)
- [Phase 2B integration results](evidence/phase2b/integration-results.json)

## Phase 2C historical readback

The original twelve and the twelve validation audits were matched to database snapshots, saved API receipts and worker task records. One early shell result has no recorded failure stage. The reconciliation preserves that gap. See [historical readback](evidence/phase2c/historical-readback.json).

| Phase 2B partial | Required check affected | Cause and repair | Evidence retained |
| --- | --- | --- | --- |
| Slot 1, Lacey | Page selection and static scope | A boiler service PDF was selected from HTML links and exceeded the byte cap. Three HTML pages also triggered the old application-root heuristic despite thousands of visible characters. Exclude known non-HTML documents and check material static content under the root. | The previous audit retained its successful HTML and an explicit failed page. The frontend now distinguishes partial audits and candidate scope. |
| Slot 9, Gas Safety Manchester | Static scope, including SEO and mobile | Five HTML pages had readable business content and navigable links under an application mount. The old heuristic classified the mount as incomplete. | Earlier findings survived, with some absence observations suppressed as unknown. The retry checks the same candidate under the frozen profile. |
| Slot 12, Adept Roofing | Static scope, including SEO and mobile | Five HTML pages also contained a mount and substantial static content. Disabled external rendering was expected. The initial static-scope classification was the defect. | The retained observations and page receipts are available in the historical evidence. |

The [partial-audit diagnostic observations](evidence/phase2c/historical-partial-diagnostics.json) record exact page counts, text sizes, parser status and whether the old rule marked them incomplete. The Phase 2C live run preserves each pinned lead and records failed pages, access decisions and terminal status. The first run timed out with a queued task after two completions. See [initial overlap attempt](evidence/phase2c/pinned/initial-overlap-attempt.json) and [serial receipt](evidence/phase2c/pinned/result.json).
