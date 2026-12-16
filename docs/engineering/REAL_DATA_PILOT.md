# Real Overture Data Pilot

**Run date:** 2026-12-16<br>
**Provider:** Overture Maps Places, Places theme<br>
**Release:** `2026-11-18.0`, schema `v2.0.0`<br>
**Access:** DuckDB 2.0.1 over public remote GeoParquet<br>
**Maximum:** 20 rows per query

The release was pinned, and three scans ran through the authenticated API, Celery worker and isolated local PostgreSQL. The pilot re-ran Manchester dentists to measure deduplication and restarted both API and worker before verifying memberships again. Sanitized aggregate output is in [`evidence/phase1c/real-overture-pilot.json`](evidence/phase1c/real-overture-pilot.json).

## Results

| Scan | Country/locality and bounds `[W,S,E,N]` | Mapping | Requested / returned / relevant | Duplicates | Websites | Phones | Query seconds | Persisted memberships |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| A — dentists, Manchester | GB / `manchester`; `[-2.46,53.34,-2.05,53.60]` | `dentist`, `dental_clinic` | 20 / 20 / 20 | 0 | 14/20 (70%) | 19/20 (95%) | 40.628 | 20 |
| B — restaurants, Manchester | GB / `manchester`; `[-2.46,53.34,-2.05,53.60]` | `restaurant` and descendants in hierarchy | 20 / 20 / 20 | 0 | 11/20 (55%) | 19/20 (95%) | 32.049 | 20 |
| C — dentists, Lahore | PK / `lahore`; `[74.05,31.27,74.58,31.72]` | `dentist`, `dental_clinic` | 20 / 20 / 20 | 0 | 9/20 (45%) | 20/20 (100%) | 32.472 | 20 |

All rows matched the requested category family, locality and country, and all returned coordinates fell inside the configured bounds. Ratings and review counts were not provided; they remained unknown and did not create low-rating or low-review signals. Rows without a website remained unknown rather than being labeled as having no website.

Observed source datasets in these scans were BrightQuery, Microsoft, Overture, Uberall and Meta for Scan A; BrightQuery, Overture and Meta for Scan B; and Overture and Meta for Scan C. The query allowlist excludes a record if any source is unknown or prohibited, including Foursquare.

## Persistence, deduplication and restart

The three scans created 60 unique provider-qualified records and 60 memberships. A repeated Manchester dentist scan returned 20 rows; total Overture records and distinct provider IDs both remained at 60, while the repeated scan retained its own 20 memberships. After API and worker restart, the original four scan memberships were `[20,20,20,20]`, and all 60 records remained available.

In the isolated PostgreSQL pilot database, `pg_total_relation_size('places')` changed from 81,920 to 344,064 bytes: a net 262,144 bytes across the 60 unique Overture rows, including table/index page allocation. This is a small-sample local relation-size change, not a production per-row forecast.

## Runtime and cost observations

The worker RSS samples after the three runs were 965,376 KiB (about 942.8 MiB), 984,064 KiB (961 MiB) and 1,013,920 KiB (about 990.2 MiB). These are process samples, not a continuous peak monitor. They show that DuckDB's configured 512 MB allocator limit does not cap total process memory. A deployment must budget native/Python overhead and measure actual peak RSS under its own container limits.

The DuckDB adapter did not report network bytes, so transfer and cloud egress cost are unknown. There is no paid provider, new service or global data cache in this phase. The current direct approach is simple but its 32.0–40.6 second query duration and roughly 0.9–1.0 GiB sampled worker RSS may not suit interactive production traffic. Measure query bytes, peak RSS and concurrency before choosing a bounded regional extract/index. Any cache requires the same release, provenance, license and deletion controls.

The pilot recorded source datasets and local database growth. It did not measure a production storage bill or verify hosting costs, and no hosted environment was modified.

## Independent business spot checks

Two Manchester dental results were checked against their businesses' own websites for name/category/locality only: Moston Dental Practice's site describes an NHS dentist clinic in Moston, and R&G Dental describes its Didsbury practice as serving Manchester. These checks did not validate every provider field, address, phone or current operating status. No Google-derived ratings or reviews were used.

- [Moston Dental Practice official site](https://mostondental.co.uk/)
- [R&G Dental official site](https://www.rgdental.co.uk/)

## Attribution and limits

The export carries source data version, source identity, license and attribution per row. The complete CDLA-Permissive-2.0 agreement text and `NOTICES.txt` are present in Overture ZIP exports when applicable. Foursquare-source records are excluded because the NOTICE is not bundled.

The bbox is an approximation, not a municipal boundary. Overture is a multi-source dataset, and completeness varies. This pilot is not a guarantee that every local business or category is covered. It is one measured sample of release `2026-11-18.0`.
