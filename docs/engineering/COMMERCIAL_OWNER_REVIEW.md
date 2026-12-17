# Commercial owner review workflow

## Files

- Review rows: `docs/engineering/evidence/phase3c/owner-review-sheet.csv`
- Rebuild from the fixed Phase 3 baseline: `python3 scripts/build_phase3c_owner_review.py`
- Evaluate completed labels: `python3 scripts/evaluate_commercial_labels.py <review.csv> --output <metrics.json>`

The sheet contains 255 service-level decisions derived from the old 30 representative / 4 challenge businesses. Each row has a pseudonymous case ID, category and location, service, persisted audit reference, evidence references where available, frozen automated class, freeze timestamp and limitations. Reviewer class, rationale, identity and timestamp are intentionally blank. The sheet contains no business names, candidate domains, contact values, or developer self-review labels.

## Reviewer steps

1. Keep the prediction and evidence-reference columns unchanged. If a row is changed or a prediction is recomputed, create a new version and freeze it before review.
2. Resolve the audit reference in the authorized LeadMap tenant. Check that the page or observation is currently accessible and permitted for this purpose. Record the actual page/observation reference in reviewer rationale without copying contact data into the repository.
3. Classify the service decision as `positive`, `negative`, or `ambiguous`. Positive requires evidence for a material service opportunity; visible technical characteristics alone do not prove buying interest.
4. Add a concise evidence-based rationale, reviewer identity, and timezone-aware UTC timestamp. Leave the row ambiguous if identity or observation scope is insufficient.
5. Save the completed sheet in the approved restricted location. Do not commit a version containing names, URLs, contact details, or other unapproved business data. Export only sanitized metric aggregates for repository evidence.
6. Run the metrics utility. It fails on duplicate/missing IDs, invalid labels, absent reviewer/timestamp, or a timestamp earlier than prediction freeze.

## Present limitation

No independent labels have been entered. This sheet is prepared from the historical cohort only. Obtain owner approval and newly selected licensed cases to meet the 30-business representative and 15–20-case challenge targets. Independent accuracy and commercial sensitivity remain unproven.
