# Phase 4F — Frontend Performance

## Build size

| Build measure | Phase 4E baseline | Phase 4F | Change |
| --- | ---: | ---: | ---: |
| Entry JavaScript, minified | 716.18 kB | 240.63 kB | −66.4% |
| Entry JavaScript, gzip | 201.23 kB | 77.22 kB | −61.6% |

The Phase 4F build completed without a chunk exceeding the 500 kB advisory. Page routes now load lazily. In the browser trace, the authenticated dashboard requested nine JavaScript assets and one stylesheet, totaling 166,578 encoded bytes and 169,578 transferred bytes. Navigating to Discover loaded five additional JavaScript chunks.

These values describe this local build and browser session, not a production CDN or user population.

## Existing local Lahore discovery

The UI runner used the active local index of 1,995 source-eligible businesses and requested 20 results for each run.

| Process state | End-to-end observations (ms) | Median | Range | 10-second target |
| --- | --- | ---: | ---: | ---: |
| Fresh process, 5 trials | 1,939; 1,873; 1,899; 1,957; 1,902 | 1,902 | 1,873–1,957 | 5/5 passed |
| Warm process, 5 trials | 1,952; 1,871; 1,793; 1,802; 1,808 | 1,808 | 1,793–1,952 | 5/5 passed |

Timing starts at the Discover submission and ends when all 20 lead links are visible. Website auditing was skipped and is not included. All 10 runs returned attributed, source-provenanced records. The source release was `2026-11-18.0`; the runner reused the existing index and did not contact Overture for re-ingestion.

### Stage measurements

| Stage | Fresh trials (ms) | Warm trials (ms) |
| --- | --- | --- |
| API submission | 180, 104, 132, 173, 105 | 114, 78, 78, 85, 78 |
| Queue delay | 161, 126, 145, 324, 124 | 129, 54, 52, 62, 52 |
| Worker execution | 691, 534, 577, 632, 687 | 582, 555, 500, 603, 500 |
| Browser render after navigation | 185, 184, 182, 205, 212 | 231, 194, 139, 134, 152 |
| Authenticated readback after completion | 83, 80, 78, 81, 92 | 168, 135, 74, 74, 91 |

These stage timings are diagnostic components. End-to-end acceptance is based on the 20 visible lead links, not a sum of service-only estimates. Authenticated readback is measured after completion; the database write duration is not separately instrumented.

## UI changes relevant to load and use

- Lazy page imports reduce startup JavaScript while still allowing the dashboard and Discover route to render.
- The dashboard requests tenant-scoped prospect counts and shows loading, error, and empty states instead of static commercial placeholders.
- Mobile navigation, form labels, keyboard focus, Escape behavior, and lead-list/detail return context were exercised in the browser regression.
- The login page no longer displays unsupported market-size or online-status claims.

## Limits

- All timing is from a single local Mac and an existing local index; it does not establish network performance or production capacity.
- The first diagnostic-run timeout was a harness readiness issue before any scan submission. Its sanitized evidence is retained separately and was not counted as a failed provider query.
- The repeated 10-run sample is bounded pilot evidence, not a commercial benchmark or an availability guarantee.

See [live discovery aggregates](evidence/phase4f/live-discovery.json), [browser asset measurements](evidence/phase4f/regression/browser-initial-route.json), and the [test summary](evidence/phase4f/regression/test-summary.txt).
