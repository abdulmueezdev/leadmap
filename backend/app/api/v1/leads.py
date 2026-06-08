from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from sqlalchemy import func
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.all_models import Place, LeadScore, EnrichmentResult, SuppressionEntry, OutreachDraft, Settings
import structlog

logger = structlog.get_logger("api")
router = APIRouter()

class LeadStatusUpdate(BaseModel):
    status: str

@router.get("")
async def get_leads(
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    status: Optional[str] = None,
    city: Optional[str] = None
):
    # Base query for leads for this user
    query = select(Place).where(Place.user_id == user_id)
    
    # Exclude suppressed places
    subq = select(SuppressionEntry.google_place_id).where(SuppressionEntry.user_id == user_id)
    query = query.where(Place.google_place_id.notin_(subq))
    
    # if status:
    #     query = query.where(Place.status == status)
    if city:
        query = query.where(Place.city.ilike(f"%{city}%"))
        
    # Get total count
    count_query = select(func.count()).select_from(query.subquery())
    total_res = await db.execute(count_query)
    total = total_res.scalar()

    # Get paginated data with scores
    query = query.options(selectinload(Place.score)).offset(skip).limit(limit)
    res = await db.execute(query)
    places = res.scalars().all()
    
    # We load standard info + highest score. For simplification we just take the first score or a specific rule set's score if provided.
    leads_data = []
    for p in places:
        score_val = p.score.normalized_score if p.score else 0
        leads_data.append({
            "id": str(p.id),
            "name": p.name,
            "city": p.city,
            "website": p.website,
            "phone": p.phone,
            "score": score_val
        })

    return {
        "data": leads_data,
        "meta": {
            "total": total,
            "skip": skip,
            "limit": limit
        },
        "errors": None
    }

@router.get("/{place_id}")
async def get_lead_details(
    place_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user)
):
    from app.models.all_models import LeadScore, EnrichmentResult
    query = select(Place, LeadScore, EnrichmentResult).outerjoin(
        LeadScore, Place.id == LeadScore.place_id
    ).outerjoin(
        EnrichmentResult, Place.id == EnrichmentResult.place_id
    ).where(Place.id == place_id, Place.user_id == user_id)
    
    res = await db.execute(query)
    row = res.first()
    
    if not row:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    place, score_obj, enrichment = row
    
    return {
        "data": {
            "id": str(place.id),
            "name": place.name,
            "city": place.city,
            "website": place.website,
            "phone": place.phone,
            "formatted_address": place.formatted_address,
            "rating": place.rating,
            "user_ratings_total": place.user_ratings_total,
            "score": score_obj.normalized_score if score_obj else 0,
            "fired_rules": score_obj.fired_rules if score_obj else [],
            "enrichment": {
                "success": enrichment.success if enrichment else False,
                "has_contact_form": enrichment.has_contact_form if enrichment else False,
                "emails_found": enrichment.emails_found if enrichment else [],
                "social_links": enrichment.social_links if enrichment else [],
                "tech_stack": enrichment.tech_stack if enrichment else {}
            }
        },
        "meta": None,
        "errors": None
    }

@router.patch("/{place_id}/status")
async def update_lead_status(
    place_id: UUID,
    request: LeadStatusUpdate,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user)
):
    place = await db.get(Place, place_id)
    if not place or place.user_id != user_id:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    place.status = request.status
    await db.commit()
    return {"data": {"id": str(place.id), "status": place.status}}

@router.post("/{place_id}/outreach-draft")
async def generate_outreach_draft(
    place_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user)
):
    place = await db.get(Place, place_id)
    if not place or place.user_id != user_id:
        raise HTTPException(status_code=404, detail="Lead not found")
        
    settings = await db.execute(select(Settings).where(Settings.user_id == user_id))
    settings_obj = settings.scalars().first()
    
    # Template Engine Logic
    OUTREACH_TEMPLATES = {
        "no_website": "Hi {name}, I noticed {business_name} doesn't have a website yet — a lot of {niche}s in {city} are missing out on new customers because of this. I build fast, modern sites that help local businesses get found. Would a quick 15-minute call be worth it? — {sender_name}",
        "poor_online_presence": "Hi {name}, I came across {business_name} on Google Maps and noticed your online presence has some room to grow. I specialize in helping {niche}s in {city} get more bookings through a better website. Happy to show you what I've built for similar businesses."
    }

    # Fetch top signal
    score_res = await db.execute(select(LeadScore).where(LeadScore.place_id == place_id))
    score = score_res.scalars().first()
    
    top_signal = "poor_online_presence"
    if score and score.fired_rules and len(score.fired_rules) > 0:
        # Fired rules is a list of dicts or just strings depending on phase 2 schema. 
        # In mock data, fired_rules = [{"rule_id": "rule_id", "name": "No Website", "weight": 50}]
        first_rule = score.fired_rules[0]
        if isinstance(first_rule, dict) and "website" in first_rule.get("name", "").lower():
            top_signal = "no_website"
        elif isinstance(first_rule, str) and "website" in first_rule.lower():
            top_signal = "no_website"
            
    template_key = top_signal if top_signal in OUTREACH_TEMPLATES else "poor_online_presence"
    
    niche_raw = "local business"
    if place.place_types and len(place.place_types) > 0:
        niche_raw = place.place_types[0]
    elif settings_obj and settings_obj.niche:
        niche_raw = settings_obj.niche
        
    niche = niche_raw.rstrip('s').replace('_', ' ').lower()
    
    city = place.city if place.city else "your area"
    sender_name = settings_obj.user_first_name if settings_obj and settings_obj.user_first_name else "[Your Name]"
    
    draft_text = OUTREACH_TEMPLATES[template_key].format(
        name="there",
        business_name=place.name,
        niche=niche,
        city=city,
        sender_name=sender_name
    )
    
    # Create and save draft
    draft = OutreachDraft(
        user_id=user_id,
        place_id=place_id,
        content=draft_text,
        tone=settings_obj.outreach_tone if settings_obj else "friendly_professional"
    )
    db.add(draft)
    await db.commit()
    await db.refresh(draft)
    
    return {"data": {"id": str(draft.id), "content": draft.content, "tone": draft.tone}}
