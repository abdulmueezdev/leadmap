#!/usr/bin/env python3
"""Compare sanitized historical scanner and inventory counts without exporting values."""
import argparse
import hashlib
import hmac
import json
import secrets
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import secret_audit  # noqa: E402


def reconcile(inventory_path: Path):
    inventory = json.loads(inventory_path.read_text(encoding="utf-8"))
    legacy = inventory.get("candidates", [])
    legacy_keys = {(row["historical_path"], row["category"], int(row["line"])) for row in legacy}
    current_counts = Counter()
    value_fingerprints = defaultdict(set)
    salt = secrets.token_bytes(32)

    def collect(category, candidate):
        current_counts[category] += 1
        value_fingerprints[category].add(hmac.new(salt, candidate, hashlib.sha256).digest())

    findings = secret_audit.scan_history(on_match=collect)
    distinct = set(findings)
    current_tuples = set()
    for origin, category, line in distinct:
        path = origin.removeprefix("history:")
        current_tuples.add((path, category, line))
    legacy_overlap = legacy_keys & current_tuples
    categories = sorted(set(current_counts) | {row[1] for row in legacy_keys})
    by_category = {}
    for category in categories:
        legacy_category = {row for row in legacy_keys if row[1] == category}
        current_category = {row for row in current_tuples if row[1] == category}
        by_category[category] = {
            "legacy_inventory_rows": len(legacy_category),
            "current_distinct_path_line_matches": len(current_category),
            "current_raw_match_occurrences": current_counts[category],
            "current_distinct_candidate_values": len(value_fingerprints[category]),
            "legacy_location_overlap": len(legacy_category & current_category),
        }
    return {
        "schema_version": 1,
        "method": "reachable_git_blobs_deduplicated_by_object_sha; candidate values grouped with ephemeral in-memory HMAC; no hashes or values persisted",
        "historical_scanner_distinct_path_line_matches": len(distinct),
        "historical_scanner_raw_match_occurrences": sum(current_counts.values()),
        "legacy_inventory_unique_candidates_field": inventory.get("unique_candidates"),
        "legacy_inventory_rows": len(legacy),
        "legacy_inventory_location_overlap": len(legacy_overlap),
        "legacy_inventory_location_rows_not_found_in_current_scope": len(legacy_keys - current_tuples),
        "categories": by_category,
        "separate_test_account_incident": {
            "present_in_legacy_inventory": bool(inventory.get("separate_incident")),
            "owner_action_confirmed": False,
            "status": "unresolved_owner_action_required",
        },
        "owner_controlled_review": "pending; scanner classification is not a rotation or exposure determination",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path, default=ROOT / "docs/engineering/evidence/phase2c/security-inventory.json")
    parser.add_argument("--output", type=Path, default=ROOT / "docs/engineering/evidence/phase3c/historical-secret-reconciliation.json")
    args = parser.parse_args()
    result = reconcile(args.inventory)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"Wrote sanitized reconciliation: {args.output.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
