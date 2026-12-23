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

## Phase 2C discovery worker

Two separate one-scan receipts both returned five licensed Manchester plumbing records. The instrumentation replay finished the child attempt in 32.087 seconds, with 55.911 seconds from scan start to terminal state including the existing enrichment path. Sampled worker tree RSS peaked at 562,112 KiB, API RSS at 123,216 KiB and query-child RSS at 462,000 KiB. These are separate peaks. Tree CPU peaked at 86.9% in the sampled `ps` readings. Redis used 1,732,080 bytes at its sampled peak. The query directory, Redis unacknowledged task count and observed worker child returned to zero.

DuckDB logged 113 HTTP exchanges and declared 76,024,004 bytes for GET responses. Its profile counted 76,024,004 read bytes, 73,994 rows scanned, 30 row groups scanned, 5.172 seconds binding, roughly 31.033 seconds query time, 108,783,829 bytes peak buffer memory and zero spill. Declared response bytes and DuckDB read metrics exclude transport overhead. Application website enrichment after query completion is outside this HTTP tally. See [the provider receipt](evidence/phase2c/provider/result.json).

Start with one worker at concurrency two and leave space for discovery and audit overlap. A practical starting reservation is 2 GiB RAM and 2 vCPU for the worker, 512 MiB and 1 vCPU for the API, and at least 256 MiB of writable query scratch per worker plus database and broker storage. Validate alongside realistic load before production. The DuckDB allocator setting does not impose a process-wide memory limit. The failed pinned overlap run recorded broker receipt for slot 3 and retained a pending database row with no start timestamp. The same slot completed on serial replay. Browser foreground work and production concurrency need separate evaluation.

## Phase 2C static audits

The 12-audit serial replay recorded 91 application request attempts and 7,827,307 response-body bytes. It persisted 36 inspected pages and 427 findings. Individual durations ranged from 2.844 to 19.704 seconds. Worker RSS peaked at 128,512 KiB and API RSS at 124,208 KiB. Worker tree CPU peaked at 65.2%. The sampled peak reservation and active audit count were one. All tracked queue, reservation, worker child and database activity counters drained to zero. The runtime temporary directory held 1,161,840 bytes at its sampled peak, including verifier/build artifacts. The inspector retains no downloaded HTML files. All recorded response body bytes used identity encoding. No compressed body was accepted or decompressed. TLS, DNS, headers and transport overhead remain unmeasured. See the [pinned receipt](evidence/phase2c/pinned/result.json).

## Phase 3B provider status

No new live Overture retry was performed in this implementation. The previous persisted successful query measured 32.087 seconds in the isolated child attempt and about 31 seconds of DuckDB query time, while a later bounded repeat timed out twice and wrote zero rows. No further claim about stable provider availability, memory peak, or timeout root cause is supported. Service-specific discovery unions a maximum of three allowed categories and caps the opportunity cohort at 20 records; a timeout leaves previously persisted leads available through the existing lead views.
