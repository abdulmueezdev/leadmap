# LeadMap API Contract

All application routes require Authorization: Bearer <Supabase access token>. Only /health, /ready and CORS preflight are public. The integration tested local signed identities and database ownership; it did not connect to a real Supabase project.

Responses generally use { "data": ..., "meta": ..., "errors": null }. Auth, validation, ownership and provider errors return an HTTP status and safe detail. Internal provider error codes are stored on scans; API responses do not return raw provider messages or credentials.

## Infrastructure

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /health | Liveness; does not contact PostgreSQL. |
| GET | /ready | Executes SELECT 1; returns 503 if PostgreSQL is unavailable. |

## Settings and dashboard

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /v1/settings | Creates defaults if needed; returns account settings and whether a provider key is configured. Never returns the key. |
| PATCH | /v1/settings | Persists supplied fields. Provider keys are encrypted at rest when ENCRYPTION_KEY is configured. |
| GET | /v1/dashboard/stats | Owner-scoped totals and available score counts. Unsupported send/conversion history is not inferred. Provider rows are hidden when the Google storage/export gate is false. |

## Scans

POST /v1/scans accepts query, city, provider, category, location_id, optional owned rule_set_id, max_results and mock_data_mode. Extra fields are rejected. For Overture, category and location_id must match the server's supported options. Fixture mode requires both explicit request selection and server-side MOCK_DATA_MODE=true. Google live calls and Google-derived persistence remain disabled.

GET /v1/discovery/options returns enabled providers, supported category IDs/labels, the bounded city catalog, server result cap, fixture availability and pinned Overture release. Bounding boxes are approximate search windows, not legal city boundaries.

A successful submission persists and queues the scan, returning the session ID, status, query, city, result limit, progress counts, cancellation state, safe error code, timestamps and mode. Queue failure becomes a persisted terminal failure. The actual integration uses Redis and a non-eager Celery worker.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /v1/scans?offset=0&limit=50 | Lists the caller's scans and expires overdue active work. |
| POST | /v1/scans | Creates and enqueues a scan. |
| GET | /v1/scans/{scan_id} | Owner-scoped status; overdue active work becomes failed or cancelled. |
| POST | /v1/scans/{scan_id}/cancel | Sets cancellation request; pending work is cancelled immediately. |
| GET | /v1/scans/{scan_id}/leads?offset=0&limit=50 | Lists only places attached to that scan and uses its saved rule snapshot. |

Scan lead rows include provider-qualified identity, country and formatted address, category hierarchy, coordinates, source version, license/attribution, field availability and scoring observations. Overture's missing ratings/review counts remain `null`.

## CSV imports

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /v1/imports/template.csv | Downloads the eight-column import template. |
| POST | /v1/imports/preview | Accepts multipart CSV (2 MB, 500 rows, 32 columns max), column_mapping JSON, and returns a tenant-scoped preview and invalid rows. |
| POST | /v1/imports/{import_id}/confirm | Requires permission_confirmed=true, persists a provider-independent import scan and queues the shared enrichment/scoring path. |
| GET | /v1/imports and /v1/imports/{import_id} | Lists or polls the caller's import jobs and expires stale previews when the import API is used. |
| POST | /v1/imports/{import_id}/cancel | Cancels a preview or requests cancellation of active processing. |

Uploads must be UTF-8 CSV with a business name and explicit source-information column. Google, Yelp and HERE-sourced records are rejected. Each row is keyed by a stable hash of normalized name/address/city/country/category; repeat imports preserve provider-qualified identity and create a new scan membership. Preview payloads expire after one hour and are erased when expired/cancelled/imported or on the next import API cleanup pass.

Statuses are pending, gathering, enriching, scoring, completed, failed and cancelled. A genuine empty provider result completes with zero counts. Provider timeout, invalid response, credentials, rate limit and disabled-policy cases fail with safe codes. The application never substitutes fixture data after a live-provider error.

## Leads and rules

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /v1/leads | Owner-scoped search, city, scan, signal, score, website audit status and finding-category filters with offset/limit. |
| GET | /v1/leads/{place_id}?scan_id=... | Owner-scoped business, score breakdown and enrichment. A supplied scan must own the place membership and its rule snapshot is used. Unknown fields remain null/unknown. |
| PATCH | /v1/leads/{place_id}/status | Updates an owned lead only. |
| POST | /v1/leads/{place_id}/outreach-draft | Returns 501 until evidence-based draft generation is implemented. |
| GET/POST | /v1/rule-sets | Lists or creates the caller's rule sets. |
| PATCH | /v1/rule-sets/{rule_set_id} | Renames or changes an owned set's default. |
| GET/POST | /v1/rule-sets/{rule_set_id}/rules | Lists/adds rules for an owned set. |
| PATCH | /v1/rule-sets/{rule_set_id}/rules/{rule_id} | Updates an owned rule. |
| PATCH | /v1/rule-sets/{rule_set_id}/rules | Batch-updates rules that all belong to the set. |
| DELETE | /v1/rule-sets/{rule_set_id}/rules/{rule_id} | Deletes an owned rule. |
| POST | /v1/rule-sets/{rule_set_id}/preview | Previews saved rules with unsaved overrides. |

## Suppression, campaigns and exports

| Method | Path | Behavior |
| --- | --- | --- |
| GET/POST | /v1/suppression | Lists or suppresses the caller's places; duplicate suppression is idempotent. |
| DELETE | /v1/suppression/{entry_id} | Deletes one owned suppression entry. |
| DELETE | /v1/suppression | Clears the caller's suppression list. |
| GET/POST | /v1/campaigns | Lists or creates the caller's campaigns. |
| POST | /v1/campaigns/{campaign_id}/leads | Adds up to 500 owned leads idempotently. |
| GET | /v1/campaigns/{campaign_id}/leads | Lists leads for an owned campaign. |
| GET | /v1/exports | Lists the caller's persisted export jobs. |
| POST | /v1/exports | Creates a scoped export. Restricted or unknown-license rows are rejected or omitted by policy. |
| GET | /v1/exports/{export_id}/download | Downloads a completed ZIP with businesses.csv and required notice files owned by the caller. |

The export route is owner-scoped and CSV-formula-safe, including leading whitespace before formula characters. It stores ZIP bytes in PostgreSQL; there is no automated export expiry/deletion policy yet. Overture rows include source/license/attribution columns and the full CDLA-Permissive-2.0 text when applicable. Foursquare rows remain excluded because its full Apache notice has not been packaged.

## Website association and audits

All routes below require the authenticated caller and operate only on leads whose provider/source remains eligible for analysis under the data-policy layer.

| Method | Path | Behavior |
| --- | --- | --- |
| PATCH | /v1/leads/{place_id}/website | Associate, replace or clear a candidate `http`/`https` website URL. Stores whether the value came from the provider or user. Association alone does not verify official ownership. |
| GET | /v1/leads/{place_id}/website-audits | Lists the caller's bounded audit history for the lead. |
| POST | /v1/leads/{place_id}/website-audits | Queues an audit and returns 202. Missing website or an active duplicate returns 409; invalid URL returns 422; per-user or global queue limits return 429; disabled audit or unavailable queue returns 503. |
| GET | /v1/website-audits/{audit_id} | Returns owner-scoped status/progress, inspected pages, findings, contacts, recommendations and metrics. |
| PATCH | /v1/website-audits/{audit_id}/recommendations/{recommendation_id}/assessment | Stores owner assessment. Send JSON fields `state` (`confirmed` or `dismissed`) and `reason` (1–500 non-whitespace characters after trimming). An inaccessible recommendation returns 404. |
| POST | /v1/website-audits/{audit_id}/cancel | Requests cooperative cancellation; terminal audits are returned unchanged. |

Audit states are pending, running, completed, partial, failed and cancelled. The worker persists an unexpected result-save failure as a terminal `failed` audit with `audit_persistence_error`, so it does not hold the active-audit limit indefinitely. Findings distinguish observed-present, observed-absent-within-scope, unknown, inspection-failed and not-applicable. Recommendations refer to persisted finding IDs and are omitted when website identity remains uncertain. `GET /v1/leads` accepts `website_audit_status` (`not_audited`, `pending`, `running`, `completed`, `partial`, `failed`, `cancelled`) and `finding_category` filters. Browser analysis is disabled in this release; reports expose that analyzer status rather than simulating a result. See [the evidence model](EVIDENCE_MODEL.md) and [architecture](WEBSITE_INTELLIGENCE_ARCHITECTURE.md).

## Tenant enforcement

The application sends the verified subject UUID through owner-scoped queries; forced RLS policies apply to 21 application tables, including all five website-audit tables. The restricted integration role is not superuser and does not bypass RLS. API isolation and direct database RLS operations passed with local fixture users. This does not replace verification against the production database role, pool, identity provider or deployment.

### Phase 2C recommendation records

An audit includes the analyzer version and profile. Each recommendation includes `classification`, `observation`, `evidence_confidence`, `evidence_finding_ids`, `rationale`, `inspection_limitations`, `human_verification_required` and optional `assessment`. Older recommendations may omit Phase 2C classifications. Assessment contains state, reason and reviewed UTC timestamp. The operation preserves the original findings and automated classification.

## Phase 3 qualification API

All routes require tenant authentication. Qualification profiles are distinct from legacy rule sets. Responses use the existing data envelope.

| Method | Path | Behavior |
| --- | --- | --- |
| GET / POST | `/v1/qualification/profiles` | Enumerate profiles and presets or create an owned profile. |
| PUT | `/v1/qualification/profiles/{profile_id}` | Validate and revise target attributes, exclusions, offered services, evidence threshold, preferred channels and weights. |
| GET / POST | `/v1/qualification/profiles/{profile_id}/leads/{place_id}` | GET returns current preview plus history. POST persists a current result or returns the existing identical snapshot. |
| GET | `/v1/qualification/profiles/{profile_id}/queue` | Current qualification of the latest 100 allowed records. Optional `service` and `status` filters apply before sorting this bounded window by eligible priority. |
| POST | `/v1/qualification/results/{result_id}/services/{service}/reviews` | Append state `confirmed`, `dismissed` or `research`, a reason and optional supporting observation. An outdated snapshot returns 409. |
| POST | `/v1/qualification/profiles/{profile_id}/batches` | Submit up to 20 lead IDs with a stable request UUID. Reuse of the UUID and same inputs returns the existing batch. A different payload returns 409. |
| GET / POST | `/v1/qualification/batches/{id}` / `/v1/qualification/batches/{id}/cancel` | Read durable per-lead progress or request cooperative cancellation. |

Audit readback also includes dispatched, received, started, heartbeat and completion timestamps. An additional website audit receives 429 while the serial admission slot is reserved. `worker_queue_timeout`, `worker_start_timeout` and `audit_dispatch_failed` are retryable audit dispositions. An unused dimension has a null value and an availability status.

## Phase 3C opportunity discovery and website research

| Method | Path | Behavior |
| --- | --- | --- |
| POST | `/v1/scans` with optional `opportunity` | Opportunity requires `service`, 1–3 category IDs, optional supported `indicators` and `preferred_channels`. More than 20 candidates returns 422; valid requests use existing Overture and QualificationProfile. |
| GET | `/v1/scans/{scan_id}/opportunity-results` | Returns owner-scoped candidate reasons, known/missing evidence, next action, contact-channel types, website/audit state, provenance, behavior semantics and distinct status counts. |
| GET / POST | `/v1/leads/{place_id}/website-investigations` | Read the latest 50 append-only user-attested records or create one with URL, scope, sources, observation time, method, rationale and uncertainty. |

User statements use `user_attested_absence` or `user_attested_corroboration`; they cannot claim independent verification. The API rejects the old `absence_confirmed`, `independently_corroborated` and caller-supplied `verified_official` labels. Weak research does not erase a provider or audited website; conflict is retained. Changing a strong association requires explicit actor action and rationale. Investigation rows cannot be updated or deleted. All routes require tenant identity and data-policy eligibility; active audits block association changes. Qualification uses audit findings only when their normalized URL matches the current association. The discover UI shows research candidates separately from qualified counts.
