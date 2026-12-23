"""Read-only, tenant-safe discovery from the filtered Lahore pilot index."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import stat
import subprocess
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Awaitable, Callable
from uuid import UUID

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.all_models import (
    RegionalIndexControl,
    RegionalIndexEntry,
    RegionalIndexRevision,
    SuppressionEntry,
)
from app.services.data_policy import can_analyze, can_retain
from app.services.discovery_locations import get_location
from app.services.overture_places import CATEGORY_MAP
from app.services.regional_index_integrity import entry_sha256
from app.services.opportunity_research import RESEARCH_PRIORITY_VERSION, prioritize_before_limit
from app.services.website_intelligence.recommendations import SERVICES


PILOT_LOCATION = "lahore_pk"
PILOT_RETENTION = timedelta(days=30)
ROLLBACK_RETENTION = timedelta(days=7)
MAX_CANDIDATES_EXAMINED = 100_000
PAGE_SIZE = 256
APPROVED_RELEASE_SCHEMAS = {"2026-11-18.0": "v2.0.0"}
PILOT_AUTHORIZATION_FILE = Path(__file__).resolve().parents[3] / "private_review/phase3g/owner-authorization.json"
SOURCE_ELIGIBILITY_PENDING = (
    "per-record source eligibility is not yet observed; real provider data not acquired"
)


class RegionalIndexError(Exception):
    def __init__(self, code: str, metadata: dict[str, Any] | None = None):
        super().__init__(code)
        self.code = code
        self.metadata = metadata or {}


def filevault_status() -> tuple[bool, str]:
    """Read FileVault state without exposing host details or invoking credentials."""
    if platform.system() != "Darwin":
        return False, "host_encryption_unverified"
    try:
        result = subprocess.run(
            ["/usr/bin/fdesetup", "status"],
            check=False,
            capture_output=True,
            text=True,
            timeout=3,
            env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"},
        )
    except (OSError, subprocess.TimeoutExpired):
        return False, "host_encryption_unverified"
    if result.returncode == 0 and "FileVault is On." in result.stdout:
        return True, "verified"
    if result.returncode == 0 and "FileVault is Off." in result.stdout:
        return False, "host_encryption_disabled"
    return False, "host_encryption_unverified"


def pilot_authorization_status(
    path: Path = PILOT_AUTHORIZATION_FILE,
    *,
    allow_source_check_only: bool = False,
) -> tuple[bool, str]:
    """Require the private owner authorization record on the local pilot host."""
    try:
        if path.is_symlink() or not path.is_file():
            return False, "authorization_missing"
        if stat.S_IMODE(path.stat().st_mode) & 0o077:
            return False, "authorization_permissions_invalid"
        parent = path.parent
        while parent != parent.parent:
            if parent.is_symlink():
                return False, "authorization_path_invalid"
            if parent.name == "private_review":
                if stat.S_IMODE(parent.stat().st_mode) & 0o077:
                    return False, "authorization_permissions_invalid"
                break
            parent = parent.parent
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return False, "authorization_invalid"
    if not isinstance(payload, dict):
        return False, "authorization_revoked"
    status = payload.get("status")
    if not isinstance(status, str) or any(term in status.casefold() for term in ("revoked", "denied", "expired")):
        return False, "authorization_revoked"
    if "approved" not in status.casefold():
        return False, "authorization_status_invalid"
    if payload.get("real_ingestion_permitted_now") is not True:
        return False, "authorization_blocked"
    if payload.get("scope") != "internal Lahore, Pakistan technical discovery pilot":
        return False, "authorization_scope_invalid"
    if not isinstance(payload.get("retention_days_max"), int) or payload["retention_days_max"] > 30:
        return False, "authorization_retention_invalid"
    if not isinstance(payload.get("rollback_days_max"), int) or payload["rollback_days_max"] > 7:
        return False, "authorization_rollback_invalid"
    if payload.get("initially_approved_release") != "2026-11-18.0":
        return False, "authorization_release_invalid"
    expires = next((payload[key] for key in ("expires_at", "authorization_expires_at", "valid_until")
                    if key in payload), None)
    if expires is not None:
        if not isinstance(expires, str):
            return False, "authorization_expiry_invalid"
        try:
            expiry = datetime.fromisoformat(expires.replace("Z", "+00:00"))
        except ValueError:
            return False, "authorization_expiry_invalid"
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        if expiry <= datetime.now(timezone.utc):
            return False, "authorization_expired"
    blockers = payload.get("blockers", [])
    if not isinstance(blockers, list):
        return False, "authorization_conditions_unresolved"
    if blockers:
        if allow_source_check_only and blockers == [SOURCE_ELIGIBILITY_PENDING]:
            return True, "source_check_only"
        return False, "authorization_conditions_unresolved"
    return True, "authorized"


def _manifest_digest(manifest: Any) -> str | None:
    if not isinstance(manifest, dict):
        return None
    try:
        canonical = json.dumps(manifest, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    except (TypeError, ValueError):
        return None
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


async def regional_index_status(
    db: AsyncSession,
    location_id: str = PILOT_LOCATION,
    *,
    storage_checker: Callable[[], tuple[bool, str]] | None = None,
    authorization_checker: Callable[[], tuple[bool, str]] = pilot_authorization_status,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Return sanitized availability/freshness only; never expose index records."""
    checked_at = now or datetime.utcnow()
    if storage_checker is not None:
        storage_ok, storage_state = storage_checker()
    else:
        try:
            storage_ok = bool(await db.scalar(text(
                "SELECT coalesce(public.leadmap_regional_storage_verified(), false)"
            )))
        except Exception:
            storage_ok = False
        storage_state = "verified" if storage_ok else "storage_unverified"
    authorization_ok, authorization_state = authorization_checker()
    control = await db.get(RegionalIndexControl, location_id)
    base: dict[str, Any] = {
        "location_id": location_id,
        "enabled": False,
        "status": "missing",
        "storage_status": storage_state,
        "authorization_status": authorization_state,
        "release": None,
        "schema_version": None,
        "record_count": 0,
        "indexed_at": None,
        "age_days": None,
        "pilot_expires_at": None,
        "rollback_available": False,
    }
    if not settings.REGIONAL_INDEX_ENABLED:
        return {**base, "status": "disabled"}
    if location_id != PILOT_LOCATION:
        return {**base, "status": "unsupported_location"}
    if not control:
        return base
    if control.status != "active":
        return {**base, "status": "expired" if control.status == "expired" else "shutdown",
                "pilot_expires_at": control.pilot_expires_at.isoformat() if control.pilot_expires_at else None}
    if not control.current_revision_id:
        return {**base, "status": "missing",
                "pilot_expires_at": control.pilot_expires_at.isoformat() if control.pilot_expires_at else None}
    if not control.pilot_started_at or not control.pilot_expires_at or control.pilot_expires_at <= checked_at:
        return {**base, "status": "expired",
                "pilot_expires_at": control.pilot_expires_at.isoformat() if control.pilot_expires_at else None}

    revision = await db.get(RegionalIndexRevision, control.current_revision_id)
    if not revision or revision.status != "active":
        return {**base, "status": "invalid",
                "pilot_expires_at": control.pilot_expires_at.isoformat()}
    expected_schema = APPROVED_RELEASE_SCHEMAS.get(revision.source_data_version)
    if (not expected_schema or expected_schema != revision.source_schema_version
            or revision.location_id != PILOT_LOCATION or revision.source_provider != "overture_places"
            or revision.record_count < 0 or not revision.manifest_sha256
            or not isinstance(revision.manifest, dict)
            or not isinstance(revision.manifest.get("entries_sha256"), str)
            or len(revision.manifest["entries_sha256"]) != 64
            or _manifest_digest(revision.manifest) != revision.manifest_sha256):
        return {**base, "status": "invalid", "pilot_expires_at": control.pilot_expires_at.isoformat()}
    actual_count = await db.scalar(
        select(func.count())
        .select_from(RegionalIndexEntry)
        .where(RegionalIndexEntry.revision_id == revision.id)
    )
    if actual_count != revision.record_count:
        return {**base, "status": "invalid", "pilot_expires_at": control.pilot_expires_at.isoformat()}
    age = max(0, (checked_at - (revision.activated_at or revision.created_at)).days)
    common = {
        **base,
        "release": revision.source_data_version,
        "schema_version": revision.source_schema_version,
        "record_count": revision.record_count,
        "indexed_at": (revision.activated_at or revision.created_at).isoformat(),
        "age_days": age,
        "pilot_expires_at": control.pilot_expires_at.isoformat(),
        "rollback_available": bool(control.previous_revision_id and control.previous_revision_id != control.current_revision_id),
    }
    if not storage_ok:
        return {**common, "status": storage_state}
    if not authorization_ok:
        return {**common, "status": authorization_state}
    if common["rollback_available"]:
        previous = await db.get(RegionalIndexRevision, control.previous_revision_id)
        common["rollback_available"] = bool(
            previous and previous.status == "rollback" and previous.rollback_expires_at
            and previous.rollback_expires_at > checked_at
        )
    return {**common, "enabled": True, "status": "ready"}


async def ensure_regional_pilot_access(db: AsyncSession, pilot_id: UUID) -> dict[str, Any]:
    """Recheck approval, physical storage and the fixed pilot clock before a copy read."""
    control = await db.get(RegionalIndexControl, PILOT_LOCATION)
    if not control or control.pilot_id != pilot_id:
        raise RegionalIndexError("regional_pilot_identity_unavailable")
    status = await regional_index_status(db, PILOT_LOCATION)
    if not status["enabled"]:
        raise RegionalIndexError(f"regional_index_{status['status']}", {"status": status["status"]})
    return status


def _within_location(row: RegionalIndexEntry, location) -> bool:
    west, south, east, north = location.bbox
    return (
        row.country == location.country
        and row.city.casefold() in location.localities
        and south <= row.latitude <= north
        and west <= row.longitude <= east
    )


def _eligible_row(row: RegionalIndexEntry) -> bool:
    provider = "overture_places"
    provenance = row.source_provenance
    return can_retain(provider, row.license_id, provenance) and can_analyze(provider, row.license_id, provenance)


async def search_many(
    db: AsyncSession,
    user_id: UUID,
    categories: list[str],
    location_id: str,
    max_results: int,
    *,
    research_service: str | None = None,
    cancelled: Callable[[], Awaitable[bool]] | None = None,
    storage_checker: Callable[[], tuple[bool, str]] | None = None,
    authorization_checker: Callable[[], tuple[bool, str]] = pilot_authorization_status,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Return deterministic, rights-checked, unsuppressed candidates from the active index."""
    try:
        location = get_location(location_id)
    except ValueError as exc:
        raise RegionalIndexError("regional_index_unsupported_location") from exc
    if location_id != PILOT_LOCATION:
        raise RegionalIndexError("regional_index_unsupported_location")
    selected = list(dict.fromkeys(categories))
    if not selected or any(category not in CATEGORY_MAP for category in selected):
        raise RegionalIndexError("provider_unsupported_category")
    if research_service is not None and research_service not in SERVICES:
        raise RegionalIndexError("opportunity_service_unsupported")
    limit = max(1, min(int(max_results), settings.MAX_SCAN_RESULTS))
    status = await regional_index_status(db, location_id, storage_checker=storage_checker,
                                         authorization_checker=authorization_checker)
    if not status["enabled"]:
        raise RegionalIndexError(f"regional_index_{status['status']}", {"status": status["status"]})

    control = await db.get(RegionalIndexControl, location_id)
    revision_id = control.current_revision_id
    active = (await db.execute(select(RegionalIndexRevision).where(
        RegionalIndexRevision.id == revision_id,
        RegionalIndexRevision.status == "active",
    ))).scalar_one_or_none()
    if not active:
        raise RegionalIndexError("regional_index_invalid")

    allowed_terms = sorted({term for category in selected for term in CATEGORY_MAP[category]})
    suppressed_result = await db.execute(select(
        SuppressionEntry.external_provider_id, SuppressionEntry.business_name,
    ).where(
        SuppressionEntry.user_id == user_id,
        (SuppressionEntry.source_provider == "overture_places") | SuppressionEntry.source_provider.is_(None),
    ))
    suppressed_ids: set[str] = set()
    suppressed_names: set[str] = set()
    for external_id, business_name in suppressed_result.all():
        if external_id:
            suppressed_ids.add(external_id)
        if isinstance(business_name, str) and business_name.strip():
            suppressed_names.add(" ".join(business_name.casefold().split()))

    metadata: dict[str, Any] = {
        "discovery_source": "local_regional_index",
        "release": active.source_data_version,
        "schema_version": active.source_schema_version,
        "revision_id": str(active.id),
        "location_id": location_id,
        "requested_results": limit,
        "candidates_examined": 0,
        "source_policy_rejections": 0,
        "duplicate_exclusions": 0,
        "tenant_suppressed_exclusions": 0,
        "eligible_records_returned": 0,
        "genuine_exhaustion": False,
        "processing_failure": None,
    }
    if research_service is not None:
        metadata["research_priority_version"] = RESEARCH_PRIORITY_VERSION
        metadata["ranking_before_result_limit"] = True
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    last_id: str | None = None
    exhausted = False
    query_started = time.perf_counter()
    entry_columns = [column.name for column in RegionalIndexEntry.__table__.columns]
    while research_service is not None or len(rows) < limit:
        if cancelled and await cancelled():
            raise RegionalIndexError("scan_cancelled", metadata)
        authorization_ok, authorization_state = authorization_checker()
        if not authorization_ok:
            raise RegionalIndexError(f"regional_index_{authorization_state}", {"status": authorization_state})
        control = await db.scalar(select(RegionalIndexControl).where(
            RegionalIndexControl.location_id == location_id,
        ).execution_options(populate_existing=True))
        checked_at = datetime.utcnow()
        if (not control or control.status != "active" or not control.pilot_expires_at
                or control.pilot_expires_at <= checked_at):
            raise RegionalIndexError("regional_index_expired", {"status": "expired"})
        query = select(RegionalIndexEntry).where(
            RegionalIndexEntry.revision_id == revision_id,
            RegionalIndexEntry.country == location.country,
            RegionalIndexEntry.city.in_([value.title() for value in location.localities]),
            RegionalIndexEntry.latitude >= location.south,
            RegionalIndexEntry.latitude <= location.north,
            RegionalIndexEntry.longitude >= location.west,
            RegionalIndexEntry.longitude <= location.east,
            RegionalIndexEntry.category_terms.overlap(allowed_terms),
        )
        if last_id is not None:
            query = query.where(RegionalIndexEntry.external_provider_id > last_id)
        result = await db.execute(query.order_by(RegionalIndexEntry.external_provider_id).limit(PAGE_SIZE))
        page = result.scalars().all()
        if not page:
            exhausted = True
            break
        for row in page:
            if row.record_sha256 != entry_sha256(row, entry_columns):
                raise RegionalIndexError("regional_index_invalid", {
                    "status": "entry_checksum_invalid",
                })
            last_id = row.external_provider_id
            metadata["candidates_examined"] += 1
            if metadata["candidates_examined"] > MAX_CANDIDATES_EXAMINED:
                metadata["processing_failure"] = "candidate_scan_limit"
                raise RegionalIndexError("regional_index_processing_failed", metadata)
            if not _within_location(row, location):
                metadata.setdefault("geographic_exclusions", 0)
                metadata["geographic_exclusions"] += 1
                continue
            if not _eligible_row(row):
                metadata["source_policy_rejections"] += 1
                continue
            if row.external_provider_id in seen:
                metadata["duplicate_exclusions"] += 1
                continue
            seen.add(row.external_provider_id)
            normalized_name = " ".join((row.name or "").casefold().split())
            if row.external_provider_id in suppressed_ids or normalized_name in suppressed_names:
                metadata["tenant_suppressed_exclusions"] += 1
                continue
            provenance = dict(row.source_provenance or {})
            provenance["field_provenance"] = {
                "website": row.website_source_provenance or [],
                "phone": row.phone_source_provenance or [],
            }
            provenance["provider_websites"] = row.website_candidates or []
            provenance["provider_phones"] = row.phone_candidates or []
            rows.append({
                "source_provider": "overture_places",
                "external_provider_id": row.external_provider_id,
                "google_place_id": None,
                "name": row.name,
                "formatted_address": row.formatted_address,
                "city": row.city,
                "country": row.country,
                "phone": row.phone,
                "website": row.website,
                "website_status": row.website_status,
                "rating": None,
                "user_ratings_total": None,
                "place_types": row.category_terms,
                "primary_category": row.primary_category,
                "secondary_categories": row.secondary_categories,
                "latitude": row.latitude,
                "longitude": row.longitude,
                "provider_confidence": row.provider_confidence,
                "operating_status": row.operating_status,
                "source_data_version": active.source_data_version,
                "source_provenance": provenance,
                "applicable_licenses": row.applicable_licenses,
                "license_id": row.license_id,
                "attribution": row.attribution,
                "retention_allowed": True,
                "analysis_allowed": True,
                "export_allowed": True,
                "field_states": row.field_states,
            })
            if research_service is None and len(rows) == limit:
                break
        if research_service is None and len(rows) == limit:
            break
        if len(page) < PAGE_SIZE:
            exhausted = True
            break
    authorization_ok, authorization_state = authorization_checker()
    if not authorization_ok:
        raise RegionalIndexError(f"regional_index_{authorization_state}", {"status": authorization_state})
    control = await db.scalar(select(RegionalIndexControl).where(
        RegionalIndexControl.location_id == location_id,
    ).execution_options(populate_existing=True))
    if not control or control.status != "active" or not control.pilot_expires_at or control.pilot_expires_at <= datetime.utcnow():
        raise RegionalIndexError("regional_index_expired", {"status": "expired"})
    eligible_before_limit = len(rows)
    if research_service is not None:
        rows = prioritize_before_limit(rows, research_service, limit)
        metadata["eligible_candidates_ranked"] = eligible_before_limit
        metadata["eligible_candidates_before_limit"] = eligible_before_limit
    metadata["eligible_records_returned"] = len(rows)
    metadata["genuine_exhaustion"] = exhausted and eligible_before_limit < limit
    metadata["query_completed"] = True
    metadata["query_seconds"] = round(time.perf_counter() - query_started, 4)
    metadata["processing_failure"] = None
    return rows, metadata
