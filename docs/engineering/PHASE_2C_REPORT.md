# LeadMap Phase 2C engineering review

Baseline `4703d2ee8414785985625130b6ebc5139932de36` on `codex/phase2b-live-recovery`. The review branch is `codex/phase2c-intelligence-stabilization`.

## Confirmed defects and repairs

- The prior verifier could pass without live discovery, live website audits or any separate commercial review. The website pilot was nested under discovery and could replace candidates after preflight. Phase 2C runs the four checks separately and asserts the deterministic scenario inventory.
- Historical public evidence omitted audit and lead identifiers. The stopped disposable databases and original API receipts allowed reconciliation of all 24 audits and both failed provider scan attempts. The evidence now includes stable pseudonyms, source release, audit and task links, relevant findings and a reproducible snapshot digest. One original failure stage is still unknown.
- DuckDB interpreted the configured transport timeout in seconds. The application set it to 15,000 and waited on a blocking query thread during cancellation. The retained failed Manchester plumbing attempts elapsed 92.483 and 102.057 seconds against a 90-second adapter deadline. The original network stage was unrecorded. The adapter now uses a verified TLS transport with 15 seconds per configured HTTP operation and a reaped query subprocess. One eligible timeout retry stays inside the existing scan.
- A PDF link was scheduled as an HTML service page. Three earlier partial sites also had substantive HTML below an application mount. The supported profile now excludes known document types from page selection and distinguishes populated markup from a sparse client-rendered shell.
- Provider identity and independently corroborated identity have distinct states. The recommender requires adequate identity and a completed static profile. It links advice to concrete findings and keeps human assessments separate from the automated evidence.

## Historical baseline test inventory

The pre-change replay passed 65 backend and 18 frontend tests plus 13 isolated application scenarios. It used real local PostgreSQL and Redis, fixture auth, fixture discovery and fixture HTTP. It exercised migration and duplicate guards, cross-tenant API and database behavior, browser flows, and worker restart. Neither live opt-in was set in this replay. Direct website replay was a separate command and commercial precision had no prior measure. The earlier 257 determinate static observations describe parser agreement, with 40 unknown or unverifiable. They are not an independent review of service suitability.

## Evidence

- [Deterministic regression inventory](evidence/phase2c/regression/test-inventory.json)
- [Bounded provider receipt](evidence/phase2c/provider/result.json)
- [Pinned cohort receipt](evidence/phase2c/pinned/result.json)
- [Commercial policy](COMMERCIAL_RECOMMENDATION_POLICY.md)
- [Recommendation accuracy](RECOMMENDATION_ACCURACY_REPORT.md)
- [Analyzer accuracy](ANALYZER_ACCURACY_REPORT.md)
- [Failure matrix](LIVE_AUDIT_FAILURE_MATRIX.md)
- [Resource benchmarks](RESOURCE_BENCHMARKS.md)
- [Owner security actions](SECURITY_INCIDENT.md)

## Reproduction

Use the listed commands from the checkout root. Each live receipt includes the command with its exact isolated ports, deployed test runtime versions and exit code. Runner status is recorded separately so a failed command cannot inherit an earlier pass. Phase 2B evidence remains available in its original directory. The [run index](evidence/phase2c/verification-runs.json) records the baseline and intermediate exit codes. The [mandatory check map](evidence/phase2c/mandatory-checks.json) points to coverage for all 20 specified scenarios.

| Check | Result / evidence |
| --- | --- |
| A | Exit 0. 73 backend tests, 18 frontend tests, 14 application scenarios, 19 synthetic-fixture screenshots, and zero browser console or page errors. Fresh and in-place migration, duplicate guard, lint, compile and build passed. |
| B | Exit 0 on the instrumented replay. One scan, one successful 32.087-second child attempt, five licensed records and five memberships read back after restart, with cleanup verified. |
| C | Exit 0 for the serial replay. All 12 completed, exceeding the target of 10. The cohort reached 9 corroborated and 3 uncertain identities. All 427 findings, 36 page rows and 10 recommendations were reconciled after restart. The initial overlapping run exited 1 with slot 3 queued after broker receipt, with no database start timestamp. |
| D | Commercial evaluation exit 0 for evidence coverage. One supported fixture positive and no determinate live supported positives. The static parser comparison exited 0. It agreed on 344 of 344 determinate observations, with 53 additional ambiguous or unverifiable observations. |

## R01–R21

| Gate | Verdict | Evidence or remaining condition |
| --- | --- | --- |
| R01 Baseline | PASS | Verified checkpoint, isolated baseline replay and dedicated local branch. |
| R02 Original failure classification | PASS | Original twelve matched to stored rows and receipts. One early stage remains unrecorded. |
| R03 Environmental distinction | PARTIAL | Live and deterministic evidence distinguish scope defects and explicit restrictions. Dedicated API and worker network probes and the historical remote timeout cause remain unresolved. |
| R04 DNS | PASS | Normal public resolution and conservative rejection cases remain covered. |
| R05 Connection safety | PASS | Public-only connection validation, redirect validation and pinned connections remain covered. |
| R06 TLS | PASS | Strict TLS transport and certificate verification retained. |
| R07 Robots | PASS | Restricted and conservative outcomes remain covered. |
| R08 HTTP reliability | PASS | Bounded transport, response-size checks and explicit outcomes covered. |
| R09 Website identity | PASS | Evaluated eight deterministic patterns and all 12 pinned identities. Three live cases remain uncertain and receive no automated advice. |
| R10 Audit state | PARTIAL | Deterministic state and queue recovery pass. The first overlapping real run left one audit pending. Serial readback passed for all 12. |
| R11 Original cohort retest | PARTIAL | Historical records were recovered and initial direct retests remain available. The original cohort did not undergo a new Phase 2C API replay. |
| R12 Validation cohort | PASS | 12 complete supported audits out of 12 pinned websites. |
| R13 Analyzer accuracy | PARTIAL | Static parser comparison and separate developer service review available. Live material precision remains undefined. |
| R14 Recommendation references | PASS | All 10 live and all 3 emitted fixture decisions have finding links. |
| R15 Unknown signals | PASS | Missing websites and uncertain identities withhold confirmed weaknesses and service recommendations. |
| R16 Browser workflow | PASS | Local browser covers all requested visible states and assessment persistence using synthetic data. Live cohort data was verified through the API and restricted database. |
| R17 Resource verification | PARTIAL | Worker tree, CPU, application bytes, queue, task and scratch metrics captured. Total transfer and live overlapping throughput remain unverified. |
| R18 Tenant and policy | PASS | Restricted-role readback, two-tenant scenarios, forced RLS and provider policy checks. |
| R19 Regression coverage | PASS | Required deterministic inventory is asserted. Live outcomes and manual review have separate commands and receipts. |
| R20 Review documentation | PASS | Source manifest, commands, evidence, gated results and review files. |
| R21 Production security | BLOCKED | Privileged credential and password remediation ownership remains unresolved. |

## C01–C14

| Gate | Verdict | Evidence or remaining condition |
| --- | --- | --- |
| C01 Reusable cohort | PASS | 12 fixed licensed records exercised with provider queries disabled. |
| C02 Database reconciliation | PASS | Historical and current audits have pseudonymous references and persisted checksums. |
| C03 Provider recovery | PASS | Live smoke succeeds twice. Deterministic tests verify bounded timeout, reaping and exhausted retry. Current measurements do not explain the original storage or network stall. |
| C04 Completeness profile | PASS | Required static stages documented, hashed and attested. All 12 completed on the serial replay. |
| C05 Identity evaluation | PASS | All pinned cases and eight synthetic association patterns evaluated. |
| C06 Service policy | PASS | Nine service rules or explicit suppression, with scoped findings and unknowns. |
| C07 Commercial precision | PARTIAL | 180 decisions, 168 determinate. No live evidence-supported positive. One positive fixture is insufficient to establish commercial precision. |
| C08 Recommendation persistence | PASS | Linked findings and classification read back. Confirm/dismiss leaves automated evidence intact. |
| C09 Frontend workflow | PASS | Sanitized fixture screenshots and browser workflow receipts. |
| C10 Resource and concurrency | PARTIAL | Smoke and serial audit measures and cleanup verified. Bounded worker concurrency in fixtures, with an unresolved overlap failure in the public pilot. |
| C11 Deterministic regression | PASS | Inventory requires all historical application scenarios and the new assessment scenario. |
| C12 Unsupported analysis | PASS | Rendered layout, usability, field performance, contact deliverability and external browser results are unavailable in this profile. |
| C13 Governance | PASS | Overture rights, Google storage gate and tenant controls retained. Owner-controlled credential remediation is blocked in R21. |
| C14 Reproducible handoff | PASS | Review patch, evidence archive and per-run receipts with verification inventory. |

## Readiness

**Partial pass.** The isolated engine can support Phase 3 design and verification using this evidence contract. A scoring implementation still needs determinate live commercial opportunities and closure of the overlapping-audit queue defect. Production remains blocked on the credential incident. Phase 2C leaves scoring and external browser measurements outside the implementation.
