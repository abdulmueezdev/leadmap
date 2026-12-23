#!/usr/bin/env python3
"""Create a pseudonymous, unlabeled review sheet from the frozen Phase 3 baseline."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COHORTS = ROOT / "docs/engineering/cohorts/qualification-cohorts-v1.json"
DECISIONS = ROOT / "docs/engineering/evidence/phase3/commercial-accuracy.json"
OUTPUT = ROOT / "docs/engineering/evidence/phase3c/owner-review-sheet.csv"
FROZEN_AT = "2026-12-16T22:53:29Z"  # Phase 3B checkpoint commit timestamp


def build_rows(cohorts, decisions):
    case_context = {}
    for name in ("representative", "challenge"):
        for record in cohorts.get(name, []):
            key = record["lead_ref"]
            case_context[key] = {"cohort": name, "category": record.get("primary_category") or record.get("category", ""),
                                 "city": record.get("city", ""), "country": record.get("country", ""),
                                 "license_id": record.get("license_id", ""),
                                 "audit_ref": record.get("source_audit", "")}
    rows = []
    for decision in decisions:
        ref = decision["lead_ref"]
        context = case_context.get(ref, {})
        audit_ref = decision.get("audit_ref") or context.get("audit_ref", "")
        evidence = decision.get("automated_evidence") or decision.get("review_evidence") or []
        rows.append({
            "case_id": "service-case-" + hashlib.sha256(f"{ref}|{decision.get('service', '')}".encode()).hexdigest()[:12],
            "business_case_id": "business-case-" + hashlib.sha256(ref.encode()).hexdigest()[:12],
            "cohort": context.get("cohort", decision.get("group", "")),
            "business_category": context.get("category", decision.get("niche", "")),
            "location": ", ".join(x for x in (context.get("city", ""), context.get("country", "")) if x),
            "applicable_license": context.get("license_id", ""),
            "service_proposed": decision.get("service", ""),
            "authorized_observation_source_ref": audit_ref,
            "evidence_references": " ".join(evidence),
            "automated_classification": decision.get("qualification", "research_needed"),
            "prediction_frozen_at": FROZEN_AT,
            "known_limitations": "Existing 30 representative / 4 challenge cohort only; static inspection and identity limits apply. Re-open authorized source and record its current observation before adjudication.",
            "independent_reviewer_classification": "",
            "reviewer_rationale": "",
            "reviewer_id": "",
            "review_timestamp": "",
        })
    return rows


def main():
    cohorts = json.loads(COHORTS.read_text(encoding="utf-8"))
    decisions = json.loads(DECISIONS.read_text(encoding="utf-8"))["decisions"]
    rows = build_rows(cohorts, decisions)
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(f"Wrote {len(rows)} unlabeled pseudonymous review rows")


if __name__ == "__main__":
    main()
