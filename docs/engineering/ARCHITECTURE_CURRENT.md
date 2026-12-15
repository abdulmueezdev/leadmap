# LeadMap Current Architecture

## Runtime

The browser uses React/Vite and Supabase Auth. It sends a Supabase access token to FastAPI. Middleware validates the token before application routes. PostgreSQL is the persistent source of truth; Redis carries Celery tasks; a separate worker performs provider discovery, website enrichment and scoring.

Only /health, /ready and CORS preflight are public. Application calls use /v1. Legacy mock-backed /api routes were removed; unknown routes remain behind the auth boundary.

## Authentication and tenant security

The backend accepts legacy HS256 when configured and asymmetric RS256 or ES256 using the Supabase JWKS endpoint. It verifies issuer, audience, expiry, role and a UUID subject. JWKS is cached for ten minutes; an unknown key ID forces a refresh. The integration validates local test signatures and the claims matrix. It does not contact a real Supabase project. EdDSA is not implemented.

After authentication, API queries include the verified user ID. The SQLAlchemy transaction hook sets app.user_id with PostgreSQL set_config(..., true), which is transaction-local. Worker sessions explicitly set the expected tenant before database access. RLS policies are enabled and forced on 15 application tables. The application database role is not a superuser and lacks BYPASSRLS. The integration tested allowed and prohibited operations with that restricted role and verified identity reset on a reused connection.

A service-role value is not used by the application API or frontend. The separate user-provisioning helper needs a service-role environment value for its administrative task; keep it in a server-side secret manager and never in browser configuration.

## Persistence and migrations

Migration chain:

- 8cf9868b468c: initial schema.
- f84c3d9a1e20: durable scan membership and idempotency metadata.
- c9e7a4f18d23: forced tenant RLS.
- e7ac1b60d29f: provider provenance and durable state.
- f2571c8d0a31: tri-state website evidence status.

The integration runner applied the chain to a fresh database and upgraded a separate database containing representative legacy rows. Both reached head without Alembic drift. A duplicate-row fixture stopped at the intended guard and preserved both rows and the prior revision.

The model includes user/provider identity, scan sessions, scan membership, places, scores, enrichment, rules, campaigns, suppression, exports, settings, audits and drafts. Places are deduplicated on tenant, source provider and source ID. Each scan has independent membership and a saved scoring-rule snapshot.

## Scan and worker flow

An authenticated POST /v1/scans persists a pending session and queues the session/user IDs. Redis and Celery are real local processes in integration, with eager mode disabled. The worker changes persistent status, reads the fixture or authorized provider, upserts places, writes membership, enriches, scores only places in that scan and commits terminal state.

Celery uses late acknowledgement, worker-loss redelivery, bounded task timeouts and short integration visibility timeout. Cancellation is checked between work stages. Provider/worker failures become stored error codes. Reads expire overdue work. The runner killed a worker after accepting a task and verified redelivery, restart and idempotent completion.

## Provider and data flow

The current provider is Google Places API (New), plus a deterministic fixture adapter behind a BusinessDiscoveryProvider protocol. A false-by-default GOOGLE_PLACES_STORAGE_APPROVED gate blocks live requests and exports. The runner kept it false and verified the safe error. No live provider request or vendor billing occurred.

The current Google client asks for place ID, name, address/address components, phone, website, rating/review count, types, coordinates, business status and pagination token. Stored fields and data rights are detailed in DATA_PROVIDER_STRATEGY.md. Redis carries task identifiers/status rather than business records. PostgreSQL retains records and exports. Browser query results are in-memory and are cleared on sign-out or account replacement.

Do not enable the Google gate merely because an environment variable exists. The application has no field-specific expiry/purge. Google policy currently permits a limited 30-day cache for Places coordinates under specified terms, while this implementation has no coordinate expiry. Provider-derived scoring, durable CRM fields, CSV output and visible attribution also require rights review.

## Enrichment and scoring

Website enrichment uses bounded HTTP(S) requests, public-address checks, redirect restrictions and robots handling. It stores parsed business-site signals rather than page bodies. DNS validation is not pinned to the eventual connection IP, so DNS rebinding remains a residual security risk.

Scoring uses enabled rule fields/operators, skips disabled rules, preserves unknown data, persists fired-rule observations and score snapshots, and limits calculations to one scan's membership. Website absence is marked only when verified. Provider unknowns and failed enrichment do not create false negative signals.

## Frontend

Hooks call /v1 and retain API error/empty states. Scan identity is in the URL. Login, fixture scan, status progress, scan-filtered leads, details, refresh, logout and account switching passed in Chrome. The test uses local auth fixtures, not a real Supabase account.

Account changes and logout clear React Query cache. First login preserves the pending first protected request to avoid an auth-event/cache race found during integration. Unsupported outreach drafting, account-wide deletion and untracked conversion history are shown as unavailable.

## Verification environment and remaining limits

scripts/verify_local.sh provisions its own local data directories and processes. On the tested host Docker was unavailable, so native local binaries from the ignored .toolchains directory were used. See README and INTEGRATION_TEST_REPORT for prerequisites and evidence.

Local test results do not prove production connection pooling, live Supabase keys, live provider permissions, deployment configuration or third-party data quality. Credential rotation remains a separate human-controlled incident gate. No production database or remote service was modified.
