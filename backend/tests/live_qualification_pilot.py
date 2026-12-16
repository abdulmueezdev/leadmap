"""Independent authorized public-HTML qualification study using pre-enrolled records."""
import asyncio
from collections import Counter
from datetime import datetime, timezone
import json

import httpx
from sqlalchemy import text

import integration_e2e as app
from app.core.database import AsyncSessionLocal
from app.models.all_models import Place
from app.services.data_policy import can_analyze
from app.services.website_intelligence.recommendations import SERVICES
from live_pilot import get, measure, services, verify_limits
from pilot_evidence import READ_AUDITS, RELEASE, ROOT, audit_snapshot, digest, ref, require

BASE = ROOT/"docs/engineering"
OUT = BASE/"evidence/phase3/commercial_serial"


async def post(client, path, json_body=None, expect=200):
    response = await client.post(f"{app.API_URL}/v1/{path}", json=json_body, headers=app._headers(app.USER_A))
    require(response.status_code == expect, f"unexpected_status:{response.status_code}:{expect}")
    return response.json().get("data")


async def import_records(study):
    async with AsyncSessionLocal() as db:
        db.info["rls_user_id"] = str(app.USER_A)
        for name in ("representative", "challenge"):
            for pin in study[name]:
                require(pin["source_data_version"] == RELEASE and can_analyze(
                    "overture_places", pin["license_id"], pin["source_provenance"]), "cohort_rights")
                lead = Place(
                    user_id=app.USER_A, name=pin["name"], city=pin["city"], country=pin["country"],
                    primary_category=pin["primary_category"], website=pin["website"],
                    website_status="present" if pin["website"] else "unknown",
                    website_association_status="provider_supplied" if pin["website"] else "unavailable",
                    website_source="provider" if pin["website"] else None,
                    source_provider="overture_places", external_provider_id="pinned:"+pin["lead_ref"],
                    source_data_version=pin["source_data_version"], source_provenance=pin["source_provenance"],
                    license_id=pin["license_id"], applicable_licenses=pin["applicable_licenses"],
                    attribution=pin["attribution"], collected_at=datetime.fromisoformat(pin["collected_at"]),
                    analysis_allowed=True, retention_allowed=True, export_allowed=False,
                )
                db.add(lead)
                await db.flush()
                yield name, pin, str(lead.id)
        await db.commit()


def projection(result, finding_refs):
    decisions = []
    for service in result["services"]:
        references = [ref("finding",value) for value in service["evidence_ids"]]
        require(set(references) <= finding_refs and (service["status"] != "qualified" or bool(references)),
                "unlinked_qualification")
        decisions.append({"service":service["service"],"status":service["status"],
                          "opportunity":service["opportunity"]["value"],"confidence":service["confidence"]["value"],
                          "priority":service["priority"]["value"],"evidence":references,
                          "reason":service["reason"],"limitations":service["limitations"]})
    return {"qualification_ref":ref("qualification", result["id"]),"status":result["status"],
            "model_version":result["model_version"],"priority":result["priority"]["value"],
            "audit_freshness":result["audit_freshness"],"contactability":result["contactability"]["value"],
            "fit":result["fit"]["value"],"services":decisions,
            "calculated_at":result["calculated_at"]}


async def run(report):
    study = json.loads((BASE/"cohorts/qualification-cohorts-v1.json").read_text())
    require(study["records_sha256"] == digest([study["representative"],study["challenge"]]),"cohort_hash")
    require(len(study["representative"]) == 30 and len(study["challenge"]) == 4, "cohort_size")
    report["cohort_sha256"] = study["records_sha256"]
    report["cases"] = []
    async with httpx.AsyncClient(timeout=20, trust_env=False) as client:
        await app._database_catalog_check()
        await services(client)
        await get(client, "dashboard/stats")
        cohort = [row async for row in import_records(study)]
        profile = await post(client, "qualification/profiles",
                             {"name":"Phase 3 licensed service study","services":list(SERVICES)}, expect=201)
        profile_path = f"qualification/profiles/{profile['id']}"
        queued = []
        async with measure() as sampler:
            for index in range(len(cohort)):
                subset = cohort[index:index+1]
                async def start(item):
                    _, pin, place_id = item
                    audit = await post(client, f"leads/{place_id}/website-audits",
                                       expect=202 if pin["website"] else 409)
                    return audit["id"] if audit else None
                ids = await asyncio.gather(*(start(item) for item in subset))
                async def wait(audit_id):
                    return await app._wait_website_audit(client, app.USER_A, audit_id, timeout=215) if audit_id else None
                outcomes = await asyncio.gather(*(wait(value) for value in ids))
                for (group, pin, place_id), receipt in zip(subset, outcomes):
                    print(f"STUDY | {group} {pin['lead_ref']} {receipt['status'] if receipt else 'website_unknown'}", flush=True)
                    queued.append((group,pin,place_id,receipt,await post(client, f"{profile_path}/leads/{place_id}")))
        report["resources"] = sampler.report()
        verify_limits(report["resources"])
        await services(client, restart=True)
        async with AsyncSessionLocal() as db:
            db.info["rls_user_id"] = str(app.USER_A)
            rows = {row["id"]:row for row in (await db.execute(
                text("SELECT row_to_json(q) FROM ("+READ_AUDITS+") q"))).scalars()}
            qualification_rows = (await db.execute(text("SELECT id::text, status, priority FROM qualification_results"))).mappings().all()
            qrows = {row["id"]:row for row in qualification_rows}
            require(await db.scalar(text("SELECT count(*) FROM search_sessions")) == 0, "unexpected_discovery")
        require(len(qrows) == len(cohort), "qualification_row_count")
        worker_log = (app.EVIDENCE/"worker.log").read_text()
        for index,(group,pin,place_id,receipt,result) in enumerate(queued,1):
            audit = None
            if receipt:
                restored = await get(client,f"website-audits/{receipt['id']}")
                require(restored == receipt,"audit_api_readback")
                audit = audit_snapshot(rows[receipt["id"]],restored,cohort="qualification-"+group,slot=index,worker_log=worker_log)
                audit["lifecycle"] = {key:receipt.get(key) for key in ("created_at","dispatched_at","received_at",
                                                                      "started_at","heartbeat_at","completed_at")}
            persisted = await get(client, f"{profile_path}/leads/{place_id}")
            row = qrows[result["id"]]
            require(persisted["current"] == result and row["status"] == result["status"]
                    and row["priority"] == result["priority"]["value"],"qualification_api_readback")
            report["cases"].append({"group":group,"lead_ref":pin["lead_ref"],"niche":pin["category"],
                                    "city":pin["city"],"audit":audit,
                                    "qualification":projection(result,{f["id"] for f in audit["findings"]} if audit else set())})
        active = sorted((case["audit"]["lifecycle"] for case in report["cases"]
                         if case["audit"] and case["audit"]["lifecycle"]["started_at"]),key=lambda row:row["started_at"])
        report["serial_execution_verified"] = all(a["completed_at"] <= b["started_at"] for a,b in zip(active,active[1:]))
        report["status_counts"] = {segment:dict(Counter(case["qualification"]["status"] for case in report["cases"]
                                  if case["group"] == segment)) for segment in ("representative","challenge")}
        report["audited"] = len(rows)
        report["reconciled"] = len(qrows)
        require(report["serial_execution_verified"], "audit_lane_overlap")


async def main():
    require(app.os.environ["ENVIRONMENT"] == "integration" and app.os.environ["OVERTURE_ENABLED"] == "false",
            "study_isolation")
    report = {"timestamp_utc":datetime.now(timezone.utc).isoformat(),
              "command":(app.EVIDENCE/"exact-command.txt").read_text().strip(),"exit_code":1}
    try:
        await run(report)
        report["exit_code"] = 0
    except Exception as exc:
        import traceback
        (app.EVIDENCE/"study-error.log").write_text(traceback.format_exc())
        reason = str(exc) if isinstance(exc,(ValueError,AssertionError)) and len(str(exc)) <= 100 else type(exc).__name__
        report["verification_error"] = reason
        print("STUDY FAILED |",reason,flush=True)
    finally:
        for process in ("worker","api","auth"):
            app._stop(process)
        for log in app.LOGS.values():
            log.close()
        OUT.mkdir(parents=True,exist_ok=True)
        (OUT/"result.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n")
    return report["exit_code"]


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
