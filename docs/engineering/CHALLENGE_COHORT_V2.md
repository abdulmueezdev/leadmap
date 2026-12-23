# Challenge cohort v2 — Phase 3E enrollment plan

## Status

The historical challenge set contains four candidate businesses (28 historical service-decision rows). Phase 3E has **zero new challenge cases**, zero new frozen predictions, zero recorded rights-confirmed records, and zero suppression-cleared records in its enrollment inventory. The target remains 15–20 real cases, so at least 11 new businesses are needed to reach 15 and up to 16 to reach 20.

Do not count synthetic fixtures or the historical four as new Phase 3E enrollment. Existing challenge records remain historical candidates until the owner reconfirms evaluation rights, suppression status, and the pre-score frame.

## Required coverage

Select real cases across these eight dimensions, preserving all observed cases and uncertainty:

| Challenge dimension | Phase 3E coverage |
| --- | --- |
| Material opportunity candidate | Missing |
| Healthy website | Missing |
| Existing booking or ordering | Missing |
| Incomplete audit | Missing |
| Uncertain website identity | Missing |
| Missing provider URL | Missing |
| Minor technical issue | Missing |
| Service-category mismatch | Missing |

The aggregate [challenge enrollment inventory](evidence/phase3d/challenge-enrollment-inventory.json) likewise reports all eight dimensions missing. Do not create a technical deficiency, lower a qualification threshold, guess a website, or select cases after viewing predictions to fill these cells.

## Selection and source requirements

Before scoring, the owner must choose the offered service(s), categories and locations, selection rationale, target total, and sampling timestamp. Use authorized records with documented source/release/license, attribution, internal evaluation purpose and retention right. Confirm suppression clearance and any permission needed for website observation. Keep business names, websites, source notes, reviewer identities, and case-level rows in the approved private store.

For each case, freeze the selection reference and timestamp first. Then freeze the automated prediction, model/rule version, input digest, evidence references, audit state/identity state, source permission, and prediction time. Retain inaccessible, negative, ambiguous, missing-URL, and incomplete-audit cases in the denominator. A challenge sample is diagnostic and remains separate from representative metrics.

Validate an authorized private enrollment file with:

```sh
python3 scripts/validate_phase3d_enrollment.py <private-enrollment.csv>
```

Exit 2 means the entries are safe but still short of the 15–20 target or missing dimension coverage. Exit 1 means malformed or policy-incomplete records. Never use fixtures as challenge businesses.

## Owner request

Authorize at least 11 additional real cases (up to 16 to reach 20), with private rights and suppression references, and approve the pre-score frame that covers the eight dimensions. Appoint a genuinely independent reviewer. Keep the completed identifiable packet outside Git.
