# LeadMap Data Policy Matrix

## Enforcement summary

The backend uses provider-aware policy functions at ingestion, lead retrieval, scoring inputs, exports and imports. Unknown rights deny the operation. A global approval flag cannot grant rights to a provider. Overture records must have a recognized set of source datasets; declared `sources[].license` values, when present, must agree with the reviewed mapping, and the persisted record license set must match that source-derived set.

| Record source | Retain | Analyze/score | Export | Conditions |
| --- | --- | --- | --- | --- |
| Overture Places | Allowed for known approved sources | Allowed | Allowed with source/license/attribution columns; full CDLA text included when applicable | Places theme only; release and source list retained; unknown source or license mismatch denied; permanently closed excluded; Foursquare denied pending its NOTICE. |
| User CSV import | Allowed after explicit permission attestation | Allowed | Allowed with declared source and user-attested permission | Non-empty source required; recognizable Google/GMB, Yelp and HERE source labels rejected; imported facts remain marked user-supplied and unverified. |
| Website audit observations | Allowed for an eligible lead after provider policy checks | Allowed for bounded analysis of public pages | Not included in business CSV export | Store page-level URLs and structured evidence needed for findings; do not retain raw HTML. Public contact values are shown to the tenant with their source page and are not deliverability-verified. Default audit retention is 365 days, with per-lead/per-user history caps. |
| Google Places | Denied | Denied | Denied | Applies even if `GOOGLE_PLACES_STORAGE_APPROVED=true`; live non-fixture scan is rejected before a Google call. |
| Test fixture | Test-only | Test-only | Test-only | Only when server fixture mode is enabled and request selects it; never substituted after provider failure. |
| Unknown provider/source/license | Denied | Denied | Denied | Fail closed. |

## Overture source map

The reviewed Overture Places source table identifies these sources under CDLA-Permissive-2.0: Meta, Microsoft, PinMeTo, Krick, RenderSEO, DAC, BrightQuery, Birdeye, Uberall and OpenTravel. AllThePlaces is CC0-1.0. Overture's own source/provenance records are retained and mapped to the observed CDLA source declaration. The code verifies any explicit per-source SPDX string against the source map. Foursquare is Apache-2.0, but LeadMap rejects it until its required Apache NOTICE is distributed with every applicable export.

When one feature has several approved contributors, the record carries the union of the corresponding license identifiers and all source rows. It is not flattened into a claim that a single license applied to every source field. The CDLA agreement text is included in redistributed Overture exports because CDLA section 2.1 requires the agreement text to accompany shared data.

## Provenance and verification states

Provider-supplied facts are stored with provider name, external provider ID, source version, source records, license IDs, attribution and collection timestamp. Website inspection results are separate audit records with candidate source, identity evidence, per-page observations, analyzer status and inspection timestamps. User-supplied URLs are not treated as verified official websites until identity evidence corroborates them. Public contacts retain the inspected source page, discovery method and timestamp; discovery does not verify deliverability or ownership by a particular person. User imports are labeled `user_import`, include the declared source and attestation, and mark supplied identity/contact fields as unverified. Scores are LeadMap calculations over eligible evidence, not facts from the provider.

Unknown ratings/reviews are `null` with an `unknown` state; unknown website and phone are not treated as observed absence. Missing Overture websites remain `unknown` and never create a confirmed no-website finding or new-website recommendation. A successful bounded inspection can establish website availability and scoped markup observations. Failed inspection remains `inspection_failed`; a temporary error does not mark a business permanently offline. Findings and recommendations are separate; recommendation records reference actual finding IDs and include limitations.

## Limits of user import safeguards

The server requires a source label and a user permission attestation and blocks recognizable restricted-provider names, including Google/GMB, Yelp and HERE. This is an operational safeguard, not independent proof of the uploader's rights or a reliable way to infer the origin of arbitrary data. Users must not re-label restricted provider records as user-owned data. Where the source or permission is unclear, do not upload it.

## Enforcement coverage

Automated tests verify Google remains blocked despite the legacy flag, approved and unknown Overture sources, explicit license mismatch, Foursquare denial, restricted import labels, retention/export decisions, required CDLA archive contents, formula-safe CSV output and tenant ownership. The full policy is enforced by the backend; frontend provider labels are not an authorization boundary.
