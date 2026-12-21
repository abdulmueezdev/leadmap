#!/usr/bin/env python3
"""Build a randomized, cohort-blinded Phase 3I human review packet.

The immutable enrollment and prediction manifests are inputs only. Reviewer
aliases and their order are generated independently; the case-to-alias mapping
and business context remain in a separate owner-only local support file.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import secrets
import subprocess
import sys
from pathlib import Path
from typing import Any, Callable
from urllib.parse import urlsplit, urlunsplit

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.commercial_manifest import load_immutable_manifest, validate_manifest
from scripts.phase3i_enrollment import (
    load_immutable_enrollment,
    validate_predictions_against_enrollment,
    write_private_json,
)


EXPECTED_ENROLLMENT_SHA256 = "d371022d4890e4a960a223a6bded07a67fcb0522e2a65ad70d59e3a46001bcf1"
EXPECTED_PREDICTION_SHA256 = "c2b7e853436e6a0ba4ffb44403a8eae5323e1288ac16bc08da38d6aaa984120c"
FORBIDDEN_PACKET_KEYS = {
    "cohort", "selection_cohort", "automated_classification", "automated_predictions_included",
    "prediction", "prediction_digest", "prediction_digests_included", "prediction_manifest_id",
    "prediction_manifest_sha256", "model", "model_version", "model_version_included", "threshold",
    "metrics_eligible", "sampling_seed", "selection_plan_id", "website_field_status", "phone_available",
    "provider_confidence_band", "source_release", "applicable_licenses", "source_record_ref",
    "external_provider_id", "record_sha256", "source_rights_confirmed", "study_authorized",
    "suppression_clear", "audit_status", "dns_status", "pages_inspected", "error_code",
    "manifest_sha256", "enrollment_sha256",
}

COMMON_REVIEW_INSTRUCTIONS = [
    "Assess the business identity, current operating status, website association, and fit for the stated service separately.",
    "Use only permitted evidence. A missing URL, inaccessible page, incomplete audit, or missing fact is unknown, not a negative finding.",
    "If available evidence is insufficient, choose ambiguous and request an owner-supervised local lookup.",
    "Do not contact the business, infer buying intent, or treat public contact information as consent.",
]


def _canonical_sha256(value: Any) -> str:
    payload = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _safe_url(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    try:
        parts = urlsplit(value)
    except ValueError:
        return None
    if parts.scheme not in {"http", "https"} or not parts.netloc or parts.username or parts.password:
        return None
    return urlunsplit((parts.scheme, parts.netloc, parts.path or "/", "", ""))


def _permitted_evidence(audit: dict[str, Any]) -> tuple[list[str], list[dict[str, str]]]:
    permitted = {
        url for page in audit.get("pages", []) if isinstance(page, dict)
        if page.get("robots_allowed") is True and page.get("outcome") == "success"
        if (url := _safe_url(page.get("final_url")))
    }
    citations = sorted(permitted)
    findings: list[dict[str, str]] = []
    for finding in audit.get("findings", []):
        if not isinstance(finding, dict):
            continue
        source = _safe_url(finding.get("source_url"))
        if source not in permitted:
            continue
        code = finding.get("finding_code")
        title = finding.get("title")
        evidence_ref = finding.get("evidence_ref")
        if not all(isinstance(value, str) and value.strip() for value in (code, title, evidence_ref)):
            continue
        # Free-form observations, contact values, analyzer status and audit
        # completion details are deliberately excluded from reviewer metadata.
        findings.append({
            "evidence_ref": evidence_ref,
            "finding_code": code[:120],
            "title": title[:200],
            "source_url": source,
        })
    findings.sort(key=lambda item: (item["source_url"], item["evidence_ref"]))
    return citations, findings


def _assert_no_blinding_metadata(value: Any) -> None:
    if isinstance(value, dict):
        bad = {str(key).casefold() for key in value} & FORBIDDEN_PACKET_KEYS
        if bad:
            raise ValueError("review_packet_contains_blinding_metadata")
        for item in value.values():
            _assert_no_blinding_metadata(item)
    elif isinstance(value, list):
        for item in value:
            _assert_no_blinding_metadata(item)


def build_review_materials(
    enrollment: dict[str, Any],
    predictions: dict[str, Any],
    case_map: dict[str, Any],
    website_evidence: dict[str, Any],
    *,
    shuffle: Callable[[list[dict[str, Any]]], None] | None = None,
    alias_factory: Callable[[], str] | None = None,
    packet_id: str | None = None,
    expected_enrollment_sha256: str | None = EXPECTED_ENROLLMENT_SHA256,
    expected_prediction_sha256: str | None = EXPECTED_PREDICTION_SHA256,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Return the blind packet and private owner-side support data."""
    enrollment = validate_enrollment_shape(enrollment)
    predictions = validate_predictions_shape(predictions)
    validate_predictions_against_enrollment(enrollment, predictions)
    if (expected_enrollment_sha256 is not None
            and enrollment["enrollment_sha256"] != expected_enrollment_sha256):
        raise ValueError("phase3i_enrollment_checkpoint_checksum_mismatch")
    if (expected_prediction_sha256 is not None
            and predictions["manifest_sha256"] != expected_prediction_sha256):
        raise ValueError("phase3i_prediction_checkpoint_checksum_mismatch")
    if case_map.get("enrollment_sha256") != enrollment["enrollment_sha256"]:
        raise ValueError("private_case_map_enrollment_mismatch")

    enrolled = {row["case_id"]: row for row in enrollment["cases"]}
    case_rows = case_map.get("cases")
    audits = website_evidence.get("cases")
    if not isinstance(case_rows, list) or not isinstance(audits, dict):
        raise ValueError("private_support_schema_invalid")
    if {row.get("case_id") for row in case_rows} != set(enrolled) or set(audits) != set(enrolled):
        raise ValueError("private_support_case_set_mismatch")

    make_alias = alias_factory or (lambda: "review-" + secrets.token_hex(10))
    randomize = shuffle or secrets.SystemRandom().shuffle
    source_rows = list(enrollment["cases"])
    randomize(source_rows)
    # Make ordering independence explicit even in the astronomically unlikely
    # event that a random shuffle returns canonical enrollment order.
    if [row["case_id"] for row in source_rows] == [row["case_id"] for row in enrollment["cases"]]:
        source_rows = source_rows[1:] + source_rows[:1]

    aliases = [make_alias() for _ in source_rows]
    if (len(set(aliases)) != len(aliases)
            or any(not isinstance(alias, str) or not alias.startswith("review-") for alias in aliases)):
        raise ValueError("review_alias_generation_failed")
    by_case = {row["case_id"]: row for row in case_rows}
    packet_cases: list[dict[str, Any]] = []
    support_cases: list[dict[str, Any]] = []
    for enrolled_case, case_ref in zip(source_rows, aliases, strict=True):
        case_id = enrolled_case["case_id"]
        local = by_case[case_id]
        citations, findings = _permitted_evidence(audits[case_id])
        packet_cases.append({
            "case_ref": case_ref,
            "service_under_review": "new_website_development",
            "business_category": "restaurant",
            "market": "Lahore, Pakistan",
            "instructions": COMMON_REVIEW_INSTRUCTIONS,
            "review": {
                "business_identity": "",
                "operating_status": "",
                "website_association": "",
                "service_fit": "",
                "decision": "",
                "rationale": "",
                "evidence_refs": [],
                "judgment_source": "",
                "owner_lookup_requests": [],
            },
        })
        support_cases.append({
            "case_ref": case_ref,
            "internal_case_id": case_id,
            "business_name": str(local.get("name") or "").strip(),
            "business_category": "restaurant",
            "market": "Lahore, Pakistan",
            "permitted_source_urls": citations,
            "evidence_findings": findings,
        })

    packet = {
        "schema_version": 1,
        "packet_id": packet_id or secrets.token_hex(12),
        "study_scope": {
            "service": "new_website_development",
            "business_category": "restaurant",
            "market": "Lahore, Pakistan",
        },
        "cases": packet_cases,
    }
    _assert_no_blinding_metadata(packet)
    support = {
        "schema_version": 1,
        "packet_id": packet["packet_id"],
        "packet_sha256": _canonical_sha256(packet),
        "cases": support_cases,
    }
    return packet, support


def validate_enrollment_shape(value: dict[str, Any]) -> dict[str, Any]:
    from scripts.phase3i_enrollment import validate_enrollment

    return validate_enrollment(value)


def validate_predictions_shape(value: dict[str, Any]) -> dict[str, Any]:
    return validate_manifest(value)


def _exactly_one(directory: Path, pattern: str) -> Path:
    matches = list(directory.glob(pattern))
    if len(matches) != 1:
        raise ValueError(f"expected_exactly_one_{pattern.replace('*', 'artifact')}")
    path = matches[0]
    if path.is_symlink() or not path.is_file() or path.stat().st_mode & 0o077:
        raise ValueError("private_source_artifact_permissions_invalid")
    return path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--private-dir", type=Path, required=True,
                        help="Existing owner-only Phase 3I private directory")
    args = parser.parse_args()
    directory = args.private_dir.absolute()
    if directory.is_symlink() or not directory.is_dir() or directory.stat().st_mode & 0o077:
        parser.error("private directory must already exist and be owner-only")
    try:
        backup_check = subprocess.run(
            ["tmutil", "isexcluded", str(directory)], capture_output=True, text=True,
            timeout=10, check=False,
        )
    except (OSError, subprocess.TimeoutExpired):
        parser.error("could not verify the pilot backup exclusion")
    if backup_check.returncode != 0 or "[Excluded]" not in backup_check.stdout:
        parser.error("private directory is not verified as excluded from Time Machine")
    enrollment_path = _exactly_one(directory, "enrollment*.json")
    predictions_path = _exactly_one(directory, "predictions*.json")
    case_map_path = _exactly_one(directory, "case-map*.json")
    evidence_path = _exactly_one(directory, "website-evidence*.json")
    enrollment = load_immutable_enrollment(enrollment_path)
    predictions = load_immutable_manifest(predictions_path)
    case_map = json.loads(case_map_path.read_text(encoding="utf-8"))
    evidence = json.loads(evidence_path.read_text(encoding="utf-8"))
    packet, support = build_review_materials(
        enrollment, predictions, case_map, evidence,
        expected_enrollment_sha256=EXPECTED_ENROLLMENT_SHA256,
        expected_prediction_sha256=EXPECTED_PREDICTION_SHA256,
    )
    order_differs = [row["internal_case_id"] for row in support["cases"]] != [
        row["case_id"] for row in enrollment["cases"]
    ]
    packet_path = directory / f"review-packet-{packet['packet_id']}.json"
    support_path = directory / f"review-support-{packet['packet_id']}.json"
    write_private_json(packet, packet_path)
    try:
        write_private_json(support, support_path)
    except BaseException:
        packet_path.unlink(missing_ok=True)
        raise
    print(json.dumps({
        "status": "prepared_private_not_shared",
        "case_count": len(packet["cases"]),
        "order_differs_from_enrollment": order_differs,
        "case_aliases_used": True,
        "cohort_and_prediction_metadata_in_packet": False,
        "packet_mode": oct(packet_path.stat().st_mode & 0o777),
        "support_mode": oct(support_path.stat().st_mode & 0o777),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
