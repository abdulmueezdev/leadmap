#!/usr/bin/env python3
"""Safely rerun the sanitized Phase 2 website cohort through static analyzers."""

from __future__ import annotations

import asyncio
import argparse
import json
import time
from datetime import datetime, timezone
from pathlib import Path

from app.services.website_intelligence.audit import inspect_website


ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/engineering/evidence/phase2/website-audit-pilot.json"
OUTPUT = ROOT / "docs/engineering/evidence/phase2b/original-live-retest.json"
SKIPPED = {"not_run", "disabled_unisolated", "withheld_identity_unverified"}


def sanitized_row(prior: dict, index: int, result: dict, fallback_duration_ms: int) -> dict:
    metrics = result.get("metrics", {})
    history = metrics.get("request_history", [])
    analyzers = result.get("analyzer_status", {})
    findings = result.get("findings", [])
    return {
        "original_entry_index": index,
        "sample": prior.get("sample"),
        "location_id": prior.get("location_id"),
        "category": prior.get("category"),
        "city": prior.get("city"),
        "lead_id": "unavailable_in_sanitized_phase2_evidence",
        "business_name": "unavailable_in_sanitized_phase2_evidence",
        "provider_provenance": "unavailable_in_sanitized_phase2_evidence",
        "previous_audit_id": "unavailable_in_sanitized_phase2_evidence",
        "retest_audit_id": "not_persisted_direct_pipeline_retest",
        "website_url": prior.get("provider_website_url"),
        "previous_status": prior.get("audit_status"),
        "previous_failure_code": (prior.get("findings") or [{}])[0].get("finding_code"),
        "previous_page_outcome": (prior.get("pages") or [{}])[0].get("outcome"),
        "previous_http_status": (prior.get("pages") or [{}])[0].get("http_status"),
        "retest_status": result.get("status"),
        "retest_error_code": result.get("error_code"),
        "failure_details": metrics.get("failure", {}),
        "duration_ms": metrics.get("duration_ms", fallback_duration_ms),
        "dns_resolutions": [resolution for fetch in history for resolution in fetch.get("dns_resolutions", [])],
        "robots": [
            {
                "status": fetch.get("robots_status"),
                "policy": fetch.get("robots_policy"),
                "redirects": fetch.get("robots_redirects", []),
                "failure_class": fetch.get("failure_details", {}).get("robots_failure_class"),
            }
            for fetch in history
            if fetch.get("robots_status") is not None or fetch.get("robots_redirects")
        ],
        "http_requests": [
            {
                "url": fetch.get("requested_url"),
                "status": fetch.get("status_code"),
                "error_code": fetch.get("error_code"),
                "stage": fetch.get("stage"),
                "failure_category": fetch.get("failure_category"),
                "redirects": fetch.get("redirects", []),
                "failure_details": fetch.get("failure_details", {}),
            }
            for fetch in history
        ],
        "pages": result.get("pages", []),
        "identity_status": result.get("identity_status"),
        "identity_evidence_types": [row.get("type") for row in result.get("identity_evidence", [])],
        "analyzer_status": analyzers,
        "analyzers_attempted": [
            key for key, value in analyzers.items()
            if isinstance(value, str) and key not in {"browser", "pipeline_stage"} and value not in SKIPPED
        ],
        "analyzers_skipped": [
            {"analyzer": key, "reason": value}
            for key, value in analyzers.items() if isinstance(value, str) and value in SKIPPED
        ],
        "finding_summary": [
            {
                "code": finding.get("finding_code"),
                "category": finding.get("category"),
                "status": finding.get("observation_status"),
                "severity": finding.get("severity"),
                "source_url": finding.get("source_url"),
            }
            for finding in findings
        ],
        "contact_count": len(result.get("contacts", [])),
        "recommendation_count": len(result.get("recommendations", [])),
        "html_response_bytes": metrics.get("html_response_bytes", 0),
        "application_response_bytes": metrics.get("application_response_bytes", 0),
        "static_markup_incomplete": metrics.get("static_markup_incomplete"),
    }


def write_evidence(rows: list[dict], *, complete: bool) -> None:
    payload = {
        "phase": "2B",
        "run_at_utc": datetime.now(timezone.utc).isoformat(),
        "complete": complete,
        "environment": "approved execution; SafeWebsiteClient through inspect_website; strict system trust; transparent LeadMap user agent; no browser; no production credentials",
        "cohort": "original_phase2_twelve",
        "identity_limit": "Sanitized Phase 2 evidence lacks lead IDs, business names, audit IDs and provider provenance. Retest identity remains uncertain because those business facts were unavailable.",
        "persistence_limit": "This direct pipeline rerun did not create database audit rows; original database records and worker logs were unavailable in the sanitized bundle.",
        "audits": rows,
    }
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only-index", type=int, action="append", help="rerun one or more 1-based original entry numbers")
    args = parser.parse_args()
    source = json.loads(SOURCE.read_text(encoding="utf-8"))
    prior_rows = source.get("audits", [])
    if len(prior_rows) != 12:
        raise SystemExit(f"expected 12 original rows; found {len(prior_rows)}")
    if args.only_index:
        current = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.is_file() else {}
        result_by_index = {
            row.get("original_entry_index"): row for row in current.get("audits", [])
            if isinstance(row, dict) and isinstance(row.get("original_entry_index"), int)
        }
        indices = sorted(set(args.only_index))
        if any(index < 1 or index > len(prior_rows) for index in indices):
            raise SystemExit("--only-index must be between 1 and 12")
    else:
        result_by_index = {}
        indices = list(range(1, len(prior_rows) + 1))

    async def cancelled() -> bool:
        return False

    async def progress(_current: int, _total: int) -> None:
        return None

    async def stage(_name: str) -> None:
        return None

    for index in indices:
        prior = prior_rows[index - 1]
        started = time.monotonic()
        try:
            audit = await inspect_website(
                {"city": prior.get("city"), "primary_category": prior.get("category")},
                prior["provider_website_url"],
                cancelled=cancelled,
                progress=progress,
                stage_callback=stage,
            )
        except Exception as exc:
            audit = {
                "status": "failed",
                "error_code": "pipeline_exception",
                "identity_status": "candidate_uncertain",
                "identity_evidence": [],
                "findings": [],
                "contacts": [],
                "recommendations": [],
                "analyzer_status": {"pipeline_stage": "failed"},
                "metrics": {
                    "duration_ms": round((time.monotonic() - started) * 1000),
                    "failure": {"stage": "pipeline", "exception_type": type(exc).__name__},
                    "request_history": [],
                },
            }
        result_by_index[index] = sanitized_row(prior, index, audit, round((time.monotonic() - started) * 1000))
        results = [result_by_index[key] for key in sorted(result_by_index)]
        write_evidence(results, complete=len(results) == len(prior_rows))
        print(json.dumps({
            "original_entry_index": index,
            "host": Path(prior["provider_website_url"].split("/", 3)[2]).name,
            "status": audit.get("status"),
            "error_code": audit.get("error_code"),
            "duration_ms": result_by_index[index]["duration_ms"],
        }), flush=True)

    results = [result_by_index[key] for key in sorted(result_by_index)]
    write_evidence(results, complete=len(results) == len(prior_rows))
    print(json.dumps({
        "evidence_path": str(OUTPUT.relative_to(ROOT)),
        "audits": len(results),
        "completed": sum(row["retest_status"] == "completed" for row in results),
        "partial": sum(row["retest_status"] == "partial" for row in results),
        "failed": sum(row["retest_status"] == "failed" for row in results),
    }))


if __name__ == "__main__":
    asyncio.run(main())
