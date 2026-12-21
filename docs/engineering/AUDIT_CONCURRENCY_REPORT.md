# Audit lifecycle and overlapping work

Phase 2C persisted a pending audit for slot 3 after the consumer logged broker receipt. Its database row had no start timestamp. Slots 1 and 2 completed, and slot 3 later completed in serial. Those records locate the historical interruption between delivery and the committed start. They do not identify the thread, database wait or acknowledgement state that caused it. See [Phase 2C overlap readback](evidence/phase2c/pinned/initial-overlap-attempt.json).

## Phase 3 containment

- The API allocates a stable task ID before dispatch and records successful dispatch. A failed dispatch terminalizes a pending row and releases its reservation.
- Consumer receipt is captured in a short-lived bounded Redis instrumentation key and recorded on the audit when the worker claims it. A pending detail read can display the delivery receipt before the database start. Missing telemetry is left unknown. Capture can fail independently of execution.
- PostgreSQL grants one transaction-scoped advisory lock per database for active website audit processing. A Redis admission limit allows one outstanding website audit across the isolated runtime. Competing submissions receive 429 and can retry. Discovery uses the separate worker route and can continue. Website audit execution is serial. The lock connection holds no lead or finding row locks. A competing delivery retries with a three-second delay without entering network inspection.
- A new execution claim is stored before inspection and checked during progress, cancellation and final writes. Late acknowledgements and existing broker redelivery provide restart recovery. A terminal row cannot be overwritten by a late delivery.
- Created, dispatched, received, first started, last stage heartbeat and completion timestamps remain visible. Audit terminal status distinguishes completed, partial, failed and cancelled.
- The queue deadline is 60 seconds plus the configured backlog times the audit time limit plus 15 seconds per slot. The single-admission default is 195 seconds. The worker checks it before work and during contention. Tenant reads and new submissions also expire stale jobs, release reservations and expose the retry path. Stale running work is bounded by the existing total audit timer and a foreground expiration at three audit durations since the latest heartbeat.
- Bulk qualification reads stored evidence and commits each lead independently. It starts no audits, and processing within each batch is serial.

## Verification boundaries

The deterministic runner submits three requests together, verifies one intake and two backpressure responses, then retries the other requests serially. It runs a discovery scan while the audit lane is active and verifies the database execution intervals. An artificially aged pending job reaches `worker_queue_timeout` with no start timestamp. Existing tests kill the worker during an audit and verify recovery and pending cancellation. These are controlled executions with PostgreSQL, Redis and Celery. Concurrent network inspection of multiple websites remains unsupported.

The reported resource peaks are sampled process totals. They do not establish a hard memory limit. Application response bodies and protocol-level network traffic have different measurement boundaries.

The overlap reproduction, redacted thread sample and database wait classifications are in the [diagnostic receipt](evidence/phase3/overlap-diagnostic.json). The failed live run remains attached separately. The controls also bound worker database connection and statement times, and the worker uses a private uvloop event loop where supported. These changes reduce exposure to pre-start stalls. They do not establish the cause of the historical event-loop wait.

The isolated worker sets `LEADMAP_ASYNC_DB_NULL_POOL=true`. Celery task threads each use a private event loop and need event-loop-local connections. The API uses its own connection pool. The controlled harness configuration is recorded with the exact local runner commands.

## Phase 3I timing-sensitive integration failure

The first full Phase 3I verifier attempt failed the scan/audit interval-overlap assertion. The worker log recorded the discovery task as received at `17:40:21.178 UTC`; its persisted scan start was not until `17:40:32.516105 UTC`, a delay of 11.338105 seconds. The audit completed at `17:40:32.462926 UTC`, 53.179 milliseconds before the scan start, so the persisted work intervals did not overlap. Both tasks later completed. A full rerun passed all 18 integration scenarios without a code change. That rerun does not demonstrate that the cause is fixed.

The evidence places the delay after broker receipt and before the persisted scan start. The exact thread, awaited operation, and scheduling cause were not captured. A prior bounded diagnostic found no PostgreSQL lock wait, but there was no contemporaneous PostgreSQL activity sample for this failure. No concurrency code change is claimed in Phase 3I. The sanitized timestamps and limits are in [the Phase 3I failure receipt](evidence/phase3i/overlap-failure.json).

The next reproduction should add bounded timestamps at Celery task entry, event-loop creation, database connection, transaction start, and persisted scan start, and capture a thread stack plus `pg_stat_activity` while a received task has no start timestamp. Preserve current admission, deadlines, cancellation, and recovery safeguards until that cause is identified.

## Phase 3B status

The recovered policy remains one claimed website audit at a time, with bounded admission, persisted lifecycle timestamps, stale-task recovery and cancellation. The 5-queued-audit directive test is not complete in this phase; the prior recorded integration replay covered three competing submissions. Therefore safe serial containment remains in place and concurrent execution is not certified. The exact historical broker-receipt/no-start cause is still unconfirmed.
