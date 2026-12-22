"""Tenant-scoped manual prospect management on canonical business records."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from typing import Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.v1.pilot_access import require_regional_pilot_access, require_user_pilot_access
from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.all_models import (
    Place, Prospect, ProspectActivity, Proposal, QualificationProfile,
    QualificationResult, SuppressionEntry,
)
from app.services.data_policy import can_analyze
from app.services.qualification_store import inputs as current_qualification_inputs
from app.services.website_intelligence.recommendations import SERVICES

router = APIRouter()

STAGE_LABELS = {
    "saved_for_research": "Saved for research",
    "research_in_progress": "Research in progress",
    "research_reviewed": "Research reviewed",
    "contact_planned": "Contact planned",
    "contacted": "Contacted",
    "in_discussion": "In discussion",
    "proposal_prepared": "Proposal prepared",
    "won": "Won",
    "lost": "Lost",
    "archived": "Archived",
}
STAGE_TRANSITIONS = {
    "saved_for_research": {"research_in_progress"},
    "research_in_progress": {"saved_for_research", "research_reviewed"},
    "research_reviewed": {"research_in_progress", "contact_planned", "won", "lost"},
    "contact_planned": {"research_reviewed", "contacted"},
    "contacted": {"research_reviewed", "in_discussion", "lost"},
    "in_discussion": {"contacted", "proposal_prepared", "won", "lost"},
    "proposal_prepared": {"in_discussion", "won", "lost"},
    "won": set(),
    "lost": set(),
    "archived": set(),
}
PRIORITIES = {"low", "normal", "high"}


class ProspectPatch(BaseModel):
    version: int = Field(ge=1)
    priority: Literal["low", "normal", "high"] | None = None
    service_interests: list[str] | None = Field(default=None, max_length=9)
    dismissed_suggestions: list[str] | None = Field(default=None, max_length=9)
    project_considerations: str | None = Field(default=None, max_length=2000)
    next_action: str | None = Field(default=None, max_length=500)
    follow_up_at: datetime | None = None

    @field_validator("service_interests")
    @classmethod
    def services_are_known_and_unique(cls, value):
        if value is not None and (len(value) != len(set(value)) or any(item not in SERVICES for item in value)):
            raise ValueError("Service interests must be unique services from the LeadMap catalog")
        return value

    @field_validator("dismissed_suggestions")
    @classmethod
    def dismissed_services_are_known_and_unique(cls, value):
        if value is not None and (len(value) != len(set(value)) or any(item not in SERVICES for item in value)):
            raise ValueError("Dismissed suggestions must be unique services from the LeadMap catalog")
        return value

    @field_validator("project_considerations")
    @classmethod
    def clean_project_considerations(cls, value):
        if value is not None:
            value = value.strip()
        return value

    @field_validator("next_action")
    @classmethod
    def trim_next_action(cls, value):
        if value is not None:
            value = value.strip()
            if not value:
                return None
        return value

    @field_validator("follow_up_at")
    @classmethod
    def follow_up_must_include_timezone(cls, value):
        if value is not None and (value.tzinfo is None or value.utcoffset() is None):
            raise ValueError("Follow-up dates must include a timezone")
        return value.astimezone(timezone.utc) if value else value


class StageUpdate(BaseModel):
    stage: Literal[
        "saved_for_research", "research_in_progress", "research_reviewed", "contact_planned",
        "contacted", "in_discussion", "proposal_prepared", "won", "lost",
    ]
    version: int = Field(ge=1)


class NoteCreate(BaseModel):
    note: str = Field(min_length=1, max_length=3000)

    @field_validator("note")
    @classmethod
    def trim_note(cls, value):
        value = value.strip()
        if not value:
            raise ValueError("Note must contain text")
        return value


def _suppressed(place: Place, user_id: UUID):
    return select(SuppressionEntry.id).where(
        SuppressionEntry.user_id == user_id,
        SuppressionEntry.source_provider == place.source_provider,
        or_(
            and_(SuppressionEntry.external_provider_id.is_not(None),
                 SuppressionEntry.external_provider_id == place.external_provider_id),
            and_(SuppressionEntry.google_place_id.is_not(None),
                 SuppressionEntry.google_place_id == place.google_place_id),
        ),
    ).exists()


def _prospect_payload(prospect: Prospect, place: Place) -> dict[str, Any]:
    return {
        "id": str(prospect.id), "place_id": str(prospect.place_id), "name": place.name,
        "city": place.city, "category": place.primary_category, "website": place.website,
        "website_association_status": place.website_association_status,
        "operating_status": place.operating_status, "source_provider": place.source_provider,
        "source_data_version": place.source_data_version, "license_id": place.license_id,
        "attribution": place.attribution, "collected_at": place.collected_at.isoformat() if place.collected_at else None,
        "stage": prospect.stage, "stage_label": STAGE_LABELS[prospect.stage],
        "priority": prospect.priority, "service_interests": prospect.service_interests or [],
        "dismissed_suggestions": prospect.dismissed_suggestions or [],
        "project_considerations": prospect.project_considerations or "",
        "next_action": prospect.next_action,
        "follow_up_at": prospect.follow_up_at.astimezone(timezone.utc).isoformat() if prospect.follow_up_at else None,
        "archived_from_stage": prospect.archived_from_stage, "version": prospect.version,
        "created_at": prospect.created_at.isoformat() if prospect.created_at else None,
        "updated_at": prospect.updated_at.isoformat() if prospect.updated_at else None,
        "user_entered_fields_are_independent_evidence": False,
    }


async def _get_visible_prospect(db: AsyncSession, user_id: UUID, prospect_id: UUID, *, lock=False):
    query = select(Prospect, Place).join(
        Place, and_(Place.id == Prospect.place_id, Place.user_id == Prospect.user_id)
    ).where(
        Prospect.id == prospect_id, Prospect.user_id == user_id,
        Place.user_id == user_id, Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
        ~_suppressed(Place, user_id),
    )
    if lock:
        query = query.with_for_update(of=Prospect)
    row = (await db.execute(query)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Prospect not found")
    prospect, place = row
    if not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Prospect not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    return prospect, place


def _activity(prospect: Prospect, event_type: str, payload: dict[str, Any] | None = None) -> ProspectActivity:
    return ProspectActivity(
        user_id=prospect.user_id, prospect_id=prospect.id, place_id=prospect.place_id,
        regional_pilot_id=prospect.regional_pilot_id, event_type=event_type,
        payload=payload or {}, actor_kind="user", created_at=datetime.now(timezone.utc),
    )


@router.get("")
async def list_prospects(
    db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user),
    search: str | None = Query(None, max_length=120),
    stage: str | None = Query(None, max_length=32), priority: str | None = Query(None, max_length=16),
    service: str | None = Query(None, max_length=80), follow_up: Literal["due", "upcoming"] | None = None,
    include_archived: bool = False, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=200),
):
    await require_user_pilot_access(db, user_id, Place)
    if stage is not None and stage not in STAGE_LABELS:
        raise HTTPException(status_code=422, detail="Unsupported pipeline stage")
    if priority is not None and priority not in PRIORITIES:
        raise HTTPException(status_code=422, detail="Unsupported user priority")
    if service is not None and service not in SERVICES:
        raise HTTPException(status_code=422, detail="Unsupported service interest")
    query = select(Prospect, Place).join(
        Place, and_(Place.id == Prospect.place_id, Place.user_id == Prospect.user_id)
    ).where(
        Prospect.user_id == user_id, Place.user_id == user_id,
        Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
        ~_suppressed(Place, user_id),
    )
    if stage:
        query = query.where(Prospect.stage == stage)
    elif not include_archived:
        query = query.where(Prospect.stage != "archived")
    if priority:
        query = query.where(Prospect.priority == priority)
    if service:
        query = query.where(Prospect.service_interests.contains([service]))
    if search:
        needle = f"%{search.strip()}%"
        query = query.where(or_(Place.name.ilike(needle), Place.city.ilike(needle), Place.primary_category.ilike(needle)))
    now = datetime.now(timezone.utc)
    if follow_up == "due":
        query = query.where(Prospect.follow_up_at.is_not(None), Prospect.follow_up_at <= now)
    elif follow_up == "upcoming":
        query = query.where(Prospect.follow_up_at > now, Prospect.follow_up_at <= now + timedelta(days=7))
    count = await db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = (await db.execute(query.order_by(Prospect.updated_at.desc(), Prospect.id).offset(offset).limit(limit))).all()
    visible = [
        _prospect_payload(prospect, place) for prospect, place in rows
        if can_analyze(place.source_provider, place.license_id, place.source_provenance)
    ]
    return {"data": visible, "meta": {"total": count, "offset": offset, "limit": limit}, "errors": None}


@router.post("/from-place/{place_id}")
async def save_prospect(
    place_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user),
):
    place = await db.scalar(select(Place).where(
        Place.id == place_id, Place.user_id == user_id,
        Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
        ~_suppressed(Place, user_id),
    ).with_for_update())
    if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Business is not available for prospect management")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    existing = await db.scalar(select(Prospect).where(
        Prospect.user_id == user_id, Prospect.place_id == place.id,
    ).with_for_update())
    if existing:
        return {"data": _prospect_payload(existing, place), "meta": {"created": False}, "errors": None}
    now = datetime.now(timezone.utc)
    prospect = Prospect(
        user_id=user_id, place_id=place.id, regional_pilot_id=place.regional_pilot_id,
        stage="saved_for_research", priority="normal", service_interests=[], version=1,
        created_at=now, updated_at=now,
    )
    db.add(prospect)
    await db.flush()
    db.add(_activity(prospect, "created", {"stage": "saved_for_research", "source": "user_action"}))
    await db.commit()
    return {"data": _prospect_payload(prospect, place), "meta": {"created": True}, "errors": None}


@router.get("/dashboard")
async def prospect_dashboard(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    await require_user_pilot_access(db, user_id, Place)
    base = select(Prospect, Place).join(
        Place, and_(Place.id == Prospect.place_id, Place.user_id == Prospect.user_id)
    ).where(Prospect.user_id == user_id, Place.user_id == user_id,
            Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True), ~_suppressed(Place, user_id))
    rows = (await db.execute(base)).all()
    visible = [(prospect, place) for prospect, place in rows
               if can_analyze(place.source_provider, place.license_id, place.source_provenance)]
    now = datetime.now(timezone.utc)
    counts: dict[str, int] = {key: 0 for key in STAGE_LABELS}
    for prospect, _ in visible:
        counts[prospect.stage] = counts.get(prospect.stage, 0) + 1
    active = [(prospect, place) for prospect, place in visible if prospect.stage != "archived"]
    active_ids = [prospect.id for prospect, _ in active]
    active_place_ids = [place.id for _, place in active]
    due = [(prospect, place) for prospect, place in active
           if prospect.follow_up_at and prospect.follow_up_at <= now]
    upcoming = [(prospect, place) for prospect, place in active
                if prospect.follow_up_at and now < prospect.follow_up_at <= now + __import__("datetime").timedelta(days=7)]
    latest_ranked = select(
        QualificationResult.id.label("result_id"),
        func.row_number().over(
            partition_by=(QualificationResult.place_id, QualificationResult.profile_id),
            order_by=(QualificationResult.calculated_at.desc(), QualificationResult.id.desc()),
        ).label("rank"),
    ).where(
        QualificationResult.user_id == user_id,
        QualificationResult.place_id.in_([place.id for _, place in active]) if active else False,
    ).subquery()
    current_result_rows = (await db.execute(
        select(QualificationResult, QualificationProfile)
        .join(latest_ranked, latest_ranked.c.result_id == QualificationResult.id)
        .join(QualificationProfile, and_(QualificationProfile.id == QualificationResult.profile_id,
                                         QualificationProfile.user_id == QualificationResult.user_id))
        .where(latest_ranked.c.rank == 1, QualificationResult.status == "qualified")
    )).all() if active else []
    places_by_id = {place.id: place for _, place in active}
    qualified_ids = set()
    for result, profile in current_result_rows:
        place = places_by_id.get(result.place_id)
        if place is None or result.place_id in qualified_ids:
            continue
        if result.expires_at and result.expires_at <= now.replace(tzinfo=None):
            continue
        _, current_digest, _ = await current_qualification_inputs(
            db, user_id, place, profile, now.replace(tzinfo=None),
        )
        if current_digest == result.input_digest:
            qualified_ids.add(place.id)
    recent = []
    if active_ids:
        activity_rows = (await db.execute(
            select(ProspectActivity, Place.name).join(Prospect, Prospect.id == ProspectActivity.prospect_id)
            .join(Place, and_(Place.id == Prospect.place_id, Place.user_id == Prospect.user_id))
            .where(Prospect.user_id == user_id, Prospect.id.in_(active_ids),
                   ProspectActivity.user_id == user_id, Place.user_id == user_id,
                   ~_suppressed(Place, user_id))
            .order_by(ProspectActivity.created_at.desc()).limit(12)
        )).all()
        recent = [{"id": str(event.id), "prospect_id": str(event.prospect_id), "place_id": str(event.place_id),
                   "business_name": name, "event_type": event.event_type,
                   "created_at": event.created_at.isoformat(), "source": "user_entered"}
                  for event, name in activity_rows]
    research_next_actions = [
        {"prospect_id": str(prospect.id), "place_id": str(place.id), "business_name": place.name,
         "stage": prospect.stage, "next_action": prospect.next_action,
         "updated_at": prospect.updated_at.isoformat(), "source": "user_entered"}
        for prospect, place in sorted(active, key=lambda pair: pair[0].updated_at, reverse=True)
        if prospect.next_action
    ][:8]
    recently_updated = [
        {"prospect_id": str(prospect.id), "place_id": str(place.id), "business_name": place.name,
         "stage": prospect.stage, "updated_at": prospect.updated_at.isoformat()}
        for prospect, place in sorted(active, key=lambda pair: pair[0].updated_at, reverse=True)[:8]
    ]
    proposal_scope = (
        Proposal.user_id == user_id,
        Proposal.status == "draft",
        Proposal.archived_at.is_(None),
        Proposal.prospect_id.in_(active_ids) if active_ids else False,
        Proposal.place_id.in_(active_place_ids) if active_place_ids else False,
    )
    draft_proposal_count = await db.scalar(
        select(func.count(Proposal.id)).select_from(Proposal)
        .join(Place, and_(Place.id == Proposal.place_id, Place.user_id == Proposal.user_id))
        .where(*proposal_scope, Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
               ~_suppressed(Place, user_id))
    ) or 0
    draft_proposal_rows = (await db.execute(
        select(Proposal.id, Proposal.prospect_id, Proposal.place_id, Proposal.title,
               Proposal.updated_at, Place.name)
        .join(Place, and_(Place.id == Proposal.place_id, Place.user_id == Proposal.user_id))
        .where(*proposal_scope, Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
               ~_suppressed(Place, user_id))
        .order_by(Proposal.updated_at.desc(), Proposal.id.desc()).limit(8)
    )).all() if active_ids else []
    draft_proposals = [
        {"id": str(proposal_id), "prospect_id": str(prospect_id), "place_id": str(place_id),
         "title": title, "business_name": name, "updated_at": updated_at.isoformat()}
        for proposal_id, prospect_id, place_id, title, updated_at, name in draft_proposal_rows
    ]
    def brief(items):
        return [{"id": str(prospect.id), "place_id": str(prospect.place_id), "business_name": place.name,
                 "stage": prospect.stage, "follow_up_at": prospect.follow_up_at.isoformat()}
                for prospect, place in sorted(items, key=lambda pair: pair[0].follow_up_at)[:8]]
    return {"data": {
        "active_prospects": len(active), "saved_prospects": len(active),
        "prospects_requiring_research": counts["saved_for_research"] + counts["research_in_progress"],
        "research_in_progress": counts["research_in_progress"],
        "research_awaiting_review": counts["saved_for_research"] + counts["research_in_progress"],
        "due_follow_ups": len(due), "overdue_follow_ups": sum(1 for prospect, _ in due if prospect.follow_up_at < now),
        "upcoming_follow_ups": len(upcoming), "stage_counts": counts,
        "draft_proposal_count": draft_proposal_count, "draft_proposals": draft_proposals,
        "research_next_actions": research_next_actions, "recently_updated_prospects": recently_updated,
        "evidence_qualified_opportunities": len(qualified_ids),
        "due_items": brief(due), "upcoming_items": brief(upcoming), "recent_activity": recent,
    }, "meta": None, "errors": None}


@router.get("/by-place/{place_id}")
async def get_prospect_for_place(
    place_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user),
):
    place = await db.scalar(select(Place).where(
        Place.id == place_id, Place.user_id == user_id,
        Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True), ~_suppressed(Place, user_id),
    ))
    if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Business is not available for prospect management")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    prospect = await db.scalar(select(Prospect).where(
        Prospect.user_id == user_id, Prospect.place_id == place.id,
    ))
    return {"data": _prospect_payload(prospect, place) if prospect else None,
            "meta": None, "errors": None}


@router.get("/{prospect_id}")
async def get_prospect(prospect_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id)
    events = (await db.scalars(select(ProspectActivity).where(
        ProspectActivity.prospect_id == prospect.id, ProspectActivity.user_id == user_id,
    ).order_by(ProspectActivity.created_at.desc()).limit(100))).all()
    data = _prospect_payload(prospect, place)
    data["business"] = {
        "address": place.formatted_address, "phone": place.phone, "website": place.website,
        "website_status": place.website_status, "website_identity_evidence": place.website_identity_evidence or {},
        "website_source": place.website_source, "provider_confidence": place.provider_confidence,
        "operating_status": place.operating_status, "source_provider": place.source_provider,
        "external_provider_id": place.external_provider_id, "license_id": place.license_id,
        "attribution": place.attribution, "source_data_version": place.source_data_version,
        "collected_at": place.collected_at.isoformat() if place.collected_at else None,
    }
    data["activity"] = [{"id": str(event.id), "event_type": event.event_type,
                         "payload": event.payload, "created_at": event.created_at.isoformat(),
                         "source": "user_entered"} for event in events]
    return {"data": data, "meta": None, "errors": None}


@router.patch("/{prospect_id}")
async def update_prospect(
    prospect_id: UUID, request: ProspectPatch, db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    if request.version != prospect.version:
        raise HTTPException(status_code=409, detail="Prospect changed elsewhere. Refresh and retry your update.")
    changes = []
    supplied = request.model_fields_set
    for field, event_type in (("priority", "priority_changed"),
                              ("service_interests", "service_interests_changed"),
                              ("dismissed_suggestions", "commercial_preferences_changed"),
                              ("project_considerations", "commercial_preferences_changed"),
                              ("next_action", "next_action_changed"),
                              ("follow_up_at", "follow_up_changed")):
        if field not in supplied:
            continue
        value = getattr(request, field)
        if field in {"service_interests", "dismissed_suggestions"}:
            value = list(dict.fromkeys(value or []))
        elif field == "priority" and value is None:
            continue
        old = getattr(prospect, field)
        if old != value:
            if field == "follow_up_at" and value is not None:
                value = value.astimezone(timezone.utc)
            setattr(prospect, field, value)
            changes.append((event_type, {"field": field, "value": value.isoformat() if hasattr(value, "isoformat") else value}))
    if changes:
        prospect.version += 1
        prospect.updated_at = datetime.now(timezone.utc)
        for event_type, payload in changes:
            db.add(_activity(prospect, event_type, payload))
        await db.commit()
        await db.refresh(prospect)
    return {"data": _prospect_payload(prospect, place), "meta": None, "errors": None}


@router.post("/{prospect_id}/stage")
async def update_stage(
    prospect_id: UUID, request: StageUpdate, db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    if prospect.stage == "archived":
        raise HTTPException(status_code=409, detail="Restore this prospect before changing its stage")
    if request.version != prospect.version:
        raise HTTPException(status_code=409, detail="Prospect changed elsewhere. Refresh and retry your update.")
    if request.stage != prospect.stage:
        if request.stage not in STAGE_TRANSITIONS[prospect.stage]:
            raise HTTPException(status_code=422, detail="That manual pipeline transition is not allowed")
        previous = prospect.stage
        prospect.stage = request.stage
        prospect.version += 1
        prospect.updated_at = datetime.now(timezone.utc)
        db.add(_activity(prospect, "stage_changed", {"from": previous, "to": prospect.stage,
                                                      "label": STAGE_LABELS[prospect.stage],
                                                      "source": "explicit_user_action"}))
        await db.commit()
        await db.refresh(prospect)
    return {"data": _prospect_payload(prospect, place), "meta": None, "errors": None}


@router.post("/{prospect_id}/notes")
async def add_note(
    prospect_id: UUID, request: NoteCreate, db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    db.add(_activity(prospect, "note_added", {"note": request.note, "source": "user_entered_not_independent_evidence"}))
    prospect.version += 1
    prospect.updated_at = datetime.now(timezone.utc)
    await db.commit()
    await db.refresh(prospect)
    return {"data": _prospect_payload(prospect, place), "meta": None, "errors": None}


@router.post("/{prospect_id}/archive")
async def archive_prospect(prospect_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    if prospect.stage != "archived":
        prospect.archived_from_stage = prospect.stage
        prospect.stage = "archived"
        prospect.version += 1
        prospect.updated_at = datetime.now(timezone.utc)
        db.add(_activity(prospect, "archived", {"from": prospect.archived_from_stage}))
        await db.commit()
        await db.refresh(prospect)
    return {"data": _prospect_payload(prospect, place), "meta": None, "errors": None}


@router.post("/{prospect_id}/restore")
async def restore_prospect(prospect_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    prospect, place = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    if prospect.stage == "archived":
        restored = prospect.archived_from_stage or "saved_for_research"
        if restored not in STAGE_TRANSITIONS or restored == "archived":
            restored = "saved_for_research"
        prospect.stage = restored
        prospect.archived_from_stage = None
        prospect.version += 1
        prospect.updated_at = datetime.now(timezone.utc)
        db.add(_activity(prospect, "restored", {"to": restored}))
        await db.commit()
        await db.refresh(prospect)
    return {"data": _prospect_payload(prospect, place), "meta": None, "errors": None}


@router.delete("/{prospect_id}")
async def delete_prospect(prospect_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    prospect, _ = await _get_visible_prospect(db, user_id, prospect_id, lock=True)
    await db.delete(prospect)
    await db.commit()
    return {"data": {"deleted": True}, "meta": None, "errors": None}
