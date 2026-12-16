"""Explicit, isolated live provider smoke or pre-enrolled static website audit cohort."""
from __future__ import annotations

import asyncio
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime, timezone

import httpx
from sqlalchemy import text

import integration_e2e as app
from app.core.database import AsyncSessionLocal
from app.models.all_models import Place
from app.services.data_policy import can_analyze
from app.services.website_intelligence import audit_versions, static_complete
from pilot_evidence import (
    COHORT, PROVIDER, PUBLIC_EVIDENCE, READ_AUDITS, RELEASE, audit_snapshot, digest,
    load_cohort, ref, require,
)
from pilot_resources import PilotResources


async def services(client, restart=False):
    if restart:
        app._stop("worker")
        app._stop("api")
    else:
        app._start_auth()
    app._start_api(website_audit_fixture=False, visibility_timeout=1800)
    app._start_worker(website_audit_fixture=False, visibility_timeout=1800)
    await app._wait_http(client, f"{app.API_URL}/ready")
    await app._wait_http(client, f"{app.AUTH_URL}/health")
    await app._wait_worker()


async def get(client, path):
    response = await client.get(f"{app.API_URL}/v1/{path}", headers=app._headers(app.USER_A))
    require(response.status_code == 200, "readback_http_error")
    return response.json()["data"]


def measure():
    return PilotResources(app.PROCESSES["worker"].pid, app.PROCESSES["api"].pid, app.USER_A)


def verify_limits(resources):
    require(resources["peaks"]["active_tasks"] <= 2, "worker_concurrency_exceeded")
    require(not any(resources["cleanup_checks"].values()), "queue_or_child_not_drained")


async def smoke(client, report):
    payload = {"query":"plumbers", "category":"plumbers", "provider":PROVIDER, "city":"Manchester",
               "location_id":"manchester_gb", "max_results":5, "mock_data_mode":False}
    report.update(request=payload, scans_submitted=0)
    async with measure() as sampler:
        response = await client.post(f"{app.API_URL}/v1/scans", headers=app._headers(app.USER_A), json=payload)
        require(response.status_code == 200, "smoke_not_accepted")
        scan_id = response.json()["data"]["id"]
        report.update(scan_ref=ref("scan", scan_id), scans_submitted=1)
        result = await app._wait_scan(client, app.USER_A, scan_id, timeout=420)
    report.update(resources=sampler.report(), terminal=result["status"], error_code=result.get("error_code"))
    await services(client, restart=True)
    restored = await get(client, f"scans/{scan_id}")
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(app.USER_A)
        row = (await db.execute(text("""
            SELECT id::text, status, error_code, places_fetched, mock_data_mode, provider, provider_metadata,
                   started_at, completed_at, (SELECT count(*) FROM search_session_places) AS memberships,
                   (SELECT count(DISTINCT external_provider_id) FROM places) AS unique_places
            FROM search_sessions
        """))).mappings().one()
        records = (await db.execute(text("""
            SELECT source_provider, license_id, source_provenance, source_data_version, analysis_allowed,
                   retention_allowed, city, country FROM places
        """))).mappings().all()
    require(row["id"] == scan_id and row["status"] == result["status"] == restored["status"]
            and row["provider"] == PROVIDER and not row["mock_data_mode"]
            and row["error_code"] == restored.get("error_code") == result.get("error_code")
            and row["provider_metadata"] == restored.get("provider_metadata") == result.get("provider_metadata")
            and row["started_at"] and row["completed_at"], "scan_not_persisted")
    count = row["memberships"]
    require(count == row["unique_places"] == row["places_fetched"] == restored["total_places"] == len(records),
            "membership_mismatch")
    require(all(r["source_data_version"] == RELEASE and r["source_provider"] == PROVIDER
                and r["analysis_allowed"] and r["retention_allowed"] and r["city"].casefold()=="manchester"
                and r["country"] == "United Kingdom"
                and can_analyze(PROVIDER, r["license_id"], r["source_provenance"]) for r in records), "provider_rights")
    metadata = row["provider_metadata"] or {}
    report.update(scans_in_database=1, memberships=count, api_and_worker_restart_readback=True,
                  unique_authorized_records=len(records), started_utc=row["started_at"].isoformat()+"Z",
                  duration_seconds=(row["completed_at"] - row["started_at"]).total_seconds(),
                  provider_metadata=metadata)
    print(f"PROVIDER | {row['status']} error={row['error_code']} records={count} "
          f"attempts={metadata.get('attempts', [])}", flush=True)
    verify_limits(report["resources"])
    attempts = metadata.get("attempts", [])
    require(1 <= len(attempts) <= 2 and all(a["child_reaped"] for a in attempts), "query_cleanup_unverified")
    if result["status"] != "completed":
        require(result["status"] == "failed" and count == 0 and row["error_code"], "misleading_terminal")
        return False
    require(0 < count <= payload["max_results"] and not row["error_code"], "smoke_empty_or_invalid_success")
    require(metadata["release"] == RELEASE and attempts[-1]["outcome"] == "completed", "provider_source")
    return True


async def seed_pins(records):
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(app.USER_A)
        require(await db.scalar(text("SELECT count(*) FROM search_sessions")) == 0, "unexpected_scan")
        pairs = []
        for pin in records:
            place = Place(
                user_id=app.USER_A, name=pin["name"], primary_category=pin["primary_category"],
                city=pin["city"], country="United Kingdom", website=pin["website"],
                source_provider=PROVIDER, source_data_version=pin["source_data_version"],
                external_provider_id="pinned:" + pin["lead_ref"], website_source="provider",
                website_status="present", website_association_status="provider_supplied",
                collected_at=datetime.fromisoformat(pin["collected_at"]),
                source_provenance=pin["source_provenance"], applicable_licenses=pin["applicable_licenses"],
                license_id=pin["license_id"], attribution=pin["attribution"],
                retention_allowed=True, analysis_allowed=True, export_allowed=False,
            )
            db.add(place)
            pairs.append((pin, place))
        await db.commit()
    return [(pin, str(place.id)) for pin, place in pairs]


async def pinned(client, report):
    cohort = load_cohort()
    freeze = json.loads((app.ROOT/"docs/engineering/cohorts/static-html-v1.json").read_text())
    from hashlib import sha256
    require(freeze["versions"] == audit_versions() and freeze["cohort_sha256"] == cohort["records_sha256"]
            and all(sha256((app.ROOT/path).read_bytes()).hexdigest() == value
                    for path, value in freeze["files"].items()
                    if not (os.environ.get("LEADMAP_EVIDENCE_PHASE") == "phase3" and
                            path.rsplit("/", 1)[-1] in {"website_audit_task.py", "queue.py"})), "profile_changed")
    report.update(cohort=COHORT, pins_checksum=cohort["records_sha256"], profile_checksum=digest(freeze),
                  provider_queries_enabled=False, audits=[], records_eligible=12)
    pairs = await seed_pins(cohort["records"])

    async def one(place_id):
        response = await client.post(f"{app.API_URL}/v1/leads/{place_id}/website-audits", headers=app._headers(app.USER_A))
        require(response.status_code == 202, "audit_not_accepted")
        audit_id = response.json()["data"]["id"]
        return await app._wait_website_audit(client, app.USER_A, audit_id, timeout=270)

    receipts = []
    async with measure() as sampler:
        # A previous concurrent attempt left one audit pending after broker delivery.
        # Serial submission gives every pinned record a diagnostic opportunity.
        for pin, place_id in pairs:
            print(f"PIN | submitting slot {pin['slot']:02d}", flush=True)
            receipts.append(await one(place_id))
    report["resources"] = sampler.report()
    await services(client, restart=True)
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(app.USER_A)
        rows = {row["id"]:row for row in (await db.execute(
            text("SELECT row_to_json(q) FROM (" + READ_AUDITS + ") q")
        )).scalars()}
        report["discovery_scans_in_database"] = await db.scalar(text("SELECT count(*) FROM search_sessions"))
    require(len(rows) == len(receipts) == 12 and report["discovery_scans_in_database"] == 0, "unpinned_run")
    worker_log = (app.EVIDENCE/"worker.log").read_text()
    for (pin, place_id), result in zip(pairs, receipts):
        audit_id = result["id"]
        restored = await get(client, f"website-audits/{audit_id}")
        require(restored == result and restored["place_id"] == place_id, "app_restart_readback")
        record = audit_snapshot(rows[audit_id], restored, cohort=COHORT, slot=pin["slot"], worker_log=worker_log)
        require(record["lead_ref"] == pin["lead_ref"] and record["website"] == pin["website"], "pin_mismatch")
        if record["status"] == "completed":
            require(static_complete(record["analyzer_status"],
                                    identity_verified=record["identity_status"] == "verified_official"),
                    "profile_incomplete")
        require(restored["analyzer_versions"] == audit_versions(), "profile_version_mismatch")
        report["audits"].append(record)
        print(f"PIN | {pin['slot']:02d} {record['status']} {record['identity_status']} {record['error_code'] or ''}", flush=True)
    report["status_counts"] = dict(Counter(item["status"] for item in report["audits"]))
    report["identity_counts"] = dict(Counter(item["identity_status"] for item in report["audits"]))
    report["target_complete"] = 10
    report["app_response_bytes"] = sum((r["traffic"] or {}).get("response_body_bytes",0) for r in report["audits"])
    report["app_requests"] = sum((r["traffic"] or {}).get("requests",0) for r in report["audits"])
    verify_limits(report["resources"])
    return report["status_counts"].get("completed", 0) >= report["target_complete"]


async def main(mode):
    require(mode in {"provider", "pinned"} and os.environ["ENVIRONMENT"] == "integration", "wrong_environment")
    require((os.environ["OVERTURE_ENABLED"]=="true") == (mode=="provider"), "isolation")
    report = {"mode":mode, "release":RELEASE, "timestamp_utc":datetime.now(timezone.utc).isoformat(),
              "command":(app.EVIDENCE/"exact-command.txt").read_text().strip(), "exit_code":1,
              "runtime_versions":(app.EVIDENCE/"runtime-versions.txt").read_text().strip()}
    try:
        await app._database_catalog_check()
        async with httpx.AsyncClient(timeout=httpx.Timeout(20), trust_env=False) as client:
            await services(client)
            dashboard = await get(client, "dashboard/stats")
            require(dashboard["totalLeadsDiscovered"] == 0, "not_a_fresh_database")
            ok = await (smoke(client, report) if mode == "provider" else pinned(client, report))
            report["exit_code"] = 0 if ok else 1
    except Exception as exc:
        safe = str(exc) if isinstance(exc, (ValueError, AssertionError)) and re.fullmatch(
            r"[a-z0-9_:]{1,120}", str(exc)) else type(exc).__name__
        report["verification_error"] = safe
        print(f"FAIL | {mode} | {safe}", flush=True)
        import traceback
        (app.EVIDENCE/"pilot-error.log").write_text(traceback.format_exc())
    finally:
        for name in ("worker", "api", "auth"):
            app._stop(name)
        for log in app.LOGS.values():
            log.close()
        report["processes_stopped"] = all(p.poll() is not None for p in app.PROCESSES.values())
        if not report["processes_stopped"]:
            report["exit_code"] = 1
        phase = os.environ.get("LEADMAP_EVIDENCE_PHASE", "phase2c")
        require(phase in {"phase2c", "phase3"}, "evidence_phase")
        target = PUBLIC_EVIDENCE.parent / phase / mode / "result.json"
        target.parent.mkdir(exist_ok=True, parents=True)
        target.write_text(json.dumps(report, indent=2, sort_keys=True)+"\n")
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main(sys.argv[1])))
