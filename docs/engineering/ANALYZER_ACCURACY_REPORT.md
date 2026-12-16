# Phase 2B Analyzer Accuracy Review

## Method

The accuracy sample uses pages from the nine validation audits marked `completed` in the prior successful persisted cohort. The current analyzer functions were run directly over those same URLs after a fresh `SafeWebsiteClient` fetch: DNS pinning, strict TLS, the LeadMap user agent, fresh robots checks, validated redirects and response caps remained active. Twenty-three page URLs were retrieved. A second-pass standard-library HTML parser recorded only boolean markup features, counts, response status and public source URLs with query strings removed. HTML bodies, names, email addresses, telephone values, lead IDs and audit IDs were not written. This final analyzer replay was direct and in memory; it did not create new persisted audit rows.

Each automated observation was compared with the second-pass static observation at its recorded source page. Contact-channel comparisons retained only channel types. A detection of an HTML form or booking-oriented link is evaluated as markup/link detection, not as proof that a form submits or a booking workflow works. The analysis is a static-markup sample, not a browser, expert usability, SEO ranking, contact deliverability or business-conversion study.

Reproduce with the approved network context:

```sh
DATABASE_URL=postgresql://localhost/leadmap \
PYTHONPATH=backend backend/.venv311/bin/python scripts/evaluate_live_analyzer_accuracy.py
```

The database URL is a non-routable placeholder required by application settings; the evaluator does not connect to PostgreSQL. The raw page body is parsed in memory and discarded. See [the script](../../scripts/evaluate_live_analyzer_accuracy.py) and [sanitized decision dataset](evidence/phase2b/analyzer-accuracy-sample.json).

## Results

| Measure | Result |
| --- | ---: |
| Decisions in the dataset | 297 |
| Determinate, adjudicated decisions | 257 |
| Ambiguous or unverifiable decisions | 40 |
| True positive | 203 |
| False positive | 0 |
| True negative | 54 |
| False negative | 0 |
| Accuracy on determinate static observations | 100% (257/257) |
| Precision on determinate static observations | 100% (203/203) |
| Recall on determinate static observations | 100% (203/203) |

The 40 ambiguous decisions were not counted as correct negatives. They cover official identity without provider facts, real booking workflow, rendered mobile usability, user performance and four unknown technology signatures. The script separately reports positive material-opportunity precision as unmeasured; these markup observations do not establish a business's demand for paid services.

Per-analyzer sample sizes and outcomes are in the JSON dataset. The determinate sample includes availability (12), contact-page/form/booking-link detection (9 each), public contact channel types (9), technology signature detection (5), title/description/viewport/H1/structured business markup/image-alt markup (26 each), fixed-width CSS indicator (5) and robots directives (21). Canonical markup was measured in 22 decisions. The current static analyzer output matched the independent second-pass parser for the scored observations.

The earlier review identified a systematic fixed-width CSS false-positive class: `max-width` declarations, external stylesheet URL strings and width-like text inside CSS URLs were being scanned as declarations. The analyzer now accepts only `width`/`min-width` declarations at CSS declaration boundaries, ignores external stylesheet URLs, and has deterministic regression cases for all three patterns. The final five supported fixed-width indicators matched the independent parse; static hints still do not establish mobile usability.

## Coverage and limitations

- **Contact forms and booking:** form and link-label detection were checked; submission and appointment completion were not attempted. A homepage with no booking link does not prove no site-wide booking system.
- **Contacts:** channel types only. Email deliverability and telephone reachability were not tested. Values were intentionally omitted.
- **SEO:** source markup only. Metadata does not prove indexing, ranking, traffic or search performance.
- **Technology:** unknown means no supported static signature; it is not evidence of old or absent technology. A static marker is not a complete software inventory.
- **Identity:** nine identity results are not independently re-adjudicable from this sanitized cohort because the provider business names and original lead records are not in the shareable evidence. A separate static-text match is not a substitute for that provider comparison.
- **Availability:** the outcome is a bounded, time-specific safe HTTP request. It does not establish continuous service.
- **Mobile:** viewport markup and fixed-width indicators are static hints only. Rendered viewport behavior was not measured.
- **Performance:** response byte counts and HTTP response times are local environment samples. No browser timing, LCP, layout shift, third-party transfer or field data was measured.
- **Recommendations:** all 21 persisted recommendations contain nonempty `evidence_finding_codes`, and every code resolves to a finding in the same audit. This is a 21/21 evidence-link check, not a measured 90% business-opportunity precision study.

No unsupported confirmed no-website claim or fabricated contact value was present in the sanitized validation evidence. Unknown and restricted outcomes were kept distinct.

## Phase 2C static observation agreement

The Phase 2C command re-fetched 36 successfully inspected pages from 12 completed and reconciled audits. LeadMap and a separate static HTML parser evaluated the same allowed response body. They agreed on 344 of 344 determinate observations, with 284 true positives, 60 true negatives, zero false positives and zero false negatives. Another 53 were ambiguous or unverifiable, for 86.6% determinate coverage across 397 observations. The accepted scope includes markup, bounded HTTP and observed links. Agreement does not measure rendered usability, form functionality, ownership, real-user performance or commercially material opportunities.

The previous 257/257 figure also measured developer-run static comparison. The inherited evidence field `manually_adjudicated` is a count of determinate parser comparisons in these files. Independent human accuracy is unmeasured. See the [static comparison receipt](evidence/phase2c/static-accuracy.json), [commercial recommendation accuracy](RECOMMENDATION_ACCURACY_REPORT.md) and [Phase 2C reproduction commands](PHASE_2C_REPORT.md).

```sh
DATABASE_URL=postgresql://localhost/unused PYTHONPATH=backend backend/.venv311/bin/python scripts/evaluate_live_analyzer_accuracy.py --phase2c
```

Exit 0. The comparison used current-code observations from re-fetched HTML. It was a separate evaluation from database snapshot reconciliation.
