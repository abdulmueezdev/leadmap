#!/usr/bin/env python3
"""Select and freeze Phase 3I cohorts from the existing local Lahore index.

The command is read-only with respect to the application database. It performs
no Overture fetch and runs no qualification model. Raw identifiers and website
candidates are written only to an owner-only, Time Machine-excluded pilot path.
"""

from __future__ import annotations

import argparse
import asyncio
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import os
from pathlib import Path
import secrets
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/leadmap_dry_run")

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models.all_models import RegionalIndexControl, RegionalIndexEntry, RegionalIndexRevision
from app.services.data_policy import can_analyze, can_retain, evaluate_overture_sources
from app.services.discovery_locations import get_location
from app.services.overture_places import CATEGORY_MAP
from app.services.regional_discovery import (
    APPROVED_RELEASE_SCHEMAS, PILOT_LOCATION, pilot_authorization_status, regional_index_status,
)
from app.services.regional_index_integrity import entry_sha256
from app.services.regional_index_manager import _source_policy_status, validate_local_writer_url, writer_preflight
from app.services.regional_storage import PILOT_ROOT, _time_machine_facts, verify_pilot_storage
from scripts.phase3i_enrollment import (
    CATEGORY, CHALLENGE_DIMENSIONS, CHALLENGE_SIZE, LOCATION, PROVIDER, RELEASE,
    SERVICE, confidence_band, load_immutable_enrollment, pseudonym, random_seed_hex,
    select_cohorts, utc_now, write_immutable_enrollment, write_private_json,
)


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _safe_path(path: Path, *, output_root: Path) -> Path:
    absolute = Path(path).absolute()
    root = Path(output_root).absolute()
    if root.is_symlink() or absolute.is_symlink() or root not in absolute.parents:
        raise ValueError("private_output_path_invalid")
    if "private_review" not in absolute.parts:
        raise ValueError("private_output_path_missing_private_review")
    current = root
    if current.is_symlink():
        raise ValueError("private_output_path_invalid")
    for component in absolute.relative_to(root).parts:
        current = current / component
        if current.is_symlink():
            raise ValueError("private_output_path_invalid")
    return absolute


def _field_sources_allowed(value: object) -> bool:
    if not isinstance(value, list) or not value:
        return False
    try:
        return bool(evaluate_overture_sources(value)["analysis_allowed"])
    except Exception:
        return False


async def _prepare(args: argparse.Namespace) -> dict:
    auth_path = Path(args.authorization_file)
    auth_ok, auth_code = pilot_authorization_status(auth_path)
    source_ok, source_code = _source_policy_status(RELEASE)
    storage = verify_pilot_storage()
    writer_raw = os.environ.get("LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL")
    url = validate_local_writer_url(writer_raw)
    engine = create_async_engine(url, pool_pre_ping=True,
                                 connect_args={"timeout": 5, "command_timeout": 15})
    try:
        writer_status = await writer_preflight(engine)
        if not (auth_ok and source_ok and storage["storage_status"] == "verified"
                and storage["retention_copy_status"] == "verified"
                and writer_status["database_connectivity"] == "verified"
                and writer_status["database_identity"] == "verified_isolated_pilot"
                and writer_status["role_status"] == "scoped_operator_and_ingestor_verified"
                and writer_status["rls_status"] == "verified"
                and writer_status["database_storage_attestation"] == "verified"):
            raise ValueError("pilot_preflight_blocked")

        sessions = async_sessionmaker(engine, expire_on_commit=False)
        admin_url = validate_local_writer_url(os.environ.get("LEADMAP_REGIONAL_ADMIN_DATABASE_URL"))
        admin_engine = create_async_engine(admin_url, pool_pre_ping=True,
                                           connect_args={"timeout": 5, "command_timeout": 10})
        try:
            async with admin_engine.connect() as admin:
                async with admin.begin():
                    await admin.execute(text("SET TRANSACTION READ ONLY"))
                    identity = (await admin.execute(text(
                        "SELECT current_database(), coalesce(host(inet_server_addr()), 'unix_socket')"
                    ))).one()
                    if identity[0] != "leadmap_phase3g_pilot" or identity[1] not in {"127.0.0.1", "::1", "unix_socket"}:
                        raise ValueError("suppression_database_identity_unverified")
                    suppression_total = int((await admin.execute(text(
                        "SELECT count(*) FROM suppression_entries"
                    ))).scalar_one())
                    application_users = int((await admin.execute(text(
                        "SELECT count(*) FROM users"
                    ))).scalar_one())
        finally:
            await admin_engine.dispose()
        if suppression_total != 0 or application_users != 0:
            raise ValueError("suppression_ledger_requires_tenant_reconciliation")
        suppression_checked_at = _iso_now()
        async with sessions() as db:
            status = await regional_index_status(
                db, PILOT_LOCATION, authorization_checker=lambda: pilot_authorization_status(auth_path),
            )
            if (status.get("status") != "ready" or status.get("release") != RELEASE
                    or status.get("schema_version") != APPROVED_RELEASE_SCHEMAS[RELEASE]):
                raise ValueError("active_index_not_ready")
            control = await db.scalar(select(RegionalIndexControl).where(
                RegionalIndexControl.location_id == PILOT_LOCATION,
            ))
            if not control or not control.current_revision_id or not control.pilot_expires_at:
                raise ValueError("pilot_control_unavailable")
            revision = await db.get(RegionalIndexRevision, control.current_revision_id)
            if (not revision or revision.status != "active" or revision.source_data_version != RELEASE
                    or revision.source_schema_version != APPROVED_RELEASE_SCHEMAS[RELEASE]):
                raise ValueError("active_revision_invalid")
            location = get_location(LOCATION)
            terms = list(CATEGORY_MAP[CATEGORY])
            query = select(RegionalIndexEntry).where(
                RegionalIndexEntry.revision_id == revision.id,
                RegionalIndexEntry.country == location.country,
                RegionalIndexEntry.city.in_([value.title() for value in location.localities]),
                RegionalIndexEntry.latitude >= location.south,
                RegionalIndexEntry.latitude <= location.north,
                RegionalIndexEntry.longitude >= location.west,
                RegionalIndexEntry.longitude <= location.east,
                RegionalIndexEntry.category_terms.overlap(terms),
            ).order_by(RegionalIndexEntry.external_provider_id)
            entries = (await db.execute(query)).scalars().all()

            columns = [column.name for column in RegionalIndexEntry.__table__.columns]
            seed_hex = random_seed_hex()
            case_salt = secrets.token_bytes(32)
            candidates: list[dict] = []
            map_by_case: dict[str, dict] = {}
            rights_rejected = 0
            field_provenance_rejected = 0
            policy_sources: Counter[str] = Counter()
            license_counts: Counter[str] = Counter()
            for row in entries:
                if row.record_sha256 != entry_sha256(row, columns):
                    raise ValueError("active_index_record_integrity_failed")
                provenance = row.source_provenance
                source_allowed = can_retain(PROVIDER, row.license_id, provenance) and can_analyze(
                    PROVIDER, row.license_id, provenance,
                )
                if not source_allowed:
                    rights_rejected += 1
                    continue
                licenses = sorted(set(row.applicable_licenses or []))
                if (not licenses or not set(licenses) <= {"CDLA-Permissive-2.0", "CC0-1.0"}
                        or set(licenses) != set((row.license_id or "").split(";"))):
                    rights_rejected += 1
                    continue
                website_status = "present" if row.website is not None else "unknown"
                website_provenance = list(row.website_source_provenance or [])
                phone_provenance = list(row.phone_source_provenance or [])
                field_ok = (
                    row.website_status == website_status
                    and (not row.website or _field_sources_allowed(website_provenance))
                    and (not row.phone or _field_sources_allowed(phone_provenance))
                )
                if not field_ok:
                    field_provenance_rejected += 1
                    continue
                for source in (provenance or {}).get("sources", []):
                    if isinstance(source, dict) and isinstance(source.get("dataset"), str):
                        policy_sources[source["dataset"]] += 1
                for license_id in licenses:
                    license_counts[license_id] += 1
                case_id = pseudonym(case_salt, "case", row.external_provider_id)
                source_ref = pseudonym(case_salt, "source", row.external_provider_id)
                candidate = {
                    "case_id": case_id,
                    "cohort": "",
                    "service": SERVICE,
                    "category": CATEGORY,
                    "location_id": LOCATION,
                    "source_provider": PROVIDER,
                    "source_record_ref": source_ref,
                    "source_release": RELEASE,
                    "applicable_licenses": licenses,
                    "attribution": row.attribution,
                    "source_rights_confirmed": True,
                    "rights_confirmation_ref": f"overture:{RELEASE}:{row.record_sha256}",
                    "study_authorized": True,
                    "study_authorization_ref": "CTO-DIRECTIVE-017",
                    "suppression_clear": True,
                    "suppression_clearance_ref": f"phase3i-empty-local-suppression-ledger:{suppression_checked_at}",
                    "selection_plan_id": "",
                    "selection_plan_created_at": "",
                    "selected_at": "",
                    "enrollment_frozen_at": "",
                    "website_field_status": website_status,
                    "phone_available": bool(row.phone),
                    "provider_confidence_band": confidence_band(row.provider_confidence),
                    "metrics_eligible": True,
                }
                candidates.append(candidate)
                map_by_case[case_id] = {
                    "case_id": case_id,
                    "external_provider_id": row.external_provider_id,
                    "name": row.name,
                    "candidate_website_url": row.website,
                    "primary_category": row.primary_category,
                    "website_field_status": website_status,
                    "record_sha256": row.record_sha256,
                }
            if not candidates:
                raise ValueError("no_rights_eligible_restaurant_candidates")

            # The frame and seed are recorded before the random selection operation.
            plan_created_at = _iso_now()
            representative, challenge = select_cohorts(candidates, seed_hex)
            selected_at = _iso_now()
            plan_id = f"phase3i-plan-{uuid.uuid4().hex}"
            enrollment_frozen_at = _iso_now()
            cases = []
            for cohort_name, cohort_rows in (("representative", representative), ("challenge", challenge)):
                for candidate in cohort_rows:
                    case = dict(candidate)
                    case.update({
                        "cohort": cohort_name,
                        "selection_plan_id": plan_id,
                        "selection_plan_created_at": plan_created_at,
                        "selected_at": selected_at,
                        "enrollment_frozen_at": enrollment_frozen_at,
                    })
                    cases.append(case)
            doc = {
                "schema_version": 1,
                "manifest_id": f"phase3i-enrollment-{uuid.uuid4().hex}",
                "selection_plan_id": plan_id,
                "selection_plan_created_at": plan_created_at,
                "selected_at": selected_at,
                "enrollment_frozen_at": enrollment_frozen_at,
                "service": SERVICE,
                "category": CATEGORY,
                "location_id": LOCATION,
                "source_provider": PROVIDER,
                "source_release": RELEASE,
                "sampling_seed": seed_hex,
                "sampling_seed_sha256": hashlib.sha256(bytes.fromhex(seed_hex)).hexdigest(),
                "challenge_dimensions_in_scope": list(CHALLENGE_DIMENSIONS),
                "cases": cases,
            }

            out_root = _safe_path(Path(args.output_dir), output_root=PILOT_ROOT)
            out_root.mkdir(parents=True, exist_ok=True, mode=0o700)
            os.chmod(out_root, 0o700)
            if out_root.stat().st_dev != PILOT_ROOT.stat().st_dev:
                raise ValueError("private_output_volume_mismatch")
            backup = _time_machine_facts(out_root)
            if not backup.get("pilot_directory_excluded"):
                raise ValueError("private_output_backup_exclusion_unverified")
            run_id = plan_id.removeprefix("phase3i-plan-")
            manifest_path = out_root / f"enrollment-{run_id}.json"
            map_path = out_root / f"case-map-{run_id}.json"
            manifest = write_immutable_enrollment(doc, manifest_path)
            deletion_deadline = (
                control.pilot_expires_at.replace(tzinfo=timezone.utc).isoformat()
                if control.pilot_expires_at.tzinfo is None
                else control.pilot_expires_at.isoformat()
            )
            private_map = {
                "schema_version": 1,
                "selection_plan_id": plan_id,
                "enrollment_sha256": manifest["enrollment_sha256"],
                "sampling_seed": seed_hex,
                "pseudonym_salt": case_salt.hex(),
                "retention": {
                    "max_days": 30,
                    "deletion_deadline_utc": deletion_deadline,
                    "automatic_backup": False,
                    "time_machine_excluded": True,
                },
                "cases": [map_by_case[case["case_id"]] for case in manifest["cases"]],
            }
            try:
                write_private_json(private_map, map_path)
            except BaseException:
                manifest_path.chmod(0o600)
                manifest_path.unlink(missing_ok=True)
                raise
            loaded = load_immutable_enrollment(manifest_path)
            if loaded["enrollment_sha256"] != manifest["enrollment_sha256"]:
                raise ValueError("enrollment_write_readback_mismatch")

            def cohort_summary(name: str) -> dict[str, int]:
                rows = [case for case in manifest["cases"] if case["cohort"] == name]
                return {
                    "count": len(rows),
                    "website_field_unknown": sum(row["website_field_status"] == "unknown" for row in rows),
                    "website_field_present": sum(row["website_field_status"] == "present" for row in rows),
                    "phone_available": sum(row["phone_available"] for row in rows),
                    "confidence_low": sum(row["provider_confidence_band"] == "low" for row in rows),
                    "confidence_medium": sum(row["provider_confidence_band"] == "medium" for row in rows),
                    "confidence_high": sum(row["provider_confidence_band"] == "high" for row in rows),
                    "confidence_missing": sum(row["provider_confidence_band"] == "missing" for row in rows),
                }

            evidence = {
                "status": "pre_score_enrollment_frozen",
                "provider_queries_started": 0,
                "qualification_predictions_run": 0,
                "index": {
                    "location_id": LOCATION,
                    "release": RELEASE,
                    "schema_version": APPROVED_RELEASE_SCHEMAS[RELEASE],
                    "record_count": status.get("record_count"),
                    "pilot_expires_at": deletion_deadline,
                    "rollback_available": status.get("rollback_available") is True,
                },
                "population": {
                    "restaurant_candidates": len(entries),
                    "record_rights_eligible": len(candidates),
                    "rights_rejected": rights_rejected,
                    "field_provenance_rejected": field_provenance_rejected,
                    "source_dataset_record_field_occurrences": dict(sorted(policy_sources.items())),
                    "license_record_field_occurrences": dict(sorted(license_counts.items())),
                    "suppression_entries_in_local_ledger": suppression_total,
                },
                "representative": cohort_summary("representative"),
                "challenge": cohort_summary("challenge"),
                "selection": {
                    "method": "seeded_stratified_random_by_website_field_phone_availability_and_provider_confidence_band",
                    "seed_withheld": True,
                    "seed_sha256": doc["sampling_seed_sha256"],
                    "challenge_dimensions_in_scope": list(CHALLENGE_DIMENSIONS),
                    "predictions_used_for_selection": False,
                    "audit_outcomes_used_for_selection": False,
                },
                "frozen_enrollment_sha256": manifest["enrollment_sha256"],
                "file_mode": "0400",
                "private_case_map_mode": "0400",
                "time_machine_excluded": True,
                "retention_expires_with_pilot": True,
                "deletion_deadline_utc": deletion_deadline,
            }
            evidence_path = ROOT / "docs/engineering/evidence/phase3i/enrollment-status.json"
            evidence_path.parent.mkdir(parents=True, exist_ok=True)
            evidence_path.write_text(json.dumps(evidence, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            return evidence
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization-file", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = asyncio.run(_prepare(args))
    except Exception as exc:
        code = getattr(exc, "code", None)
        print(json.dumps({"status": "blocked", "code": code or type(exc).__name__}, sort_keys=True))
        return 2
    print(json.dumps({
        "status": result["status"],
        "representative": result["representative"]["count"],
        "challenge": result["challenge"]["count"],
        "enrollment_sha256": result["frozen_enrollment_sha256"],
        "provider_queries_started": result["provider_queries_started"],
        "qualification_predictions_run": result["qualification_predictions_run"],
        "private_artifacts_owner_only": True,
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
