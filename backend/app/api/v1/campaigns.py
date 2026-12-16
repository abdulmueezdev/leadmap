from typing import List
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.all_models import Campaign, CampaignLead, Place
from app.services.data_policy import can_analyze

router = APIRouter()


class CampaignCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)


class CampaignAddLeads(BaseModel):
    place_ids: List[UUID] = Field(min_length=1, max_length=500)


@router.get("")
async def get_campaigns(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rows = (await db.execute(select(Campaign).where(Campaign.user_id == user_id).order_by(Campaign.created_at.desc()))).scalars().all()
    return {"data": [{"id": str(c.id), "name": c.name, "status": c.status} for c in rows], "meta": None, "errors": None}


@router.post("")
async def create_campaign(req: CampaignCreate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    campaign = Campaign(user_id=user_id, name=req.name.strip(), status="draft")
    db.add(campaign)
    await db.commit()
    await db.refresh(campaign)
    return {"data": {"id": str(campaign.id), "name": campaign.name}, "meta": None, "errors": None}


@router.post("/{campaign_id}/leads")
async def add_leads_to_campaign(campaign_id: UUID, req: CampaignAddLeads, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    campaign = await db.scalar(select(Campaign).where(Campaign.id == campaign_id, Campaign.user_id == user_id))
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    place_ids = list(dict.fromkeys(req.place_ids))
    places = (await db.execute(select(Place).where(
        Place.user_id == user_id, Place.id.in_(place_ids),
        Place.retention_allowed.is_(True), Place.analysis_allowed.is_(True),
    ))).scalars().all()
    allowed_ids = [
        place.id for place in places
        if can_analyze(place.source_provider, place.license_id, place.source_provenance)
    ]
    if len(allowed_ids) != len(place_ids):
        raise HTTPException(status_code=404, detail="Lead not found")
    statement = insert(CampaignLead).values([
        {"campaign_id": campaign_id, "place_id": place_id, "status": "new"}
        for place_id in allowed_ids
    ]).on_conflict_do_nothing(index_elements=[CampaignLead.campaign_id, CampaignLead.place_id])
    result = await db.execute(statement)
    await db.commit()
    return {"data": {"success": True, "added": max(result.rowcount or 0, 0)}, "meta": None, "errors": None}


@router.get("/{campaign_id}/leads")
async def get_campaign_leads(campaign_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    campaign = await db.scalar(select(Campaign).where(Campaign.id == campaign_id, Campaign.user_id == user_id).options(
        selectinload(Campaign.leads).selectinload(CampaignLead.place)
    ))
    if not campaign:
        raise HTTPException(status_code=404, detail="Campaign not found")
    return {"data": [{"place_id": str(cl.place_id), "name": cl.place.name, "status": cl.status}
                      for cl in campaign.leads
                      if cl.place.retention_allowed and cl.place.analysis_allowed
                      and can_analyze(cl.place.source_provider, cl.place.license_id, cl.place.source_provenance)], "meta": None, "errors": None}
