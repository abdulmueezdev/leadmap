# Phase 4A — Intelligent Business Research and Product Improvement

**Status:** Evidence-led research improvements and local regression verification are complete. Real Lahore product validation is incomplete because the currently authorized pilot database is unavailable to this session. No real business record was queried, changed, or persisted in this phase.

**Repository:** `abdulmueezdev/leadmap`

**Branch:** `codex/phase4a-intelligent-research`

**Starting commit:** `08396c7679921cf71ae1e5d9a8b35236facdffe6`

**Current implementation checkpoint:** `19b80afb9fd676d061a028a570ac76a8142e719f`

## Work completed

- Added a bounded, owner-scoped projection of provider website candidates to lead detail. Only URL-shaped candidates are returned; the raw provenance object is not exposed. In the research panel, choosing a provider URL only fills the candidate field. The user must save the candidate and explicitly start an audit.
- Lead detail now displays provider operating status with source release and collection date context. Unknown remains unknown. Published contact channels are clearly separated from consent; the page sends no contact.
- Added service-specific next-research steps for new-site development, redesign, mobile improvements, and performance work. These explanations do not change the qualification model or its thresholds. A missing provider URL still cannot qualify website development or redesign.
- Replaced the website-audit integration test's fixed ten-second wait with a bounded local fixture barrier. The test waits for a persisted discovery start before releasing the fixture audit, repeats the overlap three times, and preserves serial audit admission and stale-queue recovery checks.
- Refined DNS and local network failure classification in the preceding checkpoint. See [Website Audit Reliability](WEBSITE_AUDIT_RELIABILITY.md).
- No database migration was added. Frozen Phase 3I enrollment, predictions, thresholds, and private review material were not modified.

## Qualification bottleneck

The frozen Phase 3I report described 50/50 cases as `research_needed` and 100% automated abstention in both cohorts (0/30 representative cases and 0/20 challenge cases produced a binary prediction). Fourteen cases had a provider URL candidate; eight candidate URL records passed the public-DNS gate and six failed resolution. Three audits completed and five failed; 36 cases had no provider URL field. All 50 operating-status fields were unknown. Only three identity observations were recorded, all uncertain. These counts describe different stages and are not additive.

The qualification gate is operating as designed: automated website evidence is used only when the audit is fresh and completed or partial, the website association is current, and the audit identity is `verified_official`. Unverified candidates, stale or failed audits, unresolved conflicts, and uncertain identity do not supply automated service evidence. User-attested research remains history and does not become independent corroboration.

Unknown operating status is shown to the researcher but is not currently a qualification gate. The service rules continue to require service-specific observations. New website development and redesign have no automatic positive rules because an absent URL or a failed lookup does not establish that a site is absent or needs redesign. No thresholds were lowered.

## Verification

The full local verifier completed with exit code 0:

- `LEADMAP_EVIDENCE_PHASE=phase4a ./scripts/verify_local.sh`
- Backend: 157 tests passed; Python compile check passed.
- Frontend in the full run: 18 tests across seven files; lint and production build passed.
- After adding the provider-candidate component test, the complete frontend suite passed 19 tests across eight files; lint passed and a fresh production build succeeded.
- Fresh migrations and migration drift check passed. Previous-revision upgrade preserved fixture rows, and the duplicate-row guard rejected the expected fixture without changing its rows.
- API, worker, database, and browser integration: 18/18 scenarios passed. Browser run reported 188 responses across 47 routes and zero console or page errors. Screenshots contain synthetic fixture records only.
- The deterministic audit/discovery barrier passed three repetitions. Discovery start was observed 70.6–71.4 ms after its API submission; measured persisted overlap was 297.0–312.2 ms. Audit admission remained serial. Values are in [sanitized overlap evidence](evidence/phase4a/audit-discovery-overlap.json).
- Current-tree, staged-index, and outgoing-commit secret scans passed. A separate reachable-history audit still reports the inherited redacted credential incident; it remains unresolved and no credential values were retrieved.
- GitHub Actions passed for implementation checkpoint `19b80afb` in [run 24](https://github.com/abdulmueezdev/leadmap/actions/runs/50880964521). The documentation/evidence checkpoint CI result is reported in the final handoff.

## Pilot readiness and real-data limitation

A current no-query dry-run reported owner authorization and source policy as verified. Storage and retention-copy checks passed, including the existing Time Machine exclusion. The dry-run exited 2 because the database gate did not pass: the expected loopback listener at `127.0.0.1:48471` returned no response, and this session had neither the private admin nor restricted-writer connection configured. The sanitized result is in [pilot preflight evidence](evidence/phase4a/pilot-preflight-2026-12-21.json).

The no-query authorization check confirms the existing approval remains valid subject to its existing terms. The 30-day retention maximum, seven-day rollback window, and January 20, 2027 deletion deadline were not extended or changed. The last saved Phase 3G post-restart evidence reports the existing Lahore index as ready with 1,995 records. This phase could not independently re-verify that index because PostgreSQL was offline. No Overture request, re-ingestion, database write, or live website audit was attempted. The Phase 3I human review remains deferred.

To unblock the real user-facing workflow, the owner must restore the isolated pilot PostgreSQL service on its approved loopback port and make the private admin and restricted-writer connections available to the local runtime configuration. Do not send connection values in chat. Rerun the full no-query preflight before a real discovery request.

## Remaining limitations and gates

- Real Lahore discovery through the actual authenticated application, real-record persistence, restart recovery, and live website research remain unverified in Phase 4A.
- The historical timing failure's precise root cause remains unresolved. The old test's fixed sleep allowed an assertion to fail when discovery started just after audit completion; the deterministic test verifies the intended overlap once the persisted start occurs, but it does not retroactively identify whether that earlier delay came from broker scheduling or database state transition timing.
- The frozen commercial study still has no independent human labels; no commercial accuracy or buying intent is claimed.
- The inherited credential-history incident and administrator branch protection remain unresolved.
- No merge to `main` and no deployment occurred.

## Git checkpoints

- `8055a30d40c45d57ce25749bdef58d809bde29da` — Phase 4A evidence-packaging support; pushed.
- `8ea8bed79aa56bffeaf1350d9af72928ffd9993b` — distinguish website audit DNS and network failures; pushed; GitHub Actions run 23 passed.
- `19b80afb9fd676d061a028a570ac76a8142e719f` — evidence-led research UI, qualification explanations, and deterministic overlap regression; pushed; GitHub Actions run 24 passed.
