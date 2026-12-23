# Phase 3E supervised trial report

## Trial boundary

This phase verified the owner's local workflow using disposable authentication, a disposable database, and synthetic fixture records. The test journey did not treat fixtures as real businesses, real provider responses, human labels, or commercial positives. No production credentials were used, no messaging was enabled, and no production deployment was requested or performed.

## Verified fixture journey

The browser regression exercised the following flow:

1. Sign in to the isolated test account and confirm its dashboard starts empty.
2. Choose **technical SEO**, **dentists**, and the supported **Manchester, UK** location; select the local fixture source.
3. Run fixture discovery and review research candidates. The local fixture returns three synthetic business records.
4. Open lead detail and inspect provider fields, website-association uncertainty, website evidence, and audit results.
5. Record user-attested research separately from independently verified website identity; save and recalculate qualification with a selected profile.
6. Review the private offline packet using a synthetic browser fixture. The UI supports positive, negative, and ambiguous labels with provenance, rationale, timestamp, append-only edit history, and JSON/CSV export. No real owner/reviewer labels were entered.
7. Suppress a fixture business from the detail page without any outreach UI, reload, and confirm the suppression status remains visible while qualification/research controls are hidden. The sanitized browser result is [here](evidence/phase3e/regression/suppression-browser.txt).
8. Restart the API/worker and reload the browser to verify durable state.

The regression also checks source-link policy, stale evidence warnings, suppression policy, reviewer history, evaluation-ID isolation, formula-safe CSV export, tenant boundaries, and serial audit execution. See [`evidence/phase3e/regression`](evidence/phase3e/regression) and the reviewer UI regression log.

## Live provider result

The separate live smoke used Overture Places release `2026-11-18.0`, plumbers, Manchester, and a maximum of five rows. Attempt one timed out after 90.014 seconds; attempt two timed out after 90.025 seconds. The saved scan ended in `failed` with error category `provider_timeout`. It produced zero business rows and zero membership records. API/worker restart readback succeeded, and all cleanup checks were zero. The exact sanitized aggregate is [provider-attempt.json](evidence/phase3e/provider-attempt.json).

Exact provider command, exit **1**:

```sh
LEADMAP_PGPORT=55612 LEADMAP_REDISPORT=56612 LEADMAP_APIPORT=18192 \
LEADMAP_FRONTEND_PORT=14722 LEADMAP_AUTHPORT=14723 ./scripts/verify_local.sh provider
```

This result means the real-record journey did not proceed. No live provider success, business identity, website identity, commercial opportunity, or positive label is claimed.

## Product changes for trial readiness

- Lead detail calls the historical numeric score a legacy discovery score and says it is not an opportunity rating.
- Suppression can be recorded from lead detail without opening an outreach action. The tenant-scoped detail response shows suppression reason and timestamp, and the UI hides qualification, research, and audit panels for a suppressed business.
- The lead-detail email-draft panel was removed from the supervised detail flow. No messaging was sent or enabled.
- The repaired defects were limited to the supervised trial: suppression placement/status, suppression-aware detail behavior, and reviewer evaluation-state isolation when frozen predictions change.
- The private reviewer displays its evaluation ID. Same-input packet rebuilds preserve review history; changed frozen inputs archive the old packet and use a new evaluation ID. Existing reviewer state cannot bleed into a new evaluation.
- Private packet files are written with mode `0600` inside a `0700` directory. Public evidence includes aggregates only; no reviewer identity, note, source URL, or business case row is included.

## Current study state

- Phase 3E representative businesses enrolled: **0**.
- Phase 3E challenge businesses enrolled: **0**; four historical candidate cases remain outside the new enrollment count.
- New Phase 3E predictions frozen: **0**.
- New independent or owner determinate labels: **0**.
- Existing private diagnostic queue: **12 cases** (7 representative-stratum, 5 challenge-stratum), explicitly ineligible for commercial metrics; completed reviews: **0**.
- Live authentication checks: **0**.

The existing historical cohort has 30 representative businesses (227 service-decision rows) and four challenge businesses (28 rows). Because it was not newly enrolled under a Phase 3E pre-score selection frame with a newly documented source-rights review, it is not reported as a Phase 3E cohort. See [cohort-status.json](evidence/phase3e/cohort-status.json).

## Owner approval request

Before enrollment, the owner must provide or approve: the offered service list; supported category/location frame; pre-score selection method and timestamp; Overture release/field retention and study-purpose authorization or other licensed records; source attribution; suppression clearance; website observation permission where required; and private references for the rights/suppression attestations. Supply about 30 representative businesses and at least 11 new challenge businesses, retaining every selected case regardless of predicted score or later evidence availability. Then appoint the owner adjudicator and an independent reviewer. Do not create sample cases, reviewer identities, or labels to fill a target.

Production remains blocked until the credential incident is closed and live authentication is authorized and verified. The branch ruleset remains an owner/admin action.
