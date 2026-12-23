# Overture Places Provider

## Release and schema

At verification on 2026-12-16, Overture's release calendar identified `2026-11-18.0` as the current stable data release with schema `v2.0.0`. The proposed 2026-12-16 release still had no confirmed schema at that point. LeadMap pins `OVERTURE_RELEASE=2026-11-18.0`; upgrading requires schema and source-policy review.

The adapter reads only `theme=places/type=place` files selected through the pinned release's STAC index. It uses the v2 `taxonomy.primary`, `taxonomy.hierarchy`, `names.primary`, `addresses[1]`, `sources`, `confidence` and `operating_status` fields. Overture documents taxonomy as hierarchical and replaced the earlier `categories` field in v2. It also defines confidence as existence confidence, not sales opportunity confidence.

## Access method and bounds

The worker uses DuckDB 2.0.1 to query public S3 GeoParquet. It first reads the release-specific STAC index, selects only Place files whose indexed bounds intersect the search bbox, validates every URI against the pinned AWS bucket/release/theme path, and fails closed if the index or selection is invalid. The selection is capped at four files and 2.5 GB of declared compressed data; there is no wildcard fallback. No global download is performed. The current search catalog is deliberately limited to:

| Location ID | Country/locality filter | Approximate box `[west, south, east, north]` |
| --- | --- | --- |
| `manchester_gb` | `GB`, locality `manchester` | `[-2.46, 53.34, -2.05, 53.60]` |
| `lahore_pk` | `PK`, locality `lahore` | `[74.05, 31.27, 74.58, 31.72]` |

The bbox is not an official municipal boundary. Locality matching reduces spillover but does not prove that every returned point lies inside the named city's legal boundary. Unsupported or ambiguous locations are rejected; there is no Nominatim lookup or silent fallback.

The query applies `bbox.xmin`/`bbox.ymin`, exact country and locality predicates, category primary/hierarchy, non-null name/category and permanent-closure exclusion. SQL limits candidates before a small in-memory ordering; the selected subset can vary between runs and is not an evaluation sampling frame. Results are deduplicated by provider ID. Coordinates are the bbox center because the projected row does not request full geometry; they are approximate, not parcel-precise. Source/license evaluation happens in the isolated query process before any normalized row is returned. Unknown, unapproved or mismatched provenance is dropped and counted; it never reaches persistence. The provider currently projects core discovery fields only; website, phone and social fields remain `unknown` until a separately authorized enrichment query is available.

Runtime controls: DuckDB allocator limit 512 MB, temporary directory cap 128 MB, two query threads, HTTP timeout 15 seconds, one HTTP retry, adapter query timeout 45 seconds by default, server result cap 60, cancellation by terminating and reaping the dedicated query process, and per-query temporary-directory cleanup. The 512 MB allocator setting does **not** bound total Python/native process RSS.

## Category mapping

The UI category IDs map to actual v2 taxonomy values. The adapter matches the primary taxonomy or the documented hierarchy; it does not match arbitrary name keywords.

| UI category | Accepted taxonomy anchors |
| --- | --- |
| Dentists | `dentist`, `dental_clinic` |
| Restaurants | `restaurant` |
| Cafes | `cafe`, `coffee_shop` |
| Plumbers | `plumbing`, `plumber` |
| Roofers | `roofing`, `roofer`, `roofing_contractor` |
| Electricians | `electrician` |
| Auto repair shops | `automotive_repair` |
| Gyms | `gym` |
| Beauty salons | `beauty_salon` |
| Real estate agencies | `real_estate_agent` |

Unknown categories are rejected. Permanently closed records are excluded; missing operating status stays `unknown`.

## Rights and provenance

The source schema says `sources[].license` is an SPDX identifier when available, and that consumers should contact the data provider if it is omitted. LeadMap preserves the full source rows, release, collection time, field availability, license set and attribution. Known CDLA-Permissive-2.0 and CC0-1.0 sources are allowed. If a source-level license is present, it must match LeadMap's reviewed source mapping. Unknown sources, unknown license combinations and any Foursquare record are excluded. Foursquare is Apache-2.0 and its NOTICE is not included in this release, so it remains denied.

Exports are ZIP files containing `businesses.csv`, `NOTICES.txt` and the full CDLA text whenever applicable. Each row retains provider, external ID, source version, license and attribution. The source-policy implementation and provider-specific limits are described in [the policy matrix](DATA_POLICY_MATRIX.md).

## Normalized data and missing fields

Provider identities use `(tenant, provider, external provider ID)`; no cross-provider name merge occurs. Primary and secondary taxonomy are stored separately. Provider confidence is retained as existence confidence. The adapter does not invent ratings or review counts. Missing rating/review/phone/website values remain unknown, and a website timeout is stored as an inspection failure rather than proof that the site is absent.

Website enrichment runs after persistence through the existing bounded HTTP(S) inspector. It does not guess email addresses; the current code only retains public business email links explicitly exposed by the site. No automatic contact or outreach is performed.

## Historical pilot performance

On the pinned release, the three target queries returned 20 relevant records each. Adapter query durations were 40.628 seconds (Manchester dentists), 32.049 seconds (Manchester restaurants) and 32.472 seconds (Lahore dentists). Network bytes were not observable through the current DuckDB adapter. Sampled Celery worker RSS after each run was 965,376 KiB, 984,064 KiB and 1,013,920 KiB, respectively—substantially above the DuckDB allocator limit. The temporary query directory was removed after each query.

Those values are from a historical pilot, not a current service-level promise. Query timing did not separate a controlled cold cache from warm-cache behavior. A production deployment needs a memory/container budget informed by full process RSS. The Phase 3F recheck below found that the current remote query path still exceeds the default 45-second deadline for a one-result request on this network and exceeds 90 seconds for a 20-result request; see [the measured root-cause report](OVERTURE_PROVIDER_ROOT_CAUSE.md).

## Alternatives considered

- **Official Overture tooling:** the Python client also uses the STAC index for bbox selection. Its full bbox smoke exceeded the 75-second diagnostic bound on this host. A regional derivative is now a candidate recovery path, subject to source-level filtering and owner authorization.
- **Full global download:** rejected because it is unnecessary and materially increases transfer, storage and license-management scope.
- **Regional extract/index:** not introduced. One Manchester-intersecting Place object is 771,529,616 compressed bytes, while the full pinned Place theme has 16 objects totaling 12,045,633,732 bytes. A cache must be a filtered derivative that excludes denied source records such as Foursquare; storing the raw mixed-source object would violate current source policy. Authorization, hosting location, storage/egress estimates, refresh cadence and deletion controls remain owner decisions.
- **Paid provider:** not selected; Google remains prohibited for this persistence/export workflow, and no other commercial source has an approved contract.

## Phase 3F status

STAC file selection and row-group pruning materially reduce the scanned scope, but live discovery is not yet reliable at the normal result cap. A one-result query completed on three repeated 90-second bounded runs; each returned one permitted normalized record in 51.758–53.290 seconds. That exceeds the adapter's default 45-second deadline. The normal 20-result request timed out at 90 seconds. This is an engineering blocker, not production clearance.

The reduced projection omits website, phone and social values; those fields remain unknown rather than being guessed. Do not persist any newly observed real record until both the applicable source rights and the study authorization are recorded in the private enrollment workflow. No such study authorization was available for this phase, so all live queries were transient and no new records, labels or opportunities were persisted.

The query process must have the matching local `httpfs` extension. Provision it once in the deployment environment with `backend/.venv311/bin/python -c "import duckdb; duckdb.connect().execute('INSTALL httpfs')"`. The live worker loads the installed extension, verifies remote certificates, sets the transport timeout in seconds, and records separate query deadline and remote I/O classifications. One eligible retry remains in the original scan and is subject to the overall deadline.

The Phase 3F report [evaluates a filtered regional derivative](OVERTURE_PROVIDER_ROOT_CAUSE.md#regional-extract-evaluation) before any extraction is introduced. The Phase 2C website replay remains independent of provider availability.
