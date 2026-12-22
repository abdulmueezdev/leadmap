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
import shutil
import subprocess
import statistics
import sys
import time
import traceback
import zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Awaitable, Callable
from unittest.mock import patch
from uuid import UUID, uuid4

import httpx
import jwt
from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine
from app.core.database import AsyncSessionLocal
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
    SuppressionEntry,
)
from app.services.regional_discovery import (
    RegionalIndexError,
    regional_index_status,
    search_many as search_regional_index,
)
from app.services.regional_index_integrity import entry_sha256, ordered_index_sha256
from app.services.overture_places import normalize_feature
import app.services.regional_index_manager as regional_index_manager
from app.services.regional_index_manager import canonical_digest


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
REGIONAL_OPERATOR_DB_URL = os.environ["LEADMAP_REGIONAL_OPERATOR_DATABASE_URL"]

RESULTS: list[dict[str, str]] = []
PROSPECTS_BY_USER: dict[str, str] = {}
COMMERCIAL_BY_USER: dict[str, dict[str, str]] = {}
PROCESSES: dict[str, subprocess.Popen] = {}
# Normal integration jobs must not become visible again before their task limit.
# A short visibility window is reserved for the two explicit redelivery cases.
DEFAULT_VISIBILITY_TIMEOUT_SECONDS = 1800
REDELIVERY_TEST_VISIBILITY_TIMEOUT_SECONDS = 20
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


def _env_for_app(*, website_audit_fixture: bool = True,
                 visibility_timeout: int = DEFAULT_VISIBILITY_TIMEOUT_SECONDS) -> dict[str, str]:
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


def _start_api(*, visibility_timeout: int = DEFAULT_VISIBILITY_TIMEOUT_SECONDS,
               website_audit_fixture: bool = True) -> subprocess.Popen:
    process = _process(
        "api",
        [str(PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", os.environ.get("LEADMAP_APIPORT", "8000"), "--no-access-log", "--log-level", "warning"],
        cwd=BACKEND,
        env=_env_for_app(visibility_timeout=visibility_timeout, website_audit_fixture=website_audit_fixture),
        log_name="api.log",
    )
    return process


def _start_worker(*, website_audit_fixture: bool = True,
                  visibility_timeout: int = DEFAULT_VISIBILITY_TIMEOUT_SECONDS) -> subprocess.Popen:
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
        # SQLSTATE is stable and safe to publish in the sanitized scenario
        # summary; it helps distinguish SQL programming errors without logging
        # SQL text, parameters, connection data, or driver messages.
        original = getattr(exc, "orig", None)
        sqlstate = getattr(original, "sqlstate", None) or getattr(original, "pgcode", None)
        if isinstance(sqlstate, str) and len(sqlstate) == 5 and sqlstate.isalnum():
            reason = f"{reason}:sqlstate_{sqlstate}"
        test_line = next((frame.lineno for frame in reversed(traceback.extract_tb(exc.__traceback__))
                          if Path(frame.filename).resolve() == Path(__file__).resolve()), None)
        if test_line is not None:
            reason += f":e2e_line_{test_line}"
        if isinstance(exc, RegionalIndexError):
            reason = exc.code
            failure_kind = exc.metadata.get("failure_kind")
            if isinstance(failure_kind, str) and failure_kind.isidentifier() and len(failure_kind) <= 80:
                reason += f":{failure_kind}"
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


async def _wait_scan_started(client: httpx.AsyncClient, user_id: UUID, scan_id: str, timeout: float = 10) -> dict:
    deadline = time.monotonic() + timeout
    last_state = "not_polled"
    while time.monotonic() < deadline:
        response = await client.get(f"{API_URL}/v1/scans/{scan_id}", headers=_headers(user_id))
        _assert(response.status_code == 200, "scan_start_poll_failed")
        scan = response.json()["data"]
        last_state = f"{scan['status']}:{scan.get('error_code') or 'none'}"
        if scan.get("started_at"):
            return scan
        if scan["status"] in {"completed", "failed", "cancelled"}:
            raise AssertionError(f"scan_terminal_without_start:{last_state}")
        await asyncio.sleep(0.05)
    raise AssertionError(f"scan_start_not_persisted_within_bound:{last_state}")


async def _wait_fixture_marker(path: Path, timeout: float = 10) -> None:
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        if path.is_file():
            return
        await asyncio.sleep(0.025)
    raise AssertionError("integration_barrier_not_reached_within_bound")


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

            await connection.execute(text("SELECT set_config('app.user_id', :uid, true)"), {"uid": str(USER_A)})
            visible_prospects = await connection.scalar(text("SELECT count(*) FROM prospects"))
            hidden_cross_tenant = await connection.scalar(
                text("SELECT count(*) FROM prospects WHERE user_id=:uid"), {"uid": str(USER_B)},
            )
            _assert(int(visible_prospects) >= 1 and int(hidden_cross_tenant) == 0,
                    "prospect_rls_select_isolation_failed")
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
                "WHERE n.nspname='public' AND c.relkind='r' "
                "AND c.relname NOT IN ('alembic_version', 'regional_storage_attestations')"
            ))).all()
            policies = await connection.scalar(text(
                "SELECT count(*) FROM pg_policies WHERE schemaname='public'"
            ))
            _assert(len(rows) == 34 and all(row[1] and row[2] for row in rows), "rls_catalog_mismatch")
            _assert(int(policies or 0) == 58, "rls_policy_count_mismatch")
            revision_privileges = (await connection.execute(text(
                "SELECT has_table_privilege(current_user, 'proposal_revisions', 'SELECT'), "
                "has_table_privilege(current_user, 'proposal_revisions', 'INSERT'), "
                "has_table_privilege(current_user, 'proposal_revisions', 'UPDATE'), "
                "has_table_privilege(current_user, 'proposal_revisions', 'DELETE')"
            ))).one()
            _assert(revision_privileges == (True, True, False, False), "proposal_revision_not_append_only")
            memberships = (await connection.execute(text(
                "SELECT pg_has_role('leadmap_app', 'leadmap_regional_index_ingestor', 'MEMBER'), "
                "pg_has_role('leadmap_regional_operator', 'leadmap_regional_index_ingestor', 'MEMBER')"
            ))).one()
            _assert(not memberships[0] and memberships[1], "regional_operator_membership_mismatch")
            attestation_access = await connection.execute(text(
                "SELECT has_table_privilege(current_user, 'public.regional_storage_attestations', 'SELECT'), "
                "has_table_privilege(current_user, 'public.regional_storage_attestations', 'INSERT'), "
                "has_table_privilege(current_user, 'public.regional_storage_attestations', 'UPDATE'), "
                "has_table_privilege(current_user, 'public.regional_storage_attestations', 'DELETE')"
            ))
            _assert(not any(attestation_access.one()), "app_role_can_access_storage_attestation")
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
        _assert(revision == "b7c4f0e2a931", "database_revision_mismatch")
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

        async def prospect_workflow_case() -> None:
            place = leads_by_user["a"][0]
            place_id = place["id"]
            created = await client.post(f"{API_URL}/v1/prospects/from-place/{place_id}", headers=_headers(USER_A))
            _assert(created.status_code == 200 and created.json()["meta"]["created"] is True,
                    "prospect_save_failed")
            prospect = created.json()["data"]
            prospect_id = prospect["id"]
            PROSPECTS_BY_USER["a"] = prospect_id
            duplicate = await client.post(f"{API_URL}/v1/prospects/from-place/{place_id}", headers=_headers(USER_A))
            _assert(duplicate.status_code == 200 and duplicate.json()["meta"]["created"] is False
                    and duplicate.json()["data"]["id"] == prospect_id, "prospect_save_not_idempotent")
            _assert(prospect["stage"] == "saved_for_research" and prospect["priority"] == "normal",
                    "prospect_default_state_wrong")

            invalid_transition = await client.post(
                f"{API_URL}/v1/prospects/{prospect_id}/stage",
                json={"stage": "contacted", "version": 1}, headers=_headers(USER_A),
            )
            _assert(invalid_transition.status_code == 422, "prospect_automatic_contact_transition_allowed")
            for expected, stage in ((2, "research_in_progress"), (3, "research_reviewed"),
                                    (4, "contact_planned"), (5, "contacted")):
                result = await client.post(
                    f"{API_URL}/v1/prospects/{prospect_id}/stage",
                    json={"stage": stage, "version": expected - 1}, headers=_headers(USER_A),
                )
                _assert(result.status_code == 200 and result.json()["data"]["stage"] == stage
                        and result.json()["data"]["version"] == expected,
                        "manual_prospect_transition_failed")
            _assert((await client.post(
                f"{API_URL}/v1/prospects/{prospect_id}/stage",
                json={"stage": "won", "version": 5}, headers=_headers(USER_A),
            )).status_code == 422, "prospect_transition_graph_bypassed")

            follow_up = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
            updated = await client.patch(f"{API_URL}/v1/prospects/{prospect_id}", json={
                "version": 5, "priority": "high", "service_interests": ["new_website_development"],
                "next_action": "Review the current business website.", "follow_up_at": follow_up,
            }, headers=_headers(USER_A))
            _assert(updated.status_code == 200 and updated.json()["data"]["version"] == 6
                    and updated.json()["data"]["priority"] == "high"
                    and updated.json()["data"]["service_interests"] == ["new_website_development"],
                    "prospect_details_not_persisted")
            _assert(updated.json()["data"]["user_entered_fields_are_independent_evidence"] is False,
                    "prospect_user_fields_mislabeled_as_evidence")
            stale = await client.patch(f"{API_URL}/v1/prospects/{prospect_id}", json={
                "version": 5, "priority": "low",
            }, headers=_headers(USER_A))
            _assert(stale.status_code == 409, "stale_prospect_update_not_rejected")
            naive = await client.patch(f"{API_URL}/v1/prospects/{prospect_id}", json={
                "version": 6, "follow_up_at": "2027-01-01T12:00:00",
            }, headers=_headers(USER_A))
            _assert(naive.status_code == 422, "timezone_free_follow_up_accepted")
            invalid_service = await client.patch(f"{API_URL}/v1/prospects/{prospect_id}", json={
                "version": 6, "service_interests": ["unapproved_service"],
            }, headers=_headers(USER_A))
            _assert(invalid_service.status_code == 422, "unapproved_prospect_service_accepted")

            note = await client.post(f"{API_URL}/v1/prospects/{prospect_id}/notes", json={
                "note": "Synthetic test note: verify the source date before deciding the next step.",
            }, headers=_headers(USER_A))
            _assert(note.status_code == 200, "prospect_note_write_failed")
            detail = await client.get(f"{API_URL}/v1/prospects/{prospect_id}", headers=_headers(USER_A))
            _assert(detail.status_code == 200 and detail.json()["data"]["activity"][0]["event_type"] == "note_added"
                    and detail.json()["data"]["activity"][0]["source"] == "user_entered",
                    "prospect_activity_source_not_clear")
            _assert(detail.json()["data"]["business"]["source_provider"] == "fixture",
                    "prospect_source_provenance_missing")
            filter_result = await client.get(
                f"{API_URL}/v1/prospects", params={"service": "new_website_development", "search": "Fixture"},
                headers=_headers(USER_A),
            )
            _assert(filter_result.status_code == 200 and any(item["id"] == prospect_id for item in filter_result.json()["data"]),
                    "prospect_search_filter_failed")
            dashboard = await client.get(f"{API_URL}/v1/prospects/dashboard", headers=_headers(USER_A))
            dashboard_data = dashboard.json()["data"] if dashboard.status_code == 200 else {}
            _assert(dashboard.status_code == 200 and dashboard_data["active_prospects"] == 1
                    and dashboard_data["stage_counts"]["contacted"] == 1
                    and dashboard_data["upcoming_follow_ups"] == 1
                    and dashboard_data["prospects_requiring_research"] == 0
                    and dashboard_data["draft_proposal_count"] == 0
                    and len(dashboard_data["recently_updated_prospects"]) == 1
                    and dashboard_data["recently_updated_prospects"][0]["place_id"] == str(place_id)
                    and len(dashboard_data["research_next_actions"]) == 1
                    and dashboard_data["research_next_actions"][0]["source"] == "user_entered",
                    "prospect_dashboard_counts_wrong")
            other_dashboard = await client.get(f"{API_URL}/v1/prospects/dashboard", headers=_headers(USER_B))
            _assert(other_dashboard.status_code == 200
                    and all(item["place_id"] != str(place_id)
                            for item in other_dashboard.json()["data"]["recently_updated_prospects"])
                    and all(item["place_id"] != str(place_id)
                            for item in other_dashboard.json()["data"]["draft_proposals"]),
                    "prospect_dashboard_cross_tenant_data_leak")

            research = await client.get(f"{API_URL}/v1/prospects/{prospect_id}/commercial-research",
                                        headers=_headers(USER_A))
            _assert(research.status_code == 200, "commercial_research_read_failed")
            research_data = research.json()["data"]
            _assert(len(research_data["recommendations"]) == 9
                    and research_data["qualification_thresholds_unchanged"] is True,
                    "commercial_catalog_or_threshold_contract_wrong")
            _assert(not research_data["verified_observations"], "fixture_record_claimed_verified_website_findings")
            _assert(all(row["state"] in {"insufficient_evidence", "not_applicable"}
                        for row in research_data["recommendations"]), "weak_fixture_evidence_became_recommendation")

            preference_update = await client.patch(f"{API_URL}/v1/prospects/{prospect_id}", json={
                "version": detail.json()["data"]["version"],
                "service_interests": ["online_ordering"],
                "dismissed_suggestions": ["website_redesign"],
                "project_considerations": "Synthetic planning note; confirm order workflow before scope.",
            }, headers=_headers(USER_A))
            _assert(preference_update.status_code == 200
                    and preference_update.json()["data"]["service_interests"] == ["online_ordering"]
                    and preference_update.json()["data"]["dismissed_suggestions"] == ["website_redesign"],
                    "commercial_preferences_not_persisted")

            plan_response = await client.post(f"{API_URL}/v1/prospects/{prospect_id}/project-plans", json={
                "title": "Synthetic restaurant project plan",
                "selected_services": ["online_ordering", "contact_inquiry_improvements"],
            }, headers=_headers(USER_A))
            _assert(plan_response.status_code == 201, "commercial_project_plan_create_failed")
            plan = plan_response.json()["data"]
            plan_id = plan["id"]
            _assert(plan["content"]["selected_services"] == ["online_ordering", "contact_inquiry_improvements"]
                    and all("Possible" in item for item in plan["content"]["deliverables"]),
                    "project_template_misrepresented_need")
            changed_plan = await client.patch(f"{API_URL}/v1/project-plans/{plan_id}", json={
                "version": 1, "title": "Synthetic scoped ordering plan",
                "content": {**plan["content"], "objectives": ["Document current order channels before proposing changes."]},
            }, headers=_headers(USER_A))
            _assert(changed_plan.status_code == 200 and changed_plan.json()["data"]["version"] == 2,
                    "project_plan_version_update_failed")
            stale_plan = await client.patch(f"{API_URL}/v1/project-plans/{plan_id}", json={
                "version": 1, "title": "Stale overwrite",
            }, headers=_headers(USER_A))
            _assert(stale_plan.status_code == 409, "stale_project_plan_update_not_rejected")
            archived_plan = await client.patch(f"{API_URL}/v1/project-plans/{plan_id}", json={
                "version": 2, "archived": True,
            }, headers=_headers(USER_A))
            _assert(archived_plan.status_code == 200 and archived_plan.json()["data"]["archived"],
                    "project_plan_archive_failed")
            restored_plan = await client.patch(f"{API_URL}/v1/project-plans/{plan_id}", json={
                "version": 3, "archived": False,
            }, headers=_headers(USER_A))
            _assert(restored_plan.status_code == 200 and not restored_plan.json()["data"]["archived"],
                    "project_plan_restore_failed")

            proposal_response = await client.post(f"{API_URL}/v1/prospects/{prospect_id}/proposals", json={
                "title": "Synthetic draft proposal", "project_plan_id": plan_id,
                "status": "draft",
                "content": {
                    "client_overview": "Synthetic owner supplied overview, not verified.",
                    "objectives": ["Confirm the current ordering workflow."],
                    "assumptions": ["No new order channel is assumed."],
                    "questions_for_confirmation": ["Which order channels are currently used?"],
                    "scope": ["Document confirmed requirements."],
                    "deliverables": ["A confirmed requirements note."],
                    "timeline": [{"title": "Discovery", "description": "Confirm scope.", "duration": "To be agreed"}],
                    "exclusions": ["No live orders or payment setup."],
                    "next_steps": ["Review assumptions before preparing."],
                },
                "pricing": {
                    "currency": "PKR",
                    "items": [{"label": "Synthetic estimate", "service": "online_ordering",
                               "billing_type": "hourly", "amount": "1000.25", "quantity": "1.5"}],
                    "discount": {"mode": "percent", "value": "10"},
                    "tax": {"mode": "amount", "value": "100.01"},
                    "payment_milestones": [{"label": "Start", "percent": "50"}],
                },
            }, headers=_headers(USER_A))
            _assert(proposal_response.status_code == 201, "commercial_proposal_create_failed")
            proposal = proposal_response.json()["data"]
            proposal_id = proposal["id"]
            COMMERCIAL_BY_USER["a"] = {"plan": plan_id, "proposal": proposal_id}
            _assert(proposal["version"] == 1 and proposal["status"] == "draft"
                    and proposal["totals"]["total_minor"] == 145035
                    and proposal["totals"]["recurring_minor_by_period"] == {},
                    "proposal_price_or_default_status_wrong")
            _assert(not proposal["verified_observations"] and proposal["requires_review"] is False,
                    "proposal_claimed_unavailable_evidence")
            _assert("business" not in proposal["evidence"] and "name" not in proposal["evidence"],
                    "proposal_saved_business_record_copy")
            editable_verified = await client.patch(f"{API_URL}/v1/proposals/{proposal_id}", json={
                "version": 1, "verified_observations": ["Editable unsupported claim"],
            }, headers=_headers(USER_A))
            _assert(editable_verified.status_code == 422, "verified_observations_were_editable")
            invalid_discount = await client.post(f"{API_URL}/v1/commercial/pricing-preview", json={
                "currency": "USD", "items": [{"label": "Small", "amount": "1"}],
                "discount": {"mode": "amount", "value": "2"},
            }, headers=_headers(USER_A))
            _assert(invalid_discount.status_code == 422, "overdiscount_accepted")
            negative_pricing = await client.post(f"{API_URL}/v1/commercial/pricing-preview", json={
                "items": [{"label": "Negative", "amount": "-1"}],
            }, headers=_headers(USER_A))
            _assert(negative_pricing.status_code == 422, "negative_price_accepted")

            revised = await client.patch(f"{API_URL}/v1/proposals/{proposal_id}", json={
                "version": 1, "status": "prepared",
                "content": {**proposal["content"], "next_steps": ["Confirm the open questions before agreement."]},
            }, headers=_headers(USER_A))
            _assert(revised.status_code == 200 and revised.json()["data"]["version"] == 2
                    and revised.json()["data"]["status"] == "prepared",
                    "proposal_revision_save_failed")
            stale_proposal = await client.patch(f"{API_URL}/v1/proposals/{proposal_id}", json={
                "version": 1, "title": "Stale overwrite",
            }, headers=_headers(USER_A))
            _assert(stale_proposal.status_code == 409, "stale_proposal_update_not_rejected")
            archived_proposal = await client.patch(f"{API_URL}/v1/proposals/{proposal_id}", json={
                "version": 2, "archived": True,
            }, headers=_headers(USER_A))
            _assert(archived_proposal.status_code == 200 and archived_proposal.json()["data"]["archived"],
                    "proposal_archive_failed")
            restored_proposal = await client.patch(f"{API_URL}/v1/proposals/{proposal_id}", json={
                "version": 3, "archived": False,
            }, headers=_headers(USER_A))
            _assert(restored_proposal.status_code == 200 and not restored_proposal.json()["data"]["archived"],
                    "proposal_restore_failed")
            history = await client.get(f"{API_URL}/v1/proposals/{proposal_id}/revisions", headers=_headers(USER_A))
            _assert(history.status_code == 200 and [row["version"] for row in history.json()["data"]] == [4, 3, 2, 1],
                    "proposal_revision_history_missing")
            revision_id = history.json()["data"][0]["id"]
            immutable_update_blocked = False
            immutable_delete_blocked = False
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                try:
                    await db.execute(text("UPDATE proposal_revisions SET version=99 WHERE id=:id"),
                                     {"id": UUID(revision_id)})
                    await db.commit()
                except Exception:
                    await db.rollback()
                    immutable_update_blocked = True
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                try:
                    await db.execute(text("DELETE FROM proposal_revisions WHERE id=:id"),
                                     {"id": UUID(revision_id)})
                    await db.commit()
                except Exception:
                    await db.rollback()
                    immutable_delete_blocked = True
            _assert(immutable_update_blocked and immutable_delete_blocked,
                    "proposal_revision_history_mutable")
            copied = await client.post(f"{API_URL}/v1/proposals/{proposal_id}/duplicate", headers=_headers(USER_A))
            _assert(copied.status_code == 201 and copied.json()["data"]["status"] == "draft"
                    and copied.json()["data"]["version"] == 1,
                    "proposal_duplicate_not_a_new_draft")
            copied_id = copied.json()["data"]["id"]
            COMMERCIAL_BY_USER["a"]["copy"] = copied_id

            await client.delete(f"{API_URL}/v1/proposals/{copied_id}", headers=_headers(USER_A))
            COMMERCIAL_BY_USER["a"].pop("copy", None)

        await _case("Phase 4D canonical prospect save manual pipeline notes filters dashboard and concurrency", prospect_workflow_case)

        async def two_user_isolation_case() -> None:
            scans["b_first"] = await _create_scan(client, USER_B)
            scan_b = await _wait_scan(client, USER_B, scans["b_first"]["id"])
            _assert(scan_b["status"] == "completed", "user_b_scan_not_completed")
            leads_by_user["b"] = (await client.get(f"{API_URL}/v1/scans/{scan_b['id']}/leads", headers=_headers(USER_B))).json()["data"]
            _assert(len(leads_by_user["b"]) == 3, "user_b_fixture_data_missing")
            b_place = leads_by_user["b"][0]["id"]
            b_prospect = await client.post(f"{API_URL}/v1/prospects/from-place/{b_place}", headers=_headers(USER_B))
            _assert(b_prospect.status_code == 200 and b_prospect.json()["meta"]["created"] is True,
                    "user_b_prospect_setup_failed")
            b_prospect_id = b_prospect.json()["data"]["id"]
            PROSPECTS_BY_USER["b"] = b_prospect_id
            _assert((await client.get(f"{API_URL}/v1/prospects/{b_prospect_id}", headers=_headers(USER_A))).status_code == 404,
                    "cross_tenant_prospect_read_succeeded")
            b_plan_response = await client.post(f"{API_URL}/v1/prospects/{b_prospect_id}/project-plans", json={
                "title": "Synthetic tenant B plan", "selected_services": ["website_maintenance"],
            }, headers=_headers(USER_B))
            _assert(b_plan_response.status_code == 201, "tenant_b_project_plan_setup_failed")
            b_plan_id = b_plan_response.json()["data"]["id"]
            b_proposal_response = await client.post(f"{API_URL}/v1/prospects/{b_prospect_id}/proposals", json={
                "title": "Synthetic tenant B proposal", "project_plan_id": b_plan_id,
                "content": {"assumptions": ["Synthetic test only."]},
            }, headers=_headers(USER_B))
            _assert(b_proposal_response.status_code == 201, "tenant_b_proposal_setup_failed")
            b_proposal_id = b_proposal_response.json()["data"]["id"]
            COMMERCIAL_BY_USER["b"] = {"plan": b_plan_id, "proposal": b_proposal_id}
            _assert((await client.get(f"{API_URL}/v1/project-plans/{b_plan_id}", headers=_headers(USER_A))).status_code == 404,
                    "cross_tenant_project_plan_read_succeeded")
            _assert((await client.get(f"{API_URL}/v1/proposals/{b_proposal_id}", headers=_headers(USER_A))).status_code == 404,
                    "cross_tenant_proposal_read_succeeded")
            _assert((await client.get(f"{API_URL}/v1/proposals/{b_proposal_id}/revisions", headers=_headers(USER_A))).status_code == 404,
                    "cross_tenant_proposal_history_read_succeeded")
            _assert((await client.post(f"{API_URL}/v1/prospects/{b_prospect_id}/stage",
                                       json={"stage": "research_in_progress", "version": 1},
                                       headers=_headers(USER_A))).status_code == 404,
                    "cross_tenant_prospect_mutation_succeeded")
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
            suppressed_detail = await client.get(f"{API_URL}/v1/leads/{b_place}", headers=_headers(USER_B))
            _assert(suppressed_detail.status_code == 200
                    and suppressed_detail.json()["data"]["suppressed"] is True
                    and suppressed_detail.json()["data"]["suppression_reason"] == "fixture isolation check",
                    "suppressed_detail_status_missing")
            visible_b = await client.get(f"{API_URL}/v1/leads", headers=_headers(USER_B))
            _assert(all(row["id"] != b_place for row in visible_b.json()["data"]), "suppressed_lead_visible_in_active_results")
            suppressed_prospects = await client.get(f"{API_URL}/v1/prospects", headers=_headers(USER_B))
            _assert(suppressed_prospects.status_code == 200
                    and all(row["place_id"] != b_place for row in suppressed_prospects.json()["data"])
                    and (await client.get(f"{API_URL}/v1/prospects/{b_prospect_id}", headers=_headers(USER_B))).status_code == 404,
                    "suppressed_prospect_visible")
            _assert((await client.get(f"{API_URL}/v1/proposals/{b_proposal_id}", headers=_headers(USER_B))).status_code == 404,
                    "suppressed_proposal_visible")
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

        async def regional_index_recovery_case() -> None:
            release = "2026-11-18.0"
            pilot_id = UUID("dd9d7001-8b1a-4ae5-a50e-a8e88db86b20")
            now = datetime.utcnow()

            async def set_synthetic_pilot_expiry(expires_at: datetime) -> None:
                # Control rows are intentionally read-only to the app role.
                # Exercise expiry through the separate operator login, which
                # inherits only the RLS-scoped regional ingestor capability.
                engine = create_async_engine(REGIONAL_OPERATOR_DB_URL)
                try:
                    sessions = async_sessionmaker(engine, expire_on_commit=False)
                    async with sessions() as operator_db:
                        control = await operator_db.get(
                            RegionalIndexControl, "lahore_pk", with_for_update=True,
                        )
                        _assert(control is not None, "synthetic_retention_control_missing")
                        control.pilot_expires_at = expires_at
                        await operator_db.commit()
                finally:
                    await engine.dispose()

            sources = [{"dataset": "meta", "license": "CDLA-Permissive-2.0", "property": ""}]
            provenance = {
                "provider": "overture_places", "release": release, "sources": sources,
                "source_datasets": ["meta"], "field_provenance": {"website": [], "phone": []},
            }
            records = [
                ("synthetic-000-suppressed-id", "Synthetic index fixture suppressed by identifier"),
                ("synthetic-001-suppressed-name", "Synthetic fixture suppressed by exact name"),
                *[(f"synthetic-{index:04d}-visible", f"Synthetic visible index fixture {index:04d}")
                  for index in range(2, 2002)],
            ]

            async def seed_synthetic_index() -> UUID:
                engine = create_async_engine(REGIONAL_OPERATOR_DB_URL)
                try:
                    sessions = async_sessionmaker(engine, expire_on_commit=False)
                    async with sessions() as operator_db:
                        revision = RegionalIndexRevision(
                            location_id="lahore_pk", source_provider="overture_places",
                            source_data_version=release, source_schema_version="v2.0.0", status="active",
                            record_count=len(records), candidate_count=len(records), policy_rejected=0, duplicates_removed=0,
                            manifest={}, activated_at=now,
                        )
                        operator_db.add(revision)
                        await operator_db.flush()
                        fixture_rows = []
                        for external_id, name in records:
                            entry = {
                                "revision_id": revision.id, "external_provider_id": external_id,
                                "name": name, "formatted_address": "Synthetic fixture address",
                                "city": "Lahore", "country": "Pakistan", "phone": None,
                                "phone_candidates": [], "phone_source_provenance": [], "website": None,
                                "website_candidates": [], "website_source_provenance": [],
                                "website_status": "unknown", "primary_category": "dentist",
                                "secondary_categories": [], "category_terms": ["dentist", "healthcare"],
                                "latitude": 31.5, "longitude": 74.2, "provider_confidence": 0.7,
                                "operating_status": "open", "source_provenance": provenance,
                                "applicable_licenses": ["CDLA-Permissive-2.0"],
                                "license_id": "CDLA-Permissive-2.0",
                                "attribution": "© Overture Maps Foundation; synthetic integration fixture.",
                                "field_states": {"website": "unknown", "phone": "unknown"},
                                "collected_at": now,
                            }
                            entry["record_sha256"] = entry_sha256(entry)
                            fixture_rows.append(RegionalIndexEntry(**entry))
                        operator_db.add_all(fixture_rows)
                        hashes = [(row.external_provider_id, row.record_sha256) for row in fixture_rows]
                        manifest = {
                            "location_id": "lahore_pk", "release": release, "schema_version": "v2.0.0",
                            "query_completed": True, "record_count": len(records),
                            "entries_sha256": ordered_index_sha256(sorted(hashes)),
                            "manual_refresh": True,
                        }
                        revision.manifest = manifest
                        revision.manifest_sha256 = canonical_digest(manifest)
                        operator_db.add(RegionalIndexControl(
                            location_id="lahore_pk", pilot_id=pilot_id,
                            current_revision_id=revision.id, status="active",
                            pilot_started_at=now, pilot_expires_at=now + timedelta(days=30),
                        ))
                        await operator_db.commit()
                        return revision.id
                finally:
                    await engine.dispose()

            original_revision_id = await seed_synthetic_index()

            async def pilot_suppression_audit_retention_case() -> None:
                test_provider_id = "synthetic-phase4d-suppression-audit-retention"
                test_reason = "synthetic phase4d retention verification"
                async with AsyncSessionLocal() as db:
                    db.info["rls_user_id"] = str(USER_A)
                    test_place = Place(
                        user_id=USER_A, source_provider="overture_places",
                        external_provider_id=test_provider_id, regional_pilot_id=pilot_id,
                        name="Synthetic suppression retention probe", city="Lahore", country="Pakistan",
                        primary_category="dentist", source_data_version=release,
                        source_provenance=provenance, applicable_licenses=["CDLA-Permissive-2.0"],
                        license_id="CDLA-Permissive-2.0", attribution="Synthetic test fixture",
                        retention_allowed=True, analysis_allowed=True, export_allowed=True,
                    )
                    db.add(test_place)
                    await db.commit()
                    test_place_id = test_place.id

                created = await client.post(
                    f"{API_URL}/v1/suppression", json={"place_id": str(test_place_id), "reason": test_reason},
                    headers=_headers(USER_A),
                )
                _assert(created.status_code == 200, "pilot_suppression_setup_failed")
                async with AsyncSessionLocal() as db:
                    db.info["rls_user_id"] = str(USER_A)
                    audit = await db.scalar(select(AuditLog).where(
                        AuditLog.user_id == USER_A, AuditLog.action == "suppression_created",
                        AuditLog.regional_pilot_id == pilot_id,
                        AuditLog.details["external_provider_id"].astext == test_provider_id,
                    ).order_by(AuditLog.created_at.desc()).limit(1))
                    _assert(audit is not None, "pilot_suppression_audit_not_retention_tagged")
                removed = await client.delete(
                    f"{API_URL}/v1/suppression/{created.json()['data']['id']}",
                    headers=_headers(USER_A),
                )
                _assert(removed.status_code == 200, "pilot_test_suppression_cleanup_failed")

            await pilot_suppression_audit_retention_case()
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                db.add_all([
                    SuppressionEntry(user_id=USER_A, source_provider="overture_places",
                                     external_provider_id="synthetic-000-suppressed-id",
                                     business_name=records[0][1], reason="synthetic test suppression"),
                    SuppressionEntry(user_id=USER_A, source_provider="overture_places",
                                     external_provider_id="synthetic-existing-id",
                                     business_name=records[1][1], reason="synthetic test name suppression"),
                ])
                await db.commit()

            checks = {
                "storage_checker": lambda: (True, "verified"),
                "authorization_checker": lambda: (True, "authorized"),
            }

            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                await set_synthetic_pilot_expiry(now - timedelta(seconds=1))
                expired_status = await regional_index_status(
                    db, storage_checker=checks["storage_checker"],
                    authorization_checker=checks["authorization_checker"],
                )
                _assert(expired_status["status"] == "expired", "expired_regional_index_status_not_reported")
                try:
                    await search_regional_index(db, USER_A, ["dentists"], "lahore_pk", 20, **checks)
                except RegionalIndexError as exc:
                    _assert(exc.code == "regional_index_expired", "expired_index_remained_searchable")
                else:
                    raise AssertionError("expired_index_remained_searchable")
                await set_synthetic_pilot_expiry(now + timedelta(days=30))

            def synthetic_feature(provider_id: str, name: str) -> dict:
                return normalize_feature({
                    "id": provider_id,
                    "name": name,
                    "primary_category": "dentist",
                    "categories": {"alternates": [], "hierarchy": ["healthcare", "dentist"]},
                    "sources": [{"dataset": "meta", "license": "CDLA-Permissive-2.0", "property": ""}],
                    "address": {"freeform": "Synthetic test address", "locality": "Lahore", "country": "Pakistan"},
                    "latitude": 31.5,
                    "longitude": 74.2,
                    "confidence": 0.7,
                    "operating_status": "open",
                    "websites": [],
                    "phones": [],
                }, release)

            refresh_started = asyncio.Event()
            allow_refresh_to_finish = asyncio.Event()

            async def synthetic_success_worker(worker_release, _working_directory, consume_batch):
                await consume_batch([
                    synthetic_feature("synthetic-refresh-001", "Synthetic refresh fixture 001"),
                    synthetic_feature("synthetic-refresh-002", "Synthetic refresh fixture 002"),
                ])
                refresh_started.set()
                await allow_refresh_to_finish.wait()
                return {
                    "release": worker_release, "schema_version": "v2.0.0", "candidate_count": 2,
                    "policy_rejected": 0, "duplicates_removed": 0, "geographic_exclusions": 0,
                    "selected_file_count": 1, "selected_declared_bytes": 128,
                    "temporary_bytes_at_query_end": 0, "eligible_records": 2,
                    "network_get_count": 0, "network_bytes": 0, "duration_seconds": 0.01,
                    "peak_process_rss_kib": 1024, "query_completed": True,
                }

            writer_env = {"LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL": REGIONAL_OPERATOR_DB_URL}
            async def synthetic_writer_preflight(*_args, **_kwargs):
                return {
                    "database_connectivity": "verified",
                    "database_identity": "synthetic_isolated_pilot",
                    "role_status": "synthetic_scoped_roles",
                    "rls_status": "synthetic_verified",
                    "database_storage_attestation": "synthetic_verified",
                }
            def synthetic_stage_root(path):
                path.mkdir(mode=0o700, parents=True, exist_ok=True)
                os.chmod(path, 0o700)
                return path
            async def forbidden_worker(*_args, **_kwargs):
                raise AssertionError("unauthorized_refresh_started_provider_worker")

            with patch.dict(os.environ, writer_env), \
                    patch.object(regional_index_manager, "_require_real_pilot_preflight",
                                 side_effect=RegionalIndexError("authorization_blocked")), \
                    patch.object(regional_index_manager, "_run_worker", new=forbidden_worker):
                try:
                    await regional_index_manager.refresh_index(
                        release, EVIDENCE / "unauthorized-synthetic-refresh-stage",
                    )
                except RegionalIndexError as exc:
                    _assert(exc.code == "authorization_blocked", "unauthorized_refresh_error_changed")
                else:
                    raise AssertionError("unauthorized_refresh_started")

            with patch.dict(os.environ, writer_env), \
                    patch.object(regional_index_manager, "_require_real_pilot_preflight",
                                 return_value={"authorization_status": "synthetic", "storage_status": "synthetic"}), \
                    patch.object(regional_index_manager, "pilot_authorization_status",
                                 return_value=(True, "authorized")), \
                    patch.object(regional_index_manager, "writer_preflight", new=synthetic_writer_preflight), \
                    patch.object(regional_index_manager, "_safe_workspace", new=synthetic_stage_root), \
                    patch.object(regional_index_manager, "_run_worker", side_effect=synthetic_success_worker):
                refresh_task = asyncio.create_task(regional_index_manager.refresh_index(
                    release, EVIDENCE / "synthetic-regional-refresh-stage",
                ))
                try:
                    await asyncio.wait_for(refresh_started.wait(), timeout=5)
                    async with AsyncSessionLocal() as db:
                        db.info["rls_user_id"] = str(USER_A)
                        during_refresh, during_refresh_metadata = await search_regional_index(
                            db, USER_A, ["dentists"], "lahore_pk", 20, **checks,
                        )
                        _assert(len(during_refresh) == 20
                                and during_refresh_metadata["revision_id"] == str(original_revision_id),
                                "concurrent_search_did_not_keep_old_active_revision")
                finally:
                    allow_refresh_to_finish.set()
                activated = await refresh_task
            _assert(activated["status"] == "activated" and activated["record_count"] == 2,
                    "synthetic_refresh_did_not_activate")
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                control = await db.get(RegionalIndexControl, "lahore_pk")
                _assert(control.current_revision_id != original_revision_id
                        and control.previous_revision_id == original_revision_id,
                        "synthetic_refresh_pointer_not_atomic")
                _assert(control.pilot_expires_at == now + timedelta(days=30),
                        "synthetic_refresh_extended_pilot_retention")
                staged_active = await db.get(RegionalIndexRevision, control.current_revision_id)
                previous_valid = await db.get(RegionalIndexRevision, original_revision_id)
                _assert(staged_active.status == "active" and previous_valid.status == "rollback"
                        and previous_valid.rollback_expires_at <= control.pilot_expires_at,
                        "synthetic_refresh_rollback_window_invalid")

            rollback_engine = regional_index_manager.create_async_engine(REGIONAL_OPERATOR_DB_URL, pool_pre_ping=True)
            rollback_sessions = regional_index_manager.async_sessionmaker(
                rollback_engine, expire_on_commit=False,
            )
            try:
                rolled_back = await regional_index_manager.rollback_index(rollback_sessions)
                _assert(rolled_back["status"] == "rolled_back", "synthetic_index_rollback_failed")
                try:
                    await regional_index_manager.rollback_index(
                        rollback_sessions, now=datetime.utcnow() + timedelta(days=8),
                    )
                except RegionalIndexError as exc:
                    _assert(exc.code == "regional_index_rollback_expired",
                            "synthetic_expired_rollback_was_available")
                else:
                    raise AssertionError("synthetic_expired_rollback_was_available")
            finally:
                await rollback_engine.dispose()

            async def interrupted_worker(worker_release, _working_directory, consume_batch):
                await consume_batch([synthetic_feature(
                    "synthetic-interrupted-stage", "Synthetic interrupted refresh fixture",
                )])
                raise RegionalIndexError("regional_index_refresh_interrupted")

            with patch.dict(os.environ, writer_env), \
                    patch.object(regional_index_manager, "_require_real_pilot_preflight",
                                 return_value={"authorization_status": "synthetic", "storage_status": "synthetic"}), \
                    patch.object(regional_index_manager, "pilot_authorization_status",
                                 return_value=(True, "authorized")), \
                    patch.object(regional_index_manager, "writer_preflight", new=synthetic_writer_preflight), \
                    patch.object(regional_index_manager, "_safe_workspace", new=synthetic_stage_root), \
                    patch.object(regional_index_manager, "_run_worker", side_effect=interrupted_worker):
                try:
                    await regional_index_manager.refresh_index(
                        release, EVIDENCE / "synthetic-regional-refresh-stage",
                    )
                except RegionalIndexError as exc:
                    _assert(exc.code == "regional_index_refresh_interrupted",
                            "interrupted_refresh_error_changed")
                else:
                    raise AssertionError("interrupted_refresh_unexpectedly_activated")
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                control = await db.get(RegionalIndexControl, "lahore_pk")
                current = await db.get(RegionalIndexRevision, control.current_revision_id)
                staged_count = await db.scalar(select(RegionalIndexRevision.id).where(
                    RegionalIndexRevision.status == "building",
                ).limit(1))
                current_count = await db.scalar(select(RegionalIndexEntry.external_provider_id).where(
                    RegionalIndexEntry.revision_id == control.current_revision_id,
                ).order_by(RegionalIndexEntry.external_provider_id).limit(1))
                _assert(control.current_revision_id == original_revision_id and current.status == "active"
                        and staged_count is None and current_count is not None,
                        "interrupted_refresh_changed_active_index_or_left_stage")

            benchmark_worker = BACKEND / "tests" / "regional_index_benchmark_worker.py"

            def run_benchmark_process(run_count: int) -> tuple[dict[str, object], float]:
                started = time.perf_counter()
                completed = subprocess.run(
                    [str(PYTHON), str(benchmark_worker), str(run_count)],
                    cwd=ROOT, capture_output=True, text=True, timeout=20, check=False,
                    env=os.environ.copy(),
                )
                process_seconds = time.perf_counter() - started
                _assert(completed.returncode == 0, "synthetic_benchmark_process_failed")
                try:
                    result = json.loads(completed.stdout)
                except (TypeError, ValueError) as exc:
                    raise AssertionError("synthetic_benchmark_response_invalid") from exc
                _assert(isinstance(result, dict), "synthetic_benchmark_response_invalid")
                return result, process_seconds

            cold_process_seconds = []
            cold_query_seconds = []
            for _ in range(5):
                cold_result, process_seconds = run_benchmark_process(1)
                _assert(cold_result.get("runs") == 1 and cold_result.get("returned_per_run") == 20,
                        "synthetic_cold_process_result_invalid")
                _assert(cold_result.get("candidates_examined_per_run") == 2002
                        and cold_result.get("eligible_candidates_ranked_per_run") == 2000
                        and cold_result.get("ranking_before_result_limit") is True,
                        "synthetic_cold_process_did_not_rank_full_index")
                cold_process_seconds.append(process_seconds)
                cold_query_seconds.append(float(cold_result["median_index_seconds"]))
            warm_result, warm_process_seconds = run_benchmark_process(5)
            _assert(warm_result.get("runs") == 5 and warm_result.get("returned_per_run") == 20,
                    "synthetic_warm_process_result_invalid")
            _assert(warm_result.get("candidates_examined_per_run") == 2002
                    and warm_result.get("eligible_candidates_ranked_per_run") == 2000
                    and warm_result.get("ranking_before_result_limit") is True,
                    "synthetic_warm_process_did_not_rank_full_index")
            benchmark = {
                "fixture_only": True,
                "synthetic_records_in_active_index": len(records),
                "requested_results": 20,
                "returned_per_run": 20,
                "suppressed_per_run": 2,
                "candidates_examined_per_run": 2002,
                "eligible_candidates_ranked_per_run": 2000,
                "ranking_before_result_limit": True,
                "duplicate_identities_per_run": 0,
                "remote_overture_requests": 0,
                "cold_process_runs": 5,
                "cold_process_median_seconds": round(statistics.median(cold_process_seconds), 5),
                "cold_process_max_seconds": round(max(cold_process_seconds), 5),
                "cold_index_median_seconds": round(statistics.median(cold_query_seconds), 5),
                "cold_index_max_seconds": round(max(cold_query_seconds), 5),
                "warm_process_runs": 5,
                "warm_process_index_median_seconds": warm_result["median_index_seconds"],
                "warm_process_index_max_seconds": warm_result["max_index_seconds"],
                "warm_process_total_seconds": round(warm_process_seconds, 5),
                "process_restart_per_cold_run": True,
                "cache_cleared_per_run": False,
                "measurement_scope": "2,002 synthetic rows; service-aware search_many ranking before a 20-result cap; new Python process for each cold run; one warm process for five runs; no HTTP, API, worker, or hardware cold-cache claim",
            }
            (EVIDENCE / "synthetic-regional-benchmark.json").write_text(
                json.dumps(benchmark, sort_keys=True, indent=2) + "\n", encoding="utf-8",
            )

            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                rows, metadata = await search_regional_index(
                    db, USER_A, ["dentists"], "lahore_pk", 20, **checks,
                )
                _assert(len(rows) == 20 and rows[0]["external_provider_id"] == "synthetic-0002-visible",
                        "regional_search_did_not_fill_twenty_after_suppression")
                _assert(len({row["external_provider_id"] for row in rows}) == 20,
                        "regional_search_returned_duplicate_identity")
                _assert(metadata["candidates_examined"] == 22
                        and metadata["tenant_suppressed_exclusions"] == 2
                        and not metadata["genuine_exhaustion"], "regional_search_counts_or_exhaustion_wrong")
                exhaustive, exhaustive_metadata = await search_regional_index(
                    db, USER_A, ["dentists"], "lahore_pk", 30, **checks,
                )
                _assert(len(exhaustive) == 30 and not exhaustive_metadata["genuine_exhaustion"]
                        and exhaustive_metadata["candidates_examined"] == 32,
                        "regional_search_did_not_report_genuine_exhaustion")

                async def set_synthetic_entry_name(name: str) -> str:
                    # The app role is deliberately read-only for the shared
                    # index. Use the scoped operator to simulate corruption.
                    engine = create_async_engine(REGIONAL_OPERATOR_DB_URL)
                    try:
                        sessions = async_sessionmaker(engine, expire_on_commit=False)
                        async with sessions() as operator_db:
                            tampered_entry = await operator_db.scalar(select(RegionalIndexEntry).where(
                                RegionalIndexEntry.external_provider_id == "synthetic-0002-visible",
                            ))
                            _assert(tampered_entry is not None, "synthetic_integrity_probe_entry_missing")
                            previous_name = tampered_entry.name
                            tampered_entry.name = name
                            await operator_db.commit()
                            return previous_name
                    finally:
                        await engine.dispose()

                original_name = await set_synthetic_entry_name("Synthetic tamper probe")
                try:
                    try:
                        await search_regional_index(db, USER_A, ["dentists"], "lahore_pk", 30, **checks)
                    except RegionalIndexError as exc:
                        _assert(exc.code == "regional_index_invalid", "regional_entry_checksum_failure_not_rejected")
                    else:
                        raise AssertionError("regional_entry_checksum_failure_not_rejected")
                finally:
                    await set_synthetic_entry_name(original_name)
                await db.rollback()
            # A new session simulates API/worker process restart while the active
            # shared index remains durable in the local database.
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                recovered, recovery_metadata = await search_regional_index(
                    db, USER_A, ["dentists"], "lahore_pk", 30, **checks,
                )
                _assert(len(recovered) == 30 and not recovery_metadata["genuine_exhaustion"]
                        and recovery_metadata["candidates_examined"] == 32,
                        "regional_index_restart_or_exhaustion_failed")
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_B)
                unsuppressed, unsuppressed_metadata = await search_regional_index(
                    db, USER_B, ["dentists"], "lahore_pk", 30, **checks,
                )
                _assert(len(unsuppressed) == 30 and unsuppressed_metadata["candidates_examined"] == 30,
                        "tenant_suppression_leaked_between_users")
                authorization_checks = 0
                def revoked_during_discovery():
                    nonlocal authorization_checks
                    authorization_checks += 1
                    return (authorization_checks == 1,
                            "authorized" if authorization_checks == 1 else "authorization_revoked")
                try:
                    await search_regional_index(
                        db, USER_B, ["dentists"], "lahore_pk", 30,
                        storage_checker=checks["storage_checker"],
                        authorization_checker=revoked_during_discovery,
                    )
                except RegionalIndexError as exc:
                    _assert(exc.code == "regional_index_authorization_revoked",
                            "mid_discovery_authorization_revocation_not_enforced")
                else:
                    raise AssertionError("mid_discovery_authorization_revocation_not_enforced")

                async def expire_during_discovery():
                    await set_synthetic_pilot_expiry(datetime.utcnow() - timedelta(seconds=1))
                    return False
                try:
                    await search_regional_index(
                        db, USER_B, ["dentists"], "lahore_pk", 30,
                        cancelled=expire_during_discovery, **checks,
                    )
                except RegionalIndexError as exc:
                    _assert(exc.code == "regional_index_expired",
                            "mid_discovery_retention_expiry_not_enforced")
                else:
                    raise AssertionError("mid_discovery_retention_expiry_not_enforced")
                await set_synthetic_pilot_expiry(now + timedelta(days=30))
                async def cancelled():
                    return True
                try:
                    await search_regional_index(
                        db, USER_B, ["dentists"], "lahore_pk", 30, cancelled=cancelled, **checks,
                    )
                except RegionalIndexError as exc:
                    _assert(exc.code == "scan_cancelled", "regional_search_cancellation_code_wrong")
                else:
                    raise AssertionError("regional_search_cancellation_not_observed")

            profile_id = UUID("dd9d7002-8b1a-4ae5-a50e-a8e88db86b20")
            unrelated_pilot_id = UUID("dd9d7003-8b1a-4ae5-a50e-a8e88db86b20")
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                profile = QualificationProfile(
                    id=profile_id, user_id=USER_A, name="Synthetic test profile", config={},
                    regional_pilot_id=pilot_id,
                )
                pilot_place = Place(
                    user_id=USER_A, source_provider="overture_places",
                    external_provider_id="synthetic-pilot-place-copy", name="Synthetic pilot copy only",
                    city="Lahore", country="Pakistan", primary_category="dentist",
                    place_types=["dentist"], latitude=31.5, longitude=74.2,
                    source_data_version=release, source_provenance=provenance,
                    applicable_licenses=["CDLA-Permissive-2.0"], license_id="CDLA-Permissive-2.0",
                    attribution="Synthetic test fixture", retention_allowed=True, analysis_allowed=True,
                    export_allowed=True, field_states={"website": "unknown"},
                    regional_pilot_id=pilot_id,
                )
                db.add_all([profile, pilot_place])
                await db.flush()
                pilot_prospect = Prospect(
                    user_id=USER_A, place_id=pilot_place.id, regional_pilot_id=pilot_id,
                    stage="research_in_progress", priority="high",
                    service_interests=["new_website_development"], version=1,
                )
                db.add(pilot_prospect)
                await db.flush()
                db.add(ProspectActivity(
                    user_id=USER_A, prospect_id=pilot_prospect.id, place_id=pilot_place.id,
                    regional_pilot_id=pilot_id, event_type="note_added",
                    payload={"note": "Synthetic pilot retention fixture"}, actor_kind="user",
                ))
                pilot_plan = ProjectPlan(
                    user_id=USER_A, prospect_id=pilot_prospect.id, place_id=pilot_place.id,
                    regional_pilot_id=pilot_id, title="Synthetic pilot plan",
                    content={"selected_services": ["website_maintenance"], "deliverables": ["Synthetic only"]},
                    version=1,
                )
                db.add(pilot_plan)
                await db.flush()
                pilot_proposal = Proposal(
                    user_id=USER_A, prospect_id=pilot_prospect.id, place_id=pilot_place.id,
                    project_plan_id=pilot_plan.id, regional_pilot_id=pilot_id,
                    title="Synthetic pilot draft", status="draft", content={"assumptions": ["Synthetic fixture"]},
                    pricing={"currency": "PKR", "items": []}, evidence_digest="a" * 64,
                    evidence_refs={"state": "unavailable", "finding_ids": []}, version=1,
                )
                db.add(pilot_proposal)
                await db.flush()
                db.add(ProposalRevision(
                    user_id=USER_A, proposal_id=pilot_proposal.id, prospect_id=pilot_prospect.id,
                    place_id=pilot_place.id, regional_pilot_id=pilot_id, version=1,
                    snapshot={"title": "Synthetic pilot draft", "evidence_digest": "a" * 64},
                ))
                db.add_all([
                    SearchSession(
                        user_id=USER_A, status="completed", query="Synthetic test", city="Lahore",
                        provider="overture_places", category="dentists", location_id="lahore_pk",
                        opportunity_profile_id=profile.id, regional_pilot_id=pilot_id,
                    ),
                    ExportJob(user_id=USER_A, status="completed", file_content=b"synthetic-only",
                              filter_criteria={}, regional_pilot_id=pilot_id),
                    AuditLog(user_id=USER_A, action="synthetic_pilot_test", details={"synthetic": True},
                             regional_pilot_id=pilot_id),
                ])
                await db.commit()

            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_B)
                db.add(Place(
                    user_id=USER_B, source_provider="overture_places",
                    external_provider_id="synthetic-other-pilot-copy", name="Synthetic other tenant copy",
                    city="Lahore", country="Pakistan", primary_category="dentist",
                    source_data_version=release, source_provenance=provenance,
                    applicable_licenses=["CDLA-Permissive-2.0"], license_id="CDLA-Permissive-2.0",
                    attribution="Synthetic test fixture", retention_allowed=True, analysis_allowed=True,
                    export_allowed=True, regional_pilot_id=unrelated_pilot_id,
                ))
                await db.commit()

            shutdown_engine = create_async_engine(REGIONAL_OPERATOR_DB_URL, pool_pre_ping=True)
            try:
                shutdown_sessions = async_sessionmaker(shutdown_engine, expire_on_commit=False)
                result = await regional_index_manager.prune_expired(
                    shutdown_sessions, now=now + timedelta(days=31),
                )
            finally:
                await shutdown_engine.dispose()
            _assert(result["status"] == "shutdown" and result.get("expired") is True
                    and result["deletion_verified"],
                    "regional_pilot_shutdown_not_verified")
            _assert(all(result["remaining_pilot_copies"].get(table) == 0 for table in
                        ("project_plans", "proposals", "proposal_revisions")),
                    "commercial_pilot_records_survived_retention_cleanup")
            _assert(result["suppression_entries_preserved"], "regional_suppression_not_preserved")
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                preserved = await db.scalar(select(SuppressionEntry.id).where(
                    SuppressionEntry.user_id == USER_A,
                    SuppressionEntry.external_provider_id == "synthetic-000-suppressed-id",
                ))
                pilot_remaining = await db.scalar(select(Place.id).where(
                    Place.user_id == USER_A, Place.regional_pilot_id == pilot_id,
                ).limit(1))
                prospect_remaining = await db.scalar(select(Prospect.id).where(
                    Prospect.user_id == USER_A, Prospect.regional_pilot_id == pilot_id,
                ).limit(1))
                activity_remaining = await db.scalar(select(ProspectActivity.id).where(
                    ProspectActivity.user_id == USER_A, ProspectActivity.regional_pilot_id == pilot_id,
                ).limit(1))
                commercial_remaining = [
                    await db.scalar(select(model.id).where(model.user_id == USER_A,
                                                           model.regional_pilot_id == pilot_id).limit(1))
                    for model in (ProjectPlan, Proposal, ProposalRevision)
                ]
                retention_audit_remaining = await db.scalar(select(AuditLog.id).where(
                    AuditLog.user_id == USER_A, AuditLog.action == "suppression_created",
                    AuditLog.regional_pilot_id == pilot_id,
                    AuditLog.details["external_provider_id"].astext == "synthetic-phase4d-suppression-audit-retention",
                ).limit(1))
                _assert(preserved is not None and pilot_remaining is None and prospect_remaining is None
                        and activity_remaining is None and retention_audit_remaining is None
                        and all(value is None for value in commercial_remaining),
                        "shutdown_deleted_suppression_or_retained_pilot_copy")
                await db.execute(delete(SuppressionEntry).where(
                    SuppressionEntry.user_id == USER_A,
                    SuppressionEntry.external_provider_id.in_([
                        "synthetic-000-suppressed-id", "synthetic-existing-id",
                    ]),
                ))
                await db.commit()
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_B)
                kept = await db.scalar(select(Place.id).where(
                    Place.user_id == USER_B,
                    Place.external_provider_id == "synthetic-other-pilot-copy",
                    Place.regional_pilot_id == unrelated_pilot_id,
                ))
                _assert(kept is not None, "shutdown_cross_deleted_other_pilot_copy")
                await db.execute(delete(Place).where(Place.id == kept))
                await db.commit()

        await _case("Phase 3G synthetic regional search suppression integrity cancellation restart and retention cleanup", regional_index_recovery_case)

        async def discovery_options_and_import_case() -> None:
            options_response = await client.get(f"{API_URL}/v1/discovery/options", headers=_headers(USER_C))
            _assert(options_response.status_code == 200, "discovery_options_unavailable")
            options = options_response.json()["data"]
            providers = {item["id"]: item for item in options["providers"]}
            _assert(not providers["overture_places"]["enabled"], "regional_index_enabled_without_approved_local_data")
            _assert(options["regional_index"]["status"] != "ready", "regional_index_status_claimed_ready_without_live_data")
            blocked_scan = await client.post(f"{API_URL}/v1/scans", headers=_headers(USER_C), json={
                "query": "Dentists", "city": "Lahore", "provider": "overture_places",
                "category": "dentists", "location_id": "lahore_pk", "max_results": 10,
            })
            _assert(blocked_scan.status_code == 503
                    and blocked_scan.json()["detail"]["code"].startswith("regional_index_"),
                    "live_overture_scan_did_not_fail_closed_without_approved_index")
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

        async def opportunity_and_website_research_case() -> None:
            request = await client.post(f"{API_URL}/v1/scans", headers=_headers(USER_A), json={
                "query": "Dentists", "city": "Manchester", "mock_data_mode": True,
                "provider": "overture_places", "category": "dentists", "location_id": "manchester_gb",
                "max_results": 20, "opportunity": {
                    "service": "technical_seo", "categories": ["dentists"],
                    "indicators": ["technical_metadata_review"], "preferred_channels": ["business_phone"],
                },
            })
            _assert(request.status_code == 200, f"opportunity_scan_rejected:{request.status_code}")
            scan = request.json()["data"]
            _assert(scan["opportunity_intent"]["service"] == "technical_seo" and scan["max_results"] <= 20,
                    "opportunity_intent_not_persisted")
            rejected_limit = await client.post(f"{API_URL}/v1/scans", headers=_headers(USER_A), json={
                "query": "Dentists", "city": "Manchester", "mock_data_mode": True,
                "provider": "overture_places", "category": "dentists", "location_id": "manchester_gb",
                "max_results": 21, "opportunity": {"service": "technical_seo", "categories": ["dentists"]},
            })
            _assert(rejected_limit.status_code == 422 and
                    rejected_limit.json()["detail"]["code"] == "opportunity_limit_exceeded",
                    "opportunity_limit_not_explicitly_enforced")
            finished = await _wait_scan(client, USER_A, scan["id"], timeout=60)
            _assert(finished["status"] == "completed", "opportunity_fixture_scan_failed")
            result = await client.get(f"{API_URL}/v1/scans/{scan['id']}/opportunity-results", headers=_headers(USER_A))
            _assert(result.status_code == 200 and result.json()["data"]["summary"]["discovered_records"] > 0,
                    "opportunity_results_missing")
            opportunity_data = result.json()["data"]
            _assert(all(candidate.get("research_priority", {}).get("label") in {
                "Ready for further research", "Additional evidence needed",
                "Limited research information", "Not relevant to selected service",
            } for candidate in opportunity_data["candidates"]), "research_priority_label_missing")
            _assert(all(isinstance(candidate.get("research_priority", {}).get("available_evidence"), list)
                        and isinstance(candidate.get("research_priority", {}).get("missing_information"), list)
                        and candidate.get("status") in {"qualified", "promising", "research_needed",
                                                         "low_opportunity", "outside_target", "excluded"}
                        for candidate in opportunity_data["candidates"]),
                    "research_priority_not_separate_from_qualification")
            behavior = opportunity_data["behavior"]
            _assert(behavior["indicators"] == "research_hints_only" and
                    behavior["preferred_channels"] == "qualification_priority_preference_only_no_consent" and
                    behavior["categories"] == "provider_taxonomy_query_and_qualification_filter" and
                    behavior["research_priority"] == "advisory_research_readiness_separate_from_qualification",
                    "opportunity_setting_behavior_not_disclosed")
            cross_tenant = await client.get(f"{API_URL}/v1/scans/{scan['id']}/opportunity-results", headers=_headers(USER_B))
            _assert(cross_tenant.status_code == 404, "opportunity_results_cross_tenant")

            place_id = leads_by_user["b"][0]["id"]
            state_before = (await client.get(f"{API_URL}/v1/leads/{place_id}", headers=_headers(USER_B))).json()["data"]
            evidence = {
                "status": "not_found_within_scope", "search_scope": "Business name and city checked in two public listings.",
                "sources_checked": ["https://directory.example.test/business"], "verification_method": "manual_web_search",
                "rationale": "No official website candidate was found in the documented search scope.",
                "remaining_uncertainty": "Search was not exhaustive and website absence is unknown.",
            }
            recorded = await client.post(f"{API_URL}/v1/leads/{place_id}/website-investigations",
                                         headers=_headers(USER_B), json=evidence)
            _assert(recorded.status_code == 201, f"website_investigation_write_failed:{recorded.status_code}")
            current = await client.get(f"{API_URL}/v1/leads/{place_id}/website-investigations", headers=_headers(USER_B))
            _assert(current.status_code == 200 and current.json()["data"]["website_status"] == state_before["website_status"]
                    and current.json()["data"]["association_status"] == state_before["website_association_status"]
                    and current.json()["data"]["history"][0]["authority"] == "user_attested",
                    "weak_investigation_changed_existing_website_state")
            cross_tenant = await client.get(f"{API_URL}/v1/leads/{place_id}/website-investigations", headers=_headers(USER_A))
            _assert(cross_tenant.status_code == 404, "website_investigations_cross_tenant")

        await _case("Phase 3B service-specific discovery and tenant-scoped website research", opportunity_and_website_research_case)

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
            undocumented = await client.patch(
                f"{API_URL}/v1/leads/{neighborhood['id']}/website",
                json={"website_url": "https://unapproved.example.test/"}, headers=_headers(USER_A),
            )
            _assert(undocumented.status_code == 409, "strong_website_replaced_without_reason")
            associated = await client.patch(
                f"{API_URL}/v1/leads/{neighborhood['id']}/website",
                json={"website_url": "https://slow.example.test/", "replacement_rationale": "Replace the provider candidate with the controlled slow-response fixture."}, headers=_headers(USER_A),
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
                json={"website_url": "https://slow.example.test/", "replacement_rationale": "Keep the audit scenario on its controlled slow-response fixture."}, headers=_headers(USER_A),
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
            _start_worker(visibility_timeout=REDELIVERY_TEST_VISIBILITY_TIMEOUT_SECONDS)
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

        async def recommendation_assessment_case() -> None:
            audit_id = website_audit_ids["primary"]
            url = f"{API_URL}/v1/website-audits/{audit_id}"
            original = (await client.get(url, headers=_headers(USER_A))).json()["data"]
            items = original["recommendations"]
            _assert(bool(items) and all(row["classification"] and row["evidence_confidence"]
                                       and row["evidence_finding_ids"] for row in items),
                    "persisted_automated_evidence_missing")
            recommendation = items[0]
            path = f"{url}/recommendations/{recommendation['id']}/assessment"
            review = {"state":"confirmed", "reason":"Confirmed in independent fixture review"}
            forbidden = await client.patch(path, headers=_headers(USER_B), json=review)
            _assert(forbidden.status_code == 404, "cross_tenant_assessment")
            empty_reason = await client.patch(path, headers=_headers(USER_A), json={**review, "reason":" "})
            _assert(empty_reason.status_code == 422, "blank_reason_accepted")
            for state in ("confirmed", "dismissed"):
                review["state"] = state
                result = await client.patch(path, headers=_headers(USER_A), json=review)
                _assert(result.status_code == 200, "assessment_write_failed")
                restored = (await client.get(url, headers=_headers(USER_A))).json()["data"]
                replacement = next(row for row in restored["recommendations"] if row["id"] == recommendation["id"])
                _assert(restored["findings"] == original["findings"] and
                        replacement == {**recommendation, "assessment":result.json()["data"]} and
                        replacement["assessment"]["state"] == state, "automated_evidence_changed")

        await _case("Phase 2C persisted recommendations manual assessment and policy isolation", recommendation_assessment_case)

        async def audit_lifecycle_case():
            from app.models.all_models import WebsiteAudit
            leads = leads_by_user["a"][:3]
            barrier_root = RUNTIME / "phase4a-overlap-barriers"
            shutil.rmtree(barrier_root, ignore_errors=True)
            barrier_root.mkdir(parents=True, exist_ok=True)
            tokens = [uuid4().hex for _ in leads]
            websites = []
            for row, token in zip(leads, tokens):
                changed = await client.patch(f"{API_URL}/v1/leads/{row['id']}/website",
                    json={"website_url":f"https://overlap.example.test/?barrier={token}",
                          "replacement_rationale":"Use a controlled local test fixture for serial audit recovery."}, headers=_headers(USER_A))
                _assert(changed.status_code == 200, "audit_candidate_rejected")
                websites.append(changed.json()["data"]["website_url"])
            starts = await asyncio.gather(*(client.post(
                f"{API_URL}/v1/leads/{row['id']}/website-audits", headers=_headers(USER_A)) for row in leads))
            _assert(sorted(response.status_code for response in starts) == [202,429,429],
                    "serial_admission_did_not_apply_backpressure")
            first_index = next(index for index,response in enumerate(starts) if response.status_code == 202)
            results = []
            start_wait_ms = []
            overlap_ms = []
            for index in [first_index, *(item for item in range(len(leads)) if item != first_index)]:
                if index == first_index:
                    response = starts[index]
                else:
                    deadline = time.monotonic() + 5
                    while True:
                        response = await client.post(f"{API_URL}/v1/leads/{leads[index]['id']}/website-audits",
                                                     headers=_headers(USER_A))
                        if response.status_code != 429 or time.monotonic() >= deadline:
                            break
                        await asyncio.sleep(0.1)
                    _assert(response.status_code == 202, f"serial_retry_failed:{response.status_code}")

                audit_id = response.json()["data"]["id"]
                barrier = barrier_root / tokens[index]
                released = False
                scan_id = None
                scan_finished = False
                audit_finished = False
                try:
                    await _wait_fixture_marker(barrier / "reached", timeout=10)
                    audit_state_response = await client.get(f"{API_URL}/v1/website-audits/{audit_id}", headers=_headers(USER_A))
                    audit_state = audit_state_response.json().get("data") if audit_state_response.status_code == 200 else None
                    _assert(audit_state and audit_state["status"] == "running" and audit_state["started_at"],
                            "fixture_reached_before_audit_start_was_persisted")

                    scan_submitted = time.monotonic()
                    scan = await _create_scan(client, USER_A, "dentists")
                    scan_id = scan["id"]
                    scan_started = await _wait_scan_started(client, USER_A, scan["id"], timeout=10)
                    start_wait_ms.append(round((time.monotonic() - scan_submitted) * 1000, 1))
                    live_audit = await client.get(f"{API_URL}/v1/website-audits/{audit_id}", headers=_headers(USER_A))
                    _assert(live_audit.status_code == 200 and live_audit.json()["data"]["status"] == "running",
                            "audit_not_running_when_discovery_start_persisted")

                    (barrier / "release").write_text("release\n", encoding="ascii")
                    released = True
                    scan_result, audit_result = await asyncio.gather(
                        _wait_scan(client, USER_A, scan["id"], timeout=60),
                        _wait_website_audit(client, USER_A, audit_id, timeout=90),
                    )
                    scan_finished = audit_finished = True
                    _assert(scan_result["status"] == "completed" and audit_result["status"] == "completed",
                            "discovery_or_audit_failed_during_controlled_overlap")
                    scan_start = datetime.fromisoformat(scan_result["started_at"].replace("Z", "+00:00"))
                    audit_end = datetime.fromisoformat(audit_result["completed_at"].replace("Z", "+00:00"))
                    if scan_start.tzinfo is None:
                        scan_start = scan_start.replace(tzinfo=timezone.utc)
                    if audit_end.tzinfo is None:
                        audit_end = audit_end.replace(tzinfo=timezone.utc)
                    overlap = round(max(0.0, (audit_end - scan_start).total_seconds()) * 1000, 1)
                    _assert(overlap > 0, "discovery_did_not_overlap_audit_after_start_barrier")
                    overlap_ms.append(overlap)
                    results.append(audit_result)
                    for row in leads:
                        retained = await client.get(f"{API_URL}/v1/leads/{row['id']}", headers=_headers(USER_A))
                        _assert(retained.json()["data"]["website"] == websites[leads.index(row)],
                                "rediscovery_overwrote_user_website")
                finally:
                    if not released:
                        barrier.mkdir(parents=True, exist_ok=True)
                        (barrier / "release").write_text("release\n", encoding="ascii")
                    if scan_id and not scan_finished:
                        try:
                            await client.post(f"{API_URL}/v1/scans/{scan_id}/cancel", headers=_headers(USER_A))
                            await _wait_scan(client, USER_A, scan_id, timeout=30)
                        except Exception:
                            pass
                    if not audit_finished:
                        try:
                            await _wait_website_audit(client, USER_A, audit_id, timeout=30)
                        except Exception:
                            pass
            _assert(len(results) == 3, "controlled_overlap_repeat_count_mismatch")
            _assert(all(row["status"] == "completed" and row["dispatched_at"] and row["received_at"]
                        and row["heartbeat_at"] and row["started_at"] for row in results), "audit_lifecycle_missing")
            ordered = sorted(results, key=lambda row:row["started_at"])
            _assert(all(left["completed_at"] <= right["started_at"] for left,right in zip(ordered, ordered[1:])),
                    "audit_lane_allowed_overlapping_execution")
            summary = {
                "fixture": "synthetic integration fixture",
                "overlap_repetitions": len(overlap_ms),
                "scan_start_wait_ms": {"min": min(start_wait_ms), "max": max(start_wait_ms)},
                "persisted_overlap_ms": {"min": min(overlap_ms), "max": max(overlap_ms)},
                "normal_worker_visibility_timeout_seconds": DEFAULT_VISIBILITY_TIMEOUT_SECONDS,
                "redelivery_test_visibility_timeout_seconds": REDELIVERY_TEST_VISIBILITY_TIMEOUT_SECONDS,
                "serial_audit_admission": "one accepted from three competing requests; remaining two retried serially",
                "interpretation": "Deterministic synchronization validates overlap without a sleep-based assumption. A separate sanitized worker log review identified the former integration visibility timeout as shorter than a slow audit task.",
            }
            (EVIDENCE / "phase4a-overlap-diagnostic.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
            _emit(f"AUDIT_DISCOVERY_BARRIER | repetitions={len(overlap_ms)} max_start_wait_ms={max(start_wait_ms)} min_overlap_ms={min(overlap_ms)} synthetic_fixture=true")
            print("AUDIT_LANE | 3 competing submissions backpressured; bounded overlap repeated and audits remained serial", flush=True)
            shutil.rmtree(barrier_root, ignore_errors=True)
            _stop("worker")
            try:
                response = await client.post(f"{API_URL}/v1/leads/{leads[0]['id']}/website-audits", headers=_headers(USER_A))
                _assert(response.status_code == 202, "stale_audit_submit")
                audit_id = response.json()["data"]["id"]
                async with AsyncSessionLocal() as db:
                    db.info["rls_user_id"] = str(USER_A)
                    audit = await db.get(WebsiteAudit, UUID(audit_id))
                    await db.execute(text("UPDATE website_audits SET created_at=now()-interval '1 day' WHERE id=:id"),
                                     {"id":audit.id})
                    await db.commit()
                expired = await _wait_website_audit(client, USER_A, audit_id)
                _assert(expired["status"] == "failed" and expired["error_code"] == "worker_queue_timeout"
                        and expired["started_at"] is None, "stale_audit_not_terminal")
            finally:
                _start_worker()
                await _wait_worker()

        await _case("Phase 3 simultaneous audit intake serial claims and stale queue recovery", audit_lifecycle_case)

        async def qualification_case():
            from uuid import uuid4
            base = f"{API_URL}/v1/qualification"
            lead = next(row for row in leads_by_user["a"] if row["name"] == "Fixture Dental Office")
            lead_path = f"{API_URL}/v1/leads/{lead['id']}"
            patch = await client.patch(lead_path + "/website", headers=_headers(USER_A),
                                      json={"website_url":"https://review.example.test/",
                                            "replacement_rationale":"Associate the test business with its controlled verified audit fixture."})
            _assert(patch.status_code == 200, "qualification_candidate")
            start = await client.post(lead_path + "/website-audits", headers=_headers(USER_A))
            _assert(start.status_code == 202, "qualification_audit_start")
            audit = await _wait_website_audit(client, USER_A, start.json()["data"]["id"], timeout=45)
            _assert(audit["identity_status"] == "verified_official", "qualification_fixture_not_verified")
            canonical_before_attestation = "https://review.example.test/"
            attested = await client.post(f"{API_URL}/v1/leads/{lead['id']}/website-investigations",
                headers=_headers(USER_A), json={
                    "status":"not_found_within_scope", "search_scope":"Business name and official directory checked",
                    "sources_checked":["https://directory.example.test/"], "verification_method":"manual_web_search",
                    "rationale":"No new website was found in the limited search scope.",
                    "remaining_uncertainty":"The verified current website remains supported by its audit.",
                })
            _assert(attested.status_code == 201 and attested.json()["data"]["canonical_effect"] == "no_canonical_change",
                    "weak_research_changed_verified_website")
            forged = await client.post(f"{API_URL}/v1/leads/{lead['id']}/website-investigations",
                headers=_headers(USER_A), json={
                    "status":"user_attested_corroboration", "candidate_website_url":"https://unrelated.example.test/",
                    "search_scope":"Business name and official directory checked",
                    "sources_checked":["https://directory.example.test/"], "verification_method":"manual_web_search",
                    "rationale":"A user claims that this candidate belongs to the business.",
                    "remaining_uncertainty":"No independent review or domain audit supports this claim.",
                })
            _assert(forged.status_code == 201 and forged.json()["data"]["authority"] == "user_attested",
                    "self_attestation_promoted_to_independent")
            immutable_id = forged.json()["data"]["id"]
            current_identity = (await client.get(f"{API_URL}/v1/leads/{lead['id']}", headers=_headers(USER_A))).json()["data"]
            _assert(current_identity["website"] == canonical_before_attestation and
                    current_identity["website_association_status"] == "verified_official",
                    "forged_corroboration_overwrote_verified_website")
            future = await client.post(f"{API_URL}/v1/leads/{lead['id']}/website-investigations",
                headers=_headers(USER_A), json={
                    "status":"unknown", "search_scope":"Business name and official directory checked",
                    "sources_checked":[], "verification_method":"manual_web_search",
                    "rationale":"A later observation is needed to revisit the website status.",
                    "remaining_uncertainty":"Current independent evidence remains the only authority.",
                    "checked_at":"2099-01-01T00:00:00Z",
                })
            _assert(future.status_code == 422, "future_dated_research_accepted")
            historical = await client.post(f"{API_URL}/v1/leads/{lead['id']}/website-investigations",
                headers=_headers(USER_A), json={
                    "status":"unknown", "search_scope":"Business name and official directory checked",
                    "sources_checked":[], "verification_method":"manual_web_search",
                    "rationale":"An older note is being retained as historical research context.",
                    "remaining_uncertainty":"This record must not become the current website state.",
                    "checked_at":"2020-01-01T00:00:00Z",
                })
            _assert(historical.status_code == 201 and historical.json()["data"]["canonical_effect"] == "historical_only",
                    "old_observation_replaced_current_state")
            update_blocked = False
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                try:
                    await db.execute(text("UPDATE website_investigations SET rationale='mutated' WHERE id=:id"),
                                     {"id":UUID(immutable_id)})
                    await db.commit()
                except Exception:
                    await db.rollback()
                    update_blocked = True
            delete_blocked = False
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(USER_A)
                try:
                    await db.execute(text("DELETE FROM website_investigations WHERE id=:id"),
                                     {"id":UUID(immutable_id)})
                    await db.commit()
                except Exception:
                    await db.rollback()
                    delete_blocked = True
            _assert(update_blocked and delete_blocked, "website_investigation_history_mutable")
            config = {"name":"Fixture technical SEO", "services":["technical_seo"]}
            created = await client.post(base + "/profiles", headers=_headers(USER_A), json=config)
            _assert(created.status_code == 201, "qualification_profile_create")
            profile = created.json()["data"]
            profile_path = f"{base}/profiles/{profile['id']}"
            result_path = f"{profile_path}/leads/{lead['id']}"
            other = await client.get(result_path, headers=_headers(USER_B))
            _assert(other.status_code == 404, "qualification_cross_tenant_read")
            saved = await client.post(result_path, headers=_headers(USER_A))
            _assert(saved.status_code == 200, "qualification_write")
            result = saved.json()["data"]
            _assert(result["status"] == "qualified" and result["services"][0]["evidence_ids"], "scoped_seo_not_qualified")
            duplicate = await client.post(result_path, headers=_headers(USER_A))
            _assert(duplicate.json()["data"]["id"] == result["id"], "qualification_snapshot_not_idempotent")
            service_path = f"{base}/results/{result['id']}/services/technical_seo/reviews"
            denied = await client.post(service_path, headers=_headers(USER_B), json={"state":"dismissed","reason":"Fixture"})
            _assert(denied.status_code == 404, "qualification_cross_tenant_review")
            review = await client.post(service_path, headers=_headers(USER_A), json={"state":"dismissed","reason":"Business declined scoped work"})
            _assert(review.status_code == 201 and review.json()["data"]["qualification"]["status"] == "excluded", "qualification_review_failed")
            history = (await client.get(result_path, headers=_headers(USER_A))).json()["data"]["history"]
            _assert(len(history) == 2 and history[1]["id"] == result["id"] and history[1]["status"] == "qualified",
                    "qualification_history_overwritten")
            update = await client.put(profile_path, headers=_headers(USER_A), json={**config,"cities":["Toronto"]})
            _assert(update.status_code == 200 and update.json()["data"]["revision"] == 2, "qualification_profile_revision")
            changed = (await client.get(result_path, headers=_headers(USER_A))).json()["data"]["current"]
            _assert(changed["status"] == "outside_target" and changed["priority"]["value"] is None, "stale_priority_after_profile_change")

            payload = {"place_ids":[lead["id"]],"request_key":str(uuid4())}
            batch = await client.post(profile_path + "/batches", headers=_headers(USER_A), json=payload)
            _assert(batch.status_code == 202, "batch_submit")
            batch_id = batch.json()["data"]["id"]
            batch_path = base + f"/batches/{batch_id}"
            duplicate = await client.post(profile_path + "/batches", headers=_headers(USER_A), json=payload)
            _assert(duplicate.json()["data"]["id"] == batch_id, "batch_idempotency")
            deadline = time.monotonic() + 25
            state = {}
            while time.monotonic() < deadline:
                state = (await client.get(batch_path, headers=_headers(USER_A))).json()["data"]
                if state["status"] in {"completed","failed","cancelled"}:
                    break
                await asyncio.sleep(0.15)
            _assert(state["status"] == "completed" and state["processed"] == 1 and state["items"][0]["result_id"], "batch_not_persisted")
            hidden = await client.get(batch_path, headers=_headers(USER_B))
            _assert(hidden.status_code == 404, "qualification_batch_cross_tenant")
            _stop("worker")
            try:
                queued = await client.post(profile_path + "/batches", headers=_headers(USER_A),
                                           json={**payload,"request_key":str(uuid4())})
                queued_id = queued.json()["data"]["id"]
                cancel = await client.post(base + f"/batches/{queued_id}/cancel", headers=_headers(USER_A))
                _assert(cancel.json()["data"]["status"] == "cancelled", "qualification_batch_cancel")
            finally:
                _start_worker()
                await _wait_worker()

            contradicted = await client.post(f"{API_URL}/v1/leads/{lead['id']}/website-investigations",
                headers=_headers(USER_A), json={
                    "status":"contradicted", "candidate_website_url":"https://claimed.example.test/",
                    "search_scope":"Business name and official directory checked",
                    "sources_checked":["https://directory.example.test/"], "verification_method":"manual_web_search",
                    "rationale":"A source proposes a conflicting website for this business.",
                    "remaining_uncertainty":"The proposed association has not passed identity review.",
                })
            _assert(contradicted.status_code == 201 and contradicted.json()["data"]["canonical_effect"] == "conflict_recorded",
                    "contradictory_research_not_preserved")
            replaced = await client.patch(lead_path + "/website", headers=_headers(USER_A), json={
                "website_url":"https://new-candidate.example.test/",
                "replacement_rationale":"The previous URL is retained as history; test a new uncertain candidate.",
            })
            _assert(replaced.status_code == 200 and replaced.json()["data"]["website_association_status"] == "user_supplied",
                    "explicit_website_replacement_not_recorded")
            after_replacement = (await client.get(result_path, headers=_headers(USER_A))).json()["data"]
            stale_ok = (after_replacement["current"]["audit_id"] is None and
                        after_replacement["current"]["status"] in {"research_needed", "outside_target"} and
                        not after_replacement["current"]["services"][0]["evidence_ids"] and
                        any(item["stale"] for item in after_replacement["history"]))
            _assert(stale_ok, f"old_domain_findings_survived_website_replacement:{after_replacement['current']}")
            direct_absence = await client.post(f"{API_URL}/v1/leads/{lead['id']}/website-investigations",
                headers=_headers(USER_A), json={
                    "status":"user_attested_absence", "search_scope":"Direct business contact conversation",
                    "sources_checked":[], "verification_method":"direct_business_confirmation",
                    "rationale":"A business contact stated that no website is currently maintained.",
                    "remaining_uncertainty":"The statement is self-reported and has not been independently reviewed.",
                })
            _assert(direct_absence.status_code == 201 and direct_absence.json()["data"]["authority"] == "user_attested",
                    "direct_business_confirmation_mislabeled")
            still_candidate = (await client.get(lead_path, headers=_headers(USER_A))).json()["data"]
            _assert(still_candidate["website"] == "https://new-candidate.example.test/"
                    and still_candidate["website_status"] != "absent",
                    "self_attested_absence_became_system_absence")

        await _case("Phase 3 qualification history profile isolation and durable batches", qualification_case)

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
            _stop("worker")
            _start_worker(visibility_timeout=REDELIVERY_TEST_VISIBILITY_TIMEOUT_SECONDS)
            await _wait_worker()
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
            _start_worker(visibility_timeout=REDELIVERY_TEST_VISIBILITY_TIMEOUT_SECONDS)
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
            _stop("worker")
            _start_worker()
            await _wait_worker()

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
            prospect_id = PROSPECTS_BY_USER.get("a")
            _assert(bool(prospect_id), "prospect_persistence_fixture_missing")
            prospect_after_restart = await client.get(f"{API_URL}/v1/prospects/{prospect_id}", headers=_headers(USER_A))
            _assert(prospect_after_restart.status_code == 200
                    and prospect_after_restart.json()["data"]["stage"] == "contacted"
                    and prospect_after_restart.json()["data"]["activity"],
                    "prospect_state_or_notes_lost_after_restart")
            commercial = COMMERCIAL_BY_USER.get("a") or {}
            plan_id = commercial.get("plan")
            proposal_id = commercial.get("proposal")
            _assert(bool(plan_id and proposal_id), "commercial_persistence_fixture_missing")
            plan_after_restart = await client.get(f"{API_URL}/v1/project-plans/{plan_id}", headers=_headers(USER_A))
            proposal_after_restart = await client.get(f"{API_URL}/v1/proposals/{proposal_id}", headers=_headers(USER_A))
            revisions_after_restart = await client.get(f"{API_URL}/v1/proposals/{proposal_id}/revisions", headers=_headers(USER_A))
            _assert(plan_after_restart.status_code == 200 and plan_after_restart.json()["data"]["version"] == 4,
                    "commercial_plan_lost_after_restart")
            _assert(proposal_after_restart.status_code == 200 and proposal_after_restart.json()["data"]["version"] == 4
                    and proposal_after_restart.json()["data"]["totals"]["total_minor"] == 145035,
                    "commercial_proposal_lost_after_restart")
            _assert(revisions_after_restart.status_code == 200
                    and [item["version"] for item in revisions_after_restart.json()["data"]] == [4, 3, 2, 1],
                    "commercial_revisions_lost_after_restart")
            detached_plan = await client.delete(f"{API_URL}/v1/project-plans/{plan_id}", headers=_headers(USER_A))
            detached_proposal = await client.get(f"{API_URL}/v1/proposals/{proposal_id}", headers=_headers(USER_A))
            _assert(detached_plan.status_code == 200 and detached_proposal.status_code == 200
                    and detached_proposal.json()["data"]["project_plan_id"] is None,
                    "deleted_project_plan_did_not_detach_proposal")
            deleted_proposal = await client.delete(f"{API_URL}/v1/proposals/{proposal_id}", headers=_headers(USER_A))
            _assert(deleted_proposal.status_code == 200
                    and (await client.get(f"{API_URL}/v1/proposals/{proposal_id}/revisions", headers=_headers(USER_A))).status_code == 404,
                    "proposal_delete_did_not_remove_revision_history")
            archived = await client.post(f"{API_URL}/v1/prospects/{prospect_id}/archive", headers=_headers(USER_A))
            _assert(archived.status_code == 200 and archived.json()["data"]["stage"] == "archived",
                    "prospect_archive_failed")
            restored_prospect = await client.post(f"{API_URL}/v1/prospects/{prospect_id}/restore", headers=_headers(USER_A))
            _assert(restored_prospect.status_code == 200 and restored_prospect.json()["data"]["stage"] == "contacted",
                    "prospect_restore_failed")
            removed = await client.delete(f"{API_URL}/v1/prospects/{prospect_id}", headers=_headers(USER_A))
            _assert(removed.status_code == 200 and removed.json()["data"]["deleted"] is True
                    and (await client.get(f"{API_URL}/v1/leads/{leads_by_user['a'][0]['id']}", headers=_headers(USER_A))).status_code == 200,
                    "prospect_removal_deleted_canonical_business")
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
                scan_ids: list[str] = []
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
                    # Retries belong to the one worker task, never a second POST.
                    response = await client.post(f"{API_URL}/v1/scans", json={
                        "query": category.replace("_", " "), "city": city, "provider": "overture_places",
                        "category": category, "location_id": location_id, "max_results": 20, "mock_data_mode": False,
                    }, headers=_headers(USER_A))
                    _assert(response.status_code == 200, "overture_pilot_scan_submit_failed")
                    scan = response.json()["data"]
                    result = await _wait_scan(client, USER_A, scan["id"], timeout=600, sample_resources=True)
                    _assert(result["status"] == "completed", f"overture_pilot_scan_failed:{result.get('error_code') or 'unknown'}")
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
                    missing_website_count = sum(1 for row in items if not row.get("website") and row.get("website_status") == "unknown")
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

                # Live website audits have a separate, immutable cohort and runner.
                total_before_repeat, distinct_before_repeat, _ = await provider_counts()
                repeated, repeated_scan_id = await create_live_scan("plumbers", "manchester_gb", "Manchester")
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
                    "repeated_plumber_scan": {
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
