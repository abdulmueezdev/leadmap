from __future__ import annotations

from typing import Optional
from urllib.parse import urlsplit
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.all_models import EnrichmentResult, LeadScore, Place, RuleSet, SearchSession, SuppressionEntry, WebsiteAudit, WebsiteFinding, search_session_places
from app.services.data_policy import can_analyze
from app.api.v1.pilot_access import require_regional_pilot_access, require_user_pilot_access

router = APIRouter()
LEAD_STATUSES = {"new", "contacted", "responded", "qualified", "closed_won", "closed_lost"}


def _provider_website_candidates(source_provenance) -> list[str]:
    """Expose provider URL candidates without returning the raw provenance blob."""
    if not isinstance(source_provenance, dict):
        return []
    candidates = source_provenance.get("provider_websites")
    if not isinstance(candidates, list):
        return []
    safe = []
    for value in candidates:
        if not isinstance(value, str) or not value.strip() or len(value) > 2048:
            continue
        candidate = value.strip()
        try:
            parsed = urlsplit(candidate)
            if (parsed.scheme not in {"http", "https"} or not parsed.hostname
                    or parsed.username is not None or parsed.password is not None):
                continue
        except ValueError:
            continue
        if candidate not in safe:
            safe.append(candidate)
        if len(safe) >= 20:
            break
    return safe


class LeadStatusUpdate(BaseModel):
    status: str = Field(min_length=1, max_length=30)


async def _scan_rule_set(db: AsyncSession, user_id: UUID, scan_id: UUID | None) -> UUID | None:
    if scan_id is None:
        return await db.scalar(select(RuleSet.id).where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True)))
    session = await db.scalar(select(SearchSession).where(SearchSession.id == scan_id, SearchSession.user_id == user_id))
    if not session:
        raise HTTPException(status_code=404, detail="Scan not found")
    return session.rule_set_id


@router.get("")
async def get_leads(
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    scan_id: Optional[UUID] = None,
    city: Optional[str] = Query(None, max_length=120),
    search: Optional[str] = Query(None, max_length=120),
    signal: Optional[str] = Query(None, max_length=100),
    score_min: Optional[int] = Query(None, ge=0, le=100),
    score_max: Optional[int] = Query(None, ge=0, le=100),
    website_audit_status: Optional[str] = Query(None, max_length=20),
    finding_category: Optional[str] = Query(None, max_length=80),
):
    await require_user_pilot_access(db, user_id, Place)
    if website_audit_status and website_audit_status not in {"not_audited", "pending", "running", "completed", "partial", "failed", "cancelled"}:
        raise HTTPException(status_code=422, detail="Unsupported website audit status")
    if finding_category and finding_category not in {"availability", "website_identity", "mobile", "performance", "technical_seo", "conversion_capabilities", "technology"}:
        raise HTTPException(status_code=422, detail="Unsupported website finding category")
    score_rule_set_id = await _scan_rule_set(db, user_id, scan_id)
    score_value = select(LeadScore.normalized_score).where(
        LeadScore.place_id == Place.id,
        LeadScore.rule_set_id == score_rule_set_id,
    ).limit(1).scalar_subquery() if score_rule_set_id else None
    fired_value = select(LeadScore.fired_rules).where(
        LeadScore.place_id == Place.id,
        LeadScore.rule_set_id == score_rule_set_id,
    ).limit(1).scalar_subquery() if score_rule_set_id else None
    latest_audit_id = (
        select(WebsiteAudit.id)
        .where(WebsiteAudit.place_id == Place.id, WebsiteAudit.user_id == user_id)
        .order_by(WebsiteAudit.created_at.desc())
        .limit(1)
        .scalar_subquery()
    )
    latest_audit_status = (
        select(WebsiteAudit.status)
        .where(WebsiteAudit.place_id == Place.id, WebsiteAudit.user_id == user_id)
        .order_by(WebsiteAudit.created_at.desc())
        .limit(1)
        .scalar_subquery()
    )
    query = select(Place, latest_audit_status.label("website_audit_status"))
    if score_value is not None:
        query = select(Place, score_value.label("score"), fired_value.label("fired_rules"), latest_audit_status.label("website_audit_status"))
    query = query.where(Place.user_id == user_id, Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True))
    if website_audit_status == "not_audited":
        query = query.where(latest_audit_status.is_(None))
    elif website_audit_status:
        query = query.where(latest_audit_status == website_audit_status)
    if finding_category:
        query = query.where(select(WebsiteFinding.id).where(
            WebsiteFinding.place_id == Place.id,
            WebsiteFinding.user_id == user_id,
            WebsiteFinding.audit_id == latest_audit_id,
            WebsiteFinding.category == finding_category,
        ).exists())
    if scan_id:
        query = query.join(search_session_places, search_session_places.c.place_id == Place.id).where(
            search_session_places.c.session_id == scan_id
        )
    if city:
        query = query.where(Place.city.ilike(f"%{city.strip()}%"))
    if search:
        query = query.where(Place.name.ilike(f"%{search.strip()}%"))
    if score_value is not None and score_min is not None:
        query = query.where(score_value >= score_min)
    if score_value is not None and score_max is not None:
        query = query.where(score_value <= score_max)
    if score_value is None and (score_min is not None or score_max is not None):
        query = query.where(False)
    if signal:
        if score_rule_set_id:
            query = query.where(fired_value.contains([{"name": signal}]))
        else:
            query = query.where(False)
    suppressed_ids = select(SuppressionEntry.external_provider_id).where(
        SuppressionEntry.user_id == user_id,
        SuppressionEntry.external_provider_id.is_not(None),
        SuppressionEntry.source_provider == Place.source_provider,
    )
    query = query.where(Place.external_provider_id.not_in(suppressed_ids))
    count = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = (await db.execute(query.order_by(Place.created_at.desc()).offset(offset).limit(limit))).all()
    results = []
    for row in rows:
        place = row[0]
        if not can_analyze(place.source_provider, place.license_id, place.source_provenance):
            continue
        score = row[1] if score_value is not None else None
        fired_rules = row[2] if score_value is not None else []
        current_audit_status = row[3] if score_value is not None else row[1]
        results.append({
            "id": str(place.id), "name": place.name, "city": place.city,
            "website": place.website, "website_status": place.website_status, "phone": place.phone, "status": place.status,
            "rating": place.rating, "review_count": place.user_ratings_total,
            "score": score, "fired_rules": fired_rules or [], "formatted_address": place.formatted_address,
            "source_provider": place.source_provider, "external_provider_id": place.external_provider_id,
            "country": place.country, "primary_category": place.primary_category,
            "secondary_categories": place.secondary_categories or [],
            "website_source": place.website_source,
            "website_association_status": place.website_association_status,
            "website_audit_status": current_audit_status,
            "provider_confidence": place.provider_confidence, "operating_status": place.operating_status,
            "source_data_version": place.source_data_version, "license_id": place.license_id,
            "attribution": place.attribution, "field_states": place.field_states or {},
        })
    return {"data": results, "meta": {"total": count, "offset": offset, "limit": limit}, "errors": None}


@router.get("/{place_id}")
async def get_lead_details(
    place_id: UUID,
    scan_id: Optional[UUID] = None,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    rule_set_id = None
    if scan_id:
        scan = await db.scalar(select(SearchSession).where(SearchSession.id == scan_id, SearchSession.user_id == user_id))
        if not scan:
            raise HTTPException(status_code=404, detail="Scan not found")
        membership = await db.scalar(select(search_session_places.c.place_id).where(
            search_session_places.c.session_id == scan_id,
            search_session_places.c.place_id == place_id,
        ))
        if not membership:
            raise HTTPException(status_code=404, detail="Lead not found")
        rule_set_id = scan.rule_set_id
    else:
        rule_set_id = await db.scalar(select(RuleSet.id).where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True)))

    place_query = select(Place).where(
        Place.id == place_id, Place.user_id == user_id,
        Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
    )
    place = await db.scalar(place_query.options(selectinload(Place.enrichment)))
    if not place:
        raise HTTPException(status_code=404, detail="Lead not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    if not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Lead not found")
    suppression = await db.scalar(select(SuppressionEntry).where(
        SuppressionEntry.user_id == user_id,
        SuppressionEntry.source_provider == place.source_provider,
        or_(
            and_(SuppressionEntry.external_provider_id.is_not(None),
                 SuppressionEntry.external_provider_id == place.external_provider_id),
            and_(SuppressionEntry.google_place_id.is_not(None),
                 SuppressionEntry.google_place_id == place.google_place_id),
        ),
    ).order_by(SuppressionEntry.created_at.desc()).limit(1))
    score = await db.scalar(select(LeadScore).where(
        LeadScore.place_id == place.id,
        LeadScore.rule_set_id == rule_set_id,
    ).order_by(LeadScore.created_at.desc())) if rule_set_id else None
    enrichment = place.enrichment
    return {"data": {
        "id": str(place.id), "name": place.name, "city": place.city,
        "website": place.website, "website_status": place.website_status, "phone": place.phone, "status": place.status,
        "website_source": place.website_source,
        "website_association_status": place.website_association_status,
        "website_identity_evidence": place.website_identity_evidence or {},
        "suppressed": suppression is not None,
        "suppression_reason": suppression.reason if suppression else None,
        "suppressed_at": suppression.created_at.isoformat() if suppression and suppression.created_at else None,
        "formatted_address": place.formatted_address, "rating": place.rating,
        "user_ratings_total": place.user_ratings_total, "place_types": place.place_types,
        "score": score.normalized_score if score else None,
        "raw_score": score.raw_score if score else None,
        "max_possible": score.max_possible if score else None,
        "fired_rules": score.fired_rules if score else [],
        "enrichment": {
            "success": enrichment.success if enrichment else None,
            "error_code": enrichment.error_message if enrichment else None,
            "has_contact_form": enrichment.has_contact_form if enrichment else None,
            "has_booking_link": enrichment.has_booking_link if enrichment else None,
            "has_viewport_meta": enrichment.has_viewport_meta if enrichment else None,
            "emails_found": enrichment.emails_found if enrichment else None,
            "social_links": enrichment.social_links if enrichment else None,
            "tech_stack": enrichment.tech_stack if enrichment else None,
        },
        "source_provider": place.source_provider, "external_provider_id": place.external_provider_id,
        "country": place.country, "primary_category": place.primary_category,
        "secondary_categories": place.secondary_categories or [],
        "provider_confidence": place.provider_confidence, "operating_status": place.operating_status,
        "source_data_version": place.source_data_version, "license_id": place.license_id,
        "attribution": place.attribution, "field_states": place.field_states or {},
        "provider_website_candidates": _provider_website_candidates(place.source_provenance),
        "collected_at": place.collected_at.isoformat() if place.collected_at else None,
        "website_inspected_at": place.website_inspected_at.isoformat() if place.website_inspected_at else None,
    }, "meta": None, "errors": None}


@router.patch("/{place_id}/status")
async def update_lead_status(
    place_id: UUID,
    request: LeadStatusUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    if request.status not in LEAD_STATUSES:
        raise HTTPException(status_code=422, detail="Invalid lead status")
    place = await db.scalar(select(Place).where(Place.id == place_id, Place.user_id == user_id))
    if not place:
        raise HTTPException(status_code=404, detail="Lead not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    place.status = request.status
    await db.commit()
    return {"data": {"id": str(place.id), "status": place.status}, "meta": None, "errors": None}


@router.post("/{place_id}/outreach-draft")
async def generate_outreach_draft(
    place_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    place = await db.scalar(select(Place.id).where(Place.id == place_id, Place.user_id == user_id))
    if not place:
        raise HTTPException(status_code=404, detail="Lead not found")
    raise HTTPException(status_code=501, detail="Evidence-based outreach generation is not available yet")
