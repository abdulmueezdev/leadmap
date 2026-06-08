from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel
from typing import Optional
from uuid import UUID

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.all_models import SearchSession, AuditLog
from app.tasks.scan_task import enqueue_scan
import structlog

logger = structlog.get_logger("api")
router = APIRouter()

class ScanCreateRequest(BaseModel):
    query: str
    city: str
    rule_set_id: Optional[UUID] = None
    mock_data_mode: Optional[bool] = False
    max_results: Optional[int] = 20

@router.post("")
async def create_scan(
    request: ScanCreateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user)
):
    session = SearchSession(
        user_id=user_id,
        query=request.query,
        city=request.city,
        status="pending",
        rule_set_id=request.rule_set_id
    )
    db.add(session)
    
    audit = AuditLog(user_id=user_id, action="scan_started", details={"query": request.query, "city": request.city})
    db.add(audit)
    
    await db.commit()
    await db.refresh(session)
    
    # Enqueue task
    enqueue_scan(str(session.id))
    
    logger.info("Scan created and enqueued", session_id=str(session.id), query=request.query)
    
    return {
        "data": {
            "id": str(session.id),
            "status": session.status,
            "total_places": session.places_fetched,
            "enriched_count": session.places_enriched,
            "scored_count": session.places_scored,
            "query": session.query,
            "city": session.city
        },
        "meta": None,
        "errors": None
    }

@router.get("/{session_id}")
async def get_scan_status(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user)
):
    session = await db.get(SearchSession, session_id)
    if not session or session.user_id != user_id:
        raise HTTPException(status_code=404, detail="Scan not found")
        
    return {
        "data": {
            "id": str(session.id),
            "status": session.status,
            "total_places": session.places_fetched,
            "enriched_count": session.places_enriched,
            "scored_count": session.places_scored,
            "query": session.query,
            "city": session.city
        },
        "meta": None,
        "errors": None
    }
