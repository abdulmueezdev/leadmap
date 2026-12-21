# Commercial validation protocol

## Study state

The protocol is frozen for Phase 3D, but the required independent reviews and expanded challenge enrollment remain outstanding. The historical data contains 30 representative businesses and 4 challenge businesses, expanded into 227 representative and 28 challenge service-decision slots. No new representative cohort, additional challenge businesses, or independent owner/reviewer labels were obtained in this phase.

The Phase 3D 12-row review queue is a purposeful diagnostic selection of four automated promising candidates, four low-opportunity examples, and four research-needed examples. It is useful for discovering workflow/evidence issues; it is not a random sample and is explicitly ineligible for commercial metrics. Do not infer precision, recall, or conversion rates from it.

## Enrollment, selection, and cohort separation

- Select the representative and challenge cases under a written sampling frame before viewing their automated predictions. Record the plan ID/time, provider/release, rights basis, category/location frame, and selection time. Never silently replace an inconvenient or unexpected case after scoring.
- Keep representative and challenge cohorts separate in storage and every metric. The challenge cohort target is 15–20 real cases; the eight predefined challenge dimensions are listed in [the enrollment guide](CHALLENGE_COHORT_ENROLLMENT.md).
- Confirm source license, attribution, retention purpose, suppression status, identity and permitted observation before enrollment. Use previously retained licensed Overture data or explicitly authorized user-supplied records. Do not use restricted Google Places data or fabricate cases/findings.
- For selected real cases, freeze the automated prediction, model/version, input snapshot digest, evidence references, and UTC freeze time before reviewers see the result. A material input/model change requires a new version and freeze.
- Keep contactability, technical evidence, service fit, and buying intent distinct. A technical issue is not proof of a buying need; a positive review is not buying intent, budget, or marketing consent.

## Reference labels

An `owner` or `independent_reviewer` may label each eligible case `positive`, `negative`, or `ambiguous`, with reviewer role/identity or approved pseudonym, judgment source, brief evidence-based rationale, suppression/policy confirmation, UTC review time, and edit history. The prediction must be frozen before review. Choose ambiguous when identity, evidence, or observation scope is insufficient. A developer self-review may help debug the process but is excluded from reference metrics.

The [Phase 3D runbook](COMMERCIAL_REVIEW_RUNBOOK.md) describes the local private review UI and packet. Its local-storage event history is editable and not tamper-proof; retain authoritative review exports in an approved restricted system. Never commit identifying review notes or contacts.

## Metrics

For each cohort, report exact true positives, false positives, true negatives, false negatives, determinate independent labels, ambiguous labels, unlabeled cases, unscored automated cases, abstentions, coverage, precision, conditional recall, end-to-end qualification recall, positive-reference coverage, and accuracy. Include every numerator and denominator and the frozen selection frame. Overall coverage is the share of enrolled cases with both an independent determinate label and a supported automated binary prediction; it is separate from positive-reference coverage and accuracy.

The evaluator uses these distinct measures:

- **Conditional recall** is `TP / (TP + FN)` among positive-reference cases with a decisive binary prediction. Positive cases with an automated abstention are outside this denominator.
- **End-to-end qualification recall** is `TP / all eligible independent positive references`. An automated abstention on a positive reference counts as a missed qualification.
- **Positive-reference coverage** is `positive references with a decisive binary prediction / all eligible independent positive references`.
- **Precision** is `TP / (TP + FP)`. **Accuracy** is `(TP + TN) / scored cases`.

The first three measures satisfy `end-to-end recall = conditional recall × positive-reference coverage` when their denominators are nonzero. Automated `promising`, `research_needed`, and `unlabeled` states are reported as abstentions. Ambiguous reviewer labels, unlabeled cases and developer labels do not enter the positive-reference denominator; each is disclosed separately. A zero denominator yields `null`, never a favorable zero or 100%.

Eligible submissions require the immutable enrollment and prediction manifest ID and checksum, case ID, cohort, service, prediction, freeze time, and prediction digest to match. The evaluator rejects missing, duplicate, unknown, changed, diagnostic (`metrics_eligible=false`) or post-review-frozen cases and requires one submission row for every manifest case. The Phase 3D purposeful packet remains ineligible. Historical metric files are not retroactively reinterpreted under this schema.

## Current baseline

The Phase 3D sanitized metrics file, `evidence/phase3d/commercial-metrics.json`, re-evaluates the existing Phase 3C sheet and reports 0 independent determinate labels from 227 representative and 28 challenge service-decision slots. Coverage is `0/227` and `0/28`; precision, recall, and accuracy are `null` with zero denominators. No independent TP/FP/TN/FN can be established. This is a historical baseline, not Phase 3D evidence of commercial accuracy. Recompute only from the authorized, completed eligible review export; do not edit historical rows to simulate new enrollment.

Phase 3I later froze 30 representative and 20 separate exploratory Lahore restaurant cases and predictions. All 50 predictions were `research_needed`; there are still zero independent labels and zero positive references, so both cohort coverage values are zero and conditional recall, end-to-end qualification recall, positive-reference coverage, precision and accuracy remain `null`. The full sanitized result and its limits are in [Phase 3I commercial validation results](COMMERCIAL_VALIDATION_RESULTS.md). Phase 3I review submissions must include both the immutable pre-score enrollment and its matching prediction manifest.
