# Website Audit Reliability

## Failure classification

The earlier audit path could collapse multiple resolver and connectivity errors into the same `dns_failure` label. Phase 4A now bounds DNS lookup to three seconds and reports distinct, sanitized classes:

| Condition | Stored failure code | Meaning and retry handling |
| --- | --- | --- |
| Resolver returned no name/address | `dns_failure` | No address was returned at check time. The UI does not treat this as no website and does not offer automatic retry. |
| Temporary resolver response | `dns_temporary_failure` | Retry may help; no page was fetched. |
| DNS lookup exceeded three seconds | `dns_timeout` | Bounded lookup expired; no page was fetched. Retry is available. |
| Other resolver error or invalid resolver result | `dns_resolver_failure` | Cause is not known to be a missing website. Retry is available where appropriate. |
| Local network path unavailable | `network_connectivity_failure` | No page was fetched; retry after connectivity returns. |

Classification uses error codes and exception types, not raw resolver text. The user-facing explanation does not claim permanent failure. Unknown website status remains unknown.

Other existing distinctions remain in place: TLS/certificate failure, request timeout, robots restrictions or unavailability, server errors and rejections, rate limits, unsupported content, partial audit, analyzer failure, response bounds, and cancellation. No robots, TLS, SSRF, redirect, or cancellation safeguard was relaxed. Automatic retry is limited to transient classes; a hard name-not-found result is not automatically retried.

Focused website-intelligence coverage passed 47 tests, including name-not-found, temporary resolver, DNS timeout, connectivity failure, private-address rejection, rebinding, redirect safety, robots policy, TLS, response bounds, cancellation, partial completion, and findings preservation. No real website was queried during this phase, so these results verify classification and safeguards—not current availability of any business site.

## Timing-sensitive integration regression

The inherited test held a mock audit open with a fixed ten-second sleep and then asserted that the persisted scan start fell inside the audit interval. A saved historical failure showed task receipt, persisted scan start 11.338 seconds later, and audit completion 53 milliseconds before that start. The available record is insufficient to separate broker queue delay from worker dispatch or database state-transition delay; no new runtime timeout or retry setting was used to conceal it.

The replacement test uses a synthetic local fixture barrier. The audit commits its running state and blocks on its homepage response until the test observes a persisted scan `started_at`. The test then releases the fixture, verifies both jobs completed, and repeats the sequence three times. Across the latest full run:

- Scan API submission to observed persisted start: 70.6–71.4 ms.
- Persisted scan/audit interval overlap: 297.0–312.2 ms.
- Three competing audits: one admitted; the other two retried after the serial lane cleared.
- Audit intervals remained serial; stale-queue recovery still passed.

This establishes that the intended overlap can be tested deterministically and that discovery can start while an audit remains in progress in the isolated fixture environment. It does not prove the historical production-path delay's exact cause. The root-cause status remains **partially diagnosed, not resolved**. See [sanitized overlap evidence](evidence/phase4a/audit-discovery-overlap.json).

## Operational limitations

- No real website audit was run because the local pilot database was unavailable in the current session.
- Live DNS, TLS, robots, and server outcomes remain business- and time-specific. A retryable failure remains an observation at one time, not proof that a business or site is absent.
- Audit queue admission remains serial; no concurrency increase is claimed.
