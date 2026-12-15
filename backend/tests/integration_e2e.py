"""Real local PostgreSQL, Redis, Celery and HTTP integration verification.

This runner uses only the disposable accounts and services supplied by
scripts/verify_local.sh. It never enables the Google Places storage gate.
"""

from __future__ import annotations

import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path
from typing import Awaitable, Callable
from uuid import UUID

import httpx
import jwt
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine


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


def _env_for_app() -> dict[str, str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = APP_DB_URL
    env["PYTHONPATH"] = str(BACKEND)
    env["CELERY_TASK_ALWAYS_EAGER"] = "false"
    env["LEADMAP_CELERY_VISIBILITY_TIMEOUT"] = "5"
    env["GOOGLE_PLACES_STORAGE_APPROVED"] = "false"
    env["MOCK_DATA_MODE"] = "true"
    env.setdefault("ENVIRONMENT", "integration")
    return env


def _start_api() -> subprocess.Popen:
    process = _process(
        "api",
        [str(PYTHON), "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", os.environ.get("LEADMAP_APIPORT", "8000"), "--no-access-log", "--log-level", "warning"],
        cwd=BACKEND,
        env=_env_for_app(),
        log_name="api.log",
    )
    return process


def _start_worker() -> subprocess.Popen:
    global WORKER_LOG_OFFSET
    worker_path = EVIDENCE / "worker.log"
    WORKER_LOG_OFFSET = worker_path.stat().st_size if worker_path.exists() else 0
    env = _env_for_app()
    env["LEADMAP_ASYNC_DB_NULL_POOL"] = "true"
    return _process(
        "worker",
        [str(PYTHON), "-m", "celery", "-A", "app.tasks.celery_app.celery_app", "worker", "--pool=threads", "--concurrency=2", "--loglevel=INFO", "--without-gossip", "--without-mingle", "--without-heartbeat"],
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


async def _wait_scan(client: httpx.AsyncClient, user_id: UUID, scan_id: str, timeout: float = 30) -> dict:
    deadline = time.monotonic() + timeout
    last_state = "not_polled"
    while time.monotonic() < deadline:
        response = await client.get(f"{API_URL}/v1/scans/{scan_id}", headers=_headers(user_id))
        _assert(response.status_code == 200, "scan_poll_failed")
        scan = response.json()["data"]
        last_state = f"{scan['status']}:{scan.get('error_code') or 'none'}"
        if scan["status"] in {"completed", "failed", "cancelled"}:
            return scan
        await asyncio.sleep(0.12)
    raise AssertionError(f"scan_did_not_reach_terminal_state:{last_state}")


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
            _assert(len(rows) == 15 and all(row[1] and row[2] for row in rows), "rls_catalog_mismatch")
            _assert(int(policies or 0) == 15, "rls_policy_count_mismatch")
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
        _assert(revision == "f2571c8d0a31", "database_revision_mismatch")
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
                places = await connection.scalar(text("SELECT count(*) FROM places WHERE user_id=:uid"), {"uid": str(USER_C)})
                members = await connection.scalar(text("SELECT count(*) FROM search_session_places m JOIN search_sessions s ON s.id=m.session_id WHERE s.user_id=:uid"), {"uid": str(USER_C)})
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

        await _case("Scenario C API and worker process restart preserves database state", restart_persistence_case)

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
