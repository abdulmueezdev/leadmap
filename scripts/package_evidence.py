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
    "05c-robots-restriction.png",
    "05d-transient-error-retry.png",
    "05e-missing-website.png", "05f-partial-static.png", "05g-recommendation-evidence.png",
    "05h-audit-history.png", "05i-human-assessment.png", "05j-uncertain-association.png",
    "05k-qualified-lead.png", "05l-qualification-queue.png", "05m-user-attested-preserved.png",
)
PHASE4E_SCREENSHOTS = (
    "10-commercial-research-plan-and-proposal.png",
    "11-commercial-proposal-after-frontend-restart.png",
    "12-commercial-workspace-mobile.png",
)
PHASE_CHOICES = (
    "phase1c", "phase2", "phase2b", "phase2c", "phase3", "phase3e", "phase3f",
    "phase3g", "phase3h", "phase3i", "phase4a", "phase4b", "phase4c", "phase4d", "phase4e", "phase4f",
)
SAFE_PATH = re.compile(
    r"^/(?:auth/v1/(?:token|user|logout)|v1/(?:dashboard/stats|leads(?:/:id)?|"
    r"leads/:id/(?:website|website-audits)|website-audits/:id(?:/cancel|/recommendations/:id/assessment)?|"
    r"prospects(?:/:id(?:/(?:commercial-research|project-plans|proposals))?|/dashboard)?|"
    r"(?:project-plans|proposals)/:id(?:/(?:revisions|duplicate))?|commercial/pricing-preview|"
    r"qualification/(?:profiles(?:/:id(?:/(?:leads/:id|queue|batches))?)?|results/:id/services/[a-z_]+/reviews|batches/:id(?:/cancel)?)|"
    r"scans(?:/:id(?:/(?:leads|cancel))?)?|settings|discovery/options|"
    r"imports(?:/preview|/template\.csv|/:id(?:/(?:confirm|cancel))?)?))$"
)
SAFE_QUERY_KEYS = {"grant_type", "scope", "offset", "limit", "scan_id", "website_audit_status", "finding_category", "service", "status"}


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
            item = {"scenario": name, "status": status}
            reason = row.get("reason")
            if status == "FAIL" and reason == "overture_pilot_scan_failed:provider_timeout":
                item["failure_code"] = "provider_timeout_after_bounded_retry"
            rows.append(item)
    return rows


def safe_network(value: dict | None) -> dict:
    responses = []
    if value and isinstance(value.get("responses"), list):
        for row in value["responses"]:
            if not isinstance(row, dict):
                continue
            method, path, status = row.get("method"), row.get("path"), row.get("status")
            if method not in {"GET", "POST", "PUT", "PATCH", "OPTIONS"} or not isinstance(path, str) or not SAFE_PATH.fullmatch(path):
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
    http_errors = value.get("http_errors", []) if value else []
    console_errors = value.get("console_errors", []) if value else []
    console_errors = console_errors if isinstance(console_errors, list) else []
    reported_console_error_count = (
        int(value.get("console_error_count", 0))
        if value and isinstance(value.get("console_error_count", 0), int)
        else 0
    )
    expected_validation_errors = [
        row for row in http_errors if isinstance(row, dict)
        and row.get("method") == "POST" and row.get("path") == "/v1/commercial/pricing-preview"
        and row.get("status") == 422
    ] if isinstance(http_errors, list) else []
    expected_validation_console_errors = [
        row for row in console_errors if isinstance(row, dict)
        and row.get("message") == "Failed to load resource"
        and row.get("path") == "/v1/commercial/pricing-preview"
    ]
    unexpected_console_error_count = max(
        len(console_errors) - len(expected_validation_console_errors),
        reported_console_error_count - len(expected_validation_console_errors),
        0,
    )
    if reported_console_error_count != len(console_errors):
        unexpected_console_error_count = max(
            unexpected_console_error_count, abs(reported_console_error_count - len(console_errors)),
        )
    failed_requests = value.get("failed_requests", []) if value else []
    failed_requests = failed_requests if isinstance(failed_requests, list) else []
    logout_diagnostics = value.get("logout_diagnostics", []) if value else []
    logout_diagnostics = logout_diagnostics if isinstance(logout_diagnostics, list) else []
    logout_loading_failure = (
        logout_diagnostics[0].get("loading_failure", {})
        if len(logout_diagnostics) == 1 and isinstance(logout_diagnostics[0], dict)
        else {}
    )
    logout_loading_failure = logout_loading_failure if isinstance(logout_loading_failure, dict) else {}
    completed_logout_response_count = sum(
        1 for row in value.get("responses", []) if isinstance(row, dict)
        and row.get("method") == "POST" and row.get("path") == "/auth/v1/logout" and row.get("status") == 204
    ) if value and isinstance(value.get("responses"), list) else 0
    post_response_logout_abort = (
        len(failed_requests) == 1
        and isinstance(failed_requests[0], dict)
        and failed_requests[0].get("method") == "POST"
        and failed_requests[0].get("source") == "auth"
        and failed_requests[0].get("path") == "/auth/v1/logout"
        and failed_requests[0].get("reason") == "net::ERR_ABORTED"
        and failed_requests[0].get("response_status") == 204
        and completed_logout_response_count == 1
        and len(logout_diagnostics) == 1
        and isinstance(logout_diagnostics[0], dict)
        and logout_diagnostics[0].get("path") == "/auth/v1/logout"
        and logout_diagnostics[0].get("response_status") == 204
        and logout_loading_failure.get("canceled") is True
    )
    verified_logout_abort_count = 1 if post_response_logout_abort else 0
    return {
        "request_count": len(responses),
        "unique_responses": unique,
        "console_error_count": reported_console_error_count,
        "expected_pricing_validation_console_error_count": len(expected_validation_console_errors),
        "unexpected_console_error_count": unexpected_console_error_count,
        "page_error_count": int(value.get("page_error_count", 0)) if value else 0,
        "failed_request_count": len(failed_requests),
        "verified_post_response_logout_abort_count": verified_logout_abort_count,
        "unexpected_failed_request_count": len(failed_requests) - verified_logout_abort_count,
        "successful_logout_response_count": completed_logout_response_count,
        "unexpected_http_error_count": len(http_errors) - len(expected_validation_errors) if isinstance(http_errors, list) else 0,
        "expected_pricing_validation_error_count": len(expected_validation_errors),
        "responsive_route_checks": value.get("responsive_route_checks") if value and isinstance(value.get("responsive_route_checks"), int) else 0,
        "auth_viewport_checks": value.get("auth_viewport_checks") if value and isinstance(value.get("auth_viewport_checks"), int) else 0,
        "mobile_navigation_keyboard_check": value.get("mobile_navigation_keyboard_check") is True if value else False,
    }


def safe_initial_route(value: dict | None) -> dict | None:
    if not value or not isinstance(value.get("assets"), list):
        return None
    assets = []
    for row in value["assets"]:
        if not isinstance(row, dict):
            continue
        path, asset_type = row.get("path"), row.get("type")
        if not isinstance(path, str) or not re.fullmatch(r"/assets/[A-Za-z0-9_-]+\.(?:js|css)", path):
            continue
        if asset_type not in {"javascript", "stylesheet"}:
            continue
        assets.append({
            "path": path,
            "type": asset_type,
            "transfer_bytes": row.get("transfer_bytes") if isinstance(row.get("transfer_bytes"), int) else 0,
            "encoded_body_bytes": row.get("encoded_body_bytes") if isinstance(row.get("encoded_body_bytes"), int) else 0,
        })
    return {
        "scope": "browser resources loaded through the initial authenticated dashboard",
        "javascript_requests": sum(1 for row in assets if row["type"] == "javascript"),
        "stylesheet_requests": sum(1 for row in assets if row["type"] == "stylesheet"),
        "transfer_bytes": sum(row["transfer_bytes"] for row in assets),
        "encoded_body_bytes": sum(row["encoded_body_bytes"] for row in assets),
        "assets": assets,
        "discovery_route_additional_javascript_chunks": value.get("discovery_route_additional_javascript_chunks")
        if isinstance(value.get("discovery_route_additional_javascript_chunks"), int) else None,
    }


def safe_worker_timing(value: dict | None) -> dict | None:
    if not value or value.get("fixture") != "synthetic integration fixture":
        return None
    repetitions = value.get("overlap_repetitions")
    start = value.get("scan_start_wait_ms")
    overlap = value.get("persisted_overlap_ms")
    normal_visibility = value.get("normal_worker_visibility_timeout_seconds")
    redelivery_visibility = value.get("redelivery_test_visibility_timeout_seconds")
    if not isinstance(repetitions, int) or not isinstance(start, dict) or not isinstance(overlap, dict):
        return None
    if not isinstance(normal_visibility, int) or not isinstance(redelivery_visibility, int):
        return None
    safe_times = {}
    for name, record in (("scan_submit_to_persisted_start_ms", start), ("persisted_overlap_ms", overlap)):
        if all(isinstance(record.get(key), (int, float)) and not isinstance(record.get(key), bool)
               for key in ("min", "max")):
            safe_times[name] = {key: round(record[key], 1) for key in ("min", "max")}
    if len(safe_times) != 2:
        return None
    return {
        "fixture_only": True,
        "repetitions": repetitions,
        "measurements": safe_times,
        "visibility_timeout_seconds": {
            "normal_integration_worker": normal_visibility,
            "explicit_redelivery_cases": redelivery_visibility,
        },
        "audit_admission": "serial; three competing submissions were backpressured",
        "start_wait_scope": "Client submission through observation of persisted worker start; this does not isolate broker, scheduling, database, or polling delay.",
        "historical_root_cause": "The former five-second integration setting was shorter than an observed 11.44-second audit task, allowing Redis to redeliver active audits and occupy both worker slots. Ordinary runs now use a 1,800-second visibility window; the 20-second setting is restricted to explicit recovery tests.",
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
        "repeated_plumber_scan": {
            key: value.get("repeated_plumber_scan", {}).get(key)
            for key in ("returned", "places_before", "places_after", "distinct_provider_ids_before", "distinct_provider_ids_after", "query_seconds", "worker_rss_sampled_kib", "temporary_files_bytes_at_query_end")
            if isinstance(value.get("repeated_plumber_scan", {}).get(key), (int, float))
        } if isinstance(value.get("repeated_plumber_scan"), dict) else {},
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


def safe_accuracy_sample(value: dict | None) -> dict | None:
    """Retain categorical decisions and source paths, never site/contact values."""
    if not value or not isinstance(value.get("decisions"), list):
        return None
    allowed_classes = {"positive", "negative", "unknown"}
    allowed_outcomes = {"TP", "FP", "TN", "FN", "ambiguous"}
    decisions = []
    safe_text = re.compile(r"[A-Za-z0-9 ,.'()/=:_\[\]-]{1,500}")
    for row in value["decisions"]:
        if not isinstance(row, dict):
            continue
        source_pages = [safe_public_url(url) for url in row.get("source_pages", []) if isinstance(url, str)] if isinstance(row.get("source_pages"), list) else []
        manual = row.get("manual_observation", "")
        limitations = row.get("limitations", "")
        if not isinstance(manual, str) or not safe_text.fullmatch(manual) or "@" in manual:
            manual = "manual observation redacted"
        if not isinstance(limitations, str) or not safe_text.fullmatch(limitations) or "@" in limitations:
            limitations = "limitation text redacted"
        code = row.get("automated_finding")
        if not isinstance(code, str) or not re.fullmatch(r"[a-z0-9_.-]{1,100}", code):
            code = "unknown"
        expected = row.get("expected_classification") if row.get("expected_classification") in allowed_classes else "unknown"
        actual = row.get("actual_classification") if row.get("actual_classification") in allowed_classes else "unknown"
        result = row.get("outcome") if row.get("outcome") in allowed_outcomes else "ambiguous"
        decisions.append({
            "decision_id": f"D{len(decisions)+1:03d}",
            "audit_label": row.get("audit_label") if isinstance(row.get("audit_label"), str) and re.fullmatch(r"A[0-9]{2}", row.get("audit_label")) else "unknown",
            "analyzer": row.get("analyzer") if isinstance(row.get("analyzer"), str) and re.fullmatch(r"[a-z0-9_]{1,80}", row.get("analyzer")) else "unknown",
            "automated_finding": code,
            "automated_classification": row.get("automated_classification") if row.get("automated_classification") in allowed_classes else "unknown",
            "manual_observation": manual,
            "expected_classification": expected,
            "actual_classification": actual,
            "outcome": result,
            "source_pages": [url for url in source_pages if url],
            "limitations": limitations,
        })
    raw_summary = value.get("accuracy_summary", {}) if isinstance(value.get("accuracy_summary"), dict) else {}
    count_keys = ("decisions_total", "manually_adjudicated", "ambiguous_or_unverifiable", "true_positive", "false_positive", "true_negative", "false_negative")
    summary = {key: raw_summary.get(key) if isinstance(raw_summary.get(key), int) else 0 for key in count_keys}
    for key in ("accuracy", "precision", "recall", "positive_material_opportunity_precision"):
        number = raw_summary.get(key)
        summary[key] = round(number, 4) if isinstance(number, (int, float)) and 0 <= number <= 1 else None
    category_metrics = {}
    raw_categories = raw_summary.get("category_metrics", {})
    if isinstance(raw_categories, dict):
        for category, metrics in raw_categories.items():
            if not isinstance(category, str) or not re.fullmatch(r"[a-z0-9_]{1,80}", category) or not isinstance(metrics, dict):
                continue
            category_metrics[category] = {
                "n": metrics.get("n") if isinstance(metrics.get("n"), int) else 0,
                "correct": metrics.get("correct") if isinstance(metrics.get("correct"), int) else 0,
                "accuracy": round(metrics["accuracy"], 4) if isinstance(metrics.get("accuracy"), (int, float)) and 0 <= metrics["accuracy"] <= 1 else None,
            }
    summary["category_metrics"] = category_metrics
    fetch_summary = value.get("fetch_summary", {}) if isinstance(value.get("fetch_summary"), dict) else {}
    return {
        "phase": "2B",
        "cohort": "phase2b_validation_completed_audits",
        "method": "Second-pass static review of recorded successful pages with strict SafeWebsiteClient; only categorical observations and query-free public URLs are retained.",
        "source_evidence": "docs/engineering/evidence/phase2b/website-audit-pilot.json",
        "created_at_utc": value.get("created_at_utc") if isinstance(value.get("created_at_utc"), str) and re.fullmatch(r"20[0-9]{2}-[0-9]{2}-[0-9]{2}T[^\s]{1,40}", value.get("created_at_utc")) else None,
        "eligible_completed_audits": value.get("eligible_completed_audits") if isinstance(value.get("eligible_completed_audits"), int) else None,
        "unique_pages_refetched": value.get("unique_pages_refetched") if isinstance(value.get("unique_pages_refetched"), int) else None,
        "fetch_summary": {key: fetch_summary.get(key) for key in ("fetched", "unavailable") if isinstance(fetch_summary.get(key), int)},
        "accuracy_summary": summary,
        "decisions": decisions,
        "privacy": {"html_bodies_included": False, "contact_values_included": False, "business_names_included": False, "provider_ids_included": False, "audit_ids_included": False, "query_strings_included": False},
    }


def safe_website_pilot(value: dict | None) -> dict | None:
    if not value or not isinstance(value.get("sampled_audits"), list):
        return None
    locations = {"manchester_gb": "Manchester", "lahore_pk": "Lahore"}
    categories = {"dentists", "restaurants", "plumbers", "roofers"}
    allowed_statuses = {"pending", "running", "completed", "partial", "failed", "cancelled", "not_queued", "poll_failed"}
    allowed_findings = {"availability", "website_identity", "mobile", "performance", "technical_seo", "conversion_capabilities", "technology"}

    def safe_redirects(items: object) -> list[dict]:
        if not isinstance(items, list):
            return []
        result = []
        for item in items:
            if not isinstance(item, dict):
                continue
            result.append({
                "from_url": safe_public_url(item.get("from_url")),
                "to_url": safe_public_url(item.get("to_url")),
                "status_code": item.get("status_code") if isinstance(item.get("status_code"), int) else None,
                "kind": item.get("kind") if item.get("kind") in {"permanent", "temporary"} else "unknown",
            })
        return result

    def safe_resolutions(items: object) -> list[dict]:
        if not isinstance(items, list):
            return []
        result = []
        for item in items:
            if not isinstance(item, dict):
                continue
            families = item.get("address_families", [])
            result.append({
                "outcome": item.get("outcome") if item.get("outcome") in {"validated_public", "failed"} else "unknown",
                "address_classification": item.get("address_classification") if item.get("address_classification") in {"resolution_failed", "contains_non_public_address"} else None,
                "resolved_address_count": item.get("resolved_address_count") if isinstance(item.get("resolved_address_count"), int) else None,
                "address_families": sorted(family for family in families if family in {"IPv4", "IPv6"}) if isinstance(families, list) else [],
                "error_code": item.get("error_code") if isinstance(item.get("error_code"), str) and re.fullmatch(r"[a-z0-9_]{1,50}", item.get("error_code")) else None,
            })
        return result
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
            if key in {"website_resolution", "identity_analysis", "availability", "page_discovery", "mobile_static", "browser", "performance_static", "technical_seo", "conversion_capabilities", "technology_detection", "public_contacts", "recommendations", "static_scope_assessment", "supported_static_pipeline", "pipeline_stage"}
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
            "queue_http_status": row.get("queue_http_status") if isinstance(row.get("queue_http_status"), int) and 100 <= row.get("queue_http_status") <= 599 else None,
            "error_code": row.get("error_code") if isinstance(row.get("error_code"), str) and re.fullmatch(r"[a-z0-9_]{1,50}", row.get("error_code")) else None,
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
    preflight_results = []
    for row in value.get("preflight_results", []) if isinstance(value.get("preflight_results"), list) else []:
        if not isinstance(row, dict) or row.get("category") not in categories or row.get("location_id") not in locations:
            continue
        preflight_results.append({
            "category": row["category"],
            "location_id": row["location_id"],
            "provider_website_url": safe_public_url(row.get("provider_website_url")),
            "preflight_final_url": safe_public_url(row.get("preflight_final_url")),
            "preflight_status": row.get("preflight_status") if row.get("preflight_status") in {"eligible", "ineligible", "excluded_original_cohort", "duplicate_host", "duplicate_final_host"} else "unknown",
            "preflight_error_code": row.get("preflight_error_code") if isinstance(row.get("preflight_error_code"), str) and re.fullmatch(r"[a-z0-9_]{1,50}", row.get("preflight_error_code")) else None,
            "preflight_stage": row.get("preflight_stage") if isinstance(row.get("preflight_stage"), str) and re.fullmatch(r"[a-z0-9_]{1,50}", row.get("preflight_stage")) else None,
            "preflight_http_status": row.get("preflight_http_status") if isinstance(row.get("preflight_http_status"), int) else None,
            "preflight_robots_status": row.get("preflight_robots_status") if isinstance(row.get("preflight_robots_status"), int) else None,
            "preflight_robots_policy": row.get("preflight_robots_policy") if isinstance(row.get("preflight_robots_policy"), str) and re.fullmatch(r"[a-z0-9_]{1,40}", row.get("preflight_robots_policy")) else None,
            "preflight_tls_verified": row.get("preflight_tls_verified") if isinstance(row.get("preflight_tls_verified"), bool) else None,
            "preflight_response_bytes": row.get("preflight_response_bytes") if isinstance(row.get("preflight_response_bytes"), int) else None,
            "preflight_redirects": safe_redirects(row.get("preflight_redirects")),
            "preflight_robots_redirects": safe_redirects(row.get("preflight_robots_redirects")),
            "preflight_dns_resolutions": safe_resolutions(row.get("preflight_dns_resolutions")),
        })
    resources = value.get("resource_summary", {}) if isinstance(value.get("resource_summary"), dict) else {}
    concurrency = value.get("concurrency_check", {}) if isinstance(value.get("concurrency_check"), dict) else {}
    concurrency_safe = {
        "overture_scan_category": concurrency.get("overture_scan_category") if concurrency.get("overture_scan_category") in categories else None,
        "overture_scan_location_id": concurrency.get("overture_scan_location_id") if concurrency.get("overture_scan_location_id") in locations else None,
        "scan_status": concurrency.get("scan_status") if concurrency.get("scan_status") in {"completed", "partial", "failed", "cancelled"} else "unknown",
        "website_audit_category": concurrency.get("website_audit_category") if concurrency.get("website_audit_category") in categories else None,
        "website_audit_location_id": concurrency.get("website_audit_location_id") if concurrency.get("website_audit_location_id") in locations else None,
        "website_audit_status": concurrency.get("website_audit_status") if concurrency.get("website_audit_status") in allowed_statuses else "unknown",
        "overlap_seconds": concurrency.get("overlap_seconds") if isinstance(concurrency.get("overlap_seconds"), (int, float)) else None,
        "tasks_overlapped": concurrency.get("tasks_overlapped") if isinstance(concurrency.get("tasks_overlapped"), bool) else None,
        "worker_concurrency_limit": concurrency.get("worker_concurrency_limit") if isinstance(concurrency.get("worker_concurrency_limit"), int) else None,
        "sampled_worker_peak_rss_kib": concurrency.get("sampled_worker_peak_rss_kib") if isinstance(concurrency.get("sampled_worker_peak_rss_kib"), int) else None,
        "sampled_worker_peak_cpu_percent": concurrency.get("sampled_worker_peak_cpu_percent") if isinstance(concurrency.get("sampled_worker_peak_cpu_percent"), (int, float)) else None,
        "worker_resource_sample_count": concurrency.get("worker_resource_sample_count") if isinstance(concurrency.get("worker_resource_sample_count"), int) else 0,
        "redis_before": {
            key: concurrency.get("redis_before", {}).get(key)
            for key in ("used_memory_bytes", "database_key_count")
            if isinstance(concurrency.get("redis_before"), dict) and isinstance(concurrency["redis_before"].get(key), int)
        },
        "redis_after": {
            key: concurrency.get("redis_after", {}).get(key)
            for key in ("used_memory_bytes", "database_key_count")
            if isinstance(concurrency.get("redis_after"), dict) and isinstance(concurrency["redis_after"].get(key), int)
        },
        "scan_membership_count": concurrency.get("scan_membership_count") if isinstance(concurrency.get("scan_membership_count"), int) else None,
        "website_audit_persisted": concurrency.get("website_audit_persisted") if isinstance(concurrency.get("website_audit_persisted"), bool) else None,
    } if concurrency else None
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
        "cohort": value.get("cohort") if value.get("cohort") == "phase2b_validation" else "unknown",
        "selection_criteria": "Stable Overture ordering; fixed niche and location strata; original Phase 2 hosts excluded; eligibility determined only by safe DNS, robots, TLS, bounded HTML and distinct host before analyzers ran.",
        "preflight_candidate_count": value.get("preflight_candidate_count") if isinstance(value.get("preflight_candidate_count"), int) else len(preflight_results),
        "selected_eligible_count": value.get("selected_eligible_count") if isinstance(value.get("selected_eligible_count"), int) else None,
        "fixture_queue_drain": {
            "status": "drained" if isinstance(value.get("fixture_queue_drain"), dict) and value["fixture_queue_drain"].get("status") == "drained" else "unknown",
            "wait_seconds": value.get("fixture_queue_drain", {}).get("wait_seconds") if isinstance(value.get("fixture_queue_drain"), dict) and isinstance(value["fixture_queue_drain"].get("wait_seconds"), (int, float)) else None,
            "active_database_audits": 0 if isinstance(value.get("fixture_queue_drain"), dict) and value["fixture_queue_drain"].get("active_database_audits") == 0 else None,
            "redis_reservations": 0 if isinstance(value.get("fixture_queue_drain"), dict) and value["fixture_queue_drain"].get("redis_reservations") == 0 else None,
        },
        "preflight_results": preflight_results,
        "concurrency_check": concurrency_safe,
        "requested_sample_per_group": value.get("requested_sample_per_group") if isinstance(value.get("requested_sample_per_group"), int) else 4,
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
                "sampled_peak_worker_cpu_percent", "sampled_peak_api_rss_kib", "sampled_peak_api_cpu_percent",
                "worker_resource_sample_count", "html_response_bytes",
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
        if category not in {"dentists", "restaurants", "cafes", "plumbers", "roofers"} or location_id not in {"manchester_gb", "lahore_pk"}:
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
        "category": warm.get("category") if warm.get("category") in {"dentists", "restaurants", "cafes", "plumbers", "roofers"} else None,
        "location_id": warm.get("location_id") if warm.get("location_id") in {"manchester_gb", "lahore_pk"} else None,
        "query_seconds": warm.get("query_seconds") if isinstance(warm.get("query_seconds"), (int, float)) else None,
        "worker_rss_sampled_kib": warm.get("worker_rss_sampled_kib") if isinstance(warm.get("worker_rss_sampled_kib"), int) else None,
        "temporary_files_bytes_at_query_end": warm.get("temporary_files_bytes_at_query_end") if isinstance(warm.get("temporary_files_bytes_at_query_end"), int) else None,
        "returned": warm.get("returned") if isinstance(warm.get("returned"), int) else None,
        "context": "same category and location repeated in the same worker session",
    } if warm else None
    concurrency = value.get("concurrent_overture_scan_test", {}) if isinstance(value.get("concurrent_overture_scan_test"), dict) else {}
    concurrent_safe = {
        "scan_status": concurrency.get("scan_status") if concurrency.get("scan_status") in {"completed", "partial", "failed", "cancelled"} else "unknown",
        "website_audit_status": concurrency.get("website_audit_status") if concurrency.get("website_audit_status") in {"pending", "running", "completed", "partial", "failed", "cancelled", "not_queued", "poll_failed"} else "unknown",
        "overlap_seconds": concurrency.get("overlap_seconds") if isinstance(concurrency.get("overlap_seconds"), (int, float)) else None,
        "tasks_overlapped": concurrency.get("tasks_overlapped") if isinstance(concurrency.get("tasks_overlapped"), bool) else None,
        "worker_concurrency_limit": concurrency.get("worker_concurrency_limit") if isinstance(concurrency.get("worker_concurrency_limit"), int) else None,
        "sampled_worker_peak_rss_kib": concurrency.get("sampled_worker_peak_rss_kib") if isinstance(concurrency.get("sampled_worker_peak_rss_kib"), int) else None,
        "sampled_worker_peak_cpu_percent": concurrency.get("sampled_worker_peak_cpu_percent") if isinstance(concurrency.get("sampled_worker_peak_cpu_percent"), (int, float)) else None,
        "worker_resource_sample_count": concurrency.get("worker_resource_sample_count") if isinstance(concurrency.get("worker_resource_sample_count"), int) else 0,
        "redis_before": {
            key: concurrency.get("redis_before", {}).get(key)
            for key in ("used_memory_bytes", "database_key_count")
            if isinstance(concurrency.get("redis_before"), dict) and isinstance(concurrency["redis_before"].get(key), int)
        },
        "redis_after": {
            key: concurrency.get("redis_after", {}).get(key)
            for key in ("used_memory_bytes", "database_key_count")
            if isinstance(concurrency.get("redis_after"), dict) and isinstance(concurrency["redis_after"].get(key), int)
        },
        "scan_membership_count": concurrency.get("scan_membership_count") if isinstance(concurrency.get("scan_membership_count"), int) else None,
        "website_audit_persisted": concurrency.get("website_audit_persisted") if isinstance(concurrency.get("website_audit_persisted"), bool) else None,
    } if concurrency else None
    return {
        "provider": "Overture Maps Places; Places theme; DuckDB remote GeoParquet",
        "release": value.get("release") if value.get("release") == "2026-11-18.0" else None,
        "duckdb_allocator_limit_mb": value.get("duckdb_allocator_limit_mb") if isinstance(value.get("duckdb_allocator_limit_mb"), int) else None,
        "duckdb_temp_limit_mb": value.get("duckdb_temp_limit_mb") if isinstance(value.get("duckdb_temp_limit_mb"), int) else None,
        "scan_runs": runs,
        "provider_retry_events": [
            {
                "category": row.get("category") if row.get("category") in {"dentists", "restaurants", "cafes", "plumbers", "roofers"} else "unknown",
                "location_id": row.get("location_id") if row.get("location_id") in {"manchester_gb", "lahore_pk"} else "unknown",
                "failed_attempt_status": row.get("failed_attempt_status") if row.get("failed_attempt_status") in {"failed", "cancelled"} else "unknown",
                "failed_attempt": 1,
                "error_code": "provider_timeout",
                "retry_attempt": 2,
            }
            for row in value.get("provider_retry_events", [])
            if isinstance(row, dict) and row.get("error_code") == "provider_timeout"
        ] if isinstance(value.get("provider_retry_events"), list) else [],
        "failed_retry_attempts_persisted": value.get("failed_retry_attempts_persisted") if isinstance(value.get("failed_retry_attempts_persisted"), int) else None,
        "warm_repeated_scan": warm_repeated,
        "sampled_peak_worker_rss_kib": value.get("sampled_peak_worker_rss_kib") if isinstance(value.get("sampled_peak_worker_rss_kib"), int) else None,
        "sampled_peak_worker_cpu_percent": value.get("sampled_peak_worker_cpu_percent") if isinstance(value.get("sampled_peak_worker_cpu_percent"), (int, float)) else None,
        "resource_sample_count": value.get("resource_sample_count") if isinstance(value.get("resource_sample_count"), int) else 0,
        "network_bytes": "unmeasured by DuckDB adapter",
        "temporary_directory_removed_after_query": value.get("temporary_directory_removed_after_query") is True,
        "website_audits": value.get("website_audits") if isinstance(value.get("website_audits"), dict) else {},
        "concurrent_overture_scan_test": concurrent_safe,
    }


def safe_synthetic_regional_benchmark(value: dict | None) -> dict | None:
    """Keep only aggregate timing and fixture counts from the disposable index test."""
    if not value or value.get("fixture_only") is not True:
        return None
    integer_fields = (
        "synthetic_records_in_active_index", "requested_results", "returned_per_run",
        "suppressed_per_run", "duplicate_identities_per_run", "remote_overture_requests",
        "candidates_examined_per_run", "eligible_candidates_ranked_per_run",
        "cold_process_runs", "warm_process_runs",
    )
    safe = {key: value.get(key) for key in integer_fields if isinstance(value.get(key), int)}
    time_fields = (
        "cold_process_median_seconds", "cold_process_max_seconds",
        "cold_index_median_seconds", "cold_index_max_seconds",
        "warm_process_index_median_seconds", "warm_process_index_max_seconds",
        "warm_process_total_seconds",
    )
    safe.update({key: round(value[key], 5) for key in time_fields
                 if isinstance(value.get(key), (int, float)) and value[key] >= 0})
    if (safe.get("synthetic_records_in_active_index", 0) <= 0
            or safe.get("requested_results") != safe.get("returned_per_run")
            or safe.get("remote_overture_requests") != 0
            or safe.get("cold_process_runs") != 5
            or safe.get("warm_process_runs") != 5
            or value.get("ranking_before_result_limit") is not True
            or safe.get("candidates_examined_per_run") != safe.get("synthetic_records_in_active_index")
            or safe.get("eligible_candidates_ranked_per_run") != safe.get("synthetic_records_in_active_index") - safe.get("suppressed_per_run")):
        return None
    return {
        "fixture_only": True,
        **safe,
        "process_restart_per_cold_run": value.get("process_restart_per_cold_run") is True,
        "ranking_before_result_limit": value.get("ranking_before_result_limit") is True,
        "cache_cleared_per_run": value.get("cache_cleared_per_run") is True,
        "measurement_scope": "synthetic rows; service-aware search_many ranking before result cap; new Python process per cold run and one warm process for five runs; no HTTP, API, worker, or hardware cold-cache claim",
    }


def test_summary(source: Path) -> str:
    steps = source / "verified-steps.txt"
    completed = set(steps.read_text().splitlines()) if steps.is_file() else set()
    rows = [name + ("=PASS" if name + "=PASS" in completed else "=UNVERIFIED")
            for name in ("npm_ci", "fresh_migrations", "upgrade_migrations", "duplicate_guard")]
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
    rows.append("frontend_lint=PASS" if "frontend_lint=PASS" in completed else "frontend_lint=UNVERIFIED")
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
    parser.add_argument("--phase", choices=PHASE_CHOICES, default="phase1c", help="sanitized output phase")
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
    initial_route = safe_initial_route(read_json(source / "browser-initial-route.json"))
    if initial_route:
        write_json(output / "browser-initial-route.json", initial_route)
    worker_timing = safe_worker_timing(read_json(source / "phase4a-overlap-diagnostic.json"))
    if worker_timing:
        write_json(output / "worker-scheduling.json", worker_timing)
    pilot = safe_real_pilot(read_json(source / "real-overture-pilot.json"))
    if pilot:
        write_json(output / "real-overture-pilot.json", pilot)
    website_pilot = safe_website_pilot(read_json(source / "real-website-audit-pilot.json"))
    if website_pilot:
        write_json(output / "website-audit-pilot.json", website_pilot)
    retained_website_pilot = read_json(output / "website-audit-pilot.json")
    accuracy_sample = safe_accuracy_sample(read_json(output / "analyzer-accuracy-sample.json"))
    if accuracy_sample:
        write_json(output / "analyzer-accuracy-sample.json", accuracy_sample)
    resource_report = safe_resource_benchmark(read_json(source / "resource-benchmark.json"))
    if resource_report:
        write_json(output / "resource-benchmark.json", resource_report)
    synthetic_regional_benchmark = safe_synthetic_regional_benchmark(
        read_json(source / "synthetic-regional-benchmark.json"),
    )
    if synthetic_regional_benchmark:
        write_json(output / "synthetic-regional-benchmark.json", synthetic_regional_benchmark)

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
        if re.fullmatch(r"(?:OVERTURE_QUERY_TIMEOUT_SECONDS=[0-9]+(?:\.[0-9]+)? )?LEADMAP_PGPORT=[0-9]+ LEADMAP_REDISPORT=[0-9]+ LEADMAP_APIPORT=[0-9]+ LEADMAP_FRONTEND_PORT=[0-9]+ LEADMAP_AUTHPORT=[0-9]+ (?:LEADMAP_EVIDENCE_PHASE=phase(?:2|2b) )?\./scripts/(?:verify_local|run_real_overture_pilot)\.sh", raw_command):
            (output / "exact-command.txt").write_text(raw_command + "\n", encoding="utf-8")
    runner_result = source / "runner-result.txt"
    if runner_result.is_file() and runner_result.read_text(encoding="utf-8").strip() == "result=PASS exit=0":
        (output / "runner-result.txt").write_text("result=PASS exit=0\n", encoding="utf-8")

    screenshots_source = source / "browser-screenshots"
    screenshots_output = output / "browser-screenshots"
    screenshots_output.mkdir(exist_ok=True)
    copied = []
    screenshot_names = SCREENSHOTS + PHASE4E_SCREENSHOTS if args.phase in {"phase4e", "phase4f"} else SCREENSHOTS
    for name in screenshot_names:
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
        f"Real Overture discovery pilot: {'available in this run' if pilot else 'previous sanitized pilot retained; not run by this deterministic run' if (output / 'real-overture-pilot.json').is_file() else 'not run'}",
        f"Real website audit pilot: audits={website_pilot.get('available_audit_count', 0)} statuses={website_status_summary}" if website_pilot else "Real website audit pilot: previous sanitized pilot retained; not run by this deterministic run" if (output / "website-audit-pilot.json").is_file() else "Real website audit pilot: not run",
        f"Analyzer accuracy sample: {accuracy_sample.get('accuracy_summary', {}).get('manually_adjudicated', 0)} determinate decisions; ambiguous={accuracy_sample.get('accuracy_summary', {}).get('ambiguous_or_unverifiable', 0)}; separate direct replay, not run by this deterministic suite" if accuracy_sample else "Analyzer accuracy sample: not run",
        "Live Overture timeout recheck is separately documented; prior successful sanitized live pilot files are retained." if (output / "live-overture-recheck.txt").is_file() else "No separate live Overture recheck summary is present.",
        f"Missing website checks: {sum(row.get('status') == 'unknown_no_audit_created' for row in website_pilot.get('missing_website_checks', []))} unknown entries correctly rejected" if website_pilot else f"Missing website checks: {sum(row.get('status') == 'unknown_no_audit_created' for row in retained_website_pilot.get('missing_website_checks', []))} unknown entries in retained live pilot; not rerun by this deterministic suite" if retained_website_pilot else "Missing website checks: not run",
        f"Resource benchmark: {'available; raw network bytes unmeasured' if resource_report else 'previous sanitized live benchmark retained; raw network bytes unmeasured; not rerun by this deterministic suite' if (output / 'resource-benchmark.json').is_file() else 'not available'}",
        f"Synthetic local regional search: {synthetic_regional_benchmark.get('cold_process_runs')} cold processes and {synthetic_regional_benchmark.get('warm_process_runs')} warm runs completed; cold index median={synthetic_regional_benchmark.get('cold_index_median_seconds')}s; warm index median={synthetic_regional_benchmark.get('warm_process_index_median_seconds')}s; fixture only; no hardware cold-cache claim" if synthetic_regional_benchmark else "Synthetic local regional search benchmark: not available",
        "Only allowlisted scenario statuses, schema counts, network paths and local fixture screenshots are included.",
        "Credentials, auth headers, environment files, user identifiers, raw logs and browser profiles are excluded.",
    ]
    review_browser = source / "phase3d-review-browser.log"
    review_browser_text = review_browser.read_text(encoding="utf-8").strip() if review_browser.is_file() else ""
    review_browser_result = "PASS | offline review evidence, freeze, cohort separation, suppression gate, stale warning, manual labels, edit audit, local persistence, formula-safe export"
    if review_browser_text == review_browser_result:
        (output / "phase3d-review-browser.txt").write_text(review_browser_result + "\n", encoding="utf-8")
        text.append("Phase 3D offline owner-review browser flow: PASS; synthetic fixture only; no real labels.")
    else:
        text.append("Phase 3D offline owner-review browser flow: not verified in this run.")
    workflow_validation = source / "workflow-validation.log"
    if workflow_validation.is_file():
        lines = workflow_validation.read_text(encoding="utf-8").splitlines()
        actionlint_lines = ["PASS | actionlint v1.7.12 archive checksum verified", "PASS | workflow policy checks"]
        offline_syntax_lines = ["PARTIAL | actionlint unavailable; workflow YAML syntax parsed with Ruby Psych", "PASS | workflow policy checks"]
        if lines in (actionlint_lines, offline_syntax_lines):
            (output / "workflow-validation.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")
            if lines == actionlint_lines:
                text.append("GitHub Actions config: checksummed actionlint and local CI policy validation passed.")
            else:
                text.append("GitHub Actions config: Ruby YAML syntax and local CI policy validation passed; actionlint download was blocked by network DNS.")
    (output / "verification-summary.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    (output / "secret-audit-summary.txt").write_text(
        safe_audit_summary(source / "secret-audit-worktree.log", source / "secret-audit-history.log"),
        encoding="utf-8",
    )
    (output / "test-summary.txt").write_text(test_summary(source), encoding="utf-8")
    write_json(output / "manifest.json", {
        "synthetic_fixture_data_only": not bool(pilot or website_pilot or (output / "real-overture-pilot.json").is_file() or (output / "website-audit-pilot.json").is_file()),
        "browser_screenshots_are_synthetic": True,
        "real_pilot_data_included": bool(pilot or website_pilot or (output / "real-overture-pilot.json").is_file() or (output / "website-audit-pilot.json").is_file()),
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
    if args.phase in {"phase2c", "phase3", "phase3e", "phase3f", "phase3g", "phase3h", "phase3i", "phase4b", "phase4c", "phase4d", "phase4e", "phase4f"}:
        prior = read_json(DEFAULT_OUTPUT / "phase2b/integration-results.json")
        expected = {row["scenario"] for row in prior["scenarios"]}
        if len(expected) != 13:
            raise ValueError("Historical regression inventory changed")
        expected.add("Phase 2C persisted recommendations manual assessment and policy isolation")
        if args.phase in {"phase4d", "phase4e", "phase4f"}:
            expected.add("Phase 4D canonical prospect save manual pipeline notes filters dashboard and concurrency")
        if args.phase in {"phase3g", "phase3h", "phase3i", "phase4b", "phase4c", "phase4d", "phase4e", "phase4f"}:
            expected.add("Phase 3G synthetic regional search suppression integrity cancellation restart and retention cleanup")
        if args.phase in {"phase3", "phase3e", "phase3f", "phase3g", "phase3h", "phase3i", "phase4b", "phase4c", "phase4d", "phase4e", "phase4f"}:
            expected.update({"Phase 3 simultaneous audit intake serial claims and stale queue recovery",
                             "Phase 3 qualification history profile isolation and durable batches",
                             "Phase 3B service-specific discovery and tenant-scoped website research"})
        if output.name == "extended":
            expected.add("Phase 1C live Overture pilot queries persists deduplicates and survives API worker restart")
        executed = [row["scenario"] for row in results["scenarios"]]
        backend = (source / "backend-unit.log").read_text()
        frontend = (source / "frontend-tests.log").read_text()
        # unittest can interleave warnings or asyncio diagnostics before printing "ok".
        test_headers = list(re.finditer(r"^(test_[a-zA-Z0-9_]+) \(test_[a-zA-Z0-9_.]+\) \.\.\. ", backend, re.M))
        tests = []
        for index, match in enumerate(test_headers):
            end = test_headers[index + 1].start() if index + 1 < len(test_headers) else len(backend)
            if re.search(r"(?:^|\s)ok$", backend[match.end():end], re.M):
                tests.append(match[1])
        frontend_count = re.search(r"Tests\s+(\d+) passed \((\d+)\)", frontend)
        backend_count = re.search(r"Ran (\d+) tests", backend)
        network = read_json(source / "browser-network.json") or {}
        network_summary = safe_network(network)
        initial_route = read_json(source / "browser-initial-route.json") or {}
        worker_timing = read_json(source / "phase4a-overlap-diagnostic.json") or {}
        inventory = {
            "required_scenarios": sorted(expected), "missing": sorted(expected-set(executed)),
            "unexpected": sorted(set(executed)-expected), "passed_backend":sorted(tests),
            "backend_skipped":len(re.findall(r"\.\.\. skipped", backend)),
            "frontend_passed":int(frontend_count[1]) if frontend_count else None,
            "frontend_skipped_or_todo":bool(re.search(r"\b(?:skipped|todo)\b", frontend)),
            "screenshot_count":len(copied), "live_website_audits":False,
            "provider_pilot":bool(pilot), "commercial_review":False,
        }
        write_json(output/"test-inventory.json", inventory)
        required_screens = len(screenshot_names) if args.phase in {"phase3", "phase3e", "phase3f", "phase3g", "phase3h", "phase3i", "phase4b", "phase4c", "phase4d", "phase4e", "phase4f"} else len(screenshot_names)-2
        if (len(expected) != len(executed) or set(executed) != expected or len(copied) != required_screens
                or "UNVERIFIED" in test_summary(source) or not backend_count or len(tests) != int(backend_count[1])
                or len(tests) < 65 or inventory["backend_skipped"] or not frontend_count
                or int(frontend_count[1]) < 18 or frontend_count[1] != frontend_count[2]
                or inventory["frontend_skipped_or_todo"] or not network.get("responses")
                or not initial_route.get("assets") or network_summary["unexpected_failed_request_count"] != 0
                or network_summary["page_error_count"] != 0
                or network_summary["unexpected_console_error_count"] != 0
                or network_summary["unexpected_http_error_count"] != 0
                or network_summary["expected_pricing_validation_error_count"] != 1
                or network_summary["expected_pricing_validation_console_error_count"] != 1
                or network_summary["responsive_route_checks"] < 36
                or network_summary["auth_viewport_checks"] < 12
                or not network_summary["mobile_navigation_keyboard_check"]
                or safe_worker_timing(worker_timing) is None
                or not schema or not upgrade or not catalog or not schema_catalog or worker_failures or storage_gate
                or (args.phase in {"phase3g", "phase3h", "phase3i", "phase4b", "phase4c", "phase4d", "phase4e", "phase4f"} and not synthetic_regional_benchmark)
                or (output.name == "extended") != bool(pilot)):
            print("Mandatory verification inventory incomplete. See test-inventory.json and test-summary.txt")
            return 1
    return 0 if results["scenarios"] and failed == 0 and passed == len(results["scenarios"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
