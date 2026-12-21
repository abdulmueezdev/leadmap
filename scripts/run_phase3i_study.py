#!/usr/bin/env python3
"""Audit the frozen Phase 3I sample and freeze private qualification predictions.

No application rows are inserted or updated. Website work is GET-only through
the existing SSRF-safe, robots-aware, pinned-DNS static audit pipeline. Raw
contacts and response bodies are discarded and never written to an artifact.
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
import sys
import time
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "backend")]
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/leadmap_dry_run")

from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import create_async_engine

from app.models.all_models import RegionalIndexControl, RegionalIndexEntry, RegionalIndexRevision
from app.services.data_policy import can_analyze, can_retain, evaluate_overture_sources
from app.services.overture_places import CATEGORY_MAP
from app.services.qualification import MODEL_VERSION, ProfileInput, evaluate
from app.services.regional_discovery import PILOT_LOCATION, pilot_authorization_status, regional_index_status
from app.services.regional_index_integrity import entry_sha256
from app.services.regional_index_manager import _source_policy_status, validate_local_writer_url, writer_preflight
from app.services.regional_storage import PILOT_ROOT, _time_machine_facts
from app.services.website_intelligence import audit_versions
from app.services.website_intelligence.audit import inspect_website
from app.services.website_intelligence.safety import (
    WebsiteInspectionError, normalize_http_url, resolve_public_addresses,
)
from scripts.commercial_manifest import load_immutable_manifest, write_immutable_manifest
from scripts.commercial_manifest import freeze_manifest
from scripts.evaluate_commercial_labels import evaluate_rows
from scripts.phase3i_enrollment import (
    load_immutable_enrollment, validate_predictions_against_enrollment, write_private_json,
)


DNS_TIMEOUT_SECONDS = 4.0
SITE_TIMEOUT_SECONDS = 30.0
TOTAL_STUDY_BUDGET_SECONDS = 600.0
MAX_CASES = 50


def _iso_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="microseconds")


def _sha_json(value: object) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), default=str, ensure_ascii=False)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _page_url(value: str | None) -> str | None:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = urlsplit(value)
        return urlunsplit((parsed.scheme, parsed.netloc, parsed.path or "/", "", ""))
    except ValueError:
        return None


def _safe_finding(case_id: str, index: int, row: dict) -> dict:
    code = row.get("finding_code") if isinstance(row.get("finding_code"), str) else "observation"
    source = _page_url(row.get("source_url"))
    evidence_id = _sha_json({"case_id": case_id, "index": index, "code": code, "source_url": source})
    return {
        "evidence_ref": evidence_id,
        "finding_code": code,
        "category": row.get("category"),
        "title": row.get("title"),
        "observation": row.get("observation"),
        "observation_status": row.get("observation_status"),
        "severity": row.get("severity"),
        "evidence_confidence": row.get("evidence_confidence"),
        "source_url": source,
        "inspection_method": row.get("inspection_method"),
        "scope_limitations": row.get("scope_limitations"),
    }


def _safe_page(row: dict) -> dict:
    return {
        key: value for key, value in {
            "ordinal": row.get("ordinal"),
            "page_role": row.get("page_role"),
            "page_url": _page_url(row.get("page_url")),
            "final_url": _page_url(row.get("final_url")),
            "outcome": row.get("outcome"),
            "http_status": row.get("http_status"),
            "redirect_count": row.get("redirect_count"),
            "content_type": row.get("content_type"),
            "response_time_ms": row.get("response_time_ms"),
            "response_bytes": row.get("response_bytes"),
            "tls_verified": row.get("tls_verified"),
            "robots_allowed": row.get("robots_allowed"),
        }.items() if value is not None
    }


def _safe_audit(case_id: str, result: dict | None, *, error_code: str | None,
                dns_status: str, completed_at: str | None) -> dict:
    if result is None:
        return {
            "status": "not_audited",
            "error_code": error_code,
            "dns_status": dns_status,
            "pages": [], "findings": [], "recommendations": [],
            "analyzer_status": {}, "identity_evidence_count": 0,
            "public_contact_channel_types": [],
            "metrics": {"pages_inspected": 0, "request_count": 0, "duration_ms": None,
                        "temporary_storage_bytes": 0},
            "completed_at": completed_at,
        }
    findings = [_safe_finding(case_id, index, row) for index, row in enumerate(result.get("findings", []))]
    finding_refs = {
        index: findings[index]["evidence_ref"] for index in range(len(findings))
    }
    # Recommendation text and classifications are kept out of the blinded packet.
    recommendations = []
    for item in result.get("recommendations", []):
        indices = item.get("evidence_indices", []) if isinstance(item, dict) else []
        refs = [finding_refs[index] for index in indices if isinstance(index, int) and index in finding_refs]
        recommendations.append({
            "service_category": item.get("service_category"),
            "classification": item.get("classification"),
            "rationale": item.get("rationale"),
            "evidence_refs": refs,
            "inspection_limitations": item.get("inspection_limitations", []),
        })
    contacts = result.get("contacts", [])
    contact_types = sorted({
        row.get("contact_type") for row in contacts
        if isinstance(row, dict) and row.get("published") is True
        and row.get("contact_type") in {"business_phone", "business_email", "business_messaging", "social_profile"}
    })
    metrics = result.get("metrics", {}) if isinstance(result.get("metrics"), dict) else {}
    traffic = metrics.get("traffic", {}) if isinstance(metrics.get("traffic"), dict) else {}
    return {
        "status": result.get("status"),
        "error_code": result.get("error_code"),
        "dns_status": dns_status,
        "pages": [_safe_page(row) for row in result.get("pages", []) if isinstance(row, dict)],
        "findings": findings,
        "recommendations": recommendations,
        "analyzer_status": result.get("analyzer_status", {}),
        "identity_evidence_count": len(result.get("identity_evidence", [])),
        "public_contact_channel_types": contact_types,
        "metrics": {
            "pages_inspected": metrics.get("page_count", 0),
            "page_request_count": traffic.get("page_requests", 0),
            "robots_request_count": traffic.get("robots_requests", 0),
            "application_response_bytes": metrics.get("application_response_bytes", 0),
            "duration_ms": metrics.get("duration_ms"),
            "temporary_storage_bytes": metrics.get("temporary_storage_bytes", 0),
        },
        "completed_at": completed_at,
    }


def _blind_case(case: dict, safe_audit: dict) -> dict:
    successful_permitted_urls = {
        row["final_url"] for row in safe_audit.get("pages", [])
        if row.get("robots_allowed") is True and row.get("outcome") == "success" and row.get("final_url")
    }
    sources = sorted(({
        row["source_url"] for row in safe_audit.get("findings", []) if row.get("source_url")
    } | {
        row["page_url"] for row in safe_audit.get("pages", []) if row.get("page_url")
    }) & successful_permitted_urls)
    reviewable_findings = [
        row for row in safe_audit.get("findings", [])
        if not row.get("source_url") or row.get("source_url") in successful_permitted_urls
    ]
    return {
        "case_id": case["case_id"],
        "service_under_review": case["service"],
        "category": case["category"],
        "location_id": case["location_id"],
        "source_release": case["source_release"],
        "applicable_licenses": case["applicable_licenses"],
        "source_reference": case["source_record_ref"],
        "audit_scope": {
            "status": safe_audit.get("status"),
            "error_code": safe_audit.get("error_code"),
            "pages_inspected": safe_audit.get("metrics", {}).get("pages_inspected", 0),
            "findings": reviewable_findings,
        },
        "permitted_source_urls": sorted(successful_permitted_urls),
        "source_citations": sources,
        "review": {"classification": "", "rationale": "", "evidence_refs": [], "judgment_source": ""},
        "review_instructions": [
            "Independently judge whether inspected, permitted evidence supports a material, plausible opportunity for the stated service.",
            "A positive judgment is not evidence of budget, buying intent, or consent to marketing.",
            "A missing provider URL, DNS failure, inaccessible page, robots restriction, search miss, or incomplete audit is unknown; it does not prove website absence or a negative opportunity.",
            "Use ambiguous when evidence cannot support a determinate judgment. Do not infer facts outside the cited scope.",
        ],
    }


async def _database_snapshot(auth_path: Path, enrollment: dict, case_map: dict) -> tuple[dict[str, RegionalIndexEntry], dict]:
    auth_ok, auth_code = pilot_authorization_status(auth_path)
    source_ok, source_code = _source_policy_status(enrollment["source_release"])
    if not auth_ok:
        raise ValueError("owner_authorization_blocked")
    if not source_ok:
        raise ValueError("source_policy_blocked")
    if not _time_machine_facts(PILOT_ROOT).get("pilot_directory_excluded"):
        raise ValueError("pilot_storage_backup_exclusion_unverified")

    writer_url = validate_local_writer_url(os.environ.get("LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL"))
    writer_engine = create_async_engine(writer_url, pool_pre_ping=True,
                                        connect_args={"timeout": 5, "command_timeout": 15})
    try:
        writer = await writer_preflight(writer_engine)
        if writer["database_identity"] != "verified_isolated_pilot" or writer["database_storage_attestation"] != "verified":
            raise ValueError("pilot_database_preflight_blocked")
        # The regional operator is limited to index reads. Application-user and
        # suppression aggregates are checked through the private admin role below,
        # in an explicitly read-only transaction.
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
                        raise ValueError("pilot_database_identity_unverified")
                    suppression_count = int((await admin.execute(text(
                        "SELECT count(*) FROM suppression_entries"
                    ))).scalar_one())
                    user_count = int((await admin.execute(text("SELECT count(*) FROM users"))).scalar_one())
        finally:
            await admin_engine.dispose()
        if suppression_count != 0 or user_count != 0:
            raise ValueError("suppression_ledger_requires_tenant_reconciliation")

        from sqlalchemy.ext.asyncio import async_sessionmaker
        from app.models.all_models import RegionalIndexRevision
        from app.services.regional_discovery import regional_index_status

        maker = async_sessionmaker(writer_engine, expire_on_commit=False)
        async with maker() as db:
            await db.execute(text("SET TRANSACTION READ ONLY"))
            status = await regional_index_status(
                db, PILOT_LOCATION, authorization_checker=lambda: pilot_authorization_status(auth_path),
            )
            if status.get("status") != "ready" or status.get("release") != enrollment["source_release"]:
                raise ValueError("active_index_not_ready")
            control = await db.scalar(select(RegionalIndexControl).where(
                RegionalIndexControl.location_id == PILOT_LOCATION,
            ))
            if not control or not control.current_revision_id or not control.pilot_expires_at:
                raise ValueError("pilot_control_unavailable")
            revision = await db.get(RegionalIndexRevision, control.current_revision_id)
            if not revision or revision.status != "active" or revision.id is None:
                raise ValueError("active_revision_invalid")
            map_rows = case_map["cases"]
            ids = [row["external_provider_id"] for row in map_rows]
            if len(ids) != len(set(ids)) or len(ids) != MAX_CASES:
                raise ValueError("private_case_map_invalid")
            result = await db.execute(select(RegionalIndexEntry).where(
                RegionalIndexEntry.revision_id == revision.id,
                RegionalIndexEntry.external_provider_id.in_(ids),
            ))
            rows = {row.external_provider_id: row for row in result.scalars().all()}
            if set(rows) != set(ids):
                raise ValueError("selected_source_records_unavailable")
            columns = [column.name for column in RegionalIndexEntry.__table__.columns]
            by_case: dict[str, RegionalIndexEntry] = {}
            for private_row in map_rows:
                source = rows[private_row["external_provider_id"]]
                if source.record_sha256 != private_row["record_sha256"] or source.record_sha256 != entry_sha256(source, columns):
                    raise ValueError("selected_source_record_changed")
                if not (can_retain("overture_places", source.license_id, source.source_provenance)
                        and can_analyze("overture_places", source.license_id, source.source_provenance)):
                    raise ValueError("selected_source_rights_failed")
                if source.website and not evaluate_overture_sources(source.website_source_provenance)["analysis_allowed"]:
                    raise ValueError("selected_website_field_rights_failed")
                by_case[private_row["case_id"]] = source
            return by_case, {
                "release": status["release"], "schema_version": status["schema_version"],
                "record_count": status["record_count"], "pilot_expires_at": status["pilot_expires_at"],
                "rollback_available": status["rollback_available"], "suppression_entries": suppression_count,
                "application_users": user_count,
            }
    finally:
        await writer_engine.dispose()


def _qualification_inputs(case: dict, source: RegionalIndexEntry, audit: dict | None,
                          safe_audit: dict, completed_at: datetime | None,
                          profile: ProfileInput, now: datetime) -> tuple[dict, dict, dict]:
    candidate = source.website
    try:
        candidate = normalize_http_url(candidate) if candidate else None
    except WebsiteInspectionError:
        candidate = None
    lead = {
        "id": case["case_id"], "name": source.name, "country": source.country,
        "city": source.city, "category": source.primary_category,
        "secondary_categories": source.secondary_categories or [],
        "allowed": True, "suppressed": False, "identity_current": False,
        "candidate": candidate, "website_status": "present" if source.website else "unknown",
        "website_association_status": "candidate_uncertain" if source.website else "unavailable",
        "website_investigation": None,
    }
    audit_data = None
    findings = []
    recommendations = {}
    channels = []
    if source.phone:
        channels.append({"channel": "business_phone", "source": "provider_record",
                         "provider": "overture_places", "license": source.license_id,
                         "verified": False, "observed_at": source.collected_at.isoformat() + "Z",
                         "usage": "Published inquiry channel. Deliverability and outreach consent are unknown."})
    if audit is not None:
        pages = audit.get("pages", [])
        homepage = next((row for row in pages if row.get("ordinal") == 0 and row.get("outcome") == "success"), None)
        audit_data = {
            "id": case["case_id"], "status": audit.get("status"),
            "identity_status": audit.get("identity_status", "candidate_uncertain"),
            "identity_source": "automated_audit",
            "identity_confidence": audit.get("identity_confidence", "low"),
            "completed_at": completed_at,
            "homepage": homepage.get("final_url") if homepage else None,
            "versions": audit_versions(), "fresh": True,
        }
        finding_ids: dict[int, str] = {}
        for index, row in enumerate(audit.get("findings", [])):
            projected = {
                "id": _safe_finding(case["case_id"], index, row)["evidence_ref"],
                "code": row.get("finding_code"),
                "state": row.get("observation_status"),
                "confidence": row.get("evidence_confidence"),
                "source_url": _page_url(row.get("source_url")),
                "values": row.get("measurement_values") or {},
            }
            finding_ids[index] = projected["id"]
            findings.append(projected)
        for recommendation in audit.get("recommendations", []):
            category = recommendation.get("service_category")
            indices = recommendation.get("evidence_indices", [])
            refs = [finding_ids[index] for index in indices if isinstance(index, int) and index in finding_ids]
            if category and refs:
                recommendations[category] = {
                    "classification": recommendation.get("classification"),
                    "rationale": recommendation.get("rationale"), "refs": refs,
                }
        for contact in audit.get("contacts", []):
            if not isinstance(contact, dict) or contact.get("published") is not True:
                continue
            kind = contact.get("contact_type")
            if kind not in {"business_phone", "business_email", "business_messaging", "social_profile"}:
                continue
            channels.append({"channel": kind, "source": "website_audit",
                             "ref": _sha_json({"case": case["case_id"], "type": kind,
                                               "source_url": _page_url(contact.get("source_url"))}),
                             "source_url": _page_url(contact.get("source_url")),
                             "observed_at": completed_at.isoformat() + "Z" if completed_at else None,
                             "verified": False,
                             "usage": "Published channel. Deliverability and outreach consent are unknown."})
        for finding in findings:
            channel = {"capability.contact_page.detected": "contact_page",
                       "capability.form.detected": "inquiry_form"}.get(finding["code"])
            if channel and finding["state"] == "observed_present":
                channels.append({"channel": channel, "source": "website_audit", "ref": finding["id"],
                                 "source_url": finding["source_url"], "verified": False,
                                 "observed_at": completed_at.isoformat() + "Z" if completed_at else None,
                                 "usage": "Observed static capability. Submission and outreach consent are unknown."})
    channels = list({(row["channel"], row["source"]): row for row in channels}.values())
    snapshot = {"model": MODEL_VERSION, "revision": 1, "lead": lead, "audit": audit_data,
                "findings": findings, "recommendations": recommendations, "channels": channels,
                "reviews": {}}
    input_sha = _sha_json(snapshot)
    scored = evaluate(profile, lead, audit_data, findings, recommendations, channels, {}, now)
    service_result = next(row for row in scored["services"] if row["service"] == case["service"])
    evidence_sha = _sha_json({"case_id": case["case_id"], "source_record_sha256": source.record_sha256,
                              "website_field_status": case["website_field_status"],
                              "audit": safe_audit, "model_version": MODEL_VERSION})
    return service_result, {"input_sha256": input_sha, "evidence_sha256": evidence_sha}, scored


async def _run(args: argparse.Namespace) -> dict:
    enrollment = load_immutable_enrollment(args.enrollment)
    case_map_path = Path(args.case_map)
    if case_map_path.is_symlink() or not case_map_path.is_file() or case_map_path.stat().st_mode & 0o077:
        raise ValueError("private_case_map_permissions_invalid")
    case_map = json.loads(case_map_path.read_text(encoding="utf-8"))
    if (case_map.get("enrollment_sha256") != enrollment["enrollment_sha256"]
            or case_map.get("selection_plan_id") != enrollment["selection_plan_id"]):
        raise ValueError("private_case_map_enrollment_mismatch")
    enrolled = {row["case_id"] for row in enrollment["cases"]}
    if len(enrolled) != MAX_CASES or {row["case_id"] for row in case_map.get("cases", [])} != enrolled:
        raise ValueError("private_case_map_case_set_mismatch")
    if not args.output_dir.is_dir() or "private_review" not in args.output_dir.parts:
        raise ValueError("private_output_directory_invalid")
    if args.output_dir.is_symlink() or args.output_dir.stat().st_mode & 0o077:
        raise ValueError("private_output_directory_permissions_invalid")
    if args.output_dir.stat().st_dev != PILOT_ROOT.stat().st_dev:
        raise ValueError("private_output_volume_mismatch")
    if not _time_machine_facts(args.output_dir).get("pilot_directory_excluded"):
        raise ValueError("private_output_backup_exclusion_unverified")

    sources, index = await _database_snapshot(args.authorization_file, enrollment, case_map)
    source_by_case = {row["case_id"]: row for row in case_map["cases"]}
    source_map = {case_id: sources[case_id] for case_id in source_by_case}
    profile = ProfileInput(
        name="Phase 3I restaurant website development study",
        countries=["Pakistan"], cities=["Lahore"], categories=list(CATEGORY_MAP["restaurants"]),
        services=["new_website_development"], preferred_opportunities=["new_website_development"],
        min_evidence=70, preferred_channels=[], require_complete_audit=False,
    )

    started = time.monotonic()
    dns_cache: dict[str, str] = {}
    audit_raw: dict[str, dict | None] = {}
    safe_audits: dict[str, dict] = {}
    dns_counts: Counter[str] = Counter()
    audit_counts: Counter[str] = Counter()
    contact_channels: Counter[str] = Counter()
    total_requests = 0
    budget_exhausted = False

    async def never_cancel() -> bool:
        return False

    async def no_progress(_current: int, _total: int) -> None:
        return None

    for case in enrollment["cases"]:
        case_id = case["case_id"]
        source = source_map[case_id]
        private_row = source_by_case[case_id]
        remaining_budget = TOTAL_STUDY_BUDGET_SECONDS - (time.monotonic() - started)
        if remaining_budget <= 0:
            budget_exhausted = True
            audit_raw[case_id] = None
            safe = _safe_audit(case_id, None, error_code="study_total_budget_exhausted",
                               dns_status="not_checked_study_budget", completed_at=None)
            safe["status"] = "not_audited_study_budget"
            safe_audits[case_id] = safe
            audit_counts[safe["status"]] += 1
            continue
        candidate_url = private_row.get("candidate_website_url")
        if not candidate_url:
            audit_raw[case_id] = None
            safe = _safe_audit(case_id, None, error_code="no_provider_url", dns_status="not_applicable", completed_at=None)
            safe["status"] = "not_audited_no_provider_url"
            safe_audits[case_id] = safe
            audit_counts[safe["status"]] += 1
            continue
        try:
            normalized_url = normalize_http_url(candidate_url)
        except WebsiteInspectionError as exc:
            audit_raw[case_id] = None
            safe = _safe_audit(case_id, None, error_code=exc.code, dns_status="candidate_url_rejected", completed_at=None)
            safe["status"] = "not_audited_invalid_candidate_url"
            safe_audits[case_id] = safe
            dns_counts[safe["dns_status"]] += 1
            audit_counts[safe["status"]] += 1
            continue
        hostname = (urlsplit(normalized_url).hostname or "").casefold()
        dns_status = dns_cache.get(hostname)
        if dns_status is None:
            try:
                port = urlsplit(normalized_url).port or (443 if normalized_url.startswith("https:") else 80)
                addresses = await asyncio.wait_for(
                    resolve_public_addresses(hostname, port),
                    timeout=min(DNS_TIMEOUT_SECONDS, remaining_budget),
                )
                dns_status = "resolved_public" if addresses else "no_public_addresses"
            except WebsiteInspectionError as exc:
                dns_status = "resolution_failed" if exc.code == "dns_failure" else "destination_rejected"
            except asyncio.TimeoutError:
                dns_status = "bounded_dns_timeout"
            dns_cache[hostname] = dns_status
        dns_counts[dns_status] += 1
        if dns_status != "resolved_public":
            audit_raw[case_id] = None
            safe = _safe_audit(case_id, None, error_code=dns_status, dns_status=dns_status, completed_at=None)
            safe["status"] = "not_audited_dns_gate"
            safe_audits[case_id] = safe
            audit_counts[safe["status"]] += 1
            continue
        remaining_budget = TOTAL_STUDY_BUDGET_SECONDS - (time.monotonic() - started)
        if remaining_budget <= 0:
            budget_exhausted = True
            audit_raw[case_id] = None
            safe = _safe_audit(case_id, None, error_code="study_total_budget_exhausted",
                               dns_status=dns_status, completed_at=None)
            safe["status"] = "not_audited_study_budget"
            safe_audits[case_id] = safe
            audit_counts[safe["status"]] += 1
            continue
        business = {
            "id": case_id, "name": source.name, "city": source.city, "country": source.country,
            "phone": source.phone, "formatted_address": source.formatted_address,
            "primary_category": source.primary_category,
            "place_types": source.category_terms,
        }
        result = None
        error = None
        completed_at = None
        try:
            result = await asyncio.wait_for(
                inspect_website(business, normalized_url, cancelled=never_cancel, progress=no_progress),
                timeout=min(SITE_TIMEOUT_SECONDS, remaining_budget),
            )
            completed_at = _iso_now()
        except asyncio.TimeoutError:
            error = "bounded_site_audit_timeout"
            completed_at = _iso_now()
        except Exception as exc:
            error = getattr(exc, "code", None) if isinstance(getattr(exc, "code", None), str) else type(exc).__name__
            completed_at = _iso_now()
        audit_raw[case_id] = result
        safe = _safe_audit(case_id, result, error_code=error,
                           dns_status=dns_status, completed_at=completed_at)
        if result is None:
            safe["status"] = "failed_bounded_audit"
        safe_audits[case_id] = safe
        audit_counts[safe["status"]] += 1
        for kind in safe.get("public_contact_channel_types", []):
            contact_channels[kind] += 1
        total_requests += int(safe.get("metrics", {}).get("page_request_count", 0))
        total_requests += int(safe.get("metrics", {}).get("robots_request_count", 0))

    now = datetime.utcnow()
    prediction_cases = []
    prediction_counts: dict[str, Counter[str]] = {"representative": Counter(), "challenge": Counter()}
    input_data_by_case: dict[str, dict] = {}
    qualified_results: dict[str, dict] = {}
    for case in enrollment["cases"]:
        case_id = case["case_id"]
        result = audit_raw[case_id]
        safe = safe_audits[case_id]
        completed_text = safe.get("completed_at")
        completed_at = datetime.fromisoformat(completed_text.replace("Z", "+00:00")).replace(tzinfo=None) if completed_text else None
        qualification, digests, full_result = _qualification_inputs(
            case, source_map[case_id], result, safe, completed_at, profile, now,
        )
        predicted_at = _iso_now()
        classification = qualification["status"]
        prediction_counts[case["cohort"]][classification] += 1
        input_data_by_case[case_id] = digests
        qualified_results[case_id] = qualification
        prediction_cases.append({
            "case_id": case["case_id"], "cohort": case["cohort"], "service": case["service"],
            "source_provider": case["source_provider"], "source_record_ref": case["source_record_ref"],
            "source_release": case["source_release"], "applicable_licenses": case["applicable_licenses"],
            "attribution": case["attribution"],
            "source_rights_confirmed": case["source_rights_confirmed"],
            "rights_confirmation_ref": case["rights_confirmation_ref"],
            "study_authorized": case["study_authorized"],
            "study_authorization_ref": case["study_authorization_ref"],
            "suppression_clear": case["suppression_clear"],
            "selection_plan_id": case["selection_plan_id"],
            "selection_plan_created_at": case["selection_plan_created_at"],
            "selected_at": case["selected_at"], "enrollment_frozen_at": case["enrollment_frozen_at"],
            "prediction_frozen_at": predicted_at,
            "automated_classification": classification,
            "model_version": MODEL_VERSION,
            "input_sha256": digests["input_sha256"],
            "evidence_sha256": digests["evidence_sha256"],
        })

    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ") + "-" + hashlib.sha256(
        (enrollment["enrollment_sha256"] + _iso_now()).encode()
    ).hexdigest()[:12]
    manifest_path = args.output_dir / f"predictions-{run_id}.json"
    audit_path = args.output_dir / f"website-evidence-{run_id}.json"
    blind_path = args.output_dir / f"blind-review-packet-{run_id}.json"
    manifest_document = {
        "manifest_id": f"phase3i-predictions-{run_id}",
        "manifest_frozen_at": _iso_now(), "cases": prediction_cases,
    }
    preview_manifest = freeze_manifest(manifest_document)
    validate_predictions_against_enrollment(enrollment, preview_manifest)
    manifest = write_immutable_manifest(manifest_document, manifest_path)
    validate_predictions_against_enrollment(enrollment, manifest)
    manifest = load_immutable_manifest(manifest_path)

    blind_packet = {
        "schema_version": 1,
        "packet_title": "Phase 3I blinded independent opportunity review",
        "packet_created_at": _iso_now(),
        "selection_cohort": "withheld_to_reduce_review_bias",
        "automated_predictions_included": False,
        "model_version_included": False,
        "prediction_digests_included": False,
        "case_count": MAX_CASES,
        "cases": [_blind_case(case, safe_audits[case["case_id"]]) for case in enrollment["cases"]],
    }
    for case in blind_packet["cases"]:
        if any(key in case for key in (
            "cohort", "automated_classification", "prediction_frozen_at", "model_version",
            "prediction_digest", "input_sha256", "evidence_sha256", "priority", "confidence",
        )):
            raise ValueError("blind_packet_contains_prediction_or_cohort_data")
    write_private_json({
        "schema_version": 1,
        "enrollment_sha256": enrollment["enrollment_sha256"],
        "prediction_manifest_id": manifest["manifest_id"],
        "prediction_manifest_sha256": manifest["manifest_sha256"],
        "index_release": index["release"],
        "cases": safe_audits,
        "qualification_inputs_sha256": {key: value["input_sha256"] for key, value in input_data_by_case.items()},
    }, audit_path)
    write_private_json(blind_packet, blind_path)

    # This is an all-unlabeled submission state, not fabricated reference labels.
    review_rows = []
    for case in manifest["cases"]:
        review_rows.append({
            "manifest_id": manifest["manifest_id"], "manifest_sha256": manifest["manifest_sha256"],
            "case_id": case["case_id"], "cohort": case["cohort"], "service": case["service"],
            "metrics_eligible": "true", "automated_classification": case["automated_classification"],
            "prediction_frozen_at": case["prediction_frozen_at"], "prediction_digest": case["prediction_digest"],
            "independent_reviewer_classification": "", "reviewer_id": "", "review_timestamp": "",
            "reviewer_rationale": "", "reviewer_role": "", "judgment_source": "", "review_event_count": "0",
        })
    metrics = evaluate_rows(review_rows, manifest, enrollment=enrollment)
    report = {
        "status": "predictions_frozen_review_not_started",
        "provider_queries_started": 0,
        "overture_data_reingested": False,
        "application_rows_written": 0,
        "website_records_with_provider_url": sum(case["website_field_status"] == "present" for case in enrollment["cases"]),
        "website_records_without_provider_url": sum(case["website_field_status"] == "unknown" for case in enrollment["cases"]),
        "website_field_unknown_is_absence": False,
        "dns_checks": dict(sorted(dns_counts.items())),
        "website_audits": dict(sorted(audit_counts.items())),
        "website_audit_site_budget_seconds": SITE_TIMEOUT_SECONDS,
        "total_study_budget_seconds": TOTAL_STUDY_BUDGET_SECONDS,
        "study_budget_exhausted": budget_exhausted,
        "network_request_count": total_requests,
        "audited_case_public_contact_channel_counts": dict(sorted(contact_channels.items())),
        "temporary_storage_bytes": 0,
        "raw_contact_values_persisted": False,
        "qualification_model": MODEL_VERSION,
        "service": "new_website_development",
        "prediction_counts": {cohort: dict(sorted(counts.items())) for cohort, counts in prediction_counts.items()},
        "metrics_by_cohort": metrics,
        "independent_reviewer_labels": 0,
        "positive_reference_cases_assessed": 0,
        "commercial_accuracy_claimed": False,
        "enrollment_sha256": enrollment["enrollment_sha256"],
        "prediction_manifest_sha256": manifest["manifest_sha256"],
        "prediction_manifest_mode": "0400",
        "blind_packet_mode": "0400",
        "blind_packet_contains_predictions": False,
        "blind_packet_contains_cohort": False,
        "reviewer_assigned": False,
        "pilot_expiry": index["pilot_expires_at"],
        "rollback_available_at_start": index["rollback_available"],
        "deletion_deadline_utc": index["pilot_expires_at"],
        "time_machine_excluded": True,
        "readiness_preflight": {
            "owner_authorization": "verified",
            "source_policy": "verified",
            "database_identity": "verified_isolated_pilot",
            "database_storage_attestation": "verified",
            "active_index": "ready",
            "pinned_release_rechecked": index["release"],
            "source_rights_rechecked_cases": len(sources),
            "suppression_entries": index["suppression_entries"],
            "application_users": index["application_users"],
            "provider_query_started": False,
            "application_rows_written": 0,
        },
    }
    (ROOT / "docs/engineering/evidence/phase3i/qualification-status.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8",
    )
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--authorization-file", required=True, type=Path)
    parser.add_argument("--enrollment", required=True, type=Path)
    parser.add_argument("--case-map", required=True, type=Path)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args()
    try:
        result = asyncio.run(_run(args))
    except Exception as exc:
        code = getattr(exc, "code", None)
        if not isinstance(code, str) or not code.replace("_", "").isalnum():
            code = type(exc).__name__
        print(json.dumps({"status": "blocked", "code": code}, sort_keys=True))
        return 2
    print(json.dumps({
        "status": result["status"],
        "website_audits": result["website_audits"],
        "dns_checks": result["dns_checks"],
        "representative_predictions": result["prediction_counts"]["representative"],
        "challenge_predictions": result["prediction_counts"]["challenge"],
        "independent_reviewer_labels": result["independent_reviewer_labels"],
        "prediction_manifest_sha256": result["prediction_manifest_sha256"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
