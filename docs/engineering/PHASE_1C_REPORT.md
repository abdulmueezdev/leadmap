# LeadMap Phase 1C Report

**Assessment date:** 2026-12-16<br>
**Branch:** `codex/phase1c-overture-discovery`<br>
**Recovery checkpoint:** `098f17aaf3cb29d39f104d0dd526e040a6c49aab`<br>
**Release status:** local review only; no push or deployment

## Outcome

LeadMap now discovers real business records from the Overture Places theme and sends them through the existing scan, PostgreSQL persistence, website inspection, scoring, retrieval and export paths. A second ingestion route imports user-supplied CSV through the same provider-neutral model and worker stages. The database no longer assumes Google Place IDs are universal identities.

Google live discovery and Google-derived retention, analysis and export remain disabled. A mutable legacy approval flag cannot enable those rights. Unknown Overture sources, mismatched license declarations and Foursquare records are denied. Foursquare remains excluded until its Apache NOTICE can be delivered with exports.

## Architecture decisions

- **Provider access:** DuckDB 2.0.1 reads projected columns from the pinned Overture Places GeoParquet release directly from public S3. No global dataset download, paid API, regional cache or new production service was introduced.
- **Bounds:** exact country and locality predicates plus one of two documented approximate bounding boxes. A box is a search window, not a city boundary.
- **Identity:** unique `(user_id, source_provider, external_provider_id)`; repeat scans upsert the same provider record and retain separate scan memberships.
- **Rights:** a fail-closed source/license policy is used at ingestion, reads, scoring and export. Overture ZIP exports include row provenance/attribution, `NOTICES.txt` and the full CDLA-Permissive-2.0 text where applicable.
- **CSV:** preview, column mapping, row validation, duplicate checks, explicit source and permission attestation, progress and cancellation are persisted per tenant.
- **Unknown fields:** missing rating/review values remain `null`; absent websites and inspection failures are distinguished from unknown website state. Unknown evidence does not create low-rating, low-review or no-website signals.

## Database change

Migration `c84a1df33b21` adds provider-qualified identities and source fields to `places`, provider/category/location metadata to `search_sessions`, generic suppression identity, and the RLS-protected `import_jobs` table. Existing rows are retained and backfilled with conservative unknown rights. Downgrade refuses to discard new provider records or import jobs. Fresh migration, upgrade from `8cf9868b468c`, duplicate legacy guard and Alembic drift checks passed.

## Verification

The full isolated runner passed with fresh local PostgreSQL 16, Redis 8, API, non-eager Celery workers and browser verification:

- 20 backend tests passed.
- 18 frontend tests passed across 7 files; lint passed.
- Production frontend build passed. Vite reports the main JavaScript chunk at approximately 630.55 kB minified (179.44 kB gzip), above its 500 kB advisory threshold.
- 12 deterministic integration scenarios passed; the live-pilot run adds a 13th passing scenario.
- Browser discovery, fixture scan, lead filtering/detail, CSV preview/import, logout and account switching passed with 32 observed responses, 21 unique safe response forms, zero console errors and zero page errors.
- Fresh schema and upgrade schema reached revision `c84a1df33b21` with no Alembic drift. Sixteen application tables have forced RLS and sixteen tenant policies. Restricted-role and cross-tenant checks passed.
- Current worktree secret audit passed after evidence packaging. Reachable-history audit still returns nonzero for 30 redacted candidates; all remain unresolved pending owner review.

Reproduce from this checkout with:

```sh
LEADMAP_PGPORT=64430 LEADMAP_REDISPORT=64377 LEADMAP_APIPORT=48082 LEADMAP_FRONTEND_PORT=44170 LEADMAP_AUTHPORT=44171 ./scripts/run_real_overture_pilot.sh
```

The runner records the exact invocation and sanitized outputs under [`evidence/phase1c`](evidence/phase1c/). A deterministic-only run uses the same command with `./scripts/verify_local.sh`.

## Acceptance gates

| Gate | Verdict | Evidence / limit |
| --- | --- | --- |
| P01 — Previous baseline preserved | PASS | Recovery commit remains the parent checkpoint; Phase 1B evidence was preserved; work is on a new local branch. |
| P02 — Provider licenses and obligations documented | PASS | Source-specific allowlist, license checks, attribution and CDLA export text are documented and tested. Foursquare is denied. |
| P03 — Provider-independent data model verified | PASS | Generic external identity and provenance migration passed fresh/upgrade checks. |
| P04 — Geographic discovery verified | PASS | Manchester GB and Lahore PK returned exact-country/locality results within their configured boxes. Boxes do not prove city-boundary membership. |
| P05 — Category matching verified | PASS | All returned pilot rows matched the requested taxonomy family; 20/20 relevant per target. |
| P06 — Real Overture records retrieved | PASS | Three live, pinned-release scans returned 20 records each. |
| P07 — Real records persist in PostgreSQL | PASS | Twenty scan memberships per target were counted in PostgreSQL and remained after API/worker restart. |
| P08 — Tenant isolation and deduplication verified | PASS | RLS, import isolation, provider-qualified dedup and independent scan memberships passed. Repeated live scan left total Overture places at 60. |
| P09 — Provenance and attribution verified | PASS | Source lists, version, license set, attribution and field states persist; ZIP export carries required notices and CDLA text. |
| P10 — Missing data handled correctly | PASS | Null ratings/reviews and unknown websites did not produce unsupported scoring signals. |
| P11 — CSV ingestion verified | PASS | Template, mapping, invalid rows, permission denial, valid import, repeat import, progress, cancellation and tenant isolation passed. |
| P12 — Provider failure and cancellation verified | PASS | Safe provider failures, empty results, active/pending cancellation and worker recovery passed deterministic fault scenarios. Live network outage injection was not performed. |
| P13 — Browser workflows verified | PASS | Browser workflow passed with zero console/page errors; sanitized screenshots are included. |
| P14 — Retention/export policy enforcement verified | PASS | Unknown/mismatched sources and Google records are denied; permitted Overture exports include license materials. |
| P15 — Existing regression suite passes | PASS | Backend, frontend, migration, RLS and browser checks passed. |
| P16 — Performance and cost assessment completed | PARTIAL | Query durations, sampled worker RSS and local database growth were measured. DuckDB did not expose network bytes; cloud egress/hosting cost is therefore unpriced. |
| P17 — Security containment rechecked | PASS | No current-worktree matches. Historical findings are redacted and remain unresolved. |
| P18 — Owner credential rotation confirmed | BLOCKED | No owner-side revocation/rotation confirmation was provided. Do not deploy. |
| P19 — Documentation and reproducibility verified | PASS | Required engineering docs, script, migration, sanitized evidence and screenshots are present. |

## Security and scope limits

The scanner found 30 reachable-history candidates, but pattern output cannot prove which are credentials or whether they remain live. No credential values are reproduced here. Owner-side verification and rotation remain separate. This work did not use production credentials, modify a production database, connect to live Supabase, validate a Google account or deploy. The existing website inspector still has a DNS-rebinding residual and its host delay is process-local.

The Overture pilot is evidence for this pinned release, these two search windows and the sampled records only. It is not proof of complete local business coverage or current operating details.

See [provider design](OVERTURE_PROVIDER.md), [policy matrix](DATA_POLICY_MATRIX.md), [CSV workflow](CSV_IMPORT.md) and [pilot details](REAL_DATA_PILOT.md).
