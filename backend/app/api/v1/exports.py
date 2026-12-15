import csv
import io
from datetime import datetime
from typing import List, Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db, AsyncSessionLocal
from app.models.all_models import AuditLog, ExportJob, LeadScore, Place, RuleSet, SearchSession, search_session_places

logger = structlog.get_logger("api.exports")
router = APIRouter()


class ExportCreate(BaseModel):
    place_ids: Optional[List[UUID]] = None
    scan_id: Optional[UUID] = None
    score_min: Optional[int] = Field(None, ge=0, le=100)
    score_max: Optional[int] = Field(None, ge=0, le=100)


def _csv_cell(value):
    if value is None:
        return ""
    text = str(value)
    if text.startswith(("=", "+", "-", "@", "\t", "\r")):
        return "'" + text
    return text


async def _scope_query(db: AsyncSession, user_id: UUID, criteria: dict):
    query = select(Place)
    scan_id = criteria.get("scan_id")
    rule_set_id = None
    if scan_id:
        scan = await db.scalar(select(SearchSession).where(SearchSession.id == scan_id, SearchSession.user_id == user_id))
        if not scan:
            return None, None
        query = query.join(search_session_places, search_session_places.c.place_id == Place.id).where(
            search_session_places.c.session_id == scan.id
        )
        rule_set_id = scan.rule_set_id
    else:
        rule_set_id = await db.scalar(select(RuleSet.id).where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True)))
    query = query.where(Place.user_id == user_id)
    if criteria.get("place_ids"):
        query = query.where(Place.id.in_([UUID(value) for value in criteria["place_ids"]]))
    if not rule_set_id and (criteria.get("score_min") is not None or criteria.get("score_max") is not None):
        return query.where(False), None
    if rule_set_id:
        score_value = select(LeadScore.normalized_score).where(
            LeadScore.place_id == Place.id,
            LeadScore.rule_set_id == rule_set_id,
        ).limit(1).scalar_subquery()
        if criteria.get("score_min") is not None:
            query = query.where(score_value >= criteria["score_min"])
        if criteria.get("score_max") is not None:
            query = query.where(score_value <= criteria["score_max"])
        query = query.options(selectinload(Place.scores))
    return query.order_by(Place.created_at.desc()).limit(10001), rule_set_id


async def generate_csv(export_id: UUID, user_id: UUID):
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(user_id)
        job = await db.scalar(select(ExportJob).where(ExportJob.id == export_id, ExportJob.user_id == user_id))
        if not job:
            return
        try:
            criteria = job.filter_criteria or {}
            query, rule_set_id = await _scope_query(db, user_id, criteria)
            if query is None:
                job.status = "failed"
                await db.commit()
                return
            places = (await db.execute(query)).scalars().all()
            if len(places) > 10000:
                job.status = "failed"
                job.file_content = None
                await db.commit()
                return
            output = io.StringIO(newline="")
            writer = csv.writer(output)
            writer.writerow(["Business name", "City", "Address", "Phone", "Website", "Rating", "Review count", "Score", "Score signals", "Google Place ID"])
            score_rows = (await db.execute(select(LeadScore).where(
                LeadScore.place_id.in_([place.id for place in places]) if places else False,
                LeadScore.rule_set_id == rule_set_id,
            ))).scalars().all() if places and rule_set_id else []
            scores = {score.place_id: score for score in score_rows}
            for place in places:
                score = scores.get(place.id)
                names = [item.get("name", "") for item in (score.fired_rules or []) if isinstance(item, dict)] if score else []
                writer.writerow([_csv_cell(value) for value in [
                    place.name, place.city, place.formatted_address, place.phone, place.website,
                    place.rating, place.user_ratings_total, score.normalized_score if score else "",
                    ", ".join(names), place.google_place_id,
                ]])
            file_content = output.getvalue().encode("utf-8-sig")
            if len(file_content) > 10_000_000:
                job.status = "failed"
                job.file_content = None
                await db.commit()
                return
            job.file_content = file_content
            job.record_count = len(places)
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            await db.commit()
        except Exception:
            job.status = "failed"
            job.file_content = None
            job.completed_at = datetime.utcnow()
            await db.commit()
            logger.exception("export_generation_failed", export_id=str(export_id))


@router.get("")
async def get_exports(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    jobs = (await db.execute(select(ExportJob).where(ExportJob.user_id == user_id).order_by(ExportJob.created_at.desc()))).scalars().all()
    return {"data": [{
        "id": str(job.id), "status": job.status, "record_count": job.record_count,
        "created_at": job.created_at.isoformat() if job.created_at else None,
        "completed_at": job.completed_at.isoformat() if job.completed_at else None,
        "filter_criteria": job.filter_criteria,
    } for job in jobs], "meta": None, "errors": None}


@router.post("")
async def create_export(req: ExportCreate, background_tasks: BackgroundTasks, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    ids = list(dict.fromkeys(req.place_ids or []))
    if req.place_ids is not None and not ids:
        raise HTTPException(status_code=422, detail="Select at least one lead to export")
    if req.place_ids and ids:
        owned_count = await db.scalar(select(Place.id).where(Place.user_id == user_id, Place.id.in_(ids)).limit(len(ids)))
        if owned_count is None:
            raise HTTPException(status_code=404, detail="Lead not found")
        actual = (await db.execute(select(Place.id).where(Place.user_id == user_id, Place.id.in_(ids)))).scalars().all()
        if len(actual) != len(ids):
            raise HTTPException(status_code=404, detail="Lead not found")
    criteria = {
        "place_ids": [str(value) for value in ids] if req.place_ids is not None else None,
        "scan_id": str(req.scan_id) if req.scan_id else None,
        "score_min": req.score_min,
        "score_max": req.score_max,
    }
    query, _ = await _scope_query(db, user_id, criteria)
    if query is None:
        raise HTTPException(status_code=404, detail="Scan not found")
    if not settings.GOOGLE_PLACES_STORAGE_APPROVED:
        non_fixture = await db.scalar(query.with_only_columns(Place.id).where(Place.source_provider == "google_places").limit(1))
        if non_fixture:
            raise HTTPException(status_code=409, detail="Export is disabled pending Google Places storage and export review")
    job = ExportJob(user_id=user_id, status="pending", filter_criteria=criteria)
    db.add(job)
    db.add(AuditLog(user_id=user_id, action="export_created", details={"scan_id": criteria["scan_id"], "place_count": len(ids) if req.place_ids is not None else None}))
    await db.commit()
    await db.refresh(job)
    background_tasks.add_task(generate_csv, job.id, user_id)
    return {"data": {"id": str(job.id), "status": job.status}, "meta": None, "errors": None}


@router.get("/{export_id}/download")
async def download_export(export_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    job = await db.scalar(select(ExportJob).where(ExportJob.id == export_id, ExportJob.user_id == user_id))
    if not job:
        raise HTTPException(status_code=404, detail="Export not found")
    if job.status != "completed" or job.file_content is None:
        raise HTTPException(status_code=409, detail="Export is not ready")
    return StreamingResponse(
        io.BytesIO(job.file_content),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="leadmap-export-{job.id}.csv"'},
    )
