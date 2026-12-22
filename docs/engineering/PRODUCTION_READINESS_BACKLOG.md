# LeadMap — Production Readiness Backlog

Phase 4F is a local product-validation checkpoint. The items below remain open; passing local tests or the Lahore pilot does not satisfy them.

| Priority | Status | Required follow-up | Owner |
| --- | --- | --- | --- |
| P0 | **Blocked** | Complete the historical credential incident review. Revoke or rotate affected credentials, verify no active exposure, and decide on any history remediation through the repository's security process. The reachable-history scan still reports 1,197 redacted inherited findings; current-tree scans pass. | Repository/security owner |
| P0 | **Blocked** | Configure and verify required development-branch protection, including required checks and review policy. Local access does not grant administrator authority. | GitHub administrator |
| P1 | **Deferred** | Appoint a willing independent human reviewer through the existing private authorization workflow. Preserve frozen enrollment and predictions; do not share the private packet before authorization. Commercial accuracy remains unmeasured. | Study owner |
| P1 | **Not verified** | Complete a production security and privacy review for deployment configuration, monitoring, incident response, backup/restore, rate limits, access logging, and operational ownership. | Product/security owner |
| P1 | **Not verified** | Define deployment-specific worker capacity and queue visibility settings from measured task limits, then exercise retries, broker loss, shutdown, cancellation, and recovery under representative load. Phase 4F evidence is local synthetic integration evidence. | Reliability owner |
| P1 | **Not verified** | Recheck approved provider and website-audit behavior using deployment network, DNS, TLS, timeout, retention, cancellation, and source-rights controls. Phase 4F discovery reused the authorized local index; it did not re-ingest Overture or run a live website audit. | Data/reliability owner |
| P1 | **Scheduled control** | Retain the existing 30-day deletion schedule, seven-day rollback window, and January 20, 2027 pilot expiry. Confirm actual purge and backup expiry evidence by the authorized deadlines. Do not extend the pilot or rollback window. | Pilot owner |
| P2 | **Deferred** | Continue frontend performance monitoring with production network traces and supported-device coverage. Phase 4F measurements describe one local machine and do not establish production latency or capacity. | Product/reliability owner |

## Explicit exclusions

- No merge to `main` or deployment is authorized by this phase.
- No claim of production readiness, commercial accuracy, buying intent, or qualified opportunity performance is made.
- No business contact, outreach, billing, external record upload, or new CRM integration is authorized.
- The private independent-review packet and frozen Phase 3I manifests remain unchanged.
