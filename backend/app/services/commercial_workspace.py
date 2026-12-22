"""Deterministic, evidence-linked commercial planning helpers.

This module reuses the existing website recommendation rules. Project templates
are editable starting points; they do not assert client need, demand, or budget.
"""
from __future__ import annotations

from copy import deepcopy
from datetime import datetime, timedelta, timezone
from decimal import Decimal, ROUND_HALF_UP
import hashlib
import json
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

from app.services.qualification import AUDIT_FRESH_DAYS
from app.services.website_intelligence.recommendations import NA, POTENTIAL, SERVICES, SUPPORTED, evaluate_services


SERVICE_LABELS = {
    "new_website_development": "New website development",
    "website_redesign": "Website redesign",
    "mobile_optimization": "Mobile optimization",
    "website_performance_optimization": "Website performance optimization",
    "technical_seo": "Technical SEO",
    "booking_system_integration": "Booking system integration",
    "contact_inquiry_improvements": "Contact and inquiry improvements",
    "online_ordering": "Online ordering",
    "website_maintenance": "Website maintenance",
}


def _template(objectives, requirements, deliverables, milestones, assumptions, confirmations, exclusions):
    return {
        "objectives": objectives,
        "requirements": requirements,
        "deliverables": deliverables,
        "milestones": [{"title": title, "description": description, "duration": ""}
                       for title, description in milestones],
        "estimates": [],
        "assumptions": assumptions,
        "dependencies": [],
        "client_confirmations": confirmations,
        "out_of_scope": exclusions,
        "internal_notes": "",
    }


SERVICE_CATALOG: dict[str, dict[str, Any]] = {
    "new_website_development": {
        "label": SERVICE_LABELS["new_website_development"],
        "category_scope": "May be investigated for any supported category; website need and current site status must be verified independently.",
        "verification_steps": ["Confirm the business identity and official website status.", "Ask what outcome a new site should support.", "Confirm content, domain, hosting, accessibility, and maintenance responsibilities."],
        "possible_deliverables": ["Discovery notes and approved site map", "Responsive page designs and implementation", "Content and accessibility review", "Launch and handover checklist"],
        "finding_codes": [],
        "template": _template(
            ["Define the intended audience and goals before any build is proposed."],
            ["Confirm approved content, brand assets, domain, hosting, and required integrations."],
            ["Possible information architecture", "Possible responsive page implementation", "Possible content migration and launch checklist"],
            [("Discovery", "Confirm the current site situation and project goals."), ("Design and build", "Review scope and design before implementation."), ("Review and handover", "Verify approved requirements and hand over access." )],
            ["The business has not yet confirmed that a new website is required."],
            ["Official site status", "Business goals and required pages", "Who supplies content and approves the work"],
            ["Domain or hosting purchase unless separately agreed", "Unapproved copywriting or photography"],
        ),
    },
    "website_redesign": {
        "label": SERVICE_LABELS["website_redesign"],
        "category_scope": "May be investigated for any supported category; specific current usability or technical observations are required.",
        "verification_steps": ["Verify the official site association.", "Review the current customer journey and intended changes.", "Check whether observed issues are reproducible and in scope."],
        "possible_deliverables": ["Current-state review", "Approved design and content updates", "Responsive implementation", "Acceptance checklist"],
        "finding_codes": [],
        "template": _template(
            ["Identify and agree on specific improvements before redesign work."],
            ["Confirm the current official site, priority journeys, content, and approval process."],
            ["Possible journey review", "Possible revised page designs", "Possible implementation of agreed changes"],
            [("Current-state review", "Document scoped findings and open questions."), ("Design review", "Approve changes before implementation."), ("Acceptance", "Review the agreed pages and handover." )],
            ["A redesign need has not been established by category or appearance alone."],
            ["Official website", "Priority visitor journeys", "Required integrations and approvals"],
            ["Unrequested rebranding", "Content or platform migration not agreed in scope"],
        ),
    },
    "mobile_optimization": {
        "label": SERVICE_LABELS["mobile_optimization"],
        "category_scope": "May be investigated for any supported category; static markup signals require rendered review.",
        "verification_steps": ["Verify the official site.", "Review the relevant pages at agreed viewport sizes.", "Check layout overflow, touch targets, and inquiry controls."],
        "possible_deliverables": ["Responsive layout adjustments", "Touch-target and form improvements", "Viewport test notes"],
        "finding_codes": ["mobile.viewport_meta.missing", "mobile.fixed_width_css.indicator", "mobile.viewport_meta.present"],
        "template": _template(
            ["Review mobile layouts and agreed visitor actions."],
            ["Confirm target devices, page scope, and acceptance criteria."],
            ["Possible responsive layout corrections", "Possible touch-target and form adjustments", "Viewport verification notes"],
            [("Viewport review", "Inspect agreed pages at target sizes."), ("Adjustments", "Implement only approved changes."), ("Verification", "Review the agreed acceptance cases." )],
            ["Static HTML signals do not establish rendered mobile problems."],
            ["Target page list", "Target devices or viewport sizes", "Priority visitor actions"],
            ["New page design or platform migration unless separately agreed"],
        ),
    },
    "website_performance_optimization": {
        "label": SERVICE_LABELS["website_performance_optimization"],
        "category_scope": "May be investigated for any supported category; repeat measurements on a relevant journey are needed.",
        "verification_steps": ["Verify the official site.", "Repeat bounded response measurements.", "Measure the relevant page journey and disclose network and subresource limits."],
        "possible_deliverables": ["Repeatable baseline measurements", "Agreed asset or request optimizations", "Before-and-after test notes"],
        "finding_codes": ["performance.html_document.large", "performance.html_response.slow"],
        "template": _template(
            ["Establish a repeatable baseline for the agreed customer journey."],
            ["Confirm pages, measurement conditions, hosting access, and acceptable trade-offs."],
            ["Possible baseline report", "Possible asset or request optimization", "Possible post-change measurements"],
            [("Baseline", "Repeat bounded measurements."), ("Optimization", "Implement approved changes."), ("Comparison", "Measure under the same stated conditions." )],
            ["One response measurement does not establish user-perceived performance or business impact."],
            ["Representative pages", "Measurement conditions", "Allowed access and change window"],
            ["Uptime guarantees or infrastructure changes unless separately agreed"],
        ),
    },
    "technical_seo": {
        "label": SERVICE_LABELS["technical_seo"],
        "category_scope": "May be investigated for any supported category; page-level markup does not establish ranking or traffic.",
        "verification_steps": ["Verify the official site.", "Review the exact page-level markup and any intentional directives.", "Confirm required wording and indexing intent."],
        "possible_deliverables": ["Page-level metadata review", "Approved title or description updates", "Technical verification notes"],
        "finding_codes": ["seo.title.missing", "seo.title.present", "seo.meta_description.missing", "seo.meta_description.present", "seo.robots_directive.noindex"],
        "template": _template(
            ["Review scoped technical metadata and indexing intent."],
            ["Confirm page scope, approved wording, and intended indexability."],
            ["Possible metadata inventory", "Possible approved title and description updates", "Possible directive verification"],
            [("Page review", "Review scoped markup and open questions."), ("Approved updates", "Apply only approved metadata changes."), ("Verification", "Check the final page source and directives." )],
            ["Search ranking, indexing, traffic, and demand have not been established by markup alone."],
            ["Target pages", "Approved business wording", "Intended indexing behavior"],
            ["Ranking guarantees, link building, or paid search"],
        ),
    },
    "booking_system_integration": {
        "label": SERVICE_LABELS["booking_system_integration"],
        "category_scope": "Niche match is a relevance cue only; an appointment workflow and existing capabilities must be checked.",
        "verification_steps": ["Confirm whether appointments are offered.", "Inspect current online and offline booking paths.", "Confirm any system, privacy, and operating requirements."],
        "possible_deliverables": ["Booking journey requirements", "Possible scheduling integration", "Possible confirmation and handover checks"],
        "finding_codes": ["capability.booking_link.detected", "capability.booking_link.not_detected", "capability.phone_booking.detected"],
        "template": _template(
            ["Document the appointment workflow before selecting an integration."],
            ["Confirm appointment types, hours, capacity, existing systems, and data-handling needs."],
            ["Possible scheduling integration", "Possible confirmation flow", "Possible staff handover notes"],
            [("Workflow review", "Document appointment rules and existing tools."), ("Integration plan", "Select an approach after requirements are confirmed."), ("Acceptance", "Test agreed scheduling cases." )],
            ["Category membership does not establish that online booking is needed."],
            ["Whether appointments are offered", "Existing booking tools and phone process", "Required operating rules"],
            ["Subscription fees or third-party account costs unless separately agreed"],
        ),
    },
    "contact_inquiry_improvements": {
        "label": SERVICE_LABELS["contact_inquiry_improvements"],
        "category_scope": "May be investigated for any supported category; inspect current inquiry routes and offline alternatives.",
        "verification_steps": ["Review scoped public inquiry routes.", "Confirm whether embedded, offline, or third-party channels are in use.", "Confirm that any proposed change is authorized."],
        "possible_deliverables": ["Inquiry journey review", "Possible form or route improvements", "Possible accessibility and confirmation checks"],
        "finding_codes": ["capability.contact_page.detected", "capability.contact_page.not_detected", "capability.form.detected", "capability.form.not_detected", "capability.direct_channel.detected", "capability.direct_channel.not_detected"],
        "template": _template(
            ["Review how visitors can make an inquiry through the agreed channels."],
            ["Confirm routing, response ownership, privacy notices, and required fields."],
            ["Possible inquiry-flow design", "Possible form or contact-route update", "Possible accessibility and confirmation review"],
            [("Route review", "Document existing public and offline paths."), ("Approved changes", "Implement the agreed inquiry route."), ("Acceptance", "Verify routing without sending test messages." )],
            ["A published channel is not verified as deliverable or consent to marketing."],
            ["Current contact workflow", "Responsible recipient and response process", "Privacy and accessibility requirements"],
            ["Sending inquiries or marketing messages", "SMTP or deliverability testing"],
        ),
    },
    "online_ordering": {
        "label": SERVICE_LABELS["online_ordering"],
        "category_scope": "Food-category relevance is not evidence of ordering need; inspect existing ordering and telephone paths.",
        "verification_steps": ["Confirm whether the business accepts orders.", "Inspect existing online, embedded, third-party, and telephone order paths.", "Confirm menu, fulfillment, payment, and privacy requirements."],
        "possible_deliverables": ["Ordering journey requirements", "Possible menu or ordering integration", "Possible fulfillment test plan"],
        "finding_codes": ["capability.order_link.detected", "capability.order_link.not_detected", "capability.phone_order.detected"],
        "template": _template(
            ["Confirm the ordering workflow before proposing a digital order path."],
            ["Confirm menu ownership, service area, fulfillment, payment provider, and existing order tools."],
            ["Possible menu setup", "Possible order-flow integration", "Possible fulfillment acceptance checklist"],
            [("Workflow review", "Document current channels and fulfillment rules."), ("Plan", "Select a bounded integration after requirements are confirmed."), ("Acceptance", "Test agreed order cases without placing a real order." )],
            ["Restaurant or food category alone does not establish online-ordering demand."],
            ["Whether orders are accepted", "Existing online and telephone channels", "Fulfillment, payment, and privacy requirements"],
            ["Payment processing setup or live orders unless separately authorized"],
        ),
    },
    "website_maintenance": {
        "label": SERVICE_LABELS["website_maintenance"],
        "category_scope": "May be investigated for any supported category; isolated access failures do not establish maintenance need.",
        "verification_steps": ["Verify the official site and current deployment path.", "Review specific, reproducible availability or security observations.", "Confirm current maintenance ownership and response expectations."],
        "possible_deliverables": ["Maintenance inventory", "Agreed update and backup tasks", "Change log and review schedule"],
        "finding_codes": ["availability.http_landing"],
        "template": _template(
            ["Define a limited maintenance responsibility and review cadence if requested."],
            ["Confirm platform, access, backup ownership, response window, and exclusions."],
            ["Possible update checklist", "Possible backup and monitoring review", "Possible change log"],
            [("Access and responsibility review", "Confirm systems and owners."), ("Maintenance plan", "Agree tasks and response window."), ("First review", "Record completed checks and exceptions." )],
            ["A single access failure or HTTP sample does not establish a maintenance contract need."],
            ["Current maintenance owner", "Platforms and approved access", "Backup, response, and incident requirements"],
            ["Uptime guarantees or emergency support unless expressly agreed"],
        ),
    },
}


STATUS_LABELS = {
    "evidence_supported_recommendation": "Evidence-supported recommendation",
    "potential_service_to_investigate": "Potential service to investigate",
    "insufficient_evidence": "Insufficient evidence",
    "conflicting_evidence": "Conflicting evidence",
    "not_applicable": "Not applicable",
}


_CONFLICT_PAIRS = (
    ("mobile_optimization", "mobile.viewport_meta.missing", "mobile.viewport_meta.present"),
    ("technical_seo", "seo.title.missing", "seo.title.present"),
    ("technical_seo", "seo.meta_description.missing", "seo.meta_description.present"),
    ("booking_system_integration", "capability.booking_link.detected", "capability.booking_link.not_detected"),
    ("online_ordering", "capability.order_link.detected", "capability.order_link.not_detected"),
    ("contact_inquiry_improvements", "capability.contact_page.detected", "capability.contact_page.not_detected"),
    ("contact_inquiry_improvements", "capability.form.detected", "capability.form.not_detected"),
    ("contact_inquiry_improvements", "capability.direct_channel.detected", "capability.direct_channel.not_detected"),
)


def _utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value.astimezone(timezone.utc)


def observation_payload(finding: Any, audit: Any) -> dict[str, Any]:
    observed_at = _utc(getattr(finding, "created_at", None)) or _utc(getattr(audit, "completed_at", None))
    return {
        "id": str(finding.id),
        "title": finding.title,
        "observation": finding.observation,
        "observation_status": finding.observation_status,
        "evidence_quality": finding.evidence_confidence,
        "source": "Website inspection",
        "source_url": finding.source_url,
        "observed_at": observed_at.isoformat() if observed_at else None,
        "inspection_method": finding.inspection_method,
        "scope_limitations": finding.scope_limitations,
        "finding_code": finding.finding_code,
    }


def _conflicts(findings: list[Any]) -> dict[str, list[dict[str, Any]]]:
    found: dict[str, list[dict[str, Any]]] = {}
    for service, left_code, right_code in _CONFLICT_PAIRS:
        left = [f for f in findings if f.finding_code == left_code and f.source_url]
        right = [f for f in findings if f.finding_code == right_code and f.source_url]
        pairs = []
        for a in left:
            for b in right:
                if a.source_url == b.source_url:
                    pairs.append({"source_url": a.source_url, "observation_ids": [str(a.id), str(b.id)],
                                  "finding_codes": [left_code, right_code]})
        if pairs:
            found.setdefault(service, []).extend(pairs)
    return found


def evaluate_commercial_recommendations(
    *, place: Any, audit: Any | None, findings: list[Any], identity_current: bool,
    qualification_by_service: dict[str, str] | None = None,
    selected_services: list[str] | None = None, dismissed_services: list[str] | None = None,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Build one explainable, conservative row per catalog service."""
    now_utc = _utc(now or datetime.now(timezone.utc))
    completed_at = _utc(getattr(audit, "completed_at", None)) if audit else None
    fresh = bool(completed_at and completed_at + timedelta(days=AUDIT_FRESH_DAYS) > now_utc)
    complete = bool(audit and audit.status == "completed" and fresh and identity_current)
    try:
        from app.services.website_intelligence.safety import normalize_http_url
        homepage = normalize_http_url(place.website) if place.website else None
    except Exception:
        homepage = None
    finding_rows = [{
        "finding_code": item.finding_code,
        "observation_status": item.observation_status,
        "source_url": item.source_url,
        "evidence_confidence": item.evidence_confidence,
        "measurement_values": item.measurement_values or {},
    } for item in findings]
    decisions = {
        row["service_category"]: row
        for row in evaluate_services(
            finding_rows, identity_verified=identity_current, category=place.primary_category,
            complete=complete, provider_phone=bool(place.phone), homepage=homepage,
        )
    }
    conflicts = _conflicts(findings)
    selected = set(selected_services or [])
    dismissed = set(dismissed_services or [])
    qualification_by_service = qualification_by_service or {}
    rows = []
    for service in SERVICES:
        definition = SERVICE_CATALOG[service]
        decision = decisions[service]
        classification = decision["classification"]
        category_key = (place.primary_category or "").casefold().replace(" ", "_")
        # The existing qualification classifier predates the coffee_shop alias.
        # Keep its thresholds and decision output intact, while presenting this
        # category as relevant but not evidenced for ordering investigation.
        if service == "online_ordering" and category_key == "coffee_shop" and classification == NA:
            classification = "insufficient_evidence"
        if service in conflicts:
            state = "conflicting_evidence"
        elif classification == SUPPORTED:
            state = "evidence_supported_recommendation"
        elif classification in {POTENTIAL, "minor_improvement"}:
            state = "potential_service_to_investigate"
        elif classification == NA:
            state = "not_applicable"
        else:
            state = "insufficient_evidence"

        refs = set(decision.get("evidence_indices", []))
        conflict_ids = {
            finding_id for pair in conflicts.get(service, []) for finding_id in pair["observation_ids"]
        }
        observations = [observation_payload(finding, audit) for index, finding in enumerate(findings)
                        if index in refs or str(finding.id) in conflict_ids]
        relevant_categories = {
            "booking_system_integration": {"dentist", "dentists", "dental_clinic", "medical_clinic", "clinic",
                                          "beauty_salon", "beauty_salons", "physiotherapist", "hair_salon", "veterinarian"},
            "online_ordering": {"restaurant", "restaurants", "cafe", "cafes", "coffee_shop", "takeaway", "pizzeria", "fast_food_restaurant"},
        }.get(service)
        category = (place.primary_category or "").casefold().replace(" ", "_")
        relevance = ("category_relevant" if relevant_categories and category in relevant_categories else
                     "category_not_matched" if relevant_categories and category else
                     "not_assessed" if relevant_categories else "general_service")
        unknowns = list(definition["verification_steps"])
        if not identity_current:
            unknowns.insert(0, "The association between the candidate website and this business is not verified.")
        if not fresh:
            unknowns.insert(0, "Current website evidence is unavailable, incomplete, or older than the existing 30-day qualification window.")
        if not findings:
            unknowns.insert(0, "No website observations are available for this prospect.")
        rationale = decision.get("rationale")
        if state == "conflicting_evidence":
            rationale = "The inspected evidence contains opposing observations for the same page. Review the source before using either conclusion."
        elif state == "not_applicable":
            rationale = ("Category scope does not match this service; category is a relevance cue, not proof of need."
                         if relevance == "category_not_matched" else "This service is not applicable to the current record.")
        elif state == "insufficient_evidence" and not rationale:
            rationale = "The existing evidence does not establish whether this service is relevant or required."
        rows.append({
            "service": service,
            "service_name": definition["label"],
            "state": state,
            "state_label": STATUS_LABELS[state],
            "relevance": relevance,
            "relevance_note": definition["category_scope"],
            "rationale": rationale,
            "existing_rule_classification": classification,
            "evidence_quality": decision.get("evidence_confidence"),
            "observations": observations,
            "missing_information": list(dict.fromkeys(unknowns)),
            "contradictory_evidence": conflicts.get(service, []),
            "qualification_status": qualification_by_service.get(service, "Not calculated"),
            "recommended_verification_steps": list(definition["verification_steps"]),
            "possible_project_deliverables": list(definition["possible_deliverables"]),
            "user_selected": service in selected,
            "dismissed_by_user": service in dismissed,
            "evidence_identity_verified": identity_current,
            "evidence_fresh": fresh,
        })
    return {
        "services": rows,
        "evidence_state": "current" if complete else "identity_unverified" if audit and not identity_current else
                          "stale_or_incomplete" if audit else "unavailable",
        "evidence_captured_at": completed_at.isoformat() if completed_at else None,
        "freshness_days": AUDIT_FRESH_DAYS,
        "qualification_thresholds_unchanged": True,
    }


def canonical_evidence_snapshot(
    *, place: Any, audit: Any | None, findings: list[Any], qualification_digest: str | None,
    identity_current: bool, now: datetime | None = None,
) -> dict[str, Any]:
    now_utc = _utc(now or datetime.now(timezone.utc))
    completed_at = _utc(getattr(audit, "completed_at", None)) if audit else None
    fresh = bool(completed_at and completed_at + timedelta(days=AUDIT_FRESH_DAYS) > now_utc)
    usable = bool(identity_current and fresh and audit and audit.status == "completed")
    refs = [str(finding.id) for finding in findings] if usable else []
    state = ("current" if usable else "identity_unverified" if audit and not identity_current else
             "stale_or_incomplete" if audit else "unavailable")
    record = {
        "place_id": str(place.id),
        "website_status": place.website_status,
        "website_association_status": place.website_association_status,
        "website_url": place.website,
        "audit_id": str(audit.id) if audit else None,
        "audit_status": audit.status if audit else None,
        "identity_status": audit.identity_status if audit else None,
        "completed_at": completed_at.isoformat() if completed_at else None,
        "analyzer_versions": audit.analyzer_versions if audit else None,
        "finding_refs": sorted(refs),
        "finding_fingerprints": sorted([
            [str(finding.id), finding.finding_code, finding.observation_status,
             finding.evidence_confidence, finding.source_url,
             _utc(finding.created_at).isoformat() if finding.created_at else None,
             finding.title, finding.observation, finding.measurement_values or {},
             finding.inspection_method, finding.scope_limitations]
            for finding in findings
        ]),
        "qualification_digest": qualification_digest,
        "state": state,
    }
    digest = hashlib.sha256(json.dumps(record, sort_keys=True, separators=(",", ":"), default=str).encode()).hexdigest()
    return {
        "digest": digest,
        "captured_at": now_utc.isoformat(),
        "state": state,
        "audit_id": record["audit_id"],
        "completed_at": record["completed_at"],
        "analyzer_versions": record["analyzer_versions"],
        "finding_refs": refs,
        "qualification_digest": qualification_digest,
    }


class PriceLine(BaseModel):
    label: str = Field(min_length=1, max_length=160)
    service: Literal[
        "new_website_development", "website_redesign", "mobile_optimization",
        "website_performance_optimization", "technical_seo", "booking_system_integration",
        "contact_inquiry_improvements", "online_ordering", "website_maintenance",
    ] | None = None
    billing_type: Literal["fixed", "hourly", "recurring"] = "fixed"
    amount: Decimal = Field(ge=0, max_digits=10, decimal_places=2)
    quantity: Decimal = Field(default=Decimal("1"), gt=0, max_digits=6, decimal_places=2)
    recurrence: Literal["weekly", "monthly", "yearly"] | None = None

    @model_validator(mode="after")
    def recurrence_matches(self):
        if (self.billing_type == "recurring") != (self.recurrence is not None):
            raise ValueError("Recurring items need a recurrence period; other items must leave it blank")
        return self


class Adjustment(BaseModel):
    mode: Literal["none", "amount", "percent"] = "none"
    value: Decimal = Field(default=Decimal("0"), ge=0, max_digits=10, decimal_places=2)

    @model_validator(mode="after")
    def valid_percent(self):
        if self.mode == "percent" and self.value > 100:
            raise ValueError("Percentage must be between 0 and 100")
        if self.mode == "none" and self.value != 0:
            raise ValueError("A disabled adjustment must be zero")
        return self


class PaymentMilestone(BaseModel):
    label: str = Field(min_length=1, max_length=120)
    percent: Decimal = Field(gt=0, le=100, max_digits=5, decimal_places=2)
    due_description: str | None = Field(default=None, max_length=200)


class ProposalPricing(BaseModel):
    currency: Literal["PKR", "USD"] = "PKR"
    items: list[PriceLine] = Field(default_factory=list, max_length=30)
    discount: Adjustment = Field(default_factory=Adjustment)
    tax: Adjustment = Field(default_factory=Adjustment)
    payment_milestones: list[PaymentMilestone] = Field(default_factory=list, max_length=20)

    @model_validator(mode="after")
    def milestones_total(self):
        if sum((item.percent for item in self.payment_milestones), Decimal("0")) > Decimal("100"):
            raise ValueError("Payment milestones cannot exceed 100 percent")
        return self


def _minor(value: Decimal) -> int:
    return int((value * 100).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def _round_minor_units(value: Decimal) -> int:
    """Round an already-minor-unit calculation without multiplying twice."""
    return int(value.quantize(Decimal("1"), rounding=ROUND_HALF_UP))


def calculate_pricing(pricing: ProposalPricing) -> dict[str, Any]:
    """Calculate one-time and recurring totals without floats or exchange rates."""
    one_time_lines: list[int] = []
    recurring: dict[str, int] = {}
    serialized_items = []
    for item in pricing.items:
        line_total = _minor(item.amount * item.quantity)
        if item.billing_type == "recurring":
            recurring[item.recurrence] = recurring.get(item.recurrence, 0) + line_total
        else:
            one_time_lines.append(line_total)
        serialized_items.append({
            **item.model_dump(mode="json"),
            "line_total_minor": line_total,
        })
    subtotal = sum(one_time_lines)
    discount = 0
    if pricing.discount.mode == "amount":
        discount = _minor(pricing.discount.value)
    elif pricing.discount.mode == "percent":
        discount = _round_minor_units(Decimal(subtotal) * pricing.discount.value / 100)
    if discount > subtotal:
        raise ValueError("Discount cannot exceed the one-time subtotal")
    taxable = subtotal - discount
    if pricing.tax.mode == "amount":
        tax = _minor(pricing.tax.value)
    elif pricing.tax.mode == "percent":
        tax = _round_minor_units(Decimal(taxable) * pricing.tax.value / 100)
    else:
        tax = 0
    total = taxable + tax
    return {
        "currency": pricing.currency,
        "has_pricing": bool(pricing.items),
        "items": serialized_items,
        "subtotal_minor": subtotal,
        "discount_minor": discount,
        "tax_minor": tax,
        "total_minor": total,
        "recurring_minor_by_period": recurring,
        "payment_milestones": [item.model_dump(mode="json") for item in pricing.payment_milestones],
    }


def serialize_model(model: BaseModel) -> dict[str, Any]:
    return json.loads(model.model_dump_json())


def frozen_proposal_snapshot(content: dict[str, Any], pricing: dict[str, Any], totals: dict[str, Any], status: str,
                             evidence: dict[str, Any]) -> dict[str, Any]:
    """Capture proposal content and evidence pointers without copying business records."""
    return {
        "content": deepcopy(content),
        "pricing": deepcopy(pricing),
        "totals": deepcopy(totals),
        "status": status,
        "evidence": deepcopy(evidence),
    }


def project_plan_template(services: list[str]) -> dict[str, Any]:
    """Combine editable starters for services explicitly chosen by the user."""
    selected = list(dict.fromkeys(services))
    if any(service not in SERVICES for service in selected):
        raise ValueError("Unsupported service in project template")
    fields = ("objectives", "requirements", "deliverables", "milestones", "estimates",
              "assumptions", "dependencies", "client_confirmations", "out_of_scope")
    result: dict[str, Any] = {field: [] for field in fields}
    result["internal_notes"] = ""
    result["selected_services"] = selected
    for service in selected:
        template = SERVICE_CATALOG[service]["template"]
        for field in fields:
            result[field].extend(deepcopy(template[field]))
    for field in fields:
        if field not in {"milestones", "estimates"}:
            result[field] = list(dict.fromkeys(result[field]))
    return result
