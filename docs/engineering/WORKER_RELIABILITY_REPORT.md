# Phase 4F — Worker Reliability and Timing Diagnosis

## Result

The recurring integration timing failure was traced to the isolated test harness. It used a five-second Redis visibility timeout while a controlled website-audit task was still running after 11.44 seconds. The production task timeout and application retry settings were not changed.

## Failure mechanism

The integration worker uses late acknowledgements. With a five-second Redis visibility window, a still-running audit remained unacknowledged long enough for Redis to restore and deliver it again. In the captured failing run, five audit task IDs had duplicate receipts, accounting for 16 total receipts across those five tasks (11 additional deliveries); one task was received as many as five times. Two scan task IDs also had duplicate receipts.

Worker concurrency was two. Duplicate audit deliveries occupied both slots while another scan remained `pending` at the test's 10-second start deadline. The scan had reached the worker queue, but its execution was not scheduled until the barrier released. The timing mismatch explains why the prior failure was scheduling-sensitive and why a later run could pass without an application change.

Sanitized counts and the bounded evidence are in [worker visibility diagnosis](evidence/phase4f/worker-visibility-diagnosis.json).

## Correction

- Normal integration startup now uses a 1,800-second visibility timeout, which exceeds the normal fixture task limits.
- The explicit worker-interruption and worker-crash tests use a bounded 20-second timeout so they continue to exercise Redis redelivery and recovery.
- The three-repeat audit overlap barrier remains in place; it checks persisted task start and completion ordering rather than relying on a delay-only assertion.
- No production Celery timeout, task limit, retry count, provider timeout, or retry behavior changed.

## Verification

The final `LEADMAP_EVIDENCE_PHASE=phase4f ./scripts/verify_local.sh` run passed:

- Integration and browser: 19/19 scenarios.
- Worker cancellation, killed-worker redelivery, Redis/database recovery, RLS, restart persistence, and stale queue recovery: passed.
- The audit overlap diagnostic repeated three times; latest run observed maximum scan-submit-to-persisted-start of 75.2 ms and minimum persisted audit overlap of 307.0 ms.
- Full backend suite: 196 passed. Frontend, migrations, compile, lint, build, and offline review flow also passed.

## Separate browser request observation

The browser recorded exactly one logout `POST` with HTTP 204. Chromium then reported that same request as canceled while the signed-out route was mounting. CDP diagnostics associate the response and cancellation with the same request; the evidence sanitizer retains only aggregate counts. The browser check accepts this one post-response lifecycle event and continues to reject any other failed request, any missing/duplicate logout response, and any unrelated console or HTTP error.

## Limits

This root cause applies to the prior isolated integration run. The fix corrects an unrealistic fixture setting and preserves explicit crash-recovery coverage. It is not a claim about production queue capacity, latency, or availability. Production deployment validation remains outside this phase.
