"""Real local PostgreSQL, Redis, Celery and HTTP integration verification.

This runner uses only the disposable accounts and services supplied by
scripts/verify_local.sh. It never enables the Google Places storage gate.
"""

from __future__ import annotations

import asyncio
import csv
import io
import json
import os
import signal
import subprocess
import sys
import time
import zipfile
from pathlib import Path
from typing import Awaitable, Callable
from urllib.parse import urlsplit
from uuid import UUID

import httpx
import jwt
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine
from app.core.database import AsyncSessionLocal
from app.models.all_models import Place
from app.services.website_intelligence.safety import SafeWebsiteClient, WebsiteInspectionError


ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
PYTHON = Path(sys.executable)
API_URL = os.environ.get("LEADMAP_API_URL", "http://127.0.0.1:8000")
AUTH_URL = os.environ.get("LEADMAP_AUTH_URL", "http://127.0.0.1:4174")
RUNTIME = Path(os.environ["LEADMAP_RUNTIME_ROOT"])
EVIDENCE = Path(os.environ.get("LEADMAP_EVIDENCE_DIR", str(RUNTIME / "evidence")))
EVIDENCE.mkdir(parents=True, exist_ok=True)
PG_CTL = os.environ["LEADMAP_PG_CTL"]
REDIS_CLI = os.environ["LEADMAP_REDIS_CLI"]
REDIS_SERVER = os.environ["LEADMAP_REDIS_SERVER"]
JWT_SECRET = os.environ["SUPABASE_JWT_SECRET"]
ISSUER = f"{os.environ['SUPABASE_URL']}/auth/v1"
USER_A = UUID(os.environ["LEADMAP_TEST_USER_A_ID"])
USER_B = UUID(os.environ["LEADMAP_TEST_USER_B_ID"])
USER_C = UUID(os.environ["LEADMAP_TEST_USER_C_ID"])
USER_D = UUID(os.environ["LEADMAP_TEST_USER_D_ID"])
USER_A_EMAIL = os.environ["LEADMAP_TEST_USER_A_EMAIL"]
USER_B_EMAIL = os.environ["LEADMAP_TEST_USER_B_EMAIL"]
USER_C_EMAIL = os.environ["LEADMAP_TEST_USER_C_EMAIL"]
USER_D_EMAIL = os.environ["LEADMAP_TEST_USER_D_EMAIL"]
AUTH_PASSWORD = os.environ["LEADMAP_TEST_AUTH_PASSWORD"]
PGDATA = Path(os.environ["LEADMAP_PGDATA"])
PGSOCKET = Path(os.environ["LEADMAP_PGSOCKET"])
PGPORT = os.environ.get("LEADMAP_PGPORT", "55432")
REDISPORT = os.environ.get("LEADMAP_REDISPORT", "56379")
APP_DB_URL = os.environ["LEADMAP_APP_DATABASE_URL"]

RESULTS: list[dict[str, str]] = []
PROCESSES: dict[str, subprocess.Popen] = {}
LOGS: dict[str, object] = {}
WORKER_LOG_OFFSET = 0
WORKER_RSS_SAMPLES_KIB: list[int] = []
WORKER_RESOURCE_SAMPLES: list[dict[str, float | int]] = []


def _emit(text_value: str) -> None:
    print(text_value, flush=True)


def _assert(condition: bool, code: str) -> None:
    if not condition:
        raise AssertionError(code)


def _token(
    user_id: UUID,
    *,
    key: str | None = None,
    algorithm: str = "HS256",
    issuer: str | None = None,
    audience: str = "authenticated",
    subject: str | None = None,
    expires: int | None = None,
    role: str = "authenticated",
    include_subject: bool = True,
) -> str:
    now = int(time.time())
    payload = {
        "aud": audience,
        "exp": expires if expires is not None else now + 300,
        "iat": now,
        "iss": issuer if issuer is not None else ISSUER,
        "role": role,
    }
    if include_subject:
        payload["sub"] = subject if subject is not None else str(user_id)
    return jwt.encode(payload, JWT_SECRET if key is None else key, algorithm=algorithm)


def _headers(user_id: UUID) -> dict[str, str]:
    return {"Authorization": f"Bearer {_token(user_id)}"}


def _process(name: str, args: list[str], *, cwd: Path, env: dict[str, str], log_name: str) -> subprocess.Popen:
    log = (EVIDENCE / log_name).open("a", encoding="utf-8")
    LOGS[name] = log
    process = subprocess.Popen(
        args,
        cwd=str(cwd),
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=log,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )
    PROCESSES[name] = process
    (RUNTIME / f"{name}.pid").write_text(f"{process.pid}\n", encoding="ascii")
    return process


def _stop(name: str, *, force: bool = False) -> None:
    process = PROCESSES.get(name)
    if process is None or process.poll() is not None:
        return
    try:
        process.send_signal(signal.SIGKILL if force else signal.SIGTERM)
        process.wait(timeout=8)
    except subprocess.TimeoutExpired:
        process.kill()
        process.wait(timeout=4)


def _env_for_app(*, website_audit_fixture: bool = True, visibility_timeout: int = 5) -> dict[str, str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = APP_DB_URL
    env["PYTHONPATH"] = str(BACKEND)
    env["CELERY_TASK_ALWAYS_EAGER"] = "false"
    env["LEADMAP_CELERY_VISIBILITY_TIMEOUT"] = str(visibility_timeout)
    env["GOOGLE_PLACES_STORAGE_APPROVED"] = "false"
    env["MOCK_DATA_MODE"] = "true"
    env["WEBSITE_AUDIT_FIXTURE_MODE"] = "true" if website_audit_fixture else "false"
    env.setdefault("ENVIRONMENT", "integration")
    return env


def _start_api(*, visibility_timeout: int = 5) -> subprocess.Popen:
    process = _process(
        "api",
        [str(PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", os.environ.get("LEADMAP_APIPORT", "8000"), "--no-access-log", "--log-level", "warning"],
        cwd=BACKEND,
        env=_env_for_app(visibility_timeout=visibility_timeout),
        log_name="api.log",
    )
    return process


def _start_worker(*, website_audit_fixture: bool = True, visibility_timeout: int = 5) -> subprocess.Popen:
    global WORKER_LOG_OFFSET
    worker_path = EVIDENCE / "worker.log"
    WORKER_LOG_OFFSET = worker_path.stat().st_size if worker_path.exists() else 0
    env = _env_for_app(website_audit_fixture=website_audit_fixture, visibility_timeout=visibility_timeout)
    env["LEADMAP_ASYNC_DB_NULL_POOL"] = "true"
    return _process(
        "worker",
        [str(PYTHON), "-m", "celery", "-A", "app.tasks.celery_app.celery_app", "worker", "--pool=threads", "--concurrency=2", "--queues=celery,website_audits", "--loglevel=INFO", "--without-gossip", "--without-mingle", "--without-heartbeat"],
        cwd=BACKEND,
        env=env,
        log_name="worker.log",
    )


def _start_auth() -> subprocess.Popen:
    return _process(
        "auth",
        [str(PYTHON), "-m", "uvicorn", "mock_supabase_auth:app", "--app-dir", str(BACKEND / "tests"), "--host", "127.0.0.1", "--port", os.environ.get("LEADMAP_AUTHPORT", "4174"), "--no-access-log", "--log-level", "warning"],
        cwd=BACKEND,
        env=os.environ.copy(),
        log_name="auth.log",
    )


async def _wait_worker(timeout: float = 20) -> None:
    deadline = time.monotonic() + timeout
    path = EVIDENCE / "worker.log"
    while time.monotonic() < deadline:
        process = PROCESSES.get("worker")
        if process is None or process.poll() is not None:
            raise AssertionError("worker_process_exited")
        full_log = path.read_text(encoding="utf-8", errors="replace") if path.exists() else ""
        log = full_log[WORKER_LOG_OFFSET:].lower()
        if " ready." in log or "worker is ready" in log:
            return
        await asyncio.sleep(0.15)
    raise AssertionError("worker_not_ready")


async def _wait_http(client: httpx.AsyncClient, url: str, *, expected: int = 200, timeout: float = 20) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        try:
            response = await client.get(url)
            if response.status_code == expected:
                return
        except httpx.HTTPError:
            pass
        await asyncio.sleep(0.2)
    raise AssertionError("service_not_ready")


async def _case(name: str, fn: Callable[[], Awaitable[None]]) -> None:
    try:
        await fn()
    except Exception as exc:
        reason = str(exc) if isinstance(exc, AssertionError) and str(exc) else type(exc).__name__
        if isinstance(exc, NameError) and getattr(exc, "name", None):
            reason = f"undefined:{exc.name}"
        RESULTS.append({"scenario": name, "status": "FAIL", "reason": reason})
        _emit(f"FAIL | {name} | {reason}")
    else:
        RESULTS.append({"scenario": name, "status": "PASS"})
        _emit(f"PASS | {name}")


async def _wait_scan(client: httpx.AsyncClient, user_id: UUID, scan_id: str, timeout: float = 30, *, sample_resources: bool = False, resource_samples: list[dict] | None = None) -> dict:
    deadline = time.monotonic() + timeout
    last_state = "not_polled"
    while time.monotonic() < deadline:
        response = await client.get(f"{API_URL}/v1/scans/{scan_id}", headers=_headers(user_id))
        _assert(response.status_code == 200, "scan_poll_failed")
        scan = response.json()["data"]
        last_state = f"{scan['status']}:{scan.get('error_code') or 'none'}"
        if scan["status"] in {"completed", "failed", "cancelled"}:
            return scan
        if sample_resources:
            _sample_worker_rss_kib(resource_samples)
        await asyncio.sleep(0.12)
    raise AssertionError(f"scan_did_not_reach_terminal_state:{last_state}")


async def _wait_import(client: httpx.AsyncClient, user_id: UUID, import_id: str, timeout: float = 60) -> dict:
    deadline = time.monotonic() + timeout
    last_state = "not_polled"
    while time.monotonic() < deadline:
        response = await client.get(f"{API_URL}/v1/imports/{import_id}", headers=_headers(user_id))
        _assert(response.status_code == 200, "import_poll_failed")
        job = response.json()["data"]
        last_state = f"{job['status']}:{job.get('error_code') or 'none'}"
        if job["status"] in {"completed", "failed", "cancelled", "expired"}:
            return job
        await asyncio.sleep(0.15)
    raise AssertionError(f"import_did_not_reach_terminal_state:{last_state}")


async def _wait_export(client: httpx.AsyncClient, user_id: UUID, export_id: str, timeout: float = 15) -> dict:
    deadline = time.monotonic() + timeout
    last_state = "not_polled"
    while time.monotonic() < deadline:
        response = await client.get(f"{API_URL}/v1/exports", headers=_headers(user_id))
        _assert(response.status_code == 200, "export_poll_failed")
        job = next((row for row in response.json()["data"] if row["id"] == export_id), None)
        _assert(job is not None, "export_job_disappeared")
        last_state = job["status"]
        if last_state in {"completed", "failed"}:
            return job
        await asyncio.sleep(0.1)
    raise AssertionError(f"export_did_not_reach_terminal_state:{last_state}")


async def _wait_website_audit(client: httpx.AsyncClient, user_id: UUID, audit_id: str, timeout: float = 45, *, sample_resources: bool = False, resource_samples: list[dict] | None = None) -> dict:
    deadline = time.monotonic() + timeout
    last_state = "not_polled"
    while time.monotonic() < deadline:
        response = await client.get(f"{API_URL}/v1/website-audits/{audit_id}", headers=_headers(user_id))
        _assert(response.status_code == 200, "website_audit_poll_failed")
        audit = response.json()["data"]
        last_state = f"{audit['status']}:{audit.get('error_code') or 'none'}"
        if audit["status"] in {"completed", "partial", "failed", "cancelled"}:
            return audit
        if sample_resources:
            _sample_worker_rss_kib(resource_samples)
        await asyncio.sleep(0.12)
    raise AssertionError(f"website_audit_did_not_reach_terminal_state:{last_state}")


def _sample_worker_rss_kib(resource_samples: list[dict] | None = None) -> int | None:
    worker = PROCESSES.get("worker")
    if worker is None or worker.poll() is not None:
        return None
    try:
        sampled = subprocess.run(
            ["ps", "-o", "rss=", "-o", "pcpu=", "-p", str(worker.pid)],
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=3,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    values = sampled.stdout.strip().split()
    if sampled.returncode == 0 and len(values) >= 1 and values[0].isdigit():
        rss_kib = int(values[0])
        try:
            cpu_percent = float(values[1]) if len(values) > 1 else None
        except ValueError:
            cpu_percent = None
        WORKER_RSS_SAMPLES_KIB.append(rss_kib)
        sample: dict[str, float | int] = {"rss_kib": rss_kib}
        if cpu_percent is not None:
            sample["cpu_percent"] = cpu_percent
        api = PROCESSES.get("api")
        if api is not None and api.poll() is None:
            api_sample = subprocess.run(
                ["ps", "-o", "rss=", "-o", "pcpu=", "-p", str(api.pid)],
                stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=3, check=False,
            )
            values = api_sample.stdout.strip().split()
            if api_sample.returncode == 0 and values and values[0].isdigit():
                sample["api_rss_kib"] = int(values[0])
                try:
                    sample["api_cpu_percent"] = float(values[1]) if len(values) > 1 else 0.0
                except ValueError:
                    pass
        WORKER_RESOURCE_SAMPLES.append(sample)
        if resource_samples is not None:
            resource_samples.append(sample)
        return rss_kib
    return None


async def _create_scan(client: httpx.AsyncClient, user_id: UUID, query: str = "dentists", *, city: str = "Austin, TX", rule_set_id: str | None = None) -> dict:
    body = {"query": query, "city": city, "mock_data_mode": True, "max_results": 20}
    if rule_set_id:
        body["rule_set_id"] = rule_set_id
    response = await client.post(f"{API_URL}/v1/scans", json=body, headers=_headers(user_id))
    _assert(response.status_code == 200, "scan_submit_failed")
    return response.json()["data"]


async def _direct_rls_check() -> None:
    engine = create_async_engine(APP_DB_URL, pool_size=1, max_overflow=0)
    try:
        async with engine.connect() as connection:
            await connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(USER_A)})
            visible_a = await connection.scalar(text("SELECT count(*) FROM places"))
            hidden_b = await connection.scalar(text("SELECT count(*) FROM places WHERE user_id = :uid"), {"uid": str(USER_B)})
            _assert(int(visible_a) > 0 and int(hidden_b) == 0, "rls_select_isolation_failed")
            updated = await connection.execute(text("UPDATE places SET status='contacted' WHERE user_id=:uid"), {"uid": str(USER_B)})
            _assert((updated.rowcount or 0) == 0, "rls_cross_tenant_update_succeeded")
            await connection.commit()

            unscoped = await connection.scalar(text("SELECT count(*) FROM places"))
            _assert(int(unscoped) == 0, "tenant_context_leaked_after_commit")
            await connection.commit()

            rejected = False
            try:
                await connection.execute(text(
                    "INSERT INTO settings (id, user_id) VALUES (:id, :user_id)"
                ), {"id": UUID("c8a48603-ecf4-5fdc-bd2a-c60c2f28b764"), "user_id": USER_B})
                await connection.commit()
            except Exception:
                await connection.rollback()
                rejected = True
            _assert(rejected, "rls_cross_tenant_insert_succeeded")

            await connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(USER_B)})
            visible_b = await connection.scalar(text("SELECT count(*) FROM places"))
            _assert(int(visible_b) > 0, "rls_permitted_tenant_select_failed")
            await connection.commit()
            unscoped_again = await connection.scalar(text("SELECT count(*) FROM places"))
            _assert(int(unscoped_again) == 0, "tenant_context_leaked_between_users")
            await connection.commit()
    finally:
        await engine.dispose()


async def _database_catalog_check() -> None:
    engine = create_async_engine(APP_DB_URL)
    try:
        async with engine.connect() as connection:
            rows = (await connection.execute(text(
                "SELECT c.relname, c.relrowsecurity, c.relforcerowsecurity "
                "FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace "
                "WHERE n.nspname='public' AND c.relkind='r' AND c.relname <> 'alembic_version'"
            ))).all()
            policies = await connection.scalar(text(
                "SELECT count(*) FROM pg_policies WHERE schemaname='public'"
            ))
            _assert(len(rows) == 21 and all(row[1] and row[2] for row in rows), "rls_catalog_mismatch")
            _assert(int(policies or 0) == 21, "rls_policy_count_mismatch")
            roles = (await connection.execute(text(
                "SELECT rolsuper, rolbypassrls FROM pg_roles WHERE rolname=current_user"
            ))).one()
            _assert(not roles[0] and not roles[1], "app_role_privileged")
    finally:
        await engine.dispose()
    # The runtime role intentionally cannot read Alembic's control table.
    migration_engine = create_async_engine(os.environ["LEADMAP_MIGRATOR_DATABASE_URL"])
    try:
        async with migration_engine.connect() as connection:
            revision = await connection.scalar(text("SELECT version_num FROM alembic_version"))
        _assert(revision == "4c6a82d91f30", "database_revision_mismatch")
        (EVIDENCE / "database-catalog.txt").write_text(
            f"revision={revision}\napp_role_superuser={str(roles[0]).lower()}\n"
            f"app_role_bypassrls={str(roles[1]).lower()}\nrls_forced_tables={len(rows)}\n"
            f"rls_policies={policies}\n",
            encoding="utf-8",
        )
    finally:
        await migration_engine.dispose()


async def _run_cases() -> None:
    async with httpx.AsyncClient(timeout=httpx.Timeout(15.0), trust_env=False) as client:
        await _wait_http(client, f"{API_URL}/health")
        await _wait_http(client, f"{API_URL}/ready")
        await _wait_http(client, f"{AUTH_URL}/health")

        async def auth_case() -> None:
            unauth = await client.get(f"{API_URL}/v1/dashboard/stats")
            _assert(unauth.status_code == 401, "unauthenticated_not_rejected")
            for token in (
                _token(USER_A, key="untrusted-key"),
                _token(USER_A, expires=int(time.time()) - 60),
                _token(USER_A, issuer="https://wrong-issuer.invalid/auth/v1"),
                _token(USER_A, audience="wrong-audience"),
                _token(USER_A, include_subject=False),
                _token(USER_A, subject="not-a-uuid"),
                _token(USER_A, algorithm="HS512"),
                _token(USER_A, algorithm="none", key=""),
                _token(USER_A, role="service_role"),
            ):
                result = await client.get(f"{API_URL}/v1/settings", headers={"Authorization": f"Bearer {token}"})
                _assert(result.status_code == 401, "invalid_token_was_accepted")
            legacy = await client.get(f"{API_URL}/api/leads")
            _assert(legacy.status_code in {401, 404}, "legacy_route_bypassed_auth")
            malformed = await client.get(f"{API_URL}/v1/settings", headers={"Authorization": "Bearer not-a-token"})
            _assert(malformed.status_code == 401, "malformed_token_not_rejected")

        await _case("G08 application authentication claims and legacy routes", auth_case)

        async def fresh_users_case() -> None:
            for user in (USER_A, USER_B, USER_C):
                dashboard = await client.get(f"{API_URL}/v1/dashboard/stats", headers=_headers(user))
                leads = await client.get(f"{API_URL}/v1/leads", headers=_headers(user))
                _assert(dashboard.status_code == 200 and leads.status_code == 200, "fresh_user_pages_unavailable")
                _assert(dashboard.json()["data"]["totalLeadsDiscovered"] == 0, "fresh_user_dashboard_not_empty")
                _assert(leads.json()["data"] == [], "fresh_user_has_unrelated_leads")

        await _case("Scenario A fresh accounts have genuinely empty dashboard and leads", fresh_users_case)

        scans: dict[str, dict] = {}
        leads_by_user: dict[str, list[dict]] = {}

        async def pipeline_and_scoring_case() -> None:
            scans["a_first"] = await _create_scan(client, USER_A)
            scan_a = await _wait_scan(client, USER_A, scans["a_first"]["id"])
            _assert(scan_a["status"] == "completed", "fixture_scan_not_completed")
            _assert(scan_a["total_places"] == 3 and scan_a["enriched_count"] == 3 and scan_a["scored_count"] == 3, "fixture_pipeline_counts_wrong")
            response = await client.get(f"{API_URL}/v1/scans/{scan_a['id']}/leads", headers=_headers(USER_A))
            leads_by_user["a"] = response.json()["data"]
            _assert(response.status_code == 200 and len(leads_by_user["a"]) == 3, "scan_membership_not_visible")
            by_name = {lead["name"]: lead for lead in leads_by_user["a"]}
            _assert(all("country" in lead and "formatted_address" in lead for lead in leads_by_user["a"]), "scan_leads_missing_location_fields")
            for name in ("Fixture Dental Office", "Fixture Corner Cafe", "Fixture Neighborhood Dental"):
                _assert(name in by_name, "fixture_record_missing")
            detail_absent = (await client.get(
                f"{API_URL}/v1/leads/{by_name['Fixture Dental Office']['id']}",
                params={"scan_id": scan_a["id"]}, headers=_headers(USER_A),
            )).json()["data"]
            detail_unknown = (await client.get(
                f"{API_URL}/v1/leads/{by_name['Fixture Corner Cafe']['id']}",
                params={"scan_id": scan_a["id"]}, headers=_headers(USER_A),
            )).json()["data"]
            detail_present = (await client.get(
                f"{API_URL}/v1/leads/{by_name['Fixture Neighborhood Dental']['id']}",
                params={"scan_id": scan_a["id"]}, headers=_headers(USER_A),
            )).json()["data"]
            _assert(detail_absent["website_status"] == "absent", "verified_website_absence_lost")
            _assert(detail_unknown["website_status"] == "unknown", "unknown_website_provenance_lost")
            _assert(detail_present["website_status"] == "present", "present_website_provenance_lost")
            names_absent = {rule["name"] for rule in detail_absent["fired_rules"]}
            names_unknown = {rule["name"] for rule in detail_unknown["fired_rules"]}
            names_present = {rule["name"] for rule in detail_present["fired_rules"]}
            _assert("No Website" in names_absent and "No Website" not in names_unknown and "No Website" not in names_present, "website_signal_semantics_wrong")
            _assert("Low Rating" not in names_unknown and "Low Review Count" not in names_unknown, "unknown_metrics_scored_as_pain")
            _assert("Low Rating" in names_present and "Low Review Count" in names_present, "known_low_metrics_not_scored")
            _assert(all(0 <= item["score"] <= 100 for item in leads_by_user["a"]), "normalized_score_out_of_bounds")
            rule_sets = (await client.get(f"{API_URL}/v1/rule-sets", headers=_headers(USER_A))).json()["data"]
            default_id = next(row["id"] for row in rule_sets if row["is_default"])
            custom = await client.post(f"{API_URL}/v1/rule-sets", json={"name": "Fixture scoring version"}, headers=_headers(USER_A))
            custom_id = custom.json()["data"]["id"]
            await client.post(f"{API_URL}/v1/rule-sets/{custom_id}/rules", json={
                "name": "Low rating test", "type": "threshold", "field": "rating",
                "operator": "less_than", "value": "3.5", "weight": 80, "is_enabled": True,
            }, headers=_headers(USER_A))
            await client.post(f"{API_URL}/v1/rule-sets/{custom_id}/rules", json={
                "name": "Disabled absence test", "type": "boolean", "field": "website",
                "operator": "is_null", "value": None, "weight": 20, "is_enabled": False,
            }, headers=_headers(USER_A))
            await client.patch(f"{API_URL}/v1/rule-sets/{custom_id}", json={"is_default": True}, headers=_headers(USER_A))
            scans["a_custom"] = await _create_scan(client, USER_A, rule_set_id=custom_id)
            custom_scan = await _wait_scan(client, USER_A, scans["a_custom"]["id"])
            _assert(custom_scan["status"] == "completed", "custom_rule_scan_failed")
            custom_leads = (await client.get(f"{API_URL}/v1/scans/{custom_scan['id']}/leads", headers=_headers(USER_A))).json()["data"]
            low_rating = next(row for row in custom_leads if row["name"] == "Fixture Neighborhood Dental")
            low_unknown = next(row for row in custom_leads if row["name"] == "Fixture Corner Cafe")
            _assert(low_rating["score"] == 100, "custom_rule_weight_not_respected")
            _assert(low_unknown["score"] == 0, "missing_rating_created_score")
            custom_detail = (await client.get(
                f"{API_URL}/v1/leads/{low_rating['id']}", params={"scan_id": custom_scan["id"]}, headers=_headers(USER_A)
            )).json()["data"]
            custom_rule_names = {rule["name"] for rule in custom_detail["fired_rules"]}
            _assert(custom_rule_names == {"Low rating test"}, "disabled_rule_fired")
            _assert(custom_detail["raw_score"] == 80 and custom_detail["max_possible"] == 80, "score_breakdown_mismatch")

            scans["a_repeat"] = await _create_scan(client, USER_A)
            repeated = await _wait_scan(client, USER_A, scans["a_repeat"]["id"])
            _assert(repeated["status"] == "completed", "repeat_scan_failed")
            count_engine = create_async_engine(APP_DB_URL)
            async with count_engine.connect() as connection:
                await connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(USER_A)})
                place_count = await connection.scalar(text("SELECT count(*) FROM places WHERE user_id=:uid"), {"uid": str(USER_A)})
                member_count = await connection.scalar(text("SELECT count(*) FROM search_session_places m JOIN search_sessions s ON s.id=m.session_id WHERE s.user_id=:uid"), {"uid": str(USER_A)})
                score_count = await connection.scalar(text("SELECT count(*) FROM lead_scores ls JOIN places p ON p.id=ls.place_id WHERE p.user_id=:uid"), {"uid": str(USER_A)})
                sources = (await connection.execute(text("SELECT DISTINCT source_provider FROM places WHERE user_id=:uid"), {"uid": str(USER_A)})).scalars().all()
                _assert(int(place_count) == 3 and int(member_count) == 9 and int(score_count) == 6, "dedup_or_membership_counts_wrong")
                _assert(set(sources) == {"fixture"}, "provider_provenance_mismatch")
                versions = await connection.execute(text("SELECT rule_set_id, rule_snapshot FROM search_sessions WHERE id IN (:first,:custom) ORDER BY id"), {"first": UUID(scans["a_first"]["id"]), "custom": UUID(scans["a_custom"]["id"])})
                snapshots = versions.all()
                _assert(len(snapshots) == 2 and snapshots[0][0] != snapshots[1][0], "rule_version_not_traceable")
                await connection.commit()
            await count_engine.dispose()

        await _case("Scenarios B and D real worker persistence scoring and idempotent memberships", pipeline_and_scoring_case)

        async def two_user_isolation_case() -> None:
            scans["b_first"] = await _create_scan(client, USER_B)
            scan_b = await _wait_scan(client, USER_B, scans["b_first"]["id"])
            _assert(scan_b["status"] == "completed", "user_b_scan_not_completed")
            leads_by_user["b"] = (await client.get(f"{API_URL}/v1/scans/{scan_b['id']}/leads", headers=_headers(USER_B))).json()["data"]
            _assert(len(leads_by_user["b"]) == 3, "user_b_fixture_data_missing")
            b_place = leads_by_user["b"][0]["id"]
            rs_b = (await client.get(f"{API_URL}/v1/rule-sets", headers=_headers(USER_B))).json()["data"]
            b_default = next(row["id"] for row in rs_b if row["is_default"])
            cross_scan = await client.post(f"{API_URL}/v1/scans", json={
                "query": "dentists", "city": "Austin, TX", "mock_data_mode": True, "rule_set_id": b_default,
            }, headers=_headers(USER_A))
            _assert(cross_scan.status_code == 404, "cross_user_rule_set_reference_allowed")
            for path in (
                f"/v1/scans/{scan_b['id']}",
                f"/v1/scans/{scan_b['id']}/leads",
                f"/v1/leads/{b_place}",
                f"/v1/leads/{b_place}?scan_id={scan_b['id']}",
                f"/v1/rule-sets/{b_default}/rules",
            ):
                result = await client.get(f"{API_URL}{path}", headers=_headers(USER_A))
                _assert(result.status_code == 404, "cross_user_read_succeeded")
            cancel = await client.post(f"{API_URL}/v1/scans/{scan_b['id']}/cancel", headers=_headers(USER_A))
            _assert(cancel.status_code == 404, "cross_user_scan_cancel_succeeded")
            change = await client.patch(f"{API_URL}/v1/leads/{b_place}/status", json={"status": "contacted"}, headers=_headers(USER_A))
            _assert(change.status_code == 404, "cross_user_lead_mutation_succeeded")

            campaign = await client.post(f"{API_URL}/v1/campaigns", json={"name": "Bob fixture campaign"}, headers=_headers(USER_B))
            campaign_id = campaign.json()["data"]["id"]
            add = await client.post(f"{API_URL}/v1/campaigns/{campaign_id}/leads", json={"place_ids": [b_place]}, headers=_headers(USER_B))
            _assert(add.status_code == 200, "campaign_setup_failed")
            _assert((await client.get(f"{API_URL}/v1/campaigns/{campaign_id}/leads", headers=_headers(USER_A))).status_code == 404, "cross_user_campaign_read_succeeded")
            _assert((await client.post(f"{API_URL}/v1/campaigns/{campaign_id}/leads", json={"place_ids": [b_place]}, headers=_headers(USER_A))).status_code == 404, "cross_user_campaign_mutation_succeeded")

            suppression = await client.post(f"{API_URL}/v1/suppression", json={"place_id": b_place, "reason": "fixture isolation check"}, headers=_headers(USER_B))
            suppression_id = suppression.json()["data"]["id"]
            _assert(suppression.status_code == 200, "suppression_setup_failed")
            _assert((await client.delete(f"{API_URL}/v1/suppression/{suppression_id}", headers=_headers(USER_A))).status_code == 404, "cross_user_suppression_delete_succeeded")

            export = await client.post(f"{API_URL}/v1/exports", json={"place_ids": [b_place]}, headers=_headers(USER_B))
            export_id = export.json()["data"]["id"]
            _assert(export.status_code == 200, "fixture_export_setup_failed")
            _assert((await client.get(f"{API_URL}/v1/exports/{export_id}/download", headers=_headers(USER_A))).status_code == 404, "cross_user_export_read_succeeded")
            _assert((await client.post(f"{API_URL}/v1/exports", json={"place_ids": [b_place]}, headers=_headers(USER_A))).status_code == 404, "cross_user_export_create_succeeded")

            dash_a = (await client.get(f"{API_URL}/v1/dashboard/stats", headers=_headers(USER_A))).json()["data"]
            dash_b = (await client.get(f"{API_URL}/v1/dashboard/stats", headers=_headers(USER_B))).json()["data"]
            _assert(dash_a["totalLeadsDiscovered"] == 3 and dash_b["totalLeadsDiscovered"] == 3, "dashboard_tenant_counts_mixed")

        await _case("G08 two-user API isolation across scans leads rules campaigns suppressions and exports", two_user_isolation_case)

        async def discovery_options_and_import_case() -> None:
            options_response = await client.get(f"{API_URL}/v1/discovery/options", headers=_headers(USER_C))
            _assert(options_response.status_code == 200, "discovery_options_unavailable")
            options = options_response.json()["data"]
            providers = {item["id"]: item for item in options["providers"]}
            _assert(providers["overture_places"]["enabled"], "overture_provider_disabled")
            _assert(not providers["google_places"]["enabled"], "google_provider_option_enabled")
            _assert(options["release"] == "2026-11-18.0", "overture_release_not_pinned")
            _assert({item["id"] for item in options["categories"]} == {
                "dentists", "restaurants", "cafes", "plumbers", "roofers", "electricians",
                "auto_repair", "gyms", "beauty_salons", "real_estate_agencies",
            }, "discovery_category_catalog_incomplete")
            _assert({item["id"] for item in options["locations"]} == {"manchester_gb", "lahore_pk"}, "discovery_location_catalog_mismatch")
            template = await client.get(f"{API_URL}/v1/imports/template.csv", headers=_headers(USER_C))
            _assert(template.status_code == 200 and "Business Name" in template.text and "Source Information" in template.text, "import_template_unavailable")

            csv_data = (
                "Business Name,Website,Phone,Address,City,Country,Category,Source Information\n"
                "Integration Import Sample,,,1 Test Road,Sampletown,GB,Dentists,User supplied with documented permission\n"
                "Integration Import Sample,,,1 Test Road,Sampletown,GB,Dentists,User supplied with documented permission\n"
                ",,,2 Test Road,Sampletown,GB,Dentists,User supplied with documented permission\n"
            )

            async def create_preview() -> dict:
                response = await client.post(
                    f"{API_URL}/v1/imports/preview",
                    files={"file": ("integration.csv", csv_data, "text/csv")},
                    headers=_headers(USER_C),
                )
                _assert(response.status_code == 200, "csv_preview_failed")
                return response.json()["data"]

            first_preview = await create_preview()
            _assert(first_preview["valid_rows"] == 1 and len(first_preview["invalid_rows"]) == 2, "csv_preview_validation_counts_wrong")
            _assert("duplicate_in_file" in first_preview["invalid_rows"][0]["errors"], "csv_duplicate_not_reported")
            _assert("name_required" in first_preview["invalid_rows"][1]["errors"], "csv_required_field_error_missing")
            cross_tenant_preview = await client.get(f"{API_URL}/v1/imports/{first_preview['id']}", headers=_headers(USER_B))
            _assert(cross_tenant_preview.status_code == 404, "cross_tenant_import_preview_read_succeeded")
            denied = await client.post(
                f"{API_URL}/v1/imports/{first_preview['id']}/confirm",
                json={"permission_confirmed": False}, headers=_headers(USER_C),
            )
            _assert(denied.status_code == 422, "import_without_permission_attestation_accepted")

            confirmed = await client.post(
                f"{API_URL}/v1/imports/{first_preview['id']}/confirm",
                json={"permission_confirmed": True}, headers=_headers(USER_C),
            )
            _assert(confirmed.status_code == 200, "csv_import_confirmation_failed")
            first_job = await _wait_import(client, USER_C, first_preview["id"])
            _assert(first_job["status"] == "completed" and first_job["processed_rows"] == 1, "csv_import_worker_failed")
            first_scan_id = first_job["session_id"]
            first_leads = await client.get(f"{API_URL}/v1/scans/{first_scan_id}/leads", headers=_headers(USER_C))
            _assert(first_leads.status_code == 200 and len(first_leads.json()["data"]) == 1, "csv_import_scan_membership_missing")
            imported_id = first_leads.json()["data"][0]["id"]
            _assert(first_leads.json()["data"][0]["source_provider"] == "user_import", "csv_import_provenance_missing")
            _assert((await client.get(f"{API_URL}/v1/leads/{imported_id}", headers=_headers(USER_B))).status_code == 404, "cross_tenant_imported_lead_read_succeeded")

            second_preview = await create_preview()
            confirmed_again = await client.post(
                f"{API_URL}/v1/imports/{second_preview['id']}/confirm",
                json={"permission_confirmed": True}, headers=_headers(USER_C),
            )
            _assert(confirmed_again.status_code == 200, "repeat_import_confirmation_failed")
            second_job = await _wait_import(client, USER_C, second_preview["id"])
            _assert(second_job["status"] == "completed" and second_job["duplicate_rows"] == 1, "repeat_import_duplicate_not_detected")
            second_leads = await client.get(f"{API_URL}/v1/scans/{second_job['session_id']}/leads", headers=_headers(USER_C))
            _assert(len(second_leads.json()["data"]) == 1, "repeat_import_membership_missing")

            restricted = await client.post(
                f"{API_URL}/v1/imports/preview",
                files={"file": ("restricted.csv", "Business Name,Source Information\nRestricted Sample,Google Maps export\n", "text/csv")},
                headers=_headers(USER_C),
            )
            _assert(restricted.status_code == 200, "restricted_source_preview_failed")
            _assert("restricted_provider_import_denied" in restricted.json()["data"]["invalid_rows"][0]["errors"], "google_derived_csv_import_not_rejected")

            count_engine = create_async_engine(APP_DB_URL)
            try:
                async with count_engine.connect() as connection:
                    await connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(USER_C)})
                    place_count = await connection.scalar(text(
                        "SELECT count(*) FROM places WHERE user_id=:uid AND source_provider='user_import' AND name='Integration Import Sample'"
                    ), {"uid": str(USER_C)})
                    membership_count = await connection.scalar(text(
                        "SELECT count(*) FROM search_session_places s JOIN places p ON p.id=s.place_id "
                        "WHERE p.user_id=:uid AND p.source_provider='user_import' AND p.name='Integration Import Sample'"
                    ), {"uid": str(USER_C)})
            finally:
                await count_engine.dispose()
            _assert(int(place_count or 0) == 1 and int(membership_count or 0) == 2, "repeat_import_created_duplicate_or_lost_membership")

            # Deterministic policy/export fixture: the archive must carry the
            # complete CDLA terms beside the CSV, and formula-like cells must
            # stay inert when opened in a spreadsheet.
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_C)
                overture_place = Place(
                    user_id=USER_C, source_provider="overture_places", external_provider_id="test:overture-export",
                    name="=2+2", google_place_id=None, city="Sampletown", country="United Kingdom",
                    source_data_version="2026-11-18.0",
                    source_provenance={"provider": "overture_places", "sources": [{"dataset": "Meta"}, {"dataset": "Overture"}]},
                    applicable_licenses=["CDLA-Permissive-2.0"], license_id="CDLA-Permissive-2.0",
                    attribution="© Overture Maps Foundation; source data: Meta.",
                    retention_allowed=True, analysis_allowed=True, export_allowed=True,
                    field_states={"rating": "unknown", "website": "unknown"},
                )
                forged_google_place = Place(
                    user_id=USER_C, source_provider="google_places", external_provider_id="test:blocked-google",
                    name="Restricted source", google_place_id="test:blocked-google",
                    source_provenance={"provider": "google_places"}, license_id="legacy-approval-flag",
                    retention_allowed=True, analysis_allowed=True, export_allowed=True,
                )
                db.add_all([overture_place, forged_google_place])
                await db.commit()
                await db.refresh(overture_place)
                await db.refresh(forged_google_place)
                overture_export_id = str(overture_place.id)
                google_export_id = str(forged_google_place.id)

            archive_job = await client.post(
                f"{API_URL}/v1/exports", json={"place_ids": [overture_export_id]}, headers=_headers(USER_C),
            )
            _assert(
                archive_job.status_code == 200,
                f"overture_export_job_not_created:{archive_job.status_code}:{archive_job.text[:200]}",
            )
            archive_id = archive_job.json()["data"]["id"]
            finished_export = await _wait_export(client, USER_C, archive_id)
            _assert(finished_export["status"] == "completed", "overture_export_generation_failed")
            archive_download = await client.get(f"{API_URL}/v1/exports/{archive_id}/download", headers=_headers(USER_C))
            _assert(archive_download.status_code == 200 and archive_download.headers.get("content-type", "").startswith("application/zip"), "overture_export_archive_not_ready")
            with zipfile.ZipFile(io.BytesIO(archive_download.content)) as bundle:
                names = set(bundle.namelist())
                _assert({"businesses.csv", "NOTICES.txt", "CDLA-Permissive-2.0.txt"}.issubset(names), "required_overture_license_notice_missing")
                agreement = bundle.read("CDLA-Permissive-2.0.txt").decode("utf-8")
                rows = list(csv.reader(io.StringIO(bundle.read("businesses.csv").decode("utf-8-sig"))))
            _assert("2.1. A Data Recipient may share Data" in agreement, "full_cdla_text_not_in_export")
            _assert(rows[1][0] == "'=2+2", "csv_formula_injection_not_escaped")
            blocked_export = await client.post(
                f"{API_URL}/v1/exports", json={"place_ids": [google_export_id]}, headers=_headers(USER_C),
            )
            _assert(blocked_export.status_code == 409, "google_export_allowed_by_mutable_flags")

        await _case("Phase 1C discovery options and tenant-scoped CSV import validation persistence and deduplication", discovery_options_and_import_case)

        async def provider_failure_case() -> None:
            for query, expected in (
                ("fixture timeout", "provider_timeout"),
                ("fixture rate limit", "provider_rate_limited"),
                ("fixture invalid credentials", "provider_credentials_invalid"),
                ("fixture malformed response", "provider_invalid_response"),
            ):
                record = await _create_scan(client, USER_A, query)
                result = await _wait_scan(client, USER_A, record["id"])
                _assert(result["status"] == "failed" and result["error_code"] == expected, "provider_failure_state_wrong")
            empty_record = await _create_scan(client, USER_A, "fixture empty")
            empty_result = await _wait_scan(client, USER_A, empty_record["id"])
            _assert(empty_result["status"] == "completed" and empty_result["total_places"] == 0 and empty_result["scored_count"] == 0, "empty_provider_result_wrong")
            blocked_live = await client.post(f"{API_URL}/v1/scans", json={
                "query": "dentists", "city": "Austin, TX", "mock_data_mode": False,
            }, headers=_headers(USER_A))
            live_status = await _wait_scan(client, USER_A, blocked_live.json()["data"]["id"])
            _assert(live_status["status"] == "failed" and live_status["error_code"] == "provider_storage_not_approved", "live_google_policy_gate_not_enforced")
            enrichment_scan = await _create_scan(client, USER_A, "fixture enrichment failure")
            enrichment_result = await _wait_scan(client, USER_A, enrichment_scan["id"])
            _assert(enrichment_result["status"] == "completed", "enrichment_failure_failed_entire_scan")
            result_leads = (await client.get(f"{API_URL}/v1/scans/{enrichment_scan['id']}/leads", headers=_headers(USER_A))).json()["data"]
            failed_site = next(item for item in result_leads if item["name"] == "Fixture Neighborhood Dental")
            detail = (await client.get(f"{API_URL}/v1/leads/{failed_site['id']}", params={"scan_id": enrichment_scan["id"]}, headers=_headers(USER_A))).json()["data"]
            _assert(detail["enrichment"]["success"] is False and detail["enrichment"]["error_code"] == "website_unavailable", "enrichment_failure_not_persisted")
            _assert("No Booking Form" not in {item["name"] for item in detail["fired_rules"]}, "failed_enrichment_created_false_signal")

        await _case("Scenario E provider errors empty results enrichment failures and Google policy gate", provider_failure_case)

        website_audit_ids: dict[str, str] = {}
        async def website_intelligence_case() -> None:
            neighborhood = next(row for row in leads_by_user["a"] if row["name"] == "Fixture Neighborhood Dental")
            unknown = next(row for row in leads_by_user["a"] if row["name"] == "Fixture Corner Cafe")
            no_site = await client.post(
                f"{API_URL}/v1/leads/{unknown['id']}/website-audits", headers=_headers(USER_A),
            )
            _assert(no_site.status_code == 409, "unknown_website_started_without_candidate")
            wrong_tenant_edit = await client.patch(
                f"{API_URL}/v1/leads/{neighborhood['id']}/website",
                json={"website_url": "https://opportunity.example.test/"}, headers=_headers(USER_B),
            )
            _assert(wrong_tenant_edit.status_code == 404, "cross_tenant_website_candidate_edit_succeeded")
            associated = await client.patch(
                f"{API_URL}/v1/leads/{neighborhood['id']}/website",
                json={"website_url": "https://slow.example.test/"}, headers=_headers(USER_A),
            )
            _assert(associated.status_code == 200, "manual_website_candidate_rejected")
            association = associated.json()["data"]
            _assert(association["website_source"] == "user" and association["website_association_status"] == "user_supplied", "manual_candidate_provenance_missing")
            listed = await client.get(f"{API_URL}/v1/leads/{neighborhood['id']}/website-audits", headers=_headers(USER_A))
            _assert(listed.status_code == 200 and listed.json()["data"] == [], "new_audit_history_not_empty")

            concurrent_starts = await asyncio.gather(*[
                client.post(f"{API_URL}/v1/leads/{neighborhood['id']}/website-audits", headers=_headers(USER_A))
                for _ in range(2)
            ])
            accepted_starts = [response for response in concurrent_starts if response.status_code == 202]
            rejected_starts = [response for response in concurrent_starts if response.status_code == 409]
            response_summary = [
                {"status": response.status_code, "detail": response.json().get("detail"), "audit_status": response.json().get("data", {}).get("status")}
                for response in concurrent_starts
            ]
            _assert(len(accepted_starts) == 1 and len(rejected_starts) == 1, f"concurrent_duplicate_active_website_audit_not_serialized:{response_summary}")
            audit_id = accepted_starts[0].json()["data"]["id"]
            website_audit_ids["primary"] = audit_id
            hidden_audit = await client.get(f"{API_URL}/v1/website-audits/{audit_id}", headers=_headers(USER_B))
            _assert(hidden_audit.status_code == 404, "cross_tenant_website_audit_read_succeeded")
            audit = await _wait_website_audit(client, USER_A, audit_id)
            _assert(audit["status"] == "completed" and audit["identity_status"] == "verified_official", f"fixture_audit_terminal_or_identity_state_wrong:{audit['status']}:{audit['identity_status']}:{audit.get('error_code')}")
            _assert(0 < len(audit["pages"]) <= 5, "website_page_limit_not_respected")
            codes = {row["finding_code"] for row in audit["findings"]}
            _assert({"mobile.viewport_meta.missing", "seo.meta_description.missing", "capability.booking_link.not_detected"}.issubset(codes), "evidence_findings_missing")
            expected_public_email = "hello" + chr(64) + "fixture.example.test"
            _assert(any(row["contact_type"] == "business_email" and row["value"] == expected_public_email for row in audit["contacts"]), "public_general_email_not_extracted")
            finding_ids = {row["id"] for row in audit["findings"]}
            _assert(all(set(row["evidence_finding_ids"]).issubset(finding_ids) and row["evidence_finding_ids"] for row in audit["recommendations"]), "recommendation_evidence_ids_invalid")
            history = await client.get(f"{API_URL}/v1/leads/{neighborhood['id']}/website-audits", headers=_headers(USER_A))
            _assert(history.status_code == 200 and len(history.json()["data"]) == 1, "website_audit_history_missing")
            filtered = await client.get(f"{API_URL}/v1/leads", params={"website_audit_status": "completed", "finding_category": "mobile"}, headers=_headers(USER_A))
            _assert(filtered.status_code == 200 and any(row["id"] == neighborhood["id"] for row in filtered.json()["data"]), "website_finding_lead_filter_failed")

            repeated = await client.post(f"{API_URL}/v1/leads/{neighborhood['id']}/website-audits", headers=_headers(USER_A))
            _assert(repeated.status_code == 202 and repeated.json()["data"]["id"] != audit_id, "repeat_audit_not_created_as_new_record")
            repeated_result = await _wait_website_audit(client, USER_A, repeated.json()["data"]["id"])
            _assert(repeated_result["status"] == "completed", "repeat_audit_did_not_reach_completed_terminal_state")
            repeated_history = await client.get(f"{API_URL}/v1/leads/{neighborhood['id']}/website-audits", headers=_headers(USER_A))
            _assert(len(repeated_history.json()["data"]) == 2, "repeat_audit_overwrote_history")

            slow_candidate = await client.patch(
                f"{API_URL}/v1/leads/{neighborhood['id']}/website",
                json={"website_url": "https://slow.example.test/"}, headers=_headers(USER_A),
            )
            _assert(slow_candidate.status_code == 200, "slow_fixture_website_candidate_rejected")
            interrupted = await client.post(f"{API_URL}/v1/leads/{neighborhood['id']}/website-audits", headers=_headers(USER_A))
            _assert(interrupted.status_code == 202, "worker_interruption_audit_not_queued")
            interrupted_id = interrupted.json()["data"]["id"]
            deadline = time.monotonic() + 10
            state = None
            while time.monotonic() < deadline:
                state_response = await client.get(f"{API_URL}/v1/website-audits/{interrupted_id}", headers=_headers(USER_A))
                state = state_response.json()["data"] if state_response.status_code == 200 else None
                if state and state["status"] == "running":
                    break
                await asyncio.sleep(0.05)
            _assert(state and state["status"] == "running", "worker_interruption_audit_never_started")
            _stop("worker", force=True)
            _start_worker()
            await _wait_worker()
            recovered = await _wait_website_audit(client, USER_A, interrupted_id, timeout=45)
            _assert(recovered["status"] == "completed", "website_audit_worker_interruption_not_recovered")

            _stop("worker")
            queued = await client.post(f"{API_URL}/v1/leads/{neighborhood['id']}/website-audits", headers=_headers(USER_A))
            _assert(queued.status_code == 202, "cancel_fixture_audit_not_queued")
            queued_id = queued.json()["data"]["id"]
            canceled = await client.post(f"{API_URL}/v1/website-audits/{queued_id}/cancel", headers=_headers(USER_A))
            _assert(canceled.status_code == 200 and canceled.json()["data"]["cancel_requested"], "website_audit_cancel_not_requested")
            _start_worker()
            await _wait_worker()
            canceled_result = await _wait_website_audit(client, USER_A, queued_id)
            _assert(canceled_result["status"] == "cancelled", "queued_website_audit_cancel_not_terminal")

        await _case("Phase 2 bounded website audit evidence history cancellation and tenant checks", website_intelligence_case)

        async def concurrency_and_cancel_case() -> None:
            async def submit(user: UUID, query: str = "dentists") -> dict:
                return await _create_scan(client, user, query)
            simultaneous = await asyncio.gather(submit(USER_A), submit(USER_A), submit(USER_B), submit(USER_B))
            finished = await asyncio.gather(*[_wait_scan(client, user, item["id"]) for user, item in zip((USER_A, USER_A, USER_B, USER_B), simultaneous)])
            _assert(all(row["status"] == "completed" for row in finished), "simultaneous_scans_failed")
            async with create_async_engine(APP_DB_URL).connect() as connection:
                await connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(USER_A)})
                _assert(int(await connection.scalar(text("SELECT count(*) FROM places WHERE user_id=:uid"), {"uid": str(USER_A)})) == 3, "same_user_concurrency_duplicated_places")
                await connection.commit()

            _stop("worker")
            queued = await _create_scan(client, USER_C)
            await asyncio.sleep(0.35)
            pending = (await client.get(f"{API_URL}/v1/scans/{queued['id']}", headers=_headers(USER_C))).json()["data"]
            _assert(pending["status"] == "pending", "worker_unavailable_did_not_leave_queued_scan")
            canceled = await client.post(f"{API_URL}/v1/scans/{queued['id']}/cancel", headers=_headers(USER_C))
            _assert(canceled.status_code == 200 and canceled.json()["data"]["status"] == "cancelled", "pending_scan_cancel_failed")
            _start_worker()
            await _wait_worker()
            await asyncio.sleep(0.5)
            after = (await client.get(f"{API_URL}/v1/scans/{queued['id']}", headers=_headers(USER_C))).json()["data"]
            _assert(after["status"] == "cancelled" and after["total_places"] == 0, "cancelled_pending_job_was_processed")

            active = await _create_scan(client, USER_C, "fixture slow")
            deadline = time.monotonic() + 10
            active_state = None
            while time.monotonic() < deadline:
                active_state = (await client.get(f"{API_URL}/v1/scans/{active['id']}", headers=_headers(USER_C))).json()["data"]
                if active_state["status"] == "gathering":
                    break
                await asyncio.sleep(0.05)
            _assert(active_state and active_state["status"] == "gathering", f"slow_scan_never_started:{active_state['status'] if active_state else 'missing'}:{active_state.get('error_code') if active_state else 'none'}")
            cancel_active = await client.post(f"{API_URL}/v1/scans/{active['id']}/cancel", headers=_headers(USER_C))
            _assert(cancel_active.status_code == 200, "active_cancel_request_failed")
            final = await _wait_scan(client, USER_C, active["id"], timeout=15)
            _assert(final["status"] == "cancelled", "active_scan_completed_after_cancel")

        await _case("Scenario F simultaneous same/different-user jobs and pending/active cancellation", concurrency_and_cancel_case)

        async def worker_crash_recovery_case() -> None:
            record = await _create_scan(client, USER_C, "fixture slow")
            deadline = time.monotonic() + 10
            while time.monotonic() < deadline:
                state = (await client.get(f"{API_URL}/v1/scans/{record['id']}", headers=_headers(USER_C))).json()["data"]
                if state["status"] == "gathering":
                    break
                await asyncio.sleep(0.05)
            _assert(state["status"] == "gathering", "crash_recovery_scan_never_started")
            _stop("worker", force=True)
            await asyncio.sleep(0.25)
            _start_worker()
            await _wait_worker()
            result = await _wait_scan(client, USER_C, record["id"], timeout=30)
            _assert(result["status"] == "completed" and result["scored_count"] == 3, "worker_crash_not_recovered")
            count_engine = create_async_engine(APP_DB_URL)
            async with count_engine.connect() as connection:
                await connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(USER_C)})
                places = await connection.scalar(text(
                    "SELECT count(*) FROM places WHERE user_id=:uid AND source_provider='fixture'"
                ), {"uid": str(USER_C)})
                members = await connection.scalar(text(
                    "SELECT count(*) FROM search_session_places WHERE session_id=:session_id"
                ), {"session_id": UUID(record["id"])})
                _assert(int(places) == 3 and int(members) == 3, "crash_recovery_created_duplicate_rows")
                await connection.commit()
            await count_engine.dispose()

        await _case("Scenario G killed worker redelivery and idempotent recovery", worker_crash_recovery_case)

        async def rls_case() -> None:
            await _database_catalog_check()
            await _direct_rls_check()

        await _case("G09 restricted PostgreSQL role forced RLS and transaction-local identity", rls_case)

        async def infrastructure_failures_case() -> None:
            shutdown = subprocess.run([REDIS_CLI, "-h", "127.0.0.1", "-p", REDISPORT, "shutdown"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=8)
            _assert(shutdown.returncode in {0, 1}, "isolated_redis_shutdown_failed")
            blocked = await client.post(f"{API_URL}/v1/scans", json={"query": "dentists", "city": "Austin, TX", "mock_data_mode": True}, headers=_headers(USER_C))
            _assert(blocked.status_code == 200, "redis_outage_api_request_unavailable")
            blocked_scan = blocked.json()["data"]
            _assert(blocked_scan["status"] == "failed" and blocked_scan["error_code"] == "worker_queue_unavailable", "redis_outage_not_recorded")
            redis_log = (EVIDENCE / "redis.log").open("a", encoding="utf-8")
            LOGS["redis"] = redis_log
            redis_proc = subprocess.Popen(
                [REDIS_SERVER, "--bind", "127.0.0.1", "--port", REDISPORT, "--protected-mode", "yes", "--dir", str(Path(os.environ["LEADMAP_REDIS_DATA"])), "--appendonly", "yes", "--daemonize", "no"],
                stdin=subprocess.DEVNULL, stdout=redis_log, stderr=subprocess.STDOUT, start_new_session=True,
            )
            PROCESSES["redis"] = redis_proc
            deadline = time.monotonic() + 12
            while time.monotonic() < deadline:
                ping = subprocess.run([REDIS_CLI, "-h", "127.0.0.1", "-p", REDISPORT, "ping"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
                if ping.returncode == 0 and ping.stdout.strip() == "PONG":
                    break
                await asyncio.sleep(0.2)
            _assert(ping.returncode == 0, "redis_did_not_recover")
            recovery = await _create_scan(client, USER_C)
            recovered_scan = await _wait_scan(client, USER_C, recovery["id"], timeout=25)
            _assert(recovered_scan["status"] == "completed", "queue_did_not_recover_after_redis_restart")

            pg_stop = subprocess.run([PG_CTL, "-D", str(PGDATA), "stop", "-m", "fast", "-w"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=15)
            _assert(pg_stop.returncode == 0, "isolated_database_stop_failed")
            unavailable = await client.get(f"{API_URL}/v1/dashboard/stats", headers=_headers(USER_C))
            _assert(unavailable.status_code >= 500, "database_outage_not_observed")
            options = f"-h 127.0.0.1 -p {PGPORT} -k {PGSOCKET}"
            pg_start = subprocess.run([PG_CTL, "-D", str(PGDATA), "-l", str(RUNTIME / "postgres.log"), "-o", options, "start", "-w"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=25)
            _assert(pg_start.returncode == 0, "isolated_database_restart_failed")
            await _wait_http(client, f"{API_URL}/ready", timeout=25)
            restored = await client.get(f"{API_URL}/v1/scans/{recovery['id']}", headers=_headers(USER_C))
            _assert(restored.status_code == 200, "database_persistence_after_restart_failed")

        await _case("Scenario E isolated Redis/database outages and bounded recovery", infrastructure_failures_case)

        async def restart_persistence_case() -> None:
            record_id = scans.get("a_first", {}).get("id")
            _assert(bool(record_id), "persistence_scan_missing")
            _stop("api")
            _start_api()
            await _wait_http(client, f"{API_URL}/ready", timeout=20)
            result = await client.get(f"{API_URL}/v1/scans/{record_id}", headers=_headers(USER_A))
            _assert(result.status_code == 200 and result.json()["data"]["status"] == "completed", "api_restart_lost_scan")
            _stop("worker")
            _start_worker()
            await _wait_worker()
            await asyncio.sleep(1.0)
            persisted = await client.get(f"{API_URL}/v1/scans/{record_id}/leads", headers=_headers(USER_A))
            _assert(persisted.status_code == 200 and len(persisted.json()["data"]) == 3, "worker_restart_lost_scan_membership")
            audit_id = website_audit_ids.get("primary")
            if audit_id:
                audit_after_restart = await client.get(f"{API_URL}/v1/website-audits/{audit_id}", headers=_headers(USER_A))
                _assert(audit_after_restart.status_code == 200 and audit_after_restart.json()["data"]["status"] == "completed", "website_audit_not_persisted_after_api_worker_restart")

        await _case("Scenario C API and worker process restart preserves database state", restart_persistence_case)

        if os.environ.get("LEADMAP_REAL_OVERTURE_PILOT") == "1":
            async def real_overture_pilot_case() -> None:
                targets = (
                    ("plumbers", "manchester_gb", "Manchester", "United Kingdom", "plumbing"),
                    ("roofers", "manchester_gb", "Manchester", "United Kingdom", "roofing"),
                    ("plumbers", "lahore_pk", "Lahore", "Pakistan", "plumbing"),
                    ("roofers", "lahore_pk", "Lahore", "Pakistan", "roofing"),
                )
                pilot_runs: list[dict] = []
                website_sample_rows: list[dict] = []
                website_preflight_rows: list[dict] = []
                selected_website_rows: list[dict] = []
                concurrency_check: dict | None = None
                missing_website_samples: list[dict] = []
                scan_ids: list[str] = []
                failed_provider_scan_ids: list[str] = []
                provider_retry_events: list[dict[str, str | int]] = []
                resource_report: dict | None = None
                WORKER_RESOURCE_SAMPLES.clear()
                WORKER_RSS_SAMPLES_KIB.clear()

                # The regression worker uses a five-second Redis visibility
                # timeout to exercise crash redelivery. Live provider queries
                # can take 45 seconds, so restart this isolated worker with a
                # visibility window longer than the task time budget to avoid
                # duplicate in-flight Overture and website requests.
                _stop("worker")
                _stop("api")
                _start_api(visibility_timeout=1800)
                await _wait_http(client, f"{API_URL}/ready", timeout=20)
                _start_worker(website_audit_fixture=True, visibility_timeout=1800)
                await _wait_worker()

                async def provider_counts() -> tuple[int, int, int]:
                    async with AsyncSessionLocal() as db:
                        db.info["rls_user_id"] = str(USER_A)
                        total = int(await db.scalar(text(
                            "SELECT count(*) FROM places WHERE user_id=:uid AND source_provider='overture_places'"
                        ), {"uid": str(USER_A)}) or 0)
                        distinct = int(await db.scalar(text(
                            "SELECT count(DISTINCT external_provider_id) FROM places WHERE user_id=:uid AND source_provider='overture_places'"
                        ), {"uid": str(USER_A)}) or 0)
                        size = int(await db.scalar(text("SELECT pg_total_relation_size('places')")) or 0)
                    return total, distinct, size

                async def create_live_scan(category: str, location_id: str, city: str) -> tuple[dict, str]:
                    result = None
                    scan = None
                    for attempt in range(2):
                        response = await client.post(f"{API_URL}/v1/scans", json={
                            "query": category.replace("_", " "),
                            "city": city,
                            "provider": "overture_places",
                            "category": category,
                            "location_id": location_id,
                            "max_results": 20,
                            "mock_data_mode": False,
                        }, headers=_headers(USER_A))
                        _assert(response.status_code == 200, "overture_pilot_scan_submit_failed")
                        scan = response.json()["data"]
                        result = await _wait_scan(client, USER_A, scan["id"], timeout=360, sample_resources=True)
                        if result["status"] == "completed":
                            break
                        if attempt == 0 and result.get("error_code") == "provider_timeout":
                            failed_provider_scan_ids.append(scan["id"])
                            provider_retry_events.append({
                                "category": category,
                                "location_id": location_id,
                                "failed_attempt_status": result["status"],
                                "failed_attempt": 1,
                                "error_code": "provider_timeout",
                                "retry_attempt": 2,
                            })
                            await asyncio.sleep(1)
                            continue
                        _assert(False, f"overture_pilot_scan_failed:{result.get('error_code') or 'unknown'}")
                    _assert(result is not None and scan is not None and result["status"] == "completed", "overture_pilot_scan_retry_failed")
                    leads_response = await client.get(
                        f"{API_URL}/v1/scans/{scan['id']}/leads?limit=100", headers=_headers(USER_A),
                    )
                    _assert(leads_response.status_code == 200, "overture_pilot_leads_unavailable")
                    return result, scan["id"]

                _, _, size_before = await provider_counts()
                for category, location_id, city, country, required_taxonomy in targets:
                    result, scan_id = await create_live_scan(category, location_id, city)
                    scan_ids.append(scan_id)
                    metadata = result.get("provider_metadata") or {}
                    response = await client.get(
                        f"{API_URL}/v1/scans/{scan_id}/leads?limit=100", headers=_headers(USER_A),
                    )
                    items = response.json()["data"]
                    _assert(result["total_places"] == len(items) and len(items) <= 20, "overture_pilot_result_cap_or_count_wrong")
                    relevant = [
                        row for row in items
                        if required_taxonomy in ([row.get("primary_category")] + row.get("secondary_categories", []))
                    ]
                    _assert(len(relevant) == len(items), "overture_pilot_category_mapping_mismatch")
                    _assert(all((row.get("city") or "").casefold() == city.casefold() for row in items), "overture_pilot_city_filter_mismatch")
                    _assert(all(row.get("country") == country for row in items), "overture_pilot_country_filter_mismatch")
                    west, south, east, north = metadata["bbox"]
                    _assert(all(
                        row.get("longitude") is not None and row.get("latitude") is not None
                        and west <= row["longitude"] <= east and south <= row["latitude"] <= north
                        for row in items
                    ), "overture_pilot_bounds_mismatch")
                    _assert(all(row.get("rating") is None and row.get("user_ratings_total") is None for row in items), "overture_pilot_metrics_fabricated")
                    website_rows = [row for row in items if isinstance(row.get("website"), str) and row["website"].startswith(("http://", "https://"))]
                    missing_website_count = sum(1 for row in items if not row.get("website") and row.get("website_status") == "unknown")
                    for sample_index, row in enumerate(website_rows, start=1):
                        website_sample_rows.append({
                            "sample_label": f"{city} {category} {sample_index}",
                            "category": category,
                            "location_id": location_id,
                            "city": city,
                            "business_name": row.get("name"),
                            "place_id": row.get("id"),
                            "provider_website_url": row.get("website"),
                            "website_source": row.get("website_source"),
                        })
                    unknown_rows = [row for row in items if not row.get("website") and row.get("website_status") == "unknown"]
                    for sample_index, row in enumerate(unknown_rows[:2], start=1):
                        missing_website_samples.append({
                            "category": category,
                            "location_id": location_id,
                            "city": city,
                            "place_id": row.get("id"),
                            "sample": sample_index,
                        })
                    for row in items:
                        fired = {rule.get("name") for rule in row.get("fired_rules", []) if isinstance(rule, dict)}
                        if row.get("rating") is None:
                            _assert("Low Rating" not in fired and "Low Review Count" not in fired, "missing_metrics_created_low_signal")
                        if row.get("website_status") == "unknown":
                            _assert("No Website" not in fired, "unknown_website_created_absence_signal")
                    persisted_count = len(items)
                    async with AsyncSessionLocal() as db:
                        db.info["rls_user_id"] = str(USER_A)
                        persisted_count = int(await db.scalar(text(
                            "SELECT count(*) FROM search_session_places WHERE session_id=:sid"
                        ), {"sid": scan_id}) or 0)
                        source_rows = (await db.execute(text(
                            "SELECT DISTINCT source->>'dataset' FROM places p "
                            "JOIN search_session_places m ON m.place_id=p.id "
                            "CROSS JOIN LATERAL jsonb_array_elements(p.source_provenance->'sources') source "
                            "WHERE m.session_id=:sid ORDER BY 1"
                        ), {"sid": scan_id})).scalars().all()
                    _assert(persisted_count == len(items), "overture_pilot_not_persisted_in_postgres")
                    worker_rss_kib = None
                    worker = PROCESSES.get("worker")
                    if worker and worker.poll() is None:
                        rss = subprocess.run(
                            ["ps", "-o", "rss=", "-p", str(worker.pid)],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=3,
                        )
                        if rss.returncode == 0 and rss.stdout.strip().isdigit():
                            worker_rss_kib = int(rss.stdout.strip())
                    pilot_runs.append({
                        "category": category,
                        "location_id": location_id,
                        "bbox": metadata.get("bbox"),
                        "release": metadata.get("release"),
                        "requested": 20,
                        "returned": len(items),
                        "relevant": len(relevant),
                        "duplicates_removed": metadata.get("duplicates_removed"),
                        "website_count": sum(bool(row.get("website")) for row in items),
                        "unknown_website_count": missing_website_count,
                        "phone_count": sum(bool(row.get("phone")) for row in items),
                        "query_seconds": metadata.get("query_seconds"),
                        "network_bytes": metadata.get("network_bytes"),
                        "temporary_files_bytes_at_query_end": metadata.get("temporary_files_bytes_at_query_end"),
                        "persisted_membership_count": persisted_count,
                        "source_datasets": source_rows,
                        "worker_rss_sampled_kib": worker_rss_kib,
                    })

                original_cohort = json.loads((ROOT / "docs/engineering/evidence/phase2/website-audit-pilot.json").read_text(encoding="utf-8"))
                original_hosts = {
                    (urlsplit(row.get("provider_website_url", "")).hostname or "").casefold().removeprefix("www.").rstrip(".")
                    for row in original_cohort.get("audits", []) if isinstance(row, dict)
                }

                def normalized_host(value: str) -> str:
                    return (urlsplit(value).hostname or "").casefold().removeprefix("www.").rstrip(".")

                eligible_by_group: dict[tuple[str, str], list[dict]] = {}
                selected_hosts: set[str] = set(original_hosts)
                # Preregistered selection: three eligible sites in each niche/location stratum.
                # Preflight checks only safe public DNS, robots policy, bounded HTML and transport;
                # it never considers analyzer findings or site quality.
                for category, location_id, _city, _country, _taxonomy in (
                    targets if os.environ.get("LEADMAP_REAL_WEBSITE_PILOT") == "1" else ()
                ):
                    group = (category, location_id)
                    eligible: list[dict] = []
                    candidates = [row for row in website_sample_rows if (row["category"], row["location_id"]) == group]
                    for candidate in candidates:
                        host = normalized_host(candidate["provider_website_url"])
                        if not host or host in original_hosts:
                            website_preflight_rows.append({
                                **candidate, "preflight_status": "excluded_original_cohort", "error_code": None,
                            })
                            continue
                        if host in selected_hosts:
                            website_preflight_rows.append({
                                **candidate, "preflight_status": "duplicate_host", "error_code": None,
                            })
                            continue
                        try:
                            async with SafeWebsiteClient() as inspector:
                                fetched = await inspector.fetch(candidate["provider_website_url"])
                            final_host = normalized_host(fetched.final_url)
                            if final_host in selected_hosts:
                                website_preflight_rows.append({
                                    **candidate, "preflight_status": "duplicate_final_host", "error_code": None,
                                    "http_status": fetched.status_code, "robots_status": fetched.robots_status,
                                })
                                continue
                            candidate = {
                                **candidate,
                                "preflight_final_url": fetched.final_url,
                                "preflight_status": "eligible",
                                "preflight_http_status": fetched.status_code,
                                "preflight_robots_status": fetched.robots_status,
                                "preflight_robots_policy": fetched.robots_policy,
                                "preflight_tls_verified": fetched.tls_verified,
                                "preflight_response_bytes": len(fetched.body),
                                "preflight_redirects": list(fetched.redirects),
                                "preflight_robots_redirects": list(fetched.robots_redirects),
                                "preflight_dns_resolutions": list(fetched.dns_resolutions),
                                "preflight_error_code": None,
                            }
                            selected_hosts.add(final_host)
                            eligible.append(candidate)
                            website_preflight_rows.append(candidate)
                        except WebsiteInspectionError as exc:
                            website_preflight_rows.append({
                                **candidate,
                                "preflight_status": "ineligible",
                                "preflight_error_code": exc.code,
                                "preflight_stage": exc.details.get("stage"),
                                "preflight_http_status": exc.details.get("http_status"),
                                "preflight_robots_status": exc.details.get("robots_status"),
                                "preflight_dns_resolutions": exc.details.get("dns_resolutions", []),
                            })
                        if len(eligible) >= 7:
                            break
                    eligible_by_group[group] = eligible

                for category, location_id, _city, _country, _taxonomy in targets:
                    selected_website_rows.extend(eligible_by_group.get((category, location_id), [])[:3])
                if len(selected_website_rows) < 12:
                    reserve = [row for category, location_id, _city, _country, _taxonomy in targets
                               for row in eligible_by_group.get((category, location_id), [])[3:]]
                    selected_website_rows.extend(reserve[:12 - len(selected_website_rows)])

                real_website_audits: list[dict] = []
                real_website_resources: list[dict[str, float | int]] = []
                if os.environ.get("LEADMAP_REAL_WEBSITE_PILOT") == "1":
                    # Never switch the shared queue from fixture mode to real
                    # HTTP while a fixture task is still pending or running.
                    drain_started = time.monotonic()
                    drain_deadline = drain_started + 180
                    last_drain_state = (None, None)
                    while time.monotonic() < drain_deadline:
                        async with AsyncSessionLocal() as db:
                            db.info["rls_user_id"] = str(USER_A)
                            active_fixture_audits = int(await db.scalar(text(
                                "SELECT count(*) FROM website_audits "
                                "WHERE user_id = ANY(:user_ids) AND status IN ('pending', 'running')"
                            ), {"user_ids": [USER_A, USER_B, USER_C, USER_D]}) or 0)
                        reservation_probe = subprocess.run(
                            [REDIS_CLI, "-h", "127.0.0.1", "-p", REDISPORT, "--raw", "ZCARD", "leadmap:website_audit:reservations"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5, check=False,
                        )
                        _assert(reservation_probe.returncode == 0 and reservation_probe.stdout.strip().isdigit(), "fixture_queue_reservation_probe_failed")
                        reservations = int(reservation_probe.stdout.strip())
                        last_drain_state = (active_fixture_audits, reservations)
                        if active_fixture_audits == 0 and reservations == 0:
                            break
                        await asyncio.sleep(0.5)
                    else:
                        raise AssertionError(
                            f"fixture_audit_queue_did_not_drain:db={last_drain_state[0]}:redis={last_drain_state[1]}"
                        )
                    fixture_drain = {
                        "status": "drained",
                        "wait_seconds": round(time.monotonic() - drain_started, 3),
                        "active_database_audits": 0,
                        "redis_reservations": 0,
                    }
                    _stop("worker")
                    _start_worker(website_audit_fixture=False, visibility_timeout=1800)
                    await _wait_worker()
                    async def finish_real_audit(sample: dict, audit_id: str, samples_for_audit: list[dict]) -> dict:
                        try:
                            audit = await _wait_website_audit(
                                client, USER_A, audit_id, timeout=150,
                                sample_resources=True, resource_samples=samples_for_audit,
                            )
                        except Exception as exc:
                            return {**sample, "audit_id": audit_id, "audit_status": "poll_failed", "error_code": type(exc).__name__}
                        findings = audit.get("findings", [])
                        code_by_id = {row["id"]: row["finding_code"] for row in findings}
                        return {
                            **sample,
                            "audit_id": audit["id"],
                            "audit_status": audit["status"],
                            "error_code": audit.get("error_code"),
                            "website_source": audit.get("website_source"),
                            "identity_status": audit.get("identity_status"),
                            "identity_confidence": audit.get("identity_confidence"),
                            "identity_evidence_types": [item.get("type") for item in audit.get("identity_evidence", [])],
                            "pages": audit.get("pages", []),
                            "analyzer_status": audit.get("analyzer_status", {}),
                            "finding_count": len(findings),
                            "findings": [{key: row.get(key) for key in ("finding_code", "category", "title", "observation_status", "severity", "evidence_confidence", "source_url", "observation")} for row in findings],
                            "contacts": [{"contact_type": row.get("contact_type"), "value": row.get("value"), "source_url": row.get("source_url")} for row in audit.get("contacts", [])],
                            "technology_observations": [{"finding_code": row.get("finding_code"), "title": row.get("title"), "evidence_confidence": row.get("evidence_confidence")} for row in findings if row.get("category") == "technology"],
                            "recommendations": [{
                                "service_category": row.get("service_category"),
                                "rationale": row.get("rationale"),
                                "evidence_finding_codes": sorted({code_by_id[value] for value in row.get("evidence_finding_ids", []) if value in code_by_id}),
                                "evidence_confidence": row.get("evidence_confidence"),
                                "inspection_limitations": row.get("inspection_limitations", []),
                            } for row in audit.get("recommendations", [])],
                            "duration_ms": (audit.get("metrics") or {}).get("duration_ms"),
                            "html_response_bytes": (audit.get("metrics") or {}).get("html_response_bytes"),
                            "application_response_bytes": (audit.get("metrics") or {}).get("application_response_bytes"),
                            "static_markup_incomplete": (audit.get("metrics") or {}).get("static_markup_incomplete"),
                            "sampled_worker_peak_rss_kib": max((row.get("rss_kib", 0) for row in samples_for_audit), default=None),
                            "sampled_worker_peak_cpu_percent": max((row.get("cpu_percent", 0) for row in samples_for_audit if "cpu_percent" in row), default=None),
                            "worker_resource_sample_count": len(samples_for_audit),
                        }

                    def redis_resource_sample() -> dict[str, int | None]:
                        memory = subprocess.run(
                            [REDIS_CLI, "-h", "127.0.0.1", "-p", REDISPORT, "--raw", "INFO", "memory"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5, check=False,
                        )
                        keys = subprocess.run(
                            [REDIS_CLI, "-h", "127.0.0.1", "-p", REDISPORT, "--raw", "DBSIZE"],
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5, check=False,
                        )
                        used_memory = next((
                            int(line.split(":", 1)[1]) for line in memory.stdout.splitlines()
                            if line.startswith("used_memory:") and line.split(":", 1)[1].isdigit()
                        ), None)
                        key_count = int(keys.stdout.strip()) if keys.returncode == 0 and keys.stdout.strip().isdigit() else None
                        return {"used_memory_bytes": used_memory, "database_key_count": key_count}

                    selected_eligible_count = len(selected_website_rows)
                    if selected_website_rows:
                        # Run one selected audit concurrently with a live Overture
                        # query, before consuming the per-user audit capacity.
                        concurrent_sample = selected_website_rows[0]
                        redis_before = redis_resource_sample()

                        async def tracked_overture_scan():
                            started_at = time.monotonic()
                            scan_result, scan_id = await create_live_scan("dentists", "manchester_gb", "Manchester")
                            ended_at = time.monotonic()
                            return scan_result, scan_id, started_at, ended_at

                        scan_task = asyncio.create_task(tracked_overture_scan())
                        await asyncio.sleep(0.35)
                        audit_started_at = time.monotonic()
                        audit_response = await client.post(
                            f"{API_URL}/v1/leads/{concurrent_sample['place_id']}/website-audits",
                            headers=_headers(USER_A),
                        )
                        if audit_response.status_code == 202:
                            audit_id = audit_response.json()["data"]["id"]
                            audit_samples: list[dict] = []

                            async def tracked_static_audit():
                                audit_result = await finish_real_audit(concurrent_sample, audit_id, audit_samples)
                                return audit_result, audit_started_at, time.monotonic()

                            (scan_result, concurrent_scan_id, scan_started_at, scan_ended_at), (
                                concurrent_audit_result, _audit_started_at, audit_ended_at,
                            ) = await asyncio.gather(scan_task, tracked_static_audit())
                            scan_ids.append(concurrent_scan_id)
                            real_website_audits.append(concurrent_audit_result)
                            selected_website_rows = selected_website_rows[1:]
                            overlap_seconds = max(0.0, min(scan_ended_at, audit_ended_at) - max(scan_started_at, audit_started_at))
                            concurrency_check = {
                                "overture_scan_category": "dentists",
                                "overture_scan_location_id": "manchester_gb",
                                "scan_status": scan_result.get("status"),
                                "website_audit_category": concurrent_sample["category"],
                                "website_audit_location_id": concurrent_sample["location_id"],
                                "website_audit_status": concurrent_audit_result.get("audit_status"),
                                "overlap_seconds": round(overlap_seconds, 3),
                                "tasks_overlapped": overlap_seconds > 0,
                                "worker_concurrency_limit": 2,
                                "sampled_worker_peak_rss_kib": max(WORKER_RSS_SAMPLES_KIB, default=None),
                                "sampled_worker_peak_cpu_percent": max((row.get("cpu_percent", 0) for row in WORKER_RESOURCE_SAMPLES if "cpu_percent" in row), default=None),
                                "worker_resource_sample_count": len(WORKER_RESOURCE_SAMPLES),
                                "redis_before": redis_before,
                                "redis_after": redis_resource_sample(),
                                "scan_membership_count": scan_result.get("total_places"),
                                "website_audit_persisted": bool(concurrent_audit_result.get("audit_id")),
                            }
                        else:
                            scan_result, concurrent_scan_id, _started_at, _ended_at = await scan_task
                            scan_ids.append(concurrent_scan_id)
                            real_website_audits.append({
                                **concurrent_sample,
                                "audit_status": "not_queued",
                                "queue_http_status": audit_response.status_code,
                                "error_code": "audit_not_queued",
                            })
                            concurrency_check = {
                                "scan_status": scan_result.get("status"),
                                "website_audit_queue_status": audit_response.status_code,
                                "tasks_overlapped": False,
                            }

                    # Submit at most the bounded three-user-audit limit at once.
                    # Wait for each batch and reservation release before continuing.
                    for batch_start in range(0, len(selected_website_rows), 3):
                        batch = selected_website_rows[batch_start:batch_start + 3]
                        pending_audits: list[tuple[dict, str, list[dict]]] = []
                        for sample in batch:
                            response = await client.post(
                                f"{API_URL}/v1/leads/{sample['place_id']}/website-audits",
                                headers=_headers(USER_A),
                            )
                            if response.status_code != 202:
                                real_website_audits.append({
                                    **sample,
                                    "audit_status": "not_queued",
                                    "queue_http_status": response.status_code,
                                    "error_code": "audit_not_queued",
                                })
                                continue
                            pending_audits.append((sample, response.json()["data"]["id"], []))
                        if pending_audits:
                            real_website_audits.extend(await asyncio.gather(*[
                                finish_real_audit(sample, audit_id, samples_for_audit)
                                for sample, audit_id, samples_for_audit in pending_audits
                            ]))
                            reservation_deadline = time.monotonic() + 5
                            reservations = None
                            while time.monotonic() < reservation_deadline:
                                reservation_probe = subprocess.run(
                                    [REDIS_CLI, "-h", "127.0.0.1", "-p", REDISPORT, "--raw", "ZCARD", "leadmap:website_audit:reservations"],
                                    stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=5, check=False,
                                )
                                _assert(reservation_probe.returncode == 0 and reservation_probe.stdout.strip().isdigit(), "website_audit_reservation_probe_failed")
                                reservations = int(reservation_probe.stdout.strip())
                                if reservations == 0:
                                    break
                                await asyncio.sleep(0.1)
                            _assert(reservations == 0, "website_audit_reservations_did_not_drain")

                    missing_website_checks: list[dict] = []
                    for sample in missing_website_samples:
                        response = await client.post(
                            f"{API_URL}/v1/leads/{sample['place_id']}/website-audits",
                            headers=_headers(USER_A),
                        )
                        passed_unknown = response.status_code == 409
                        _assert(passed_unknown, "live_unknown_website_was_not_rejected_as_unavailable")
                        missing_website_checks.append({
                            "category": sample["category"],
                            "location_id": sample["location_id"],
                            "city": sample["city"],
                            "sample": sample["sample"],
                            "http_status": response.status_code,
                            "status": "unknown_no_audit_created" if passed_unknown else "unexpected_response",
                        })

                    missing_counts = {f"{row['location_id']}:{row['category']}": row["unknown_website_count"] for row in pilot_runs}
                    raw_website_pilot = {
                        "provider": "Overture Maps Places; Places theme",
                        "cohort": "phase2b_validation",
                        "selection_criteria": "Pinned Overture release; plumbers and roofers in Manchester and Lahore; stable provider ordering; exclude all original Phase 2 hostnames; preflight public DNS, robots, TLS and bounded HTML only; audit all selected eligible sites without examining analyzer output during selection.",
                        "requested_sample_per_group": 3,
                        "selected_eligible_count": selected_eligible_count,
                        "fixture_queue_drain": fixture_drain,
                        "preflight_candidate_count": len(website_preflight_rows),
                        "preflight_results": [{
                            "category": row["category"], "location_id": row["location_id"],
                            "provider_website_url": row.get("provider_website_url"),
                            "preflight_final_url": row.get("preflight_final_url"),
                            "preflight_status": row.get("preflight_status"),
                            "preflight_error_code": row.get("preflight_error_code"),
                            "preflight_stage": row.get("preflight_stage"),
                            "preflight_http_status": row.get("preflight_http_status"),
                            "preflight_robots_status": row.get("preflight_robots_status"),
                            "preflight_robots_policy": row.get("preflight_robots_policy"),
                            "preflight_tls_verified": row.get("preflight_tls_verified"),
                            "preflight_response_bytes": row.get("preflight_response_bytes"),
                            "preflight_redirects": row.get("preflight_redirects", []),
                            "preflight_robots_redirects": row.get("preflight_robots_redirects", []),
                            "preflight_dns_resolutions": row.get("preflight_dns_resolutions", []),
                        } for row in website_preflight_rows],
                        "concurrency_check": concurrency_check,
                        "available_website_urls_by_category": {f"{row['location_id']}:{row['category']}": row["website_count"] for row in pilot_runs},
                        "unknown_website_count_by_category": missing_counts,
                        "missing_website_checks": missing_website_checks,
                        "sampled_audits": real_website_audits,
                        "resource_summary": {
                            "web_audit_worker_concurrency": 2,
                            "browser_process_count": 0,
                            "sampled_peak_worker_rss_kib": max(WORKER_RSS_SAMPLES_KIB, default=None),
                            "sampled_peak_worker_cpu_percent": max((row.get("cpu_percent", 0) for row in WORKER_RESOURCE_SAMPLES if "cpu_percent" in row), default=None),
                            "sampled_peak_api_rss_kib": max((row.get("api_rss_kib", 0) for row in WORKER_RESOURCE_SAMPLES if "api_rss_kib" in row), default=None),
                            "sampled_peak_api_cpu_percent": max((row.get("api_cpu_percent", 0) for row in WORKER_RESOURCE_SAMPLES if "api_cpu_percent" in row), default=None),
                            "worker_resource_sample_count": len(WORKER_RESOURCE_SAMPLES),
                            "html_response_bytes": sum(row.get("html_response_bytes") or 0 for row in real_website_audits),
                            "application_response_bytes": sum(row.get("application_response_bytes") or 0 for row in real_website_audits),
                            "raw_network_bytes": "not measured; HTTP body counts exclude headers, DNS, TLS and retransmission overhead",
                            "temporary_file_bytes": 0,
                            "browser_status": "disabled_unisolated",
                        },
                    }
                    (EVIDENCE / "real-website-audit-pilot.json").write_text(json.dumps(raw_website_pilot, indent=2) + "\n", encoding="utf-8")
                    resource_report = {
                        "provider": "Overture Maps Places; Places theme; DuckDB remote GeoParquet",
                        "release": "2026-11-18.0",
                        "duckdb_allocator_limit_mb": 512,
                        "duckdb_temp_limit_mb": 128,
                        "scan_runs": [{
                            "category": row["category"],
                            "location_id": row["location_id"],
                            "query_seconds": row.get("query_seconds"),
                            "worker_rss_sampled_kib": row.get("worker_rss_sampled_kib"),
                            "temporary_files_bytes_at_query_end": row.get("temporary_files_bytes_at_query_end"),
                            "cold_warm_context": "first bounded query in this worker session" if row is pilot_runs[0] else "subsequent bounded query in this worker session; different category or location",
                        } for row in pilot_runs],
                        "sampled_peak_worker_rss_kib": max(WORKER_RSS_SAMPLES_KIB, default=None),
                        "sampled_peak_worker_cpu_percent": max((row.get("cpu_percent", 0) for row in WORKER_RESOURCE_SAMPLES if "cpu_percent" in row), default=None),
                        "sampled_peak_api_rss_kib": max((row.get("api_rss_kib", 0) for row in WORKER_RESOURCE_SAMPLES if "api_rss_kib" in row), default=None),
                        "sampled_peak_api_cpu_percent": max((row.get("api_cpu_percent", 0) for row in WORKER_RESOURCE_SAMPLES if "api_cpu_percent" in row), default=None),
                        "resource_sample_count": len(WORKER_RESOURCE_SAMPLES),
                        "network_bytes": "unmeasured by DuckDB adapter",
                        "temporary_directory_removed_after_query": True,
                        "website_audits": raw_website_pilot["resource_summary"],
                        "concurrent_overture_scan_test": concurrency_check or {"tasks_overlapped": False, "status": "not_run"},
                    }
                    _stop("worker")
                    _start_worker(website_audit_fixture=True, visibility_timeout=1800)
                    await _wait_worker()

                total_before_repeat, distinct_before_repeat, _ = await provider_counts()
                repeated, repeated_scan_id = await create_live_scan("dentists", "manchester_gb", "Manchester")
                scan_ids.append(repeated_scan_id)
                repeated_metadata = repeated.get("provider_metadata") or {}
                repeat_worker_rss_kib = None
                worker = PROCESSES.get("worker")
                if worker and worker.poll() is None:
                    rss = subprocess.run(
                        ["ps", "-o", "rss=", "-p", str(worker.pid)],
                        stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=3,
                    )
                    if rss.returncode == 0 and rss.stdout.strip().isdigit():
                        repeat_worker_rss_kib = int(rss.stdout.strip())
                if resource_report is not None:
                    resource_report["warm_repeated_scan"] = {
                        "category": "dentists",
                        "location_id": "manchester_gb",
                        "query_seconds": repeated_metadata.get("query_seconds"),
                        "worker_rss_sampled_kib": repeat_worker_rss_kib,
                        "temporary_files_bytes_at_query_end": repeated_metadata.get("temporary_files_bytes_at_query_end"),
                        "returned": repeated.get("total_places"),
                        "context": "same category and location repeated in the same worker session",
                    }
                    resource_report["sampled_peak_worker_rss_kib"] = max(WORKER_RSS_SAMPLES_KIB, default=None)
                    resource_report["sampled_peak_worker_cpu_percent"] = max(
                        (row.get("cpu_percent", 0) for row in WORKER_RESOURCE_SAMPLES if "cpu_percent" in row),
                        default=None,
                    )
                    resource_report["resource_sample_count"] = len(WORKER_RESOURCE_SAMPLES)
                    (EVIDENCE / "resource-benchmark.json").write_text(json.dumps(resource_report, indent=2) + "\n", encoding="utf-8")
                total_after_repeat, distinct_after_repeat, size_after = await provider_counts()
                _assert(total_after_repeat == total_before_repeat and distinct_after_repeat == distinct_before_repeat, "overture_repeat_scan_created_duplicate_place")
                repeated_membership = await client.get(
                    f"{API_URL}/v1/scans/{repeated_scan_id}/leads?limit=100", headers=_headers(USER_A),
                )
                _assert(len(repeated_membership.json()["data"]) == repeated["total_places"], "overture_repeat_scan_membership_missing")

                _stop("api")
                _start_api()
                await _wait_http(client, f"{API_URL}/ready", timeout=25)
                _stop("worker")
                _start_worker()
                await _wait_worker()
                after_restart = []
                for scan_id in scan_ids:
                    restored = await client.get(f"{API_URL}/v1/scans/{scan_id}", headers=_headers(USER_A))
                    _assert(restored.status_code == 200 and restored.json()["data"]["status"] == "completed", "overture_scan_not_persisted_after_restart")
                    rows_after = await client.get(f"{API_URL}/v1/scans/{scan_id}/leads?limit=100", headers=_headers(USER_A))
                    _assert(rows_after.status_code == 200, "overture_membership_unavailable_after_restart")
                    after_restart.append(len(rows_after.json()["data"]))
                failed_retry_persistence = 0
                for scan_id in failed_provider_scan_ids:
                    restored = await client.get(f"{API_URL}/v1/scans/{scan_id}", headers=_headers(USER_A))
                    scan = restored.json().get("data", {}) if restored.status_code == 200 else {}
                    _assert(
                        scan.get("status") == "failed" and scan.get("error_code") == "provider_timeout",
                        "overture_timeout_attempt_not_persisted_after_restart",
                    )
                    failed_retry_persistence += 1
                async with AsyncSessionLocal() as db:
                    db.info["rls_user_id"] = str(USER_A)
                    total_after_restart = int(await db.scalar(text(
                        "SELECT count(*) FROM places WHERE user_id=:uid AND source_provider='overture_places'"
                    ), {"uid": str(USER_A)}) or 0)
                _assert(total_after_restart == total_after_repeat, "overture_records_missing_after_restart")

                pilot = {
                    "release": "2026-11-18.0",
                    "provider": "Overture Maps Places; Places theme; DuckDB remote GeoParquet",
                    "runs": pilot_runs,
                    "provider_retry_events": provider_retry_events,
                    "failed_retry_attempts_persisted": failed_retry_persistence,
                    "repeated_dentist_scan": {
                        "returned": repeated["total_places"],
                        "places_before": total_before_repeat,
                        "places_after": total_after_repeat,
                        "distinct_provider_ids_before": distinct_before_repeat,
                        "distinct_provider_ids_after": distinct_after_repeat,
                        "query_seconds": repeated_metadata.get("query_seconds"),
                        "worker_rss_sampled_kib": repeat_worker_rss_kib,
                        "temporary_files_bytes_at_query_end": repeated_metadata.get("temporary_files_bytes_at_query_end"),
                    },
                    "places_relation_bytes_before": size_before,
                    "places_relation_bytes_after": size_after,
                    "restart_membership_counts": after_restart,
                    "restart_persistence": "PASS",
                    "network_bytes": "unmeasured by DuckDB adapter",
                    "duckdb_memory_limit_mb": 512,
                    "duckdb_temp_limit_mb": 128,
                    "temporary_directory_removed_after_query": True,
                }
                (EVIDENCE / "real-overture-pilot.json").write_text(json.dumps(pilot, indent=2) + "\n", encoding="utf-8")

            await _case("Phase 1C live Overture pilot queries persists deduplicates and survives API worker restart", real_overture_pilot_case)

        async def browser_case() -> None:
            env = os.environ.copy()
            env["LEADMAP_API_URL"] = API_URL
            env["LEADMAP_AUTH_URL"] = AUTH_URL
            env["LEADMAP_EVIDENCE_DIR"] = str(EVIDENCE)
            script = ROOT / "scripts" / "browser_e2e.mjs"
            completed = subprocess.run(["node", str(script)], cwd=str(ROOT), env=env, timeout=180, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
            (EVIDENCE / "browser-run.log").write_text(completed.stdout, encoding="utf-8")
            if completed.returncode != 0:
                for line in completed.stdout.splitlines():
                    if line.startswith("FAIL | browser E2E | "):
                        reason = line.split("|", 2)[-1].strip()
                        if reason.replace(":", "").replace("_", "").replace("-", "").replace(" ", "").isalnum():
                            raise AssertionError(f"browser_e2e_failed:{reason}")
                raise AssertionError("browser_e2e_failed")
            for line in completed.stdout.splitlines():
                if line.startswith(("PASS |", "SCREENSHOT |", "NETWORK |")):
                    _emit(line)

        await _case("Scenario H real browser login scan filters detail refresh logout and account switch", browser_case)

    # Write only redacted counts and statuses. Worker task arguments and auth headers are excluded.
    worker_log = (EVIDENCE / "worker.log").read_text(encoding="utf-8", errors="replace") if (EVIDENCE / "worker.log").exists() else ""
    summary = {
        "worker_received_task_count": worker_log.count(" received"),
        "worker_completed_task_count": worker_log.count("succeeded"),
        "worker_provider_failure_count": worker_log.count("scan_provider_failed"),
        "worker_failure_count": worker_log.count("scan_worker_failed"),
        "google_places_storage_approved": False,
        "scenarios": RESULTS,
    }
    (EVIDENCE / "integration-summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")


async def main() -> int:
    try:
        _start_auth()
        _start_api()
        _start_worker()
        await _wait_worker()
        await _run_cases()
    except Exception as exc:
        RESULTS.append({"scenario": "runner", "status": "FAIL", "reason": type(exc).__name__})
        _emit(f"FAIL | integration runner | {type(exc).__name__}")
    finally:
        _stop("worker")
        _stop("api")
        _stop("auth")
        redis_proc = PROCESSES.get("redis")
        if redis_proc and redis_proc.poll() is None:
            redis_proc.terminate()
            try:
                redis_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                redis_proc.kill()
        for handle in LOGS.values():
            try:
                handle.close()
            except Exception:
                pass
        summary = {"scenarios": RESULTS}
        (EVIDENCE / "integration-results.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    failed = [item for item in RESULTS if item["status"] != "PASS"]
    _emit(f"INTEGRATION_RESULT | passed={len(RESULTS) - len(failed)} failed={len(failed)}")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
