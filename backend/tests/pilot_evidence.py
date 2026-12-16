"""Public pilot identities and reconciliation against independently selected database rows."""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from urllib.parse import urlsplit

from app.services.data_policy import evaluate_overture_sources, can_analyze
from app.services.website_intelligence.safety import normalize_http_url

ROOT = Path(__file__).resolve().parents[2]
PIN = ROOT / "docs/engineering/cohorts/manchester-static-v1.json"
COHORT = "manchester-static-v1"
RELEASE = "2026-11-18.0"
CATEGORIES = {"plumbers", "roofers"}
PROVIDER = "overture_places"
PUBLIC_EVIDENCE = ROOT / "docs/engineering/evidence/phase2c"


def require(condition, code):
    if not condition:
        raise ValueError(code)


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def ref(kind, key):
    require(bool(key), "missing_identifier")
    return f"{kind}_{digest(['leadmap-pilot-v1', kind, str(key)])[:24]}"


def page_url(value):
    if not value:
        return None
    parsed = urlsplit(normalize_http_url(value))
    path = parsed.path if re.fullmatch(r"/[a-zA-Z0-9_./%~-]{0,250}", parsed.path) else "/"
    return f"{parsed.scheme}://{parsed.netloc}{path}"


def load_cohort(path=PIN):
    doc = json.loads(path.read_text())
    require(doc["cohort"] == COHORT and doc["release"] == RELEASE and doc["provider"] == PROVIDER, "wrong_cohort")
    require(doc["notice_sha256"] == hashlib.sha256((ROOT / doc["notice"]).read_bytes()).hexdigest()
            and doc["notice"] == "docs/licenses/CDLA-Permissive-2.0.txt", "invalid_notice")
    records = doc["records"]
    previous = json.loads((ROOT / "docs/engineering/evidence/phase2b/website-audit-pilot.json").read_text())["audits"]
    require(len(records) == len(previous) == 12 and len({r["lead_ref"] for r in records}) == 12, "cohort_size")
    for index, (row, original) in enumerate(zip(records, previous), 1):
        require(row["slot"] == index and row["category"] == original["category"] in CATEGORIES
                and row["website"] == original["provider_website_url"]
                and row["city"].casefold() == "manchester"
                and re.fullmatch(r"lead_[0-9a-f]{24}", row["lead_ref"]), "cohort_changed")
        require(row["source_provider"] == PROVIDER and row["source_data_version"] == RELEASE, "wrong_release")
        require(row["source_provenance"]["provider"] == PROVIDER and row["source_provenance"]["release"] == RELEASE,
                "wrong_provenance")
        policy = evaluate_overture_sources(row["source_provenance"]["sources"])
        require(all(row[k] == policy[k] for k in ("license_id", "attribution", "applicable_licenses"))
                and row["source_provenance"]["source_datasets"] == policy["source_datasets"]
                and can_analyze(PROVIDER, row["license_id"], row["source_provenance"]), "cohort_rights")
    require(digest(records) == doc["records_sha256"], "cohort_digest")
    return doc


# Used for offline snapshot recovery and a second, tenant-bound read after worker/API restart.
# Keep query/body/contact values out of the public projection.
READ_AUDITS = """
SELECT a.id, a.task_id, a.place_id, a.status, a.error_code, a.created_at, a.completed_at,
 a.analyzer_versions, a.analyzer_status, a.identity_status, a.identity_confidence, a.identity_evidence,
 a.website_url, a.metrics, p.source_provider, p.source_data_version, p.external_provider_id,
 p.name, p.city, p.primary_category, p.source_provenance, p.collected_at, p.license_id,
 p.applicable_licenses, p.attribution, p.analysis_allowed, p.retention_allowed,
 (SELECT coalesce(json_agg(json_build_object('ordinal', x.ordinal, 'page_role', x.page_role,
 'page_url', x.page_url, 'final_url', x.final_url, 'outcome', x.outcome,'http_status', x.http_status,
 'response_time_ms', x.response_time_ms,'response_bytes', x.response_bytes, 'tls_verified', x.tls_verified,
 'robots_allowed', x.robots_allowed) ORDER BY x.ordinal), '[]') FROM website_audit_pages x
 WHERE x.audit_id=a.id AND x.user_id=a.user_id) pages,
 (SELECT coalesce(json_agg(json_build_object('id', f.id, 'code', f.finding_code,
 'observation', f.observation_status, 'source', f.source_url, 'values', f.measurement_values,
 'confidence', f.evidence_confidence) ORDER BY f.finding_key), '[]') FROM website_findings f
 WHERE f.audit_id=a.id AND f.place_id=p.id AND f.user_id=a.user_id) findings,
 (SELECT coalesce(json_agg(json_build_object('id', r.id, 'service', r.service_category,
 'refs', r.evidence_finding_ids, 'confidence', r.evidence_confidence,
 'classification', to_jsonb(r)->>'classification') ORDER BY r.service_category), '[]')
 FROM website_recommendations r WHERE r.audit_id=a.id AND r.place_id=p.id AND r.user_id=a.user_id) recommendations,
 (SELECT coalesce(json_agg(DISTINCT c.contact_type ORDER BY c.contact_type), '[]') FROM website_contacts c
 WHERE c.audit_id=a.id AND c.place_id=p.id AND c.user_id=a.user_id) channels
FROM website_audits a JOIN places p ON p.id=a.place_id AND p.user_id=a.user_id
WHERE p.source_provider='overture_places'
"""


def lead_ref(row):
    external = row["external_provider_id"]
    require(external, "no_external_ref")
    if external.startswith("pinned:"):
        require(re.fullmatch(r"pinned:lead_[a-f0-9]{24}", external), "wrong_pin")
        return external.removeprefix("pinned:")
    return ref("lead", PROVIDER + "/" + external)


def audit_snapshot(row, observed, *, cohort, slot, worker_log, legacy=False):
    """Match the raw client receipt to the database. Reject missing rows, orphans and stale output."""
    require(row["source_provider"] == PROVIDER and row["source_data_version"] == RELEASE
            and row["retention_allowed"] and row["analysis_allowed"]
            and can_analyze(PROVIDER, row["license_id"], row["source_provenance"]), "ineligible_audit")
    require(row["id"] == observed["audit_id" if legacy else "id"] and row["place_id"] == observed["place_id"]
            and row["status"] == observed["audit_status" if legacy else "status"]
            and row["status"] in {"completed", "partial", "failed", "cancelled"}
            and row["completed_at"] and row["analyzer_versions"].get("website_intelligence")
            and row["identity_status"] == observed["identity_status"], "audit_receipt_mismatch")
    require(row["task_id"] and row["task_id"] in worker_log, "missing_worker_receipt")
    require(len(row["findings"]) == observed["finding_count"]
            and len(row["pages"]) == len(observed["pages"])
            and len(row["recommendations"]) == len(observed["recommendations"]), "child_count_mismatch")
    if legacy:
        require(row["metrics"].get("duration_ms") == observed.get("duration_ms")
                and page_url(row["website_url"]) == page_url(observed["provider_website_url"]), "old_audit_mismatch")
    else:
        require(row["website_url"] == observed["website_url"] and row["error_code"] == observed["error_code"]
                and row["analyzer_versions"] == observed["analyzer_versions"]
                and row["analyzer_status"] == observed["analyzer_status"]
                and row["metrics"] == observed["metrics"], "result_readback_mismatch")
        require({(f["id"], f["code"], f["observation"], f["source"]) for f in row["findings"]} ==
                {(f["id"], f["finding_code"], f["observation_status"], f["source_url"]) for f in observed["findings"]},
                "finding_readback_mismatch")
        require({(r["id"], r["service"], r["classification"], r["confidence"], tuple(sorted(r["refs"]))) for r in row["recommendations"]} ==
                {(r["id"], r["service_category"], r["classification"], r["evidence_confidence"],
                  tuple(sorted(r["evidence_finding_ids"]))) for r in observed["recommendations"]}, "recommendation_readback_mismatch")
        require(all(all(p[k] == actual[k] for k in p) for p,actual in zip(row["pages"],observed["pages"])), "page_readback_mismatch")
    ids = {f["id"] for f in row["findings"]}
    require(all(r["refs"] and set(r["refs"]) <= ids for r in row["recommendations"]), "evidence_orphan")
    findings = []
    for f in row["findings"]:
        require(re.fullmatch(r"[a-z0-9_.-]{1,100}", f["code"]), "unsafe_code")
        numbers = {k: v for k, v in (f["values"] or {}).items()
                   if k in {"response_time_ms", "response_bytes", "html_bytes", "http_status", "h1_count",
                            "form_count", "booking_link_count", "external_link_count", "missing_alt_count", "head_present", "tls_used",
                            "image_count", "order_link_count", "channel_count", "width_px"}
                   and (type(v) in (int, bool) or (isinstance(v, list) and all(type(n) is int for n in v)))}
        findings.append({"id": ref("finding", f["id"]), "finding_code": f["code"],
                         "observation_status": f["observation"], "source_url": page_url(f["source"]),
                         "confidence": f["confidence"], "measurement_values": numbers})
    metrics = row["metrics"]
    code = row["error_code"]
    stage = (metrics.get("failure") or {}).get("stage")
    if row["status"] != "completed" and not stage:
        stage = {"dns_failure":"dns", "robots_disallowed":"robots", "certificate_error":"tls",
                 "page_inspection_incomplete":"page", "static_markup_incomplete":"static_scope",
                 "analyzer_failure":"analyzing"}.get(code, "historical_stage_unrecorded" if legacy else "worker")
    result = {
        "cohort":cohort, "slot":slot, "provider":PROVIDER, "release":RELEASE,
        "lead_ref":lead_ref(row), "place_ref":ref("place", row["place_id"]), "audit_ref":ref("audit",row["id"]),
        "timestamp_utc":row["created_at"]+"Z", "terminal_utc":row["completed_at"]+"Z",
        "analyzer_version":row["analyzer_versions"]["website_intelligence"],
        "profile":row["analyzer_versions"].get("profile"), "website":page_url(row["website_url"]),
        "status":row["status"], "error_code":code, "failure_stage":stage,
        "identity_status":row["identity_status"], "identity_confidence":row["identity_confidence"],
        "identity_support":[{"type":e["type"],"source_url":page_url(e.get("source_url"))} for e in row["identity_evidence"]],
        "analyzer_status":row["analyzer_status"], "duration_ms":metrics.get("duration_ms"),
        "traffic":metrics.get("traffic"), "channels":row["channels"],
        "failure_details":[{"role":p.get("page_role"), "code":p.get("error_code"), "stage":p.get("stage")}
                           for p in (metrics.get("failed_pages") or [])],
        "pages":[{**p,"page_url":page_url(p["page_url"]),"final_url":page_url(p["final_url"])} for p in row["pages"]],
        "findings":findings,
        "recommendations":[{"id":ref("recommendation",r["id"]), "service":r["service"],
                            "classification":r["classification"],"confidence":r["confidence"],
                            "evidence":[ref("finding",key) for key in r["refs"]]} for r in row["recommendations"]],
        "db_verification":{"relation":"website_audits", "task_ref":ref("task",row["task_id"]),
                           "receipt":"archived API receipt" if legacy else "API after restart",
                           "worker_task_logged":True, "counts_match":True, "same_audit_links":True},
    }
    result["snapshot_sha256"] = digest(result)
    return result
