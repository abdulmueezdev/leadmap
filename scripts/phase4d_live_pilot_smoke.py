#!/usr/bin/env python3
"""Run the bounded Phase 4F real-Lahore Discover UI validation locally.

The only input containing pilot connection details is the existing private
runtime file. This runner starts loopback-only disposable Redis and Auth
services, and writes allowlisted aggregate timing evidence only. The existing
regional index is read in place; it is never refreshed or re-ingested.
"""

from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import signal
import socket
import subprocess
import sys
import time
import urllib.error
import urllib.request
import uuid

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
PYTHON = BACKEND / ".venv311" / "bin" / "python"
REDIS_SERVER = ROOT / ".toolchains" / "redis-8.12.2" / "bin" / "redis-server"
PUPPETEER = (ROOT / ".toolchains" / "puppeteer" / "chrome" / "mac_arm-150.0.7871.24"
             / "chrome-mac-arm64" / "Google Chrome for Testing.app" / "Contents" / "MacOS"
             / "Google Chrome for Testing")
API_PORT = 58380  # Used by the existing, bounded browser measurement driver.
EVIDENCE = ROOT / "docs" / "engineering" / "evidence" / "phase4f" / "live-discovery.json"


def _progress_events(value: object) -> list[dict[str, object]]:
    text = value.decode("utf-8", errors="replace") if isinstance(value, bytes) else str(value or "")
    allowed = {"startup", "login", "discover", "fresh", "warm", "restart", "detail", "tenancy", "cancellation"}
    events = []
    for line in text.splitlines():
        parts = [part.strip() for part in line.split("|")]
        if len(parts) not in {3, 4} or parts[0] != "PROGRESS":
            continue
        phase, event = parts[1], parts[2]
        allowed_events = {"started", "ready", "login_form_ready", "credentials_entered",
                          "submit_clicked", "session_ready", "route_ready", "options_ready", "service_selected",
                          "category_selected", "provider_selected", "location_selected", "controls_ready",
                          "navigation_ready", "navigation_clicked",
                          "scan_submitted", "scan_completed", "completed"}
        if phase not in allowed or event not in allowed_events:
            continue
        row: dict[str, object] = {"phase": phase, "event": event}
        if len(parts) == 4 and parts[3].startswith("trial="):
            try:
                trial = int(parts[3][6:])
            except ValueError:
                continue
            if not 1 <= trial <= 5:
                continue
            row["trial"] = trial
        elif len(parts) == 4:
            continue
        events.append(row)
    return events


def _write_phase4f_evidence(name: str, payload: dict[str, object]) -> None:
    output = ROOT / "docs" / "engineering" / "evidence" / "phase4f" / name
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(payload, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    os.chmod(output, 0o644)


def _next_preflight_attempt_name() -> str:
    root = ROOT / "docs" / "engineering" / "evidence" / "phase4f"
    root.mkdir(parents=True, exist_ok=True)
    indices = []
    for path in root.glob("live-discovery-preflight-attempt-*.json"):
        match = re.fullmatch(r"live-discovery-preflight-attempt-(\d+)\.json", path.name)
        if match:
            indices.append(int(match.group(1)))
    return f"live-discovery-preflight-attempt-{max(indices, default=0) + 1:02d}.json"


def _port_available(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        try:
            sock.bind(("127.0.0.1", port))
            return True
        except OSError:
            return False


def _port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _http_ready(url: str, process: subprocess.Popen[bytes], timeout: float = 30) -> bool:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with urllib.request.urlopen(url, timeout=1) as response:
                if response.status == 200:
                    return True
        except (OSError, urllib.error.URLError):
            pass
        time.sleep(0.15)
    return False


def _redis_ready(port: int, password: str, process: subprocess.Popen[bytes], timeout: float = 15) -> bool:
    deadline = time.monotonic() + timeout
    auth = f"*2\r\n$4\r\nAUTH\r\n${len(password)}\r\n{password}\r\n".encode()
    ping = b"*1\r\n$4\r\nPING\r\n"
    while time.monotonic() < deadline:
        if process.poll() is not None:
            return False
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5) as connection:
                connection.settimeout(0.5)
                connection.sendall(auth)
                if connection.recv(128) != b"+OK\r\n":
                    time.sleep(0.1)
                    continue
                connection.sendall(ping)
                if connection.recv(128) == b"+PONG\r\n":
                    return True
        except OSError:
            pass
        time.sleep(0.1)
    return False


def _stop(process: subprocess.Popen[bytes] | None) -> None:
    if not process or process.poll() is not None:
        return
    try:
        os.killpg(process.pid, signal.SIGTERM)
    except OSError:
        process.terminate()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except OSError:
            process.kill()
        process.wait(timeout=3)


def _spawn(argv: list[str], *, cwd: Path, env: dict[str, str], logfile: Path) -> subprocess.Popen[bytes]:
    fd = os.open(logfile, os.O_WRONLY | os.O_CREAT | os.O_APPEND, 0o600)
    try:
        os.chmod(logfile, 0o600)
        return subprocess.Popen(argv, cwd=cwd, env=env, stdin=subprocess.DEVNULL,
                                stdout=fd, stderr=subprocess.STDOUT, start_new_session=True)
    finally:
        os.close(fd)


def _safe_series(value: object) -> list[int | float]:
    if not isinstance(value, list):
        return []
    return [item for item in value if isinstance(item, (int, float)) and not isinstance(item, bool)]


def _summary_trials(value: object) -> dict[str, object]:
    source = value if isinstance(value, dict) else {}
    keys = (
        "completed_trials", "results_per_trial", "end_to_end_display_ms", "api_submit_ms",
        "queue_delay_ms", "worker_execution_ms", "browser_render_after_navigation_ms",
        "post_completion_authenticated_readback_ms", "median_end_to_end_ms", "under_10_seconds",
        "all_live_and_provenanced",
    )
    output: dict[str, object] = {}
    for key in keys:
        item = source.get(key)
        if key in {"results_per_trial", "end_to_end_display_ms", "api_submit_ms", "queue_delay_ms",
                   "worker_execution_ms", "browser_render_after_navigation_ms",
                   "post_completion_authenticated_readback_ms"}:
            output[key] = _safe_series(item)
        elif isinstance(item, (bool, int, float)) and not isinstance(item, str):
            output[key] = item
    return output


def _sanitize_result(
    value: object,
    readiness: dict[str, object],
    *,
    include_live_website_audit: bool = False,
) -> dict[str, object]:
    source = value if isinstance(value, dict) else {}
    restart = source.get("restart_recovery") if isinstance(source.get("restart_recovery"), dict) else {}
    detail = source.get("lead_detail_website_and_qualification") if isinstance(source.get("lead_detail_website_and_qualification"), dict) else {}
    tenancy = source.get("tenant_isolation_and_suppression") if isinstance(source.get("tenant_isolation_and_suppression"), dict) else {}
    cancel = source.get("active_worker_cancellation") if isinstance(source.get("active_worker_cancellation"), dict) else {}
    return {
        "status": "failed",
        "provider": "existing_authorized_lahore_index",
        "index_records": readiness.get("active_lahore_index_records"),
        "source_release": "2026-11-18.0",
        "service": "new_website_development",
        "category": "restaurants",
        "location": "lahore_pk",
        "requested_results_per_run": 20,
        "source_index_reingested": False,
        "fresh_process_trials": _summary_trials(source.get("fresh_process_trials")),
        "warm_process_trials": _summary_trials(source.get("warm_process_trials")),
        "restart_recovery": {
            key: restart.get(key) for key in (
                "api_scan_status", "persisted_api_count", "persisted_ui_count_after_reload", "passed",
            ) if isinstance(restart.get(key), (str, int, bool))
        },
        "lead_detail_and_qualification": {
            key: detail.get(key) for key in (
                "detail_visible", "attribution_section_visible", "provider_website_uncertainty_visible",
                "qualification_visible", "buying_interest_not_assessed", "source_provider",
                "source_release_present", "source_license_present", "source_attribution_present",
                "qualification_http_status", "qualification_status", "qualification_buying_interest",
                "human_reviews_created", "website_audit_status", "website_audit_identity_status",
            ) if isinstance(detail.get(key), (str, int, bool, type(None)))
        },
        "tenant_isolation_and_suppression": {
            key: tenancy.get(key) for key in (
                "owner_read_status", "cross_tenant_lead_denied", "cross_tenant_scan_denied",
                "suppression_created", "suppression_cleanup", "suppressed_result_absent_for_owner", "result_replenishment_count",
                "suppressed_record_available_to_other_tenant", "other_tenant_suppression_count",
                "other_tenant_scan_completed", "replenished_scan_completed",
            ) if isinstance(tenancy.get(key), (str, int, bool, type(None)))
        },
        "cancellation_and_cleanup": {
            key: cancel.get(key) for key in (
                "active_worker_observed", "worker_status_at_cancel", "cancellation_completed",
                "persisted_partial_count", "worker_queue_cleanup",
            ) if isinstance(cancel.get(key), (str, int, bool, type(None)))
        },
        "measurement_notes": [
            "End-to-end timing runs from Discover submission through 20 visible lead links.",
            ("One permitted live website audit ran outside discovery timing."
             if include_live_website_audit else
             "Website auditing was skipped and is excluded from discovery timings."),
            "Authenticated API readback measures persistence after completion; database write time is not separately instrumented.",
            "Only allowlisted aggregate timing, counts, and statuses are written; no business-level fields or identifiers are retained here.",
        ],
    }


def _website_audit_env(include_live_website_audit: bool) -> dict[str, str]:
    env = {
        "WEBSITE_AUDIT_ENABLED": "true" if include_live_website_audit else "false",
        "WEBSITE_AUDIT_FIXTURE_MODE": "false",
    }
    if not include_live_website_audit:
        env["LEADMAP_SKIP_LIVE_WEBSITE_AUDIT"] = "true"
    return env


def main(*, include_live_website_audit: bool = False, preflight_only: bool = False) -> int:
    if not PYTHON.is_file() or not REDIS_SERVER.is_file() or not PUPPETEER.is_file():
        print(json.dumps({"status": "blocked", "code": "local_runtime_component_missing"}))
        return 2
    if not _port_available(API_PORT):
        print(json.dumps({"status": "blocked", "code": "validation_api_port_in_use"}))
        return 2

    # The preflight refreshes storage attestation and checks authorization without
    # querying or persisting any provider records.
    preflight = subprocess.run([str(ROOT / "scripts" / "local_pilot.sh"), "ready"],
                               cwd=ROOT, capture_output=True, text=True, timeout=120, check=False)
    try:
        readiness = json.loads(preflight.stdout)
    except (ValueError, TypeError):
        readiness = {}
    if preflight.returncode != 0 or readiness.get("status") != "ready":
        print(json.dumps({"status": "blocked", "code": "authorization_preflight_not_ready"}))
        return 2

    os.umask(0o077)
    sys.path.insert(0, str(ROOT / "scripts"))
    sys.path.insert(0, str(BACKEND))
    os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/local_preflight_placeholder")
    try:
        from local_pilot import _check_host
        private_values = _check_host()["values"]
    except Exception:
        print(json.dumps({"status": "blocked", "code": "private_runtime_config_not_verified"}))
        return 2
    app_database_url = private_values.get("LEADMAP_APP_DATABASE_URL")
    if not app_database_url:
        print(json.dumps({"status": "blocked", "code": "application_database_not_configured"}))
        return 2

    runtime_parent = Path.home() / "Library" / "Application Support" / "LeadMap" / "phase3g-pilot" / "logs"
    run_dir = runtime_parent / f"phase4d-smoke-{uuid.uuid4().hex}"
    run_dir.mkdir(mode=0o700)
    os.chmod(run_dir, 0o700)
    (run_dir / "redis-data").mkdir(mode=0o700)
    (run_dir / "vite-env").mkdir(mode=0o700)
    api_port = API_PORT
    assigned = {API_PORT}
    ports: list[int] = []
    for _ in range(3):
        port = _port()
        while port in assigned:
            port = _port()
        assigned.add(port)
        ports.append(port)
    auth_port, frontend_port, redis_port = ports
    redis_password = secrets.token_urlsafe(32)
    jwt_secret = secrets.token_urlsafe(48)
    auth_url = f"http://127.0.0.1:{auth_port}"
    frontend_url = f"http://127.0.0.1:{frontend_port}"
    api_url = f"http://127.0.0.1:{api_port}"
    redis_url = f"redis://:{redis_password}@127.0.0.1:{redis_port}/0"
    test_password = secrets.token_urlsafe(32)
    identity = uuid.uuid4().hex[:12]
    users = {
        letter: {"id": str(uuid.uuid4()), "email": f"phase4d-{letter}-{identity}@example.test"}
        for letter in "abcd"
    }
    anon_key = f"local-fixture-{secrets.token_hex(12)}"
    base_env = {key: os.environ[key] for key in ("PATH", "HOME", "TMPDIR", "LANG", "LC_ALL") if key in os.environ}
    app_env = {
        **base_env,
        "DATABASE_URL": app_database_url,
        "LEADMAP_APP_DATABASE_URL": app_database_url,
        "SUPABASE_URL": auth_url,
        "SUPABASE_JWT_SECRET": jwt_secret,
        "REDIS_URL": redis_url,
        "ENVIRONMENT": "integration",
        "LOG_LEVEL": "ERROR",
        "CORS_ORIGINS": frontend_url,
        "LEADMAP_ASYNC_DB_NULL_POOL": "true",
        "OVERTURE_ENABLED": "true",
        "OVERTURE_RELEASE": "2026-11-18.0",
        "REGIONAL_INDEX_ENABLED": "true",
        "MOCK_DATA_MODE": "false",
        "GOOGLE_PLACES_STORAGE_APPROVED": "false",
        **_website_audit_env(include_live_website_audit),
        "MAX_SCAN_RESULTS": "60",
        "SCAN_TIMEOUT_SECONDS": "300",
        "ENCRYPTION_KEY": secrets.token_hex(32),
        "PYTHONPATH": str(BACKEND),
        "TMPDIR": str(run_dir),
        "LEADMAP_VITE_ENV_DIR": str(run_dir / "vite-env"),
        "LEADMAP_AUTH_URL": auth_url,
        "LEADMAP_FRONTEND_URL": frontend_url,
        "LEADMAP_FRONTEND_ORIGIN": frontend_url,
        "LEADMAP_API_URL": api_url,
        "LEADMAP_REDIS_URL": redis_url,
        "LEADMAP_TEST_AUTH_PASSWORD": test_password,
        "LEADMAP_TEST_USER_A_ID": users["a"]["id"],
        "LEADMAP_TEST_USER_B_ID": users["b"]["id"],
        "LEADMAP_TEST_USER_C_ID": users["c"]["id"],
        "LEADMAP_TEST_USER_D_ID": users["d"]["id"],
        "LEADMAP_TEST_USER_A_EMAIL": users["a"]["email"],
        "LEADMAP_TEST_USER_B_EMAIL": users["b"]["email"],
        "LEADMAP_TEST_USER_C_EMAIL": users["c"]["email"],
        "LEADMAP_TEST_USER_D_EMAIL": users["d"]["email"],
        "VITE_API_URL": api_url,
        "VITE_SUPABASE_URL": auth_url,
        "VITE_SUPABASE_ANON_KEY": anon_key,
        "PHASE3H_LOG_DIR": str(run_dir),
        "PUPPETEER_EXECUTABLE_PATH": str(PUPPETEER),
    }
    auth_process = redis_process = frontend_process = driver_process = None
    try:
        redis_process = _spawn([
            str(REDIS_SERVER), "--bind", "127.0.0.1", "--protected-mode", "yes",
            "--port", str(redis_port), "--dir", str(run_dir / "redis-data"),
            "--save", "", "--appendonly", "no", "--requirepass", redis_password,
        ], cwd=ROOT, env=base_env, logfile=run_dir / "redis.log")
        if not _redis_ready(redis_port, redis_password, redis_process):
            raise RuntimeError("disposable_redis_not_ready")

        auth_process = _spawn([
            str(PYTHON), "-m", "uvicorn", "mock_supabase_auth:app", "--app-dir", str(BACKEND / "tests"),
            "--host", "127.0.0.1", "--port", str(auth_port), "--no-access-log", "--log-level", "warning",
        ], cwd=BACKEND, env=app_env, logfile=run_dir / "auth.log")
        if not _http_ready(f"{auth_url}/health", auth_process):
            raise RuntimeError("disposable_auth_not_ready")

        frontend_process = _spawn([
            "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", str(frontend_port),
            "--strictPort", "--config", str(ROOT / "scripts" / "phase4d_vite_config.mjs"),
        ], cwd=ROOT, env=app_env, logfile=run_dir / "frontend.log")
        if not _http_ready(f"{frontend_url}/login", frontend_process):
            raise RuntimeError("local_frontend_not_ready")

        driver_args = ["node", str(ROOT / "scripts" / "phase3h_product_validation.mjs")]
        if preflight_only:
            driver_args.append("--preflight-only")
        driver_process = subprocess.Popen(
            driver_args,
            cwd=ROOT, env=app_env, stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, start_new_session=True,
        )
        try:
            stdout, stderr = driver_process.communicate(timeout=120 if preflight_only else 900)
        except subprocess.TimeoutExpired:
            try:
                os.killpg(driver_process.pid, signal.SIGTERM)
            except ProcessLookupError:
                driver_process.terminate()
            try:
                _, stderr = driver_process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                try:
                    os.killpg(driver_process.pid, signal.SIGKILL)
                except ProcessLookupError:
                    driver_process.kill()
                _, stderr = driver_process.communicate()
            progress = _progress_events(stderr)
            evidence = {
                "status": "timed_out",
                "timeout_seconds": 120 if preflight_only else 900,
                "pilot_preflight": "passed",
                "provider_index_reingested": False,
                "query_submission_observed": any(item["event"] == "scan_submitted" for item in progress),
                "progress_events": progress,
                "trial_summary_available": False,
                "limitations": [
                    "Only allowlisted phase names, trial ordinals, and event types are retained.",
                    "No business identifiers, names, URLs, credentials, screenshots, or raw process logs are retained.",
                ],
            }
            if preflight_only:
                _write_phase4f_evidence(_next_preflight_attempt_name(), evidence)
            else:
                evidence.update({
                    "requested_fresh_trials": 5,
                    "requested_warm_trials": 5,
                    "under_10_second_target": "not_measured",
                    "persisted_results": "not_reported_by_timed_out_runner",
                })
                _write_phase4f_evidence("live-discovery-timeout.json", evidence)
            print(json.dumps({
                "status": "timed_out",
                "code": "preflight_ui_timed_out" if preflight_only else "real_ui_validation_timed_out",
                "progress_events": progress,
                "evidence": "sanitized_aggregate_written",
            }, sort_keys=True))
            return 1
        try:
            raw = json.loads(stdout)
        except (ValueError, TypeError):
            safe_events = _progress_events(stderr)
            known_error_types = {"Error", "TimeoutError", "TypeError", "PuppeteerError", "ProtocolError", "TargetCloseError"}
            stderr_text = stderr.decode("utf-8", errors="replace") if isinstance(stderr, bytes) else str(stderr or "")
            error_type = next((kind for kind in known_error_types
                               if f'"type":"{kind}"' in stderr_text or f'"type": "{kind}"' in stderr_text), "OtherError")
            diagnostic = {
                "status": "failed",
                "code": "driver_output_invalid",
                "pilot_preflight": "passed",
                "provider_index_reingested": False,
                "query_started": False if preflight_only else any(
                    item["event"] == "scan_submitted" for item in safe_events
                ),
                "driver_return_code": driver_process.returncode,
                "driver_failure_type": error_type,
                "progress_events": safe_events,
                "trial_summary_available": False,
                "limitations": [
                    "Only allowlisted phase names, trial ordinals, and event types are retained.",
                    "No business identifiers, names, URLs, credentials, screenshots, or raw process logs are retained.",
                ],
            }
            _write_phase4f_evidence(
                _next_preflight_attempt_name() if preflight_only else "live-discovery-timeout.json",
                diagnostic,
            )
            print(json.dumps({"status": "failed", "code": "driver_output_invalid",
                              "driver_failure_type": error_type, "progress_events": safe_events,
                              "evidence": "sanitized_aggregate_written"}, sort_keys=True))
            return 1
        if preflight_only:
            if (driver_process.returncode != 0 or raw.get("status") != "preflight_completed"
                    or raw.get("scan_started") is not False):
                raise RuntimeError("no_query_ui_preflight_failed")
            evidence = {
                "status": "passed",
                "pilot_preflight": "passed",
                "active_index_records": readiness.get("active_lahore_index_records"),
                "provider_index_reingested": False,
                "authenticated_disposable_session": raw.get("authenticated_disposable_session") is True,
                "discovery_controls_ready": raw.get("discovery_controls_ready") is True,
                "scan_started": False,
                "records_persisted": 0,
                "progress_events": _progress_events(stderr),
            }
            _write_phase4f_evidence("live-discovery-preflight.json", evidence)
            print(json.dumps({"status": "passed", "query_started": False,
                              "discovery_controls_ready": evidence["discovery_controls_ready"],
                              "evidence": "sanitized_no_query_preflight_written"}, sort_keys=True))
            return 0

        safe = _sanitize_result(raw, readiness, include_live_website_audit=include_live_website_audit)
        safe["status"] = "passed" if driver_process.returncode == 0 and raw.get("status") == "completed" else "failed"
        safe["pilot_preflight"] = "passed"
        EVIDENCE.parent.mkdir(parents=True, exist_ok=True)
        EVIDENCE.write_text(json.dumps(safe, sort_keys=True, indent=2) + "\n", encoding="utf-8")
        os.chmod(EVIDENCE, 0o600)
        print(json.dumps({
            "status": safe["status"],
            "fresh_trials": safe["fresh_process_trials"].get("completed_trials", 0),
            "warm_trials": safe["warm_process_trials"].get("completed_trials", 0),
            "fresh_median_ms": safe["fresh_process_trials"].get("median_end_to_end_ms"),
            "warm_median_ms": safe["warm_process_trials"].get("median_end_to_end_ms"),
            "evidence": "sanitized_aggregate_written",
        }, sort_keys=True))
        return 0 if driver_process.returncode == 0 and safe["status"] == "passed" else 1
    except Exception as exc:
        print(json.dumps({"status": "failed", "code": str(exc) if str(exc).isidentifier() else type(exc).__name__}, sort_keys=True))
        return 1
    finally:
        _stop(driver_process)
        _stop(frontend_process)
        _stop(auth_process)
        _stop(redis_process)
        shutil.rmtree(run_dir, ignore_errors=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--include-live-website-audit", action="store_true",
        help="also run the single website audit in the existing real lead-detail flow",
    )
    parser.add_argument(
        "--preflight-only", action="store_true",
        help="exercise disposable sign-in and Discover controls without submitting a provider query",
    )
    arguments = parser.parse_args()
    raise SystemExit(main(include_live_website_audit=arguments.include_live_website_audit,
                          preflight_only=arguments.preflight_only))
