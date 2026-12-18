from __future__ import annotations

import asyncio
from datetime import datetime, timedelta
from typing import Literal
from uuid import UUID, uuid4

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.all_models import Place, WebsiteAudit, WebsiteFinding, WebsiteInvestigation, WebsiteRecommendation
from app.services.website_intelligence import audit_versions
from app.services.data_policy import can_analyze
from app.api.v1.pilot_access import require_regional_pilot_access
from app.services.website_intelligence.queue import reserve_audit, release_audit
from app.services.website_intelligence.safety import WebsiteInspectionError, normalize_http_url
from app.tasks.website_audit_task import run_website_audit
from app.tasks.audit_lifecycle import broker_receipt, queue_deadline

logger = structlog.get_logger("api.website_intelligence")
router = APIRouter()
TERMINAL = {"completed", "partial", "failed", "cancelled"}


class WebsiteAssociationRequest(BaseModel):
    website_url: str | None = Field(min_length=4, max_length=2048)
    replacement_rationale: str | None = Field(default=None, max_length=500)

    @field_validator("website_url")
    @classmethod
    def normalize_url(cls, value: str | None) -> str | None:
        if value is None or not value.strip():
            return None
        try:
            return normalize_http_url(value)
        except WebsiteInspectionError as exc:
            raise ValueError("Enter a valid public HTTP or HTTPS website URL") from exc

    @field_validator("replacement_rationale")
    @classmethod
    def trim_replacement_rationale(cls, value):
        if value is None:
            return None
        value = value.strip()
        if len(value) < 12:
            raise ValueError("A documented replacement reason must contain at least 12 characters")
        return value


def _audit_summary(audit: WebsiteAudit, *, finding_count: int | None = None) -> dict:
    return {
        "id": str(audit.id),
        "place_id": str(audit.place_id),
        "status": audit.status,
        "cancel_requested": audit.cancel_requested,
        "progress_current": audit.progress_current,
        "progress_total": audit.progress_total,
        "website_url": audit.website_url,
        "website_source": audit.website_source,
        "identity_status": audit.identity_status,
        "identity_confidence": audit.identity_confidence,
        "identity_evidence": audit.identity_evidence or [],
        "analyzer_versions": audit.analyzer_versions or {},
        "analyzer_status": audit.analyzer_status or {},
        "metrics": audit.metrics or {},
        "error_code": audit.error_code,
        "previous_audit_id": str(audit.previous_audit_id) if audit.previous_audit_id else None,
        "finding_count": finding_count,
        "created_at": audit.created_at.isoformat() if audit.created_at else None,
        "dispatched_at": audit.dispatched_at.isoformat() if audit.dispatched_at else None,
        "received_at": audit.received_at.isoformat() if audit.received_at else None,
        "started_at": audit.started_at.isoformat() if audit.started_at else None,
        "heartbeat_at": audit.heartbeat_at.isoformat() if audit.heartbeat_at else None,
        "completed_at": audit.completed_at.isoformat() if audit.completed_at else None,
    }


def _finding_payload(finding) -> dict:
    return {
        "id": str(finding.id),
        "finding_key": finding.finding_key,
        "finding_code": finding.finding_code,
        "category": finding.category,
        "title": finding.title,
        "observation": finding.observation,
        "observation_status": finding.observation_status,
        "severity": finding.severity,
        "evidence_confidence": finding.evidence_confidence,
        "source_url": finding.source_url,
        "inspection_method": finding.inspection_method,
        "measurement_values": finding.measurement_values or {},
        "scope_limitations": finding.scope_limitations,
        "suggested_next_action": finding.suggested_next_action,
        "analyzer_name": finding.analyzer_name,
        "analyzer_version": finding.analyzer_version,
        "created_at": finding.created_at.isoformat() if finding.created_at else None,
    }


async def _expire_stale_audits(db: AsyncSession, user_id: UUID) -> None:
    now = datetime.utcnow()
    running_cutoff = now - timedelta(seconds=settings.WEBSITE_AUDIT_TIMEOUT_SECONDS * 3)
    pending_cutoff = now - (queue_deadline(now) - now)
    stale = (await db.scalars(select(WebsiteAudit).where(
        WebsiteAudit.user_id == user_id,
        ((WebsiteAudit.status == "running") & (func.coalesce(WebsiteAudit.heartbeat_at, WebsiteAudit.started_at) < running_cutoff))
        | ((WebsiteAudit.status == "pending") & (WebsiteAudit.created_at < pending_cutoff)),
    ).with_for_update(skip_locked=True))).all()
    for audit in stale:
        audit.received_at = audit.received_at or await broker_receipt(audit.task_id)
        audit.error_code = None if audit.cancel_requested else (
            "worker_queue_timeout" if audit.status == "pending" else "worker_timeout"
        )
        audit.status = "cancelled" if audit.cancel_requested else "failed"
        audit.completed_at = now
        audit.analyzer_status = {**audit.analyzer_status, "pipeline_stage": audit.status}
    await db.commit()
    for audit in stale:
        try:
            await release_audit(str(audit.id))
        except Exception:
            logger.warning("website_audit_stale_cleanup_failed")


async def _prune_history(db: AsyncSession, user_id: UUID, place_id: UUID) -> None:
    now = datetime.utcnow()
    cutoff = now - timedelta(days=settings.WEBSITE_AUDIT_RETENTION_DAYS)
    await db.execute(delete(WebsiteAudit).where(
        WebsiteAudit.user_id == user_id,
        WebsiteAudit.status.not_in(("pending", "running")),
        WebsiteAudit.created_at < cutoff,
    ))
    per_place_old = (
        select(WebsiteAudit.id)
        .where(WebsiteAudit.user_id == user_id, WebsiteAudit.place_id == place_id, WebsiteAudit.status.not_in(("pending", "running")))
        .order_by(WebsiteAudit.created_at.desc())
        .offset(settings.WEBSITE_AUDIT_HISTORY_PER_PLACE)
        .subquery()
    )
    await db.execute(delete(WebsiteAudit).where(WebsiteAudit.id.in_(select(per_place_old.c.id))))
    per_user_old = (
        select(WebsiteAudit.id)
        .where(WebsiteAudit.user_id == user_id, WebsiteAudit.status.not_in(("pending", "running")))
        .order_by(WebsiteAudit.created_at.desc())
        .offset(settings.WEBSITE_AUDIT_HISTORY_PER_USER)
        .subquery()
    )
    await db.execute(delete(WebsiteAudit).where(WebsiteAudit.id.in_(select(per_user_old.c.id))))


@router.patch("/leads/{place_id}/website")
async def associate_website(
    place_id: UUID,
    request: WebsiteAssociationRequest,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    place = await db.scalar(
        select(Place)
        .where(Place.id == place_id, Place.user_id == user_id)
        .with_for_update()
    )
    if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Lead not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    active = await db.scalar(select(WebsiteAudit.id).where(
        WebsiteAudit.place_id == place_id, WebsiteAudit.user_id == user_id,
        WebsiteAudit.status.in_(("pending", "running")),
    ).limit(1))
    if active:
        raise HTTPException(status_code=409, detail="Finish or cancel the active audit before changing its website")
    if place.website == request.website_url:
        return {"data": {
            "place_id": str(place.id), "website_url": place.website,
            "website_source": place.website_source,
            "website_association_status": place.website_association_status,
            "identity_evidence": place.website_identity_evidence or {},
            "message": "No website association change was made.",
        }, "meta": None, "errors": None}
    strong = place.website_association_status in {"provider_supplied", "verified_official"}
    if strong and not request.replacement_rationale:
        raise HTTPException(status_code=409, detail="Replacing a provider-associated or verified website requires a documented reason")
    now = datetime.utcnow()
    investigation = WebsiteInvestigation(
        user_id=user_id, place_id=place_id,
        status="user_supplied" if request.website_url else "unknown",
        canonical_effect="replacement_applied" if strong else "candidate_attached",
        candidate_website_url=request.website_url, prior_website_url=place.website,
        prior_association_status=place.website_association_status,
        prior_identity_evidence=place.website_identity_evidence or {},
        replacement_authorized_by_actor=bool(strong and request.replacement_rationale),
        search_scope="Lead detail candidate association",
        sources_checked=[], verification_method="other",
        rationale=request.replacement_rationale or "User supplied a website candidate; independent identity verification remains pending.",
        remaining_uncertainty="Website ownership and current association have not been independently verified.",
        checked_at=now,
    )
    db.add(investigation)
    place.website = request.website_url
    place.website_status = "present" if request.website_url else "unknown"
    place.website_source = "user" if request.website_url else None
    place.website_association_status = "user_supplied" if request.website_url else "unavailable"
    place.website_identity_evidence = {"authority": "user_supplied_candidate"} if request.website_url else {}
    place.website_inspected_at = None
    place.website_associated_at = now if request.website_url else None
    await db.commit()
    return {"data": {
        "place_id": str(place.id),
        "website_url": place.website,
        "website_source": place.website_source,
        "website_association_status": place.website_association_status,
        "identity_evidence": place.website_identity_evidence,
        "message": "This user-supplied website is a candidate; an independent audit must corroborate its identity before qualification." if request.website_url else "Website information is unavailable; no absence claim was made.",
    }, "meta": None, "errors": None}


@router.get("/leads/{place_id}/website-audits")
async def list_website_audits(
    place_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
    limit: int = Query(20, ge=1, le=50),
):
    await _expire_stale_audits(db, user_id)
    place = await db.scalar(select(Place).where(Place.id == place_id, Place.user_id == user_id))
    if not place:
        raise HTTPException(status_code=404, detail="Lead not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    rows = (await db.execute(
        select(WebsiteAudit)
        .where(WebsiteAudit.user_id == user_id, WebsiteAudit.place_id == place_id)
        .order_by(WebsiteAudit.created_at.desc())
        .limit(limit)
    )).scalars().all()
    if not rows:
        return {"data": [], "meta": {"total": 0}, "errors": None}
    counts = dict((await db.execute(
        select(WebsiteAudit.id, func.count(WebsiteFinding.id))
        .outerjoin(WebsiteFinding, WebsiteFinding.audit_id == WebsiteAudit.id)
        .where(WebsiteAudit.id.in_([row.id for row in rows]))
        .group_by(WebsiteAudit.id)
    )).all())
    return {"data": [_audit_summary(row, finding_count=counts.get(row.id, 0)) for row in rows], "meta": {"total": len(rows)}, "errors": None}


@router.post("/leads/{place_id}/website-audits", status_code=202)
async def create_website_audit(
    place_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    if not settings.WEBSITE_AUDIT_ENABLED:
        raise HTTPException(status_code=503, detail="Website audits are disabled by server configuration")
    # This helper commits its stale-job cleanup. Run it before taking the lead
    # row lock so its commit cannot release the lock used to serialize starts.
    await _expire_stale_audits(db, user_id)
    place = await db.scalar(
        select(Place)
        .where(Place.id == place_id, Place.user_id == user_id)
        .with_for_update()
    )
    if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Lead not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    if not place.website:
        raise HTTPException(status_code=409, detail="Website information is unavailable. Add a candidate website first.")
    try:
        website_url = normalize_http_url(place.website)
    except WebsiteInspectionError as exc:
        raise HTTPException(status_code=422, detail="Stored website URL is not eligible for safe inspection") from exc
    active_for_place = await db.scalar(select(func.count(WebsiteAudit.id)).where(
        WebsiteAudit.user_id == user_id,
        WebsiteAudit.place_id == place_id,
        WebsiteAudit.status.in_(("pending", "running")),
    )) or 0
    active_for_user = await db.scalar(select(func.count(WebsiteAudit.id)).where(
        WebsiteAudit.user_id == user_id,
        WebsiteAudit.status.in_(("pending", "running")),
    )) or 0
    if active_for_place:
        raise HTTPException(status_code=409, detail="A website audit is already active for this lead")
    if active_for_user >= settings.WEBSITE_AUDIT_MAX_PER_USER:
        raise HTTPException(status_code=429, detail="Your website audit limit is currently full")

    previous = await db.scalar(select(WebsiteAudit.id).where(
        WebsiteAudit.user_id == user_id,
        WebsiteAudit.place_id == place_id,
        WebsiteAudit.status.in_(tuple(TERMINAL)),
    ).order_by(WebsiteAudit.created_at.desc()).limit(1))
    audit_id = uuid4()
    try:
        reserved = await reserve_audit(str(audit_id), str(user_id))
    except Exception as exc:
        logger.warning("website_audit_queue_unavailable", audit_id=str(audit_id), error_type=type(exc).__name__)
        raise HTTPException(status_code=503, detail="Website audit queue is unavailable") from exc
    if not reserved:
        raise HTTPException(status_code=429, detail="The bounded website audit queue is full")

    audit = WebsiteAudit(
        id=audit_id,
        user_id=user_id,
        place_id=place_id,
        previous_audit_id=previous,
        status="pending",
        task_id=str(uuid4()),
        website_url=website_url,
        website_source=place.website_source or "provider",
        identity_status="candidate_uncertain",
        identity_confidence="low",
        analyzer_versions=audit_versions(),
        analyzer_status={"browser": "disabled_unisolated", "pipeline_stage": "queued"},
    )
    db.add(audit)
    try:
        await db.commit()
        await asyncio.to_thread(
            run_website_audit.apply_async,
            args=[str(audit.id), str(user_id)],
            queue="website_audits", task_id=audit.task_id, retry=False,
        )
        audit.dispatched_at = datetime.utcnow()
        await db.commit()
    except Exception as exc:
        await db.rollback()
        queued = await db.get(WebsiteAudit, audit_id, with_for_update=True)
        if queued and queued.status == "pending":
            queued.status, queued.error_code = "failed", "audit_dispatch_failed"
            queued.completed_at = datetime.utcnow()
            await db.commit()
        if not queued or queued.status in TERMINAL:
            try:
                await release_audit(str(audit_id))
            except Exception:
                logger.warning("website_audit_queue_reservation_cleanup_failed", audit_id=str(audit_id))
        logger.error("website_audit_enqueue_failed", audit_id=str(audit_id), error_type=type(exc).__name__)
        raise HTTPException(status_code=503, detail="Website audit could not be queued") from exc
    await _prune_history(db, user_id, place_id)
    await db.commit()
    return {"data": _audit_summary(audit), "meta": None, "errors": None}


@router.get("/website-audits/{audit_id}")
async def get_website_audit(
    audit_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    await _expire_stale_audits(db, user_id)
    audit = await db.scalar(
        select(WebsiteAudit)
        .where(WebsiteAudit.id == audit_id, WebsiteAudit.user_id == user_id)
        .options(
            selectinload(WebsiteAudit.pages),
            selectinload(WebsiteAudit.findings),
            selectinload(WebsiteAudit.contacts),
            selectinload(WebsiteAudit.recommendations),
        )
    )
    if not audit:
        raise HTTPException(status_code=404, detail="Website audit not found")
    audit_place = await db.get(Place, audit.place_id)
    if audit_place and audit_place.user_id == user_id:
        await require_regional_pilot_access(db, audit_place.regional_pilot_id)
    detail = _audit_summary(audit, finding_count=len(audit.findings))
    if not detail["received_at"] and audit.status == "pending":
        received = await broker_receipt(audit.task_id)
        detail["received_at"] = received.isoformat() if received else None
    return {"data": {
        **detail,
        "pages": [{
            "ordinal": page.ordinal, "page_role": page.page_role, "page_url": page.page_url,
            "final_url": page.final_url, "outcome": page.outcome, "http_status": page.http_status,
            "redirect_count": page.redirect_count, "content_type": page.content_type,
            "response_time_ms": page.response_time_ms, "response_bytes": page.response_bytes,
            "tls_verified": page.tls_verified, "robots_allowed": page.robots_allowed,
            "inspected_at": page.inspected_at.isoformat() if page.inspected_at else None,
        } for page in audit.pages],
        "findings": [_finding_payload(item) for item in audit.findings],
        "contacts": [{
            "id": str(item.id), "contact_type": item.contact_type, "value": item.value,
            "normalized_value": item.normalized_value, "source_url": item.source_url,
            "discovery_method": item.discovery_method, "published": item.published,
            "deliverability_verified": item.deliverability_verified,
            "provider_provenance": item.provider_provenance or {},
            "discovered_at": item.discovered_at.isoformat() if item.discovered_at else None,
        } for item in audit.contacts],
        "recommendations": [{
            "id": str(item.id), "service_category": item.service_category,
            "rationale": item.rationale, "evidence_finding_ids": item.evidence_finding_ids or [],
            "classification": item.classification, "observation": item.observation,
            "human_verification_required": item.human_verification_required,
            "assessment": _assessment(item),
            "evidence_confidence": item.evidence_confidence,
            "inspection_limitations": item.inspection_limitations or [],
        } for item in audit.recommendations],
    }, "meta": None, "errors": None}


class RecommendationReview(BaseModel):
    state: Literal["confirmed", "dismissed"]
    reason: str = Field(min_length=1, max_length=500)

    @field_validator("reason")
    @classmethod
    def reason_required(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Give a reason for this decision")
        return value.strip()


def _assessment(row):
    if row.review_state is None:
        return None
    return {"state": row.review_state, "reason": row.review_reason,
            "reviewed_at": row.reviewed_at.isoformat() + "Z"}


@router.patch("/website-audits/{audit_id}/recommendations/{recommendation_id}/assessment")
async def assess_recommendation(
    audit_id: UUID, recommendation_id: UUID, request: RecommendationReview,
    db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user),
):
    row = await db.scalar(select(WebsiteRecommendation).where(
        WebsiteRecommendation.id == recommendation_id, WebsiteRecommendation.audit_id == audit_id,
        WebsiteRecommendation.user_id == user_id,
    ).with_for_update())
    place = await db.get(Place, row.place_id) if row else None
    if not place or place.user_id != user_id or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
        raise HTTPException(status_code=404, detail="Recommendation not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    row.review_state, row.review_reason, row.reviewed_at = request.state, request.reason, datetime.utcnow()
    await db.commit()
    return {"data": _assessment(row), "meta": None, "errors": None}


@router.post("/website-audits/{audit_id}/cancel")
async def cancel_website_audit(
    audit_id: UUID,
    db: AsyncSession = Depends(get_db),
    user_id: UUID = Depends(get_current_user),
):
    audit = await db.scalar(select(WebsiteAudit).where(WebsiteAudit.id == audit_id, WebsiteAudit.user_id == user_id).with_for_update())
    if not audit:
        raise HTTPException(status_code=404, detail="Website audit not found")
    if audit.status in TERMINAL:
        return {"data": _audit_summary(audit), "meta": None, "errors": None}
    audit.cancel_requested = True
    await db.commit()
    return {"data": _audit_summary(audit), "meta": None, "errors": None}
