# Website Audit Evidence Model

## Persistent records

`website_audits` is the durable audit envelope: tenant, place, candidate URL/source, identity status/confidence/evidence, status/progress/cancellation, analyzer versions/status, aggregate metrics, safe error code, timestamps and a nullable previous-audit reference.

`website_audit_pages` stores the exact requested/final page URLs, role, ordinal, outcome, HTTP status, redirects, content type, response time and bytes, TLS outcome, robots decision and inspection timestamp.

`website_findings` stores a stable finding key/code, analyzer name/version, category, human title, observation, observation status, severity, evidence confidence, source URL, inspection method, measurement values, scope limitations, suggested next action and timestamp.

`website_contacts` stores public contact type/value/normalized value, source URL, discovery method, published/deliverability flags, provider provenance and discovery timestamp. `deliverability_verified` remains false: LeadMap does not send test messages or run SMTP checks.

`website_recommendations` stores the service category, rationale, finding UUIDs, evidence confidence and inspection limitations. Recommendations are separate from observations and must reference findings from the same audit.

## Tenant and referential integrity

Audit tables have forced row-level security. An audit is owned by one user and one place; composite foreign keys ensure pages/findings/contacts/recommendations match the parent audit's tenant and place. Finding/contact/recommendation natural keys prevent inconsistent duplication within one audit. API reads also filter by the verified owner. The migration is `4c6a82d91f30_website_intelligence.py`.

## Evidence quality rules

1. Every positive/negative technical statement must identify inspected source pages and a method.
2. `observed_absent` must name the inspected scope and must not imply whole-site absence.
3. Unretrieved, blocked, unsupported, oversized, timed-out or unknown data stays unknown or `inspection_failed`.
4. Severity describes technical concern; confidence describes evidence reliability; neither is lead-conversion probability.
5. Recommendations refer to actual finding IDs, and uncertain website identity suppresses recommendations.
6. A public email/phone is a published contact with source provenance, not a verified person, owner or deliverable address.
7. No raw HTML response body is saved. Only structured page measurements and limited excerpts/signatures needed to explain findings are stored.
8. Previous audit evidence remains addressable through `previous_audit_id`; repeat audits do not overwrite prior findings.

## Lifecycle and minimization

Defaults are 365-day retention, a 20-audit per-place cap and a 2,000-audit per-user cap. Terminal history is pruned on new audit creation. Pending/running audits are not pruned. The audit queue is bounded independently from retention. These defaults are operational controls and should be aligned with the eventual product data-retention policy before deployment.

The sanitized review bundle removes business names, contact values, audit/tenant IDs, raw logs and arbitrary page content. It retains only allowlisted host/path, finding codes/titles/statuses, contact types, analyzer states, response/resource counts and screenshots from local synthetic fixtures.

## Phase 3 qualification evidence

Automated qualification records retain their audit and linked finding IDs, source profile and revision, model version, dimension methods, timestamps and explanations. Stale results remain in history. Observations in an owner assessment retain an actor and time in a separate review record. An owner confirmation cannot establish autonomous website or browser verification. Contactability stores source types, freshness and usage restrictions independently of priority. It does not store guessed addresses or assert deliverability and consent.
