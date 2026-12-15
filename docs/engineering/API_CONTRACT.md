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

POST /v1/scans accepts a bounded query, city, optional owned rule_set_id, max_results and mock_data_mode. Extra fields are rejected. Fixture mode requires both explicit request selection and server-side MOCK_DATA_MODE=true. Live Google calls require GOOGLE_PLACES_STORAGE_APPROVED=true; the production default is false.

A successful submission persists and queues the scan, returning the session ID, status, query, city, result limit, progress counts, cancellation state, safe error code, timestamps and mode. Queue failure becomes a persisted terminal failure. The actual integration uses Redis and a non-eager Celery worker.

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /v1/scans?offset=0&limit=50 | Lists the caller's scans and expires overdue active work. |
| POST | /v1/scans | Creates and enqueues a scan. |
| GET | /v1/scans/{scan_id} | Owner-scoped status; overdue active work becomes failed or cancelled. |
| POST | /v1/scans/{scan_id}/cancel | Sets cancellation request; pending work is cancelled immediately. |
| GET | /v1/scans/{scan_id}/leads?offset=0&limit=50 | Lists only places attached to that scan and uses its saved rule snapshot. |

Statuses are pending, gathering, enriching, scoring, completed, failed and cancelled. A genuine empty provider result completes with zero counts. Provider timeout, invalid response, credentials, rate limit and disabled-policy cases fail with safe codes. The application never substitutes fixture data after a live-provider error.

## Leads and rules

| Method | Path | Behavior |
| --- | --- | --- |
| GET | /v1/leads | Owner-scoped search, city, scan, signal and score filters with offset/limit. |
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
| POST | /v1/exports | Creates a scoped CSV export. Google-sourced rows are rejected while approval is false. |
| GET | /v1/exports/{export_id}/download | Downloads a completed export owned by the caller. |

The export route is owner-scoped and CSV-formula-safe. It stores file bytes in PostgreSQL; there is no automated expiry/deletion policy yet. Do not enable Google export until the exact data license, field retention, attribution and derivative-data use are confirmed.

## Tenant enforcement

The application sends the verified subject UUID through owner-scoped queries. A database transaction hook sets app.user_id with transaction-local PostgreSQL configuration; forced RLS policies apply to 15 application tables. The restricted integration role is not superuser and does not bypass RLS. API isolation and direct database RLS operations passed with local fixture users. This does not replace verification against the production database role, pool, identity provider or deployment.
