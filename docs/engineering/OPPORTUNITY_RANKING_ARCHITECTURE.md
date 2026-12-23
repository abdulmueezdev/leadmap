# Opportunity Research Ranking Architecture

## Purpose and boundary

The ranking orders businesses for further investigation. It does not create or modify `qualification-v2` outcomes, profile thresholds, service evidence rules, contactability, or buying-interest state. UI labels are qualitative: **Ready for further research**, **Additional evidence needed**, **Limited research information**, and **Not relevant to selected service**.

The ranking module has no probability, confidence score, commercial score, or qualification write path. Qualification remains available separately on each result and in the lead-detail qualification panel.

## Service definitions

`SERVICE_RESEARCH_GUIDANCE` covers every service in the existing recommendations catalog:

- New website development
- Website redesign
- Mobile optimization
- Website performance optimization
- Technical SEO
- Booking system integration
- Contact inquiry improvements
- Online ordering
- Website maintenance

Each definition records category scope, research signals, evidence requirements, missing information, contradictory evidence, an advisory next action, and the existing qualification boundary. The complete service matrix is in [SERVICE_RESEARCH_SIGNAL_MATRIX.md](SERVICE_RESEARCH_SIGNAL_MATRIX.md).

All supported categories are eligible for general web services; the service engine does not invent a niche-to-need mapping. Booking uses the existing booking category set. Online ordering uses the existing food set plus Overture's `coffee_shop` term because the supported cafes filter includes it. These category rules indicate relevance only. Qualification behavior itself is unchanged.

## Evidence assessment

`assess_research_candidate` considers:

- Recorded category terms and the service's category relevance.
- Provider website URL presence and the independent association state.
- Provider operating status, preserving unknown and temporary closure.
- Existing audit status, freshness, identity result, and failure class.
- The latest saved investigation state, including contradictions.

Provider confidence values, phone presence, ratings, and category membership do not increase commercial priority. A missing website URL produces a limited-information state and a verification action; it never raises new-website-development priority. DNS, access, TLS, connection, and request failures remain audit outcomes, not evidence of absence or unmet need. Existing evidence remains historical and is not silently overwritten.

## Ordering before the result limit

The opportunity scan calls `regional_discovery.search_many` with its selected service. The service path walks the eligible category set in stable keyset pages, verifies record checksums, then applies source policy, geographic checks, duplicate checks, and tenant suppression. It checks authorization, active pilot state, expiry, and cancellation as pages are read. The candidate walk is bounded by `MAX_CANDIDATES_EXAMINED = 100,000`; page size remains 256.

Only after that bounded set is fully evaluated does the engine sort and take the requested 10 or 20 results. The stable ordering uses:

1. Research-priority label order.
2. Provider operating state, with open records before unknown and temporarily closed records.
3. Website association evidence, with verified before candidate before unavailable.
4. Evidence freshness where available.
5. Stable provider ID as the final tie-breaker.

These ordinal values are internal sort keys only and are never shown as numeric scores. When candidates have equal evidence state, stable provider ID provides reproducibility rather than invented distinction. If the hard candidate bound is exceeded, the scan fails closed instead of returning a partial ranking.

The API reconstructs the same provider-field ordering from persisted rows, avoiding duplicate business identifiers in session metadata or any retention change. Non-opportunity scans retain the existing early-stop query behavior.

## Presentation and further research

Discover shows research priority and qualification side by side, with available evidence, gaps, conflicts, source attribution, and an advisory next action. Evidence-backed filters cover priority, qualification status, and URL state. Sorting covers server research order, freshness, name, and category. The UI paginates ten rows at a time within the existing 10/20 search cap.

Lead details show the scan-specific research summary when opened from a service scan. The existing append-only website investigation, bounded audit, evidence history, qualification workflow, suppression controls, and source-attribution panel remain the action surface. Suggestions do not initiate a provider lookup, contact a business, or submit data externally.

## Resource, privacy, and retention controls

- No new database table, column, migration, provider, or remote fan-out was added.
- Query work is bounded by the existing candidate cap and cancellable at page boundaries.
- Source rights, tenant isolation, suppression, checksum validation, authorization expiry, RLS, and persistence policy remain in the existing code path.
- No provider records or identifiers are stored in ranking documentation or test artifacts; committed examples use synthetic records.
- No retention deadline, pilot authorization, or rollback window was changed.
