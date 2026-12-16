# Phase 2 Real Website Audit Pilot

## Scope and method

The bounded pilot used three live Overture Maps Places queries capped at 20 leads each: Manchester dentists, Manchester restaurants and Lahore dentists. It selected at most four provider-supplied website URLs from each group and separately checked records whose website field was unavailable. No domain was guessed, and no Google, search-engine scraping, paid directory, form submission or authentication was used.

The static auditor applied its public-address/redirect/TLS/robots protections and a five-page maximum. Raw page bodies, business names and contact values were not included in the review bundle. Only sanitized site URLs, page outcomes, finding codes/titles, contact types and bounded metrics appear in [the pilot evidence](evidence/phase2/website-audit-pilot.json).

## Pilot result

The 60 Overture records contained 34 provider website URLs and 26 unknown website fields: Manchester dentists 14/6, Manchester restaurants 11/9, Lahore dentists 9/11. Four websites per group were selected (12 audits). The final sanitized run recorded 11 `failed` audits and one `partial` audit; none completed in full. Five requests stopped at the robots/access check, five had DNS failures, and one failed TLS certificate validation. These outcomes are inspection limits at the audit time. They do not establish that the businesses have no website or that the sites are permanently unavailable.

The one partial audit returned an HTML homepage (HTTP 200, 9,344 HTML bytes, 473 ms response time) in one inspected page. It retained availability, SEO metadata, viewport and static performance observations. Identity remained a candidate, so it generated no recommendation. A sparse JavaScript shell caused headings, schema and business capabilities that were visible in a normal browser to be absent from initial HTML. The analyzer now marks these as `unknown` and identifies affected analyzers as `partial_static_markup`; it does not use them to create recommendations.

The pilot checked two real missing-website records in each of the three groups (six total). All six audit-create requests returned HTTP 409, created no audit work and preserved the unknown state; the final bundle records each check without place IDs or names.

## Manual verification checklist

Two live pages were compared with the sanitized automated outcomes in a normal browser. No forms were submitted and no personal contact values or screenshots of live business pages were retained.

| Sample | Automated outcome | Manual page comparison | Accuracy result |
| --- | --- | --- | --- |
| Manchester restaurant, `dixyoxfordroad.com` ([about page](https://www.dixyoxfordroad.com/store/about), [menu page](https://www.dixyoxfordroad.com/storemenu)) | Homepage returned HTTP 200. Static audit left identity uncertain and initially did not see menu/contact/booking controls in its single HTML page. | The public about page identifies the Oxford Road Manchester restaurant and address. The site navigation exposes Menu; its menu page shows items and ordering controls. | Confirmed false negative in initial static capability/identity extraction. The fix records missing markup/capability as unknown for a sparse script-driven shell. The exact Overture business name is not copied into this sanitized report, so full record-to-site name agreement is not asserted. |
| Manchester dental clinic, `dentologychorlton.co.uk` ([public homepage](https://dentologychorlton.co.uk/)) | Audit stopped at the robots/access check after an HTTP redirect and recorded `inspection_failed`; no HTML findings or contacts were emitted. | The normal browser displayed a Manchester dental practice page with contact, booking and form UI. | No false “permanently broken” claim was made. The automated access failure correctly remained distinct from a website being unavailable to a person. Static extraction of the page was not attempted after the access check declined it. |

### Human review checklist

- Compare the public website's business identity and location with the provider record before calling it official.
- Open the listed contact/about/services/menu/booking route in a normal browser when the static fetch returns a sparse shell.
- Check whether a finding describes only retrieved HTML or an actual rendered feature.
- Treat robots denial, redirects, DNS failure and TLS errors as audit outcomes, not proof of a permanently broken site.
- Verify that a generated recommendation points to an observed finding and that identity is corroborated.

## False positives, false negatives and ambiguity

- **False negative found and mitigated:** a browser-visible menu/identity was not represented in the sparse HTML response. Static shell detection now changes unseen absence claims to `unknown`. Deterministic regression coverage exercises this case.
- **False positives found:** none in the two reviewed comparisons. The blocked dental site was not described as permanently down, and the uncertain restaurant did not produce an opportunity recommendation.
- **Remaining ambiguity:** provider-name agreement, rendered website capabilities, dynamic contacts and identity verification remain unavailable for the site whose initial HTML is sparse. The other 11 selected websites produced no HTML evidence due to access/DNS/TLS outcomes. Browser analysis is disabled.
- **No broad accuracy rate:** two pages were manually reviewed; this is not a representative estimate for the full 60-lead set or future sites.

## Reproduction

Run the exact command in [the evidence bundle](evidence/phase2/exact-command.txt). The command runs isolated regressions, three real Overture discovery queries, a repeated scan, up to twelve website audits, unknown-website checks and the browser fixture workflow. Inspect only the sanitized artifacts in `evidence/phase2`; raw logs are deliberately kept out of the checkout.
