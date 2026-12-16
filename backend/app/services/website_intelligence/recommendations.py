"""Conservative static recommendations. Rules never infer demand or commercial impact."""
from __future__ import annotations

from typing import Any

SUPPORTED = "evidence_supported"
POTENTIAL = "requires_verification"
MINOR = "minor_improvement"
INSUFFICIENT = "insufficient_evidence"
NA = "not_applicable"
EMITTED = frozenset({SUPPORTED, POTENTIAL, MINOR})
SERVICES = (
    "new_website_development", "website_redesign", "mobile_optimization",
    "website_performance_optimization", "technical_seo", "booking_system_integration",
    "contact_inquiry_improvements", "online_ordering", "website_maintenance",
)
BOOKING = {"dentists", "dentist", "dental_clinic", "medical_clinic", "clinic", "beauty_salon",
           "beauty_salons", "physiotherapist", "hair_salon", "veterinarian"}
FOOD = {"restaurant", "restaurants", "cafe", "cafes", "takeaway", "pizzeria", "fast_food_restaurant"}


def evaluate_services(
    findings: list[dict[str, Any]], *, identity_verified: bool, category: str | None,
    complete: bool = True, provider_phone: bool = False, homepage: str | None = None,
) -> list[dict[str, Any]]:
    """Return one decision per service. Suppressions are available for evaluation only."""
    niche = (category or "").strip().casefold().replace(" ", "_")
    decisions = {service: {"service_category": service, "classification": INSUFFICIENT}
                 for service in SERVICES}
    for service, applicable in (("booking_system_integration", niche in BOOKING), ("online_ordering", niche in FOOD)):
        if not applicable:
            decisions[service]["classification"] = NA
    if not identity_verified or not complete:
        return list(decisions.values())

    def evidence(code, state="observed_present"):
        return [i for i, f in enumerate(findings)
                if f.get("finding_code") == code and f.get("observation_status") == state and f.get("source_url")]

    def missing(code):
        return evidence(code, "observed_absent")

    def suggest(service, grade, refs, observation, rationale, unknown, confidence):
        if not refs or decisions[service]["classification"] == NA:
            return
        rows = [findings[i] for i in refs]
        if any(f.get("evidence_confidence") == "low" for f in rows):
            confidence = "low"
        elif confidence == "high" and any(f.get("evidence_confidence") != "high" for f in rows):
            confidence = "medium"
        decisions[service].update(
            classification=grade, observation=observation, rationale=rationale, evidence_confidence=confidence,
            evidence_indices=refs, evidence_finding_codes=sorted({f["finding_code"] for f in rows}),
            inspection_limitations=[unknown], human_verification_required=True,
        )

    mobile = missing("mobile.viewport_meta.missing") + evidence("mobile.fixed_width_css.indicator")
    if mobile:
        signals = []
        if missing("mobile.viewport_meta.missing"):
            signals.append("a missing viewport directive")
        if evidence("mobile.fixed_width_css.indicator"):
            signals.append("a fixed pixel width")
        suggest("mobile_optimization", POTENTIAL, mobile, "Inspected HTML includes " + " and ".join(signals) + ".",
                "Check whether the main inquiry controls fit a narrow screen before proposing layout changes.",
                "Rendered layout, overflow and touch targets were not measured.", "medium")

    large = [i for i in evidence("performance.html_document.large")
             if (findings[i].get("measurement_values") or {}).get("response_bytes", 0) >= 200_000]
    slow = [i for i in evidence("performance.html_response.slow")
            if (findings[i].get("measurement_values") or {}).get("response_time_ms", 0) >= 2500]
    if large or slow:
        measures = []
        if large:
            measures.append(f"largest HTML body {max(findings[i]['measurement_values']['response_bytes'] for i in large):,} bytes")
        if slow:
            measures.append(f"longest response {max(findings[i]['measurement_values']['response_time_ms'] for i in slow):,} ms")
        suggest("website_performance_optimization", POTENTIAL, large + slow,
                "Local HTTP sample · " + " · ".join(measures) + ".",
                "Repeat the measurement on the customer journey before deciding whether to reduce page weight or latency.",
                "The sample excludes subresources and real user timings. Network conditions can change.", "low")

    titles = missing("seo.title.missing")
    descriptions = missing("seo.meta_description.missing")
    main_title = [i for i in titles if homepage and findings[i]["source_url"] == homepage
                  and (findings[i].get("measurement_values") or {}).get("head_present") is True
                  and findings[i].get("evidence_confidence") == "high"]
    if main_title:
        suggest("technical_seo", SUPPORTED, main_title, "The homepage head has no nonempty document title.",
                "Add a descriptive title so visitors can identify the business in browser tabs and bookmarks.",
                "Confirm the intended wording and check whether scripts set a title. Search results were not measured.", "high")
    elif titles or descriptions:
        labels = (["document titles"] if titles else []) + (["meta descriptions"] if descriptions else [])
        suggest("technical_seo", MINOR, titles + descriptions,
                "Selected pages lack " + " or ".join(labels) + ".",
                "Review the linked pages and add useful metadata where visitors need a clearer description.",
                "The audit measured markup only. Indexing, traffic and rankings are unknown.", "medium")
    elif evidence("seo.robots_directive.noindex"):
        suggest("technical_seo", POTENTIAL, evidence("seo.robots_directive.noindex"),
                "An inspected page declares noindex.", "Ask whether that page should be discoverable before changing its directive.",
                "The directive may be intentional. Actual indexing is unknown.", "low")

    def phone_journey(service, feature, instruction, reason):
        if evidence(f"capability.{feature}.detected"):
            decisions[service]["classification"] = NA
            return
        calls = evidence(f"capability.{instruction}.detected")
        absent = missing(f"capability.{feature}.not_detected")
        if calls and absent:
            action = "booking" if feature == "booking_link" else "ordering"
            suggest(service, POTENTIAL, calls + absent,
                    f"Pages describe telephone {action}. No online {action} link appeared in the inspected scope.",
                    reason, "Other pages, embedded widgets and third-party channels may already serve this need.", "low")

    phone_journey("booking_system_integration", "booking_link", "phone_booking",
                  "Ask whether customers need a scheduling option outside telephone hours.")
    phone_journey("online_ordering", "order_link", "phone_order",
                  "Check whether customers would benefit from a digital order path alongside phone orders.")

    contact_keys = ("contact_page", "form", "direct_channel")
    no_contact = [missing(f"capability.{key}.not_detected") for key in contact_keys]
    if provider_phone or any(evidence(f"capability.{key}.detected") for key in contact_keys):
        decisions["contact_inquiry_improvements"]["classification"] = NA
    elif all(no_contact):
        suggest("contact_inquiry_improvements", POTENTIAL, [i for group in no_contact for i in group],
                "No contact page, form or direct channel was identified in the inspected pages.",
                "Check how a visitor can make an inquiry before proposing a clearer contact path.",
                "Uninspected content, embedded controls and offline channels may provide other options.", "low")

    landed = [i for i in evidence("availability.http_landing") if homepage and homepage.startswith("http://")
              and findings[i]["source_url"] == homepage and findings[i].get("measurement_values", {}).get("tls_used") is False]
    if landed:
        suggest("website_maintenance", SUPPORTED, landed, "The inspected link delivered the homepage over HTTP.",
                "Review the published entry URL and its redirect so visitors reach a secure connection.",
                "HTTPS may already be available at another URL. Confirm the intended destination with the owner.", "high")

    return list(decisions.values())


def build_recommendations(findings: list[dict[str, Any]], **context) -> list[dict[str, Any]]:
    return [d for d in evaluate_services(findings, **context) if d["classification"] in EMITTED]
