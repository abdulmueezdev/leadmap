# Commercial review runbook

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

The diagnostic queue export preserves `metrics_eligible=false`; `scripts/evaluate_commercial_labels.py` rejects it. Do not report commercial metrics from this queue. For eligible review, first freeze an enrollment and prediction manifest from owner-authorized cases:

```sh
python3 scripts/freeze_commercial_manifest.py \
  private_review/phase3f/intake.json \
  private_review/phase3f/enrollment-predictions.json
```

The freezer requires explicit source-rights and study-authorization references, suppression clearance, a preselection plan, and ordered selection/enrollment/prediction/freeze timestamps. It writes a new file once with mode `0400` under the Git-ignored `private_review/` directory. It refuses to overwrite the frozen manifest. Do not put names, contact data, URLs or reviewer notes in the public repository.

### Phase 3I review packet and separate enrollment binding

Phase 3I stores the pre-score enrollment and post-enrollment prediction manifest as two distinct, immutable owner-only files. The corrected packet uses random one-use aliases and an order independent of both manifests. It removes cohort/prediction, model, sampling, stratum, audit-status, DNS-status and page-count metadata. Its separate support file contains the alias map, local business names and only citations to successful robots-allowed pages. Underlying evidence availability varies, so perfect cohort blindness is not claimed.

The owner prepares or refreshes the pinned packet locally:

```sh
python3 scripts/prepare_phase3i_review_packet.py \
  --private-dir "/path/to/Time-Machine-excluded/private_review/phase3i"
```

This command refuses manifests that do not match the frozen Phase 3I enrollment and prediction checksums. Keep the packet and support file in the excluded, owner-only pilot folder. Never attach them to an issue, commit them, put them in cloud-synced storage, or share them before the owner has appointed a real willing independent reviewer and repeated the current rights/suppression checks.

The reviewer completes [the appointment form](PHASE_3I_REVIEWER_APPOINTMENT.md). After the owner records the decision in the private appointment receipt, the reviewer opens [the local review page](review/phase3i-reviewer.html) with the appointment receipt, randomized packet and support file. The page shows one case at a time, accepts separate evidence checks for identity, operating status, website association and service fit, and records requests for owner-supervised local lookups. It does not make background network requests or contact businesses. Export only to a restricted local location covered by the existing deletion deadline.

After a complete review is genuinely submitted, the owner uses the binder below. It checks the packet/support/submission binding, owner appointment and reviewer attestations, exact 50-case alias set, both immutable manifest checksums, case membership, freeze timestamps, and reviewer evidence fields before it invokes the cohort evaluator. It writes a private CSV and per-cohort metrics file; do not alter predictions or thresholds:

```sh
python3 scripts/bind_phase3i_reviews.py \
  --packet "/path/to/private_review/phase3i/review-packet-<id>.json" \
  --support "/path/to/private_review/phase3i/review-support-<id>.json" \
  --appointment "/path/to/private_review/phase3i/owner-appointment.json" \
  --submission "/path/to/restricted-local/phase3i-review.json" \
  --enrollment "/path/to/private_review/phase3i/enrollment-<run>.json" \
  --predictions "/path/to/private_review/phase3i/predictions-<run>.json" \
  --output-dir "/path/to/private_review/phase3i"
```

Every case must appear once. The binder reveals cohort and prediction fields only after the full review is submitted, then sends the bound rows to the evaluator. A changed enrollment or prediction is rejected; never edit either frozen file. Keep representative and exploratory challenge metrics separate. The challenge draw does not establish coverage of each named challenge dimension.

The reviewer never copies manifest IDs, cohorts, predictions, or digests into the blinded form. The owner-side binder adds these values from the validated frozen manifests, so the evaluator can enforce exact matching without showing them during review. Direct CSV evaluation remains available for existing non-Phase-3I reviews:

```sh
python3 scripts/evaluate_commercial_labels.py \
  private_review/phase3f/reviews.csv \
  --manifest private_review/phase3f/enrollment-predictions.json
```

For each cohort it reports conditional recall, end-to-end qualification recall, positive-reference coverage and abstentions separately. It excludes ambiguous and developer labels from positive-reference denominators, includes eligible positive-reference cases with abstaining predictions in end-to-end recall, and returns `null` for zero denominators. See the updated [commercial validation protocol](COMMERCIAL_VALIDATION_PROTOCOL.md).

No independent owner/reviewer labels have been obtained. Current commercial metrics therefore remain undefined; see the [protocol](COMMERCIAL_VALIDATION_PROTOCOL.md) and [Phase 3D report](PHASE_3D_REPORT.md).
