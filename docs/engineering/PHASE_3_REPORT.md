# Phase 3 · Lead qualification engineering review

**Review verdict · Partial pass**

The preserved checkpoint is `fbcb36fdf645124a88a3f58f906d53fa4be17269` on `codex/phase2c-intelligence-stabilization`. The local review branch is `codex/phase3-lead-qualification`. Baseline rerun evidence shows exit 0 with 73 backend tests, 18 frontend tests and 14 application scenarios. The previous evidence directory was restored byte for byte after the baseline replay.

Phase 3 implemented service-specific qualification, bounded profile weights, owner-scoped profiles, append-only qualification snapshots and owner assessments, a priority queue and serial bulk qualification. Missing evidence stays explicit. Qualification and priority do not represent buying intent.

## Audit execution

The earlier pending-after-receipt symptom reproduced with overlapping live job intake. The reproduced worker stack was inside its asynchronous event loop before the committed start. A PostgreSQL sample showed no lock wait. The awaited operation and underlying cause remain unconfirmed. This phase limits production-style admission to one active or queued audit per database runtime, applies a database lane and execution token, records lifecycle timestamps and sets both pre-start and worker deadlines. Simultaneous competing audit submissions receive backpressure. Discovery can run while the audit lane is occupied. The serial commercial replay finished all admitted audits. The controlled overlap test also found discovery could overwrite a manually corrected candidate. The discovery upsert now preserves manual associations and unchanged provider evidence. Audit writeback preserves history without attaching an old candidate’s findings to a changed site. See [audit concurrency and limits](AUDIT_CONCURRENCY_REPORT.md).

## Qualification

The model stores opportunity, ordinal evidence confidence, published contactability and customer profile fit separately. Eligibility runs before the overall and service-level priority. Confirmed scoped material evidence, provenance, identity, freshness, current profile specification and suppression all matter. Result history retains its source audit reference, rule version and owner feedback.

The [scoring model](SCORING_MODEL_REFERENCE.md) documents legacy assumptions, thresholds, bounded weights, alternative approaches and worked calculations. The [architecture](QUALIFICATION_ARCHITECTURE.md) covers migrations, stale results and durable work. [Ideal customer profiles](IDEAL_CUSTOMER_PROFILES.md) explains targeting and exclusions.

## Verification and evidence

The populated Phase 2C migration preserved 12 audits, 36 pages, 427 findings, 50 public-channel records and 10 recommendations. This pilot contained no legacy score rows. The separate legacy upgrade fixture preserved its scoring row. The new qualification relations passed forced-RLS catalog and schema-drift checks. See the [upgrade receipt](evidence/phase3/populated-upgrade.json) and [31-scenario verification map](evidence/phase3/mandatory-checks.json).

| Check | Evidence |
| --- | --- |
| Baseline | [Phase 2C exact replay](evidence/phase3/baseline/exact-command.txt), exit 0. |
| Deterministic Phase 3 | [Exact command](evidence/phase3/regression/exact-command.txt), [runner result](evidence/phase3/regression/runner-result.txt), [test inventory](evidence/phase3/regression/test-inventory.json), [synthetic screenshots](evidence/phase3/regression/browser-screenshots). |
| Provider | [Initial Overture smoke](evidence/phase3/provider/initial-smoke.json) exit 0, one 47.236-second query and five persisted records. [Bounded repeat](evidence/phase3/provider/result.json) exit 1, two query-deadline attempts in one scan, both reaped, with failed terminal state and zero memberships verified after restart. |
| Public commercial study | [Exact command and receipt](evidence/phase3/commercial_serial/result.json) exit 0. 34 results and 23 audits reconciled, with zero discovery scans and no external browser inspection. |
| Commercial comparison | [Service-level report](COMMERCIAL_VALIDATION_REPORT.md), [machine-readable results](evidence/phase3/commercial-accuracy.json) and [owner worksheet](evidence/phase3/commercial-owner-review.csv). |
| Static observation comparison | [Separate parser comparison](evidence/phase3/static-accuracy.json) exit 0. 351 determinate observations agreed, with 54 ambiguous or unverifiable. |

The serial commercial run took 188.672 seconds in its sampled task window. Worker RSS reached 130,368 KiB and API RSS reached 127,456 KiB. Sampled worker CPU peaked at 54.9%. One active audit, one reservation and one unacknowledged job were observed at peak. The client recorded 126 attempts and 7,723,299 application response-body bytes. All tracked queue, reservation, active-job and child counters drained. These are sampled measurements and the data excludes DNS/TLS overhead and full network bandwidth. The successful provider run peaked at 589,744 KiB for the worker tree and logged 111 Overture HTTP exchanges. The repeated provider run stopped after 180.628 seconds and peaked at 217,056 KiB. Its child was still in the remote query stage at each deadline, without a completed HTTP profile. Remote cause remains unverified.

## Acceptance gates

| Gate | Verdict | Basis |
| --- | --- | --- |
| Q01 Baseline | PASS | Preserved exact checkpoint and baseline replay. |
| Q02 Overlap diagnosis | PARTIAL | Reproduced pause before committed claim. Specific awaited I/O unresolved. |
| Q03 Execution and stale recovery | PASS | Serial admission, claimed execution, lifecycle states, retryable terminal timeout and stale queue checks. |
| Q04 Legacy scoring | PASS | Seven defaults and scoring normalization audited. Legacy storage preserved and labeled. |
| Q05 Versioned model | PASS | `qualification-v1` snapshots with independently available dimensions. |
| Q06 Eligibility | PASS | Profile, rights, suppression, identity, freshness and material evidence gates. |
| Q07 Opportunity | PASS | Explicit service rules and no evidence count multiplier. |
| Q08 Evidence confidence | PASS | Ordinal complete, partial and human-review distinctions, with thresholds. |
| Q09 Contactability | PASS | Observed or permitted published channels and explicit unknowns. No deliverability or consent claim. |
| Q10 Profiles | PASS | Six presets and owned, validated profile editing. |
| Q11 Priority | PASS | Deterministic bounded weights and worked sensitivity cases. |
| Q12 Service qualification | PASS | Stored service decisions, reasons, references and limitations. |
| Q13 Human review | PASS | Distinct actor, rationale, observation, review status and revision. |
| Q14 History | PASS | Append-only idempotent persistence, current previews and historical staleness. |
| Q15 Real positives | PARTIAL | 34 pinned businesses evaluated in separate groups. Zero determinate material positives. |
| Q16 Recommendation precision | PARTIAL | Precision 0/0 and recall 0/0 among determinate service decisions. |
| Q17 Qualification accuracy | PARTIAL | 23 determinate negative and 232 ambiguous service decisions across separate cohorts. Insufficient positive evidence. |
| Q18 Frontend | PASS | Local authenticated workflow covers profiles, current priority, evidence, assessment, queue and history. |
| Q19 Bulk qualification | PASS | Bounded serial per-lead state, idempotency, cancel, restart-safe checkpoints and existing evidence reuse. |
| Q20 Governance | PASS | Tenant scope and four new forced-RLS relations. Existing source policy remains in force. |
| Q21 Regression | PASS | Required deterministic inventory and real isolated services. |
| Q22 Resources and concurrency | PARTIAL | Provider, serial live audit and controlled competing-request measurements. Parallel public audit reliability remains unsupported. |
| Q23 Reproducibility | PASS | Versioned cohort, exact commands, gated receipts and sanitized review artifacts. |
| Q24 Production security | BLOCKED | Owner approval and incident remediation still outstanding. |

The implementation is suitable for controlled user review and validation with an owner adjudicator. The commercial results do not yet justify treating scores as independently validated prospect quality. Production deployment remains blocked.
