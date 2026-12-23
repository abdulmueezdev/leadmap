# Phase 3E — Supervised product trial and commercial validation

**Status:** Engineering recovery and local trial verification complete. Real-business enrollment, independent adjudication, live authentication, and production clearance remain blocked on owner action and provider availability.

## Checkpoint and branch

- Repository: [`abdulmueezdev/leadmap`](https://github.com/abdulmueezdev/leadmap)
- Development branch: `codex/phase3e-supervised-validation`
- Required Phase 3D parent: `b16ff321044d651f8df0bdb297e4ddffeb055e37`
- Verified implementation checkpoint: `9cf916886e3c4ff38659ab51d623dff41096b9c1`
- The Phase 3E branch was created from that exact checkpoint. Phase 3D history was not rewritten. The GitHub API showed `main` and Phase 3D had diverged, so no main-branch changes were incorporated.
- The implementation checkpoint's [GitHub Actions run #6](https://github.com/abdulmueezdev/leadmap/actions/runs/50104968213) completed successfully; the `verify` job passed.
- No merge or deployment was performed.

## Delivered

- Made suppression available from the lead detail header without an outreach action. Suppressed leads show their recorded state and are excluded from active qualification and research surfaces.
- Repaired the trial-specific defects found: suppression was only reachable inside the removed outreach panel; lead detail did not report a tenant's suppression state; and the offline reviewer reused saved labels across changed predictions because it keyed storage only by a static packet ID.
- Clarified that the historical score is not an opportunity rating or buying-interest assessment.
- Added tenant-scoped suppression status to lead detail reads and refreshed the detail query after suppression.
- Made the offline reviewer show the active evaluation ID. Browser state is keyed by evaluation, preventing saved labels from carrying to changed predictions.
- Rebuilds preserve review history for identical frozen inputs and archive the previous private packet before writing changed predictions. Private packet and directory permissions remain `0600` and `0700`.
- Added staged-index and outgoing-object modes to the redacted secret scanner. Added focused tests for outgoing and staged-only blobs.
- Added a Phase 3E evidence target to the local verifier and evidence packager.

## Trial outcome

The complete isolated fixture journey passed: service selection, category and supported-location selection, fixture discovery, research-candidate review, lead detail, website evidence, manual investigation, qualification history, owner-review controls and export, suppression, reload, and durable state after API/worker restart. The fixture journey is not evidence of live discovery or commercial accuracy.

The live Overture smoke used the pinned `2026-11-18.0` release for plumbers in Manchester. Both bounded query attempts timed out after 90 seconds. The scan ended `failed`; it returned zero business rows and persisted zero memberships. Restart readback succeeded and cleanup returned all task, queue, reservation, child-process, and query-directory counts to zero. See [sanitized provider attempt](evidence/phase3e/provider-attempt.json).

Exact live-provider command, exit **1**:

```sh
LEADMAP_PGPORT=55612 LEADMAP_REDISPORT=56612 LEADMAP_APIPORT=18192 \
LEADMAP_FRONTEND_PORT=14722 LEADMAP_AUTHPORT=14723 ./scripts/verify_local.sh provider
```

No newly enrolled Phase 3E businesses or frozen predictions exist. The historical 30-business representative set and four-business challenge set are reported only as historical baselines. The existing private 12-case queue remains diagnostic and is not eligible for accuracy metrics. No human or independent labels were entered.

## Verification

Final local command, exit **0**:

```sh
LEADMAP_EVIDENCE_PHASE=phase3e \
PUPPETEER_EXECUTABLE_PATH="$PWD/.toolchains/puppeteer/chrome/mac_arm-150.0.7871.24/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" \
LEADMAP_PGPORT=55612 LEADMAP_REDISPORT=56612 LEADMAP_APIPORT=18192 \
LEADMAP_FRONTEND_PORT=14722 LEADMAP_AUTHPORT=14723 ./scripts/verify_local.sh
```

The run passed 122 backend tests, 18 frontend tests across 7 files, lint, build, compilation, fresh and upgrade migrations, duplicate-row guard, 17/17 API/browser integration scenarios, tenant RLS, worker recovery, restart persistence, the suppression browser flow, and the offline reviewer browser flow. It also passed checksummed actionlint v1.7.12 and workflow policy validation. The frontend retains the existing large-chunk advisory (676.93 kB JavaScript, 191.62 kB gzip).

Sanitized run evidence is under [`evidence/phase3e/regression`](evidence/phase3e/regression), including the [suppression browser check](evidence/phase3e/regression/suppression-browser.txt). It contains only allowlisted schema summaries, status counts, network paths, and synthetic-fixture screenshots.

The current-tree, staged-index, and outgoing-object secret scans passed. The reachable-history scanner still exits **1** with 1,197 redacted path/line/category matches, the known historical incident. No candidate values were printed or used. The owner credential incident and live authentication checks remain open.

The verified pre-push scans were:

```sh
python3 scripts/secret_audit.py --worktree
python3 scripts/secret_audit.py --staged
python3 scripts/secret_audit.py --outgoing-from b16ff321044d651f8df0bdb297e4ddffeb055e37
python3 scripts/secret_audit.py --history
```

The first three exited **0** on the implementation checkpoint. The history scan exited **1** with the known 1,197 redacted findings; values were not printed. `git diff --check` exited **0**.

## Acceptance gates

| Gate | Status | Evidence / remaining condition |
| --- | --- | --- |
| E01 — Phase 3D checkpoint preserved | PASS | Phase 3E parent is the exact `b16ff321` checkpoint. |
| E02 — Full owner trial works with durable state | PARTIAL | Fixture journey and restart durability pass; no real-provider journey completed. |
| E03 — Representative cohort lawfully enrolled and frozen | BLOCKED | Zero new businesses; owner must approve the frame, source rights, suppression clearance, and selection. |
| E04 — Challenge cohort expanded to 15–20 real cases | BLOCKED | Four historical candidate cases; zero new cases; all eight dimensions uncovered. |
| E05 — Automated predictions frozen and reproducible | PARTIAL | Historical packet freeze/history protections are tested; zero new Phase 3E predictions. |
| E06 — Owner review packet generated privately | PARTIAL | Private 12-case diagnostic packet is available; it is not a newly enrolled Phase 3E evaluation packet. |
| E07 — Genuine independent reference labels obtained | BLOCKED | Zero owner or independent labels. |
| E08 — Commercial precision and recall meaningfully measured | BLOCKED | No eligible determinate labels; precision, recall, and accuracy remain null. |
| E09 — Opportunity evidence and identity safeguards preserved | PASS | Evidence/identity uncertainty is retained; suppression status is visible; lead-detail outreach draft was removed. |
| E10 — Current discovery and audit reliability preserved | PARTIAL | Deterministic reliability checks pass; both live Overture attempts timed out. |
| E11 — Complete local regression passed | PASS | Exact command above, exit 0; sanitized evidence linked above. |
| E12 — GitHub Actions passed for Phase 3E branch | PASS | Run [#6](https://github.com/abdulmueezdev/leadmap/actions/runs/50104968213) passed on the pushed Phase 3E implementation checkpoint; the final documentation push is checked again in the final handoff. |
| E13 — Local and remote commit SHAs synchronized | PASS | Git fetch and GitHub branch checks matched the implementation checkpoint; the terminal documentation-push SHA is recorded in the final handoff. |
| E14 — Security/data-governance preservation | PASS | Current-tree, staged, and outgoing scans clean; provider and website safeguards remain enabled. |
| E15 — Owner credential incident resolved | BLOCKED | Owner-side issuer rotation/reset, access-log review, and closure evidence are outstanding. |
| E16 — Live authentication verified | BLOCKED | No replacement credential or authorized live-auth check was available. |

## Owner actions to unblock the supervised trial

1. Specify the actual service or services being evaluated and approve the representative category/location frame before any scoring.
2. Confirm in a private record that the selected provider release and retained fields may be used for this internal study; confirm retention purpose, attribution, and suppression clearance.
3. Authorize or supply roughly 30 representative real businesses and at least 11 additional challenge businesses (up to 16 to reach 20). Keep the selection frame and timestamp before prediction; retain negative, uncertain, inaccessible, and missing-website cases.
4. Approve bounded website observation where permitted and appoint an owner reviewer plus a genuinely independent reviewer. Keep identities, source notes, and completed labels in an approved private store.
5. Complete the credential incident remediation and authorize a live authentication check using replacement credentials.
6. Configure the branch ruleset described in [OWNER_BRANCH_RULES.md](OWNER_BRANCH_RULES.md).

See the detailed sampling and review requirements in [SUPERVISED_TRIAL_REPORT.md](SUPERVISED_TRIAL_REPORT.md), [REPRESENTATIVE_COHORT_V2.md](REPRESENTATIVE_COHORT_V2.md), [CHALLENGE_COHORT_V2.md](CHALLENGE_COHORT_V2.md), and [COMMERCIAL_REVIEW_RESULTS.md](COMMERCIAL_REVIEW_RESULTS.md).
