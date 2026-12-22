# Phase 4E — Commercial Intelligence and Proposal Workspace

## Status

| Area | Status | Evidence |
| --- | --- | --- |
| Evidence-backed service recommendations | **Complete** | Nine services use the existing website recommendation rules and current evidence references. |
| Project planning and proposal drafts | **Complete** | Synthetic API and browser workflow passed through create, edit, preview, pricing, revision, restart and reload. |
| Tenant, retention and pilot safeguards | **Passed** | Forced RLS, pilot cleanup, archive/delete and cross-tenant cases passed in the full local verifier. |
| Phase 4E local verification | **Passed** | 189 backend tests, 33 frontend tests, 19 integration scenarios, browser flow, migrations, lint, build and offline review flow. |
| Existing Lahore discovery | **Passed** | 10/10 bounded UI runs returned and displayed 20 attributed records from the existing 1,995-record local index. No Overture re-ingestion. |
| Real commercial plans or proposals | **Not run** | The pilot authorization was used only for discovery checks; no real project plan, proposal or quotation was created. |
| Commercial accuracy / independent validation | **Deferred** | Independent human review remains deferred; no commercial accuracy claim is made. |
| Historical timing root cause | **Unresolved** | One recent scheduling-sensitive failure was followed by a pass without a relevant code change. See [timing evidence](evidence/phase4e/timing-sensitive-regression.json). |
| GitHub synchronization | **Passed** | The migration correction is on the development branch and [GitHub Actions run 33](https://github.com/abdulmueezdev/leadmap/actions/runs/51129756972) passed on commit `25b4634609895104fe15dd4fcad5363c26d47f9e`. |
| Production readiness | **Not claimed** | This is local engineering and pilot evidence only. |

## Starting point and scope

- Repository: `abdulmueezdev/leadmap`
- Base: `codex/phase4d-prospect-management` at `319b08a95c2e5c67896daf1bc5bfffd3bc497ff1`
- Development branch: `codex/phase4e-commercial-workspace`
- Phase 4D documentation count was reconciled to 179 backend tests. Its report separately identifies the bounded live website audit as outside discovery timing.

The workspace adds user-controlled service selection, project plans and local proposal drafts. It does not infer demand, buying intent, a budget, sales probability or a customer relationship. Qualification thresholds and the Phase 3I study were not changed.

## Product and integrity results

- All nine supported services have human-readable labels, verification steps, possible deliverables, and evidence links where the existing evaluator supplies them.
- Recommendations distinguish evidence-supported, potential, insufficient, conflicting and not-applicable states. A category match, missing provider website, DNS result or contact field alone cannot establish service need.
- Project templates are editable starting points. Each prospect plan and proposal is attached to the canonical tenant-owned prospect and place; provider business records are not copied into proposal revisions.
- Proposal facts shown as verified are generated from the latest completed audit of the currently associated normalized website, with verified identity and the existing 30-day freshness limit. User-entered proposal text is clearly identified as unverified.
- A proposal whose evidence reference has changed requires review. Refreshing references requires an explicit reviewed digest matching the current snapshot. Old revisions remain labeled as historical provenance.
- Proposal states are limited to `draft` and `prepared`. No send, accept, reject, contact, publish, export, payment or billing action was added.
- Project plans and proposals use tenant-scoped foreign keys and version checks. Proposal history is append-only to the application role. Pilot expiry cleanup includes plans, proposals and revisions.

See [workspace architecture](COMMERCIAL_WORKSPACE_ARCHITECTURE.md), [recommendation rules](SERVICE_RECOMMENDATION_RULES.md) and [proposal validation](PROPOSAL_WORKFLOW_VALIDATION.md).

## Verification

The final full local verifier command was `LEADMAP_EVIDENCE_PHASE=phase4e ./scripts/verify_local.sh`.

- Fresh migrations and upgrade from the previous revision passed; Alembic reported no drift. Synthetic legacy rows survived the upgrade, and the duplicate-row guard behaved as expected.
- Backend: 189 tests passed; compile check passed.
- Frontend: 33 tests across 12 files passed; lint passed.
- Integration: 19/19 scenarios passed, including forced RLS, tenant isolation, suppression, worker cancellation and recovery, retention cleanup, outage handling, restart persistence, and proposal/pilot purge behavior.
- Browser: the synthetic workflow saved a prospect, selected a service, made a plan, priced and saved a proposal, previewed it, restarted the frontend, loaded the saved draft, activated preview by keyboard, and checked the workspace at 390 px without horizontal overflow.
- Offline review workflow passed. Commercial accuracy was not measured.
- Sanitized evidence contains 25 synthetic browser screenshots and allowlisted API paths only. The manifest confirms that it excludes credentials, environment files, raw logs, browser profiles and real pilot records.
- The production build succeeded. Its entry JavaScript is 716.18 kB minified / 201.23 kB gzip, above the 500 kB advisory. The commercial panel is lazy-loaded; further entry-chunk reduction remains open.
- One prior full-verifier attempt after the feature fixes failed the existing 10-second scan-start assertion with the scan still pending. The next complete run passed with no relevant code change; the deterministic overlap case passed three times. This is not evidence that the intermittent scheduler or historical timing issue is fixed.

Detailed sanitized output is in [the Phase 4E verification bundle](evidence/phase4e/regression/verification-summary.txt).

## GitHub synchronization

- Remote: [abdulmueezdev/leadmap](https://github.com/abdulmueezdev/leadmap)
- Development branch: [codex/phase4e-commercial-workspace](https://github.com/abdulmueezdev/leadmap/tree/codex/phase4e-commercial-workspace)
- The first pushed implementation commit, `187bd88718d85783339ea452863528c2cfb84ab9`, failed GitHub Actions run 32 during migration verification because the CI database did not define the optional `leadmap_app` runtime role. Frontend checks passed.
- The migration now issues app-role grants and revision-table revocations only when that optional role exists, following the established pattern in the preceding migration. RLS policies and intended privileges for deployments where `leadmap_app` exists are unchanged.
- Corrective commit `25b4634609895104fe15dd4fcad5363c26d47f9e` was pushed without force. [GitHub Actions run 33](https://github.com/abdulmueezdev/leadmap/actions/runs/51129756972) passed migration verification, backend tests, frontend checks, compilation and the GitHub current-tree secret scan.
- Local `HEAD` and the remote branch both resolved to `25b4634609895104fe15dd4fcad5363c26d47f9e` after the push. The command `git push origin codex/phase4e-commercial-workspace` exited 0.

Sanitized run metadata and the resolved initial failure are recorded in [GitHub CI evidence](evidence/phase4e/github-ci-summary.json).

## Existing Lahore pilot

The initial no-query `ready` command correctly stopped because the existing pilot database did not yet have the Phase 4E additive migration. The documented guarded `scripts/local_pilot.sh migrate` path passed its storage and authorization preflight, applied migration `b7c4f0e2a931`, then completed the full no-query readiness check. It verified the same 1,995-record Lahore index, release `2026-11-18.0`, schema `v2.0.0`, encryption, retention copy and refreshed storage attestation. It started no provider query and persisted no records during the preflight or migration.

After that gate passed, `backend/.venv311/bin/python scripts/phase4d_live_pilot_smoke.py` reused the local index. It did not contact Overture or re-ingest source data. It ran five fresh-process and five warm-process Discover UI trials, requested 20 results each, and checked attribution, persistence, restart recovery, suppression, cross-tenant denial and cancellation. Website audits were skipped. The runner created no plans, proposals or quotations.

| End-to-end measure | Phase 4D report baseline | Phase 4E run |
| --- | ---: | ---: |
| Fresh-process median, submit to 20 visible links | 1,897 ms | 1,870 ms (range 1,851–1,888; 5/5 within 10 s) |
| Warm-process median, submit to 20 visible links | 1,829 ms | 1,865 ms (range 1,785–2,824; 5/5 within 10 s) |

The separately retained 10-run Phase 4D baseline artifact records medians of 1,878 ms fresh and 1,825 ms warm; it is a different sample from the report baseline. Phase 4E's stage medians were 109/86 ms API submission, 126/62 ms queue delay, 541/617 ms worker execution, 163/159 ms browser render, and 81/80 ms authenticated readback for fresh/warm runs. Database write time was not instrumented separately. These are end-to-end user-facing timings, not direct service-layer timings. See [sanitized live discovery evidence](evidence/phase4e/live-discovery.json) and [pilot readiness evidence](evidence/phase4e/pilot-readiness.json).

## Remaining limitations and owner gates

- The historical audit/discovery scheduling cause remains unresolved. No timeout or retry was increased to obtain a passing run.
- The reachable Git history scan continues to report 1,197 redacted inherited findings. The current worktree scan passed; history was not rewritten. Repository/security owner review remains required.
- GitHub branch protection remains an administrator-owned setting. No merge to `main` or deployment is authorized.
- Independent commercial review remains deferred. Do not infer accuracy, positive references, qualified opportunities, customer interest or commercial readiness from the synthetic workflow or pilot discovery.
- Existing retention remains 30 days with the existing seven-day rollback window and January 20, 2027 pilot expiry. No expiry or rollback period was extended.
