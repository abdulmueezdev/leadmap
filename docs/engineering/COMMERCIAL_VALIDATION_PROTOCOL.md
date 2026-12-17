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

For each cohort, report exact true positives, false positives, true negatives, false negatives, determinate independent labels, ambiguous labels, unlabeled cases, unscored automated cases, coverage, precision, recall, and accuracy. Include numerator and denominator and the selection frame. Coverage is the share with both an independent determinate label and a supported automated binary prediction; report it separately from accuracy.

Precision is `TP / (TP + FP)`, recall is `TP / (TP + FN)`, and accuracy is `(TP + TN) / scored cases`. A zero denominator yields `null`, never a favorable zero or 100%. If no positive predictions exist, positive precision remains `null`; it is not a success. Only independent determinate labels enter the confusion matrix. Purposeful diagnostic packets (`metrics_eligible=false`) are rejected by `scripts/evaluate_commercial_labels.py`; ambiguous reviewer labels and developer labels are disclosed separately.

## Current baseline

The Phase 3D sanitized metrics file, `evidence/phase3d/commercial-metrics.json`, re-evaluates the existing Phase 3C sheet and reports 0 independent determinate labels from 227 representative and 28 challenge service-decision slots. Coverage is `0/227` and `0/28`; precision, recall, and accuracy are `null` with zero denominators. No independent TP/FP/TN/FN can be established. This is a historical baseline, not Phase 3D evidence of commercial accuracy. Recompute only from the authorized, completed eligible review export; do not edit historical rows to simulate new enrollment.
