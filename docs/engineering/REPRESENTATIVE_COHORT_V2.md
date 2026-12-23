# Representative cohort v2 — Phase 3E enrollment plan

## Status

**Blocked before enrollment.** Phase 3E has zero new representative businesses and zero frozen predictions. The historical dataset contains 30 businesses expanded into 227 service-decision rows. Those rows are retained as historical diagnostics; they are not reclassified as a newly enrolled Phase 3E representative sample.

The historical cohort predates this phase's owner-approved offered-service list, pre-score selection frame, and private source-rights/suppression attestations. A qualifying provider license alone does not establish that the owner approved this specific internal evaluation, sampling frame, or website observation.

## Target and frame

Target approximately 30 real businesses, selected before automated qualification is run. Before selection, the owner must approve and record:

- the exact service or services LeadMap will evaluate;
- supported business categories and cities/locations;
- provider and data release, field-level retention rights, attribution, purpose, and retention period;
- sample size and pre-score selection method, including how categories and locations will be represented;
- plan identifier, timezone-aware approval and selection times;
- private rights-confirmation and suppression-clearance references;
- whether website observation is permitted for each selected record.

Preserve every business selected under the frame. Keep negative, inaccessible, uncertain, missing-website, and incomplete-audit cases in the denominator. Do not replace cases after seeing scores. A missing website value is unknown, not evidence of website absence.

## Records and privacy

Use appropriately licensed, previously retained records only after the owner confirms the evaluation purpose and retention rights, or use owner-supplied records with documented authorization. The existing workflow accepts approved Overture licenses and excludes prohibited Google Places storage. Keep names, exact source notes, private case references, contacts, and rights attestations in the approved private store. The public evidence folder contains aggregate counts only.

For each selected business, record privately: a pseudonymous case reference; source/release/license and attribution; service; category/location; selection plan and selected time; rights and suppression references; website observation permission; and later, the frozen input digest, model/rule version, prediction, evidence references, audit completeness, and freeze time. Freeze all businesses before presenting predictions to a reviewer.

## Current aggregate

| Measure | Phase 3E result |
| --- | ---: |
| Target businesses | Approximately 30 |
| Newly enrolled businesses | 0 |
| Newly frozen predictions | 0 |
| Independent determinate labels | 0 |
| Diagnostic packet cases from historical data | 7 representative-stratum |

See [cohort-status.json](evidence/phase3e/cohort-status.json) and the aggregate-only [review-queue-inventory.json](evidence/phase3e/review-queue-inventory.json). Diagnostic packet cases are not enrolled sample records and cannot be used to estimate representative accuracy or yield.

## Enrollment validator

Fill the current private enrollment template only after authorization, and keep the filled file outside the public repository. Run:

```sh
python3 scripts/validate_phase3d_enrollment.py <private-enrollment.csv>
```

The validator rejects unapproved providers/licenses, missing rights or suppression clearance, unsafe URLs, duplicate case references, selection plans made after scoring, and missing challenge dimensions. Its exit code 2 means safe so far but still short or incomplete; exit 1 means unsafe or malformed data. Freeze predictions only after the selection frame and all required records pass.

## Owner decision required

Choose the offered service(s), approve the category/location frame and sampling method, and confirm the source release/retention purpose and suppression/observation permissions. No representative enrollment is claimed until that approval is recorded privately and selection precedes scoring.
