"""Fail-closed lifecycle operations for the supervised Lahore index pilot."""

from __future__ import annotations

import asyncio
import hashlib
import json
import math
import os
import shutil
import stat
import sys
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.engine import URL, make_url

from app.core.config import settings
from app.models.all_models import (
    AuditLog,
    ExportJob,
    Place,
    ProjectPlan,
    Proposal,
    ProposalRevision,
    Prospect,
    ProspectActivity,
    QualificationProfile,
    RegionalIndexControl,
    RegionalIndexEntry,
    RegionalIndexRevision,
    SearchSession,
)
from app.services.data_policy import can_analyze, can_retain
from app.services.discovery_locations import get_location
from app.services.regional_discovery import (
    APPROVED_RELEASE_SCHEMAS,
    PILOT_AUTHORIZATION_FILE,
    PILOT_LOCATION,
    PILOT_RETENTION,
    ROLLBACK_RETENTION,
    RegionalIndexError,
    pilot_authorization_status,
)
from app.services.regional_index_integrity import entry_sha256, json_safe, ordered_index_sha256
from app.services.regional_storage import PILOT_PATHS, verify_pilot_storage

CHILD_TIMEOUT_SECONDS = 300
MAX_ROW_BYTES = 262_144
MAX_BATCH_SIZE = 128
PILOT_SETTING = "app.regional_pilot_id"
LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}


def canonical_digest(value: dict[str, Any]) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return hashlib.sha256(raw.encode("utf-8")).hexdigest()


def validate_local_writer_url(raw_url: str | None) -> URL:
    """Return a normalized local-only URL without printing or logging credentials."""
    if not raw_url:
        raise RegionalIndexError("regional_index_writer_not_configured")
    try:
        parsed = make_url(raw_url)
    except Exception as exc:
        raise RegionalIndexError("regional_index_writer_invalid") from exc
    host = parsed.host or ""
    if host.casefold() not in LOCAL_HOSTS or parsed.drivername not in {
        "postgresql", "postgresql+asyncpg"
    }:
        raise RegionalIndexError("regional_index_writer_not_local")
    if parsed.database and any(term in parsed.database.casefold() for term in ("prod", "production", "live")):
        raise RegionalIndexError("regional_index_writer_database_blocked")
    return parsed.set(drivername="postgresql+asyncpg")


async def writer_preflight(engine, *, require_storage: bool = True) -> dict[str, Any]:
    """Confirm isolated DB identity, scoped roles/RLS and a fresh OS attestation."""
    try:
        async with engine.connect() as connection:
            row = (await connection.execute(text("""
                SELECT current_user,
                       current_database(),
                       coalesce(host(inet_server_addr()), 'unix_socket'),
                       coalesce(public.leadmap_regional_storage_verified(), false),
                       coalesce((SELECT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb
                                 AND NOT rolcreaterole AND NOT rolbypassrls
                                 FROM pg_roles WHERE rolname = current_user), false),
                       coalesce(pg_has_role(current_user, 'leadmap_regional_index_ingestor', 'USAGE'), false),
                       coalesce((SELECT NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb
                                 AND NOT rolcreaterole AND NOT rolbypassrls
                                 FROM pg_roles WHERE rolname = 'leadmap_regional_index_ingestor'), false),
                       coalesce((SELECT NOT rolcanlogin AND NOT rolsuper AND NOT rolcreatedb
                                 AND NOT rolcreaterole AND NOT rolbypassrls
                                 FROM pg_roles WHERE rolname = 'leadmap_regional_storage_attestor'), false),
                       coalesce(pg_has_role('leadmap_app', 'leadmap_regional_index_ingestor', 'MEMBER'), true),
                       coalesce((SELECT rolsuper OR rolcreatedb OR rolcreaterole OR rolbypassrls
                                 FROM pg_roles WHERE rolname = 'leadmap_app'), true)
            """))).one()
            policies = (await connection.execute(text("""
                SELECT count(*)
                FROM pg_policies
                WHERE schemaname = current_schema()
                  AND ((tablename IN ('regional_index_revisions','regional_index_controls','regional_index_entries')
                        AND policyname = 'regional_index_ingestor_write')
                    OR (tablename IN ('search_sessions','places','export_jobs','audit_logs','qualification_profiles',
                                     'prospects','prospect_activity','project_plans','proposals','proposal_revisions')
                        AND policyname IN ('regional_pilot_cleanup_read','regional_pilot_cleanup_delete')))
            """))).scalar_one()
            forced_rls_tables = (await connection.execute(text("""
                SELECT count(*)
                FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace
                WHERE n.nspname = current_schema()
                  AND c.relname IN ('regional_index_revisions','regional_index_controls','regional_index_entries',
                                    'search_sessions','places','export_jobs','audit_logs','qualification_profiles',
                                    'prospects','prospect_activity','project_plans','proposals','proposal_revisions')
                  AND c.relrowsecurity AND c.relforcerowsecurity
            """))).scalar_one()
            prospect_rls_tables = (await connection.execute(text("""
                SELECT count(*)
                FROM information_schema.tables
                WHERE table_schema = current_schema()
                  AND table_name IN ('prospects','prospect_activity')
            """))).scalar_one()
            commercial_rls_tables = (await connection.execute(text("""
                SELECT count(*)
                FROM information_schema.tables
                WHERE table_schema = current_schema()
                  AND table_name IN ('project_plans','proposals','proposal_revisions')
            """))).scalar_one()
            commercial_owner_policies = (await connection.execute(text("""
                SELECT count(*)
                FROM pg_policies
                WHERE schemaname = current_schema()
                  AND ((tablename IN ('project_plans','proposals') AND policyname = 'tenant_isolation')
                    OR (tablename = 'proposal_revisions' AND policyname IN ('tenant_read','tenant_append')))
            """))).scalar_one()
    except Exception as exc:
        raise RegionalIndexError("regional_index_writer_preflight_failed", {
            "failure_kind": type(exc).__name__,
        }) from exc
    (current_user, database, server_address, storage_verified, operator_restricted,
     is_member, ingestor_restricted, attestor_restricted, app_member, app_elevated) = row
    if server_address not in LOCAL_HOSTS and server_address != "unix_socket":
        raise RegionalIndexError("regional_index_writer_not_local")
    if current_user != "leadmap_regional_operator" or database != "leadmap_phase3g_pilot":
        raise RegionalIndexError("regional_index_writer_identity_unverified")
    if (not operator_restricted or not is_member or not ingestor_restricted
            or not attestor_restricted or app_member or app_elevated):
        raise RegionalIndexError("regional_index_writer_role_unscoped")
    if require_storage and not storage_verified:
        raise RegionalIndexError("regional_index_writer_storage_unverified")
    # The pre-migration schema remains a valid pilot baseline. Once either
    # prospect table exists, both tables and all four retention policies must
    # be present; partial migration states always fail closed.
    if prospect_rls_tables not in {0, 2} or commercial_rls_tables not in {0, 3}:
        raise RegionalIndexError("regional_index_writer_rls_unverified")
    if commercial_rls_tables and prospect_rls_tables != 2:
        raise RegionalIndexError("regional_index_writer_rls_unverified")
    expected_policies = (23 if commercial_rls_tables else 17) if prospect_rls_tables == 2 else 13
    expected_rls_tables = 13 if commercial_rls_tables else 10 if prospect_rls_tables == 2 else 8
    expected_commercial_owner_policies = 4 if commercial_rls_tables else 0
    if (policies != expected_policies or forced_rls_tables != expected_rls_tables
            or commercial_owner_policies != expected_commercial_owner_policies):
        raise RegionalIndexError("regional_index_writer_rls_unverified")
    return {
        "database_connectivity": "verified",
        "database_identity": "verified_isolated_pilot",
        "role_status": "scoped_operator_and_ingestor_verified",
        "rls_status": "verified",
        "database_storage_attestation": "verified" if storage_verified else "not_required",
    }


def _source_policy_status(release: str) -> tuple[bool, str]:
    """Verify the pinned schema and fail-closed known-source policy wiring."""
    from app.services.data_policy import OVERTURE_SOURCE_LICENSES, evaluate_overture_sources

    if release not in APPROVED_RELEASE_SCHEMAS:
        return False, "release_unapproved"
    if not OVERTURE_SOURCE_LICENSES:
        return False, "source_policy_unconfigured"
    for dataset, rule in OVERTURE_SOURCE_LICENSES.items():
        try:
            allowed = evaluate_overture_sources([{"dataset": dataset, "license": rule.license_id}])
        except ValueError:
            if rule.retention_allowed or rule.analysis_allowed or rule.export_allowed:
                return False, "source_policy_inconsistent"
            continue
        if not (rule.retention_allowed and rule.analysis_allowed and rule.export_allowed
                and allowed["retention_allowed"] and allowed["analysis_allowed"]):
            return False, "source_policy_inconsistent"
    try:
        evaluate_overture_sources([{"dataset": "foursquare", "license": "Apache-2.0"}])
    except ValueError:
        pass
    else:
        return False, "restricted_source_policy_inconsistent"
    return True, "verified_known_sources_unknown_denied"


def _require_real_pilot_preflight(release: str) -> dict[str, str]:
    if not settings.REGIONAL_INDEX_ENABLED or not settings.OVERTURE_ENABLED:
        raise RegionalIndexError("regional_index_disabled")
    auth_ok, auth_code = pilot_authorization_status(PILOT_AUTHORIZATION_FILE)
    if not auth_ok:
        raise RegionalIndexError(auth_code)
    policy_ok, policy_code = _source_policy_status(release)
    if not policy_ok:
        raise RegionalIndexError(f"regional_index_{policy_code}")
    return {
        "authorization_status": "authorized",
        "source_policy_status": policy_code,
        "feature_configuration": "enabled",
    }


def _safe_workspace(path: Path) -> Path:
    if path.is_symlink():
        raise RegionalIndexError("regional_index_working_directory_invalid")
    resolved = path.resolve()
    expected = PILOT_PATHS["stage"].resolve()
    if resolved != expected:
        raise RegionalIndexError("regional_index_working_directory_unverified")
    resolved.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(resolved, 0o700)
    if stat.S_IMODE(resolved.stat().st_mode) != 0o700:
        raise RegionalIndexError("regional_index_working_directory_permissions_invalid")
    return resolved


def _private_stage(base: Path) -> Path:
    stage = Path(tempfile.mkdtemp(prefix="leadmap-phase3g-", dir=str(base)))
    os.chmod(stage, 0o700)
    return stage


def _validate_record(record: dict[str, Any], release: str) -> dict[str, Any]:
    location = get_location(PILOT_LOCATION)
    if not isinstance(record, dict) or record.get("source_provider") != "overture_places":
        raise RegionalIndexError("regional_index_record_invalid")
    if record.get("source_data_version") != release:
        raise RegionalIndexError("regional_index_release_mismatch")
    if not can_retain("overture_places", record.get("license_id"), record.get("source_provenance")):
        raise RegionalIndexError("regional_index_retention_not_permitted")
    if not can_analyze("overture_places", record.get("license_id"), record.get("source_provenance")):
        raise RegionalIndexError("regional_index_analysis_not_permitted")
    if (not isinstance(record.get("external_provider_id"), str)
            or not record["external_provider_id"]
            or not isinstance(record.get("name"), str) or not record["name"].strip()):
        raise RegionalIndexError("regional_index_record_invalid")
    if record.get("country") != location.country:
        raise RegionalIndexError("regional_index_location_mismatch")
    city = record.get("city")
    if not isinstance(city, str) or city.casefold() not in location.localities:
        raise RegionalIndexError("regional_index_location_mismatch")
    latitude, longitude = record.get("latitude"), record.get("longitude")
    if (not isinstance(latitude, (int, float)) or not isinstance(longitude, (int, float))
            or not math.isfinite(float(latitude))
            or not math.isfinite(float(longitude))
            or not location.south <= float(latitude) <= location.north
            or not location.west <= float(longitude) <= location.east):
        raise RegionalIndexError("regional_index_location_mismatch")
    terms = record.get("place_types")
    if not isinstance(terms, list) or not terms or any(not isinstance(term, str) for term in terms):
        raise RegionalIndexError("regional_index_category_invalid")
    if not isinstance(record.get("primary_category"), str) or not record["primary_category"]:
        raise RegionalIndexError("regional_index_category_invalid")
    from app.services.overture_places import CATEGORY_MAP
    allowed_terms = {term for values in CATEGORY_MAP.values() for term in values}
    if not allowed_terms.intersection(terms):
        raise RegionalIndexError("regional_index_category_invalid")
    if (not isinstance(record.get("applicable_licenses"), list) or not record["applicable_licenses"]
            or not isinstance(record.get("license_id"), str) or not record["license_id"]
            or not isinstance(record.get("attribution"), str) or not record["attribution"]):
        raise RegionalIndexError("regional_index_provenance_invalid")
    provenance = record.get("source_provenance")
    field_provenance = provenance.get("field_provenance", {}) if isinstance(provenance, dict) else {}
    website_candidates = provenance.get("provider_websites", []) if isinstance(provenance, dict) else []
    phone_candidates = provenance.get("provider_phones", []) if isinstance(provenance, dict) else []
    if record.get("website") and not field_provenance.get("website"):
        raise RegionalIndexError("regional_index_field_provenance_missing")
    if record.get("phone") and not field_provenance.get("phone"):
        raise RegionalIndexError("regional_index_field_provenance_missing")
    return {
        "revision_id": None,
        "external_provider_id": record["external_provider_id"],
        "name": record["name"].strip(),
        "formatted_address": record.get("formatted_address"),
        "city": city.title(),
        "country": location.country,
        "phone": record.get("phone"),
        "phone_candidates": phone_candidates,
        "phone_source_provenance": json_safe(field_provenance.get("phone", [])),
        "website": record.get("website"),
        "website_candidates": website_candidates,
        "website_source_provenance": json_safe(field_provenance.get("website", [])),
        "website_status": record.get("website_status") or "unknown",
        "primary_category": record.get("primary_category"),
        "secondary_categories": record.get("secondary_categories") or [],
        "category_terms": list(dict.fromkeys(terms)),
        "latitude": float(latitude),
        "longitude": float(longitude),
        "provider_confidence": record.get("provider_confidence"),
        "operating_status": record.get("operating_status") or "unknown",
        "source_provenance": json_safe(provenance),
        "applicable_licenses": json_safe(record.get("applicable_licenses")),
        "license_id": record.get("license_id"),
        "attribution": record.get("attribution"),
        "field_states": json_safe(record.get("field_states") or {}),
        "collected_at": datetime.utcnow(),
    }


async def _run_worker(release: str, working_directory: Path, consume_batch) -> dict[str, Any]:
    backend_dir = Path(__file__).resolve().parents[2]
    module = "app.services.regional_extract_worker"
    extension_directory = os.environ.get("LEADMAP_DUCKDB_EXTENSIONS")
    if not extension_directory:
        raise RegionalIndexError("regional_index_extension_directory_unconfigured")
    extension_path = Path(extension_directory)
    if extension_path.is_symlink() or not extension_path.is_dir():
        raise RegionalIndexError("regional_index_extension_directory_invalid")
    env = {
        "PATH": "/usr/bin:/bin:/usr/sbin:/sbin",
        # The worker never opens a database connection, but Pydantic settings
        # requires DATABASE_URL while importing shared service configuration.
        "DATABASE_URL": "postgresql+asyncpg://127.0.0.1/leadmap_source_check",
        "HOME": str(working_directory),
        "TMPDIR": str(working_directory),
        "PYTHONPATH": str(backend_dir),
        "PYTHONDONTWRITEBYTECODE": "1",
        "LEADMAP_DUCKDB_EXTENSIONS": str(extension_path.resolve()),
    }
    process = await asyncio.create_subprocess_exec(
        sys.executable, "-m", module, release,
        cwd=working_directory,
        env=env,
        stdin=asyncio.subprocess.DEVNULL,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.DEVNULL,
        limit=MAX_ROW_BYTES,
    )
    rows: list[dict[str, Any]] = []
    metrics: dict[str, Any] | None = None
    record_count = 0
    deadline = asyncio.get_running_loop().time() + CHILD_TIMEOUT_SECONDS
    try:
        assert process.stdout is not None
        while True:
            remaining = deadline - asyncio.get_running_loop().time()
            if remaining <= 0:
                raise RegionalIndexError("regional_index_refresh_timeout")
            try:
                line = await asyncio.wait_for(process.stdout.readline(), timeout=remaining)
            except (asyncio.TimeoutError, ValueError) as exc:
                raise RegionalIndexError("regional_index_refresh_timeout") from exc
            if not line:
                break
            if len(line) > MAX_ROW_BYTES:
                raise RegionalIndexError("regional_index_record_too_large")
            try:
                message = json.loads(line)
            except (ValueError, UnicodeError) as exc:
                raise RegionalIndexError("regional_index_worker_response_invalid") from exc
            if not isinstance(message, dict):
                raise RegionalIndexError("regional_index_worker_response_invalid")
            if message.get("kind") == "record":
                record = message.get("record")
                if not isinstance(record, dict):
                    raise RegionalIndexError("regional_index_record_invalid")
                rows.append(record)
                if len(rows) > MAX_BATCH_SIZE:
                    raise RegionalIndexError("regional_index_worker_batch_invalid")
            elif message.get("kind") == "batch_end":
                if rows:
                    await consume_batch(rows)
                    record_count += len(rows)
                    rows = []
            elif message.get("kind") == "metrics" and isinstance(message.get("metrics"), dict):
                metrics = message["metrics"]
            elif message.get("kind") == "error" and isinstance(message.get("code"), str):
                raise RegionalIndexError(message["code"], message.get("metadata") or {})
            else:
                raise RegionalIndexError("regional_index_worker_response_invalid")
        await asyncio.wait_for(process.wait(), timeout=max(0.1, deadline - asyncio.get_running_loop().time()))
        if process.returncode != 0 or metrics is None:
            raise RegionalIndexError("regional_index_worker_failed", {"exit_code": process.returncode})
        if rows:
            raise RegionalIndexError("regional_index_worker_batch_unterminated")
        if metrics.get("query_completed") is not True or metrics.get("temporary_bytes_at_query_end") != 0:
            raise RegionalIndexError("regional_index_query_incomplete")
        if metrics.get("eligible_records") != record_count:
            raise RegionalIndexError("regional_index_worker_count_mismatch")
        return {**metrics, "persisted_record_count": record_count}
    except BaseException:
        if process.returncode is None:
            process.terminate()
            try:
                await asyncio.wait_for(process.wait(), timeout=2)
            except asyncio.TimeoutError:
                process.kill()
                await process.wait()
        raise
    finally:
        if process.returncode is None:
            process.kill()
            await process.wait()


async def check_source_eligibility(
    release: str,
    *,
    authorization_path: Path = PILOT_AUTHORIZATION_FILE,
) -> dict[str, Any]:
    """Check the one pending source-rights condition without storing provider rows."""
    authorized, authorization_code = pilot_authorization_status(
        authorization_path, allow_source_check_only=True,
    )
    if not authorized:
        raise RegionalIndexError(authorization_code)
    if authorization_code != "source_check_only":
        raise RegionalIndexError("regional_index_source_check_not_pending")
    if not settings.REGIONAL_INDEX_ENABLED or not settings.OVERTURE_ENABLED:
        raise RegionalIndexError("regional_index_disabled")
    schema = APPROVED_RELEASE_SCHEMAS.get(release)
    if not schema:
        raise RegionalIndexError("regional_index_release_unapproved")
    policy_ok, policy_code = _source_policy_status(release)
    if not policy_ok:
        raise RegionalIndexError(f"regional_index_{policy_code}")
    storage = verify_pilot_storage()
    if (storage["storage_status"] != "verified"
            or storage["retention_copy_status"] != "verified"):
        raise RegionalIndexError("regional_index_storage_unverified")

    base = _safe_workspace(PILOT_PATHS["stage"])
    stage = _private_stage(base)
    dataset_counts: dict[str, int] = {}
    license_counts: dict[str, int] = {}

    async def observe_batch(records: list[dict[str, Any]]) -> None:
        for record in records:
            provenance = record.get("source_provenance")
            datasets = provenance.get("source_datasets", []) if isinstance(provenance, dict) else []
            for dataset in (datasets if isinstance(datasets, list) else []):
                if isinstance(dataset, str) and dataset:
                    dataset_counts[dataset] = dataset_counts.get(dataset, 0) + 1
            licenses = record.get("applicable_licenses", [])
            for license_id in (licenses if isinstance(licenses, list) else []):
                if isinstance(license_id, str) and license_id:
                    license_counts[license_id] = license_counts.get(license_id, 0) + 1

    try:
        metrics = await _run_worker(release, stage, observe_batch)
    finally:
        shutil.rmtree(stage, ignore_errors=True)

    metrics.pop("persisted_record_count", None)
    candidate_count = int(metrics.get("candidate_count", 0))
    invalid_records = int(metrics.get("invalid_records", 0))
    query_completed = metrics.get("query_completed") is True
    schema_validated = metrics.get("schema_version") == schema
    spill_free = metrics.get("temporary_bytes_at_query_end") == 0
    source_eligibility_resolved = bool(
        candidate_count > 0 and invalid_records == 0 and query_completed
        and schema_validated and spill_free
    )
    safe_metric_keys = {
        "candidate_count", "policy_rejected", "invalid_records", "geographic_exclusions",
        "duplicates_removed", "eligible_records", "websites_available", "phones_available",
        "selected_file_count", "selected_declared_bytes", "network_get_count", "network_bytes",
        "network_server_errors", "duration_seconds", "peak_process_rss_kib",
        "temporary_bytes_at_query_end",
    }
    safe_metrics = {key: metrics.get(key) for key in sorted(safe_metric_keys) if key in metrics}
    return {
        "status": "source_check_completed" if query_completed else "source_check_incomplete",
        "release": release,
        "schema_version": schema,
        "schema_validated": schema_validated,
        "authorization_status": "source_check_only",
        "source_policy_status": policy_code,
        "query_completed": query_completed,
        "source_eligibility_resolved": source_eligibility_resolved,
        "candidate_source_status": (
            "evaluated" if source_eligibility_resolved else "incomplete_or_no_candidates"
        ),
        "dataset_record_counts": dict(sorted(dataset_counts.items())),
        "license_record_counts": dict(sorted(license_counts.items())),
        "metrics": safe_metrics,
        "records_persisted": 0,
        "provider_row_values_retained": False,
        "raw_parquet_retained": False,
        "temporary_bytes_at_query_end": metrics.get("temporary_bytes_at_query_end"),
    }


def _manifest_from(metrics: dict[str, Any], aggregates: dict[str, Any], record_count: int,
                   entries_sha256: str) -> dict[str, Any]:
    return {
        "location_id": PILOT_LOCATION,
        "release": metrics["release"],
        "schema_version": metrics["schema_version"],
        "query_completed": True,
        "candidate_count": int(metrics["candidate_count"]),
        "record_count": record_count,
        "entries_sha256": entries_sha256,
        "policy_rejected": int(metrics["policy_rejected"]),
        "duplicates_removed": int(metrics["duplicates_removed"]),
        "geographic_exclusions": int(metrics["geographic_exclusions"]),
        "selected_file_count": int(metrics["selected_file_count"]),
        "selected_declared_bytes": int(metrics["selected_declared_bytes"]),
        "temporary_bytes_at_query_end": int(metrics["temporary_bytes_at_query_end"]),
        "website_records": aggregates["website_records"],
        "phone_records": aggregates["phone_records"],
        "category_counts": dict(sorted(aggregates["category_counts"].items())),
        "license_counts": dict(sorted(aggregates["license_counts"].items())),
        "manual_refresh": True,
    }


async def _verify_revision(db: AsyncSession, revision: RegionalIndexRevision) -> bool:
    expected_schema = APPROVED_RELEASE_SCHEMAS.get(revision.source_data_version)
    if (revision.status not in {"active", "rollback"} or not expected_schema
            or revision.location_id != PILOT_LOCATION or revision.source_provider != "overture_places"
            or revision.source_schema_version != expected_schema
            or not revision.manifest_sha256 or not isinstance(revision.manifest, dict)
            or canonical_digest(revision.manifest) != revision.manifest_sha256):
        return False
    rows_digest: list[tuple[str, str]] = []
    last_id = None
    columns = [column.name for column in RegionalIndexEntry.__table__.columns]
    while True:
        query = select(RegionalIndexEntry).where(RegionalIndexEntry.revision_id == revision.id)
        if last_id is not None:
            query = query.where(RegionalIndexEntry.external_provider_id > last_id)
        rows = (await db.execute(query.order_by(RegionalIndexEntry.external_provider_id)
                                 .limit(MAX_BATCH_SIZE))).scalars().all()
        if not rows:
            break
        for row in rows:
            if row.record_sha256 != entry_sha256(row, columns):
                return False
            rows_digest.append((row.external_provider_id, row.record_sha256))
            last_id = row.external_provider_id
    return (
        len(rows_digest) == revision.record_count
        and revision.manifest.get("record_count") == revision.record_count
        and revision.manifest.get("entries_sha256") == ordered_index_sha256(rows_digest)
    )


async def refresh_index(release: str, working_directory: Path) -> dict[str, Any]:
    """Stage a source-filtered release and atomically switch the active pointer."""
    preflight = _require_real_pilot_preflight(release)
    schema = APPROVED_RELEASE_SCHEMAS.get(release)
    if not schema:
        raise RegionalIndexError("regional_index_release_unapproved")
    writer_url = validate_local_writer_url(os.environ.get("LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL"))
    engine = create_async_engine(writer_url, pool_pre_ping=True,
                                 connect_args={"timeout": 5, "command_timeout": 15})
    stage: Path | None = None
    revision_id: UUID | None = None
    session_factory = async_sessionmaker(engine, expire_on_commit=False)
    try:
        preflight_db = await writer_preflight(engine)
        base = _safe_workspace(working_directory)
        stage = _private_stage(base)
        now = datetime.utcnow()
        async with session_factory() as db:
            control = await db.scalar(select(RegionalIndexControl).where(
                RegionalIndexControl.location_id == PILOT_LOCATION,
            ).with_for_update())
            if control and control.status != "active":
                raise RegionalIndexError("regional_index_pilot_closed")
            if control and control.pilot_expires_at and control.pilot_expires_at <= now:
                raise RegionalIndexError("regional_index_pilot_expired")
            if not control:
                control = RegionalIndexControl(location_id=PILOT_LOCATION)
                db.add(control)
                await db.flush()
            if control.pilot_started_at is None:
                control.pilot_started_at = now
                control.pilot_expires_at = now + PILOT_RETENTION
            elif not control.pilot_expires_at:
                raise RegionalIndexError("regional_index_pilot_clock_invalid")
            revision = RegionalIndexRevision(
                location_id=PILOT_LOCATION,
                source_provider="overture_places",
                source_data_version=release,
                source_schema_version=schema,
                status="building",
                manifest={},
            )
            db.add(revision)
            await db.flush()
            revision_id = revision.id
            await db.commit()

        aggregates: dict[str, Any] = {
            "record_count": 0,
            "website_records": 0,
            "phone_records": 0,
            "category_counts": {},
            "license_counts": {},
        }

        async def persist_batch(records: list[dict[str, Any]]) -> None:
            if not settings.REGIONAL_INDEX_ENABLED or not settings.OVERTURE_ENABLED:
                raise RegionalIndexError("regional_index_disabled")
            auth_ok, auth_code = pilot_authorization_status(PILOT_AUTHORIZATION_FILE)
            if not auth_ok:
                raise RegionalIndexError(auth_code)
            await writer_preflight(engine)
            normalized = []
            for raw in records:
                row = _validate_record(raw, release)
                row["revision_id"] = revision_id
                row["record_sha256"] = entry_sha256(row)
                normalized.append(row)
                category = str(row.get("primary_category") or "unknown")
                license_id = str(row.get("license_id") or "unknown")
                aggregates["category_counts"][category] = aggregates["category_counts"].get(category, 0) + 1
                aggregates["license_counts"][license_id] = aggregates["license_counts"].get(license_id, 0) + 1
                aggregates["website_records"] += bool(row.get("website"))
                aggregates["phone_records"] += bool(row.get("phone"))
            async with session_factory() as db:
                control = await db.scalar(select(RegionalIndexControl).where(
                    RegionalIndexControl.location_id == PILOT_LOCATION,
                ).with_for_update())
                revision = await db.get(RegionalIndexRevision, revision_id, with_for_update=True)
                checked = datetime.utcnow()
                if (not control or control.status != "active" or not revision
                        or revision.status != "building"):
                    raise RegionalIndexError("regional_index_stage_lost")
                if (not control.pilot_started_at or not control.pilot_expires_at
                        or control.pilot_expires_at <= checked):
                    raise RegionalIndexError("regional_index_pilot_expired")
                await db.execute(RegionalIndexEntry.__table__.insert(), normalized)
                aggregates["record_count"] += len(normalized)
                await db.commit()

        metrics = await _run_worker(release, stage, persist_batch)
        if aggregates["record_count"] == 0:
            raise RegionalIndexError("regional_index_empty_result", metrics)

        # Re-read every stored row in primary-key order and compare its saved
        # row checksum before any revision becomes visible.
        hashes: list[tuple[str, str]] = []
        last_provider_id: str | None = None
        columns = [column.name for column in RegionalIndexEntry.__table__.columns]
        async with session_factory() as db:
            while True:
                query = select(RegionalIndexEntry).where(
                    RegionalIndexEntry.revision_id == revision_id,
                )
                if last_provider_id is not None:
                    query = query.where(RegionalIndexEntry.external_provider_id > last_provider_id)
                page = (await db.execute(query.order_by(RegionalIndexEntry.external_provider_id)
                                         .limit(MAX_BATCH_SIZE))).scalars().all()
                if not page:
                    break
                for row in page:
                    if row.record_sha256 != entry_sha256(row, columns):
                        raise RegionalIndexError("regional_index_entry_checksum_invalid")
                    hashes.append((row.external_provider_id, row.record_sha256))
                    last_provider_id = row.external_provider_id
            if len(hashes) != aggregates["record_count"]:
                raise RegionalIndexError("regional_index_stage_count_mismatch")

        manifest = _manifest_from(metrics, aggregates, aggregates["record_count"],
                                  ordered_index_sha256(hashes))
        checksum = canonical_digest(manifest)
        preflight = _require_real_pilot_preflight(release)
        preflight_db = await writer_preflight(engine)
        async with session_factory() as db:
            control = await db.scalar(select(RegionalIndexControl).where(
                RegionalIndexControl.location_id == PILOT_LOCATION,
            ).with_for_update())
            revision = await db.get(RegionalIndexRevision, revision_id, with_for_update=True)
            checked = datetime.utcnow()
            if (not control or control.status != "active" or not revision
                    or revision.status != "building"):
                raise RegionalIndexError("regional_index_stage_lost")
            if not control.pilot_expires_at or control.pilot_expires_at <= checked:
                raise RegionalIndexError("regional_index_pilot_expired")
            count = await db.scalar(select(func.count()).select_from(RegionalIndexEntry).where(
                RegionalIndexEntry.revision_id == revision_id,
            )) or 0
            if count != aggregates["record_count"]:
                raise RegionalIndexError("regional_index_stage_count_mismatch")
            old_previous = control.previous_revision_id
            old_current = control.current_revision_id
            if old_previous:
                await db.execute(delete(RegionalIndexRevision).where(
                    RegionalIndexRevision.id == old_previous,
                ))
            if old_current:
                current_revision = await db.get(RegionalIndexRevision, old_current, with_for_update=True)
                if current_revision:
                    current_revision.status = "rollback"
                    current_revision.rollback_expires_at = min(
                        (current_revision.activated_at or checked) + ROLLBACK_RETENTION,
                        control.pilot_expires_at,
                    )
            revision.status = "active"
            revision.record_count = count
            revision.candidate_count = int(metrics["candidate_count"])
            revision.policy_rejected = int(metrics["policy_rejected"])
            revision.duplicates_removed = int(metrics["duplicates_removed"])
            revision.manifest = manifest
            revision.manifest_sha256 = checksum
            revision.activated_at = checked
            revision.rollback_expires_at = None
            control.current_revision_id = revision_id
            control.previous_revision_id = old_current
            control.status = "active"
            control.updated_at = checked
            pilot_started_at = control.pilot_started_at
            pilot_expires_at = control.pilot_expires_at
            await db.commit()
        return {
            **preflight,
            **preflight_db,
            "status": "activated",
            "release": release,
            "schema_version": schema,
            "record_count": count,
            "manifest_sha256": checksum,
            "pilot_started_at": pilot_started_at.isoformat() if pilot_started_at else None,
            "pilot_expires_at": pilot_expires_at.isoformat() if pilot_expires_at else None,
            "metrics": metrics,
        }
    except BaseException:
        if revision_id:
            try:
                async with session_factory() as db:
                    await db.execute(delete(RegionalIndexRevision).where(
                        RegionalIndexRevision.id == revision_id,
                        RegionalIndexRevision.status == "building",
                    ))
                    await db.commit()
            except Exception:
                pass
        raise
    finally:
        if stage:
            shutil.rmtree(stage, ignore_errors=True)
        await engine.dispose()


async def rollback_index(sessions: async_sessionmaker[AsyncSession], now: datetime | None = None) -> dict[str, Any]:
    checked_at = now or datetime.utcnow()
    async with sessions() as db:
        control = await db.scalar(select(RegionalIndexControl).where(
            RegionalIndexControl.location_id == PILOT_LOCATION,
        ).with_for_update())
        if not control or control.status != "active" or not control.previous_revision_id:
            raise RegionalIndexError("regional_index_rollback_unavailable")
        if not control.pilot_expires_at or control.pilot_expires_at <= checked_at:
            raise RegionalIndexError("regional_index_pilot_expired")
        previous = await db.get(RegionalIndexRevision, control.previous_revision_id, with_for_update=True)
        current = await db.get(RegionalIndexRevision, control.current_revision_id, with_for_update=True)
        if (not previous or previous.status != "rollback" or not previous.rollback_expires_at
                or previous.rollback_expires_at <= checked_at or not current):
            raise RegionalIndexError("regional_index_rollback_expired")
        if not await _verify_revision(db, previous):
            raise RegionalIndexError("regional_index_rollback_invalid")
        previous.status = "active"
        previous.rollback_expires_at = None
        current.status = "rollback"
        current.rollback_expires_at = min(
            (current.activated_at or checked_at) + ROLLBACK_RETENTION,
            control.pilot_expires_at,
        )
        control.current_revision_id, control.previous_revision_id = previous.id, current.id
        control.updated_at = checked_at
        await db.commit()
        return {"status": "rolled_back", "release": previous.source_data_version,
                "record_count": previous.record_count}


async def shutdown_pilot(sessions: async_sessionmaker[AsyncSession], now: datetime | None = None) -> dict[str, Any]:
    """Delete only pilot-tagged tenant copies and shared index rows; keep suppressions."""
    checked_at = now or datetime.utcnow()
    async with sessions() as db:
        control = await db.scalar(select(RegionalIndexControl).where(
            RegionalIndexControl.location_id == PILOT_LOCATION,
        ).with_for_update())
        if not control:
            return {"status": "already_empty", "deleted": {}}
        pilot_id = control.pilot_id
        await db.execute(text("SELECT set_config(:setting, :pilot_id, true)"), {
            "setting": PILOT_SETTING, "pilot_id": str(pilot_id),
        })
        deleted: dict[str, int] = {}
        # Search sessions must go before their restricted qualification profile FK.
        for model, table in (
            (SearchSession, "search_sessions"),
            (ExportJob, "export_jobs"),
            (AuditLog, "audit_logs"),
            (QualificationProfile, "qualification_profiles"),
            (ProposalRevision, "proposal_revisions"),
            (Proposal, "proposals"),
            (ProjectPlan, "project_plans"),
            (ProspectActivity, "prospect_activity"),
            (Prospect, "prospects"),
            (Place, "places"),
        ):
            if not await db.scalar(text("SELECT to_regclass(:table_name) IS NOT NULL"),
                                   {"table_name": f"public.{table}"}):
                deleted[table] = 0
                continue
            result = await db.execute(delete(model).where(model.regional_pilot_id == pilot_id))
            deleted[table] = int(result.rowcount or 0)
        control.current_revision_id = None
        control.previous_revision_id = None
        control.status = "shutdown"
        control.updated_at = checked_at
        await db.flush()
        result = await db.execute(delete(RegionalIndexRevision).where(
            RegionalIndexRevision.location_id == PILOT_LOCATION,
        ))
        deleted["regional_index_revisions"] = int(result.rowcount or 0)
        remaining: dict[str, int] = {}
        for model, table in (
            (SearchSession, "search_sessions"), (ExportJob, "export_jobs"),
            (AuditLog, "audit_logs"), (QualificationProfile, "qualification_profiles"),
            (ProposalRevision, "proposal_revisions"), (Proposal, "proposals"),
            (ProjectPlan, "project_plans"),
            (ProspectActivity, "prospect_activity"), (Prospect, "prospects"),
            (Place, "places"),
        ):
            if not await db.scalar(text("SELECT to_regclass(:table_name) IS NOT NULL"),
                                   {"table_name": f"public.{table}"}):
                remaining[table] = 0
                continue
            remaining[table] = int(await db.scalar(select(func.count()).select_from(model).where(
                model.regional_pilot_id == pilot_id,
            )) or 0)
        remaining_index = int(await db.scalar(select(func.count()).select_from(RegionalIndexEntry)) or 0)
        deleted["remaining_index_entries_for_pilot"] = remaining_index
        await db.commit()
        return {"status": "shutdown", "deleted": deleted, "remaining_pilot_copies": remaining,
                "deletion_verified": not any(remaining.values()) and remaining_index == 0,
                "suppression_entries_preserved": True}


async def prune_expired(sessions: async_sessionmaker[AsyncSession], now: datetime | None = None) -> dict[str, Any]:
    checked_at = now or datetime.utcnow()
    async with sessions() as db:
        control = await db.scalar(select(RegionalIndexControl).where(
            RegionalIndexControl.location_id == PILOT_LOCATION,
        ).with_for_update())
        if not control:
            return {"status": "empty", "expired": False}
        if control.pilot_expires_at and control.pilot_expires_at <= checked_at:
            await db.commit()
            result = await shutdown_pilot(sessions, checked_at)
            return {**result, "expired": True}
        expired = await db.scalars(select(RegionalIndexRevision.id).where(
            RegionalIndexRevision.status == "rollback",
            RegionalIndexRevision.rollback_expires_at <= checked_at,
        ))
        expired_ids = list(expired.all())
        if expired_ids:
            await db.execute(delete(RegionalIndexRevision).where(RegionalIndexRevision.id.in_(expired_ids)))
        stale = await db.scalars(select(RegionalIndexRevision.id).where(
            RegionalIndexRevision.status == "building",
            RegionalIndexRevision.created_at < checked_at - timedelta(hours=2),
        ))
        stale_ids = list(stale.all())
        if stale_ids:
            await db.execute(delete(RegionalIndexRevision).where(RegionalIndexRevision.id.in_(stale_ids)))
        if control.previous_revision_id in set(expired_ids + stale_ids):
            control.previous_revision_id = None
        await db.commit()
        return {"status": "pruned", "expired": False,
                "rollback_revisions_deleted": len(expired_ids), "stale_stages_deleted": len(stale_ids)}
