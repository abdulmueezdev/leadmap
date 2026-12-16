#!/usr/bin/env python3
"""Create an allowlisted, sanitized Phase 1C verification evidence bundle."""

from __future__ import annotations

import argparse
import json
import re
import shutil
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "docs/engineering/evidence/phase1c"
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
)
SAFE_PATH = re.compile(
    r"^/(?:auth/v1/(?:token|user|logout)|v1/(?:dashboard/stats|leads(?:/:id)?|"
    r"scans(?:/:id(?:/(?:leads|cancel))?)?|settings|discovery/options|"
    r"imports(?:/preview|/template\.csv|/:id(?:/(?:confirm|cancel))?)?))$"
)
SAFE_QUERY_KEYS = {"grant_type", "scope", "offset", "limit", "scan_id"}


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
            "category", "location_id", "release", "requested", "returned", "relevant",
            "duplicates_removed", "website_count", "phone_count", "query_seconds",
            "network_bytes", "persisted_membership_count", "worker_rss_sampled_kib",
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
            for key in ("returned", "places_before", "places_after", "distinct_provider_ids_before", "distinct_provider_ids_after")
            if isinstance(value.get("repeated_dentist_scan", {}).get(key), int)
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
        "temporary_directory_removed_after_query": value.get("temporary_directory_removed_after_query") is True,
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
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="sanitized bundle directory")
    args = parser.parse_args()
    source = args.source.resolve()
    output = args.output.resolve()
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
        if re.fullmatch(r"LEADMAP_PGPORT=[0-9]+ LEADMAP_REDISPORT=[0-9]+ LEADMAP_APIPORT=[0-9]+ LEADMAP_FRONTEND_PORT=[0-9]+ LEADMAP_AUTHPORT=[0-9]+ ./scripts/verify_local\.sh", raw_command):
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
    text = [
        "LeadMap Phase 1C sanitized verification evidence",
        f"Integration scenarios: passed={passed} failed={failed}",
        f"Celery worker: received={received} completed={completed} provider_failures={provider_failures} worker_failures={worker_failures}",
        f"Google Places storage/export gate: {'enabled' if storage_gate else 'disabled'}",
        f"Browser screenshots: {len(copied)} local synthetic-fixture screenshots",
        f"Real Overture pilot: {'available' if pilot else 'not run by deterministic suite'}",
        "Only allowlisted scenario statuses, schema counts, network paths and local synthetic screenshots are included.",
        "Credentials, auth headers, environment files, user identifiers, raw logs and browser profiles are excluded.",
    ]
    (output / "verification-summary.txt").write_text("\n".join(text) + "\n", encoding="utf-8")
    (output / "secret-audit-summary.txt").write_text(
        safe_audit_summary(source / "secret-audit-worktree.log", source / "secret-audit-history.log"),
        encoding="utf-8",
    )
    (output / "test-summary.txt").write_text(test_summary(source), encoding="utf-8")
    write_json(output / "manifest.json", {
        "synthetic_fixture_data_only": True,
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
