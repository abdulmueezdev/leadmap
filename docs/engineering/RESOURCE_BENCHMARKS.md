# Phase 2B Resource Benchmarks

## Method and limits

The measurements below come from the isolated Phase 2B local run on 2026-12-16. Four pinned Overture strata ran sequentially, followed by a repeated Manchester dentist scan. The website audit runner selected twelve eligible Manchester sites, used worker concurrency two, overlapped one audit with an Overture scan, then filled the remaining queue in awaited batches of at most three. The audit HTTP semaphore was two. Website HTML and robots bodies were bounded; no external browser process was launched.

These are process samples on one development host, not deployment sizing guidance. The full numbers and methodology fields are in [resource-benchmark.json](evidence/phase2b/resource-benchmark.json). Raw network transfer and aggregate host memory were not measured.

## Overture scans

| Query | Returned | Query time | Worker RSS sample | Temp bytes at query end |
| --- | ---: | ---: | ---: | ---: |
| Manchester plumbers | 20 | 39.476 s | 493,472 KiB | 0 |
| Manchester roofers | 20 | 58.428 s | 617,920 KiB | 0 |
| Lahore plumbers | 2 | 35.614 s | 646,576 KiB | 0 |
| Lahore roofers | 0 | 61.136 s | 782,080 KiB | 0 |
| Repeated Manchester dentists | 20 | 41.932 s | 578,112 KiB | 0 |

Overture used a 512 MiB DuckDB allocator cap, two query threads and a 128 MiB temporary-directory cap. The repeated query returned the same 20 identities; total/distinct membership stayed at 62 before and after. The worker's sampled peak RSS across the run was 783,888 KiB and sampled process CPU peak was 251.1%. RSS is whole-process memory and can exceed the DuckDB allocator cap. Query network bytes were unmeasured by the DuckDB adapter.

## Website audit and concurrent work

- Twelve persisted audits produced 9 completed and 3 partial records. The website HTML response bodies totaled 8,421,391 bytes; application body accounting including robots data totaled 8,428,659 bytes.
- Worker concurrency remained two. The website audit overlapped a completed Overture scan for 7.9 seconds, and the audit result was persisted. Redis usage grew from 1,813,328 to 1,911,104 bytes (35 to 38 keys) over that concurrency sample.
- Peak sampled worker RSS was 783,888 KiB; sampled worker CPU peak was 251.1%. Peak API RSS was 123,088 KiB and API CPU peak was 30.0%.
- Temporary application files were zero; browser process count was zero. Browser status was `disabled_unisolated`.
- Raw network bytes were not measured. HTML body counts exclude headers, DNS, TLS and retransmissions. The sample does not report aggregate OS memory or per-page user-visible performance.

## Interpretation

Bounded concurrency and queue backpressure completed the concurrent task without an audit leak or 429 cascade. The observed worker peak is high for a development process; production sizing requires a repeat under the intended host/container memory limit and longer concurrency soak. The four scan times varied with query and remote storage, so the repeat is not a controlled benchmark. Do not infer memory/network use for other releases or populations from this run.
