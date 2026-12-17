# Phase 3D commercial review runbook

## Purpose and current packet

This is a human evidence-adjudication tool. A reviewer decides whether cited, permitted evidence supports a material, plausible opportunity for the proposed service. A positive label is not buying intent, budget, or consent to marketing.

Build the private packet from previously retained Phase 3 records:

```sh
python3 scripts/build_phase3d_review_packet.py
```

The owner-only packet is written to `private_review/phase3d/review-queue.json` with owner-only directory/file permissions. `private_review/` is ignored by Git. The sanitized repository copy is `docs/engineering/evidence/phase3d/review-queue-sanitized.json`; the aggregate-only counts are in `review-queue-inventory.json`.

The current packet contains 12 purposeful diagnostic service decisions: four automated `promising`, four `low_opportunity`, and four `research_needed`. It separates representative and challenge cohorts. It does not expose business names, original candidate URLs, contacts, or historical developer review judgments. Source links are included only when the saved website observation was robots-permitted; query strings and fragments are stripped. The reviewer must recheck source permission and suppression before recording a label. The packet is not a random/representative sample and `metrics_eligible` is false.

No labels are prefilled. The example completed review at `evidence/phase3d/example-fixture-review.json` is synthetic test data, explicitly marked as not a real adjudication, and must never enter commercial metrics.

## Review steps

1. Use an approved private browser profile on a trusted workstation. Open `docs/engineering/review/phase3d-reviewer.html` locally and load the owner-only JSON packet. The page makes no network request by itself; clicking a public source link visits that site.
2. Review one service decision at a time. Check the proposed service, frozen automated classification, model/version digest, source provenance, audit status, identity confidence, cited evidence, and the scope/uncertainty statement. A failed or partial audit is not proof that a feature is absent.
3. Reopen an authorized source only where policy permits. Recheck suppression, data rights, and current identity. The interface warns when observation time is missing or older than 30 days.
4. Choose `positive`, `negative`, or `ambiguous`. Choose reviewer role (`owner`, `independent_reviewer`, or `developer self-review`) and judgment source. Developer self-review is excluded from reference metrics.
5. Enter a reviewer identity or approved pseudonym, an evidence-based rationale of at least 12 characters, and confirm the suppression/source-policy check. The interface records a UTC timestamp. Labels do not change automated qualification.
6. If correcting a review, save an edit rather than replacing the packet. The browser stores prior/current review values as local events. Export the reviewed JSON packet or CSV to an approved private location after each review session.
7. Keep completed packets and reviewer notes out of Git, shared logs, chat, and unapproved cloud storage. Browser local storage is neither encrypted nor tamper-proof; it is a convenience copy, not an authoritative audit log. Preserve the exported file in the organization's restricted review system.

## Metrics use

The diagnostic queue export preserves `metrics_eligible=false`; `scripts/evaluate_commercial_labels.py` rejects it after any review is entered. Do not report precision, recall, or accuracy from this queue. For commercial metrics, use cases selected before scoring under the frozen representative/challenge plans, set eligibility only through the approved study workflow, and keep cohorts separate. The evaluator requires frozen prediction timestamps, reviewer role/source, rationale, review event count, and review time after prediction freeze. It excludes developer labels and returns `null` for zero denominators.

No independent owner/reviewer labels have been obtained. Current commercial metrics therefore remain undefined; see the [protocol](COMMERCIAL_VALIDATION_PROTOCOL.md) and [Phase 3D report](PHASE_3D_REPORT.md).
