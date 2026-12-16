"""Tenant-scoped CSV import work reuses the scan enrichment and scoring path."""

from __future__ import annotations

import asyncio
import hashlib
from datetime import datetime
from uuid import UUID

from sqlalchemy import select

from app.core.database import AsyncSessionLocal
from app.models.all_models import ImportJob, Place, SearchSession
from app.services.data_policy import DataPolicyError, evaluate_user_import
from app.services.enrichment import EnrichmentService
from app.services.scoring import score_places_for_session
from app.tasks.celery_app import celery_app
from app.tasks.scan_task import _cancelled, _save_enrichment, _set_terminal, _store_places


def _row_identity(row: dict) -> str:
    fields = ("name", "address", "city", "country", "category")
    normalized = "\0".join(" ".join(str(row.get(field) or "").casefold().split()) for field in fields)
    return "csv:" + hashlib.sha256(normalized.encode("utf-8")).hexdigest()


async def async_run_import(import_id: str, expected_user_id: str) -> None:
    job_uuid = UUID(import_id)
    user_uuid = UUID(expected_user_id)
    try:
        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(user_uuid)
            job = await db.scalar(select(ImportJob).where(ImportJob.id == job_uuid, ImportJob.user_id == user_uuid).with_for_update())
            if not job or job.status != "pending" or not job.permission_confirmed:
                return
            session = await db.get(SearchSession, job.session_id)
            if not session or session.user_id != user_uuid:
                job.status = "failed"
                job.error_code = "import_session_missing"
                job.rows_json = []
                job.completed_at = datetime.utcnow()
                await db.commit()
                return
            job.status = "running"
            session.status = "gathering"
            session.started_at = datetime.utcnow()
            await db.commit()

            normalized_rows = []
            seen: set[str] = set()
            duplicates = 0
            for row in job.rows_json or []:
                if await _cancelled(db, session.id):
                    job.status = "cancelled"
                    job.rows_json = []
                    job.completed_at = datetime.utcnow()
                    await db.commit()
                    await _set_terminal(session.id, user_uuid, "cancelled")
                    return
                source_information = str(row.get("source_information") or "")
                policy = evaluate_user_import(source_information, job.permission_confirmed)
                provider_id = _row_identity(row)
                if provider_id in seen:
                    duplicates += 1
                    continue
                seen.add(provider_id)
                existing = await db.scalar(select(Place.id).where(
                    Place.user_id == user_uuid,
                    Place.source_provider == "user_import",
                    Place.external_provider_id == provider_id,
                ))
                if existing:
                    duplicates += 1
                normalized_rows.append({
                    "source_provider": "user_import",
                    "external_provider_id": provider_id,
                    "google_place_id": None,
                    "name": row["name"],
                    "formatted_address": row.get("address"),
                    "city": row.get("city"),
                    "country": row.get("country"),
                    "phone": row.get("phone"),
                    "website": row.get("website"),
                    "website_status": "present" if row.get("website") else "unknown",
                    "website_source": "user" if row.get("website") else None,
                    "website_association_status": "user_supplied" if row.get("website") else "unavailable",
                    "website_identity_evidence": {},
                    "website_associated_at": datetime.utcnow() if row.get("website") else None,
                    "rating": None,
                    "user_ratings_total": None,
                    "place_types": [row["category"]] if row.get("category") else [],
                    "primary_category": row.get("category"),
                    "secondary_categories": [],
                    "operating_status": "unknown",
                    "source_data_version": "user_supplied",
                    "source_provenance": {
                        "provider": "user_import",
                        "declared_source": source_information,
                        "user_attested_permission": True,
                    },
                    "applicable_licenses": policy["applicable_licenses"],
                    "license_id": policy["license_id"],
                    "attribution": policy["attribution"],
                    "retention_allowed": policy["retention_allowed"],
                    "analysis_allowed": policy["analysis_allowed"],
                    "export_allowed": policy["export_allowed"],
                    "field_states": {
                        "name": "user_supplied_unverified",
                        "website": "user_supplied_unverified" if row.get("website") else "unknown",
                        "phone": "user_supplied_unverified" if row.get("phone") else "unknown",
                        "address": "user_supplied_unverified" if row.get("address") else "unknown",
                        "rating": "unknown",
                        "review_count": "unknown",
                    },
                })

            job.duplicate_rows = duplicates
            job.processed_rows = len(job.rows_json or [])
            job.rows_json = []
            await db.commit()
            place_ids = await _store_places(db, session, normalized_rows)
            session = await db.get(SearchSession, session.id)
            session.status = "enriching"
            await db.commit()
            enricher = EnrichmentService()
            for place_id in place_ids:
                if await _cancelled(db, session.id):
                    await _set_terminal(session.id, user_uuid, "cancelled")
                    job.status = "cancelled"
                    job.completed_at = datetime.utcnow()
                    await db.commit()
                    return
                place = await db.get(Place, place_id)
                result = await enricher.enrich_url(place.website if place else None)
                await _save_enrichment(db, place_id, result)
                if place and place.website:
                    place.website_inspected_at = datetime.utcnow()
                    states = dict(place.field_states or {})
                    states["website_inspection"] = "observed_present" if result.get("success") else "inspection_failed"
                    place.field_states = states
                session.places_enriched += 1
                await db.commit()

            session.status = "scoring"
            await db.commit()
            session.places_scored = await score_places_for_session(db, str(session.id))
            session.status = "completed"
            session.completed_at = datetime.utcnow()
            job.status = "completed"
            job.completed_at = datetime.utcnow()
            await db.commit()
    except DataPolicyError as exc:
        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(user_uuid)
            job = await db.get(ImportJob, job_uuid)
            if job:
                job.status = "failed"
                job.error_code = exc.code
                job.rows_json = []
                job.completed_at = datetime.utcnow()
                await db.commit()
            if job and job.session_id:
                await _set_terminal(job.session_id, user_uuid, "failed", exc.code)
    except Exception:
        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(user_uuid)
            job = await db.get(ImportJob, job_uuid)
            if job:
                job.status = "failed"
                job.error_code = "import_failed"
                job.rows_json = []
                job.completed_at = datetime.utcnow()
                await db.commit()
                if job.session_id:
                    await _set_terminal(job.session_id, user_uuid, "failed", "import_failed")


@celery_app.task(name="app.tasks.import_task.process_import", acks_late=True)
def process_import(import_id: str, user_id: str) -> None:
    asyncio.run(async_run_import(import_id, user_id))
