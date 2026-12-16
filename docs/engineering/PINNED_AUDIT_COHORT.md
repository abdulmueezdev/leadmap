# Pinned Manchester static audit cohort

The manifest contains the full Phase 2B validation selection in recorded order, including the three partial audits. Selection is fixed at twelve Manchester plumbing and roofing records from Overture Places release `2026-11-18.0`. Every row passed the applicable retention and analysis policy. The source projection retains public business name, candidate website, release, attribution and dataset provenance. It omits contact values and raw identifiers. The historical reconciliation links each pin to its prior audit.

- [Pinned source projection](cohorts/manchester-static-v1.json)
- [Required license notice](../licenses/CDLA-Permissive-2.0.txt)
- [Historical database reconciliation](evidence/phase2c/historical-readback.json)
- [Overture Places source and license guide](https://docs.overturemaps.org/guides/places/)

Run `./scripts/run_pinned_audits.sh` against an isolated runtime. The runner checks the frozen profile and pin digests, imports only the manifest, asserts zero discovery scans and submits each of the twelve audits with two configured worker slots. A second API read and tenant-bound table query follow service restart. Every eligible slot remains in the denominator. The target is ten complete static audits out of twelve.

## Frozen profile

`static-html-v1` requires safe URL resolution, availability checks, page selection, parsing, static markup assessment, identity analysis, HTML mobile and timing observations, metadata, conversion capabilities, technology detection, contact extraction and recommendation disposition. Each applicable required stage must finish. Explicitly inconclusive identity can finish the identity analysis, with recommendations withheld. Failed selected pages, failed analyzers and content-dependent markup gaps remain partial or failed.

Browser-dependent measurements are unavailable. The run is limited to bounded public HTML with the existing robots, DNS, redirect, TLS and response limits. The profile was hashed before the first live Phase 2C replay. The serial retry excludes the test-only fixture module from the freeze. Production analyzer hashes and cohort membership are unchanged.
