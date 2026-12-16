# LeadMap Current Architecture

## Runtime

The browser uses React/Vite and Supabase Auth. It sends a Supabase access token to FastAPI. Middleware validates the token before application routes. PostgreSQL is the persistent source of truth; Redis carries Celery tasks; a separate worker performs provider discovery, website enrichment and scoring.

Only /health, /ready and CORS preflight are public. Application calls use /v1. Legacy mock-backed /api routes were removed; unknown routes remain behind the auth boundary.

## Authentication and tenant security

The backend accepts legacy HS256 when configured and asymmetric RS256 or ES256 using the Supabase JWKS endpoint. It verifies issuer, audience, expiry, role and a UUID subject. JWKS is cached for ten minutes; an unknown key ID forces a refresh. The integration validates local test signatures and the claims matrix. It does not contact a real Supabase project. EdDSA is not implemented.

After authentication, API queries include the verified user ID. The SQLAlchemy transaction hook sets app.user_id with PostgreSQL set_config(..., true), which is transaction-local. Worker sessions explicitly set the expected tenant before database access. RLS policies are enabled and forced on 21 application tables, including import_jobs and the five Phase 2 website audit tables. The application database role is not a superuser and lacks BYPASSRLS. The integration tested allowed and prohibited operations with that restricted role and verified identity reset on a reused connection.

A service-role value is not used by the application API or frontend. The separate user-provisioning helper needs a service-role environment value for its administrative task; keep it in a server-side secret manager and never in browser configuration.

## Persistence and migrations

Migration chain:

- 8cf9868b468c: initial schema.
- f84c3d9a1e20: durable scan membership and idempotency metadata.
- c9e7a4f18d23: forced tenant RLS.
- e7ac1b60d29f: provider provenance and durable state.
- f2571c8d0a31: tri-state website evidence status.
- c84a1df33b21: provider-qualified identities, source/license provenance, policy booleans, field states and tenant-scoped CSV import jobs.
- 4c6a82d91f30: user/provider website association and durable, tenant-isolated website audit evidence.

The integration runner applied the chain to a fresh database and upgraded a separate database containing representative legacy rows. Both reached head without Alembic drift. A duplicate-row fixture stopped at the intended guard and preserved both rows and the prior revision.

The model includes user/provider identity, scan sessions, scan membership, places, scores, enrichment, rules, campaigns, suppression, exports, settings, audits and drafts. Places are deduplicated on tenant, source provider and source ID. Each scan has independent membership and a saved scoring-rule snapshot.

## Scan and worker flow

An authenticated POST /v1/scans persists a pending session and queues the session/user IDs. Redis and Celery are real local processes in integration, with eager mode disabled. The worker changes persistent status, reads the fixture or authorized provider, upserts places, writes membership, enriches, scores only places in that scan and commits terminal state.

Celery uses late acknowledgement, worker-loss redelivery, bounded task timeouts and short integration visibility timeout. Cancellation is checked between work stages. Provider/worker failures become stored error codes. Reads expire overdue work. The runner killed a worker after accepting a task and verified redelivery, restart and idempotent completion.

## Provider and data flow

The active live discovery source is Overture Maps Places through DuckDB's remote GeoParquet reader. The release is pinned by OVERTURE_RELEASE (default 2026-11-18.0). Queries only read the Places theme, use projection, a city-specific bounding box, country/locality match, a supported taxonomy mapping, an approved-source allowlist, a 512 MB DuckDB memory limit, 128 MB temp-space cap, two threads, a 45-second query timeout and a server result cap. Network bytes are not exposed by the current DuckDB adapter and are reported as unmeasured.

The pilot catalog contains Manchester, UK and Lahore, Pakistan. These are approximate bounded search windows, not official city polygons; exact address locality filtering narrows results but does not prove municipal membership. No other live cities are advertised. Categories are matched against v2 taxonomy primary/hierarchy values. Overture source records are preserved by dataset name; unknown datasets and Foursquare records are rejected. CDLA and CC0 license identifiers, attribution, release, collection time and field availability are persisted.

The provider-independent record uses (user, source provider, external provider ID) for identity. Scan memberships remain separate, so repeat scans reuse each lead and retain each scan's membership without merging similar names across providers. PostgreSQL retains allowed business rows, provenance, scoring and enrichment. CSV export is a ZIP with businesses.csv, notices and the full CDLA agreement text when required.

Google Places remains blocked for persistence, analysis and export independently of the legacy approval flag. The provider abstraction still has a Google adapter for regression checks, but API requests fail closed before a live call and policy checks reject Google rows in normal storage paths. Redis carries task identifiers/status rather than provider rows. Browser query results are in-memory and are cleared on sign-out or account replacement.

## Enrichment and scoring

The Phase 1C scan enrichment keeps its bounded HTTP behavior. Phase 2 website audits use a separate `website_intelligence` service with URL and identity handling, public-IP validation and connection pinning, redirect/robots checks, bounded HTTP and HTML parsing, independent analyzers, evidence persistence and deterministic recommendations. Audits inspect at most five same-site pages and store structured observations rather than raw page bodies. Browser analysis is disabled because this checkout has no isolated browser with internal-service, credential, local-file and subresource controls. Website association by a user remains a candidate until page identity evidence corroborates it; no automated search provider is configured.

Scoring uses enabled rule fields/operators, skips disabled rules, preserves unknown data, persists fired-rule observations and score snapshots, and limits calculations to one scan's membership. Provider unknowns and failed enrichment do not create false negative signals. Website audit findings have separate observation-status, severity, confidence, scope and source fields; recommendations are linked to findings and suppressed when identity remains uncertain.

## Frontend

Hooks call /v1 and retain API error/empty states. Scan identity is in the URL. Discover requests the server's category and supported-location catalogs, displays Google as disabled, starts Overture scans, shows persisted progress/cancellation and scan history, and offers the explicit local fixture only when MOCK_DATA_MODE is enabled. CSV imports support template, mapping, preview, row errors, permission confirmation, progress and cancellation. Leads and detail views identify source and missing-data state.

Lead detail now supports manual candidate website association, audit progress/cancellation, persistent history, page evidence, findings, public contact channels, technology observations and recommendation rationale. The lead list accepts website audit status and finding-category filters. Unknown website information remains an explicit empty state rather than a no-website sales signal.

Account changes and logout clear React Query cache. First login preserves the pending first protected request to avoid an auth-event/cache race found during integration. Unsupported outreach drafting, account-wide deletion and untracked conversion history are shown as unavailable.

## Verification environment and remaining limits

scripts/verify_local.sh provisions its own local data directories and processes. On the tested host Docker was unavailable, so native local binaries from the ignored .toolchains directory were used. See README and INTEGRATION_TEST_REPORT for prerequisites and evidence.

Local test results do not prove production connection pooling, live Supabase keys, deployment configuration or uniform Overture coverage. The public-data pilot proves actual queries and local persistence only. Credential rotation remains a separate human-controlled incident gate. No production database was modified.

See [Phase 2 architecture](WEBSITE_INTELLIGENCE_ARCHITECTURE.md), [analyzer reference](ANALYZER_REFERENCE.md), [evidence model](EVIDENCE_MODEL.md), [Phase 2 pilot](WEBSITE_AUDIT_PILOT.md), [resource benchmarks](RESOURCE_BENCHMARKS.md), [Phase 2 report](PHASE_2_REPORT.md), [Phase 1C provider details](OVERTURE_PROVIDER.md), [policy matrix](DATA_POLICY_MATRIX.md), [CSV workflow](CSV_IMPORT.md), [Phase 1C pilot evidence](REAL_DATA_PILOT.md) and the [Phase 1C report](PHASE_1C_REPORT.md).

### Phase 2C intelligence verification

Deterministic regression, live Overture, pinned static audits and commercial review each have independent commands. The local pilot imports a licensed projection and reads the tenant-scoped audit, pages, findings and recommendations after restart. Query subprocesses expose sanitized timing and request metrics. Static website recommendations remain constrained to the supported profile documented in the [commercial policy](COMMERCIAL_RECOMMENDATION_POLICY.md).

### Phase 3 qualification

Lead qualification keeps profile fit, opportunity, ordinal confidence, contactability and eligible priority separate. The engine reads current auditable evidence, remains independent of discovery availability and writes its own immutable history. Four tenant tables add profile, result, review and batch records. Concurrent public website inspection is disabled under the one-audit admission limit. See [qualification architecture](QUALIFICATION_ARCHITECTURE.md) and [audit concurrency](AUDIT_CONCURRENCY_REPORT.md).
