from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.all_models import SuppressionEntry, AuditLog
import structlog

logger = structlog.get_logger("api")
router = APIRouter()

class SuppressionCreate(BaseModel):
    place_id: UUID
    reason: Optional[str] = None

@router.get("")
async def get_suppressions(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    res = await db.execute(select(SuppressionEntry).where(SuppressionEntry.user_id == user_id))
    entries = res.scalars().all()
    return {"data": [{"id": str(e.id), "place_id": e.external_provider_id or e.google_place_id, "source_provider": e.source_provider, "business_name": e.business_name, "reason": e.reason} for e in entries], "meta": None, "errors": None}

@router.post("")
async def create_suppression(req: SuppressionCreate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    from app.models.all_models import Place
    place = await db.get(Place, req.place_id)
    if not place or place.user_id != user_id:
        raise HTTPException(status_code=404, detail="Place not found")

    existing = await db.scalar(select(SuppressionEntry).where(
        SuppressionEntry.user_id == user_id,
        SuppressionEntry.source_provider == place.source_provider,
        SuppressionEntry.external_provider_id == place.external_provider_id,
    ))
    if existing:
        return {"data": {"id": str(existing.id), "external_provider_id": existing.external_provider_id}, "meta": None, "errors": None}
        
    entry = SuppressionEntry(
        user_id=user_id,
        google_place_id=place.google_place_id,
        source_provider=place.source_provider,
        external_provider_id=place.external_provider_id,
        business_name=place.name,
        reason=req.reason
    )
    db.add(entry)
    
    audit = AuditLog(user_id=user_id, action="suppression_created",
                     details={"source_provider": place.source_provider,
                              "external_provider_id": place.external_provider_id, "reason": req.reason},
                     regional_pilot_id=place.regional_pilot_id)
    db.add(audit)
    
    await db.commit()
    return {"data": {"id": str(entry.id), "external_provider_id": entry.external_provider_id}, "meta": None, "errors": None}

@router.delete("/{id}")
async def delete_suppression(id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    entry = await db.get(SuppressionEntry, id)
    if not entry or entry.user_id != user_id:
        raise HTTPException(status_code=404, detail="Suppression entry not found")
    await db.delete(entry)
    await db.commit()
    return {"data": {"success": True}}


@router.delete("")
async def clear_suppressions(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    entries = await db.execute(select(SuppressionEntry).where(SuppressionEntry.user_id == user_id))
    for entry in entries.scalars().all():
        await db.delete(entry)
    await db.commit()
    return {"data": {"success": True}, "meta": None, "errors": None}
