# Historical secret scanner reconciliation

The old Phase 2C inventory recorded 30 unique candidate rows. The Phase 3B scanner reported 1,197 redacted path/line/category matches. Reconciliation ran against unique reachable Git blob objects, deduplicated by object SHA.

| Category | Old inventory rows | Current distinct path/line matches | Raw regex occurrences | Distinct candidate values* | Old location overlap |
| --- | ---: | ---: | ---: | ---: | ---: |
| Compact JWT | 1 | 4 | 4 | 3 | 1 |
| Credential assignment | 7 | 7 | 8 | 4 | 7 |
| Database URL credential | 1 | 1 | 2 | 2 | 1 |
| Google API key | 2 | 2 | 4 | 1 | 2 |
| Personal email candidate | 19 | 1,183 | 1,296 | 319 | 19 |
| **Total** | **30** | **1,197** | **1,314** | **329 category-value pairs** | **30** |

\* Candidate values were grouped in memory using an ephemeral random HMAC key; neither raw values nor fingerprints were written. Counts are per category, so the same value detected under multiple categories is counted once in each category. Raw occurrences include repeats on one line. Distinct path/line matches count a category occurrence location once. All 30 old inventory locations were present in current reachable history; the old inventory's 30 rows do not describe the 319 distinct email-like candidates now found, nor is the new 329 figure a count of confirmed credentials.

The difference is chiefly expanded history scope and repeated email-like patterns, with smaller per-line repeated regex matches and multi-category findings. The scanner does not classify validity, account ownership, exposure, or whether an email is synthetic. The separate test-account password incident is still unresolved. No credential values are disclosed here.

Reproduce with `python3 scripts/reconcile_historical_secrets.py`. Machine-readable sanitized result: `evidence/phase3c/historical-secret-reconciliation.json`. Owner-controlled secret rotation/reset, session handling, audit-log inspection, and live Supabase verification remain mandatory. Current-tree/outgoing-delta scans do not close the incident.
