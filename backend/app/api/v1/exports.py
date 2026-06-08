from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID
import csv
import os

from app.core.database import get_db, AsyncSessionLocal
from app.core.auth import get_current_user
from app.models.all_models import ExportJob, Place, AuditLog
import structlog

logger = structlog.get_logger("api")
router = APIRouter()

class ExportCreate(BaseModel):
    place_ids: Optional[List[UUID]] = None

async def generate_csv(export_id: UUID, user_id: UUID, place_ids: Optional[List[UUID]]):
    async with AsyncSessionLocal() as db:
        export_job = await db.get(ExportJob, export_id)
        if not export_job:
            return
            
        try:
            query = select(Place).where(Place.user_id == user_id).options(selectinload(Place.score))
            if place_ids:
                query = query.where(Place.id.in_(place_ids))
                
            res = await db.execute(query)
            places = res.scalars().all()
            
            filename = f"export_{export_job.id}.csv"
            filepath = os.path.join("/tmp", filename)
            
            with open(filepath, "w", newline="") as f:
                writer = csv.writer(f)
                writer.writerow(["name", "city", "phone", "website", "score", "fired_rules", "google_maps_url"])
                
                for p in places:
                    score_val = p.score.normalized_score if p.score else 0
                    fired_rules = ",".join(p.score.fired_rules) if p.score and p.score.fired_rules else ""
                    google_maps_url = f"https://www.google.com/maps/place/?q=place_id:{p.google_place_id}"
                    
                    writer.writerow([
                        p.name,
                        p.city,
                        p.phone,
                        p.website,
                        score_val,
                        fired_rules,
                        google_maps_url
                    ])
            
            export_job.file_url = filepath
            export_job.status = "completed"
            await db.commit()
        except Exception as e:
            export_job.status = "failed"
            await db.commit()
            logger.error("export_failed", error=str(e), job_id=str(export_job.id))

@router.post("")
async def create_export(req: ExportCreate, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    job = ExportJob(user_id=user_id, status="pending")
    db.add(job)
    
    audit = AuditLog(user_id=user_id, action="export_created", details={"place_ids": [str(pid) for pid in req.place_ids] if req.place_ids else "all"})
    db.add(audit)
    
    await db.commit()
    await db.refresh(job)
    
    background_tasks.add_task(generate_csv, job.id, user_id, req.place_ids)
    
    return {"data": {"id": str(job.id), "status": job.status}}

@router.get("/{id}/download")
async def download_export(id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    job = await db.get(ExportJob, id)
    if not job or job.user_id != user_id:
        raise HTTPException(status_code=404, detail="Export not found")
        
    if job.status != "completed" or not job.file_url:
        raise HTTPException(status_code=400, detail=f"Export is {job.status}")
        
    if not os.path.exists(job.file_url):
        raise HTTPException(status_code=404, detail="File not found on server")
        
    return FileResponse(path=job.file_url, filename=f"leadmap_export_{id}.csv", media_type="text/csv")
