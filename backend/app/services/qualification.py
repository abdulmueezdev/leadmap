"""Versioned, deterministic service qualification over scoped LeadMap evidence."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, Field, field_validator, model_validator

from app.services.website_intelligence.recommendations import SERVICES

MODEL_VERSION = "qualification-v2"
AUDIT_FRESH_DAYS = 30
CONTACT_FRESH_DAYS = 90
CHANNELS = ("business_phone", "business_email", "contact_page", "inquiry_form",
            "business_messaging", "social_profile")
PRESETS = {
    "Website development freelancer": ("new_website_development",),
    "Website redesign specialist": ("website_redesign", "mobile_optimization"),
    "Technical SEO specialist": ("technical_seo",),
    "Performance optimization specialist": ("website_performance_optimization",),
    "Booking and automation specialist": ("booking_system_integration", "contact_inquiry_improvements"),
    "General digital agency": SERVICES,
}
CLASSIFICATIONS = {"qualified", "promising", "research_needed", "low_opportunity", "outside_target", "excluded"}


class Weights(BaseModel):
    opportunity: int = Field(default=65, ge=40, le=85, strict=True)
    contactability: int = Field(default=15, ge=5, le=30, strict=True)
    fit: int = Field(default=20, ge=5, le=40, strict=True)

    @model_validator(mode="after")
    def validate_total(self):
        if self.opportunity + self.contactability + self.fit != 100:
            raise ValueError("Priority weights must total 100")
        return self


class ProfileInput(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    countries: list[str] = Field(default_factory=list, max_length=30)
    cities: list[str] = Field(default_factory=list, max_length=30)
    categories: list[str] = Field(default_factory=list, max_length=30)
    services: list[str] = Field(min_length=1, max_length=len(SERVICES))
    preferred_opportunities: list[str] = Field(default_factory=list, max_length=len(SERVICES))
    min_evidence: int = Field(default=70, ge=70, le=95, strict=True)
    preferred_channels: list[str] = Field(default_factory=list, max_length=len(CHANNELS))
    excluded_categories: list[str] = Field(default_factory=list, max_length=30)
    excluded_businesses: list[UUID] = Field(default_factory=list, max_length=100)
    require_complete_audit: bool = False
    weights: Weights = Field(default_factory=Weights)

    @field_validator("name")
    @classmethod
    def clean_name(cls, value):
        if not value.strip():
            raise ValueError("A profile name is required")
        return value.strip()

    @field_validator("countries", "cities", "categories", "excluded_categories", "services",
                     "preferred_opportunities", "preferred_channels")
    @classmethod
    def clean_terms(cls, values):
        terms = list(dict.fromkeys(term.strip().casefold() for term in values if term.strip()))
        if any(len(term) > 120 for term in terms):
            raise ValueError("Profile terms must be at most 120 characters")
        return terms

    @model_validator(mode="after")
    def known_services(self):
        if not self.services or not set(self.services) <= set(SERVICES):
            raise ValueError("Select at least one supported service")
        if not set(self.preferred_opportunities) <= set(self.services):
            raise ValueError("Preferred opportunities must be among the offered services")
        if not set(self.preferred_channels) <= set(CHANNELS):
            raise ValueError("Unsupported contact channel")
        return self


def _terms(values):
    return {str(v).strip().casefold().replace(" ", "_") for v in values if v}


def _fit(profile, lead):
    categories = _terms([lead.get("category"), *lead.get("secondary_categories", [])])
    if _terms(profile.excluded_categories) & categories:
        return "excluded", None, "An excluded category applies."
    missing = False
    for label, targets, available in (
        ("country", profile.countries, _terms([lead.get("country")])),
        ("city", profile.cities, _terms([lead.get("city")])),
        ("category", profile.categories, categories),
    ):
        if targets and not available:
            missing = True
        elif targets and not _terms(targets) & available:
            return "outside_target", None, f"The known {label} is outside this profile."
    if missing:
        return "research_needed", None, "A configured target attribute is unknown."
    return None, 100, "Known target attributes match the configured filters." if any(
        (profile.countries, profile.cities, profile.categories)) else "This profile has no geographic or category filters."


def _dimension(value, explanation, at, method, evidence=()):
    return {"availability":"available" if value is not None else "unknown", "value":value,
            "explanation":explanation, "evidence":list(evidence), "method":method,
            "version":MODEL_VERSION, "calculated_at":at.isoformat()+"Z"}


def evaluate(profile: ProfileInput, lead, audit, findings, recommendations, channels, reviews, now: datetime):
    """Input observations belong to one lead and audit. Stored contacts are projected without values."""
    fit_status, fit, fit_reason = _fit(profile, lead)
    if (lead.get("suppressed") or not lead.get("allowed") or
            lead["id"] in {str(value) for value in profile.excluded_businesses}):
        fit_status, fit, fit_reason = "excluded", None, "Suppression, profile exclusions or data-use policy apply."

    completed = audit.get("completed_at") if audit else None
    fresh = completed is not None and completed + timedelta(days=AUDIT_FRESH_DAYS) > now
    corroborated = bool(fresh and audit and audit["status"] in {"completed", "partial"}
                        and lead.get("identity_current") and audit["identity_status"] == "verified_official")
    blocked = fit_status in {"excluded","outside_target"}
    channels = list(channels) if not blocked else []
    if fit_status == "excluded":
        corroborated = False
    channels = [row for row in channels if row.get("source") == "provider_record" or corroborated]
    channel_types = {row["channel"] for row in channels}
    preferred = bool(channel_types & set(profile.preferred_channels))
    contact = min(90, 55 + 10 * (len(channel_types) - 1) + (10 if preferred else 0)) if channel_types else None
    contact_reason = ("Published inquiry channels are untested and do not establish marketing consent."
                      if channel_types else "No fresh, permitted inquiry channel has been established.")

    scoped_findings = [row for row in findings if corroborated]
    by_code = {}
    for row in scoped_findings:
        by_code.setdefault(row["code"], []).append(row)
    known_ids = {str(row["id"]) for row in scoped_findings}

    def observed(code, state="observed_present", *, homepage=False, high=False, value=None):
        return next((str(row["id"]) for row in by_code.get(code, [])
                     if row["state"] == state and (not homepage or row["source_url"] == audit["homepage"])
                     and (not high or row["confidence"] == "high")
                     and (value is None or row["values"].get(value[0]) is value[1])), None)

    def service_result(service):
        status, strength, confidence, refs = "research_needed", None, None, []
        evidence_class = "insufficient_evidence"
        reason = "Current evidence is insufficient for this service."
        next_step = "Check the applicable customer journey and source evidence."
        if service == "new_website_development":
            next_step = "Confirm through permitted independent evidence whether the business has an official website; a missing provider URL does not establish website absence."
        elif service == "website_redesign":
            next_step = "Inspect a current, verified official website for specific technical or usability evidence; a missing URL does not establish redesign need."
        elif service == "website_performance_optimization":
            next_step = "Collect bounded repeat measurements on the relevant customer journey before assessing a performance improvement."
        elif service == "mobile_optimization":
            next_step = "Review mobile layout and inquiry controls on the verified official website before assessing a mobile improvement."
        advice = recommendations.get(service) if corroborated else None
        human = reviews.get(service) if corroborated else None
        if blocked:
            status, reason = fit_status, fit_reason
        elif not corroborated:
            if (lead.get("website_investigation") or {}).get("status") in {
                "user_attested_absence", "user_attested_corroboration", "contradicted"
            }:
                reason = "User-attested website evidence is available but has not been independently reviewed; this remains a research candidate."
                next_step = "Independently review the cited source or verify the current official website before assessing this service."
            else:
                reason = "A fresh, independently corroborated website audit is required for this automated assessment."
        else:
            existing_code = {
                "booking_system_integration":"capability.booking_link.detected",
                "online_ordering":"capability.order_link.detected",
                "contact_inquiry_improvements":"capability.direct_channel.detected",
            }.get(service)
            existing = observed(existing_code) if existing_code else None
            if existing:
                status, strength, confidence, refs = "low_opportunity", 15, 75, [existing]
                evidence_class = "existing_capability_observed"
                reason = "The inspected pages already expose the relevant capability."
            else:
                trigger = None
                if service == "technical_seo":
                    trigger = observed("seo.title.missing", "observed_absent", homepage=True, high=True,
                                       value=("head_present", True))
                elif service == "website_maintenance":
                    trigger = observed("availability.http_landing", homepage=True, high=True,
                                       value=("tls_used", False))
                if trigger:
                    status, strength, confidence, refs = "qualified", 75, 90, [trigger]
                    evidence_class = "automated_service_relevant_observation"
                    reason = ("The inspected homepage head lacks a document title." if service == "technical_seo"
                              else "The published candidate URL served the homepage over HTTP.")
                    next_step = "Verify the intended fix with the business before proposing work."
                    if audit["status"] == "partial":
                        strength, confidence = 65, 75
                        reason += " The scoped homepage observation survived a partial audit."
                elif advice and advice["classification"] in {"requires_verification","minor_improvement"}:
                    refs = sorted(set(advice["refs"]) & known_ids)
                    if refs:
                        status = "promising" if advice["classification"] == "requires_verification" else "research_needed"
                        evidence_class = ("plausible_investigation_candidate" if status == "promising"
                                          else "minor_technical_improvement")
                        strength, confidence = (45, 55) if status == "promising" else (25, 65)
                        reason = advice["rationale"]
                elif service == "technical_seo" and audit["status"] == "completed":
                    title = observed("seo.title.present", homepage=True)
                    description = observed("seo.meta_description.present", homepage=True)
                    if title and description:
                        status, strength, confidence, refs = "low_opportunity", 15, 75, [title, description]
                        evidence_class = "healthy_within_inspected_scope"
                        reason = "The homepage has both a title and a description in the inspected scope."

                if human and human["state"] == "dismissed":
                    status, reason = "excluded", "An owner assessment dismissed this service opportunity."
                elif human and human["state"] == "research":
                    status, reason = "research_needed", "An owner assessment requested further research."
                elif (human and human["state"] == "confirmed" and status == "promising"
                      and service in {"booking_system_integration","online_ordering","contact_inquiry_improvements"}
                      and human.get("observation") and refs):
                    status, strength, confidence = "qualified", 70, 80
                    evidence_class = "user_attested_opportunity"
                    reason = "Owner supplied a supporting observation for the evidence-linked proposal."

                if status == "qualified" and (
                    confidence < profile.min_evidence or fit_status is not None
                    or (profile.require_complete_audit and audit["status"] != "completed")
                ):
                    status = "promising"
                    reason += " The profile's eligibility threshold is unmet."

        priority = None
        if status == "qualified" and contact is not None and fit is not None:
            weights = profile.weights
            priority = round((weights.opportunity * strength + weights.contactability * contact +
                              weights.fit * fit) * confidence / 10000)
        return {"service":service, "status":status, "reason":reason, "evidence_ids":refs,
                "evidence_class":evidence_class, "buying_interest":"not_assessed",
                "human_assessment_authority":"authenticated_user_attestation" if human else "none_recorded",
                "next_investigation":next_step, "opportunity":_dimension(strength, reason, now, "single_service_rule", refs),
                "confidence":_dimension(confidence, "Ordinal quality of scoped evidence. No probability calibration.",
                                        now, "evidence_rubric", refs),
                "priority":_dimension(priority, "Eligibility, bounded profile weights and one confidence adjustment.",
                                      now, "weighted_priority", refs),
                "limitations":["Static HTML and scoped HTTP observations. Rendered behavior and purchasing intent remain unknown."],
                "review":human}

    fit_evidence = []
    if fit_status != "excluded":
        for attribute, observed_value, wanted in (
            ("country", lead.get("country"), profile.countries),
            ("city", lead.get("city"), profile.cities),
            ("category", _terms([lead.get("category"), *lead.get("secondary_categories", [])]), profile.categories),
        ):
            if wanted:
                fit_evidence.append({"attribute":attribute, "observed":sorted(observed_value) if isinstance(observed_value,set) else observed_value,
                                     "targets":wanted, "source":"retained_business_record"})
    services = [service_result(service) for service in profile.services]
    precedence = {"qualified":5, "promising":4, "research_needed":3, "low_opportunity":2,
                  "outside_target":1, "excluded":0}
    best = max(services, key=lambda item:(precedence[item["status"]], item["priority"]["value"] or -1,
                                        item["service"] in profile.preferred_opportunities))
    return {"model_version":MODEL_VERSION, "status":best["status"], "primary_service":best["service"],
            "opportunity":best["opportunity"], "confidence":best["confidence"], "priority":best["priority"],
            "fit":_dimension(fit, fit_reason, now, "profile_matching", fit_evidence),
            "contactability":_dimension(contact, contact_reason, now, "published_channel_types", channels),
            "services":services, "audit_freshness":"fresh" if fresh else "stale" if completed else "unavailable"}
