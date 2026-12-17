# Phase 3E commercial review results

## Phase 3E enrollment result

There are zero newly enrolled Phase 3E representative businesses, zero newly enrolled Phase 3E challenge businesses, zero new frozen predictions, and zero owner or independent labels. The existing 12-case private packet is a purposeful diagnostic queue built from historical records; its review controls keep it ineligible for metrics. No labels were entered during this work.

## Historical baseline (not Phase 3E validation)

The previous historical cohort has 30 representative businesses producing 227 service-decision rows and four challenge businesses producing 28 rows. The Phase 3D evaluator found zero independent determinate labels in either cohort.

| Historical cohort | Businesses | Decision rows | Independent determinate labels | Coverage | Precision | Recall | Accuracy |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Representative | 30 | 227 | 0 | 0 / 227 = 0% | null (0 / 0) | null (0 / 0) | null (0 / 0) |
| Challenge | 4 | 28 | 0 | 0 / 28 = 0% | null (0 / 0) | null (0 / 0) | null (0 / 0) |

The historical metrics artifact is [`phase3d/commercial-metrics.json`](evidence/phase3d/commercial-metrics.json). It records zero TP, FP, TN, and FN because no eligible reference labels entered the confusion matrix; these zeros do not mean the classifier was correct or tested.

## Diagnostic packet

The current private diagnostic packet contains 12 historical cases: 7 representative-stratum and 5 challenge-stratum. It includes four automated promising candidates, four low-opportunity examples, and four research-needed examples. These are algorithmic selection strata, not human positive, negative, or ambiguous labels. The packet is purposefully selected and `metrics_eligible=false`. Its aggregate inventory reports 0 completed reviews and 0 independent labels: [`review-queue-inventory.json`](evidence/phase3e/review-queue-inventory.json).

The private reviewer can record `positive`, `negative`, or `ambiguous`, but only an authorized owner or independent reviewer with required evidence, rationale, identity/pseudonym, review time, suppression/source confirmation, and audit history can supply a reference label. Developer self-review and synthetic browser fixtures are excluded. Preserve previous review history. Rebuilds with changed frozen predictions require a new evaluation ID.

## Phase 3E metrics

| Phase 3E cohort | Enrolled businesses | Frozen predictions | Independent determinate labels | TP / FP / TN / FN | Coverage | Precision | Recall | Accuracy |
| --- | ---: | ---: | ---: | --- | --- | --- | --- | --- |
| Representative | 0 | 0 | 0 | Not measured | null (0 / 0) | null (0 / 0) | null (0 / 0) | null (0 / 0) |
| Challenge | 0 | 0 | 0 | Not measured | null (0 / 0) | null (0 / 0) | null (0 / 0) | null (0 / 0) |

Ambiguous labels: **0**. Unlabeled Phase 3E cases: **0 enrolled**. Qualified-lead yield, research-needed yield, and positive-opportunity yield by service are **not measured** because there are no newly enrolled, independently reviewed Phase 3E cases. Recall remains undefined without independent positive references; precision remains undefined without predicted positives and eligible labels.

For future eligible reviews, precision is `TP / (TP + FP)`, recall is `TP / (TP + FN)`, and accuracy is `(TP + TN) / determinate scored cases`. Coverage reports the numerator and denominator of determinate independent labels with supported binary predictions. A zero denominator yields `null`; ambiguous, unlabeled, developer-reviewed, and diagnostic-queue cases do not enter the confusion matrix.

Do not infer accuracy, conversion, demand, buying intent, or commercial performance from fixture tests, technical website findings, parser agreement, the diagnostic packet, or the live provider timeout.
