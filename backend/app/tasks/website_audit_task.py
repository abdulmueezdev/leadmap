"""Durable Celery task for one bounded public website audit."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime, timedelta
from uuid import UUID, uuid4

import structlog
from sqlalchemy import delete, select
from sqlalchemy.orm import selectinload

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.all_models import (
    Place,
    WebsiteAudit,
    WebsiteAuditPage,
    WebsiteContact,
    WebsiteFinding,
    WebsiteRecommendation,
)
from app.services.data_policy import can_analyze
from app.services.regional_discovery import RegionalIndexError, ensure_regional_pilot_access
from app.services.website_intelligence import ANALYZER_VERSION, audit_versions
from app.services.website_intelligence.audit import WebsiteAuditCancelled, inspect_website
from app.services.website_intelligence.analyzers import analyze_inspection_failure
from app.services.website_intelligence.safety import WebsiteInspectionError, normalize_http_url
from app.tasks.celery_app import celery_app
from app.tasks.worker_loop import run_worker
from app.tasks.audit_lifecycle import audit_lane, broker_receipt, queue_deadline, LOCK_RETRY_SECONDS

logger = structlog.get_logger("leadmap.website_audit_worker")
TERMINAL_STATUSES = {"completed", "partial", "failed", "cancelled"}


async def _cancelled(audit_id: UUID, user_id: UUID, attempt_id: UUID) -> bool:
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(user_id)
        audit = await db.get(WebsiteAudit, audit_id)
        if not audit or audit.attempt_id != attempt_id or audit.cancel_requested or audit.status in TERMINAL_STATUSES:
            return True
        place = await db.get(Place, audit.place_id)
        if place and place.regional_pilot_id:
            try:
                await ensure_regional_pilot_access(db, place.regional_pilot_id)
            except RegionalIndexError:
                return True
        return False


async def _progress(audit_id: UUID, user_id: UUID, current: int, total: int, attempt_id: UUID, stage: str | None = None) -> None:
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(user_id)
        audit = await db.get(WebsiteAudit, audit_id, with_for_update=True)
        if not audit or audit.attempt_id != attempt_id or audit.status in TERMINAL_STATUSES:
            return
        audit.heartbeat_at = datetime.utcnow()
        audit.progress_current = max(0, min(current, total))
        audit.progress_total = max(0, total)
        if stage:
            audit.analyzer_status = {**(audit.analyzer_status or {}), "pipeline_stage": stage}
        await db.commit()


async def _pipeline_stage(audit_id: UUID, user_id: UUID, stage: str, attempt_id: UUID) -> None:
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(user_id)
        audit = await db.get(WebsiteAudit, audit_id, with_for_update=True)
        if not audit or audit.attempt_id != attempt_id or audit.status in TERMINAL_STATUSES:
            return
        audit.heartbeat_at = datetime.utcnow()
        audit.analyzer_status = {**(audit.analyzer_status or {}), "pipeline_stage": stage}
        await db.commit()


async def _release_queue_reservation(audit_id: UUID) -> None:
    try:
        from app.services.website_intelligence.queue import release_audit

        await release_audit(str(audit_id))
    except Exception:
        logger.warning("website_audit_reservation_release_failed", audit_id=str(audit_id))


async def _finish_cancelled(audit_id: UUID, user_id: UUID, attempt_id: UUID) -> None:
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(user_id)
        audit = await db.get(WebsiteAudit, audit_id, with_for_update=True)
        if audit and audit.attempt_id == attempt_id and audit.status not in TERMINAL_STATUSES:
            audit.status = "cancelled"
            audit.analyzer_status = {**(audit.analyzer_status or {}), "pipeline_stage": "cancelled"}
            audit.completed_at = datetime.utcnow()
            await db.commit()


def _finding_key(finding: dict, duplicate_index: int = 0) -> str:
    url = str(finding.get("source_url") or "")
    # Stable across re-audits of the same analyzer signal on the same page;
    # repeated signals on that page receive a deterministic occurrence suffix.
    suffix = hashlib.sha256(url.encode("utf-8", errors="replace")).hexdigest()[:24]
    code = str(finding.get("finding_code") or "observation")[:100]
    return f"{code}:{suffix}:{max(0, duplicate_index):04d}"[:160]


async def _run(audit_id_text: str, expected_user_id_text: str, task_id: str | None = None) -> dict:
    audit_id = UUID(audit_id_text)
    user_id = UUID(expected_user_id_text)
    result = None
    attempt_id = uuid4()
    owns_run = False
    try:
        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(user_id)
            audit = await db.scalar(
                select(WebsiteAudit)
                .where(WebsiteAudit.id == audit_id, WebsiteAudit.user_id == user_id)
                .with_for_update()
            )
            if not audit or audit.status in TERMINAL_STATUSES:
                return {"status": audit.status if audit else "missing"}
            if task_id and audit.task_id and audit.task_id != task_id:
                return {"status": "superseded_delivery"}
            audit.received_at = audit.received_at or await broker_receipt(audit.task_id)
            if audit.status == "pending" and not audit.cancel_requested and queue_deadline(audit.created_at) <= datetime.utcnow():
                audit.status, audit.error_code = "failed", "worker_queue_timeout"
                audit.completed_at = datetime.utcnow()
                owns_run = True
                await db.commit()
                return {"status": "failed", "error_code": "worker_queue_timeout"}
            owns_run = True
            audit.attempt_id = attempt_id
            if audit.cancel_requested:
                audit.status = "cancelled"
                audit.completed_at = datetime.utcnow()
                await db.commit()
                return {"status": "cancelled"}
            place = await db.scalar(
                select(Place).where(Place.id == audit.place_id, Place.user_id == user_id)
            )
            if not place or not can_analyze(place.source_provider, place.license_id, place.source_provenance):
                audit.status = "failed"
                audit.error_code = "data_policy_denied"
                audit.completed_at = datetime.utcnow()
                await db.commit()
                return {"status": "failed", "error_code": audit.error_code}
            if place.regional_pilot_id:
                try:
                    await ensure_regional_pilot_access(db, place.regional_pilot_id)
                except RegionalIndexError as exc:
                    audit.status = "cancelled"
                    audit.error_code = exc.code
                    audit.completed_at = datetime.utcnow()
                    await db.commit()
                    return {"status": "cancelled"}
            if not audit.website_url:
                audit.status = "failed"
                audit.error_code = "website_unavailable"
                audit.completed_at = datetime.utcnow()
                await db.commit()
                return {"status": "failed", "error_code": audit.error_code}
            business = {
                "id": str(place.id),
                "name": place.name,
                "city": place.city,
                "country": place.country,
                "phone": place.phone,
                "formatted_address": place.formatted_address,
                "primary_category": place.primary_category,
                "place_types": place.place_types,
            }
            audit.status = "running"
            audit.started_at = audit.started_at or datetime.utcnow()
            audit.heartbeat_at = datetime.utcnow()
            audit.error_code = None
            audit.analyzer_versions = audit_versions()
            audit.analyzer_status = {"browser": "disabled_unisolated", "pipeline_stage": "resolving"}
            await db.commit()

        try:
            fixture_options = {}
            if settings.WEBSITE_AUDIT_FIXTURE_MODE:
                from app.services.website_intelligence.fixtures import fixture_resolver, fixture_transport

                fixture_options = {"resolver": fixture_resolver, "transport": fixture_transport()}
            result = await asyncio.wait_for(
                inspect_website(
                    business,
                    audit.website_url,
                    cancelled=lambda: _cancelled(audit_id, user_id, attempt_id),
                    progress=lambda current, total: _progress(audit_id, user_id, current, total, attempt_id),
                    stage_callback=lambda stage: _pipeline_stage(audit_id, user_id, stage, attempt_id),
                    **fixture_options,
                ),
                timeout=settings.WEBSITE_AUDIT_TIMEOUT_SECONDS,
            )
        except WebsiteAuditCancelled:
            await _finish_cancelled(audit_id, user_id, attempt_id)
            return {"status": "cancelled"}
        except asyncio.TimeoutError:
            failure_metric, failure_finding = analyze_inspection_failure(audit.website_url, "request_timeout")
            failure_metric["failure_category"] = "audit_timeout"
            failure_finding["finding_code"] = "availability.audit_timeout"
            failure_finding["title"] = "Website audit exceeded its time budget"
            failure_finding["observation"] = "The audit stopped at its configured total time limit. This does not establish permanent website failure."
            result = {
                "status": "failed",
                "error_code": "audit_timeout",
                "identity_status": "candidate_uncertain",
                "identity_confidence": "low",
                "identity_evidence": [],
                "pages": [],
                "findings": [failure_finding],
                "contacts": [],
                "recommendations": [],
                "analyzer_status": {"website_resolution": "inspection_failed", "availability": "inspection_failed", "browser": "disabled_unisolated"},
                "metrics": {"failure": failure_metric, "duration_ms": settings.WEBSITE_AUDIT_TIMEOUT_SECONDS * 1000, "raw_network_bytes": None},
            }
        except Exception as exc:
            logger.error("website_audit_failed", audit_id=str(audit_id), error_type=type(exc).__name__)
            result = {
                "status": "failed",
                "error_code": "audit_worker_error",
                "identity_status": "candidate_uncertain",
                "identity_confidence": "low",
                "identity_evidence": [],
                "pages": [],
                "findings": [],
                "contacts": [],
                "recommendations": [],
                "analyzer_status": {"website_resolution": "inspection_failed", "availability": "inspection_failed", "browser": "disabled_unisolated"},
                "metrics": {
                    "duration_ms": None,
                    "raw_network_bytes": None,
                    "failure": {
                        "stage": "worker",
                        "exception_type": type(exc).__name__,
                        "sanitized_error_message": "An unexpected worker error stopped the audit; no unobserved findings were created.",
                    },
                },
            }

        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(user_id)
            audit = await db.scalar(select(WebsiteAudit).where(
                WebsiteAudit.id == audit_id, WebsiteAudit.user_id == user_id
            ).with_for_update())
            if not audit or audit.status in TERMINAL_STATUSES:
                return {"status": audit.status if audit else "missing"}
            if audit.attempt_id != attempt_id:
                return {"status": "superseded_attempt"}
            if audit.cancel_requested:
                audit.status = "cancelled"
                audit.completed_at = datetime.utcnow()
                await db.commit()
                return {"status": "cancelled"}
            place = await db.scalar(select(Place).where(Place.id == audit.place_id, Place.user_id == user_id).with_for_update())
            if not place:
                audit.status = "failed"
                audit.error_code = "lead_not_found"
                audit.completed_at = datetime.utcnow()
                await db.commit()
                return {"status": "failed"}
            if place.regional_pilot_id:
                try:
                    await ensure_regional_pilot_access(db, place.regional_pilot_id)
                except RegionalIndexError as exc:
                    audit.status = "cancelled"
                    audit.error_code = exc.code
                    audit.metrics = {}
                    audit.completed_at = datetime.utcnow()
                    await db.commit()
                    return {"status": "cancelled"}

            # A redelivered task may have reached the final write before its
            # acknowledgement. Clear only this audit's rows before re-saving.
            await db.execute(delete(WebsiteAuditPage).where(WebsiteAuditPage.audit_id == audit.id))
            await db.execute(delete(WebsiteFinding).where(WebsiteFinding.audit_id == audit.id))
            await db.execute(delete(WebsiteContact).where(WebsiteContact.audit_id == audit.id))
            await db.execute(delete(WebsiteRecommendation).where(WebsiteRecommendation.audit_id == audit.id))

            audit.status = result["status"]
            audit.error_code = result.get("error_code")
            audit.identity_status = result.get("identity_status", "candidate_uncertain")
            audit.identity_confidence = result.get("identity_confidence", "low")
            audit.identity_evidence = result.get("identity_evidence", [])
            audit.analyzer_status = {
                **(result.get("analyzer_status", {}) or {}),
                "pipeline_stage": "completed" if result.get("status") in {"completed", "partial"} else "failed",
            }
            audit.metrics = result.get("metrics", {})
            audit.progress_current = audit.progress_total
            audit.completed_at = datetime.utcnow()
            try:
                same_candidate = bool(place.website and normalize_http_url(place.website) == audit.website_url)
            except WebsiteInspectionError:
                same_candidate = False
            if same_candidate:
                place.website_identity_evidence = {
                    "audit_id": str(audit.id), "evidence": audit.identity_evidence,
                    "confidence": audit.identity_confidence,
                }
                place.website_association_status = (
                    "inspection_failed" if result["status"] == "failed" else audit.identity_status
                )
                place.website_inspected_at = datetime.utcnow()

            for page in result.get("pages", []):
                db.add(WebsiteAuditPage(user_id=user_id, audit_id=audit.id, **page))

            finding_rows = []
            finding_key_occurrences: dict[tuple[str, str], int] = {}
            for finding in result.get("findings", []):
                finding_identity = (str(finding.get("finding_code") or "observation")[:100], str(finding.get("source_url") or ""))
                duplicate_index = finding_key_occurrences.get(finding_identity, 0)
                finding_key_occurrences[finding_identity] = duplicate_index + 1
                row = WebsiteFinding(
                    user_id=user_id,
                    audit_id=audit.id,
                    place_id=place.id,
                    finding_key=_finding_key(finding, duplicate_index),
                    finding_code=finding["finding_code"],
                    category=finding["category"],
                    title=finding["title"],
                    observation=finding["observation"],
                    observation_status=finding["observation_status"],
                    severity=finding["severity"],
                    evidence_confidence=finding["evidence_confidence"],
                    source_url=finding.get("source_url"),
                    inspection_method=finding["inspection_method"],
                    measurement_values=finding.get("measurement_values") or {},
                    scope_limitations=finding.get("scope_limitations"),
                    suggested_next_action=finding.get("suggested_next_action"),
                    analyzer_name=finding["category"],
                    analyzer_version=ANALYZER_VERSION,
                )
                db.add(row)
                await db.flush()
                finding_rows.append(row)

            for contact in result.get("contacts", []):
                db.add(WebsiteContact(
                    user_id=user_id,
                    audit_id=audit.id,
                    place_id=place.id,
                    contact_type=contact["contact_type"],
                    value=contact["value"],
                    normalized_value=contact["normalized_value"],
                    source_url=contact["source_url"],
                    discovery_method=contact["method"],
                    published=contact.get("published", True),
                    deliverability_verified=contact.get("deliverability_verified"),
                    provider_provenance={
                        "business_record_provider": place.source_provider,
                        "website_source": audit.website_source,
                        "contact_source": "public_website",
                    },
                ))
            for recommendation in result.get("recommendations", []):
                # Resolve exact observations. A code can occur on several different pages.
                evidence_ids = [str(finding_rows[i].id) for i in recommendation["evidence_indices"]]
                if not evidence_ids or audit.identity_status != "verified_official" or audit.status != "completed":
                    raise ValueError("unsubstantiated_recommendation")
                db.add(WebsiteRecommendation(
                    user_id=user_id,
                    audit_id=audit.id,
                    place_id=place.id,
                    service_category=recommendation["service_category"],
                    classification=recommendation["classification"],
                    observation=recommendation["observation"],
                    human_verification_required=recommendation["human_verification_required"],
                    rationale=recommendation["rationale"],
                    evidence_finding_ids=evidence_ids,
                    evidence_confidence=recommendation["evidence_confidence"],
                    inspection_limitations=recommendation.get("inspection_limitations", []),
                ))
            await db.commit()
            return {"status": audit.status, "error_code": audit.error_code}
    except Exception as exc:
        failure_stage = "persistence" if result is not None else "worker"
        failure_code = "audit_persistence_error" if result is not None else "audit_worker_error"
        logger.error(
            "website_audit_task_failed",
            audit_id=str(audit_id),
            failure_stage=failure_stage,
            error_type=type(exc).__name__,
        )
        try:
            async with AsyncSessionLocal() as recovery_db:
                recovery_db.info["rls_user_id"] = str(user_id)
                audit = await recovery_db.scalar(select(WebsiteAudit).where(
                    WebsiteAudit.id == audit_id,
                    WebsiteAudit.user_id == user_id,
                ).with_for_update())
                if audit and audit.attempt_id == attempt_id and audit.status not in TERMINAL_STATUSES:
                    audit.status = "failed"
                    audit.error_code = failure_code
                    audit.analyzer_status = {
                        **(audit.analyzer_status or {}),
                        "pipeline_stage": "failed",
                        "failure_stage": failure_stage,
                    }
                    audit.metrics = {
                        **(audit.metrics or {}),
                        "failure": {
                            "stage": failure_stage,
                            "exception_type": type(exc).__name__,
                            "sanitized_error_message": "The audit stopped before its result could be saved; no unsupported findings were created.",
                        },
                    }
                    audit.completed_at = datetime.utcnow()
                    await recovery_db.commit()
        except Exception as recovery_exc:
            logger.error(
                "website_audit_failure_state_persist_failed",
                audit_id=str(audit_id),
                error_type=type(recovery_exc).__name__,
            )
            raise
        return {"status": "failed", "error_code": failure_code}
    finally:
        if owns_run:
            await _release_queue_reservation(audit_id)


async def _run_in_lane(audit_id: str, user_id: str, task_id: str):
    async with audit_lane() as acquired:
        if not acquired:
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = user_id
                row = await db.get(WebsiteAudit, UUID(audit_id))
                if not row or row.status in TERMINAL_STATUSES:
                    return {"status": row.status if row else "missing"}
                if queue_deadline(row.created_at) <= datetime.utcnow() and row.status == "pending":
                    row = await db.get(WebsiteAudit, UUID(audit_id), with_for_update=True, populate_existing=True)
                    if row.status == "pending":
                        row.received_at = row.received_at or await broker_receipt(row.task_id)
                        row.status = "cancelled" if row.cancel_requested else "failed"
                        row.error_code = None if row.cancel_requested else "worker_queue_timeout"
                        row.completed_at = datetime.utcnow()
                        await db.commit()
                        await _release_queue_reservation(UUID(audit_id))
                        return {"status": row.status, "error_code": row.error_code}
            return None
        return await _run(audit_id, user_id, task_id)


async def _worker_deadline(audit_id: str, user_id: str, task_id: str):
    return await asyncio.wait_for(
        _run_in_lane(audit_id, user_id, task_id), timeout=settings.WEBSITE_AUDIT_TIMEOUT_SECONDS + 25,
    )


async def _record_worker_deadline(audit_id: str, user_id: str, task_id: str):
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = user_id
        row = await db.get(WebsiteAudit, UUID(audit_id), with_for_update=True)
        if row and row.status not in TERMINAL_STATUSES and row.task_id == task_id:
            pending = row.started_at is None
            row.received_at = row.received_at or await broker_receipt(task_id)
            row.status = "cancelled" if row.cancel_requested else "failed"
            row.error_code = None if row.cancel_requested else ("worker_start_timeout" if pending else "worker_timeout")
            row.completed_at = datetime.utcnow()
            row.analyzer_status = {**row.analyzer_status, "pipeline_stage":row.status,
                                   "failure_stage":"claim" if pending else "worker"}
            await db.commit()
            await _release_queue_reservation(UUID(audit_id))
            return {"status":row.status, "error_code":row.error_code}
    return {"status":"superseded_delivery"}


@celery_app.task(
    bind=True,
    name="app.tasks.website_audit_task.run_website_audit",
    acks_late=True,
    reject_on_worker_lost=True,
    soft_time_limit=110,
    time_limit=130,
)
def run_website_audit(self, audit_id: str, expected_user_id: str) -> dict:
    try:
        result = run_worker(_worker_deadline(audit_id, expected_user_id, self.request.id))
    except (TimeoutError, OSError):
        logger.warning("website_audit_outer_deadline", audit_id=audit_id)
        try:
            result = run_worker(asyncio.wait_for(
                _record_worker_deadline(audit_id, expected_user_id, self.request.id), timeout=12,
            ))
        except (TimeoutError, OSError) as exc:
            raise self.retry(exc=exc, countdown=LOCK_RETRY_SECONDS, max_retries=3)
    if result is None:
        raise self.retry(countdown=LOCK_RETRY_SECONDS, max_retries=2000)
    return result
