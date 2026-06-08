from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.all_models import Campaign, CampaignLead, Place
import structlog

logger = structlog.get_logger("api")
router = APIRouter()

class CampaignCreate(BaseModel):
    name: str

class CampaignAddLeads(BaseModel):
    place_ids: List[UUID]

@router.get("")
async def get_campaigns(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    res = await db.execute(select(Campaign).where(Campaign.user_id == user_id))
    campaigns = res.scalars().all()
    return {"data": [{"id": str(c.id), "name": c.name, "status": c.status} for c in campaigns]}

@router.post("")
async def create_campaign(req: CampaignCreate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    campaign = Campaign(user_id=user_id, name=req.name, status="draft")
    db.add(campaign)
    await db.commit()
    return {"data": {"id": str(campaign.id), "name": campaign.name}}

@router.post("/{id}/leads")
async def add_leads_to_campaign(id: UUID, req: CampaignAddLeads, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    campaign = await db.get(Campaign, id)
    if not campaign or campaign.user_id != user_id:
        raise HTTPException(status_code=404, detail="Campaign not found")
        
    added = 0
    for place_id in req.place_ids:
        place = await db.get(Place, place_id)
        if place and place.user_id == user_id:
            # Check if already in campaign
            cl_res = await db.execute(select(CampaignLead).where(CampaignLead.campaign_id == campaign.id, CampaignLead.place_id == place.id))
            if not cl_res.scalars().first():
                cl = CampaignLead(campaign_id=campaign.id, place_id=place.id, status="pending")
                db.add(cl)
                added += 1
                
    await db.commit()
    return {"data": {"success": True, "added": added}}

@router.get("/{id}/leads")
async def get_campaign_leads(id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    campaign = await db.get(Campaign, id, options=[selectinload(Campaign.leads).selectinload(CampaignLead.place)])
    if not campaign or campaign.user_id != user_id:
        raise HTTPException(status_code=404, detail="Campaign not found")
        
    return {"data": [{"place_id": str(cl.place_id), "name": cl.place.name, "status": cl.status} for cl in campaign.leads]}
