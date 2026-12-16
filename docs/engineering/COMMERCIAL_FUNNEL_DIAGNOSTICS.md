# Phase 3 commercial funnel diagnostics

## Persisted cohort reconciliation

The persisted Phase 3 cohort contains 34 qualification records: 30 representative records and 4 challenge records. The files are `cohorts/qualification-cohorts-v1.json` and `evidence/phase3/commercial_serial/result.json`. There are 34 distinct lead IDs and 34 distinct qualification IDs, with one profile and nine serialized service assessments per lead (306 stored service rows). The Phase 3 applicability review counts 255 decision opportunities: 227 representative and 28 challenge, of which 17 and 6 respectively were determinate negatives and the rest ambiguous. Do not mistake all 306 serialized service assessments for 306 independent, manually labelled opportunities.

The 30 representative provider rows contain 29 normalized business name/city identities because Farooq & Sons appears twice with the same candidate domain and location. This is a possible duplicate, not grounds to merge records automatically. Eleven records have no provider website URL. There are 23 audit results: representative 19 and challenge 4. The representative audit set includes four social profile URLs. The 11 missing URLs were not audited. Therefore qualification records (34), candidate URLs, audit jobs (23), and estimated distinct businesses are different denominators.

| Funnel stage | Count | Interpretation |
| --- | ---: | --- |
| Qualification records | 34 | 30 representative + 4 challenge |
| Possible duplicate records | 1 | Two Farooq & Sons records; not merged |
| Candidate URLs | 23 audit records / 22 distinct URLs | Four representative URLs are social profiles |
| Audited | 23 | 12 completed, 1 partial, 10 failed |
| No candidate URL / no audit | 11 | Unknown website state, not absence |
| Identity corroborated | 7 | 5 representative + 2 challenge |
| Audited identity uncertain | 16 | 14 representative + 2 challenge |
| Qualification | 0 qualified, 4 promising, 30 research-needed | No low/outside/excluded status in this run |
| Material positive references | 0 | Precision and recall are undefined |

Failures were 4 DNS, 4 explicit robots restrictions, 1 robots-unavailable and 1 HTTP 403. Of the four promising results, each is tied to a performance signal and remains an investigation candidate; the prior report does not establish field performance or willingness to buy. Four SEO metadata recommendations were minor improvements and remain research-needed. No material commercial positives were supported.

## Why the funnel yielded no qualified prospects

Confirmed limitations: (1) the evaluated profile asked nine services across mixed niches instead of focusing on a user-selected offering, so service-irrelevant unknowns affected the overall lead status; (2) 11 missing provider URLs and 10 failed audits blocked website evidence; (3) only 7 audited identities were corroborated; (4) social profile URLs entered the website audit path; (5) the four-case challenge sample is too small and not independently human-labelled. These are a mix of product targeting, source limitations, and policy-constrained evidence availability. This reconciliation does not establish a threshold defect. Lowering evidence thresholds would not be justified.

The implementation now stores one selected service and up to three categories on the existing scan, creates the existing qualification profile, and exposes a tenant-filtered candidate result projection. Manual website status records preserve scope, sources, date, rationale, uncertainty and history. Only direct business confirmation can set absence. No automated domain guessing or external browser search was added.

## Exact eligibility reasons

For each Phase 3 decision, use the persisted service decision `reason`, `evidence_ids`, `next_investigation`, and `limitations` in the qualification result JSON. The aggregated persisted result has zero material-positive reference labels; consequently FP/FN counts and precision/recall are not estimable. A determinate-negative count from a developer-written static parser is not an independent business reference label. Do not infer missing row-level reasons from aggregate totals.

## Data quality and follow-up

No qualification rows are merged. The duplicated Farooq record needs owner/provider-ID review. Missing websites remain unknown until documented verification. The Phase 3B evaluation remains split by representative versus challenge cohort; the current 4 challenge cases do not meet the directive's 15–20 target. The live results are self-reviewed, not independent validation.
