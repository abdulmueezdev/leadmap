"""Emit review-safe Phase 3 aggregate decisions without names, URLs, or contact fields."""
import csv
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "docs/engineering/evidence/phase3/commercial_serial/result.json"
OUT = ROOT / "docs/engineering/evidence/phase3b"


def digest(value):
    return hashlib.sha256(str(value).encode()).hexdigest()[:16]


def main():
    source = json.loads(SOURCE.read_text())
    decisions = []
    case_rows = []
    for case in source["cases"]:
        ref = digest(case["lead_ref"])
        cohort = "challenge" if case["group"] == "challenge" else "representative"
        for service in case["qualification"].get("services", []):
            row = {
                "cohort": cohort,
                "business_ref": ref,
                "service": service["service"],
                "automated_status": service["status"],
                "reference_status": "unlabeled",
                "reference_rationale": "Developer self-review only; no independent human or business confirmation.",
                "eligibility_reason": service["reason"],
                "evidence_refs": [digest(item) for item in service.get("evidence", [])],
                "evidence_sufficient": bool(service.get("evidence")),
                "human_investigation_required": service["status"] in {"research_needed", "promising"},
                "evidence_source_type": "persisted_public_static_audit_and_provider_record",
            }
            decisions.append(row)
            case_rows.append(row)
    OUT.mkdir(parents=True, exist_ok=True)
    summary = {
        "schema_version": "phase3b-sanitized-v1",
        "source": "phase3/commercial_serial/result.json",
        "source_sha256": hashlib.sha256(SOURCE.read_bytes()).hexdigest(),
        "review_type": "developer_self_review_not_independent",
        "business_names_urls_contacts_and_raw_ids_included": False,
        "records": len(source["cases"]),
        "service_decisions": len(decisions),
        "reference_positive_count": 0,
        "precision": None,
        "recall": None,
        "decisions": decisions,
    }
    (OUT / "commercial-decisions-sanitized.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    selected = []
    for cohort in ("representative", "challenge"):
        rows = [row for row in case_rows if row["cohort"] == cohort]
        seen = set()
        for desired in ("promising", "low_opportunity", "research_needed"):
            for row in rows:
                key = row["business_ref"]
                if row["automated_status"] == desired and key not in seen:
                    selected.append(row)
                    seen.add(key)
                    break
    with (OUT / "owner-review-sheet.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, lineterminator="\n", fieldnames=["cohort", "business_ref", "service", "automated_status",
            "reference_status", "reference_rationale", "eligibility_reason", "evidence_refs", "evidence_sufficient",
            "human_investigation_required", "evidence_source_type", "owner_review", "owner_rationale"])
        writer.writeheader()
        for row in selected:
            writer.writerow({**row, "evidence_refs": ";".join(row["evidence_refs"]), "owner_review": "pending", "owner_rationale": "Pending owner assessment"})
    print(f"sanitized_records={len(source['cases'])} service_decisions={len(decisions)} owner_review_rows={len(selected)}")


if __name__ == "__main__":
    main()
