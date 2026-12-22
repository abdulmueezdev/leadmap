# Phase 4F — Complete Product Acceptance

This acceptance review covers the Phase 4F stabilization work on `codex/phase4f-product-stabilization`. It separates local product behavior from commercial and production claims.

| Acceptance area | Result | Evidence and boundary |
| --- | --- | --- |
| Sign in and open the workspace | **Passed** | Disposable local accounts completed the real browser flow. |
| Discover existing indexed businesses | **Passed locally** | Ten UI trials requested and displayed 20 attributed records from the existing 1,995-record Lahore index. No source re-ingestion occurred. |
| Lead detail and provenance | **Passed locally** | Detail view showed provider, release and license attribution; uncertain website association remained visible. |
| Qualification integrity | **Passed** | Lead remained `research_needed`; buying interest was not assessed and no independent human review was represented. |
| Persistence and restart recovery | **Passed locally** | Twenty scan results were readable through the authenticated API and UI after service restart/reload. |
| Tenant access and suppression | **Passed locally** | Cross-tenant reads were denied; suppression was tenant-specific and a fresh scan replenished eligible results. |
| Cancellation and cleanup | **Passed locally** | Active scan cancellation completed with zero persisted partial rows and an empty worker queue. |
| Responsive and accessible workflows | **Passed with synthetic fixtures** | Browser checks covered 36 page/viewport combinations, 12 auth viewport checks, keyboard navigation, focus, and mobile layout. |
| Application regression | **Passed locally** | 196 backend tests, 35 frontend tests, lint/build, migrations, 19 integration/browser scenarios, and the offline review workflow passed. |
| Commercial accuracy | **Deferred** | No genuine independent reviewer or reference labels are available. Accuracy, buying intent, qualified opportunities, and recall are not claimed. |
| Production readiness | **Not accepted** | Inherited historical secret findings and branch-protection administration remain open. Local pilot evidence does not establish production operation. |
| GitHub synchronization | **Tracked separately** | Verify the final pushed branch SHA and GitHub Actions result in the handoff; do not merge or deploy. |

## Measured local discovery

| Process state | Trials | Results per trial | Median end-to-end | Range | Within 10 seconds |
| --- | ---: | ---: | ---: | ---: | ---: |
| Fresh process | 5 | 20 | 1.902 s | 1.873–1.957 s | 5/5 |
| Warm process | 5 | 20 | 1.808 s | 1.793–1.952 s | 5/5 |

End-to-end timing spans Discover submission through 20 visible lead links. Website audits were skipped and excluded. API submission, queue delay, worker execution, browser render, and authenticated post-completion readback are retained separately in [sanitized live evidence](evidence/phase4f/live-discovery.json). The readback measure is not a database-write-only benchmark.

## Data and research limits

- The preflight used the previously authorized local Lahore index, refreshed its storage attestation, and completed without a query.
- Real discovery results remained in the protected local pilot database under the existing rights, tenant, suppression, encryption, retention, and expiry controls.
- No real business fields, private manifests, credentials, or record screenshots are included in the committed evidence.
- The commercial-review packet remains private. No reviewer was appointed and no labels were generated.
- No new external data provider, CRM, outreach, billing, or proposal-delivery feature was introduced.

## Evidence index

- [No-query UI preflight](evidence/phase4f/live-discovery-preflight.json)
- [Ten live discovery trials and persistence checks](evidence/phase4f/live-discovery.json)
- [Full sanitized regression summary](evidence/phase4f/regression/verification-summary.txt)
- [Test counts and build size](evidence/phase4f/regression/test-summary.txt)
- [Browser route, network, and responsiveness aggregates](evidence/phase4f/regression/browser-network.json)
- [Historical worker timing diagnosis](WORKER_RELIABILITY_REPORT.md)
