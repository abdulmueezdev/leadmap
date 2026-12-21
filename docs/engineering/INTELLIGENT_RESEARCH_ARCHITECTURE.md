# Intelligent Research Architecture

LeadMap treats provider data, user research, website observations, and qualification as separate evidence layers. A candidate is never silently promoted to an independently confirmed business fact.

```mermaid
flowchart TD
  P[Licensed provider record] --> C[Provider URL candidates]
  C --> U[Owner selects and saves a candidate]
  U --> H[Append-only user research history]
  U --> A[Explicit bounded website audit]
  A --> I{Current identity independently corroborated?}
  I -- No --> R[Research candidate with uncertainty]
  I -- Yes --> F[Fresh, source-linked service findings]
  F --> Q[Existing qualification rules and thresholds]
  Q --> O[Qualified, promising, low opportunity, or research needed]
```

## Evidence layers

### Provider record

The authenticated lead detail API continues to apply tenant ownership, regional-pilot access, retention, analysis, and source-policy checks. It returns a small projection of `source_provenance.provider_websites`: at most 20 distinct HTTP(S) URL-shaped values without user-info. It does not return the raw provenance object. Audit-time URL normalization, DNS resolution, public-address checks, redirect checks, TLS validation, and robots handling remain in the existing website safety client.

The UI labels these values as **provider-supplied candidates · unverified**. Selecting one fills the candidate input only. Saving is an explicit user action; auditing is a separate explicit action. A provider URL does not establish the business/site association.

### User research history

Website research remains append-only and tenant-scoped. The existing record includes status, candidate URL, scope, checked sources, method, rationale, remaining uncertainty, timestamp, and authority. It distinguishes user-supplied candidates, user-attested evidence, conflicts, limited search, and unknown. A user-attested no-website statement remains attested history, never an independent absence finding.

When a user-supplied candidate is saved, existing association replacement rules still apply. Stronger provider or verified associations require documented replacement rationale. Historical or contradictory observations do not erase stronger evidence.

### Website audit

The user initiates a bounded audit of one selected candidate. The audit retains page-specific findings, source URLs, timestamps, identity evidence, partial/failure state, and limitations. Browser execution remains disabled in the current audit pipeline. DNS, redirect, network, TLS, robots, response size, page count, and total time bounds remain enforced; audits are admitted serially.

### Qualification

The existing qualification model remains `qualification-v2`. Automated website findings count only when the audit is fresh (30-day window), has completed or partial state, the current association has not changed or conflicted, and identity is `verified_official`. It then uses only evidence for the selected service and its existing rule thresholds. Changes in this phase provide clearer next steps, not a looser gate.

Operating status is displayed with source release and collection time. It is not currently a qualification prerequisite, and its absence is not interpreted as closed or inactive. Contact values and published inquiry channels do not establish consent and do not trigger outreach.

## Tenant, licensing, and retention boundaries

- All lead detail and research operations remain scoped to the authenticated user; the existing forced row-level security policies and cross-tenant tests remain enabled.
- Provider content is analyzed only after `can_analyze` and pilot authorization checks pass.
- Source attribution, pinned release, and licensing metadata remain visible in lead details.
- Suppression and regional-pilot expiry continue to gate discovery and qualification.
- No new persistence schema, retention extension, external search service, CRM, outreach, or commercial-study mutation was introduced.
- The real pilot's existing deletion deadline is unchanged. Phase 4A created no real-record research history.

## Accepted tradeoffs

Provider candidate URLs are useful navigation context, but they can be stale, duplicated across businesses, or misassociated. The user must explicitly select and audit them. Audit identity evidence may still be insufficient or unavailable; the correct outcome remains a research candidate. New-site and redesign claims require evidence not supplied by URL absence alone.
