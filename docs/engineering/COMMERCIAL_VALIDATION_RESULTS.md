# Phase 3I Commercial Validation Results

## Frozen evaluation frame

The Phase 3I evaluation includes 30 representative restaurant cases and 20 separate exploratory challenge cases from the authorized Lahore index. Each case was eligible under the approved source policy and suppression check. The immutable pre-score enrollment SHA-256 is `d371022d4890e4a960a223a6bded07a67fcb0522e2a65ad70d59e3a46001bcf1`; the frozen prediction manifest SHA-256 is `c2b7e853436e6a0ba4ffb44403a8eae5323e1288ac16bc08da38d6aaa984120c`.

The corrected packet uses a randomized case order and random aliases; it contains no cohort, prediction, model, sampling, stratum, audit-status, DNS-status, or page-count fields. Its separate support file remains owner-only. Both files are still unshared. Uneven underlying source evidence may let a reviewer infer sample characteristics, so perfect blindness is not claimed. Independent labels: **0**. Positive reference cases: **0**. No independent reviewer is assigned.

## Metrics by cohort

| Measure | Representative | Challenge |
| --- | ---: | ---: |
| Enrolled cases | 30 | 20 |
| Frozen predictions | 30 | 20 |
| Independent determinate labels | 0 | 0 |
| Independent ambiguous labels | 0 | 0 |
| Unlabeled cases | 30 | 20 |
| Automated abstentions | 30 / 30 (100%) | 20 / 20 (100%) |
| Decisive binary predictions / coverage | 0 / 30 (0%) | 0 / 20 (0%) |
| Positive reference cases | 0 | 0 |
| Conditional recall | `null` (0 / 0) | `null` (0 / 0) |
| End-to-end qualification recall | `null` (0 / 0) | `null` (0 / 0) |
| Positive-reference coverage | `null` (0 / 0) | `null` (0 / 0) |
| Precision | `null` (0 / 0) | `null` (0 / 0) |
| Accuracy | `null` (0 / 0) | `null` (0 / 0) |

Every automated outcome was `research_needed`, which counts as an abstention. No confusion-matrix labels were available. Null metrics mean the relevant denominator is zero; they do not indicate a score of zero or successful performance.

The present qualification path requires fresh website inspection and a current, verified official identity association before it uses scoped website evidence. Phase 3I inputs marked current identity false and website association uncertain or unavailable. This gate explains the all-abstain result more directly than a claim that the sampled businesses lack opportunity. The observed evidence bottlenecks and separate, non-retroactive improvement proposals are recorded in the [abstention analysis](evidence/phase3i/abstention-analysis.json).

Current evidence is insufficient to establish all required reference dimensions for every case: operating status remains unknown across all 50; provider website candidates do not prove official association; and static technical findings do not establish an actual need for the service. See the [sanitized evidence adequacy summary](evidence/phase3i/review-evidence-adequacy.json). No independent reviewer has been appointed, and no packet has been shared.

## Interpretation and next evidence

This run establishes only that the approved sample was enrolled, website evidence was collected within the stated safety/time limits where possible, the existing model abstained on every case, and both immutable manifests match. It establishes no recall, precision, accuracy, positive yield, market demand, buying intent or outreach permission.

To calculate eligible commercial metrics, an independent reviewer must receive the filtered private packet, recheck each cited source and suppression status, and submit one complete label for every frozen case with rationale and UTC review metadata. Preserve `positive`, `negative` and `ambiguous` as distinct; do not relabel an inaccessible or unknown case as negative. The evaluator requires both the frozen enrollment and matching prediction manifest. Results must remain separate for representative and challenge cohorts.
