# Service Recommendation Rules

## What a recommendation means

A service recommendation is a prompt for research or a possible improvement. It is not a qualification result, proof of unmet need, evidence of buying interest, or a customer decision. The commercial workspace calls the existing `evaluate_services` function and displays its classification; it does not alter qualification thresholds.

The evaluator returns insufficient evidence until it has a completed audit of a currently verified official website. For evidenced findings, it requires a source URL and carries the finding's date and evidence quality into the observation. The commercial layer additionally requires that the audit be within the existing 30-day window, still match the current normalized URL, and have no newer unresolved identity conflict before exposing observations as current verified facts.

The screen uses these states:

| UI state | Meaning |
| --- | --- |
| **Evidence-supported recommendation** | The existing rules found a specific current observation that supports a narrowly worded improvement or investigation. The user still needs to check scope and applicability. |
| **Potential service to investigate** | A signal suggests a question to check; the inspected evidence does not establish a business requirement. |
| **Insufficient evidence** | There is no valid, complete, identity-verified evidence for a recommendation. |
| **Conflicting evidence** | Opposing observations for a supported conflict pair were recorded against the same page. The user must resolve the discrepancy. |
| **Not applicable** | The existing service/category rule says the service does not apply to the present scope. A category mismatch does not establish that another service is needed. |

User-selected and user-dismissed flags are stored separately. Changing either does not change the rule classification or qualification status.

## Service catalog

The finding codes below are the existing evaluator's signal vocabulary. An observed-absent code is used only when the audited page explicitly supports that observation; a blank provider field is not equivalent to a verified absence.

| Service | Evidence signals used by existing rules | Relevance and guard |
| --- | --- | --- |
| New website development | No direct finding code currently supports a need. | The catalog is available for any supported category, but a missing provider URL is not proof that no official site exists. Verify site status, business goals, pages and ownership first. |
| Website redesign | No direct finding code currently supports a need. | Appearance or category alone is insufficient. Verify the official site and reproduce a specific customer-journey or technical issue. |
| Mobile optimization | `mobile.viewport_meta.missing`; `mobile.fixed_width_css.indicator`. | A mobile viewport or fixed-width HTML signal leads only to a potential review. Rendered layout, overflow and touch targets still need checking. A present viewport can conflict with a missing-viewport result for the same page. |
| Website performance optimization | `performance.html_document.large` with at least 200,000 response bytes; `performance.html_response.slow` with at least 2,500 ms. | A single bounded HTML sample is a potential signal, not user-perceived speed or business impact. Subresources and real-user timings are not measured. |
| Technical SEO | High-confidence missing title in the verified homepage head; other missing page titles/descriptions; or `seo.robots_directive.noindex`. | A homepage title observation can be evidence-supported. Page metadata or noindex findings are narrower review prompts; confirm intended wording and indexability. Search ranking, indexing, traffic and demand are unknown. Present/missing title or description findings on one page can conflict. |
| Booking system integration | `capability.booking_link.detected` / `.not_detected`; `capability.phone_booking.detected`. | Appointment-related categories are relevance cues only. If an online booking link exists, the service is marked not applicable by the current rule. Phone booking plus no observed online link prompts a low-confidence investigation; other pages and systems may exist. |
| Contact and inquiry improvements | `capability.contact_page.*`, `capability.form.*`, `capability.direct_channel.*`. | Existing phone/contact capability suppresses the suggestion. A potential improvement appears only when all three channels were not detected within inspected pages. Embedded, uninspected and offline paths remain possible. |
| Online ordering | `capability.order_link.detected` / `.not_detected`; `capability.phone_order.detected`. | Food categories are relevance cues, never evidence of demand. Existing online ordering is not applicable under the current rule. Phone orders plus no observed online link prompt a low-confidence investigation. A restaurant or coffee-shop category does not prove ordering need. |
| Website maintenance | `availability.http_landing` for the verified HTTP homepage with no TLS. | A narrowly observed insecure entry URL is evidence for reviewing the URL and redirect. A transient failure or one access issue does not establish an ongoing maintenance contract. |

New website development and redesign are intentionally presented as insufficient evidence unless future permitted observations support a narrower case. No synthetic signal was added to make those services appear recommended.

## Conflict and qualification rules

The commercial layer detects same-page opposing signals for mobile viewport presence, SEO title presence, and SEO description presence. It reports both observation references and does not silently select one. Other unknown or missing information stays unknown.

Qualification remains a separate existing result. The workspace displays a qualification status only when its stored input digest still matches current inputs. A potential/evidence-supported service never changes that qualification, and selecting a service never qualifies the business.

For `coffee_shop`, the existing evaluator's food-category `not_applicable` result is presented as insufficient evidence for online ordering. This is a display interpretation only; the qualification engine and its thresholds are unchanged.

## User-facing observation fields

An observation includes its source URL, observation date, quality, and source/audit context where available. Each service also includes rationale, missing information, contradictions, existing qualification status, recommended verification steps and possible deliverables. The deliverables are project ideas, not claims that a business needs or requested the work.

Automated observations are rendered separately from user-entered assumptions, project considerations, service selections and proposal text. No confidence percentage, budget, price, sales score, revenue expectation or buying-intent label is generated.
