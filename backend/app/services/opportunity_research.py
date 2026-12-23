"""Deterministic research guidance, deliberately separate from qualification."""
from __future__ import annotations

from typing import Any, Iterable

from app.services.website_intelligence.recommendations import BOOKING, FOOD, SERVICES


RESEARCH_PRIORITY_VERSION = "research-priority-v1"
_RESEARCH_FOOD = FOOD | {"coffee_shop"}  # Overture's supported cafes filter includes this taxonomy term.

# Only the existing service catalog's explicit category-specific signals are
# used. For other services all supported categories remain eligible; category
# membership is not treated as evidence of need.
SERVICE_RESEARCH_GUIDANCE: dict[str, dict[str, Any]] = {
    "new_website_development": {
        "categories": "All supported categories; category is not evidence of website need.",
        "signals": ["verified business identity", "independent evidence of current official website association or absence"],
        "required_evidence": ["current business identity and operating status", "independent evidence that no official website is associated before considering absence"],
        "missing_information": ["official website association", "current operating status", "owner-confirmed service requirement"],
        "contradictions": ["a provider URL alongside a claimed website absence", "a later official-site finding that conflicts with an earlier absence claim"],
        "next_action": "Use a permitted owner-supervised local lookup to verify identity and any official website; a missing index URL does not establish website absence or demand.",
        "qualification": "qualification-v2 has no automatic qualified outcome for this service; a missing provider URL never qualifies a business.",
    },
    "website_redesign": {
        "categories": "All supported categories; current site evidence is required.",
        "signals": ["verified official website", "current, scoped usability or technical observations"],
        "required_evidence": ["current official-site association", "specific current observations and their scope"],
        "missing_information": ["official-site verification", "rendered behavior and the business's intended changes"],
        "contradictions": ["conflicting website identity or current-site claims", "healthy findings that conflict with a proposed defect"],
        "next_action": "Verify the official site, then review current pages and customer journeys using the existing bounded research workflow.",
        "qualification": "qualification-v2 keeps this service in research-needed status; no redesign qualification is inferred from an unavailable site.",
    },
    "mobile_optimization": {
        "categories": "All supported categories; mobile observations are required.",
        "signals": ["verified official website", "mobile layout and inquiry-control observations"],
        "required_evidence": ["current official-site association", "scoped mobile viewport observations"],
        "missing_information": ["rendered layout", "overflow, touch targets, and customer journey behavior"],
        "contradictions": ["static markup observations that conflict with rendered mobile behavior"],
        "next_action": "Verify the official site and review its mobile layout and inquiry controls; preserve the scope of static checks.",
        "qualification": "qualification-v2 can return promising after scoped mobile observations; it does not qualify from provider fields alone and keeps the configured minimum evidence floor.",
    },
    "website_performance_optimization": {
        "categories": "All supported categories; bounded performance measurements are required.",
        "signals": ["verified official website", "repeat response and customer-journey measurements"],
        "required_evidence": ["current official-site association", "repeatable measurements with time and scope"],
        "missing_information": ["subresource transfer", "real-user performance and representative network conditions"],
        "contradictions": ["inconsistent repeat measurements", "a single slow response that does not recur"],
        "next_action": "Review any existing bounded measurement; do not treat a single request or inaccessible site as a performance finding.",
        "qualification": "qualification-v2 can return promising after scoped performance observations; it does not qualify from provider fields alone and keeps the configured minimum evidence floor.",
    },
    "technical_seo": {
        "categories": "All supported categories; observed page markup is required.",
        "signals": ["verified official website", "scoped title, description, or directive observations"],
        "required_evidence": ["current official-site association", "specific page-level markup observation"],
        "missing_information": ["search indexing, traffic, ranking, and script-rendered behavior"],
        "contradictions": ["script-rendered metadata that differs from static markup", "intentional directives mistaken for defects"],
        "next_action": "Review a specific current page observation and its limitations before proposing a change.",
        "qualification": "qualification-v2 may qualify only with its existing fresh, identity-corroborated high-confidence homepage-title rule and configured evidence floor; other findings remain research or promising states.",
    },
    "booking_system_integration": {
        "categories": "The existing booking category set (health, dental, beauty, hair, physiotherapy, and veterinary); this is a relevance cue only.",
        "signals": ["verified business and official site", "appointment workflow", "existing booking capability and alternatives"],
        "required_evidence": ["current identity and site association", "evidence about the customer appointment journey"],
        "missing_information": ["other pages, embedded tools, third-party booking, and the business's current process"],
        "contradictions": ["telephone-only evidence that conflicts with an online booking path", "a missing link in limited pages that may exist elsewhere"],
        "next_action": "Verify the official site and inspect the appointment journey; category membership does not establish demand for integration.",
        "qualification": "qualification-v2 may qualify only after its existing evidence-linked owner assessment rules for booking; an existing booking capability is low-opportunity, not need, and channel data is not consent.",
    },
    "contact_inquiry_improvements": {
        "categories": "All supported categories; inquiry-journey evidence is required.",
        "signals": ["verified official site", "observed inquiry routes and customer journey"],
        "required_evidence": ["current official-site association", "scoped review of inquiry routes"],
        "missing_information": ["embedded controls, uninspected pages, offline channels, and consent"],
        "contradictions": ["no channel found in limited pages while other channels are known"],
        "next_action": "Review the permitted inquiry journey and distinguish a published channel from permission to contact.",
        "qualification": "qualification-v2 may qualify only after its existing evidence-linked owner assessment rules for contact-inquiry improvements; a published channel is not marketing consent.",
    },
    "online_ordering": {
        "categories": "Food businesses, including the supported Overture coffee_shop taxonomy under cafes; category is a relevance cue only.",
        "signals": ["verified business and official site", "current ordering path and existing capabilities"],
        "required_evidence": ["current identity and site association", "evidence about the customer ordering journey"],
        "missing_information": ["other pages, embedded tools, third-party ordering, and the business's current process"],
        "contradictions": ["telephone-order evidence that conflicts with an online path", "a missing link in limited pages that may exist elsewhere"],
        "next_action": "Verify the official site and inspect its ordering journey; food-category membership does not establish need.",
        "qualification": "qualification-v2 may qualify only after its existing evidence-linked owner assessment rules for online ordering; an existing order path is low-opportunity, and channel data is not consent.",
    },
    "website_maintenance": {
        "categories": "All supported categories; current site and maintenance evidence are required.",
        "signals": ["verified official website", "specific current availability, security, or maintenance observations"],
        "required_evidence": ["current site association", "specific observations and their scope", "owner-confirmed maintenance requirement"],
        "missing_information": ["alternate official URLs, intended configuration, and maintenance arrangements"],
        "contradictions": ["an insecure candidate URL where an HTTPS official URL also exists", "temporary access failure mistaken for a persistent defect"],
        "next_action": "Verify the official destination and inspect any existing bounded findings; an access failure alone is not a maintenance need.",
        "qualification": "qualification-v2 may qualify only with its existing fresh, identity-corroborated observed HTTP-homepage rule and configured evidence floor; an access failure is not a finding.",
    },
}

_PRIORITY_ORDER = {
    "Ready for further research": 0,
    "Additional evidence needed": 1,
    "Limited research information": 2,
    "Not relevant to selected service": 3,
}
_OPERATION_ORDER = {"open": 0, "unknown": 1, "temporarily_closed": 2}
_WEBSITE_ORDER = {"verified": 0, "candidate": 1, "unavailable": 2}
_FRESHNESS_ORDER = {"fresh": 0, "unavailable": 1, "stale": 2, "failed": 3}
_DNS_MESSAGES = {
    "dns_failure": "The hostname returned no address during this check; this does not establish that the business has no website or service need.",
    "dns_temporary_failure": "The DNS resolver reported a temporary failure; the site association remains unverified.",
    "dns_timeout": "The bounded DNS lookup timed out; the site association remains unverified.",
    "dns_resolver_failure": "The local DNS resolver could not complete the lookup; this does not establish that the website is absent.",
    "network_connectivity_failure": "The local network could not complete the request; this does not establish a website defect.",
    "connection_failure": "The website connection could not be completed; this does not establish that the website is absent.",
    "request_timeout": "The bounded website request timed out; this does not establish that the website is absent.",
    "tls_handshake_failure": "The secure connection could not be completed; this does not establish website absence.",
    "robots_disallowed": "The site's access policy disallowed the check; no restricted content was inspected.",
    "access_forbidden": "The site denied the request; no restricted content was inspected.",
    "rate_limited": "The site limited the request; no further automatic attempt is suggested.",
}


def _terms(values: Iterable[Any] | None) -> set[str]:
    return {
        str(value).strip().casefold().replace(" ", "_")
        for value in (values or ())
        if isinstance(value, str) and value.strip()
    }


def _service_relevance(service: str, category_values: Iterable[Any] | None) -> tuple[str, str | None]:
    terms = _terms(category_values)
    if not terms:
        return "uncertain", None
    applicable = BOOKING if service == "booking_system_integration" else _RESEARCH_FOOD if service == "online_ordering" else None
    if applicable is not None and not terms.intersection(applicable):
        return "not_relevant", "The recorded business category is outside this service's existing category-specific guidance."
    return "relevant", None


def assess_research_candidate(
    service: str,
    *,
    categories: Iterable[Any] | None = None,
    website_url: str | None = None,
    website_association_status: str | None = None,
    operating_status: str | None = None,
    audit_status: str | None = None,
    audit_error_code: str | None = None,
    audit_freshness: str | None = None,
    identity_status: str | None = None,
    identity_current: bool = False,
    investigation_status: str | None = None,
) -> dict[str, Any]:
    """Describe research readiness without scoring or changing qualification."""
    if service not in SERVICE_RESEARCH_GUIDANCE:
        raise ValueError("unsupported_research_service")

    category_values = [categories] if isinstance(categories, str) else list(categories or ())
    relevance, relevance_reason = _service_relevance(service, category_values)
    operation = operating_status if operating_status in _OPERATION_ORDER else "unknown"
    verified_site = bool(
        website_url
        and (website_association_status == "verified_official"
             or (identity_current and identity_status == "verified_official" and audit_freshness == "fresh"))
    )
    site_state = "verified" if verified_site else "candidate" if website_url else "unavailable"
    freshness = audit_freshness if audit_freshness in {"fresh", "stale"} else "unavailable"
    failure_message = _DNS_MESSAGES.get(audit_error_code or "")
    audit_failed = audit_status in {"failed", "cancelled"} or bool(failure_message)
    if audit_failed:
        freshness = "failed"
    conflict = investigation_status == "contradicted"

    evidence: list[str] = []
    missing: list[str] = []
    contradictions: list[str] = []
    if category_values:
        evidence.append("The business matched the selected provider category filter.")
    if operation == "open":
        evidence.append("The local index records the business as open; this source status may need current confirmation.")
    elif operation == "temporarily_closed":
        evidence.append("The local index records temporary closure; current operating status needs confirmation.")
        missing.append("Confirm current operating status through permitted, non-contact evidence.")
    else:
        missing.append("Current operating status is unknown in the local index.")

    if verified_site:
        evidence.append("A current verified official website association is available.")
    elif website_url:
        evidence.append("A provider-supplied website candidate is available; its official association is not verified.")
        missing.append("Verify business identity and the candidate website's official association.")
    else:
        missing.append("No website URL is listed in this index record; this does not establish that no official website exists.")

    if freshness == "fresh" and audit_status in {"completed", "partial"}:
        evidence.append("A recent website review is available." if audit_status == "completed"
                        else "A recent partial website review is available; some evidence remains uninspected.")
        if audit_status == "partial":
            missing.append("Review the uninspected scope before relying on the website findings.")
    elif freshness == "stale":
        missing.append("Existing website evidence is stale and needs a current permitted review.")
    elif audit_failed:
        missing.append(failure_message or "The earlier website check did not complete; its failure does not prove a website defect or absence.")
    elif website_url and not verified_site:
        missing.append("No current, identity-verified website review is available.")

    if conflict:
        contradictions.append("The latest saved website investigation is marked as contradicted and needs review.")
        missing.append("Resolve the conflicting website evidence before drawing a service conclusion.")

    if relevance == "not_relevant":
        label = "Not relevant to selected service"
        reason = relevance_reason or "The existing category guidance does not support this service for the recorded category."
        next_action = "Choose a service whose existing category guidance includes this business, or review the category evidence."
    elif conflict or operation != "open" or (website_url and not verified_site) or freshness in {"stale", "failed"} or audit_status == "partial":
        label = "Additional evidence needed"
        reason = "The business is a research candidate, but identity, current status, website association, or evidence scope remains uncertain."
        next_action = SERVICE_RESEARCH_GUIDANCE[service]["next_action"]
    elif not website_url:
        label = "Limited research information"
        reason = "The record has limited website research information; a missing URL is not evidence of website absence or service demand."
        next_action = SERVICE_RESEARCH_GUIDANCE[service]["next_action"]
    else:
        label = "Ready for further research"
        reason = "The current record supports a bounded next research step; this is not qualification or evidence of buying intent."
        next_action = SERVICE_RESEARCH_GUIDANCE[service]["next_action"]

    if not evidence and relevance == "uncertain":
        evidence.append("The provider record does not contain enough category evidence to assess service relevance.")
    return {
        "label": label,
        "reason": reason,
        "service_relevance": relevance,
        "evidence_quality": "verified current" if verified_site and freshness == "fresh" else
                            "provider record only" if website_url or operation != "unknown" else "limited",
        "evidence_freshness": "fresh" if freshness == "fresh" else "stale" if freshness == "stale" else "unavailable",
        "available_evidence": evidence,
        "missing_information": list(dict.fromkeys(missing)),
        "contradictions": contradictions,
        "next_action": next_action,
        "qualification_note": SERVICE_RESEARCH_GUIDANCE[service]["qualification"],
        "audit_failure_explanation": failure_message,
        "version": RESEARCH_PRIORITY_VERSION,
    }


def research_sort_key(candidate: dict[str, Any], service: str) -> tuple[Any, ...]:
    """Stable operational ordering; the ordinal values are never user-facing scores."""
    assessment = assess_research_candidate(
        service,
        categories=[candidate.get("primary_category"), *(candidate.get("secondary_categories") or []),
                    *(candidate.get("place_types") or [])],
        website_url=candidate.get("website"),
        website_association_status=candidate.get("website_association_status"),
        operating_status=candidate.get("operating_status"),
    )
    freshness = candidate.get("evidence_freshness") or "unavailable"
    return (
        _PRIORITY_ORDER[assessment["label"]],
        _OPERATION_ORDER.get(candidate.get("operating_status"), 1),
        _WEBSITE_ORDER["verified" if candidate.get("website_association_status") == "verified_official" else
                       "candidate" if candidate.get("website") else "unavailable"],
        _FRESHNESS_ORDER.get(freshness, 1),
        str(candidate.get("external_provider_id") or ""),
    )


def prioritize_before_limit(candidates: list[dict[str, Any]], service: str, limit: int) -> list[dict[str, Any]]:
    """Rank the fully evaluated bounded candidate set before applying the UI cap."""
    if service not in SERVICES:
        raise ValueError("unsupported_research_service")
    return sorted(candidates, key=lambda candidate: research_sort_key(candidate, service))[:max(1, int(limit))]
