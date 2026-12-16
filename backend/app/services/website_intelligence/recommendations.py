"""Explainable service suggestions supported by persisted findings."""

from __future__ import annotations

from typing import Any


def build_recommendations(
    findings: list[dict[str, Any]],
    *,
    identity_verified: bool,
    category: str | None,
) -> list[dict[str, Any]]:
    if not identity_verified:
        return []
    category_text = (category or "").casefold()
    service_rules = (
        (
            {"mobile.fixed_width_css.indicator", "mobile.viewport_meta.missing"},
            "mobile_optimization",
            "Review the observed mobile-layout indicators. Static HTML cannot confirm rendered overflow or usability.",
            "medium",
        ),
        (
            {"seo.meta_description.missing", "seo.title.missing", "seo.multiple_h1.detected", "seo.robots_directive.noindex"},
            "technical_seo",
            "Review the specific technical SEO markup observed on the inspected pages; no ranking or traffic data was measured.",
            "medium",
        ),
        (
            {"capability.booking_link.not_detected"},
            "booking_system_integration",
            "Discuss whether online scheduling is useful for this business. No booking link appeared on the inspected pages; business need was not established.",
            "low",
        ),
        (
            {"capability.contact_page.not_detected", "capability.form.not_detected"},
            "contact_inquiry_improvements",
            "Review the inquiry path because no contact page or HTML form was observed within the inspected scope.",
            "low",
        ),
        (
            {"performance.html_document.large", "performance.html_response.slow"},
            "website_performance_optimization",
            "Review the recorded HTML transfer measurement under repeatable conditions; it is not a field performance or user-impact measurement.",
            "low",
        ),
        (
            {"availability.https.not_available"},
            "website_maintenance",
            "Review the observed lack of HTTPS for the public homepage. This audit did not perform a security scan.",
            "medium",
        ),
    )
    recommendations = []
    by_code = {item.get("finding_code"): item for item in findings}
    for codes, service, base_rationale, confidence in service_rules:
        if service == "booking_system_integration" and not any(word in category_text for word in ("dentist", "dental", "medical", "clinic")):
            continue
        if service == "contact_inquiry_improvements":
            matching = [
                by_code[code]
                for code in ("capability.contact_page.not_detected", "capability.form.not_detected")
                if code in by_code
            ]
            if len(matching) != 2:
                continue
        else:
            matching = [
                item for item in findings
                if item.get("finding_code") in codes
                and item.get("observation_status") in {"observed_absent", "observed_present"}
                and (item.get("finding_code") != "seo.robots_directive.noindex" or "noindex" in str((item.get("measurement_values") or {}).get("robots_directive", "")).casefold())
            ]
        # Keep only a recommendation whose evidence is an observed issue or a
        # scoped absence; never derive an opportunity from unknown information.
        if not matching:
            continue
        recommendations.append({
            "service_category": service,
            "rationale": base_rationale,
            "evidence_finding_codes": sorted({item["finding_code"] for item in matching}),
            "evidence_confidence": confidence,
            "inspection_limitations": sorted({item.get("scope_limitations") for item in matching if item.get("scope_limitations")}),
        })
    return recommendations
