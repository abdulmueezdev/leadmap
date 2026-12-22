# Commercial Workspace Architecture

## Responsibilities

The commercial workspace is an extension of the existing prospect workflow. It consumes the current website recommendation engine, qualification results, website evidence, canonical prospect and place records. It does not introduce a second qualification engine or a sales-probability model.

The frontend panel is lazy-loaded from the prospect detail page. Its three sections are Research, Project plans and Proposals. React Query loads each section for the selected prospect. User changes are versioned, and the panel warns before navigation when local edits have not been saved.

```mermaid
erDiagram
    USERS ||--o{ PROSPECTS : owns
    PLACES ||--o{ PROSPECTS : identifies
    PROSPECTS ||--o{ PROJECT_PLANS : plans
    PROSPECTS ||--o{ PROPOSALS : drafts
    PROJECT_PLANS o|--o{ PROPOSALS : optional_scope
    PROPOSALS ||--o{ PROPOSAL_REVISIONS : versions
    WEBSITE_AUDITS ||--o{ WEBSITE_FINDINGS : observes
    PROPOSALS }o..o{ WEBSITE_FINDINGS : references_by_digest_and_ids
```

The evidence relationship in the diagram is logical: proposals keep an evidence digest and reference metadata, not copied provider records or a mutable foreign-key relationship to every finding.

## Service boundaries

### Research and recommendations

`GET /v1/prospects/{prospect_id}/commercial-research` reads the existing evidence and qualification data and returns one explanation row for each of the nine services. The existing `evaluate_services` recommendation logic supplies the classification. The commercial layer adds display state, category relevance, missing information, conflicting evidence, verification steps, user selections and possible deliverables. Qualification results are shown separately and are accepted only when their input digest still matches current inputs.

The evidence loader considers the latest completed, partial, failed or cancelled audit for the user's place, but retains observations as verified only when the audit is completed, identity is currently verified, the normalized audited URL matches the currently associated URL, the evidence is within the existing 30-day window, and no newer unresolved identity conflict applies. Missing or uncertain evidence stays missing or uncertain.

### User preferences and plans

Prospect preferences add `dismissed_suggestions` and `project_considerations`. They are user-entered records and are written to the existing prospect activity trail as `commercial_preferences_changed`.

`project_plans` contain user-authored objectives, requirements, possible deliverables, milestones, estimates, assumptions, dependencies, client confirmations, exclusions and internal notes. The API can combine editable starters for services the user explicitly selected. It does not copy provider business fields.

### Proposal drafts

`proposals` contain editable draft content, user-entered pricing, a version, an optional same-tenant plan link, a pilot tag, and an evidence digest/reference snapshot. `proposal_revisions` append snapshots of the draft text, amounts, totals, status and evidence references. These snapshots preserve proposal history without copying the underlying business record or website evidence.

Routes cover list/create/read/update/delete for plans and proposals, proposal revision reads, local duplication, and `POST /v1/commercial/pricing-preview`. The pricing preview is non-persistent. No send, publish, contact, export, billing or payment route is provided.

## Database and transaction controls

Migration `b7c4f0e2a931` is additive. It adds the commercial tables and preference columns, tenant composite foreign keys, version and JSON shape checks, pilot-scope triggers, forced row-level security, and scoped cleanup policies. Proposal revisions have tenant read/append policies and the application role cannot update or delete them.

Project plan and proposal edits lock the current row and compare the caller's version. A stale version returns HTTP 409; failed validation or integrity checks roll back the transaction and do not advance the version. A successful proposal change appends one immutable revision in the same transaction.

Deleting a plan detaches linked drafts through a trigger; deleting a prospect cascades through its plans, proposals and revisions. The trigger skips its update statement if no linked proposal remains. This keeps the regional pilot cleanup role without broad proposal update rights.

## Tenant and pilot isolation

- Prospect, plan, proposal and revision operations require the authenticated tenant and visible prospect.
- Composite foreign keys bind child rows to the same tenant, prospect and place. The optional plan must also match that scope.
- Forced RLS is checked using transaction-local tenant identity. Pilot-derived rows inherit `regional_pilot_id` from their prospect.
- The scoped regional index operator can read/delete only pilot-tagged derived rows under the pilot ID set by the purge path. It does not have broad update rights over proposal content.
- Expiry cleanup deletes revisions, proposals and plans before prospects and places. Suppression records remain preserved according to the established pilot policy.
- Tests exercised isolated tenants, cross-tenant denial, optimistic concurrency, plan/proposal deletion, and pilot expiry cleanup with synthetic records.

The actual local pilot was migrated only through the documented guarded pilot command after its no-query storage and authorization preflight. The preflight and migration wrote no business records. Live pilot discovery created no commercial plans, proposals or quotations.

## Evidence integrity and freshness

Evidence digests are SHA-256 hashes of the canonical current state: current website identity/status, audit reference and status, finding identifiers and fingerprints, qualification digest, and freshness state. A change to any material observation, title, measurement, source URL or identity field changes the digest.

When a draft's saved evidence no longer matches current evidence, the API returns `requires_review` and suppresses the old observations from the verified-observation list. A reference refresh requires the client to confirm that it reviewed the current digest. A prior revision remains visible as historical provenance with a stale warning; it is never silently represented as a current verified fact.

Free-form proposal fields accept only user-authored content. The schema forbids a user-supplied `verified_observations` field. Preview labels user-supplied overview text as unverified and renders current verified observations separately.

## Retention and operational boundaries

Commercial rows carry the inherited pilot tag. The Phase 3G pilot expiry and purge continue to govern them; Phase 4E did not extend the 30-day retention, the seven-day rollback window, or the January 20, 2027 pilot expiry. Synthetic integration coverage verified deletion of all new pilot-derived table rows.

No provider re-ingestion, paid AI API, external document service, CRM, business contact or real proposal persistence was used. Proposal duplication creates a local draft in the same tenant and pilot scope and does not bypass retention.
