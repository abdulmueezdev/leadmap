# LeadMap Initial CTO Audit — Historical Findings

This document records the initial code findings before the infrastructure was provisioned. Its old test-status statements are superseded by the current [Phase 1B report](PHASE_1B_REPORT.md) and [integration report](INTEGRATION_TEST_REPORT.md).

## Starting revision

- Checkout: /Users/macbook/Documents/ChatGPT/leadmap/checkout
- Repair branch: codex/phase1-core-recovery
- Starting HEAD: 66603aa2c4807031bcbf44a6a5079ec5823bba5e
- The initial repair was uncommitted; this repository now contains the follow-up implementation and local review commit.
- No production database, deployment or remote push was used.

## Initial defects and current disposition

| Initial defect | Current repair | Current evidence |
| --- | --- | --- |
| Legacy /api handlers had mock state outside the narrower auth boundary. | Removed mock-backed routes; protected application API uses /v1. | Auth claims matrix and legacy route check pass. |
| Scan state and progress were in memory; dedupe and scan membership were incomplete. | Persistent scan records, worker states, tenant/provider identity, scan memberships and repeat-safe upserts. | Real local PostgreSQL/Redis/Celery fixture scan and repeat scan passed. |
| Frontend could show sample data after API errors; auth state was not consistently cleared. | API errors remain errors; account replacement/logout clear query cache; genuine empty state is rendered. | Hook tests and Chrome browser flow pass. |
| Missing provider fields could be treated as negative sales signals. | Tri-state website status, nullable unknown ratings/reviews and scan-time rules snapshots. | Persisted fixture cases, scoring breakdown and browser detail passed. |
| App-level scoping was the only tenant boundary. | Forced RLS on 15 tables and restricted-role grants. | Restricted role catalog and permitted/prohibited operation tests pass locally. |
| Duplicate enrichment workers risked inconsistent rows. | Removed unused task; single scan worker performs idempotent enrichment. | Repeated scans and worker redelivery passed. |
| Hardcoded credential candidates existed in the source baseline/history. | Current worktree is redacted, with an automated current-tree/history scan. | Worktree scan passes; 30 redacted history pattern candidates remain and human rotation is open. |
| Google storage/export use was not controlled. | False-by-default policy gate blocks live scan and provider-field export. | Integration verified safe failure; terms review/live-provider authorization remain open. |

## Current security and runtime limits

- Credential rotation and incident closure are human-controlled and outstanding; see [SECURITY_INCIDENT.md](SECURITY_INCIDENT.md).
- Google Places retention, export, attribution and score derivation are not authorized; see [DATA_PROVIDER_STRATEGY.md](DATA_PROVIDER_STRATEGY.md).
- Enrichment validates DNS but does not pin the checked address at connect time.
- Docker image build was not run because Docker was not available on the verified host.
- Live Supabase and provider behavior were not exercised.

For current acceptance gate statuses, use PHASE_1B_REPORT.md. Do not use historical blocked statuses from the earlier phase report.
