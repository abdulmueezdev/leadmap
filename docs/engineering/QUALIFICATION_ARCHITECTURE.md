# Qualification architecture

Discovery continues to write provider-qualified business records. Public HTML audits continue to write immutable audit snapshots and scoped observations. The Phase 3 evaluator reads those two inputs, the selected profile revision, current suppressions and the latest same-profile human assessment for that audit. It neither triggers new discovery nor fetches website content.

| Relation | Purpose |
| --- | --- |
| qualification_profiles | Owner-scoped targeting, service preferences, evidence threshold and weights. |
| qualification_results | Per-lead and per-profile immutable calculation, input digest, audit reference, dimensional results and eligible priority. |
| qualification_reviews | Append-only actor, time, selected service, rationale and optional first-hand evidence text. |
| qualification_batches | Bounded idempotent request, current status, per-item checkpoint, cancellation and terminal result. |

The advisory execution claim and SQL-backed immutable input key address separate concerns. Audit claims serialize website work. Qualification input digests converge repeated submissions with identical evidence into one stored result. Changed evidence, profile revision, suppression, current website or age boundary generates a new preview. Saving a result, confirming an assessment or running a batch persists the new snapshot. The lead-detail panel invalidates qualification views after an audit reaches a terminal state or a user changes the website. History is not silently rewritten. A previously stored audit reference can become historical after audit retention prunes the source.

Changes are at revisions `33f9ac12b8e0`, `64e052a19c3b`, `8b73e0a4c1d9` and `c3a7f1d8b204`. The first adds nullable lifecycle data without rewriting prior audit records. The second adds four forced-RLS relations. The third stores opportunity intent on an existing scan, associates its same-tenant qualification profile and adds append-only forced-RLS website investigation evidence. The fourth reclassifies user statements, records prior website association and canonical effect, and rejects direct history mutation. Tenant-aware foreign keys constrain service history, reviews, batch work, search intent and website investigation ownership. New endpoints also check tenant and provider rights explicitly. Published channel values stay in their original evidence models and are omitted from qualification projections.

Qualification model v2 requires an automated audit that verifies the current normalized website before using audit findings. Replacing the candidate changes the input digest; previous audit findings and results remain history and are not projected as current. User-attested absence and corroboration are provenance context, not independent identity or positive opportunity evidence. Each service result exposes its evidence class and labels buying interest `not_assessed`.

Bulk qualification accepts up to twenty unique lead IDs and a caller-supplied request UUID. It permits one active batch per tenant, persists an item after each lead, and reports individual errors. The batch holds its starting profile revision, releases locks between committed items and cooperatively stops before the next item after cancellation. A ten-minute deadline bounds stale pending and active statuses. A worker replay resumes from the durable item count. Old batch state remains readable by the owner. A consumer may recover the task after a broker visibility interval. Expired work is surfaced on a status request or a subsequent submit.
