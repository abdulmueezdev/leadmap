# Phase 2B Network and Runtime Diagnostics

## Scope and method

Diagnostics ran on 2026-12-16 against a public example endpoint and the twelve Phase 2 pilot hosts, followed by the bounded live runner against public Overture data and an eligible business cohort. Requests used no internal services, production credentials, proxies or TLS bypass. Website fetches used `SafeWebsiteClient` with a transparent `LeadMapAuditBot/1.0` user agent, public-IP pinning, strict TLS, validated redirects, robots checks and bounded reads.

The evidence is [host-runtime-preflight.json](evidence/phase2b/host-runtime-preflight.json), [original-live-retest.json](evidence/phase2b/original-live-retest.json) and [website-audit-pilot.json](evidence/phase2b/website-audit-pilot.json). The local full runner used private temporary PostgreSQL/Redis services and exited 0. A separate attempt to connect to its loopback database from the restricted Codex shell was denied with `PermissionError`; the runner itself was executed in the approved context and its API/worker integration evidence is retained.

## Execution contexts

| Context | Result | Interpretation |
| --- | --- | --- |
| macOS system Python 3.9.6 / LibreSSL 2.8.3 | `example.com` resolved to four public IPv4/IPv6 addresses; TLS 1.2 verified. No proxy variable names were present. | Host DNS and system TLS worked for the known public probe. |
| Project Python 3.11.11 / OpenSSL 3.0.16 | DNS resolved the same public probe, but its default SSL context failed verification with code 20 (unable to get local issuer). The five original DNS-failing pilot hosts returned the same resolver error as system Python. | A project trust configuration defect existed independently of those five DNS failures. `SafeWebsiteClient` now uses the system trust store through `truststore`; verification stays enabled. |
| FastAPI + Celery worker | The real runner completed Overture persistence/restart checks and persisted 12 website audits; 9 completed and 3 were explicitly partial. The full integration/browser suite passed. | The actual worker could reach public DNS/TLS/HTTP destinations in the approved runner context. There was no separate synthetic outbound probe from each process before the live cohort; this is supported by real worker results, not a process-isolation experiment. |
| LeadMap browser analyzer | Zero external browser processes; status `disabled_unisolated`. Browser E2E tests used local synthetic fixtures. | Arbitrary website HTML/JavaScript was not executed in a browser. |
| Restricted Codex shell | A direct loopback socket check was denied by the sandbox. | This is a sandbox permission boundary, not evidence that the API/worker could not connect. The approved runner was used; the boundary was not bypassed. |

`curl` used SecureTransport and verified the public endpoint (HTTP 200; TLS verification code 0). The recorded host clock differed from the response time by 0.76 seconds. No proxy variables were set. These checks do not establish the network behavior of a future production container.

## Original host DNS and TLS findings

- Fogg Whittingham & Casserley, Haldi Lounge, Zumu Street, Punjab Dental Professionals and Ideal Smile each failed DNS in both host Python 3.9 and the project Python 3.11 context (`gaierror`, errno 8). No HTTP request, TLS validation or robots request was possible for these hosts. The current reports use `dns_failure`; they do not call these sites generally “broken.”
- Moston Dental resolved to a public IPv4 address. The original report recorded `certificate_error`; the strict retest saw a remote TLS negotiation alert (`internal_error`) before any HTTP response. The test suite also confirms legitimate certificate failures remain failures. No `verify=False`, certificate acceptance or hostname bypass was added.
- Dentology, Dixy, Confidental and Threads resolved to public addresses. Wok N Maki resolved to mixed public IPv4/IPv6 records. Threads resolved to both families. Mixed-family handling passed the deterministic security tests; any non-public address in a mixed answer remains a hard failure.
- Robots and access errors are detailed per host in the [failure matrix](LIVE_AUDIT_FAILURE_MATRIX.md). HTTP 403 robots responses are reported as unavailable; invalid HTTP 200 content is not treated as permission; explicit disallow remains restricted.

## Application safeguards exercised

The tests named `test_blocks_private_ipv4_and_ipv6_dns_answers`, `test_mixed_public_and_private_dns_answers_fail_closed`, `test_rejects_dns_rebinding_before_any_http_request`, `test_revalidates_redirect_destination_before_request` and `test_revalidates_cross_authority_robots_redirect_before_request` passed in the full suite. The pinned transport uses the already-validated public address, while retaining the original hostname for Host and TLS verification. Page and robots redirects repeat URL, DNS, robots and destination validation.

The robots suite also passed group precedence, longest-match, Allow tie, encoding, redirect-limit, explicit-disallow, 403-unavailable, 5xx fail-closed and one bounded transient retry cases. Page retrieval retains bounded connection/read/total budgets, a one-megabyte HTML cap, a 512-kilobyte robots cap, bounded redirects, per-domain pacing and a two-request semaphore. It does not follow external resource links. These checks cover the static HTTP path, not safe browser subresource navigation.

## Remaining limits

- No API-only and worker-only DNS/TLS probe was run outside the actual live tasks.
- CNAME, trailing-dot, IDNA and all IPv4/IPv6 combinations are covered by deterministic unit cases where applicable, but were not all exercised against live pilot hosts.
- The system CA repair was validated through the project client and real HTTPS fetches; production deployment trust configuration has not been tested.
- Raw network transfer cannot be measured from the DuckDB adapter or HTTP body counters. HTTP evidence counts body bytes, not headers, TLS, DNS or transport retransmissions.
- External browser inspection remains disabled until process isolation, internal-network restrictions, subresource validation, resource quotas and cleanup are proven.
