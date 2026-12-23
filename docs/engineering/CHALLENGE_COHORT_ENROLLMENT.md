# Phase 3D challenge cohort enrollment

## Current state

The frozen challenge cohort contains four businesses. The target is 15–20 cases, so 11–16 additional real cases are required. No new cases were enrolled, no new Overture discovery query was run, and no synthetic fixture has been counted. `evidence/phase3d/challenge-enrollment-template.csv` is header-only. Its sanitized `challenge-enrollment-inventory.json` reports zero new records, four existing records, missing coverage for all eight challenge dimensions, and `ready_to_freeze_predictions=false`.

## Frozen sampling frame

The selection plan must be recorded before automated scoring. Reach the 15–20 total without silently replacing cases after seeing predictions. Cover all of these challenge dimensions:

- material opportunity candidate;
- healthy website;
- existing booking or ordering;
- incomplete audit;
- uncertain identity;
- missing provider URL;
- minor technical issue;
- service-category mismatch.

Record the category/location sampling plan, case selection time, and source release. Keep each case in the challenge cohort even if later review is inconvenient or the prediction is unexpected. Keep these results separate from the representative cohort.

## Lawful enrollment and data controls

Only use permitted Overture Places records with an approved `CDLA-Permissive-2.0` or `CC0-1.0` license, or explicitly authorized owner-supplied records supported by an owner attestation or written authorization. Confirm attribution and the right to retain the fields for internal evaluation. Google Places data is not permitted by this workflow.

For every real case, record a pseudonymous case/source reference, provider/release/license, attribution, private rights-confirmation reference, category/location, suppression clearance, selection plan ID and timezone-aware timestamps. Website URLs are optional: public HTTP(S) domain URLs must have no embedded credentials, query/fragment, nonstandard port, local/test domain, or IP literal. A URL also requires explicit observation and retention permission; otherwise leave it blank and record a no-URL reason. Follow robots policy and the existing bounded, serial website-audit process. Do not collect contact details into the enrollment sheet or public evidence.

`scripts/validate_phase3d_enrollment.py <private-enrollment.csv>` checks the fixed schema, rights/provider allowlist, suppression, URLs, unique pseudonyms, selection-plan timing, and challenge-dimension coverage. A prediction freeze timestamp may be added only after selection, and must follow `selected_at`. The command prints aggregate counts only; it returns exit 2 when the enrollment is safe so far but still short or missing dimension coverage, and exit 1 for unsafe/incomplete rows. Keep the filled CSV in the approved private location; the checked-in template and inventory contain no row identifiers or URLs.

## Owner action to unblock

The current owner must supply or authorize at least 11 additional real, licensed cases (up to 16 to reach 20) and a pre-score selection frame. If source rights, suppression status, or observation permission cannot be established, exclude the case and document the aggregate reason. Do not fill the target with invented companies, guessed websites, or synthetic fixtures. Freeze eligible cases only after the selection plan passes review; then freeze predictions before independent adjudication.
