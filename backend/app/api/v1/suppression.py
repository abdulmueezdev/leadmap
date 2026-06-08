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
    return {"data": [{"id": str(e.id), "domain_or_place_id": e.domain_or_place_id, "reason": e.reason} for e in entries]}

@router.post("")
async def create_suppression(req: SuppressionCreate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    from app.models.all_models import Place
    place = await db.get(Place, req.place_id)
    if not place or place.user_id != user_id:
        raise HTTPException(status_code=404, detail="Place not found")
        
    entry = SuppressionEntry(
        user_id=user_id,
        google_place_id=place.google_place_id,
        business_name=place.name,
        reason=req.reason
    )
    db.add(entry)
    
    audit = AuditLog(user_id=user_id, action="suppression_created", details={"google_place_id": place.google_place_id, "reason": req.reason})
    db.add(audit)
    
    await db.commit()
    return {"data": {"id": str(entry.id), "google_place_id": entry.google_place_id}}

@router.delete("/{id}")
async def delete_suppression(id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    entry = await db.get(SuppressionEntry, id)
    if not entry or entry.user_id != user_id:
        raise HTTPException(status_code=404, detail="Suppression entry not found")
    await db.delete(entry)
    await db.commit()
    return {"data": {"success": True}}
