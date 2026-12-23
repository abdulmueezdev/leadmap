"""One idempotent Celery task for the persistent discovery pipeline."""

from __future__ import annotations

import asyncio
import base64
from datetime import datetime
from uuid import UUID

import structlog
from cryptography.fernet import Fernet, InvalidToken
from sqlalchemy import case, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.core.database import AsyncSessionLocal
from app.models.all_models import EnrichmentResult, Place, QualificationProfile, RegionalIndexControl, SearchSession, Settings, search_session_places
from app.services.enrichment import EnrichmentService, FixtureEnrichmentService
from app.services.data_policy import DataPolicyError, can_analyze, can_retain
from app.services.overture_places import OvertureProviderError
from app.services.regional_discovery import (
    RegionalIndexError,
    ensure_regional_pilot_access,
    pilot_authorization_status,
    search_many as search_regional_index,
)
from app.services.places_api import PlacesProviderError, build_business_provider
from app.services.scoring import score_places_for_session
from app.services.qualification_store import allowed, qualify
from app.tasks.celery_app import celery_app
from app.tasks.worker_loop import run_worker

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
    provider_metadata: dict | None = None,
) -> None:
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(expected_user_id)
        session = await db.get(SearchSession, session_id, with_for_update=True)
        if not session or session.status in TERMINAL_STATUSES:
            return
        session.status = "cancelled" if session.cancel_requested else status
        session.error_code = None if session.status == "cancelled" else error_code
        if provider_metadata is not None:
            session.provider_metadata = provider_metadata
        session.completed_at = datetime.utcnow()
        await db.commit()


async def _store_places(db, session: SearchSession, places_data: list[dict]) -> list[UUID]:
    place_ids: list[UUID] = []
    seen_ids: set[tuple[str, str]] = set()
    for item in places_data:
        provider = item.get("source_provider") or session.provider or "google_places"
        provider_id = item.get("external_provider_id") or item.get("google_place_id")
        name = item.get("name")
        if not provider_id or not name or (provider, provider_id) in seen_ids:
            continue
        provenance = item.get("source_provenance")
        license_id = item.get("license_id")
        if not can_retain(provider, license_id, provenance) or not can_analyze(provider, license_id, provenance):
            raise PlacesProviderError("data_policy_denied")
        seen_ids.add((provider, provider_id))
        values = {
            "user_id": session.user_id,
            "source_provider": provider,
            "google_place_id": item.get("google_place_id") if provider in {"google_places", "fixture"} else None,
            "external_provider_id": provider_id,
            "regional_pilot_id": session.regional_pilot_id,
            "name": name,
            "formatted_address": item.get("formatted_address"),
            "city": item.get("city"),
            "country": item.get("country"),
            "phone": item.get("phone"),
            "website": item.get("website"),
            "website_status": item.get("website_status") or ("present" if item.get("website") else "unknown"),
            "website_source": ("user" if provider == "user_import" else "provider") if item.get("website") else None,
            "website_association_status": (
                "user_supplied" if provider == "user_import" else
                "candidate_uncertain" if provider == "overture_places" and session.regional_pilot_id else
                "provider_supplied"
            ) if item.get("website") else "unavailable",
            "website_identity_evidence": {},
            "website_associated_at": datetime.utcnow() if item.get("website") else None,
            "rating": item.get("rating"),
            "user_ratings_total": item.get("user_ratings_total"),
            "place_types": item.get("place_types"),
            "primary_category": item.get("primary_category"),
            "secondary_categories": item.get("secondary_categories"),
            "latitude": item.get("latitude"),
            "longitude": item.get("longitude"),
            "provider_confidence": item.get("provider_confidence"),
            "operating_status": item.get("operating_status") or "unknown",
            "source_data_version": item.get("source_data_version"),
            "source_provenance": provenance or {"provider": provider, "external_provider_id": provider_id},
            "applicable_licenses": item.get("applicable_licenses"),
            "license_id": license_id or ("fixture-internal" if provider == "fixture" else "unknown"),
            "attribution": item.get("attribution"),
            "retention_allowed": bool(item.get("retention_allowed", provider == "fixture")),
            "analysis_allowed": bool(item.get("analysis_allowed", provider == "fixture")),
            "export_allowed": bool(item.get("export_allowed", provider == "fixture")),
            "field_states": item.get("field_states") or {
                "rating": "unknown" if item.get("rating") is None else "present",
                "review_count": "unknown" if item.get("user_ratings_total") is None else "present",
                "website": item.get("website_status") or ("present" if item.get("website") else "unknown"),
                "phone": "present" if item.get("phone") else "unknown",
            },
            "collected_at": datetime.utcnow(),
        }
        candidate = insert(Place).values(**values)
        if session.regional_pilot_id:
            stmt = candidate.on_conflict_do_nothing(
                index_elements=[Place.user_id, Place.source_provider, Place.external_provider_id],
                index_where=Place.external_provider_id.is_not(None),
            ).returning(Place.id)
            place_id = (await db.execute(stmt)).scalar_one_or_none()
            if place_id is None:
                existing = await db.scalar(select(Place).where(
                    Place.user_id == session.user_id,
                    Place.source_provider == provider,
                    Place.external_provider_id == provider_id,
                ))
                if (not existing or existing.regional_pilot_id != session.regional_pilot_id
                        or not can_retain(existing.source_provider, existing.license_id, existing.source_provenance)):
                    continue
                place_id = existing.id
        else:
        # Discovery refreshes provider fields without undoing a user association
        # or detaching evidence from an unchanged provider website.
            keep_website = or_(Place.website_source == "user", (
                Place.website.is_not(None) & Place.website.is_not_distinct_from(candidate.excluded.website)
            ))
            updates = {key:getattr(candidate.excluded, key) for key in values
                       if key not in {"user_id", "source_provider", "google_place_id", "external_provider_id"}}
            for key in ("website", "website_status", "website_source", "website_association_status",
                        "website_identity_evidence", "website_associated_at"):
                updates[key] = case((keep_website, getattr(Place, key)), else_=updates[key])
            updates["website_inspected_at"] = case((keep_website, Place.website_inspected_at), else_=None)
            updates["field_states"] = case((keep_website, func.jsonb_set(
                candidate.excluded.field_states, text("'{website}'"), func.to_jsonb(Place.website_status)
            )), else_=updates["field_states"])
            stmt = candidate.on_conflict_do_update(
                index_elements=[Place.user_id, Place.source_provider, Place.external_provider_id],
                index_where=Place.external_provider_id.is_not(None),
                set_=updates,
            ).returning(Place.id)
            place_id = (await db.execute(stmt)).scalar_one()
        await db.execute(
            insert(search_session_places)
            .values(session_id=session.id, place_id=place_id)
            .on_conflict_do_nothing(index_elements=["session_id", "place_id"])
        )
        place_ids.append(place_id)
    session.places_fetched = len(place_ids)
    if session.regional_pilot_id:
        auth_ok, auth_code = pilot_authorization_status()
        if not auth_ok:
            raise RegionalIndexError(auth_code)
        control = await db.scalar(select(RegionalIndexControl).where(
            RegionalIndexControl.location_id == session.location_id,
        ).execution_options(populate_existing=True))
        if (not control or control.pilot_id != session.regional_pilot_id
                or control.status != "active" or not control.pilot_expires_at
                or control.pilot_expires_at <= datetime.utcnow()):
            raise RegionalIndexError("regional_index_expired")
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

            if not session.mock_data_mode and session.provider == "google_places":
                raise PlacesProviderError("provider_storage_not_approved")
            if session.provider == "overture_places" and not settings.OVERTURE_ENABLED:
                raise OvertureProviderError("provider_not_configured")
            api_key = None if session.mock_data_mode else None
            if session.provider == "overture_places" and not session.mock_data_mode:
                if not settings.REGIONAL_INDEX_ENABLED:
                    raise RegionalIndexError("regional_index_disabled")
                if not session.regional_pilot_id:
                    raise RegionalIndexError("regional_index_missing")
                categories = (session.opportunity_intent.get("categories") or [session.category or ""]
                              if session.opportunity_intent else [session.category or ""])
                places_data, provider_metadata = await search_regional_index(
                    db, user_uuid, categories, session.location_id or "", session.max_results,
                    research_service=(session.opportunity_intent or {}).get("service"),
                    cancelled=lambda: _cancelled(db, scan_uuid),
                )
                session.provider_metadata = provider_metadata
                await db.commit()
            else:
                provider = build_business_provider(api_key=api_key, fixture_mode=session.mock_data_mode, provider=session.provider)
                places_data = await provider.text_search(session.query, session.city, session.max_results)
            if await _cancelled(db, scan_uuid):
                await _set_terminal(scan_uuid, user_uuid, "cancelled")
                return

            if session.regional_pilot_id:
                await ensure_regional_pilot_access(db, session.regional_pilot_id)

            session = await db.get(SearchSession, scan_uuid)
            if not session:
                return
            place_ids = await _store_places(db, session, places_data)
            session = await db.get(SearchSession, scan_uuid)
            if not session:
                return
            regional_index_run = bool(session.regional_pilot_id)
            session.status = "scoring" if regional_index_run else "enriching"
            await db.commit()

            if not regional_index_run:
                enricher = FixtureEnrichmentService() if session.mock_data_mode else EnrichmentService()
                for place_id in place_ids:
                    if await _cancelled(db, scan_uuid):
                        await _set_terminal(scan_uuid, user_uuid, "cancelled")
                        return
                    place = await db.get(Place, place_id)
                    result = await enricher.enrich_url(place.website if place else None)
                    await _save_enrichment(db, place_id, result)
                    if place and place.website:
                        place.website_inspected_at = datetime.utcnow()
                        states = dict(place.field_states or {})
                        states["website_inspection"] = "observed_present" if result.get("success") else "inspection_failed"
                        place.field_states = states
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
            if session.regional_pilot_id:
                await ensure_regional_pilot_access(db, session.regional_pilot_id)
            scored_count = await score_places_for_session(db, str(scan_uuid))

            session = await db.get(SearchSession, scan_uuid)
            if session and session.opportunity_profile_id:
                if session.regional_pilot_id:
                    await ensure_regional_pilot_access(db, session.regional_pilot_id)
                profile = await db.scalar(select(QualificationProfile).where(
                    QualificationProfile.id == session.opportunity_profile_id,
                    QualificationProfile.user_id == user_uuid,
                ))
                if not profile:
                    raise RuntimeError("opportunity_profile_unavailable")
                for place_id in place_ids:
                    place = await db.scalar(select(Place).where(Place.id == place_id, Place.user_id == user_uuid))
                    if place and allowed(place):
                        await qualify(db, user_uuid, place, profile, persist=True)

            session = await db.get(SearchSession, scan_uuid, with_for_update=True)
            if not session or session.status in TERMINAL_STATUSES:
                return
            if session.cancel_requested:
                session.status = "cancelled"
                session.completed_at = datetime.utcnow()
                await db.commit()
                return
            if session.regional_pilot_id:
                await ensure_regional_pilot_access(db, session.regional_pilot_id)
            session.status = "completed"
            session.places_scored = scored_count
            session.completed_at = datetime.utcnow()
            await db.commit()
    except PlacesProviderError as exc:
        logger.info("scan_provider_failed", scan_id=session_id, error_code=exc.code)
        if exc.code == "scan_cancelled":
            await _set_terminal(scan_uuid, user_uuid, "cancelled")
        else:
            await _set_terminal(scan_uuid, user_uuid, "failed", exc.code)
    except OvertureProviderError as exc:
        logger.info("scan_provider_failed", scan_id=session_id, error_code=exc.code)
        if exc.code == "scan_cancelled":
            await _set_terminal(scan_uuid, user_uuid, "cancelled", provider_metadata=exc.metadata)
        else:
            await _set_terminal(scan_uuid, user_uuid, "failed", exc.code, exc.metadata)
    except RegionalIndexError as exc:
        logger.info("scan_regional_index_failed", scan_id=session_id, error_code=exc.code)
        if exc.code == "scan_cancelled":
            await _set_terminal(scan_uuid, user_uuid, "cancelled", provider_metadata=exc.metadata)
        else:
            await _set_terminal(scan_uuid, user_uuid, "failed", exc.code, exc.metadata)
    except DataPolicyError as exc:
        logger.info("scan_data_policy_denied", scan_id=session_id, error_code=exc.code)
        await _set_terminal(scan_uuid, user_uuid, "failed", exc.code)
    except Exception:
        logger.exception("scan_worker_failed", scan_id=session_id)
        await _set_terminal(scan_uuid, user_uuid, "failed", "worker_failed")


@celery_app.task(name="app.tasks.scan_task.process_scan", acks_late=True)
def process_scan(session_id: str, user_id: str) -> None:
    run_worker(async_run_scan(session_id, user_id))


def enqueue_scan(session_id: str, user_id: str) -> None:
    process_scan.delay(session_id, user_id)
