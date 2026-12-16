# LeadMap Phase 2B Recovery Report

**Status: PARTIAL PASS. Phase 3 remains blocked.** No push or deployment was performed.

## Repository and baseline

- Repair branch: `codex/phase2b-live-recovery`
- Verified starting checkpoint: `9151a768dfa3cad6c0dc91be64276f2621dd0000` (`feat: add evidence-based website intelligence`)
- The baseline was preserved. Changes were made in place on the dedicated repair branch; no reset, push or deployment occurred.
- Final local commit identity and worktree status are recorded in the CTO handoff after the review commit is created.

## What failed and what changed

The original pilot's eleven incomplete records were not one generic network failure. Five hosts had resolver failures; one public host's TLS handshake was rejected by the remote server; one site exposed only a client-rendered shell; and four old robots outcomes involved redirect handling, an unavailable 403, invalid robots content type, or a genuine explicit restriction. Two prior HTTP 301 robots cases now complete. The remaining original websites are still DNS-, TLS-, static-rendering- or access-limited. The twelve rows and evidence limitations are in the [failure matrix](LIVE_AUDIT_FAILURE_MATRIX.md).

Confirmed implementation defects repaired in this branch:

- Robots redirects are followed, capped and revalidated per destination. HTTP 403, invalid response content and explicit Disallow are represented separately and remain fail-closed.
- Project Python's missing default CA trust was corrected by using the system trust store through `truststore`; TLS verification and hostname validation remain enabled.
- Website findings with the same code and source page are persisted with deterministic occurrence suffixes. Persistence exceptions terminalize the audit with a sanitized error code and release the queue reservation.
- Fixed-width CSS detection now accepts only `width`/`min-width` declarations at CSS declaration boundaries, ignores external stylesheet URLs, and has regressions for responsive `max-width`, stylesheet URL text and URL parameters embedded in CSS.
- The live runner drains fixture reservations before switching to real traffic, awaits the first audit/scan overlap before filling the queue, limits later batches to three and waits for batch completion. This removed the former 429 cascade.
- Provider timeouts receive one bounded retry; failed retry evidence remains persisted. The live Overture timeout defaults to 90 seconds, within the configured maximum.

These repairs do not bypass TLS, robots, private-address, byte-size, redirect, or identity safeguards. Recommendation generation continues to require verified site identity and observed supporting findings.

## Live results

An earlier full live run passed and produced the persisted cohort below. Its real Overture pilot queried four pinned strata from release `2026-11-18.0`; each run persisted its returned memberships and survived process restart. Query durations were 39.476 s (Manchester plumbers), 58.428 s (Manchester roofers), 35.614 s (Lahore plumbers) and 61.136 s (Lahore roofers; no results). A repeated Manchester dentist scan returned the same 20 provider identities. Network transfer at the DuckDB adapter was not measured. A later live rerun at the 90-second configured timeout returned exit 1 because the Overture pilot exhausted its single bounded retry with `provider_timeout`. The separate [live recheck record](evidence/phase2b/live-overture-recheck.txt) preserves that failure; the earlier successful sanitized live artifacts remain clearly identified as prior-run evidence.

For website validation, 22 provider candidates received a safe access preflight; 14 were eligible and 8 ineligible. Twelve eligible Manchester sites were selected before analyzer outputs were known. The cohort contained seven plumbers and five roofers. Neither Lahore stratum had an eligible website. The result was **9 completed, 3 partial, 0 failed**; the proposed threshold of 10 complete from 12 was missed. All twelve terminal records were persisted. The three partial causes were one page exceeding the HTML byte cap and two client-rendered static shells. Four missing-website checks returned HTTP 409 and created no audit records.

The original twelve sites were retested separately through `inspect_website`, not persisted. Two completed, one was partial and nine remained incomplete or restricted. The original database IDs/logs were not available in sanitized evidence, so the direct rerun cannot be joined to those records. See [original cohort comparison](LIVE_AUDIT_RETEST.md).

## Accuracy and product evidence

A direct current-analyzer replay over 23 safely re-fetched pages from the nine previously completed audits produced 297 sanitized decisions: 257 determinate, 203 TP, 54 TN, zero FP and zero FN (100% accuracy, precision and recall on the scored static observations); 40 were ambiguous or unverifiable and were not scored. The replay was in memory and did not create new persisted audits. This is not evidence of real-user mobile/performance, business demand, booking completion, contact deliverability or independently verified provider identity. Business-opportunity precision remains unmeasured. Every one of the 21 previously persisted recommendations links to a finding code present in its audit.

The browser workflow passed with local synthetic fixtures. Screenshots are labelled synthetic. The live-cohort audit rows were persisted and checked through the API/database after restart but were not individually inspected in the browser UI during this run. External website browser analysis remains disabled; no arbitrary website JavaScript or subresources were executed.

## Verification commands

The final deterministic PostgreSQL/Redis, API/worker, frontend and browser-fixture run was:

```sh
LEADMAP_EVIDENCE_PHASE=phase2b LEADMAP_PGPORT=59662 LEADMAP_REDISPORT=59709 \
LEADMAP_APIPORT=58530 LEADMAP_FRONTEND_PORT=59603 LEADMAP_AUTHPORT=59604 \
./scripts/verify_local.sh
```

Exit code: **0**. It reported 65 backend tests, 18 frontend tests across seven files, lint/build and Python compile passing; 13/13 deterministic integration/browser scenarios passed; fresh, upgrade and duplicate-guard migrations passed; current-tree secret scan passed. The reachable-history scan exited **1** with 30 redacted unresolved candidates, an owner-controlled incident gate. The separate full live runner had an earlier successful run (14/14 scenarios) and a later `provider_timeout` failure as described above. Thus R19 is partial for live external-provider stability even though the final deterministic suite passed. Results are in [runner-result.txt](evidence/phase2b/runner-result.txt), [test-summary.txt](evidence/phase2b/test-summary.txt), [integration-results.json](evidence/phase2b/integration-results.json), [secret-audit-summary.txt](evidence/phase2b/secret-audit-summary.txt) and [live-overture-recheck.txt](evidence/phase2b/live-overture-recheck.txt).

The analyzer review was generated with:

```sh
DATABASE_URL=postgresql://localhost/leadmap \
PYTHONPATH=backend backend/.venv311/bin/python scripts/evaluate_live_analyzer_accuracy.py
```

Exit code: **0**; 23 pages fetched, 257 determinate decisions, 40 ambiguous. Page bodies were parsed in memory and discarded. The configured database URL is a non-routable placeholder; this evaluator makes no database connection.

## Independent acceptance gates

| Gate | Verdict | Evidence / reason |
| --- | --- | --- |
| R01 — Previous baseline preserved | PASS | Started at the reported commit on a dedicated branch; no reset, push or deployment. |
| R02 — Twelve original failures individually classified | PARTIAL | All twelve have site-specific sanitized outcomes and direct retests; original IDs/business names/logs are unavailable, so no persisted-row reconciliation is possible. |
| R03 — Environment and application causes distinguished | PARTIAL | Host and project Python, resolver, TLS, approved API/worker and sandbox evidence are compared. Separate API-only and worker-only network probes were not run. |
| R04 — DNS implementation verified | PASS | Public and mixed-family live results plus deterministic public/private, empty and rebinding tests. |
| R05 — SSRF/rebinding protections preserved | PASS | Validation-to-pinned-connection and redirect tests passed; no security bypass added. |
| R06 — TLS validation verified | PASS | Project trust fixed with strict system trust; remote handshake failure remains a failure; hostname/certificate tests pass. |
| R07 — Robots handling verified | PASS | RFC-oriented precedence, redirect, explicit restriction and conservative failure cases pass; restrictions are not bypassed. |
| R08 — HTTP reliability verified | PASS | Bounded timeouts/retries, byte caps, cleanup and status classification covered by tests and live results. |
| R09 — Website identity handling verified | PARTIAL | Uncertain candidates withhold recommendations and identity unit cases pass; original provider records were sanitized and alias/franchise cases lack full live adjudication. |
| R10 — Audit state machine verified | PASS | Partial outcomes persist, findings survive, cancellation and worker recovery scenarios pass; unexpected result-write failures terminalize and release reservations. |
| R11 — Original live cohort retested | PARTIAL | Twelve direct retests completed; no persisted retest rows and no linkage to the original IDs. DNS/TLS/robots/static failures remain. |
| R12 — Accessible validation cohort completed | PARTIAL | Twelve selected eligible, nine completed and three partial; below the 10/12 target, with no eligible Lahore websites. |
| R13 — Analyzer accuracy evaluated | PARTIAL | 257 static decisions exceed 60 and score 100%; 40 remain ambiguous. Identity, mobile usability, real performance and material-opportunity precision remain unverified. |
| R14 — Recommendations linked to evidence | PASS | All 21 persisted recommendations have nonempty evidence codes that resolve to findings in the same audit. |
| R15 — Missing/unknown data handled correctly | PASS | Four 409 responses produced no audits; unknown website and uncertain identity states are not converted to confirmed absence or negative opportunity. |
| R16 — Frontend audit experience verified | PARTIAL | Synthetic browser flow passed and has 13 screenshots; persisted real cohort was not individually inspected through the UI. |
| R17 — Resource and concurrency limits verified | PARTIAL | Concurrent work overlapped for 7.9 seconds; worker RSS peaked at 783,888 KiB, CPU at 251.1%, browser count and temporary-file bytes were zero. Raw network and aggregate host memory were not measured. |
| R18 — Tenant/security regression tests passed | PASS | Two-user API and forced-RLS scenarios, worker recovery and browser account isolation passed. |
| R19 — Full verification suite passed | PARTIAL | Final deterministic isolated PostgreSQL/Redis runner exited 0 with 65 backend tests and 13 integration scenarios. A separate final live Overture recheck exited 1 on bounded `provider_timeout`; a prior full live run did pass. |
| R20 — Documentation/reproducibility verified | PASS | Required reports and sanitized evidence are present; exact runner and accuracy commands/results are recorded. |
| R21 — Owner-controlled production security gates | BLOCKED | Thirty redacted historical candidates remain unresolved; private owner verification/rotation is outstanding. No production change was made. |

## Open blockers

- The 10/12 complete target and geographically diverse validation cohort remain unmet.
- Original audit rows cannot be matched without the private Phase 2 database/audit identifiers.
- Live cohort identity facts and material-opportunity precision need a privacy-authorized review against source business records.
- The real cohort still has one response-size and two static-shell partials. Safe external browser isolation is not available.
- The historical credential incident remains open. Production credential rotation, history rewriting, Google Places, push and deployment remain owner-controlled and were not attempted.
