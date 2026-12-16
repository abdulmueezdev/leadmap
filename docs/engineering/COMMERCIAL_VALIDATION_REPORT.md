# Phase 3 commercial validation

The study fixed 30 representative archive records and four challenge records before any Phase 3 output. The representative group used round-robin selection across case-normalized city and discovery category strata, with stable hash ordering inside each stratum. The retained discovery slices support coverage of these archived records. They do not establish market prevalence. The challenge group was selected separately from prior cases with possible improvements, healthy observed capabilities and association uncertainties. No record was replaced after inspection.

The representative sample includes 12 dentists, five restaurants, eight plumbers and five roofers across Manchester and Lahore. Eleven had no retained candidate website. The study retained those eleven in the denominator and attempted static inspection of all 23 eligible candidates across both groups. Each case has licensed source provenance. Retained public telephone values were omitted from the reproduction manifest, so contactability may be underestimated where a current licensed phone was otherwise available.

## Website and qualification outcomes

| Results | Representative | Challenge |
| --- | ---: | ---: |
| Enrolled businesses | 30 | 4 |
| Website information unavailable | 11 | 0 |
| Complete static audit | 8 | 4 |
| Partial audit | 1 | 0 |
| Failed audit | 10 | 0 |
| Corroborated audit identity | 5 | 2 |
| Qualified | 0/30 | 0/4 |
| Promising | 2/30 | 2/4 |
| Research needed | 28/30 | 2/4 |

The 10 failed audits recorded four DNS failures, four explicit robots restrictions, one unavailable robots policy and one forbidden response. The partial retained successful evidence after a page-scope failure. The engine persisted eight Phase 2 recommendation records in the study, comprising four narrowly scoped metadata improvements and four performance verification prompts. All 34 Phase 3 qualifications and all 23 audits reconciled after API and worker restart.

## Commercial review

The developer applied a conservative scope-based rubric to evidence independently of the engine phase output within the comparison script. This is developer self-review assisted by structured observations. It provides no independent human adjudication or field measurement. A negative label applies to the inspected service scope. A separate owner worksheet leaves its assessment cells blank.

| Metric | Representative | Challenge |
| --- | ---: | ---: |
| Relevant service decisions | 227 | 28 |
| Determinate | 17/227 (7.5%) | 6/28 (21.4%) |
| Ambiguous | 210/227 | 22/28 |
| Determinate material positives | 0 | 0 |
| Evidence-supported recommendation precision | 0/0 undefined | 0/0 undefined |
| Evidence-supported recommendation recall | 0/0 undefined | 0/0 undefined |
| Qualification precision | 0/0 undefined | 0/0 undefined |
| Qualification recall | 0/0 undefined | 0/0 undefined |
| Observed FP / FN on determinate service decisions | 0 / 0 | 0 / 0 |

No live case met the proposed ten-positive threshold. The high ambiguous rate follows from missing websites, access restrictions, uncertain candidate associations and service-specific facts that static pages cannot settle. Positive synthetic qualification cases verify deterministic behavior only. Some observed performance and metadata work is plausible, but those signals cannot establish purchase intent or a material commercial opportunity. Full decision metrics include per-service denominators, relevant finding references and rationale.

- [Fixed licensed cohort](cohorts/qualification-cohorts-v1.json)
- [Serial live study and database receipt](evidence/phase3/commercial_serial/result.json)
- [Developer evaluation and per-service counts](evidence/phase3/commercial-accuracy.json)
- [Owner adjudication worksheet](evidence/phase3/commercial-owner-review.csv)
- [CDLA license notice](../licenses/CDLA-Permissive-2.0.txt)

## Developer review notes

The seven corroborated candidates all served a verified TLS homepage with a document title. AT Central Heating, Made Dental and Conclusive Property Services lacked a homepage meta description in the preserved observation. That supports metadata review, with ranking and commercial materiality left open. City Centre Maintenance, Whitefield Dental, S & M Plumbing & Heating and Adept Roofing had both homepage fields. Made Dental and Whitefield Dental already showed public booking links. These observations support suppressing duplicate booking offers in the inspected scope. Performance prompts retained the site's sampled HTML timing or body size and require a separate investigation.

The static comparison re-fetched 39 allowed pages. Its separate parser agreed on 351 of 351 determinate observations, with 285 true positives, 66 true negatives, zero false positives and zero false negatives. Another 54 of 405 observations were ambiguous or unverifiable, for 86.7% determinate coverage. This is developer-run parser agreement. Independently adjudicated human observation accuracy remains unavailable. See the [static comparison](evidence/phase3/static-accuracy.json).
