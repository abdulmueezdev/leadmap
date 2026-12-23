# Phase 4B — Real Research Validation

## Scope and method

Research was examined through the actual local LeadMap application using the existing, source-eligible Lahore index. No business was contacted, no records were uploaded externally, and no private business-level data or screenshots were exported. The 20-result set was queried through the Discover UI using the approved local index; aggregate counts below omit names, addresses, URLs, contact details, and identifiers.

## What the pilot data showed

- 6 of 20 displayed candidates had a provider website candidate; 14 had unknown website status.
- The six website candidates remained association-uncertain. For the other 14, website association was unavailable.
- Operating status was unknown for all 20.
- Source attribution and provider release/licensing provenance were visible in lead details.
- The reviewed qualification result remained **Research needed**. Buying interest was not assessed, and the trial produced no independent labels or qualified opportunities.

Unknown website information was presented as unknown. It was not converted to a claim that a business had no website. An inaccessible site was not interpreted as unmet service need.

## Bounded website investigation

One audit started from the UI and stopped at a DNS failure. It fetched no website page; identity remained uncertain and qualification was not promoted. A further attempt limited to two distinct candidates timed out in browser interaction before useful audit results were available. There was no successful page observation and no distinct connectivity-failure classification observed in this trial. Neither outcome proves permanent website failure, business absence, or service need.

The product already displays the DNS outcome with an explanation that it does not establish website absence. The Phase 4B interface cleanup now renders research and qualification states in plain language and keeps unrecognized error details out of user-facing status text. Underlying structured error codes and audit records remain available to authorized diagnostics.

## Availability and qualification limits

Provider website candidates are leads for further verification, not confirmed official sites. A provider candidate, public contact channel, unknown operating status, DNS failure, or missing website field is not sufficient evidence for a service-specific qualification. Establishing identity, current operation, official website association, and actual service fit still requires permitted evidence. This trial did not infer contact consent, sales intent, or buying intent.

The Phase 3I commercial study remains deferred. Its frozen 30 representative and 20 challenge cases and automated predictions were preserved; the previously verified manifest checksums remain unchanged. No reviewer appointment, independent label, reference-positive case, recall, accuracy, or buying-intent result was created.

## Product improvements and verification

The live workflow review found status identifiers displayed as underscore-separated internal values in discovery and research results. Display labels now read naturally, including **Research needed**, **Qualified by available evidence**, **Finding businesses**, and **Website checks incomplete or restricted**. Unknown errors receive a plain-language fallback; service and qualification decisions were not changed. Auditing an edited website candidate now requires saving it first, and the audit button stays disabled while the save is pending. The final 23-test frontend suite and complete repository verifier passed.

See [sanitized aggregate research evidence](evidence/phase4b/real-research-aggregate.json) and [Phase 4B regression evidence](evidence/phase4b/regression/). The regression screenshots are synthetic fixtures and are not evidence of a live website audit.

## Result

**Partial.** The application reliably displayed real source-attributed local-index records within the measured performance target and preserved uncertainty. Live website research did not produce successful page evidence, so business identity, active operation, official website association, and service need remain unverified where they require that evidence.
