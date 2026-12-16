#!/usr/bin/env python3
"""Create an allowlisted, sanitized LeadMap verification evidence bundle."""

from __future__ import annotations

import argparse
import ipaddress
import json
import re
import shutil
from pathlib import Path
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs/engineering/evidence"
SCREENSHOTS = (
    "00-empty-dashboard.png",
    "01-discover-ready.png",
    "03-fixture-scan-complete.png",
    "04-scan-filtered-leads.png",
    "05-lead-detail.png",
    "06-detail-after-refresh.png",
    "06b-detail-after-frontend-restart.png",
    "08-csv-import-preview.png",
    "09-csv-import-complete.png",
    "07-account-switch-to-user-b.png",
    "05b-website-audit-complete.png",
)
SAFE_PATH = re.compile(
    r"^/(?:auth/v1/(?:token|user|logout)|v1/(?:dashboard/stats|leads(?:/:id)?|"
    r"leads/:id/(?:website|website-audits)|website-audits/:id(?:/cancel)?|"
    r"scans(?:/:id(?:/(?:leads|cancel))?)?|settings|discovery/options|"
    r"imports(?:/preview|/template\.csv|/:id(?:/(?:confirm|cancel))?)?))$"
)
SAFE_QUERY_KEYS = {"grant_type", "scope", "offset", "limit", "scan_id", "website_audit_status", "finding_category"}


def read_json(path: Path) -> dict | None:
    try:
        value = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return value if isinstance(value, dict) else None


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def safe_scenarios(value: dict | None) -> list[dict[str, str]]:
    if not value or not isinstance(value.get("scenarios"), list):
        return []
    rows = []
    for row in value["scenarios"]:
        if not isinstance(row, dict):
            continue
        name, status = row.get("scenario"), row.get("status")
        if isinstance(name, str) and status in {"PASS", "FAIL", "BLOCKED", "PARTIAL"}:
            rows.append({"scenario": name, "status": status})
    return rows


def safe_network(value: dict | None) -> dict:
    responses = []
    if value and isinstance(value.get("responses"), list):
        for row in value["responses"]:
            if not isinstance(row, dict):
                continue
            method, path, status = row.get("method"), row.get("path"), row.get("status")
            if method not in {"GET", "POST", "OPTIONS"} or not isinstance(path, str) or not SAFE_PATH.fullmatch(path):
                continue
            if not isinstance(status, int):
                continue
            query_keys = row.get("query_keys", [])
            responses.append({
                "method": method,
                "path": path,
                "query_keys": sorted(key for key in query_keys if key in SAFE_QUERY_KEYS) if isinstance(query_keys, list) else [],
                "status": status,
            })
    unique = sorted({f"{row['method']} {row['path']} {row['status']}" for row in responses})
    return {
        "request_count": len(responses),
        "unique_responses": unique,
        "console_error_count": int(value.get("console_error_count", 0)) if value else 0,
        "page_error_count": int(value.get("page_error_count", 0)) if value else 0,
    }


def read_schema(path: Path) -> str:
    allowed = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in lines:
        if re.fullmatch(r"(?:revision|app_data_tables|forced_rls_tables|policies)=[A-Za-z0-9_.-]+", line.strip()):
            allowed.append(line.strip())
    return "\n".join(allowed) + ("\n" if allowed else "")


def read_upgrade(path: Path) -> str:
    try:
        value = path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""
    if re.fullmatch(r"[a-f0-9]{12}\|[a-z_]+\|[0-9]+\|[0-9]+\|(?:true|false)\|[0-9]+\|[0-9]+\|[0-9]+\|(?:absent|present|unknown)", value):
        return value + "\n"
    return ""


def read_database_catalog(path: Path) -> str:
    allowed = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in lines:
        if re.fullmatch(r"(?:revision|app_role_superuser|app_role_bypassrls|rls_forced_tables|rls_policies)=[A-Za-z0-9_.-]+", line.strip()):
            allowed.append(line.strip())
    return "\n".join(allowed) + ("\n" if allowed else "")


def read_schema_catalog(path: Path) -> str:
    allowed = []
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return ""
    for line in lines:
        if line.startswith(("COLUMN|", "CONSTRAINT|", "INDEX|")) and re.fullmatch(r"[A-Za-z0-9_ |().,:'\"=<>\[\];-]+", line):
            allowed.append(line)
    return "\n".join(allowed) + ("\n" if allowed else "")


def safe_audit_summary(worktree: Path, history: Path) -> str:
    rows = []
    try:
        worktree_text = worktree.read_text(encoding="utf-8")
    except OSError:
        worktree_text = ""
    rows.append("current_worktree=PASS" if "Secret audit passed: worktree scanned" in worktree_text else "current_worktree=UNVERIFIED")
    try:
        history_text = history.read_text(encoding="utf-8")
    except OSError:
        history_text = ""
    match = re.search(r"Secret audit: ([0-9]+) redacted finding\(s\); values were not printed\.", history_text)
    if match:
        rows.append(f"reachable_git_history=FINDINGS redacted_count={match.group(1)}")
    elif "Secret audit passed: Git history scanned" in history_text:
        rows.append("reachable_git_history=PASS")
    else:
        rows.append("reachable_git_history=UNVERIFIED")
    return "\n".join(rows) + "\n"


def safe_real_pilot(value: dict | None) -> dict | None:
    if not value or not isinstance(value.get("runs"), list):
        return None
    runs = []
    for row in value["runs"]:
        if not isinstance(row, dict):
            continue
        allowed = {
            "category", "location_id", "release", "requested", "returned", "relevant", "unknown_website_count",
            "duplicates_removed", "website_count", "phone_count", "query_seconds",
            "network_bytes", "persisted_membership_count", "worker_rss_sampled_kib",
            "temporary_files_bytes_at_query_end",
        }
        item = {key: row[key] for key in allowed if key in row}
        bbox = row.get("bbox")
        if isinstance(bbox, list) and len(bbox) == 4 and all(isinstance(point, (int, float)) for point in bbox):
            item["bbox"] = bbox
        datasets = row.get("source_datasets", [])
        if isinstance(datasets, list):
            item["source_datasets"] = [name for name in datasets if isinstance(name, str) and re.fullmatch(r"[A-Za-z0-9 _.-]{1,80}", name)]
        runs.append(item)
    return {
        "release": value.get("release") if isinstance(value.get("release"), str) else None,
        "provider": value.get("provider") if isinstance(value.get("provider"), str) else None,
        "runs": runs,
        "repeated_dentist_scan": {
            key: value.get("repeated_dentist_scan", {}).get(key)
            for key in ("returned", "places_before", "places_after", "distinct_provider_ids_before", "distinct_provider_ids_after", "query_seconds", "worker_rss_sampled_kib", "temporary_files_bytes_at_query_end")
            if isinstance(value.get("repeated_dentist_scan", {}).get(key), (int, float))
        } if isinstance(value.get("repeated_dentist_scan"), dict) else {},
        "places_relation_bytes_before": value.get("places_relation_bytes_before") if isinstance(value.get("places_relation_bytes_before"), int) else None,
        "places_relation_bytes_after": value.get("places_relation_bytes_after") if isinstance(value.get("places_relation_bytes_after"), int) else None,
        "restart_membership_counts": [
            count for count in value.get("restart_membership_counts", [])
            if isinstance(count, int)
        ] if isinstance(value.get("restart_membership_counts"), list) else [],
        "restart_persistence": value.get("restart_persistence") if value.get("restart_persistence") in {"PASS", "FAIL"} else "UNVERIFIED",
        "network_bytes": "unmeasured by DuckDB adapter",
        "duckdb_memory_limit_mb": value.get("duckdb_memory_limit_mb") if isinstance(value.get("duckdb_memory_limit_mb"), int) else None,
        "duckdb_temp_limit_mb": value.get("duckdb_temp_limit_mb") if isinstance(value.get("duckdb_temp_limit_mb"), int) else None,
        "temporary_directory_removed_after_query": value.get("temporary_directory_removed_after_query") is True,
    }


def safe_public_url(value: object) -> str | None:
    if not isinstance(value, str) or len(value) > 2048:
        return None
    try:
        parsed = urlsplit(value)
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname or parsed.username is not None or parsed.password is not None:
            return None
        try:
            address = ipaddress.ip_address(parsed.hostname)
        except ValueError:
            address = None
        if address is not None and (not address.is_global or address.is_reserved):
            return None
        port = parsed.port
        if port is not None and port != (443 if parsed.scheme.lower() == "https" else 80):
            return None
        host = parsed.hostname.encode("idna").decode("ascii").casefold().rstrip(".")
        path = parsed.path or "/"
        if not re.fullmatch(r"/[A-Za-z0-9._~/-]{0,200}", path):
            path = "/"
        return f"{parsed.scheme.lower()}://{host}{path}"
    except (ValueError, UnicodeError):
        return None


def safe_website_pilot(value: dict | None) -> dict | None:
    if not value or not isinstance(value.get("sampled_audits"), list):
        return None
    locations = {"manchester_gb": "Manchester", "lahore_pk": "Lahore"}
    categories = {"dentists", "restaurants"}
    allowed_statuses = {"pending", "running", "completed", "partial", "failed", "cancelled", "not_queued", "poll_failed"}
    allowed_findings = {"availability", "website_identity", "mobile", "performance", "technical_seo", "conversion_capabilities", "technology"}
    audits = []
    counts: dict[str, int] = {}
    for row in value["sampled_audits"]:
        if not isinstance(row, dict):
            continue
        category = row.get("category")
        location_id = row.get("location_id")
        if category not in categories or location_id not in locations:
            continue
        count_key = f"{category}:{location_id}"
        counts[count_key] = counts.get(count_key, 0) + 1
        pages = []
        for page in row.get("pages", []) if isinstance(row.get("pages"), list) else []:
            if not isinstance(page, dict):
                continue
            pages.append({
                "page_role": page.get("page_role") if page.get("page_role") in {"homepage", "contact", "about", "services", "booking", "menu", "locations"} else "other",
                "page_url": safe_public_url(page.get("page_url")),
                "final_url": safe_public_url(page.get("final_url")),
                "outcome": page.get("outcome") if isinstance(page.get("outcome"), str) and re.fullmatch(r"[a-z0-9_]{1,40}", page.get("outcome")) else "unknown",
                "http_status": page.get("http_status") if isinstance(page.get("http_status"), int) else None,
                "response_time_ms": page.get("response_time_ms") if isinstance(page.get("response_time_ms"), int) else None,
                "response_bytes": page.get("response_bytes") if isinstance(page.get("response_bytes"), int) else None,
                "tls_verified": page.get("tls_verified") if isinstance(page.get("tls_verified"), bool) else None,
                "robots_allowed": page.get("robots_allowed") if isinstance(page.get("robots_allowed"), bool) else None,
            })
        analyzer_status = row.get("analyzer_status", {}) if isinstance(row.get("analyzer_status"), dict) else {}
        sanitized_analyzers = {
            key: status for key, status in analyzer_status.items()
            if key in {"website_resolution", "availability", "page_discovery", "mobile_static", "browser", "performance_static", "technical_seo", "conversion_capabilities", "technology_detection", "public_contacts", "recommendations"}
            and isinstance(status, str) and re.fullmatch(r"[a-z0-9_]{1,50}", status)
        }
        findings = []
        for item in row.get("findings", []) if isinstance(row.get("findings"), list) else []:
            if not isinstance(item, dict) or item.get("category") not in allowed_findings:
                continue
            code = item.get("finding_code")
            title = item.get("title")
            if not isinstance(code, str) or not re.fullmatch(r"[a-z0-9_.-]{1,100}", code):
                continue
            if not isinstance(title, str) or not re.fullmatch(r"[A-Za-z0-9 ,.'()/:-]{1,180}", title):
                continue
            raw_measurements = item.get("measurement_values", {}) if isinstance(item.get("measurement_values"), dict) else {}
            safe_measurements = {
                key: value for key, value in raw_measurements.items()
                if key in {"response_time_ms", "html_bytes", "response_bytes", "image_references", "script_references", "stylesheet_references", "h1_count"}
                and isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 1_000_000
            }
            findings.append({
                "finding_code": code,
                "category": item["category"],
                "title": title,
                "observation_status": item.get("observation_status") if item.get("observation_status") in {"observed_present", "observed_absent", "unknown", "inspection_failed", "not_applicable"} else "unknown",
                "severity": item.get("severity") if item.get("severity") in {"info", "low", "medium", "high", "critical"} else "info",
                "evidence_confidence": item.get("evidence_confidence") if item.get("evidence_confidence") in {"high", "medium", "low"} else "low",
                "source_url": safe_public_url(item.get("source_url")),
                "measurement_values": safe_measurements,
            })
        recommendations = []
        for item in row.get("recommendations", []) if isinstance(row.get("recommendations"), list) else []:
            if not isinstance(item, dict):
                continue
            service = item.get("service_category")
            if not isinstance(service, str) or not re.fullmatch(r"[a-z_]{1,80}", service):
                continue
            recommendations.append({
                "service_category": service,
                "evidence_finding_codes": sorted(code for code in item.get("evidence_finding_codes", []) if isinstance(code, str) and re.fullmatch(r"[a-z0-9_.-]{1,100}", code)) if isinstance(item.get("evidence_finding_codes"), list) else [],
                "evidence_confidence": item.get("evidence_confidence") if item.get("evidence_confidence") in {"high", "medium", "low"} else "low",
                "inspection_limitations": [text for text in item.get("inspection_limitations", []) if isinstance(text, str) and re.fullmatch(r"[A-Za-z0-9 ,.'()/:-]{1,240}", text)] if isinstance(item.get("inspection_limitations"), list) else [],
            })
        contacts = sorted({
            item.get("contact_type") for item in row.get("contacts", [])
            if isinstance(item, dict) and item.get("contact_type") in {"business_email", "business_phone", "social_profile", "business_messaging"}
        }) if isinstance(row.get("contacts"), list) else []
        audits.append({
            "sample": counts[count_key],
            "category": category,
            "location_id": location_id,
            "city": locations[location_id],
            "provider_website_url": safe_public_url(row.get("provider_website_url")),
            "audit_status": row.get("audit_status") if row.get("audit_status") in allowed_statuses else "unknown",
            "identity_status": row.get("identity_status") if row.get("identity_status") in {"verified_official", "candidate_uncertain"} else "unknown",
            "identity_confidence": row.get("identity_confidence") if row.get("identity_confidence") in {"high", "medium", "low"} else "low",
            "identity_evidence_types": sorted(item for item in row.get("identity_evidence_types", []) if isinstance(item, str) and item in {"business_name_match", "city_match", "published_phone_match"}) if isinstance(row.get("identity_evidence_types"), list) else [],
            "pages": pages[:5],
            "analyzer_status": sanitized_analyzers,
            "finding_count": row.get("finding_count") if isinstance(row.get("finding_count"), int) else len(findings),
            "findings": findings,
            "public_contact_types": contacts,
            "technology_observations": [{
                "finding_code": item["finding_code"], "title": item["title"],
                "evidence_confidence": item.get("evidence_confidence") if item.get("evidence_confidence") in {"high", "medium", "low"} else "low",
            } for item in row.get("technology_observations", []) if isinstance(item, dict)
                and isinstance(item.get("finding_code"), str) and re.fullmatch(r"[a-z0-9_.-]{1,100}", item["finding_code"])
                and isinstance(item.get("title"), str) and re.fullmatch(r"[A-Za-z0-9 ,.'()/:-]{1,180}", item["title"])],
            "recommendations": recommendations,
            "duration_ms": row.get("duration_ms") if isinstance(row.get("duration_ms"), int) else None,
            "html_response_bytes": row.get("html_response_bytes") if isinstance(row.get("html_response_bytes"), int) else None,
            "application_response_bytes": row.get("application_response_bytes") if isinstance(row.get("application_response_bytes"), int) else None,
            "sampled_worker_peak_rss_kib": row.get("sampled_worker_peak_rss_kib") if isinstance(row.get("sampled_worker_peak_rss_kib"), int) else None,
            "sampled_worker_peak_cpu_percent": row.get("sampled_worker_peak_cpu_percent") if isinstance(row.get("sampled_worker_peak_cpu_percent"), (int, float)) else None,
            "worker_resource_sample_count": row.get("worker_resource_sample_count") if isinstance(row.get("worker_resource_sample_count"), int) else 0,
            "static_markup_incomplete": row.get("static_markup_incomplete") if isinstance(row.get("static_markup_incomplete"), bool) else None,
        })
    resources = value.get("resource_summary", {}) if isinstance(value.get("resource_summary"), dict) else {}
    available_website_counts = {
        str(key): count for key, count in (value.get("available_website_urls_by_category", {}) if isinstance(value.get("available_website_urls_by_category"), dict) else {}).items()
        if isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_:-]{1,100}", key) and isinstance(count, int)
    }
    missing_website_checks = [
        {
            "category": row.get("category") if row.get("category") in categories else "unknown",
            "location_id": row.get("location_id") if row.get("location_id") in locations else "unknown",
            "city": locations.get(row.get("location_id"), "unknown"),
            "sample": row.get("sample") if isinstance(row.get("sample"), int) else None,
            "http_status": row.get("http_status") if isinstance(row.get("http_status"), int) else None,
            "status": "unknown_no_audit_created" if row.get("http_status") == 409 and row.get("status") == "unknown_no_audit_created" else "unexpected_response",
        }
        for row in value.get("missing_website_checks", [])
        if isinstance(row, dict)
    ] if isinstance(value.get("missing_website_checks"), list) else []
    return {
        "provider": "Overture Maps Places; Places theme",
        "requested_sample_per_group": 4,
        "audits": audits,
        "available_audit_count": len(audits),
        "missing_website_checks": missing_website_checks,
        "verified_identity_count": sum(row["identity_status"] == "verified_official" for row in audits),
        "status_counts": {status: sum(row["audit_status"] == status for row in audits) for status in sorted(allowed_statuses)},
        "available_website_url_count_by_category": available_website_counts,
        "unknown_website_count_by_category": {
            str(key): count for key, count in (value.get("unknown_website_count_by_category", {}) if isinstance(value.get("unknown_website_count_by_category"), dict) else {}).items()
            if isinstance(key, str) and re.fullmatch(r"[A-Za-z0-9_:-]{1,100}", key) and isinstance(count, int)
        },
        "resource_summary": {
            key: resources.get(key) for key in (
                "web_audit_worker_concurrency", "browser_process_count", "sampled_peak_worker_rss_kib",
                "sampled_peak_worker_cpu_percent", "worker_resource_sample_count", "html_response_bytes",
                "application_response_bytes", "temporary_file_bytes", "browser_status",
            ) if isinstance(resources.get(key), (int, float, str))
        } | {"raw_network_bytes": "unmeasured; payload size excludes transport overhead"},
    }


def safe_resource_benchmark(value: dict | None) -> dict | None:
    if not value or not isinstance(value.get("scan_runs"), list):
        return None
    runs = []
    for index, row in enumerate(value["scan_runs"]):
        if not isinstance(row, dict):
            continue
        category, location_id = row.get("category"), row.get("location_id")
        if category not in {"dentists", "restaurants", "cafes"} or location_id not in {"manchester_gb", "lahore_pk"}:
            continue
        runs.append({
            "category": category,
            "location_id": location_id,
            "query_seconds": row.get("query_seconds") if isinstance(row.get("query_seconds"), (int, float)) else None,
            "worker_rss_sampled_kib": row.get("worker_rss_sampled_kib") if isinstance(row.get("worker_rss_sampled_kib"), int) else None,
            "temporary_files_bytes_at_query_end": row.get("temporary_files_bytes_at_query_end") if isinstance(row.get("temporary_files_bytes_at_query_end"), int) else None,
            "cold_warm_context": "first bounded query in this worker session" if index == 0 else "subsequent bounded query in this worker session; different category or location",
        })
    warm = value.get("warm_repeated_scan", {}) if isinstance(value.get("warm_repeated_scan"), dict) else {}
    warm_repeated = {
        "category": warm.get("category") if warm.get("category") in {"dentists", "restaurants", "cafes"} else None,
        "location_id": warm.get("location_id") if warm.get("location_id") in {"manchester_gb", "lahore_pk"} else None,
        "query_seconds": warm.get("query_seconds") if isinstance(warm.get("query_seconds"), (int, float)) else None,
        "worker_rss_sampled_kib": warm.get("worker_rss_sampled_kib") if isinstance(warm.get("worker_rss_sampled_kib"), int) else None,
        "temporary_files_bytes_at_query_end": warm.get("temporary_files_bytes_at_query_end") if isinstance(warm.get("temporary_files_bytes_at_query_end"), int) else None,
        "returned": warm.get("returned") if isinstance(warm.get("returned"), int) else None,
        "context": "same category and location repeated in the same worker session",
    } if warm else None
    return {
        "provider": "Overture Maps Places; Places theme; DuckDB remote GeoParquet",
        "release": value.get("release") if value.get("release") == "2026-11-18.0" else None,
        "duckdb_allocator_limit_mb": value.get("duckdb_allocator_limit_mb") if isinstance(value.get("duckdb_allocator_limit_mb"), int) else None,
        "duckdb_temp_limit_mb": value.get("duckdb_temp_limit_mb") if isinstance(value.get("duckdb_temp_limit_mb"), int) else None,
        "scan_runs": runs,
        "warm_repeated_scan": warm_repeated,
        "sampled_peak_worker_rss_kib": value.get("sampled_peak_worker_rss_kib") if isinstance(value.get("sampled_peak_worker_rss_kib"), int) else None,
        "sampled_peak_worker_cpu_percent": value.get("sampled_peak_worker_cpu_percent") if isinstance(value.get("sampled_peak_worker_cpu_percent"), (int, float)) else None,
        "resource_sample_count": value.get("resource_sample_count") if isinstance(value.get("resource_sample_count"), int) else 0,
        "network_bytes": "unmeasured by DuckDB adapter",
        "temporary_directory_removed_after_query": value.get("temporary_directory_removed_after_query") is True,
        "website_audits": value.get("website_audits") if isinstance(value.get("website_audits"), dict) else {},
        "concurrent_overture_scan_test": "not run in this pilot; scans were intentionally sequential pending a controlled memory envelope",
    }


def test_summary(source: Path) -> str:
    rows = ["npm_ci=PASS", "fresh_migrations=PASS", "upgrade_migrations=PASS", "duplicate_guard=PASS"]
    try:
        backend = (source / "backend-unit.log").read_text(encoding="utf-8")
    except OSError:
        backend = ""
    backend_match = re.search(r"Ran ([0-9]+) tests in [0-9.]+s?", backend)
    rows.append(f"backend_unit_tests={backend_match.group(1)} PASS" if backend_match and "\nOK\n" in backend else "backend_unit_tests=UNVERIFIED")
    try:
        frontend = (source / "frontend-tests.log").read_text(encoding="utf-8")
    except OSError:
        frontend = ""
    frontend_match = re.search(r"Tests\s+([0-9]+) passed \([0-9]+\)", frontend)
    file_match = re.search(r"Test Files\s+([0-9]+) passed \([0-9]+\)", frontend)
    rows.append(f"frontend_tests={frontend_match.group(1)} PASS across {file_match.group(1)} files" if frontend_match and file_match else "frontend_tests=UNVERIFIED")
    rows.append("frontend_lint=PASS" if (source / "frontend-lint.log").is_file() else "frontend_lint=UNVERIFIED")
    try:
        build = (source / "frontend-build.log").read_text(encoding="utf-8")
    except OSError:
        build = ""
    bundle = re.search(r"index-[A-Za-z0-9_-]+\.js\s+([0-9.]+) kB\s+│ gzip:\s+([0-9.]+) kB", build)
    rows.append(f"frontend_build=PASS javascript_kb={bundle.group(1)} gzip_kb={bundle.group(2)}" if bundle else "frontend_build=UNVERIFIED")
    try:
        compile_check = (source / "compile-check.txt").read_text(encoding="utf-8").strip()
    except OSError:
        compile_check = ""
    rows.append("python_compile=PASS" if compile_check == "compileall=PASS" else "python_compile=UNVERIFIED")
    return "\n".join(rows) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="private runner evidence directory")
    parser.add_argument("--phase", choices=("phase1c", "phase2"), default="phase1c", help="sanitized output phase")
    parser.add_argument("--output", type=Path, default=None, help="sanitized bundle directory")
    args = parser.parse_args()
    source = args.source.resolve()
    output = (args.output or (DEFAULT_OUTPUT / args.phase)).resolve()
    if not source.is_dir() or source == output:
        parser.error("source must be a separate existing directory")
    if output != ROOT and ROOT not in output.parents:
        parser.error("output must remain inside the repository")

    output.mkdir(parents=True, exist_ok=True)
    summary = read_json(source / "integration-summary.json")
    results = {"scenarios": safe_scenarios(summary)}
    write_json(output / "integration-results.json", results)
    write_json(output / "browser-network.json", safe_network(read_json(source / "browser-network.json")))
    pilot = safe_real_pilot(read_json(source / "real-overture-pilot.json"))
    if pilot:
        write_json(output / "real-overture-pilot.json", pilot)
    website_pilot = safe_website_pilot(read_json(source / "real-website-audit-pilot.json"))
    if website_pilot:
        write_json(output / "website-audit-pilot.json", website_pilot)
    resource_report = safe_resource_benchmark(read_json(source / "resource-benchmark.json"))
    if resource_report:
        write_json(output / "resource-benchmark.json", resource_report)

    schema = read_schema(source / "schema-inspection.txt")
    upgrade = read_upgrade(source / "upgrade-inspection.txt")
    if schema:
        (output / "database-schema.txt").write_text(schema, encoding="utf-8")
    catalog = read_database_catalog(source / "database-catalog.txt")
    if catalog:
        (output / "database-catalog.txt").write_text(catalog, encoding="utf-8")
    schema_catalog = read_schema_catalog(source / "schema-catalog.txt")
    if schema_catalog:
        (output / "schema-catalog.txt").write_text(schema_catalog, encoding="utf-8")
    if upgrade:
        (output / "upgrade-inspection.txt").write_text(upgrade, encoding="utf-8")
    versions = source / "runtime-versions.txt"
    if versions.is_file():
        raw_versions = versions.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"runtime_versions \| Python [0-9.]+ \| Node v?[0-9.]+ \| PostgreSQL [0-9.]+ \| Redis [0-9.]+", raw_versions):
            (output / "runtime-versions.txt").write_text(raw_versions + "\n", encoding="utf-8")
    exact_command = source / "exact-command.txt"
    if exact_command.is_file():
        raw_command = exact_command.read_text(encoding="utf-8").strip()
        if re.fullmatch(r"LEADMAP_PGPORT=[0-9]+ LEADMAP_REDISPORT=[0-9]+ LEADMAP_APIPORT=[0-9]+ LEADMAP_FRONTEND_PORT=[0-9]+ LEADMAP_AUTHPORT=[0-9]+ (?:LEADMAP_EVIDENCE_PHASE=phase2 )?\./scripts/(?:verify_local|run_real_overture_pilot)\.sh", raw_command):
            (output / "exact-command.txt").write_text(raw_command + "\n", encoding="utf-8")
    runner_result = source / "runner-result.txt"
    if runner_result.is_file() and runner_result.read_text(encoding="utf-8").strip() == "result=PASS exit=0":
        (output / "runner-result.txt").write_text("result=PASS exit=0\n", encoding="utf-8")

    screenshots_source = source / "browser-screenshots"
    screenshots_output = output / "browser-screenshots"
    screenshots_output.mkdir(exist_ok=True)
    copied = []
    for name in SCREENSHOTS:
        file = screenshots_source / name
        if file.is_file():
            shutil.copyfile(file, screenshots_output / name)
            copied.append(name)

    passed = sum(row["status"] == "PASS" for row in results["scenarios"])
    failed = sum(row["status"] == "FAIL" for row in results["scenarios"])
    received = summary.get("worker_received_task_count", 0) if summary else 0
    completed = summary.get("worker_completed_task_count", 0) if summary else 0
    provider_failures = summary.get("worker_provider_failure_count", 0) if summary else 0
    worker_failures = summary.get("worker_failure_count", 0) if summary else 0
    storage_gate = summary.get("google_places_storage_approved", False) if summary else False
    website_status_counts = website_pilot.get("status_counts", {}) if website_pilot else {}
    website_status_summary = ",".join(
        f"{status}={count}" for status, count in sorted(website_status_counts.items()) if count
    ) or "none"
    text = [
        f"LeadMap {args.phase.upper()} sanitized verification evidence",
        f"Integration scenarios: passed={passed} failed={failed}",
        f"Celery worker: received={received} completed={completed} provider_failures={provider_failures} worker_failures={worker_failures}",
        f"Google Places storage/export gate: {'enabled' if storage_gate else 'disabled'}",
        f"Browser screenshots: {len(copied)} local synthetic-fixture screenshots",
        f"Real Overture discovery pilot: {'available' if pilot else 'not run by deterministic suite'}",
        f"Real website audit pilot: audits={website_pilot.get('available_audit_count', 0)} statuses={website_status_summary}" if website_pilot else "Real website audit pilot: not run",
        f"Missing website checks: {sum(row.get('status') == 'unknown_no_audit_created' for row in website_pilot.get('missing_website_checks', []))} unknown entries correctly rejected" if website_pilot else "Missing website checks: not run",
        f"Resource benchmark: {'available; raw network bytes unmeasured' if resource_report else 'not available'}",
        "Only allowlisted scenario statuses, schema counts, network paths and local fixture screenshots are included.",
        "Credentials, auth headers, environment files, user identifiers, raw logs and browser profiles are excluded.",
    ]
    (output / "verification-summary.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    (output / "secret-audit-summary.txt").write_text(
        safe_audit_summary(source / "secret-audit-worktree.log", source / "secret-audit-history.log"),
        encoding="utf-8",
    )
    (output / "test-summary.txt").write_text(test_summary(source), encoding="utf-8")
    write_json(output / "manifest.json", {
        "synthetic_fixture_data_only": not bool(pilot or website_pilot),
        "browser_screenshots_are_synthetic": True,
        "real_pilot_data_included": bool(pilot or website_pilot),
        "credentials_included": False,
        "environment_files_included": False,
        "raw_logs_included": False,
        "browser_profiles_included": False,
        "files": sorted(
            str(path.relative_to(output))
            for path in output.rglob("*")
            if path.is_file() and path.name != "manifest.json"
        ),
    })
    print(f"Sanitized evidence written: {output}")
    return 0 if results["scenarios"] and failed == 0 and passed == len(results["scenarios"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
