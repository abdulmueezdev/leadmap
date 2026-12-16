# Phase 2 Resource Benchmarks

## Method

The live pilot used the pinned Overture Places release and three sequential 20-result scans, followed by one repeated Manchester dentist scan. The worker process RSS was sampled during tasks and checked after each scan. Website audits were queued in batches of three with worker concurrency two and the HTTP request semaphore capped at two. No browser process was launched. Overture queries were deliberately sequential because no safe concurrent scan memory envelope had been established.

The measurements below are process-level samples on one isolated local host, not a hosting recommendation. See [the sanitized resource evidence](evidence/phase2/resource-benchmark.json) for the exact run values.

## Overture scan measurements

| Query context | Location/category | Duration | Worker RSS sample after task | Temporary files at query end |
| --- | --- | ---: | ---: | ---: |
| First bounded query in worker session | Manchester dentists | 24.613 s | 686,176 KiB | 0 bytes |
| Subsequent query, different category | Manchester restaurants | 25.877 s | 689,584 KiB | 0 bytes |
| Subsequent query, different location | Lahore dentists | 26.145 s | 693,136 KiB | 0 bytes |
| Same category and location repeated in the same worker session | Manchester dentists | 32.426 s | 649,280 KiB | 0 bytes |

The worker's sampled peak RSS over the combined live pilot was 699,632 KiB (about 683 MiB), with a sampled process CPU maximum of 143.3%. DuckDB was configured with a 512 MiB allocator limit, two threads and a 128 MiB temporary-directory cap. The operating-system worker RSS exceeds the DuckDB allocator setting because it covers the whole process and associated runtime/cache overhead; DuckDB allocator usage was not separately read from DuckDB.

The repeated scan returned the same 20 records, and total/distinct provider identities remained 60 before and after it. Overture memberships persisted across the API and worker restart. The configured temporary directory was removed after each query; the measured size at query end was zero. The repeat used the same category/location in the same worker process with DuckDB's object cache enabled, but each query opens a new in-memory connection, so this is a warm-ish repeat rather than a controlled cache benchmark.

## Website audit measurements

The 12-site sample produced one fetched HTML homepage (9,344 bytes) and 9,426 bytes of total website response bodies counted by the auditor (HTML plus robots responses). The sampled peak worker RSS over the combined discovery/audit process was 699,632 KiB; the sampled process CPU maximum was 143.3%. Temporary application files were zero and browser process count was zero.

These are local process and body-payload measurements. Raw network bytes are unmeasured: HTTP body counts omit headers, DNS, TLS, transport retransmission and any remote-provider transfer hidden inside DuckDB. Temporary disk usage is sampled at query end, not peak. Browser navigation timings, total resource transfer, LCP and layout shift were not measured.

## Limits and follow-up

- The first query and a same-query repeat provide a limited cold/warm comparison. Other queries differ by category/location and are not directly comparable benchmarks.
- Concurrent Overture scans were not run. Current serial scans and bounded website concurrency do not prove a concurrent scan memory limit.
- A 512 MiB DuckDB allocator limit did not cap whole-worker RSS at 512 MiB; plan worker memory against measured process RSS and repeat on the intended host.
- No practical minimum production host size is recommended from this sample. Establish it with longer and concurrent runs under a production-like container/cgroup limit, with direct allocator and temporary-disk high-water measurements.
- Do not download the global Overture dataset or infer network volume from the allocator/memory readings.
