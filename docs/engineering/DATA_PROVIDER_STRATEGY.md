# LeadMap Data Provider Strategy

**Assessment date:** 2026-12-16
**Decision:** Keep Google Places live use and provider-field exports disabled. Do not build a second commercial integration until its written license explicitly allows the LeadMap workflow.

## Current adapter and normalized fields

The worker calls a small BusinessDiscoveryProvider protocol. The current adapters are GooglePlacesClient and FixtureBusinessProvider. A provider receives a query, city and bounded result limit and returns normalized business records. There is no second commercial connector yet.

The Google Places Text Search request asks for:

- Place ID, display name, formatted address and address components.
- National phone number and website URI.
- Rating and user-rating count.
- Types, location coordinates, business status and pagination token.

The worker drops permanently closed records and normalizes the rest. Address components and business status are used for parsing/filtering but are not persisted as separate fields. The database currently stores provider name and ID, business name, city, address, phone, website, website evidence status, rating, rating count, categories and latitude/longitude. The existing ID column retains a Google-specific name, which is a schema coupling to remove during a future migration.

The enrichment worker separately fetches the business website and may persist contact-form/booking/viewport signals, fetch result, sanitized error code, detected CMS/technology, discovered email addresses and social URLs. Those values come from the business website fetch, not a provider response, but the source URL usually originated from the provider.

Redis contains Celery message arguments and short-lived task state/results. The message carries scan and user IDs, not provider rows; task return data is empty. Redis does not cache business result records. PostgreSQL is the durable place, score, enrichment and scan store. React Query holds API responses in browser memory and is cleared on account changes/logout. The browser's Supabase client stores its auth session locally according to Supabase client behavior.

Normal API request logs include method, path, HTTP status, internal user UUID, request UUID and duration. Worker provider-failure events include scan UUID and a safe error code. No place fields are explicitly logged in the normal path. Unexpected exception tracebacks may include low-level exception text; production log retention and access controls still require review.

CSV exports currently include business name, city, address, phone, website, rating, review count, score, fired-rule names and Google Place ID. Export content is saved in PostgreSQL until downloaded or otherwise removed. There is no export-expiry or provider-field purge job. When storage/export approval is false, live scans fail closed, Google-sourced rows are omitted from normal reads/dashboard totals, and exports containing Google-sourced rows are rejected.

## Google Places restrictions and implementation gaps

The current [Google Places policy](https://developers.google.com/maps/documentation/places/web-service/policies) says Maps content may be cached/stored only as expressly permitted and must not be exported/extracted for use outside Google services. Place IDs are exempt from cache restrictions. The policy currently identifies a limited coordinate caching exception for Places API coordinates of up to 30 consecutive calendar days, after which they must be deleted.

The code's approval switch is false by default, which protects the current configuration. If turned on, the current implementation persists names, addresses, phone, website, ratings, rating count, types and coordinates, lets users derive scores from provider data, and can export provider fields. It has no 30-day coordinate expiry or field-level retention/purge. The interface also does not display the required Google Maps attribution for Places content. That configuration has not been tested against Google or a custom license and must not be enabled as a shortcut through acceptance tests.

Places text-search costs are pay-as-you-go by SKU and requested field mask; the selected fields can determine the highest billed SKU. Use the [live Google pricing list](https://developers.google.com/maps/billing-and-pricing/pricing) during procurement rather than copying a stale number into application settings. The current code caps provider results and pages but has no vendor-specific quota-management dashboard.

Only place IDs are requested as provider identifiers; the integration does not request photos or reviews, so author-level photo/review attribution is not currently relevant. If future UI displays Google map/place content, apply the current attribution/display rules and service-specific terms. The current policy also restricts derived content; lead scoring from Google-sourced ratings/types must receive an explicit policy review.

## Provider option assessment

| Source | Commercial lead-generation fit | Storage/export | Coverage and fields | Attribution, cost and limits | Assessment |
| --- | --- | --- | --- | --- | --- |
| Google Places API | Not cleared for prospecting outside its permitted Maps use. A custom written license may change the permitted use. | General content export/extraction is restricted; IDs are the broad indefinite-storage exception. Limited field-specific exceptions apply. The current code's durable fields and CSV exceed the safe default. | Strong broad discovery; text, address, phone, website, types, rating/review count and coordinates vary by place. | Pay-as-you-go SKU pricing; field mask affects billing. Current Google attribution/display policy applies. Request quotas are project-configured. | Keep disabled. Use only for reviewed Maps product scenarios or under an expressly applicable license. |
| Foursquare Places self-service API | Its current self-service EULA explicitly prohibits using Places Data to contact listed businesses as prospective customers. | API display/use rights have caching, attribution and bulk-exposure restrictions; do not assume persistent CRM/export rights. | Vendor advertises 100M+ POIs and global reach; fields vary by endpoint and plan. Coverage/accuracy require a sample evaluation. | Current displayed Pro price has 500 free calls, then $15 CPM for 501–100,000 calls; Premium endpoints/fields have separate rates. “Powered by Foursquare” attribution required where data appears. | Not acceptable for prospecting under self-service terms. Foursquare separately markets enterprise/flat-file data for targeted B2B lead generation with custom terms; request a signed license explicitly granting retention, exports and outreach. |
| Yelp Places | Commercial project may need an Enterprise license; standard FAQ says commercial analysis is not permitted. | API content cache max 24 hours; Yelp Business IDs may be stored indefinitely. This does not support an indefinitely stored CRM record by itself. | Local business coverage and contact/detail fields vary by market and endpoint; test target categories and geographies. | Current FAQ describes a 30,000-call monthly paid plan with a daily cap; overage/quota details are plan-specific. Yelp terms and attribution still apply. | Not a default fit for persistent scoring or lead export. Ask Yelp for a written product/use approval before development. |
| HERE Places / location services | Standard platform terms prohibit extracting sales-lead information, category-specific business listings or marketing lists. | Use must stay within the specific subscription grant; no general CRM export permission is assumed. | Broad geospatial/POI product; exact business-contact field coverage must be tested under an approved account. | Subscription/usage plan and commercial quote govern; attribution and rate limits depend on product. | Do not use for lead extraction under standard terms. Consider only if HERE provides an explicit written exception/license. |
| OpenStreetMap data | Commercial reuse is generally possible under its open-data license, subject to its obligations; data is community contributed, not a verified prospect database. | ODbL requires attribution and share-alike for a derivative database. Keep provenance and separate OSM-derived records from incompatible proprietary sources. | Global but completeness and contact fields vary substantially by place/category. Self-hosting or licensed hosting can provide scale; public Nominatim is geocoding, not bulk lead search. | OSMF requires attribution. The public Nominatim service has an absolute 1 request/second limit and identifying User-Agent/Referer requirements. Third-party hosting has its own price and quota. | Candidate for opt-in geographic/context discovery or self-hosted data, not assumed as a complete commercial lead source. |
| User-authorized CSV import | Can support commercial use only when the uploader has the rights and authority for the imported data and intended use. | Preserve source/provenance/license, import date and permitted retention/export terms. Do not infer rights solely from upload. | Depends entirely on the user's file; can include categories and contact details if legitimately sourced. | No provider API fee; import validation, privacy and provenance controls are product costs. | Strong first commercial path if imports include a rights declaration and field/provenance tracking. |
| Deterministic fixtures | Development-only. | Synthetic data only; never live customer records. | Fixed category and signal coverage, intentionally small. | No vendor cost or rate limit. | Keep as test adapter; never silently fall back after a provider failure. |

Provider pages are marketing descriptions, not independent quality studies. Prices, quotas and contract terms can change. Check the linked vendor terms and the relevant executed agreement before implementation. Primary references: [Foursquare self-service EULA](https://foursquare.com/legal/terms/apilicenseagreement/), [Foursquare pricing](https://foursquare.com/pricing/), [Foursquare Places commercial product](https://foursquare.com/products/places/), [Yelp Places FAQ](https://docs.developer.yelp.com/docs/places-faq), [HERE Platform Terms](https://legal.here.com/us-en/terms/here-platform-terms), [OSM copyright/license](https://www.openstreetmap.org/copyright), and [Nominatim policy](https://operations.osmfoundation.org/policies/nominatim/).

## Provider-independent architecture

Use one typed internal record with a provider namespace and provider record ID, plus field-level provenance and rights metadata:

- Provider adapter returns only fields selected and allowed by that provider's policy.
- A provider policy object defines persist, cache TTL, display attribution, derived-scoring, export and deletion rights. The worker checks it before storage and each output path checks it before display/export.
- Store source provider, source record ID, field source, retrieval timestamp and license/terms version. Replace the Google-specific ID column with (source_provider, source_record_id) through a preserving migration.
- Separate provider-owned facts from website-derived enrichment, user-entered fields and LeadMap-calculated scores. Never treat a calculated score as removing source restrictions.
- Add expiry/purge jobs for any permitted cached fields. Exports inherit field-level provider permissions and expiry.
- Provide adapters for licensed commercial datasets only after sales/legal confirm lead-generation, CRM retention, downloadable exports, downstream sharing, attribution, derived scoring, geography/categories, deletion on termination, rate limits, SLAs and price.
- Provide an OSM source with ODbL provenance boundaries and separate user-authorized imports with source declarations.
- Retain fixtures as a development/test-only adapter. Provider errors fail the job; they never activate fixtures.

No additional live integration is part of Phase 1B. The next implementation decision should be a data-rights contract, not a provider API choice.

## Phase 1C decision and pilot update

Phase 1C implemented the bounded Overture Maps Places route and user-authorized CSV ingestion while preserving the provider-independent worker path. The pinned stable release at verification was `2026-11-18.0` / schema `v2.0.0`. Overture was chosen because the official release exposes public Places GeoParquet and source-level license provenance; the adapter restricts itself to the Places theme, a two-city catalog, an explicit category catalog and a fail-closed source policy.

The three live targets returned 20/20 category-matched rows each and persisted through PostgreSQL, API/worker restart and repeat-scan deduplication. The final run's query time was 32.0–40.6 seconds; worker RSS samples were approximately 943–990 MiB despite a 512 MB DuckDB allocator setting. Network bytes and hosted egress cost were not measured. Direct remote access is suitable for the isolated pilot, but production concurrency should be evaluated before relying on this approach. A bounded, release-pinned regional extract is the first alternative to measure if latency or process memory is too high; do not start a global ingestion system or paid cache without separate approval.

Google remains disabled for this use. The legacy approval boolean cannot authorize retention, analysis or export. Foursquare Places records in Overture are excluded until the Apache NOTICE is bundled and reviewed. The CSV route is not a license bypass: source declarations and permission attestation are required, recognizable restricted-provider labels are rejected, and users must not relabel restricted records as their own.

See [Phase 1C report](PHASE_1C_REPORT.md), [Overture provider design](OVERTURE_PROVIDER.md), [data policy matrix](DATA_POLICY_MATRIX.md), [CSV import workflow](CSV_IMPORT.md) and [real-data pilot](REAL_DATA_PILOT.md).
