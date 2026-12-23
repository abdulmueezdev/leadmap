"""Tenant-scoped qualification inputs, immutable snapshots and staleness."""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta

from sqlalchemy import and_, or_, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import selectinload

from app.models.all_models import (
    Place, QualificationProfile, QualificationResult, QualificationReview, SuppressionEntry,
    WebsiteAudit, WebsiteInvestigation,
)
from app.services.data_policy import can_analyze
from app.services.qualification import AUDIT_FRESH_DAYS, CONTACT_FRESH_DAYS, MODEL_VERSION, ProfileInput, evaluate
from app.services.website_intelligence.safety import WebsiteInspectionError, normalize_http_url


def owned(model, user_id):
    return select(model).where(model.user_id == user_id)


def allowed(place):
    return place and place.retention_allowed and place.analysis_allowed and can_analyze(
        place.source_provider, place.license_id, place.source_provenance)


def valid_url(value):
    try:
        return normalize_http_url(value) if value else None
    except WebsiteInspectionError:
        return None


def review_payload(row):
    return {"id":str(row.id), "state":row.state, "service":row.service, "reason":row.reason,
            "observation":row.observation, "actor":str(row.user_id), "reviewed_at":row.created_at.isoformat()+"Z"}


async def inputs(db, user_id, place, profile, now):
    suppressed = await db.scalar(owned(SuppressionEntry, user_id).where(
        SuppressionEntry.source_provider == place.source_provider,
        or_(
            and_(SuppressionEntry.external_provider_id.is_not(None),
                 SuppressionEntry.external_provider_id == place.external_provider_id),
            and_(SuppressionEntry.google_place_id.is_not(None),
                 SuppressionEntry.google_place_id == place.google_place_id),
        ),
    ).limit(1))
    latest_audit = await db.scalar(owned(WebsiteAudit, user_id).where(
        WebsiteAudit.place_id == place.id, WebsiteAudit.status.in_(("completed","partial","failed","cancelled")),
    ).order_by(WebsiteAudit.created_at.desc(), WebsiteAudit.id.desc()).limit(1).options(
        selectinload(WebsiteAudit.findings), selectinload(WebsiteAudit.recommendations),
        selectinload(WebsiteAudit.pages), selectinload(WebsiteAudit.contacts),
    ))
    audit_data = None
    recommendations, reviews, findings, channels, expiries = {}, {}, [], [], []
    canonical = valid_url(place.website)
    # Findings belong to the exact audited URL. A previous audit is history,
    # not evidence about a newly associated candidate.
    audit = latest_audit if latest_audit and canonical and valid_url(latest_audit.website_url) == canonical else None
    investigation = await db.scalar(owned(WebsiteInvestigation, user_id).where(
        WebsiteInvestigation.place_id == place.id,
    ).order_by(WebsiteInvestigation.created_at.desc(), WebsiteInvestigation.id.desc()).limit(1))
    conflicts = (await db.scalars(owned(WebsiteInvestigation, user_id).where(
        WebsiteInvestigation.place_id == place.id,
        WebsiteInvestigation.status.in_(("contradicted", "user_attested_absence")),
        WebsiteInvestigation.canonical_effect == "conflict_recorded",
    ).order_by(WebsiteInvestigation.created_at.desc(), WebsiteInvestigation.id.desc()).limit(20))).all()
    latest_conflict = next((row for row in conflicts if row.status == "contradicted"
                            or not row.candidate_website_url
                            or valid_url(row.candidate_website_url) == canonical), None)
    unresolved_conflict = bool(latest_conflict and (
        audit is None or latest_conflict.checked_at >= audit.created_at
    ))
    lead = {
        "id":str(place.id), "name":place.name, "country":place.country, "city":place.city,
        "category":place.primary_category, "secondary_categories":place.secondary_categories or [],
        "allowed":bool(allowed(place)), "suppressed":suppressed is not None,
        "identity_current":bool(audit and canonical and not unresolved_conflict
                                and place.website_association_status == "verified_official"
                                and audit.identity_status == "verified_official"),
        "candidate":canonical,
        "website_status":place.website_status,
        "website_association_status":place.website_association_status,
        "website_investigation":({"id":str(investigation.id), "status":investigation.status,
                                  "authority":"user_attested", "canonical_effect":investigation.canonical_effect,
                                  "actor":str(investigation.user_id),
                                  "candidate_website_url":investigation.candidate_website_url,
                                  "verification_method":investigation.verification_method,
                                  "rationale":investigation.rationale,
                                  "checked_at":investigation.checked_at.isoformat()+"Z"}
                                 if investigation else None),
        "identity_conflict":unresolved_conflict,
    }
    if (place.phone and place.collected_at and place.collected_at + timedelta(days=CONTACT_FRESH_DAYS) > now
            and lead["allowed"]):
        expires = place.collected_at + timedelta(days=CONTACT_FRESH_DAYS)
        channels.append({"channel":"business_phone", "source":"provider_record",
                         "provider":place.source_provider, "license":place.license_id,
                         "verified":False, "observed_at":place.collected_at.isoformat()+"Z",
                         "usage":"Published inquiry channel. Deliverability and outreach consent are unknown."})
        expiries.append(expires)
    if audit is not None:
        homepage = next((page for page in audit.pages if page.ordinal == 0 and page.outcome == "success"), None)
        audit_data = {"id":str(audit.id), "status":audit.status, "identity_status":audit.identity_status,
                      "identity_source":"automated_audit",
                      "identity_confidence":audit.identity_confidence, "completed_at":audit.completed_at,
                      "homepage":homepage.final_url if homepage else None, "versions":audit.analyzer_versions}
        if audit.completed_at:
            expiry = audit.completed_at + timedelta(days=AUDIT_FRESH_DAYS)
            if expiry > now:
                expiries.append(expiry)
            audit_data["fresh"] = expiry > now
        findings = [{"id":str(f.id),"code":f.finding_code,"state":f.observation_status,
                     "confidence":f.evidence_confidence,"source_url":f.source_url,
                     "values":f.measurement_values or {}} for f in audit.findings]
        recommendations = {rec.service_category: {"classification":rec.classification, "rationale":rec.rationale,
                            "refs":rec.evidence_finding_ids or []} for rec in audit.recommendations}
        findings.sort(key=lambda f:f["id"])
        for item in sorted(audit.contacts, key=lambda item:str(item.id)):
            if item.contact_type not in {"business_phone","business_email","business_messaging","social_profile"} or not item.published:
                continue
            channels.append({"channel":item.contact_type, "source":"website_audit", "source_url":item.source_url,
                             "ref":str(item.id), "observed_at":(audit.completed_at.isoformat()+"Z" if audit.completed_at else None),
                             "verified":False, "usage":"Published channel. Deliverability and outreach consent are unknown."})
        for finding in findings:
            channel = {"capability.contact_page.detected":"contact_page","capability.form.detected":"inquiry_form"}.get(finding["code"])
            if channel and finding["state"] == "observed_present":
                channels.append({"channel":channel,"source":"website_audit","ref":finding["id"],
                                 "source_url":finding["source_url"],"verified":False,
                                 "observed_at":(audit.completed_at.isoformat()+"Z" if audit.completed_at else None),
                                 "usage":"Observed static capability. Submission and outreach consent are unknown."})
        reviewed = (await db.scalars(owned(QualificationReview, user_id).join(QualificationResult,
            QualificationResult.id == QualificationReview.result_id).where(
                QualificationResult.place_id == place.id, QualificationResult.profile_id == profile.id,
                QualificationResult.audit_id == audit.id, QualificationResult.profile_revision == profile.revision,
            ).order_by(QualificationReview.created_at.desc(), QualificationReview.id.desc()))).all()
        for row in reviewed:
            reviews.setdefault(row.service, review_payload(row))
    channels = list({(x["channel"], x["source"]):x for x in channels}.values())
    snapshot = {"model":MODEL_VERSION,"revision":profile.revision,"lead":lead,"audit":audit_data,
                "findings":findings,"recommendations":recommendations,"channels":channels,"reviews":reviews}
    digest = hashlib.sha256(json.dumps(snapshot, sort_keys=True, default=str, separators=(",",":")).encode()).hexdigest()
    return snapshot, digest, min(expiries, default=None)


async def qualify(db, user_id, place, profile, *, persist):
    now = datetime.utcnow()
    snapshot, digest, expires = await inputs(db, user_id, place, profile, now)
    existing = await db.scalar(owned(QualificationResult, user_id).where(
        QualificationResult.profile_id == profile.id, QualificationResult.place_id == place.id,
        QualificationResult.input_digest == digest,
    ))
    if existing:
        return result_payload(existing, current=True)
    config = ProfileInput.model_validate(profile.config)
    scored = evaluate(config, snapshot["lead"], snapshot["audit"], snapshot["findings"],
                      snapshot["recommendations"], snapshot["channels"], snapshot["reviews"], now)
    audit_data = snapshot["audit"]
    # Persist only compact reasons, dimensions and identifiers. No contact values or raw HTML.
    if not persist:
        return {"id":None, "place_id":str(place.id), "profile_id":str(profile.id), "profile_revision":profile.revision,
                "audit_id":audit_data["id"] if audit_data else None, "stale":False,
                "calculated_at":now.isoformat()+"Z", **scored}
    statement = insert(QualificationResult).values(
        user_id=user_id, place_id=place.id, profile_id=profile.id, profile_revision=profile.revision,
        audit_id=audit_data["id"] if audit_data else None, model_version=MODEL_VERSION,
        input_digest=digest, calculated_at=now, expires_at=expires, status=scored["status"],
        priority=scored["priority"]["value"], result=scored,
    ).on_conflict_do_nothing(constraint="uq_qualification_result_input")
    await db.execute(statement)
    row = await db.scalar(owned(QualificationResult, user_id).where(
        QualificationResult.place_id == place.id, QualificationResult.profile_id == profile.id,
        QualificationResult.input_digest == digest,
    ))
    return result_payload(row, current=True)


def result_payload(row, *, current):
    return {"id":str(row.id), "place_id":str(row.place_id), "profile_id":str(row.profile_id),
            "profile_revision":row.profile_revision, "audit_id":str(row.audit_id) if row.audit_id else None,
            "stale":not current, "calculated_at":row.calculated_at.isoformat()+"Z", **row.result}


async def profile_for(db, user_id, profile_id, *, lock=False):
    query = owned(QualificationProfile, user_id).where(QualificationProfile.id == profile_id)
    return await db.scalar(query.with_for_update() if lock else query)
