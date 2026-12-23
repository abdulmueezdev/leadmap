import csv
import io
import zipfile
from datetime import datetime
from pathlib import Path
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
from app.core.database import get_db, AsyncSessionLocal
from app.models.all_models import AuditLog, ExportJob, LeadScore, Place, RuleSet, SearchSession, search_session_places
from app.services.data_policy import can_export

logger = structlog.get_logger("api.exports")
router = APIRouter()
CDLA_TEXT = Path(__file__).resolve().parents[4] / "docs" / "licenses" / "CDLA-Permissive-2.0.txt"


class ExportCreate(BaseModel):
    place_ids: Optional[List[UUID]] = None
    scan_id: Optional[UUID] = None
    score_min: Optional[int] = Field(None, ge=0, le=100)
    score_max: Optional[int] = Field(None, ge=0, le=100)


def _csv_cell(value):
    if value is None:
        return ""
    text = str(value)
    if text.lstrip().startswith(("=", "+", "-", "@", "\t", "\r")):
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
    query = query.where(Place.user_id == user_id, Place.retention_allowed.is_(True), Place.export_allowed.is_(True))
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
            if job.regional_pilot_id:
                job.status = "failed"
                job.file_content = None
                job.completed_at = datetime.utcnow()
                await db.commit()
                return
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
            if any(place.regional_pilot_id for place in places):
                job.status = "failed"
                job.file_content = None
                job.completed_at = datetime.utcnow()
                await db.commit()
                return
            exportable = [place for place in places if can_export(place.source_provider, place.license_id, place.source_provenance)]
            output = io.StringIO(newline="")
            writer = csv.writer(output)
            writer.writerow(["Business name", "City", "Country", "Address", "Phone", "Website", "Rating", "Review count", "Score", "Score signals", "Provider", "External provider ID", "Source data version", "License", "Attribution"])
            score_rows = (await db.execute(select(LeadScore).where(
                LeadScore.place_id.in_([place.id for place in places]) if places else False,
                LeadScore.rule_set_id == rule_set_id,
            ))).scalars().all() if places and rule_set_id else []
            scores = {score.place_id: score for score in score_rows}
            for place in exportable:
                score = scores.get(place.id)
                names = [item.get("name", "") for item in (score.fired_rules or []) if isinstance(item, dict)] if score else []
                writer.writerow([_csv_cell(value) for value in [
                    place.name, place.city, place.country, place.formatted_address, place.phone, place.website,
                    place.rating, place.user_ratings_total, score.normalized_score if score else "",
                    ", ".join(names), place.source_provider, place.external_provider_id,
                    place.source_data_version, place.license_id, place.attribution,
                ]])
            csv_content = output.getvalue().encode("utf-8-sig")
            notices = [
                "LeadMap export notices",
                "Business rows carry provider, external ID, version, license, and attribution columns.",
                "Overture-derived data is redistributed under the source licenses listed in the CSV.",
            ]
            overture_places = [place for place in exportable if place.source_provider == "overture_places"]
            if overture_places:
                notices.append("Attribution: © Overture Maps Foundation; source contributors are listed per row in the CSV.")
                notices.append("CDLA-Permissive-2.0 agreement text is included as CDLA-Permissive-2.0.txt.")
                notices.append("CC0-1.0 source data remains in the public domain under CC0-1.0.")
            licenses = {part for place in exportable for part in (place.license_id or "").split(";")}
            archive = io.BytesIO()
            with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED) as bundle:
                bundle.writestr("businesses.csv", csv_content)
                bundle.writestr("NOTICES.txt", "\n".join(notices) + "\n")
                if overture_places and "CDLA-Permissive-2.0" in licenses:
                    bundle.writestr("CDLA-Permissive-2.0.txt", CDLA_TEXT.read_text(encoding="utf-8"))
            file_content = archive.getvalue()
            if len(file_content) > 10_000_000:
                job.status = "failed"
                job.file_content = None
                await db.commit()
                return
            job.file_content = file_content
            job.record_count = len(exportable)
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
    regional_pilot_id = None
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
    if ids:
        selected = (await db.execute(select(Place).where(Place.user_id == user_id, Place.id.in_(ids)))).scalars().all()
        if any(place.regional_pilot_id for place in selected):
            raise HTTPException(status_code=409, detail="Lahore internal pilot records cannot be exported")
        if any(not place.export_allowed or not can_export(place.source_provider, place.license_id, place.source_provenance) for place in selected):
            raise HTTPException(status_code=409, detail="One or more selected leads are not permitted for export")
    if req.scan_id:
        scan = await db.scalar(select(SearchSession).where(SearchSession.id == req.scan_id,
                                                           SearchSession.user_id == user_id))
        if scan and scan.regional_pilot_id:
            raise HTTPException(status_code=409, detail="Lahore internal pilot records cannot be exported")
    if not ids and not req.scan_id:
        pilot_record_exists = await db.scalar(select(Place.id).where(
            Place.user_id == user_id, Place.regional_pilot_id.is_not(None),
        ).limit(1))
        if pilot_record_exists:
            raise HTTPException(status_code=409, detail="Select only non-pilot records for export")
    job = ExportJob(user_id=user_id, status="pending", filter_criteria=criteria,
                    regional_pilot_id=regional_pilot_id)
    db.add(job)
    db.add(AuditLog(user_id=user_id, action="export_created",
                    details={"scan_id": criteria["scan_id"], "place_count": len(ids) if req.place_ids is not None else None},
                    regional_pilot_id=regional_pilot_id))
    await db.commit()
    await db.refresh(job)
    background_tasks.add_task(generate_csv, job.id, user_id)
    return {"data": {"id": str(job.id), "status": job.status}, "meta": None, "errors": None}


@router.get("/{export_id}/download")
async def download_export(export_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    job = await db.scalar(select(ExportJob).where(ExportJob.id == export_id, ExportJob.user_id == user_id))
    if not job:
        raise HTTPException(status_code=404, detail="Export not found")
    if job.regional_pilot_id:
        job.file_content = None
        job.status = "failed"
        await db.commit()
        raise HTTPException(status_code=409, detail="Lahore internal pilot records cannot be exported")
    if job.status != "completed" or job.file_content is None:
        raise HTTPException(status_code=409, detail="Export is not ready")
    return StreamingResponse(
        io.BytesIO(job.file_content),
        media_type="application/zip",
        headers={"Content-Disposition": f'attachment; filename="leadmap-export-{job.id}.zip"'},
    )
