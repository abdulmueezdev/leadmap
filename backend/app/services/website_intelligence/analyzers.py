"""Deterministic analyzers over bounded, already-fetched page observations."""

from __future__ import annotations

import re
from typing import Any

from .parsing import PageObservations, general_email, general_mailto, jsonld_business_records, phone_from_tel, social_platform

OBSERVED_PRESENT = "observed_present"
OBSERVED_ABSENT = "observed_absent"
UNKNOWN = "unknown"
INSPECTION_FAILED = "inspection_failed"
NOT_APPLICABLE = "not_applicable"


def make_finding(
    code: str,
    title: str,
    observation: str,
    *,
    category: str,
    status: str,
    severity: str = "info",
    confidence: str = "high",
    source_url: str | None = None,
    method: str = "static_html",
    values: dict[str, Any] | None = None,
    limitations: str | None = None,
    next_action: str | None = None,
) -> dict[str, Any]:
    return {
        "finding_code": code,
        "category": category,
        "title": title,
        "observation": observation,
        "observation_status": status,
        "severity": severity,
        "evidence_confidence": confidence,
        "source_url": source_url,
        "inspection_method": method,
        "measurement_values": values or {},
        "scope_limitations": limitations,
        "suggested_next_action": next_action,
    }


def analyze_availability(fetch: dict[str, Any]) -> tuple[dict[str, Any], list[dict[str, Any]]]:
    metrics = {
        "original_url": fetch.get("requested_url"),
        "final_url": fetch.get("final_url"),
        "http_status": fetch.get("status_code"),
        "redirect_count": fetch.get("redirect_count", 0),
        "redirects": fetch.get("redirects", []),
        "https_available": fetch.get("tls_verified"),
        "tls_validation": (
            "verified" if fetch.get("tls_verified") is True
            else "not_used_http" if fetch.get("tls_verified") is False
            else "not_measured"
        ),
        "content_type": fetch.get("content_type"),
        "response_time_ms": fetch.get("elapsed_ms"),
        "response_bytes": fetch.get("response_bytes"),
        "inspection_timestamp": fetch.get("inspection_timestamp"),
        "failure_category": None,
    }
    findings = [make_finding(
        "availability.http_response.success",
        "Website returned an HTML response",
        f"The homepage returned HTTP {fetch.get('status_code')}.",
        category="availability",
        status=OBSERVED_PRESENT,
        confidence="high",
        source_url=fetch.get("final_url"),
        method="bounded_http_get",
        values={key: metrics[key] for key in ("http_status", "redirect_count", "https_available", "response_time_ms", "response_bytes")},
        limitations="This was a single non-invasive GET; it does not establish user-perceived uptime or business availability.",
    )]
    if fetch.get("https_available") is False:
        findings.append(make_finding(
            "availability.https.not_available", "HTTPS not available for inspected homepage",
            "The inspected homepage was served over HTTP and TLS was not used for this request.",
            category="availability", status=OBSERVED_PRESENT, severity="medium", confidence="high",
            source_url=fetch.get("final_url"), method="bounded_http_get",
            limitations="This is an observed transport property, not a vulnerability scan or a conclusion about customer data handling.",
        ))
    for redirect in fetch.get("redirects", []):
        kind = redirect.get("kind")
        findings.append(make_finding(
            f"availability.redirect.{kind}",
            f"{str(kind).capitalize()} redirect observed",
            f"HTTP {redirect.get('status_code')} redirected to the recorded final site path.",
            category="availability",
            status=OBSERVED_PRESENT,
            severity="info",
            confidence="high",
            source_url=redirect.get("from_url"),
            method="bounded_http_get",
            values={"status_code": redirect.get("status_code"), "destination": redirect.get("to_url")},
        ))
    return metrics, findings


def analyze_inspection_failure(url: str, code: str, details: dict[str, Any] | None = None) -> tuple[dict[str, Any], dict[str, Any]]:
    categories = {
        "dns_failure": ("dns_failure", "DNS lookup failed"),
        "request_timeout": ("request_timeout", "Website request timed out"),
        "connection_failure": ("connection_failure", "Connection could not be established"),
        "certificate_error": ("certificate_error", "TLS certificate validation failed"),
        "tls_handshake_failure": ("tls_handshake_failure", "TLS negotiation failed before an HTTP response"),
        "access_requires_auth": ("access_restricted", "Website requested authentication"),
        "access_forbidden": ("access_restricted", "Website returned HTTP 403"),
        "rate_limited": ("rate_limited", "Website rate limited the audit request"),
        "access_blocked": ("access_restricted", "Website explicitly blocked the audit request"),
        "robots_disallowed": ("robots_disallowed", "robots.txt explicitly disallows this page"),
        "robots_unavailable": ("robots_unavailable", "robots.txt could not be retrieved; the audit stopped under LeadMap's conservative policy"),
        "robots_unreachable": ("robots_unreachable", "robots.txt was unreachable; the audit stopped under LeadMap's conservative policy"),
        "robots_redirect_limit": ("robots_redirect_limit", "robots.txt exceeded the safe redirect limit"),
        "robots_invalid_content_type": ("robots_unavailable", "robots.txt returned an unsupported content type"),
        "server_error": ("server_error", "Website returned a server error"),
        "http_error": ("http_error", "Website returned a non-success HTTP response"),
        "unsupported_content_type": ("unsupported_content", "Website did not return HTML content"),
        "unsupported_content_encoding": ("unsupported_content", "Website used an unsupported content encoding"),
        "response_too_large": ("response_too_large", "Website response exceeded the configured size limit"),
        "redirect_limit": ("redirect_limit", "Website exceeded the configured redirect limit"),
        "restricted_host": ("blocked_destination", "Website resolved to a prohibited network address"),
        "invalid_url": ("invalid_url", "Website URL did not pass URL validation"),
        "inspection_capacity": ("capacity_limited", "Website inspection capacity is currently full"),
    }
    category, title = categories.get(code, ("inspection_failed", "Website inspection failed"))
    details = details or {}
    observed_values = {
        key: details[key]
        for key in (
            "stage", "http_status", "robots_status", "robots_url", "robots_failure_class",
            "robots_redirects", "redirects", "content_type", "redirect_count", "declared_bytes",
            "downloaded_bytes", "attempt_count", "resolver_exception_type", "resolver_error_code",
            "resolver_error_number", "resolver_message", "address_classification", "resolved_address_count",
            "address_family_count", "non_public_address_count", "connection_exception_type",
            "tls_exception_type", "tls_verify_code", "tls_verify_message", "request_exception_type",
            "sanitized_error_message", "dns_resolutions",
        )
        if key in details
    }
    metric = {"failure_category": category, "error_code": code, "original_url": url, **observed_values}
    finding = make_finding(
        f"availability.{category}", title, f"{title}; the audit stopped before collecting HTML findings.",
        category="availability", status=INSPECTION_FAILED, severity="info", confidence="high",
        source_url=url, method="bounded_http_get", values={"failure_category": category, **observed_values},
        limitations="This observation describes the audit request at its timestamp and does not establish permanent website failure.",
    )
    return metric, finding


def _name_norm(value: str) -> str:
    return " ".join(re.findall(r"[a-z0-9]+", value.casefold()))


def _name_match(business_name: str, candidate: str) -> bool:
    name = _name_norm(business_name)
    source = _name_norm(candidate)
    if not name or len(name) < 4 or not source:
        return False
    return name == source or f" {name} " in f" {source} "


def likely_client_rendered(page: PageObservations) -> bool:
    """Flag sparse HTML whose business content may appear only after scripts run."""
    if page.client_render_root:
        return True
    fragments = [value.strip() for value in page.text_fragments if value.strip()]
    text_length = sum(len(value) for value in fragments)
    return bool(
        (page.script_count or page.scripts)
        and not page.h1
        and not page.forms
        and len(page.links) <= 4
        and len(fragments) <= 8
        and text_length <= 500
    )


def analyze_identity(
    business: dict[str, Any],
    pages: list[PageObservations],
) -> dict[str, Any]:
    name = str(business.get("name") or "")
    city = str(business.get("city") or "")
    phone_digits = re.sub(r"\D", "", str(business.get("phone") or ""))
    identity_sources: list[tuple[str, str, bool]] = []
    jsonld_records: list[tuple[PageObservations, dict[str, Any]]] = []
    for page in pages:
        for value in [page.title or "", *page.h1, *[str(x) for x in page.text_fragments[:500]]]:
            if value:
                identity_sources.append((value, page.page_url, False))
        for record in jsonld_business_records(page):
            if record.get("name"):
                identity_sources.append((str(record["name"]), page.page_url, True))
            jsonld_records.append((page, record))
    name_matches = [(value, url, structured) for value, url, structured in identity_sources if _name_match(name, value)]
    city_match = False
    city_source: str | None = None
    if city:
        norm_city = _name_norm(city)
        for page in pages:
            page_text = _name_norm(" ".join(page.text_fragments))
            for candidate in (page_text, *[_name_norm(str(record.get("address", ""))) for source_page, record in jsonld_records if source_page is page]):
                if norm_city and f" {norm_city} " in f" {candidate} ":
                    city_match = True
                    city_source = page.page_url
                    break
            if city_match:
                break
    phone_match = False
    phone_source: str | None = None
    if len(phone_digits) >= 7:
        for page in pages:
            observed = [phone_from_tel(link.get("href", "")) for link in page.links]
            observed_digits = [re.sub(r"\D", "", value[1]) for value in observed if value]
            observed_digits.extend(re.sub(r"\D", "", str(record.get("telephone", ""))) for source_page, record in jsonld_records if source_page is page)
            if any(value and (value.endswith(phone_digits[-7:]) or phone_digits.endswith(value[-7:])) for value in observed_digits if len(value) >= 7):
                phone_match = True
                phone_source = page.page_url
                break
    structured_name_match = any(structured for _value, _url, structured in name_matches)
    name_source = name_matches[0][1] if name_matches else None
    verified = bool(name_matches and (city_match or phone_match))
    confidence = "high" if verified and (structured_name_match or phone_match) else "medium" if verified else "low"
    evidence = []
    if name_matches:
        evidence.append({"type": "business_name_match", "source_url": name_source, "structured_data": structured_name_match})
    if city_match:
        evidence.append({"type": "city_match", "source_url": city_source})
    if phone_match:
        evidence.append({"type": "published_phone_match", "source_url": phone_source})
    return {
        "status": "verified_official" if verified else "candidate_uncertain",
        "confidence": confidence,
        "evidence": evidence,
        "business_name_match": bool(name_matches),
        "city_match": city_match,
        "phone_match": phone_match,
        "limitation": None if verified else "The inspected pages did not contain a sufficiently specific business identity match; treat this URL as an uncertain candidate.",
    }


def analyze_mobile(pages: list[PageObservations]) -> list[dict[str, Any]]:
    findings: list[dict[str, Any]] = []
    for page in pages:
        dynamic_shell = likely_client_rendered(page)
        if page.viewport:
            findings.append(make_finding(
                "mobile.viewport_meta.present", "Viewport metadata observed",
                "The inspected HTML includes a viewport meta directive.", category="mobile", status=OBSERVED_PRESENT,
                source_url=page.page_url, values={"viewport": page.viewport},
                limitations="Static markup only; this does not establish mobile usability or rendered layout behavior.",
            ))
        else:
            findings.append(make_finding(
                "mobile.viewport_meta.unknown" if dynamic_shell else "mobile.viewport_meta.missing",
                "Viewport metadata not observable in static HTML" if dynamic_shell else "Viewport metadata not detected on inspected page",
                "The initial HTML did not contain a viewport directive; client-side rendering may supply it." if dynamic_shell else "No viewport meta directive was present in this inspected HTML page.",
                category="mobile", status=UNKNOWN if dynamic_shell else OBSERVED_ABSENT,
                severity="info" if dynamic_shell else "low", confidence="low" if dynamic_shell else "high", source_url=page.page_url,
                limitations="The page appears to rely on client-side rendering; only the initial HTML was parsed." if dynamic_shell else "Static markup only; this does not establish overflow, readability or usability.",
                next_action="Review the page with an isolated mobile browser before making a layout change.",
            ))
        # `PageObservations.styles` also contains external stylesheet URLs for
        # technology/resource accounting. Those URLs are references, not CSS,
        # and must not be scanned as declarations.
        css = " ".join(
            style for style in page.styles
            if not re.match(r"^https?://", style.strip(), re.I)
        ).casefold()
        # Match only width/min-width declarations of at least 1000px. A
        # `max-width: 1200px` container is commonly responsive and must not be
        # misreported as fixed-width CSS. This remains a markup indicator only.
        fixed_width = sorted(set(re.findall(r"(?:^|[;{]\s*)(?:width|min-width)\s*:\s*(\d{4,})px\b", css)))
        if fixed_width:
            findings.append(make_finding(
                "mobile.fixed_width_css.indicator", "Fixed-width CSS indicator observed",
                "The inspected inline HTML/CSS contains a fixed pixel width of at least 1000px.",
                category="mobile", status=OBSERVED_PRESENT, severity="low", confidence="medium",
                source_url=page.page_url, values={"width_px": [int(value) for value in fixed_width]},
                limitations="External stylesheets are not downloaded, and a static width indicator does not prove rendered overflow.",
                next_action="Confirm the layout in an isolated mobile browser before recommending changes.",
            ))
    return findings


def analyze_performance(pages: list[PageObservations], page_metrics: dict[str, dict[str, Any]]) -> list[dict[str, Any]]:
    findings = []
    for page in pages:
        metrics = page_metrics.get(page.page_url, {})
        findings.append(make_finding(
            "performance.static_resource_indicators", "Static page resource indicators recorded",
            "The audit recorded HTML response timing, document size and referenced resource counts for this page.",
            category="performance", status=OBSERVED_PRESENT, confidence="high", source_url=page.page_url,
            method="http_html_static", values={
                "response_time_ms": metrics.get("response_time_ms"),
                "html_bytes": metrics.get("response_bytes"),
                "image_references": len(page.images),
                "script_references": len(page.scripts),
                "stylesheet_references": len(page.styles),
            },
            limitations="This is a network-specific HTTP/HTML measurement. No browser navigation timing, LCP, layout shift, Lighthouse score or field metrics were collected.",
        ))
        if (metrics.get("response_time_ms") or 0) >= 2500:
            findings.append(make_finding(
                "performance.html_response.slow", "HTML response exceeded the review threshold",
                "The HTML response took at least 2.5 seconds in this single network-specific audit sample.",
                category="performance", status=OBSERVED_PRESENT, severity="low", confidence="medium",
                source_url=page.page_url, values={"response_time_ms": metrics.get("response_time_ms")},
                limitations="One request is sensitive to network and server variation. No user timing, repeated sample, browser timing or field metric was collected.",
            ))
        if (metrics.get("response_bytes") or 0) >= 200_000:
            findings.append(make_finding(
                "performance.html_document.large", "HTML document exceeded the review threshold",
                "The downloaded HTML document was at least 200 KB before browser rendering.",
                category="performance", status=OBSERVED_PRESENT, severity="low", confidence="high",
                source_url=page.page_url, values={"response_bytes": metrics.get("response_bytes")},
                limitations="This excludes referenced resource transfer and does not measure user-visible performance.",
            ))
    return findings


def analyze_technical_seo(pages: list[PageObservations]) -> list[dict[str, Any]]:
    findings = []
    for page in pages:
        dynamic_shell = likely_client_rendered(page)
        if page.title:
            findings.append(make_finding("seo.title.present", "Page title observed", "A document title was present on this inspected page.", category="technical_seo", status=OBSERVED_PRESENT, source_url=page.page_url, values={"title": page.title[:300]}))
        else:
            findings.append(make_finding("seo.title.unknown" if dynamic_shell else "seo.title.missing", "Page title not observable in static HTML" if dynamic_shell else "Page title not detected", "The initial HTML did not contain a document title; client-side rendering may supply it." if dynamic_shell else "No document title was detected on this inspected page.", category="technical_seo", status=UNKNOWN if dynamic_shell else OBSERVED_ABSENT, severity="info" if dynamic_shell else "low", confidence="low" if dynamic_shell else "high", source_url=page.page_url, limitations="The page appears to rely on client-side rendering; only the initial HTML was parsed." if dynamic_shell else "Only inspected pages are covered."))
        if page.description:
            findings.append(make_finding("seo.meta_description.present", "Meta description observed", "A meta description was present on this inspected page.", category="technical_seo", status=OBSERVED_PRESENT, source_url=page.page_url, values={"description": page.description[:300]}))
        else:
            findings.append(make_finding("seo.meta_description.unknown" if dynamic_shell else "seo.meta_description.missing", "Meta description not observable in static HTML" if dynamic_shell else "Meta description missing on inspected page", "The initial HTML did not contain a meta description; client-side rendering may supply it." if dynamic_shell else "No meta description was present in this inspected page's HTML.", category="technical_seo", status=UNKNOWN if dynamic_shell else OBSERVED_ABSENT, severity="info" if dynamic_shell else "low", confidence="low" if dynamic_shell else "high", source_url=page.page_url, limitations="The page appears to rely on client-side rendering; only the initial HTML was parsed." if dynamic_shell else "This describes only this page's markup; it does not measure search ranking or traffic."))
        if page.canonical_url:
            findings.append(make_finding("seo.canonical.present", "Canonical URL observed", "The page declares a canonical URL.", category="technical_seo", status=OBSERVED_PRESENT, source_url=page.page_url, values={"canonical_url": page.canonical_url}))
        if page.robots_directive:
            noindex = "noindex" in page.robots_directive.casefold()
            finding = make_finding("seo.robots_directive.noindex" if noindex else "seo.robots_directive.present", "Homepage explicitly marked noindex" if noindex else "Robots meta directive observed", f"The page declares robots directive: {page.robots_directive}.", category="technical_seo", status=OBSERVED_PRESENT, severity="medium" if noindex else "info", source_url=page.page_url, values={"robots_directive": page.robots_directive}, limitations="This is the page's HTML directive; external search indexing state was not checked.")
            findings.append(finding)
        if len(page.h1) > 1:
            findings.append(make_finding("seo.multiple_h1.detected", "Multiple primary headings detected", f"{len(page.h1)} H1 elements were observed on this page.", category="technical_seo", status=OBSERVED_PRESENT, severity="low", confidence="medium", source_url=page.page_url, values={"h1_count": len(page.h1)}, limitations="Heading count alone does not establish an SEO ranking issue."))
        elif len(page.h1) == 1:
            findings.append(make_finding("seo.h1.present", "Primary heading observed", "One H1 element was observed on this page.", category="technical_seo", status=OBSERVED_PRESENT, source_url=page.page_url, values={"h1_count": 1}))
        else:
            findings.append(make_finding("seo.h1.unknown" if dynamic_shell else "seo.h1.not_detected", "Primary heading not observable in static HTML" if dynamic_shell else "Primary heading not detected", "The initial HTML did not contain an H1; client-side rendering may supply the visible heading." if dynamic_shell else "No H1 element was detected on this inspected page.", category="technical_seo", status=UNKNOWN if dynamic_shell else OBSERVED_ABSENT, severity="info" if dynamic_shell else "low", confidence="low" if dynamic_shell else "high", source_url=page.page_url, limitations="The page appears to rely on client-side rendering; only the initial HTML was parsed." if dynamic_shell else "Only this inspected page is covered."))
        business_data = jsonld_business_records(page)
        if business_data:
            findings.append(make_finding("seo.local_business_schema.present", "Structured business data observed", "Structured LocalBusiness or Organization data was found in the inspected page.", category="technical_seo", status=OBSERVED_PRESENT, source_url=page.page_url, values={"types": sorted({item for record in business_data for item in record.get("types", [])})}))
        else:
            findings.append(make_finding("seo.local_business_schema.unknown" if dynamic_shell else "seo.local_business_schema.not_detected", "Structured business data not observable in static HTML" if dynamic_shell else "Structured business data not detected", "The initial HTML did not contain supported business structured data; client-side rendering may supply it." if dynamic_shell else "No supported LocalBusiness or Organization structured data was detected on this inspected page.", category="technical_seo", status=UNKNOWN if dynamic_shell else OBSERVED_ABSENT, severity="info", confidence="low" if dynamic_shell else "medium", source_url=page.page_url, limitations="The page appears to rely on client-side rendering; only readable JSON-LD in the initial HTML was parsed." if dynamic_shell else "Markup detection is limited to readable JSON-LD. Microdata and RDFa are not currently analyzed."))
        if page.images:
            missing_alt = sum(1 for image in page.images if image.get("alt") is None or not str(image.get("alt") or "").strip())
            findings.append(make_finding("seo.image_alt_coverage.measured", "Image alternative-text coverage measured", f"{missing_alt} of {len(page.images)} inspected image elements had no non-empty alt attribute.", category="technical_seo", status=OBSERVED_PRESENT if missing_alt else OBSERVED_ABSENT, severity="low" if missing_alt else "info", source_url=page.page_url, values={"image_count": len(page.images), "missing_alt_count": missing_alt}, limitations="Decorative images may correctly use an empty alt attribute; no visual review was performed."))
    return findings


def analyze_capabilities(pages: list[PageObservations], root_url: str, business_category: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    links = [link for page in pages for link in page.links]
    lower = " ".join([business_category, *[link.get("text", "") + " " + link.get("href", "") for link in links], *[page.page_url for page in pages], *[text for page in pages for text in page.text_fragments[:500]]]).casefold()
    contact_page = any(re.search(r"contact|inquir|enquir", page.page_url, re.I) for page in pages)
    contact_link = any(re.search(r"contact|inquir|enquir|get in touch", link.get("href", "") + " " + link.get("text", ""), re.I) for link in links)
    from .parsing import is_external_booking_link
    booking_links = [link for link in links if re.search(r"\b(?:book(?:\s+now)?|booking|appointments?|reservations?|reserve|order\s+online|online\s+ordering)\b", link.get("href", "") + " " + link.get("text", ""), re.I)]
    external_booking = [link for link in booking_links if is_external_booking_link(link, root_url)]
    forms = [form for page in pages for form in page.forms]
    dynamic_shell = bool(pages) and all(likely_client_rendered(page) for page in pages)
    missing_status = UNKNOWN if dynamic_shell else OBSERVED_ABSENT
    findings = [make_finding(
        "capability.contact_page.detected" if contact_page or contact_link else "capability.contact_page.unknown" if dynamic_shell else "capability.contact_page.not_detected",
        "Contact page or contact link observed" if contact_page or contact_link else "Contact page not observable in static HTML" if dynamic_shell else "Contact page not detected in inspected pages",
        "A contact-oriented page or link was observed." if contact_page or contact_link else "The initial HTML did not expose a contact page or link; client-side rendering may supply it." if dynamic_shell else "No contact-oriented page or link appeared in the inspected scope.",
        category="conversion_capabilities", status=OBSERVED_PRESENT if contact_page or contact_link else missing_status,
        confidence="high", source_url=pages[0].page_url if pages else None,
        limitations="The page appears to rely on client-side rendering; only the initial HTML was parsed." if dynamic_shell else "The site map is bounded to the homepage and up to four relevant same-site pages.",
    )]
    if forms:
        findings.append(make_finding("capability.form.detected", "HTML form observed", f"{len(forms)} HTML form(s) were present on inspected pages.", category="conversion_capabilities", status=OBSERVED_PRESENT, source_url=pages[0].page_url, values={"form_count": len(forms)}, limitations="A form is not evidence of appointment booking, successful submission or a working backend."))
    else:
        findings.append(make_finding("capability.form.unknown" if dynamic_shell else "capability.form.not_detected", "HTML form not observable in static HTML" if dynamic_shell else "HTML form not detected in inspected pages", "The initial HTML did not expose a form; client-side rendering may supply it." if dynamic_shell else "No HTML form was observed in the inspected pages.", category="conversion_capabilities", status=missing_status, severity="info", confidence="low" if dynamic_shell else "high", source_url=pages[0].page_url if pages else None, limitations="The page appears to rely on client-side rendering; only forms in the initial HTML were parsed." if dynamic_shell else "A form may be embedded dynamically or on a page outside the inspected scope."))
    if booking_links:
        findings.append(make_finding("capability.booking_link.detected", "Booking or reservation link observed", f"{len(booking_links)} booking-oriented link(s) were observed.", category="conversion_capabilities", status=OBSERVED_PRESENT, source_url=pages[0].page_url if pages else None, values={"booking_link_count": len(booking_links), "external_link_count": len(external_booking)}, limitations="Links are recorded as capabilities; external booking services are not crawled and links are not submitted."))
    elif pages:
        findings.append(make_finding("capability.booking_link.unknown" if dynamic_shell else "capability.booking_link.not_detected", "Booking link not observable in static HTML" if dynamic_shell else "Booking link not detected in inspected pages", "The initial HTML did not expose a booking link; client-side rendering may supply it." if dynamic_shell else "No booking-oriented link was observed in the inspected scope.", category="conversion_capabilities", status=missing_status, severity="info", confidence="low" if dynamic_shell else "medium", source_url=pages[0].page_url, limitations="The page appears to rely on client-side rendering; this does not establish business need or the presence of capabilities outside the inspected static markup." if dynamic_shell else "This does not establish that the business needs online booking or that no booking system exists outside the inspected pages."))
    if re.search(r"restaurant|cafe|food|dining", business_category, re.I) and pages:
        menu_observed = "menu" in lower or "order online" in lower or "ordering" in lower
        findings.append(make_finding("capability.menu.detected" if menu_observed else "capability.menu.unknown" if dynamic_shell else "capability.menu.not_detected", "Menu or ordering capability observed" if menu_observed else "Menu or ordering not observable in static HTML" if dynamic_shell else "Menu or ordering link not detected in inspected pages", "A menu or online ordering indicator was observed." if menu_observed else "The initial HTML did not expose a menu or ordering indicator; client-side rendering may supply it." if dynamic_shell else "No menu or online ordering indicator was found in the inspected scope.", category="conversion_capabilities", status=OBSERVED_PRESENT if menu_observed else missing_status, severity="info", confidence="medium" if menu_observed else "low" if dynamic_shell else "medium", source_url=pages[0].page_url, limitations="The page appears to rely on client-side rendering; dynamic controls are not tested." if dynamic_shell else "Visible links and text only; dynamic controls are not tested."))
    contacts = []
    for page in pages:
        for link in page.links:
            href = link.get("href", "")
            email = general_mailto(href)
            phone = phone_from_tel(href)
            platform = social_platform(href)
            if email:
                contacts.append({"contact_type": "business_email", "value": email, "normalized_value": email, "source_url": page.page_url, "published": True, "deliverability_verified": False, "method": "public_mailto_link"})
            if phone:
                contacts.append({"contact_type": "business_phone", "value": phone[1], "normalized_value": phone[0], "source_url": page.page_url, "published": True, "method": "public_tel_link"})
            if platform:
                contacts.append({"contact_type": "social_profile", "value": href, "normalized_value": href.rstrip("/"), "source_url": page.page_url, "published": True, "platform": platform, "method": "public_link"})
            if re.search(r"(?:wa\.me/|api\.whatsapp\.com/send|whatsapp\.com/)", href, re.I):
                contacts.append({"contact_type": "business_messaging", "value": href, "normalized_value": href.rstrip("/"), "source_url": page.page_url, "published": True, "platform": "whatsapp", "method": "public_link"})
        for text in page.text_fragments[:500]:
            for match in re.findall(r"(?i)[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,63}", text):
                email = general_email(match)
                if email:
                    contacts.append({"contact_type": "business_email", "value": email, "normalized_value": email, "source_url": page.page_url, "published": True, "deliverability_verified": False, "method": "public_page_text"})
        for record in jsonld_business_records(page):
            phone = phone_from_tel("tel:" + str(record.get("telephone", "")))
            if phone:
                contacts.append({"contact_type": "business_phone", "value": phone[1], "normalized_value": phone[0], "source_url": page.page_url, "published": True, "method": "public_business_structured_data"})
    deduplicated = {}
    for item in contacts:
        key = (item["contact_type"], item["normalized_value"])
        deduplicated.setdefault(key, item)
    return findings, list(deduplicated.values())


def analyze_technologies(pages: list[PageObservations]) -> list[dict[str, Any]]:
    found: dict[str, dict[str, Any]] = {}
    indicators = {
        "WordPress": (re.compile(r"wp-content|wp-includes|wordpress", re.I), "high"),
        "Shopify": (re.compile(r"cdn\.shopify\.com|shopify\.com/s/files", re.I), "high"),
        "Wix": (re.compile(r"wixstatic\.com|wix\.com/site|wixsite\.com", re.I), "high"),
        "Squarespace": (re.compile(r"static1\.squarespace\.com|squarespace\.com/universal", re.I), "high"),
        "Webflow": (re.compile(r"webflow\.com|website-files\.com", re.I), "high"),
        "Drupal": (re.compile(r"/sites/default/files/|drupalsettings", re.I), "medium"),
        "Next.js": (re.compile(r"/_next/static/|__next_data__", re.I), "high"),
    }
    for page in pages:
        evidence = " ".join([*page.scripts, *page.styles, *page.text_fragments[:100]])
        for name, (pattern, confidence) in indicators.items():
            match = pattern.search(evidence)
            if match:
                found.setdefault(name, {"confidence": confidence, "evidence": match.group(0)[:200], "source_url": page.page_url})
    if not found:
        return [make_finding("technology.unknown", "Technology not identified", "No supported technology signature was observed in the inspected HTML references.", category="technology", status=UNKNOWN, confidence="low", source_url=pages[0].page_url if pages else None, limitations="Unknown does not mean absent; some platforms do not expose stable public markers and external assets were not fetched.")]
    return [make_finding(
        f"technology.{re.sub(r'[^a-z0-9]+', '_', name.casefold()).strip('_')}.detected",
        f"{name} signature observed", f"Public HTML contained the recorded {name} indicator.",
        category="technology", status=OBSERVED_PRESENT, confidence=record["confidence"], source_url=record["source_url"],
        values={"technology": name, "supporting_indicator": record["evidence"]},
        limitations="Technology signatures are based on public markup and do not identify software versions or quality.",
    ) for name, record in sorted(found.items())]
