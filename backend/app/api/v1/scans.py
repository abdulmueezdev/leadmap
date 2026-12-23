from __future__ import annotations

from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.all_models import (AuditLog, LeadScore, Place, QualificationProfile, RegionalIndexControl,
                                   RuleSet, SearchSession, WebsiteAudit, WebsiteInvestigation,
                                   search_session_places)
from app.tasks.scan_task import enqueue_scan
from app.services.discovery_locations import get_location
from app.services.overture_places import CATEGORY_LABELS, CATEGORY_MAP
from app.services.data_policy import can_analyze
from app.services.qualification import CHANNELS, SERVICES
from app.services.opportunity_research import assess_research_candidate, research_sort_key
from app.services.discovery_locations import public_location_catalog
from app.services.regional_discovery import regional_index_status
from app.api.v1.pilot_access import require_regional_pilot_access, require_user_pilot_access

logger = structlog.get_logger("api.scans")
router = APIRouter()

OPPORTUNITY_INDICATORS = {
    "website_missing", "website_identity_uncertain", "mobile_rendering_check", "performance_recheck",
    "technical_metadata_review", "booking_workflow_check", "contact_path_check", "ordering_path_check",
    "secure_transport_check",
}


class OpportunityIntentRequest(BaseModel):
    service: str = Field(min_length=2, max_length=80)
    categories: list[str] = Field(min_length=1, max_length=3)
    indicators: list[str] = Field(default_factory=list, max_length=9)
    preferred_channels: list[str] = Field(default_factory=list, max_length=6)

    @field_validator("service")
    @classmethod
    def validate_service(cls, value):
        value = value.strip()
        if value not in SERVICES:
            raise ValueError("Choose a supported offered service")
        return value

    @field_validator("categories", "indicators", "preferred_channels")
    @classmethod
    def unique_terms(cls, values):
        return list(dict.fromkeys(value.strip() for value in values if value.strip()))

    @model_validator(mode="after")
    def validate_filters(self):
        if not self.categories or any(value not in CATEGORY_MAP for value in self.categories):
            raise ValueError("Choose one to three supported business categories")
        if not set(self.indicators) <= OPPORTUNITY_INDICATORS:
            raise ValueError("Choose supported investigation indicators")
        if not set(self.preferred_channels) <= set(CHANNELS):
            raise ValueError("Choose supported published contact channels")
        return self


class ScanCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=100)
    city: str = Field(min_length=2, max_length=120)
    rule_set_id: Optional[UUID] = None
    mock_data_mode: bool = False
    provider: str = "google_places"
    category: Optional[str] = None
    location_id: Optional[str] = None
    max_results: int = Field(default=20, ge=1, le=60)
    opportunity: OpportunityIntentRequest | None = None

    @field_validator("query", "city")
    @classmethod
    def trim_values(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be blank")
        return value


def _scan_payload(session: SearchSession) -> dict:
    return {
        "id": str(session.id),
        "status": session.status,
        "query": session.query,
        "city": session.city,
        "max_results": session.max_results,
        "total_places": session.places_fetched,
        "enriched_count": session.places_enriched,
        "scored_count": session.places_scored,
        "cancel_requested": session.cancel_requested,
        "error_code": session.error_code,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "started_at": session.started_at.isoformat() if session.started_at else None,
        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        "mode": "fixture" if session.mock_data_mode else "live",
        "provider": session.provider,
        "category": session.category,
        "location_id": session.location_id,
        "provider_metadata": session.provider_metadata,
        "opportunity_intent": session.opportunity_intent,
        "opportunity_profile_id": str(session.opportunity_profile_id) if session.opportunity_profile_id else None,
    }


async def _expire_stale_scans(db: AsyncSession, user_id: UUID, session_id: UUID | None = None) -> None:
    cutoff = datetime.utcnow() - timedelta(seconds=settings.SCAN_TIMEOUT_SECONDS)
    query = update(SearchSession).where(
        SearchSession.user_id == user_id,
        SearchSession.status.in_(("pending", "gathering", "enriching", "scoring")),
        func.coalesce(SearchSession.started_at, SearchSession.created_at) < cutoff,
    )
    if session_id is not None:
        query = query.where(SearchSession.id == session_id)
    await db.execute(query.values(
        status=case((SearchSession.cancel_requested.is_(True), "cancelled"), else_="failed"),
        error_code=case((SearchSession.cancel_requested.is_(True), None), else_="worker_timeout"),
        completed_at=datetime.utcnow(),
    ))
    await db.commit()


@router.get("")
async def list_scans(
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    await require_user_pilot_access(db, user_id, SearchSession)
    await _expire_stale_scans(db, user_id)
    total = await db.scalar(select(func.count(SearchSession.id)).where(SearchSession.user_id == user_id)) or 0
    rows = (await db.execute(
        select(SearchSession).where(SearchSession.user_id == user_id)
        .order_by(SearchSession.created_at.desc()).offset(offset).limit(limit)
    )).scalars().all()
    return {"data": [_scan_payload(session) for session in rows], "meta": {"total": total, "offset": offset, "limit": limit}, "errors": None}


@router.post("")
async def create_scan(
    request: ScanCreateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    if request.mock_data_mode and not settings.MOCK_DATA_MODE:
        raise HTTPException(status_code=400, detail="Fixture scans are disabled by server configuration")
    if request.max_results > settings.MAX_SCAN_RESULTS:
        raise HTTPException(status_code=422, detail="Requested result limit exceeds the server limit")
    if request.provider not in {"google_places", "overture_places"}:
        raise HTTPException(status_code=422, detail="Unsupported discovery provider")
    opportunity_profile = None
    opportunity_intent = None
    regional_pilot_id = None
    if request.opportunity:
        if request.provider != "overture_places" and not request.mock_data_mode:
            raise HTTPException(status_code=422, detail="Opportunity discovery requires Overture Places or an explicitly enabled local fixture")
        if request.max_results > 20:
            raise HTTPException(status_code=422, detail={
                "code": "opportunity_limit_exceeded",
                "message": "Opportunity discovery supports at most 20 candidates. Select 10 or 20 before starting.",
            })
        request.category = request.opportunity.categories[0]
        if request.max_results < 1:
            raise HTTPException(status_code=422, detail="Choose at least one candidate")
    if request.provider == "overture_places" and not request.mock_data_mode:
        if not settings.OVERTURE_ENABLED or not settings.REGIONAL_INDEX_ENABLED:
            raise HTTPException(status_code=503, detail={
                "code": "regional_index_disabled",
                "message": "Local regional discovery is disabled by server configuration.",
            })
        if request.category not in CATEGORY_MAP:
            raise HTTPException(status_code=422, detail="Choose a supported Overture Places category")
        try:
            location = get_location(request.location_id or "")
        except ValueError as exc:
            raise HTTPException(status_code=422, detail="Choose a supported city and country") from exc
        if location.id != "lahore_pk":
            raise HTTPException(status_code=422, detail={
                "code": "regional_index_unsupported_location",
                "message": "The local pilot index supports Lahore only. Remote queries are not used for normal discovery.",
            })
        index_status = await regional_index_status(db, location.id)
        if not index_status["enabled"]:
            raise HTTPException(status_code=503, detail={
                "code": f"regional_index_{index_status['status']}",
                "message": "The Lahore index is unavailable. Check the local index status and complete its manual refresh prerequisites.",
            })
        control = await db.get(RegionalIndexControl, location.id)
        if not control or not control.current_revision_id:
            raise HTTPException(status_code=503, detail={
                "code": "regional_index_missing",
                "message": "No validated Lahore index is active. Run the manual refresh after source-rights and storage checks pass.",
            })
        regional_pilot_id = control.pilot_id
        request.city = location.city
    if request.opportunity:
        location = get_location(request.location_id or "")
        target_categories = sorted({
            taxonomy for category in request.opportunity.categories for taxonomy in CATEGORY_MAP[category]
        })
        config = {
            "name": f"{request.opportunity.service.replace('_', ' ').title()} · {location.city}",
            "countries": [location.country], "cities": [location.city], "categories": target_categories,
            "services": [request.opportunity.service], "preferred_opportunities": [request.opportunity.service],
            "preferred_channels": request.opportunity.preferred_channels,
            "min_evidence": 70, "excluded_categories": [], "excluded_businesses": [],
            "require_complete_audit": False, "weights": {"opportunity":65,"contactability":15,"fit":20},
        }
        opportunity_profile = QualificationProfile(user_id=user_id, name=config["name"], config=config,
                                                  regional_pilot_id=regional_pilot_id)
        db.add(opportunity_profile)
        await db.flush()
        opportunity_intent = {
            "service": request.opportunity.service, "categories": request.opportunity.categories,
            "location_id": request.location_id, "indicators": request.opportunity.indicators,
            "preferred_channels": request.opportunity.preferred_channels,
            "max_candidates": request.max_results, "requested_at": datetime.now(timezone.utc).isoformat(),
            "behavior": {
                "service": "qualification_profile_and_service_projection",
                "categories": "provider_taxonomy_query_and_qualification_filter",
                "location": "provider_query_and_qualification_filter",
                "indicators": "research_hints_only",
                "preferred_channels": "qualification_priority_preference_only_no_consent",
                "max_candidates": "bounded_permitted_candidates_ranked_before_result_limit",
                "research_priority": "advisory_research_readiness_separate_from_qualification",
            },
        }
        request.query = ", ".join(CATEGORY_LABELS[value] for value in request.opportunity.categories)

    rule_set = None
    if request.rule_set_id:
        rule_set = await db.scalar(
            select(RuleSet)
            .where(RuleSet.id == request.rule_set_id, RuleSet.user_id == user_id)
            .options(selectinload(RuleSet.rules))
        )
        if not rule_set:
            raise HTTPException(status_code=404, detail="Rule set not found")
    else:
        rule_set = await db.scalar(
            select(RuleSet)
            .where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True))
            .options(selectinload(RuleSet.rules))
        )
        if not rule_set:
            from app.services.seed import seed_default_rules
            await seed_default_rules(user_id, db)
            rule_set = await db.scalar(
                select(RuleSet)
                .where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True))
                .options(selectinload(RuleSet.rules))
            )

    rule_snapshot = []
    if rule_set:
        rule_snapshot = [
            {
                "id": str(rule.id),
                "name": rule.name,
                "type": rule.type,
                "field": rule.field,
                "operator": rule.operator,
                "value": rule.value,
                "weight": rule.weight,
                "is_enabled": rule.is_enabled,
            }
            for rule in rule_set.rules
        ]

    session = SearchSession(
        user_id=user_id,
        query=request.query,
        city=request.city,
        max_results=request.max_results,
        mock_data_mode=request.mock_data_mode,
        provider=request.provider,
        category=request.category,
        location_id=request.location_id,
        opportunity_intent=opportunity_intent,
        opportunity_profile_id=opportunity_profile.id if opportunity_profile else None,
        regional_pilot_id=regional_pilot_id,
        rule_set_id=rule_set.id if rule_set else None,
        rule_snapshot=rule_snapshot,
        status="pending",
    )
    db.add(session)
    db.add(AuditLog(user_id=user_id, action="scan_started", details={"query": request.query, "city": request.city},
                    regional_pilot_id=regional_pilot_id))
    await db.commit()
    await db.refresh(session)

    try:
        enqueue_scan(str(session.id), str(user_id))
    except Exception:
        session.status = "failed"
        session.error_code = "worker_queue_unavailable"
        session.completed_at = datetime.utcnow()
        await db.commit()
        logger.error("scan_enqueue_failed", scan_id=str(session.id))

    return {"data": _scan_payload(session), "meta": None, "errors": None}


@router.get("/{session_id}")
async def get_scan_status(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    await _expire_stale_scans(db, user_id, session_id)
    session = await db.scalar(select(SearchSession).where(SearchSession.id == session_id, SearchSession.user_id == user_id))
    if not session:
        raise HTTPException(status_code=404, detail="Scan not found")
    await require_regional_pilot_access(db, session.regional_pilot_id)
    return {"data": _scan_payload(session), "meta": None, "errors": None}


@router.post("/{session_id}/cancel")
async def cancel_scan(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    session = await db.scalar(select(SearchSession).where(SearchSession.id == session_id, SearchSession.user_id == user_id))
    if not session:
        raise HTTPException(status_code=404, detail="Scan not found")
    if session.status in {"completed", "failed", "cancelled"}:
        return {"data": _scan_payload(session), "meta": None, "errors": None}
    session.cancel_requested = True
    if session.status == "pending":
        session.status = "cancelled"
        session.completed_at = datetime.utcnow()
    await db.commit()
    await db.refresh(session)
    return {"data": _scan_payload(session), "meta": None, "errors": None}


@router.get("/{session_id}/opportunity-results")
async def opportunity_results(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    session = await db.scalar(select(SearchSession).where(
        SearchSession.id == session_id, SearchSession.user_id == user_id,
    ))
    if not session:
        raise HTTPException(status_code=404, detail="Scan not found")
    await require_regional_pilot_access(db, session.regional_pilot_id)
    if not session.opportunity_intent or not session.opportunity_profile_id:
        raise HTTPException(status_code=409, detail="This scan has no opportunity-first search intent")
    place_rows = (await db.execute(
        select(Place).join(search_session_places, search_session_places.c.place_id == Place.id).where(
            search_session_places.c.session_id == session.id, Place.user_id == user_id,
            Place.analysis_allowed.is_(True), Place.retention_allowed.is_(True),
        ).order_by(Place.name, Place.id)
    )).scalars().all()
    place_rows = [place for place in place_rows if can_analyze(place.source_provider, place.license_id, place.source_provenance)]
    place_ids = [row.id for row in place_rows]
    profile = await db.scalar(select(QualificationProfile).where(
        QualificationProfile.id == session.opportunity_profile_id,
        QualificationProfile.user_id == user_id,
    ))
    if not profile:
        raise HTTPException(status_code=409, detail="The opportunity qualification profile is unavailable")
    # Project the current evidence state. A previous persisted result may refer
    # to an old website and must not remain a current opportunity after a URL change.
    from app.services.qualification_store import qualify
    result_by_place = {}
    for place in place_rows:
        result_by_place[place.id] = await qualify(db, user_id, place, profile, persist=False)
    audits = (await db.scalars(select(WebsiteAudit).where(
        WebsiteAudit.user_id == user_id, WebsiteAudit.place_id.in_(place_ids),
        WebsiteAudit.status.in_(("completed", "partial", "failed", "cancelled")),
    ).order_by(WebsiteAudit.created_at.desc(), WebsiteAudit.id.desc()))).all() if place_ids else []
    audit_by_id = {str(audit.id): audit for audit in audits}
    investigations = (await db.scalars(select(WebsiteInvestigation).where(
        WebsiteInvestigation.user_id == user_id,
        WebsiteInvestigation.place_id.in_(place_ids),
    ).order_by(WebsiteInvestigation.created_at.desc(), WebsiteInvestigation.id.desc()))).all() if place_ids else []
    investigation_by_place = {}
    for row in investigations:
        investigation_by_place.setdefault(row.place_id, row)

    from urllib.parse import urlsplit
    def business_key(place):
        name = " ".join((place.name or "").casefold().split())
        city = " ".join((place.city or "").casefold().split())
        country = " ".join((place.country or "").casefold().split())
        website = (place.website or "").casefold().rstrip("/")
        return (name, city, country, website) if website else (name, city, country, str(place.external_provider_id or place.id))

    groups = {}
    for place in place_rows:
        groups.setdefault(business_key(place), []).append(place.id)
    intent = session.opportunity_intent
    service = intent["service"]
    # Preserve the service-aware order used before the provider result cap.
    # Reconstructing the same stable key from persisted provider fields avoids
    # storing duplicate business identifiers or changing retention behavior.
    place_rows.sort(key=lambda place: research_sort_key({
        "external_provider_id": place.external_provider_id,
        "primary_category": place.primary_category,
        "secondary_categories": place.secondary_categories,
        "place_types": place.place_types,
        "website": place.website,
        "website_association_status": place.website_association_status,
        "operating_status": place.operating_status,
    }, service))
    candidates = []
    statuses = Counter()
    audit_statuses = Counter()
    for place in place_rows:
        result = result_by_place.get(place.id)
        audit = audit_by_id.get(result.get("audit_id")) if result and result.get("audit_id") else None
        decision = next((item for item in (result.get("services", []) if result else [])
                         if item.get("service") == service), None)
        status = decision.get("status") if decision else "research_needed"
        statuses[status] += 1
        audit_status = audit.status if audit else "not_audited"
        audit_statuses[audit_status] += 1
        host = (urlsplit(place.website).hostname or "").casefold() if place.website else ""
        social = any(host == value or host.endswith("." + value) for value in (
            "facebook.com", "instagram.com", "threads.net", "twitter.com", "x.com", "linkedin.com",
            "tiktok.com", "linktr.ee", "wa.me", "youtube.com", "youtu.be",
        ))
        investigation = investigation_by_place.get(place.id)
        investigation_ref = str(investigation.id) if investigation else (place.website_identity_evidence or {}).get("investigation_id")
        website_status = ("social_profile_only" if social else
                          "unverified_candidate" if place.website else
                          investigation.status if investigation and investigation.status in {
                              "user_attested_absence", "not_found_within_scope", "unknown", "social_profile_only"
                          } else "unknown")
        identity_current = bool(
            audit and result and result.get("audit_freshness") == "fresh"
            and audit.status in {"completed", "partial"}
            and audit.identity_status == "verified_official"
            and place.website_association_status == "verified_official"
            and not (investigation and investigation.status == "contradicted")
        )
        research_priority = assess_research_candidate(
            service,
            categories=[place.primary_category, *(place.secondary_categories or []), *(place.place_types or [])],
            website_url=place.website,
            website_association_status=place.website_association_status,
            operating_status=place.operating_status,
            audit_status=audit_status,
            audit_error_code=audit.error_code if audit else None,
            audit_freshness=result.get("audit_freshness") if result else None,
            identity_status=audit.identity_status if audit else None,
            identity_current=identity_current,
            investigation_status=investigation.status if investigation else None,
        )
        candidates.append({
            "place_id": str(place.id), "name": place.name, "city": place.city, "country": place.country,
            "category": place.primary_category, "service": service, "status": status,
            "selected_why": research_priority["reason"],
            "available_evidence": research_priority["available_evidence"],
            "evidence_reason": decision.get("reason") if decision else "Qualification result is not available yet.",
            "missing_evidence": research_priority["missing_information"],
            "contradictions": research_priority["contradictions"],
            "next_research_action": research_priority["next_action"],
            "research_priority": research_priority,
            "contact_channels": [item.get("channel") for item in (result.get("contactability", {}).get("evidence", []) if result else [])],
            "website": {"status": website_status, "candidate_url": place.website,
                        "investigation_id": investigation_ref, "association_status": place.website_association_status},
            "audit": {"status": audit_status, "error_code": audit.error_code if audit else None,
                      "identity_status": audit.identity_status if audit else None,
                      "id": str(audit.id) if audit else None},
            "provenance": {"provider": place.source_provider, "release": place.source_data_version,
                           "license_id": place.license_id, "attribution": place.attribution,
                           "collected_at": place.collected_at.isoformat()+"Z" if place.collected_at else None},
            "qualification_id": result.get("id") if result else None,
            "possible_duplicate": len(groups[business_key(place)]) > 1,
        })
    unique_keys = set(groups)
    summary = {
        "discovered_records": len(place_rows), "estimated_distinct_businesses": len(unique_keys),
        "possible_duplicate_records": len(place_rows) - len(unique_keys),
        "website_urls_available": sum(bool(place.website) and not any(
            (urlsplit(place.website).hostname or "").casefold().endswith(host)
            for host in ("facebook.com", "instagram.com", "threads.net", "twitter.com", "x.com", "linkedin.com", "tiktok.com", "linktr.ee", "wa.me", "youtube.com", "youtu.be")
        ) for place in place_rows),
        "audited_records": sum(value for key, value in audit_statuses.items() if key != "not_audited"),
        "audit_statuses": dict(audit_statuses), "qualification_statuses": dict(statuses),
        "qualified_prospects": statuses["qualified"], "promising_candidates": statuses["promising"],
        "research_needed": statuses["research_needed"], "low_opportunity": statuses["low_opportunity"],
        "outside_target": statuses["outside_target"], "excluded": statuses["excluded"],
        "failed_or_restricted_audits": audit_statuses["failed"],
    }
    return {"data": {"scan_id": str(session.id), "profile_id": str(session.opportunity_profile_id),
                     "intent": intent, "behavior": intent.get("behavior", {
                         "service": "qualification_profile_and_service_projection",
                         "categories": "provider_taxonomy_query_and_qualification_filter",
                         "location": "provider_query_and_qualification_filter",
                         "indicators": "research_hints_only",
                         "preferred_channels": "qualification_priority_preference_only_no_consent",
                         "max_candidates": "bounded_permitted_candidates_ranked_before_result_limit",
                         "research_priority": "advisory_research_readiness_separate_from_qualification",
                     }), "summary": summary, "candidates": candidates},
            "meta": {"total": len(candidates)}, "errors": None}


@router.get("/{session_id}/leads")
async def get_scan_leads(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    scan = await db.scalar(select(SearchSession).where(SearchSession.id == session_id, SearchSession.user_id == user_id))
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    await require_regional_pilot_access(db, scan.regional_pilot_id)
    base = select(Place).join(search_session_places).where(
        search_session_places.c.session_id == session_id,
        Place.user_id == user_id,
        Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
    )
    candidates = (await db.execute(base.order_by(Place.created_at.desc()))).scalars().all()
    eligible = [
        place for place in candidates
        if can_analyze(place.source_provider, place.license_id, place.source_provenance)
    ]
    total = len(eligible)
    rows = eligible[offset:offset + limit]
    score_rows = (await db.execute(
        select(LeadScore).where(
            LeadScore.place_id.in_([place.id for place in rows]),
            LeadScore.rule_set_id == scan.rule_set_id,
        )
    )).scalars().all() if rows and scan.rule_set_id else []
    scores_by_place = {score.place_id: score for score in score_rows}
    payload = []
    for place in rows:
        score = scores_by_place.get(place.id)
        payload.append({
            "id": str(place.id), "name": place.name, "city": place.city,
            "country": place.country, "formatted_address": place.formatted_address,
            "website": place.website, "phone": place.phone,
            "rating": place.rating, "user_ratings_total": place.user_ratings_total,
            "score": score.normalized_score if score else None,
            "fired_rules": score.fired_rules or [] if score else [],
            "website_status": place.website_status,
            "field_states": place.field_states or {},
            "source_provider": place.source_provider,
            "external_provider_id": place.external_provider_id,
            "primary_category": place.primary_category,
            "secondary_categories": place.secondary_categories or [],
            "latitude": place.latitude,
            "longitude": place.longitude,
            "attribution": place.attribution,
            "license_id": place.license_id,
            "source_data_version": place.source_data_version,
            "field_states": place.field_states or {},
            "operating_status": place.operating_status,
        })
    return {"data": payload, "meta": {"total": total, "offset": offset, "limit": limit}, "errors": None}
