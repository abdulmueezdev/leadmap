# Website Intelligence Architecture

## Purpose and boundaries

Phase 2 adds an evidence-backed website audit to LeadMap's existing discovery, enrichment, scoring and tenant model. Overture remains the discovery provider and the existing Celery/Redis task path remains the execution mechanism. Audits never submit forms, authenticate to sites, crawl arbitrary external domains, execute browser scripts, exploit vulnerabilities or bypass bot controls.

The service is divided into URL and identity handling, network safety, bounded HTTP retrieval, HTML parsing, independent static analyzers, evidence persistence, recommendation rules and API/UI orchestration. The modules live under `backend/app/services/website_intelligence/`; the Celery task and API router are separate.

## Data flow

```text
Overture or user-supplied lead
  -> provider/user website URL or manual association
  -> bounded queue reservation
  -> tenant-scoped Celery audit task
  -> public-address and URL validation
  -> robots check + bounded same-site HTTP retrieval
  -> static HTML parsing and independent analyzers
  -> business identity corroboration
  -> persistent page records, findings, contacts, recommendations
  -> authenticated API and lead-detail panel
```

Manual association does not claim official ownership. The audit compares the lead name and, where available, its city or published provider phone with inspected page text, structured business data, links or contact information. A match is retained with evidence and confidence; otherwise the site stays a candidate. No search engine or directory resolution provider is integrated, so missing provider websites remain unknown until a user adds a candidate.

## Components

| Component | Responsibility |
| --- | --- |
| `safety.py` | URL normalization, HTTP/HTTPS allowlist, DNS/IP validation and connection pinning, redirect checks, robots handling, bounded body reads, TLS verification, per-domain delay and request timeout. |
| `parsing.py` | Bounded HTML extraction for title/metadata, headings, links, images, forms, scripts/styles, JSON-LD and text fragments; relevant same-site page selection. |
| `analyzers.py` | Deterministic availability, identity, mobile markup, static performance, technical SEO, business capability, public contact and technology observations. |
| `audit.py` | Five-page maximum orchestration, progress/cancellation checks, partial outcomes and analyzer status recording. |
| `recommendations.py` | Deterministic, finding-ID-linked service suggestions; produces none when business identity is not corroborated. |
| `queue.py` | Atomic Redis backlog reservation with global and per-user caps and expiry. |
| `website_audit_task.py` | Durable task status, cancellation, retries/redelivery handling and database persistence. |
| `api/v1/website_intelligence.py` | Manual association, audit creation/history/detail/cancellation, ownership checks and retention pruning. |
| `WebsiteAuditPanel.jsx` | Lead detail workflow for association, progress, evidence, contacts, technology and recommendations. |

## Resource and safety defaults

The configurable defaults cap audits at five pages, 120 seconds total, eight seconds per request, 1,000,000 bytes per HTML response, 512,000 bytes for robots.txt and four redirects. Only standard HTTP/HTTPS ports are accepted. Every resolved address and redirect target is checked; the connection uses the validated public address to reduce DNS rebinding risk. TLS certificates are verified using the project environment's repaired trust configuration. The static auditor does not fetch linked scripts, images or stylesheet resources; it records their public references only. A sparse script-driven application shell is treated as incomplete markup, so missing features become `unknown` instead of observed absent. This reduces false negatives found in manual review but may conservatively mark a sparse static page unknown.

The task queue permits eight outstanding reservations globally and three per user by default. The worker uses bounded concurrency and Celery late-acknowledgement/recovery. The live pilot drains all fixture reservations before starting the non-fixture worker, measures one provider scan alongside one audit, and runs remaining audits in batches capped at three. Browser execution is disabled (`disabled_unisolated`): this checkout does not provide the required isolated browser with blocked internal access, credential/file isolation and subresource controls. Consequently, rendered overflow, readability, layout, browser navigation timing, LCP, layout shift and Lighthouse results are unavailable.

## Persistence and lifecycle

Migration `4c6a82d91f30` adds website source/association fields to `places` and creates `website_audits`, `website_audit_pages`, `website_findings`, `website_contacts` and `website_recommendations`. Child records are tied to their audit, tenant and place by foreign keys and forced row-level security. An audit points to its predecessor instead of overwriting history. Default retention is 365 days, with configured caps of 20 audits per lead and 2,000 per user; pruning occurs when new audits are created. Audit rows store page URLs/status/timing/size, structured measurements and the minimum extracted evidence needed to substantiate findings; raw page bodies are not persisted.

The browser/API contract reports `pending`, `running`, `completed`, `partial`, `failed` and `cancelled`. A failure on a discovered page can coexist with successful homepage evidence and produces a partial audit. Cancellation is cooperative between requests/pages. Old queued/running jobs are changed to safe failure codes when the owner's audit endpoints are accessed.

## Known limitations

- Website resolution is manual; no authorized search provider is configured.
- Static HTML cannot reveal client-rendered capabilities or layout; no browser analyzer is run.
- External stylesheets and subresources are not fetched, which limits mobile and performance conclusions.
- Performance values describe one HTTP request from the pilot host, not field performance or typical user experience.
- Identity corroboration is a heuristic based on public name/location/phone evidence. Similar or abbreviated names may remain ambiguous; human review is still required.
- Contacts found in HTML/JSON-LD are publicly published but are not tested for deliverability. No SMTP, form or messaging verification is performed.
- Recommendation rules are deterministic hypotheses for a sales conversation, not proof of business need, conversion probability, revenue or ranking impact.
- Automated and human pilot results are reported separately in [the pilot report](WEBSITE_AUDIT_PILOT.md); resource limits and unavailable measurements are in [resource benchmarks](RESOURCE_BENCHMARKS.md).

## Phase 2C

The frozen static profile is defined in [pinned cohort and profile](PINNED_AUDIT_COHORT.md). A static audit can finish with an inconclusive association. The engine withholds commercial recommendations when association is uncertain or an applicable required check is incomplete. Known non-HTML documents are excluded from page selection. Fully populated static HTML under an application mount is analyzable. Browser and user-experience measurements are unavailable.

Revision `72c6d40e3ab1` adds nullable recommendation classification, observed basis and manual-assessment fields to the existing tenant-scoped recommendation relation. Automated evidence links point to specific persisted findings in the same audit. Associations and the corresponding historical audits remain inspectable after a candidate change.

## Phase 3C research authority

The Phase 3B manual investigation endpoint accepted caller-selected `independently_corroborated` and `absence_confirmed` statuses. Migration `c3a7f1d8b204` reclassifies those histories as user-attested and adds prior-association snapshots, explicit canonical-effect values, actor-authorized replacement state and append-only row triggers. New investigation history cannot set `verified_official`. Automated page identity checks remain the only supported way in this workflow to set that association status.

Limited searches, unknown observations and social-only links do not erase provider/verified website state. Contradictions and direct business statements are retained as user-attested conflicts. Replacing a strong association requires a deliberate documented action; every candidate edit is recorded. Qualification joins findings only when the normalized audit URL equals the current canonical URL. A candidate change clears inspected time and makes the previous input digest stale. Directly reported website absence remains user-attested and does not become an automated qualification signal.
