from __future__ import annotations

from datetime import datetime, timedelta
from typing import Optional
from uuid import UUID

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import case, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.all_models import AuditLog, LeadScore, Place, RuleSet, SearchSession, search_session_places
from app.tasks.scan_task import enqueue_scan

logger = structlog.get_logger("api.scans")
router = APIRouter()


class ScanCreateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    query: str = Field(min_length=2, max_length=100)
    city: str = Field(min_length=2, max_length=120)
    rule_set_id: Optional[UUID] = None
    mock_data_mode: bool = False
    max_results: int = Field(default=20, ge=1, le=60)

    @field_validator("query", "city")
    @classmethod
    def trim_values(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("value cannot be blank")
        return value


def _scan_payload(session: SearchSession) -> dict:
    return {
        "id": str(session.id),
        "status": session.status,
        "query": session.query,
        "city": session.city,
        "max_results": session.max_results,
        "total_places": session.places_fetched,
        "enriched_count": session.places_enriched,
        "scored_count": session.places_scored,
        "cancel_requested": session.cancel_requested,
        "error_code": session.error_code,
        "created_at": session.created_at.isoformat() if session.created_at else None,
        "started_at": session.started_at.isoformat() if session.started_at else None,
        "completed_at": session.completed_at.isoformat() if session.completed_at else None,
        "mode": "fixture" if session.mock_data_mode else "live",
    }


async def _expire_stale_scans(db: AsyncSession, user_id: UUID, session_id: UUID | None = None) -> None:
    cutoff = datetime.utcnow() - timedelta(seconds=settings.SCAN_TIMEOUT_SECONDS)
    query = update(SearchSession).where(
        SearchSession.user_id == user_id,
        SearchSession.status.in_(("pending", "gathering", "enriching", "scoring")),
        func.coalesce(SearchSession.started_at, SearchSession.created_at) < cutoff,
    )
    if session_id is not None:
        query = query.where(SearchSession.id == session_id)
    await db.execute(query.values(
        status=case((SearchSession.cancel_requested.is_(True), "cancelled"), else_="failed"),
        error_code=case((SearchSession.cancel_requested.is_(True), None), else_="worker_timeout"),
        completed_at=datetime.utcnow(),
    ))
    await db.commit()


@router.get("")
async def list_scans(
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    await _expire_stale_scans(db, user_id)
    total = await db.scalar(select(func.count(SearchSession.id)).where(SearchSession.user_id == user_id)) or 0
    rows = (await db.execute(
        select(SearchSession).where(SearchSession.user_id == user_id)
        .order_by(SearchSession.created_at.desc()).offset(offset).limit(limit)
    )).scalars().all()
    return {"data": [_scan_payload(session) for session in rows], "meta": {"total": total, "offset": offset, "limit": limit}, "errors": None}


@router.post("")
async def create_scan(
    request: ScanCreateRequest,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    if request.mock_data_mode and not settings.MOCK_DATA_MODE:
        raise HTTPException(status_code=400, detail="Fixture scans are disabled by server configuration")
    if request.max_results > settings.MAX_SCAN_RESULTS:
        raise HTTPException(status_code=422, detail="Requested result limit exceeds the server limit")

    rule_set = None
    if request.rule_set_id:
        rule_set = await db.scalar(
            select(RuleSet)
            .where(RuleSet.id == request.rule_set_id, RuleSet.user_id == user_id)
            .options(selectinload(RuleSet.rules))
        )
        if not rule_set:
            raise HTTPException(status_code=404, detail="Rule set not found")
    else:
        rule_set = await db.scalar(
            select(RuleSet)
            .where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True))
            .options(selectinload(RuleSet.rules))
        )
        if not rule_set:
            from app.services.seed import seed_default_rules
            await seed_default_rules(user_id, db)
            rule_set = await db.scalar(
                select(RuleSet)
                .where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True))
                .options(selectinload(RuleSet.rules))
            )

    rule_snapshot = []
    if rule_set:
        rule_snapshot = [
            {
                "id": str(rule.id),
                "name": rule.name,
                "type": rule.type,
                "field": rule.field,
                "operator": rule.operator,
                "value": rule.value,
                "weight": rule.weight,
                "is_enabled": rule.is_enabled,
            }
            for rule in rule_set.rules
        ]

    session = SearchSession(
        user_id=user_id,
        query=request.query,
        city=request.city,
        max_results=request.max_results,
        mock_data_mode=request.mock_data_mode,
        rule_set_id=rule_set.id if rule_set else None,
        rule_snapshot=rule_snapshot,
        status="pending",
    )
    db.add(session)
    db.add(AuditLog(user_id=user_id, action="scan_started", details={"query": request.query, "city": request.city}))
    await db.commit()
    await db.refresh(session)

    try:
        enqueue_scan(str(session.id), str(user_id))
    except Exception:
        session.status = "failed"
        session.error_code = "worker_queue_unavailable"
        session.completed_at = datetime.utcnow()
        await db.commit()
        logger.error("scan_enqueue_failed", scan_id=str(session.id))

    return {"data": _scan_payload(session), "meta": None, "errors": None}


@router.get("/{session_id}")
async def get_scan_status(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    await _expire_stale_scans(db, user_id, session_id)
    session = await db.scalar(select(SearchSession).where(SearchSession.id == session_id, SearchSession.user_id == user_id))
    if not session:
        raise HTTPException(status_code=404, detail="Scan not found")
    return {"data": _scan_payload(session), "meta": None, "errors": None}


@router.post("/{session_id}/cancel")
async def cancel_scan(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    session = await db.scalar(select(SearchSession).where(SearchSession.id == session_id, SearchSession.user_id == user_id))
    if not session:
        raise HTTPException(status_code=404, detail="Scan not found")
    if session.status in {"completed", "failed", "cancelled"}:
        return {"data": _scan_payload(session), "meta": None, "errors": None}
    session.cancel_requested = True
    if session.status == "pending":
        session.status = "cancelled"
        session.completed_at = datetime.utcnow()
    await db.commit()
    await db.refresh(session)
    return {"data": _scan_payload(session), "meta": None, "errors": None}


@router.get("/{session_id}/leads")
async def get_scan_leads(
    session_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
    offset: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
):
    scan = await db.scalar(select(SearchSession).where(SearchSession.id == session_id, SearchSession.user_id == user_id))
    if not scan:
        raise HTTPException(status_code=404, detail="Scan not found")
    base = select(Place).join(search_session_places).where(
        search_session_places.c.session_id == session_id,
        Place.user_id == user_id,
    )
    if not settings.GOOGLE_PLACES_STORAGE_APPROVED:
        base = base.where(Place.source_provider != "google_places")
    total = await db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = (await db.execute(base.order_by(Place.created_at.desc()).offset(offset).limit(limit))).scalars().all()
    score_rows = (await db.execute(
        select(LeadScore).where(
            LeadScore.place_id.in_([place.id for place in rows]),
            LeadScore.rule_set_id == scan.rule_set_id,
        )
    )).scalars().all() if rows and scan.rule_set_id else []
    scores_by_place = {score.place_id: score for score in score_rows}
    payload = []
    for place in rows:
        score = scores_by_place.get(place.id)
        payload.append({
            "id": str(place.id), "name": place.name, "city": place.city,
            "website": place.website, "phone": place.phone,
            "rating": place.rating, "user_ratings_total": place.user_ratings_total,
            "score": score.normalized_score if score else None,
        })
    return {"data": payload, "meta": {"total": total, "offset": offset, "limit": limit}, "errors": None}
