# Phase 3G — regional discovery recovery

**Status: PARTIAL.** The local regional index, product integration, lifecycle
controls, and synthetic regressions are implemented and pass locally. The
milestone's real-business discovery objective is not complete: no live
Phase 3G Overture query ran and no real business record was persisted.

## Checkpoint and branch

- Repository: [`abdulmueezdev/leadmap`](https://github.com/abdulmueezdev/leadmap)
- Development branch: `codex/phase3g-regional-discovery`
- Required starting commit: `60c6e53bf12b8c0fea07463b90f4e28a107c8c78`
- The local branch is based on the required checkpoint.
- Before implementation GitHub had `codex/phase3f-provider-recovery` at the
  checkpoint and no Phase 3G branch. The initial fetch encountered a transient
  DNS failure; a subsequent fetch and the final push succeeded.
- `git push origin codex/phase3g-regional-discovery` exited 0 without force.
  The local and remote refs matched at `9c22a5735d7b0fad408e99b11c394aa08b6a8225`.
- GitHub Actions run [50165892101](https://github.com/abdulmueezdev/leadmap/actions/runs/50165892101)
  completed successfully on that implementation and evidence commit. The
  report-only synchronization update that follows has its own CI run; see the
  final handoff for the current branch head and check.
- No history rewrite, force-push, merge to `main`, or manual deployment command
  was issued. The connected Vercel status check reported success after the push.

## What changed

- Added a manual, pinned-release Lahore ingestion path that selects Place files
  via STAC, filters location/category and source policy before persistence, and
  writes only normalized, provenance-bearing rows.
- Added a shared PostgreSQL index with revision manifests, record checksums,
  atomic activation, one-week rollback, 30-day pilot expiry, suppression-aware
  search, cancellation, and scoped shutdown/deletion.
- Wired the existing service-first Discover workflow to the local index for
  Lahore. It fails closed with status when the index is unavailable and has no
  silent remote-query fallback.
- Preserved website/phone candidates and field provenance only when covered by
  a permitted source; unknown website information remains unknown. Pilot data
  is blocked from export.
- Reused the existing PostgreSQL instance rather than adding a persistent
  DuckDB database or paid infrastructure. DuckDB is transient for extraction.
- Kept Phase 3F's immutable commercial enrollment/prediction manifest checks
  and distinct conditional recall, end-to-end qualification recall, abstention,
  and positive-reference coverage metrics.

## Rights and preflight

The [official release calendar](https://docs.overturemaps.org/release-calendar/)
lists pinned release `2026-11-18.0` with schema `v2.0.0`; the current release on
2026-12-18 is `2026-12-16.0` with schema `v2.1.0`. The
[Places guide](https://docs.overturemaps.org/guides/places/) and
[attribution page](https://docs.overturemaps.org/attribution/) confirm that
Places has source-specific licenses. The [CDLA-Permissive-2.0 text](https://cdla.dev/permissive-2-0/)
allows use and modification subject to its terms; sharing data requires making
the license text available. The code keeps its conservative allowlist and
denies Foursquare, unknown sources, mismatched licenses, and missing source
lists. Actual per-record provenance and field rights were not evaluated because
no real records were queried.

FileVault was checked read-only and returned On. The owner authorization file
contents were not read or changed. The local preflight now reports
`authorization_blocked`, with `storage_status=verified`,
`real_ingestion_ready=false`, `query_started=false`, and
`real_records_persisted=0` (exit 2). Sanitized evidence is in
[`evidence/phase3g/preflight.json`](evidence/phase3g/preflight.json). Thus the
private owner record still does not authorize ingestion, and the owner's
application database/writer role and its actual volume/backup configuration
were not connected or verified. No source data was requested.

## Measured development results

The Phase 3G synthetic regional integration created 25 explicit fixture rows,
with two tenant suppressions. A request for 20 returned 20 unique, unsuppressed
fixture rows after examining 22; a request for 30 returned the actual 23
unsuppressed fixture rows and reported genuine exhaustion. An interrupted
refresh preserved the previous active revision; rollback succeeded inside the
seven-day window and was rejected after expiry. Shutdown verified deletion of
pilot-tagged fixture copies while preserving suppression entries and an
unrelated tenant fixture.

The local Parquet extraction unit fixture ran five times: one synthetic row was
accepted and one denied-source row rejected per run; median runtime was
`0.0183s`, maximum `0.0271s`, with zero HTTP GETs and zero spill bytes. The
regional search benchmark ran five new Python processes and five searches in
one warm process. Each synthetic run returned 20 fixtures from a 25-row index;
cold-process median/maximum were `0.73803s` / `0.78254s`, with index-call
median/maximum `0.10349s` / `0.10669s`; warm index-call median/maximum were
`0.00577s` / `0.10482s`. The warm process total was `0.75650s`. No
operating-system or database cache was cleared. See the sanitized
[`synthetic-regional-benchmark.json`](evidence/phase3g/regression/synthetic-regional-benchmark.json)
for exact values.
These measurements exercise the local service with synthetic rows; they are not
a real-business, full API/worker, or hardware cold-cache benchmark.

Live ingestion time, object bytes, eligible/rejected real-source counts, real
index size, active-plus-staged storage, and real 20-result discovery latency
remain unmeasured. Real records persisted: **0**. Phase 3F's remote provider
measurement still shows a normal 20-result query timing out at 90 seconds; see
[`OVERTURE_PROVIDER_ROOT_CAUSE.md`](OVERTURE_PROVIDER_ROOT_CAUSE.md). Phase 3G
did not repeat that live query because the owner authorization gate is blocked.

## Verification

The complete local verifier exited **0** with:

- Fresh migration, upgrade migration, Alembic drift check, and duplicate-row
  guard passing.
- 136 backend tests passing (131 Phase 3F baseline plus five Phase 3G focused
  unit tests).
- 18 frontend tests across seven files, lint, build, and compile checks passing.
- 18/18 API, worker, database, regional synthetic, and browser integration
  scenarios passing.
- Offline owner-review browser flow and local workflow validation passing.
- Current-tree secret audit passing after evidence packaging.
- Reachable-history secret audit exiting 1 with 1,197 redacted findings from
  the inherited credential incident. This incident is unresolved.

Exact verifier command (exit **0**):

```sh
LEADMAP_PGPORT=48451 LEADMAP_REDISPORT=48452 LEADMAP_APIPORT=48453 \
LEADMAP_FRONTEND_PORT=48454 LEADMAP_AUTHPORT=48455 \
LEADMAP_EVIDENCE_PHASE=phase3g ./scripts/verify_local.sh regression
```

Sanitized outputs are in [`evidence/phase3g/regression`](evidence/phase3g/regression).
The frontend build retains an existing large-chunk advisory (679.28 kB
JavaScript, 192.31 kB gzip). No live Overture or website pilot was part of this
run.

## Acceptance gates

| Gate | Status | Evidence or blocker |
| --- | --- | --- |
| G01 exact Phase 3F checkpoint | PASS | Local branch base is the required `60c6e53` checkpoint. |
| G02 source rights and local storage prerequisites | BLOCKED | Official license labels and FileVault state were checked; the private owner record says blocked, and the real database/backup volume was not verified. |
| G03 regional ingestion | PARTIAL | Bounded source-filtered code and synthetic Parquet tests pass; live STAC/object query not run. |
| G04 only authorized Lahore records enter derivative | BLOCKED | No real records were queried or stored; row-level source provenance remains unobserved. |
| G05 existing discovery UI uses local index | PASS | Lahore path uses the index when ready and fails closed when unavailable. |
| G06 20 eligible real results | BLOCKED | No real index exists; 20/20 applies only to synthetic fixtures. |
| G07 performance targets | PARTIAL | Five cold-process and five warm synthetic search calls measured; full real API/worker, ingestion, size, and hardware cold-cache targets are unverified. |
| G08 website/contact provenance | PARTIAL | Field-level provenance tests pass with fixtures; no live fields were validated. |
| G09 atomic refresh and rollback | PASS | Synthetic activation, interrupted refresh, rollback, and expiry checks pass. |
| G10 retention and deletion | PASS | Synthetic 30-day/7-day expiry and shutdown deletion checks pass; no real records existed to delete. |
| G11 real-record persistence and restart | BLOCKED | Zero real records persisted. Synthetic index recovery after a new DB session passed. |
| G12 isolation and security safeguards | PASS | Forced RLS, scoped roles, suppression, cancellation, checksums, and worker cleanup regressions pass. |
| G13 complete local regression | PASS | Verifier exit 0; 136 backend, 18 frontend, 18 integration, browser and review flows passed. |
| G14 GitHub CI | PASS | GitHub Actions run 50165892101 completed successfully on `9c22a57`; a report-only follow-up is checked separately. |
| G15 local/remote SHAs match | PASS | The pushed implementation and evidence commit matched exactly at `9c22a5735d7b0fad408e99b11c394aa08b6a8225`; the final handoff verifies the report-only follow-up head. |
| G16 commercial study approval/enrollment | BLOCKED | Service, representative frame, and real enrollment are not approved. |
| G17 independent adjudication | BLOCKED | No independent reviewer or real labels. |
| G18 credential-incident resolution | BLOCKED | Historical scanner reports 1,197 redacted findings. |
| G19 authorized live authentication | BLOCKED | No production authentication is configured or authorized. |
| G20 branch protection | BLOCKED | Requires owner/admin confirmation; connected GitHub permission is not admin. |

## Remaining owner actions

1. Review and update the private authorization record so it explicitly permits
   real ingestion after the source-rights, storage, and database setup evidence
   is accepted.
2. Provision the real local-only writer role and boolean storage attestor on
   the owner's application database, then verify PostgreSQL data, staging,
   temporary, backup, and snapshot retention paths.
3. Only after the prior steps, run the bounded pinned-release refresh and record
   aggregate real source-policy counts. Then measure actual eligible 20-result
   API/worker discovery, restart recovery, cancellation, and storage footprint.
4. Approve the exact commercial service and sampling frame; enroll the frozen
   real cohorts and name independent reviewers before commercial evaluation.
5. Resolve the inherited credential incident and confirm required GitHub branch
   protection with an administrator.

This report does not declare production readiness, merge, or deployment.
