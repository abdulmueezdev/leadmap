# Phase 3F — Provider recovery and evaluation integrity

**Status:** Partial recovery; live discovery remains blocked at the normal result cap. No production readiness, merge or deployment is claimed.

## Checkpoint and branch

- Repository: [`abdulmueezdev/leadmap`](https://github.com/abdulmueezdev/leadmap)
- Development branch: `codex/phase3f-provider-recovery`
- Required parent: `a023eb7b483deb0648397bbb313cb230657c2d51` (verified at branch creation)
- Final local/remote SHA, push command/exit code and GitHub CI result: recorded in the final chat handoff.
- `main` was not merged or modified. No deployment was performed.

## Provider result

The recurring timeout came from release-wide remote object fan-out, expensive full-result sorting, and high-latency S3 range reads. The adapter now uses the pinned release STAC index to select only bbox-intersecting Place files, validates every object path and declared size, and fails closed without falling back to a wildcard. It removes remote full-result sorting, limits before in-memory ordering, validates the returned schema, narrows the projection, and applies source rights before normalized rows can leave the query child. The measured evidence and regional-cache trade-offs are in [the root-cause report](OVERTURE_PROVIDER_ROOT_CAUSE.md) and sanitized [provider diagnostics](evidence/phase3f/provider-diagnostics.json).

Three consecutive bounded one-result production-child smokes completed in 51.758–53.290 seconds. Each returned one permitted real Overture row transiently, passed the 11-column schema contract, and persisted nothing. One selected file was 771.5 MB declared size; the successful query read approximately 9.7–10.1 MB across 36–42 GETs and scanned 6/411 row groups. This exceeds the provider's 45-second default deadline. A normal 20-result query timed out at 90 seconds and reaped its child. Live discovery is therefore **not reliable at the normal cap**.

Website, phone and social values are omitted from the narrowed query and remain unknown. No cache or local extract was introduced. No real provider rows were written to the database: source rights passed for the transient result, but no study authorization/retention approval was available. The live restart/persistence check was therefore not run; synthetic fixture persistence and restart recovery passed in the regression suite.

## Commercial evaluation integrity

Added a write-once, read-only private enrollment/prediction manifest flow. A manifest requires source-rights confirmation, study authorization, suppression clearance, preselection plan data, ordered freeze timestamps and digests. Eligible submissions must match the manifest ID/checksum, case, cohort, service, eligibility, classification, prediction freeze and prediction digest, and must include every manifest case exactly once.

The evaluator now reports conditional recall, end-to-end qualification recall, positive-reference coverage, overall coverage and abstentions separately. Ambiguous, unlabeled and developer labels do not enter the positive-reference denominator. Unit fixtures verify the formulas and tamper/omission rejection. No new commercial cohort, independent labels, qualified opportunities or real accuracy result exists; commercial metrics remain unavailable.

## Verification

Full local verifier command, exit **0**:

```sh
LEADMAP_EVIDENCE_PHASE=phase3f \
PUPPETEER_EXECUTABLE_PATH="$PWD/.toolchains/puppeteer/chrome/mac_arm-150.0.7871.24/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing" \
LEADMAP_PGPORT=55612 LEADMAP_REDISPORT=56612 LEADMAP_APIPORT=18192 \
LEADMAP_FRONTEND_PORT=14722 LEADMAP_AUTHPORT=14723 \
./scripts/verify_local.sh regression
```

The run passed 131 backend tests, 18 frontend tests across 7 files, lint, build, compilation, workflow validation, fresh/upgrade migrations, duplicate-row guard, 17/17 API/worker/browser integration scenarios, tenant RLS, worker recovery, cancellation, synthetic persistence/restart, and the offline reviewer browser flow. Sanitized evidence is under [`evidence/phase3f/regression`](evidence/phase3f/regression). The frontend emitted the existing large-chunk advisory (676.93 kB JavaScript, 191.62 kB gzip).

The current-tree secret scan passed. The reachable-history scan exited **1** with 1,197 redacted findings from the known historical credential incident; no values were printed. Staged and outgoing-object scans, push status and GitHub Actions verification are recorded in the final handoff.

## Acceptance status

| Gate | Result | Evidence / blocker |
| --- | --- | --- |
| Start from verified Phase 3E SHA and create development branch | PASS | Exact parent and requested branch. |
| Diagnose timeout with bounded experiments | PASS | See [root-cause report](OVERTURE_PROVIDER_ROOT_CAUSE.md). |
| Bounded real-provider query and schema validation | PARTIAL | Three one-result runs passed; the normal 20-result request times out at 90 seconds. |
| Preserve source rights, suppression, tenant, network and cancellation controls | PASS | Rights checked before rows return; regression and cancellation checks passed. |
| Persist real records and verify real restart recovery | BLOCKED | No study authorization; no real rows persisted. Synthetic persistence/restart passed. |
| Local/regional extraction decision | DOCUMENTED, NOT INTRODUCED | Storage, refresh, cost, attribution and operational trade-offs documented; requires owner authorization and source-filtered design. |
| Immutable evaluation manifest and separate recall/coverage metrics | PASS | Focused tests cover digests, authorization/freeze order, tampering, omissions, abstentions and metric formulas. |
| Preserve existing Phase 3E suite and run full local verifier | PASS | 131 backend tests; 17/17 integration scenarios; frontend/browser suite passed. |
| Current-tree/staged/outgoing secret scans | CURRENT TREE PASS | Staged and outgoing scans recorded after final commits. Historical findings remain the owner security incident gate. |
| GitHub push and CI | FINAL HANDOFF | Exact commit SHAs, push command/exit code, branch URL and CI result are supplied in the chat handoff. |

## Remaining owner actions

1. Approve the study purpose, retained fields, source-rights evidence and retention location before any real-record persistence or regional derivative.
2. Decide whether to authorize an encrypted, source-filtered local/regional extract and specify hosting region, refresh cadence, rollback and deletion policy.
3. Retest the normal 20-result request and website/contact enrichment after the approved recovery path is available; the current 45-second default is below observed one-result latency.
4. Select a pre-frozen real cohort and appoint independent reviewers before computing commercial metrics.
5. Complete the historic credential-incident review; the known 1,197 redacted history matches remain visible to the secret scanner.
