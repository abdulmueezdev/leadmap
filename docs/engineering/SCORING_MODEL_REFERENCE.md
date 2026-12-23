# Qualification model reference

## Legacy scoring inventory

Historical rule-set scores retain their former meaning and API fields. The interface labels them legacy scores. Phase 3 does not use them as qualification inputs.

| Default legacy rule | Weight | Limitation |
| --- | ---: | --- |
| No Website | 40 | A confirmed absent field could dominate the score. Unknown website data short-circuits this rule. |
| Low Review Count | 20 | The 25-review threshold is arbitrary and provider-dependent. It can correlate with low rating or new-business age. |
| Low Rating | 15 | The 4.2 threshold is not a service-specific need. Missing rating is unknown. |
| Category Match | 10 | Restaurant and food labels affect a general score. A category can match a profile without establishing a material problem. |
| No Booking Form | 10 | Legacy enrichment observes limited HTML links. A missing link in one scope does not establish unavailable booking. |
| Outdated Site | 10 | Missing viewport metadata cannot establish visual age or an outdated implementation. |
| No Phone | 5 | A missing provider phone can be scored despite other channels or missing provider data. |

The legacy scorer adds enabled positive weights and normalizes to a 0–100 range. Unknown matched observations contribute zero while enabled weights stay in the denominator. All-disabled sets return zero. Similar rules can count the same underlying evidence multiple times. The scan snapshots enabled rule properties, but the score record is upserted by lead and rule set, so repeating a scan can replace the saved legacy value. Website enrichment freshness is outside the legacy formula. Tenant ownership, restricted persistence and scan protection continue to apply to legacy records. Preserve the legacy rule set and score tables for historical interpretation. Phase 3 writes separate model-versioned, append-only results.

## Qualification v2 (Phase 3C)

Eligibility precedes priority. The gate requires permitted retained data and no active suppression or profile exclusion. Geography and category must satisfy configured targets. A fresh audit must corroborate the current candidate and expose relevant, material linked evidence. Freshness is 30 days for website observations and 90 days for provider telephone observations with known collection time.

| Dimension | Method |
| --- | --- |
| Opportunity | One material rule per offered service. A missing homepage title or HTTP landing uses 75 with a complete scoped audit and 65 with sufficient partial evidence. An existing relevant capability uses 15 for its inspected scope. Minor or unconfirmed observations reach at most 45. A supported human confirmation of a current contact or booking journey can use 70. |
| Confidence | An ordinal rubric uses 90 for direct complete evidence, 75 for direct scoped partial evidence, up to 65 for limited signals and 80 for a permitted confirmation supported by a separate human observation. The profile default minimum is 70. |
| Contactability | A legitimate published channel of known provenance yields 55. Each additional distinct type adds 10. Matching a preferred channel adds 10. The cap is 90. No fresh supported channel means unknown. |
| Fit | 100 when the known business facts satisfy configured target filters. With no target filters the profile is open. A known mismatch is outside target, and an unknown required fact withholds fit. |
| Priority | When qualified and all three ranking dimensions are available, round `(wOpportunity × opportunity + wContact × contactability + wFit × fit) × confidence / 10,000`. |

Weights total 100. Opportunity is bounded to 40–85, contactability to 5–30 and fit to 5–40. Defaults 65, 15 and 20. Maximum evidence-adjusted priority is 100. Availability stays explicit when evidence is missing. The dimensions expose methods, source references, version, timestamp and explanations. A qualified service can lack a numerical priority when no channel has been established. Qualification and contactability do not establish purchasing intent, deliverability or marketing consent.

### Worked examples

A corroborated homepage has a missing title in a parsed head. With one fresh inquiry channel, open fit and complete applicable evidence, the score is round((65×75 + 15×55 + 20×100)×90/10,000) = **69**. Weighting 50, 10 and 40 produces **75** from the same inputs. Duplicating the missing-title finding leaves both results unchanged.

A partial audit retains a corroborated, directly observed missing title, with no conflict in that homepage observation. Opportunity is 65 and confidence is 75. It can qualify with default settings. A profile requiring 90 evidence confidence or a complete audit withholds eligibility.

A displayed inquiry form can make a duplicate inquiry integration unsuitable in the inspected scope. Slow HTML or missing viewport metadata alone remains a research or verification question. A blank provider website value cannot establish a development opportunity. A failed or stale audit yields research needed unless the business already falls outside target or is excluded.

A full additive rule sum and renormalization over available inputs were considered. The former can count duplicate symptoms. The latter makes incomplete dimensions appear complete. The chosen model applies each service rule once, leaves missing dimensions explicit and adjusts the eligible score for evidence quality once.

The version 2 response preserves a service-level `evidence_class`, `human_assessment_authority`, and `buying_interest` value. Automated service-relevant observation, existing capability, healthy inspected scope, plausible investigation candidate, minor technical improvement, user-attested opportunity, and insufficient evidence remain separate classes. `buying_interest` is always `not_assessed` by this model. A user-attested absence or corroboration cannot independently establish identity or a positive service decision. Prior v1 snapshots are stale under the changed model version.

## Phase 3B evidence handling

Phase 3C does not lower evidence thresholds. Opportunity-first scans create a profile for the selected offered service. Direct business confirmation remains user-attested and cannot by itself yield a positive service opportunity. User-supplied URLs remain unverified until an automated supported audit verifies the identity. Missing provider URL, social-only status and not-found-within-scope remain insufficient for automatic website qualification. Changing the current website invalidates audit-derived inputs from the old domain. Existing eligibility precedence stays unchanged.
