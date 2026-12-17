# Phase 3C commercial validation protocol

## Protocol state

The evaluation rules and review data format are frozen for Phase 3C. The repository does **not** contain a newly enrolled representative cohort or an expanded challenge cohort. No new live Overture query was run. The available cohort remains 30 representative and 4 challenge businesses; re-labeling it would not satisfy the directive's new-cohort target.

## Enrollment and separation

- Representative target: approximately 30 newly selected businesses across declared geographies and categories, selected without inspecting predicted outcome; record selection frame, source release, license, lawful use, and date before computing predictions.
- Challenge target: 15–20 independently identifiable cases, selected across material opportunity, healthy site, existing capability, ambiguous result, uncertain identity, missing URL, and partial or inaccessible audit conditions. Keep them separate from representative metrics.
- Freeze selection criteria, business identifiers, service applicability, and source permissions before scoring. Do not use generated fixtures as live businesses or label unavailable pages as defects.
- Do not query Overture again merely to make the count. Use persisted licensed records where sufficient; if a new sample is needed, owner must approve source scope and rights first.

## Frozen prediction classes

For each service-level row, preserve the Phase 3C automated class, model version, input digest, evidence references, and freeze time before reviewer access. The metrics tool maps `qualified` to predicted positive; `low_opportunity`, `outside_target`, and `excluded` to predicted negative. `promising`, `research_needed`, and `unlabeled` are not determinate automated predictions and are excluded from confusion-matrix counts while reducing coverage.

## Independent labels and measures

An owner or independent reviewer assigns `positive`, `negative`, or `ambiguous`, records rationale, reviewer identity, and UTC review time after the automated prediction is frozen. `positive` means the cited, authorized observations support a material service opportunity; it does not mean the business is willing to buy. Buying interest requires separate direct evidence and is not inferred by this study. Developer self-review cannot be used as reference truth.

`scripts/evaluate_commercial_labels.py` reports TP, FP, TN, FN, precision, recall, accuracy, and coverage per cohort. Precision/recall/accuracy are `null` when their denominators are zero. Ambiguous reviewer labels and ambiguous automated predictions are disclosed separately. Every reported metric must include numerator, denominator, cohort selection and number of omitted/ambiguous rows.

## Current baseline

Historical Phase 3 data has 227 representative and 28 challenge service decision slots. The recorded automated classes are 0 `qualified`, 0 independent positive labels, 0 false positives/negatives that can be established from independent references. The old Codex review has 23 negative and 232 ambiguous service decisions; these are developer review, not independent labels. The resulting independent precision and recall are undefined. This cohort is neither new nor sufficiently large to establish commercial sensitivity.

The [owner review sheet](evidence/phase3c/owner-review-sheet.csv) contains pseudonymous service-level rows from the existing data with predictions frozen at the Phase 3B checkpoint; the reviewer fields remain blank. It is a practical review aid, not a new cohort or a claim of validation. Re-open the authorized source before adjudication because historical pages may have changed.
