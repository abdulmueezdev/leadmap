# Commercial validation v2

## Cohorts and methodology

Cohort A is the persisted 30-row Phase 3 representative sample. Selection was based on existing provider output across local business categories; it was not a random population sample. Cohort B is the persisted four-case challenge set. It is historical and intentionally small. Keep these cohorts separate. The commercial challenge target of 15–20 independently observed service-specific cases has not been met; no new live businesses were invented or labeled positive.

The developer reviewed persisted evidence. No independent human review, business confirmation or customer purchasing-intent evidence is represented in this evaluation. The positive-enriched challenge cases are not a representative prevalence denominator.

## Results

- Representative: 30 records; 19 audits, 8 completed, 1 partial, 10 failed, 11 no URL; 2 promising, 28 research-needed.
- Challenge: 4 records; 4 completed; 2 promising, 2 research-needed.
- Combined: 34 qualifications, 12 completed audits, 1 partial, 10 failed, 11 unaudited, 4 promising and zero qualified.
- Material positive service reference decisions: 0. Precision and recall are undefined (zero positive reference denominator). No confusion matrix may be inferred from developer parser agreement.
- Indeterminate identity/evidence: 16 audited identity-uncertain and 11 unaudited due to missing candidate URLs. Counts overlap the service-level ambiguity and are not additive.

The only surfaced signals are four performance investigation candidates and four minor metadata improvements. They are not material opportunities. Evidence sufficiency and business interest are unconfirmed. No acceptance target for ten real positive service decisions or 90% precision has been met.

## Owner review

Use this compact worksheet. Add independently reviewed references only after evidence and selection criteria are frozen.

| Cohort | Case reference | Service | Automated status | Developer reference | Rationale/source | Owner review |
| --- | --- | --- | --- | --- | --- | --- |
| A | hashed lead IDs in `evidence/phase3/commercial_serial/result.json` | per stored service | per stored result | not independently labeled | persisted audit and provider provenance | pending |
| B | four persisted challenge rows | per stored service | per stored result | not independently labeled | persisted public static audit | pending |

Do not publish personal contact details in this worksheet. The original cohort and persisted result remain the reproducibility sources. The sanitized owner artifacts are `evidence/phase3b/commercial-decisions-sanitized.json` (all 306 stored service assessments, with hashed business/evidence references and exact eligibility reasons) and `evidence/phase3b/owner-review-sheet.csv` (six representative/challenge examples). Regenerate with `scripts/sanitize_phase3b_results.py`.
