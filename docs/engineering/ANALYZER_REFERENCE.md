# Website Analyzer Reference

The analyzers are deterministic functions over bounded HTTP responses parsed into `PageObservations`. Analyzer version `1.0.0` is stored with audit evidence. No analyzer uses an LLM, simulated business result or external score. Audits support at most five pages and a one-megabyte HTML response per page; browser analysis remains disabled.

| Analyzer | Observable evidence | Important limits |
| --- | --- | --- |
| Availability | HTTP result, redirects, TLS use, content type, response timing/size and categorized request failure. | A single GET only describes that request and time. A timeout/blocked request does not mean the site is permanently down. |
| Website identity | Name text/heading/title/JSON-LD, city text/address and public phone/JSON-LD corroboration. | Reports `verified_official` only when name plus city or phone evidence matches; otherwise retains an uncertain candidate. It is heuristic, not registry verification. |
| Page discovery | Homepage plus at most four prioritized same-site contact/about/services/booking/menu/location pages. | External booking links are recorded as capabilities and are not crawled. Only selected pages are in scope. |
| Mobile (static) | Viewport meta and fixed-width indicators in inline markup/CSS. | No computed layout, responsive CSS fetch, overflow, text size, viewport screenshot or interaction check. A viewport tag alone is not a mobile-usability pass. |
| Performance (static) | Per-page HTTP response time and HTML bytes; counts of referenced images, scripts and stylesheets; conservative single-request thresholds. | Does not fetch referenced resources. No browser timing, total transfer, LCP, CLS, Lighthouse/PageSpeed or field metrics. Pilot body bytes omit headers, DNS, TLS and retransmissions. |
| Technical SEO | Title, meta description, canonical, robots meta/noindex, H1 count, JSON-LD/local-business schema, sitemap references and image alt coverage. | Markup only on inspected pages. No Google index, ranking, traffic or search result claims. |
| Business capabilities | Contact/about/services/menu/booking links, `tel:`/`mailto:` links, HTML forms, inquiry wording, reservations/order links, hours and niche-relevant signals. | A form is not a booking system. Absence is scoped to inspected HTML; it does not establish that a feature is needed. |
| Public contacts | Basic-format business email, telephone, contact page, public social profile and messaging links from inspected pages/structured data. | Published is not deliverable/verified. Values keep source-page provenance; duplicates are normalized per audit. No inferred email guessing or personal-data harvest is intended. |
| Technology | Public HTML/script/style URL signatures for WordPress, Shopify, Wix, Squarespace, Webflow, Drupal and Next.js. | Multiple signatures can be recorded. Unknown means no supported marker was seen; versions and quality are not inferred. |
| Recommendations | Fixed mapping from corroborated business identity and observed finding IDs to service categories. | No recommendation when identity remains uncertain. Recommendations include evidence IDs, limitations and conservative confidence; they do not estimate sales outcomes. |

When the initial HTML looks like a sparse JavaScript application shell (for example, an app/root mount with scripts but no meaningful headings, controls or text), missing capabilities and markup are recorded as `unknown` and the affected analyzer status says `partial_static_markup`. This deliberately trades some coverage for fewer false claims. It is a heuristic and does not replace browser inspection.

## Observation status

- `observed_present`: the inspected source contained the feature/condition.
- `observed_absent`: the feature was not found in the inspected pages/scope.
- `unknown`: available evidence cannot support a presence or absence claim.
- `inspection_failed`: the requested inspection did not complete successfully.
- `not_applicable`: the analyzer does not apply to this record.

Severity describes the technical observation. Evidence confidence describes the reliability of that observation. Neither represents probability of a sale. See [the evidence model](EVIDENCE_MODEL.md) for persisted fields and relationships.

## Result interpretation

An absent marker is only a scoped observation, not an assertion about the entire site. For example, no booking link on the homepage/contact/about/services pages is not proof that a practice has no booking flow elsewhere. Static mobile indicators require human/browser follow-up. A website request failure is timestamped and categorized; it does not automatically produce a permanent-website-failure or new-website recommendation.
