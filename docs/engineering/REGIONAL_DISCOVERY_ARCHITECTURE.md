# Regional discovery architecture — Phase 3G

**Status:** Implemented behind owner, source-rights, and local-storage gates. No
real Overture records have been queried or persisted in this phase.

## Decision

Use the existing PostgreSQL application database as the durable regional index.
Do not create a second persistent DuckDB database. PostgreSQL already supplies
the application's durable transactions, row-level security, migrations, and
tenant-owned lead records. A second database would add another backup, access,
refresh, and deletion boundary without a demonstrated benefit for this one-city
pilot.

DuckDB remains a transient reader for Overture GeoParquet. It queries only
STAC-selected files, runs in memory, caps memory at 512 MiB, disables object
caching and disk spill, verifies TLS, and closes its connection and temporary
directory on every exit. Raw mixed-source Parquet is not written to disk.

## Data flow

```mermaid
flowchart LR
    A[Manual pinned refresh] --> B[Owner and storage preflight]
    B --> C[Pinned Overture STAC]
    C --> D[Lahore-intersecting Places files]
    D --> E[Transient DuckDB query]
    E --> F[Source, license, geography, category, identity filters]
    F --> G[Normalized staged PostgreSQL revision]
    G --> H[Schema, provenance, count, checksum validation]
    H --> I[Atomic active revision switch]
    I --> J[Existing Discover UI and scan worker]
    J --> K[Local index search with tenant suppression]
    K --> L[Tenant-owned scan and lead records]
```

The normal Lahore search path reads the active local revision. A missing,
expired, invalid, or disabled index returns an explicit error/status. The code
does not fall back to per-search remote Overture queries. The existing remote
provider remains available only as the manually invoked ingestion path and as a
separately controlled diagnostic.

## Ingestion boundary

`regional_ingestion.py`:

1. Requires an explicitly approved pinned release/schema pair.
2. Reads the release's STAC metadata and selects Place files intersecting the
   supported Lahore bounding box. The existing STAC selector validates the
   release, exact bucket/theme path, declared size, and file-count/byte caps.
3. Uses a fixed projection containing identity, name, taxonomy, confidence,
   address, source provenance, operating status, point coordinates, websites,
   and phones. Website and phone fields are retained only when their source
   provenance is permitted. Unknown fields stay unknown.
4. Applies Lahore locality/bounds and supported business-category filters, then
   normalizes and checks each source before a row reaches the persistence
   callback. Unknown sources, denied licenses, mismatches, missing provenance,
   malformed rows, closed businesses, and duplicate provider identities are
   rejected or counted.
5. Enforces a bounded candidate limit. Exceeding it fails the refresh rather
   than weakening policy or silently publishing a partial index.
6. Produces aggregate counts, release/schema identifiers, per-record source and
   field provenance, and a versioned digest manifest. It never stores the raw
   mixed-source response.

The extraction process is child-isolated, time-bounded, cancellation-aware, and
sets its core-dump size to zero. `httpfs` uses certificate verification with a
pinned extension directory; automatic extension installation, credential
refresh, and DuckDB spill are disabled.

## Source policy and attribution

The code's allowlist maps the listed CDLA-Permissive-2.0 Places sources and
AllThePlaces under CC0-1.0. Foursquare is explicitly denied even though Overture
lists its Apache-2.0 source license; unknown sources and missing source lists are
denied. Provider attribution, license identifiers, release, and source
provenance are carried into the normalized record. Pilot records are blocked
from export.

The [Overture Places guide](https://docs.overturemaps.org/guides/places/) says
the Places theme is multi-license by source. The [Overture attribution and
licensing page](https://docs.overturemaps.org/attribution/) lists the source
licenses. The official [CDLA-Permissive-2.0 terms](https://cdla.dev/permissive-2-0/)
permit use and modification subject to the agreement; data sharing requires
making the license text available. The implementation continues to deny
Foursquare and blocks pilot exports. These documents confirm license labels and
their general terms, but they do not substitute for validating the provenance
of each real row. No row-level rights result was produced because this phase
performed no live query.

## Durable index and tenant boundary

The `regional_index_revisions`, `regional_index_controls`, and
`regional_index_entries` tables hold the shared source-filtered dataset,
revision pointer, and checksum manifest. They contain no tenant notes,
qualification history, private reviewer data, or suppression state. Revisions
are limited to Lahore and the pinned Places provider/release policy.

The index tables use forced row-level security. The application can read only
with a transaction-local authenticated identity. The separate `NOLOGIN`
ingestor role has the minimum table grants and write policy needed for the
refresh and cleanup operations; the owner must provision a restricted operator
login for real operation, not grant this role to the normal app login.

PostgreSQL does not let the ordinary app role read `data_directory` directly
(the verified failure was SQLSTATE `42501`). The administrator provisioning
script now creates a `NOLOGIN` storage-attestor role with read-only settings
visibility and a fixed `SECURITY DEFINER` function that returns only whether
the server directory is on an approved internal-volume path. The app and
ingestor receive only `EXECUTE` on that boolean function, never
`pg_read_all_settings` or the path itself. The preflight also normalizes the
server address with PostgreSQL `host(inet_server_addr())`; casting the `inet`
value directly included `/32` and incorrectly failed a strict loopback check.

The synthetic verifier provisioned this design against its disposable local
database. The owner's application database has not been connected or provisioned
by this phase, so its actual PostgreSQL storage path and operator role remain
unverified.

Tenant-specific suppression is applied at search time by provider identity and
normalized business name. Search pages through deterministic provider-ID order
and continues after source-policy rejection, duplicates, or suppression until
the requested eligible count is reached or the index is genuinely exhausted.
The result reports requested count, candidates examined, policy rejections,
duplicate exclusions, suppressed exclusions, returned count, exhaustion, and
processing failure separately.

## Local search path

The scan worker calls `regional_discovery.search_many` for a ready Lahore index.
That function verifies the manifest and record checksums before returning
records, checks the pilot and retention status, enforces category and geographic
filters, evaluates source retention/analysis rights again, applies the current
tenant's suppression set, and honors cancellation. Result rows then enter the
existing tenant-owned scan/lead flow. Website investigation remains a separate
manual workflow; the index never infers a website when the provider supplied
none.

## Refresh, rollback, and lifecycle

The manually invoked CLI is `scripts/refresh_regional_index.py`. A refresh
requires owner authorization, verified FileVault, a loopback writer URL, the
restricted writer role, valid RLS/policy setup, a configured private working
directory, and a supported pinned release. It stages and checksums a new
revision before switching the active pointer in one transaction. The first
authorized ingestion starts the 30-day pilot clock. The previous revision is
retained for at most seven days and never beyond the pilot expiry. Interrupted
refreshes leave the active revision unchanged; shutdown deletes tagged pilot
copies and index rows while preserving suppression entries and unrelated tenant
data. Exact operator commands are in
[`REGIONAL_DATA_LIFECYCLE.md`](REGIONAL_DATA_LIFECYCLE.md).

## Current gate result

The local regression and synthetic lifecycle pass. The read-only preflight
reports `authorization_blocked`, `storage_status=verified`,
`query_started=false`, and zero real records persisted. Therefore no real index
is available to the product. The remaining owner actions are: authorize the
private record for ingestion after review, provision the actual local writer
database/attestor, and verify its complete backup/temp-volume lifecycle before
the first refresh.
