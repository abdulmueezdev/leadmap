"""One idempotent Celery task for the persistent discovery pipeline."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime
from uuid import UUID

import structlog
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.all_models import EnrichmentResult, Place, SearchSession, Settings, search_session_places
from app.services.enrichment import EnrichmentService, FixtureEnrichmentService
from app.services.places_api import PlacesProviderError, build_business_provider
from app.services.scoring import score_places_for_session
from app.tasks.celery_app import celery_app

logger = structlog.get_logger("leadmap.scan_worker")
TERMINAL_STATUSES = {"completed", "failed", "cancelled"}


def _decrypt_api_key(encrypted: str) -> str:
    try:
        key_bytes = bytes.fromhex(settings.ENCRYPTION_KEY)
        fernet = Fernet(base64.urlsafe_b64encode(key_bytes))
        return fernet.decrypt(encrypted.encode()).decode()
    except (ValueError, TypeError, InvalidToken):
        raise PlacesProviderError("credential_decryption_failed")


async def _user_places_key(db, user_id: UUID) -> str | None:
    user_settings = await db.scalar(select(Settings).where(Settings.user_id == user_id))
    if user_settings and user_settings.google_api_key_encrypted:
        return _decrypt_api_key(user_settings.google_api_key_encrypted)
    return settings.GOOGLE_PLACES_API_KEY or None


async def _cancelled(db, session_id: UUID) -> bool:
    session = await db.get(SearchSession, session_id)
    if session:
        await db.refresh(session)
    return not session or session.cancel_requested or session.status in TERMINAL_STATUSES


async def _set_terminal(
    session_id: UUID,
    expected_user_id: UUID,
    status: str,
    error_code: str | None = None,
) -> None:
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(expected_user_id)
        session = await db.get(SearchSession, session_id, with_for_update=True)
        if not session or session.status in TERMINAL_STATUSES:
            return
        session.status = "cancelled" if session.cancel_requested else status
        session.error_code = None if session.status == "cancelled" else error_code
        session.completed_at = datetime.utcnow()
        await db.commit()


async def _store_places(db, session: SearchSession, places_data: list[dict]) -> list[UUID]:
    place_ids: list[UUID] = []
    seen_ids: set[str] = set()
    for item in places_data:
        provider_id = item.get("google_place_id")
        name = item.get("name")
        if not provider_id or not name or provider_id in seen_ids:
            continue
        seen_ids.add(provider_id)
        values = {
            "user_id": session.user_id,
            "source_provider": item.get("source_provider") or "google_places",
            "google_place_id": provider_id,
            "name": name,
            "formatted_address": item.get("formatted_address"),
            "city": item.get("city"),
            "phone": item.get("phone"),
            "website": item.get("website"),
            "website_status": item.get("website_status") or ("present" if item.get("website") else "unknown"),
            "rating": item.get("rating"),
            "user_ratings_total": item.get("user_ratings_total"),
            "place_types": item.get("place_types"),
            "latitude": item.get("latitude"),
            "longitude": item.get("longitude"),
        }
        stmt = insert(Place).values(**values).on_conflict_do_update(
            index_elements=[Place.user_id, Place.source_provider, Place.google_place_id],
            set_={
                key: value for key, value in values.items()
                if key not in {"user_id", "source_provider", "google_place_id"}
            },
        ).returning(Place.id)
        place_id = (await db.execute(stmt)).scalar_one()
        await db.execute(
            insert(search_session_places)
            .values(session_id=session.id, place_id=place_id)
            .on_conflict_do_nothing(index_elements=["session_id", "place_id"])
        )
        place_ids.append(place_id)
    session.places_fetched = len(place_ids)
    await db.commit()
    return place_ids


async def _save_enrichment(db, place_id: UUID, result: dict) -> None:
    signals = result.get("signals") or {}
    values = {
        "place_id": place_id,
        "is_live": signals.get("is_live"),
        "http_status": result.get("http_status"),
        "has_contact_form": signals.get("has_contact_form"),
        "has_booking_link": signals.get("has_booking_link"),
        "has_viewport_meta": signals.get("has_viewport_meta"),
        "success": bool(result.get("success")),
        "error_message": result.get("error_code"),
        "cms_detected": signals.get("cms_detected"),
        "emails_found": signals.get("emails_found"),
        "social_links": signals.get("social_links"),
        "tech_stack": signals.get("tech_stack"),
    }
    stmt = insert(EnrichmentResult).values(**values).on_conflict_do_update(
        index_elements=[EnrichmentResult.place_id],
        set_={key: value for key, value in values.items() if key != "place_id"},
    )
    await db.execute(stmt)


async def async_run_scan(session_id: str, expected_user_id: str) -> None:
    scan_uuid = UUID(session_id)
    user_uuid = UUID(expected_user_id)
    try:
        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(user_uuid)
            session = await db.get(SearchSession, scan_uuid, with_for_update=True)
            if not session or session.user_id != user_uuid or session.status in TERMINAL_STATUSES:
                return
            if session.cancel_requested:
                session.status = "cancelled"
                session.completed_at = datetime.utcnow()
                await db.commit()
                return
            session.status = "gathering"
            session.started_at = session.started_at or datetime.utcnow()
            session.error_code = None
            await db.commit()

            if not session.mock_data_mode and not settings.GOOGLE_PLACES_STORAGE_APPROVED:
                raise PlacesProviderError("provider_storage_not_approved")
            api_key = None if session.mock_data_mode else await _user_places_key(db, session.user_id)
            provider = build_business_provider(api_key=api_key, fixture_mode=session.mock_data_mode)
            places_data = await provider.text_search(session.query, session.city, session.max_results)
            if await _cancelled(db, scan_uuid):
                await _set_terminal(scan_uuid, user_uuid, "cancelled")
                return

            session = await db.get(SearchSession, scan_uuid)
            if not session:
                return
            place_ids = await _store_places(db, session, places_data)
            session = await db.get(SearchSession, scan_uuid)
            if not session:
                return
            session.status = "enriching"
            await db.commit()

            enricher = FixtureEnrichmentService() if session.mock_data_mode else EnrichmentService()
            for place_id in place_ids:
                if await _cancelled(db, scan_uuid):
                    await _set_terminal(scan_uuid, user_uuid, "cancelled")
                    return
                place = await db.get(Place, place_id)
                result = await enricher.enrich_url(place.website if place else None)
                await _save_enrichment(db, place_id, result)
                session = await db.get(SearchSession, scan_uuid)
                if not session:
                    return
                session.places_enriched += 1
                await db.commit()

            if await _cancelled(db, scan_uuid):
                await _set_terminal(scan_uuid, user_uuid, "cancelled")
                return
            session = await db.get(SearchSession, scan_uuid)
            if not session:
                return
            session.status = "scoring"
            await db.commit()
            scored_count = await score_places_for_session(db, str(scan_uuid))

            session = await db.get(SearchSession, scan_uuid, with_for_update=True)
            if not session or session.status in TERMINAL_STATUSES:
                return
            if session.cancel_requested:
                session.status = "cancelled"
            else:
                session.status = "completed"
                session.places_scored = scored_count
            session.completed_at = datetime.utcnow()
            await db.commit()
    except PlacesProviderError as exc:
        logger.info("scan_provider_failed", scan_id=session_id, error_code=exc.code)
        await _set_terminal(scan_uuid, user_uuid, "failed", exc.code)
    except Exception:
        logger.exception("scan_worker_failed", scan_id=session_id)
        await _set_terminal(scan_uuid, user_uuid, "failed", "worker_failed")


@celery_app.task(name="app.tasks.scan_task.process_scan", acks_late=True)
def process_scan(session_id: str, user_id: str) -> None:
    asyncio.run(async_run_scan(session_id, user_id))


def enqueue_scan(session_id: str, user_id: str) -> None:
    process_scan.delay(session_id, user_id)
