#!/usr/bin/env python3
"""Bind an authorized local human review to both frozen Phase 3I manifests."""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from scripts.commercial_manifest import load_immutable_manifest, validate_manifest
from scripts.evaluate_commercial_labels import REQUIRED, evaluate_rows
from scripts.phase3i_enrollment import (
    load_immutable_enrollment,
    validate_enrollment,
    validate_predictions_against_enrollment,
)
from scripts.prepare_phase3i_review_packet import (
    EXPECTED_ENROLLMENT_SHA256,
    EXPECTED_PREDICTION_SHA256,
    _canonical_sha256,
)


FIELD_CHECKS = {"supported", "unknown", "inconsistent"}
DECISIONS = {"positive", "negative", "ambiguous"}
JUDGMENT_SOURCES = {
    "permitted_existing_evidence", "owner_supervised_local_lookup", "both", "insufficient_evidence",
}
CSV_EXTRA_COLUMNS = (
    "business_identity", "operating_status", "website_association", "service_fit",
    "reviewer_role", "judgment_source", "review_event_count", "evidence_refs", "owner_lookup_requests",
)


def _required_string(value: Any, label: str, *, minimum: int = 1) -> str:
    if not isinstance(value, str) or len(value.strip()) < minimum:
        raise ValueError(f"reviewer_{label}_required")
    return value.strip()


def validate_appointment(reviewer: Any, owner_appointment: Any) -> dict[str, str]:
    if not isinstance(reviewer, dict):
        raise ValueError("reviewer_appointment_required")
    required = (
        "name_or_pseudonym", "professional_role", "relevant_experience",
        "relationship_to_project", "owner_appointment_reference",
    )
    result = {key: _required_string(reviewer.get(key), key, minimum=2 if key != "relevant_experience" else 12)
              for key in required}
    for key in ("willing_to_participate", "independence_confirmed", "data_handling_accepted",
                "owner_appointment_confirmed"):
        if reviewer.get(key) is not True:
            raise ValueError(f"reviewer_{key}_required")
    if (not isinstance(owner_appointment, dict) or owner_appointment.get("schema_version") != 1
            or owner_appointment.get("owner_decision") != "appointed"
            or owner_appointment.get("owner_confirmed") is not True
            or owner_appointment.get("authorized_local_session") is not True):
        raise ValueError("owner_appointment_receipt_required")
    owner_ref = _required_string(owner_appointment.get("owner_appointment_reference"), "owner_reference")
    _required_string(owner_appointment.get("owner_name_or_pseudonym"), "owner_name")
    reviewer_name = _required_string(owner_appointment.get("reviewer_name_or_pseudonym"), "appointed_reviewer")
    if owner_ref != result["owner_appointment_reference"] or reviewer_name != result["name_or_pseudonym"]:
        raise ValueError("owner_appointment_receipt_does_not_match_reviewer")
    appointment_date = owner_appointment.get("appointment_date_utc")
    if not isinstance(appointment_date, str) or not appointment_date.strip():
        raise ValueError("owner_appointment_date_required")
    try:
        parsed_date = datetime.fromisoformat(appointment_date.replace("Z", "+00:00"))
    except ValueError as exc:
        raise ValueError("owner_appointment_date_invalid") from exc
    if parsed_date.tzinfo is None:
        raise ValueError("owner_appointment_date_must_be_timezone_aware")
    result["reviewer_role"] = "independent_reviewer"
    return result


def bind_review_submission(
    *,
    packet: dict[str, Any],
    support: dict[str, Any],
    submission: dict[str, Any],
    owner_appointment: dict[str, Any],
    enrollment: dict[str, Any],
    predictions: dict[str, Any],
    expected_enrollment_sha256: str,
    expected_prediction_sha256: str,
) -> tuple[list[dict[str, str]], dict[str, dict[str, Any]]]:
    enrollment = validate_enrollment(enrollment)
    predictions = validate_manifest(predictions)
    validate_predictions_against_enrollment(enrollment, predictions)
    if enrollment["enrollment_sha256"] != expected_enrollment_sha256:
        raise ValueError("review_enrollment_checksum_mismatch")
    if predictions["manifest_sha256"] != expected_prediction_sha256:
        raise ValueError("review_prediction_checksum_mismatch")
    if support.get("packet_id") != packet.get("packet_id") or submission.get("packet_id") != packet.get("packet_id"):
        raise ValueError("review_packet_binding_mismatch")
    if support.get("packet_sha256") != _canonical_sha256(packet):
        raise ValueError("review_packet_checksum_mismatch")

    reviewer = validate_appointment(submission.get("reviewer"), owner_appointment)
    if submission.get("owner_appointment") != owner_appointment:
        raise ValueError("owner_appointment_submission_mismatch")
    packet_cases = packet.get("cases")
    support_cases = support.get("cases")
    review_cases = submission.get("cases")
    if not all(isinstance(value, list) for value in (packet_cases, support_cases, review_cases)):
        raise ValueError("review_case_list_invalid")
    refs = [case.get("case_ref") for case in packet_cases]
    support_refs = [case.get("case_ref") for case in support_cases]
    review_refs = [case.get("case_ref") for case in review_cases]
    if (len(refs) != 50 or len(set(refs)) != 50 or support_refs != refs
            or len(review_refs) != 50 or len(set(review_refs)) != 50 or set(review_refs) != set(refs)):
        raise ValueError("review_submission_must_match_all_50_randomized_cases")

    aliases = {case["case_ref"]: case for case in support_cases}
    enrollment_by_id = {case["case_id"]: case for case in enrollment["cases"]}
    prediction_by_id = {case["case_id"]: case for case in predictions["cases"]}
    if ({case.get("internal_case_id") for case in support_cases} != set(enrollment_by_id)
            or set(prediction_by_id) != set(enrollment_by_id)):
        raise ValueError("private_case_binding_does_not_match_both_manifests")

    rows: list[dict[str, str]] = []
    for submitted in review_cases:
        case_ref = submitted["case_ref"]
        private_case = aliases[case_ref]
        case_id = private_case["internal_case_id"]
        enrolled = enrollment_by_id[case_id]
        predicted = prediction_by_id[case_id]
        review = submitted.get("review")
        if not isinstance(review, dict) or review.get("decision") not in DECISIONS:
            raise ValueError("every_frozen_case_requires_a_completed_review")
        for field in ("business_identity", "operating_status", "website_association", "service_fit"):
            if review.get(field) not in FIELD_CHECKS:
                raise ValueError(f"review_{field}_check_required")
        rationale = _required_string(review.get("rationale"), "rationale", minimum=12)
        judgment_source = review.get("judgment_source")
        if judgment_source not in JUDGMENT_SOURCES:
            raise ValueError("review_judgment_source_required")
        evidence_refs = review.get("evidence_refs")
        if not isinstance(evidence_refs, list) or len(evidence_refs) != len(set(evidence_refs)):
            raise ValueError("review_evidence_refs_invalid")
        available_refs = {
            *private_case.get("permitted_source_urls", []),
            *(finding["evidence_ref"] for finding in private_case.get("evidence_findings", [])),
        }
        if not set(evidence_refs) <= available_refs:
            raise ValueError("review_cites_evidence_outside_the_private_support_file")
        lookups = review.get("owner_lookup_requests", [])
        if not isinstance(lookups, list) or not set(lookups) <= {
            "business_identity", "operating_status", "website_association", "service_fit",
        }:
            raise ValueError("owner_lookup_request_invalid")
        reviewed_at = review.get("review_timestamp")
        if not isinstance(reviewed_at, str) or not reviewed_at.strip():
            raise ValueError("review_timestamp_required")
        try:
            parsed = datetime.fromisoformat(reviewed_at.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError("review_timestamp_invalid") from exc
        if parsed.tzinfo is None or parsed > datetime.now(timezone.utc):
            raise ValueError("review_timestamp_must_be_timezone_aware_and_not_future")
        try:
            event_count = int(review.get("review_event_count"))
        except (TypeError, ValueError) as exc:
            raise ValueError("review_event_history_required") from exc
        if event_count < 1:
            raise ValueError("review_event_history_required")

        rows.append({
            "manifest_id": predictions["manifest_id"],
            "manifest_sha256": predictions["manifest_sha256"],
            "case_id": case_id,
            "cohort": enrolled["cohort"],
            "service": enrolled["service"],
            "metrics_eligible": "true",
            "automated_classification": predicted["automated_classification"],
            "prediction_frozen_at": predicted["prediction_frozen_at"],
            "prediction_digest": predicted["prediction_digest"],
            "independent_reviewer_classification": review["decision"],
            "reviewer_id": reviewer["name_or_pseudonym"],
            "review_timestamp": reviewed_at,
            "reviewer_rationale": rationale,
            "reviewer_role": reviewer["reviewer_role"],
            "business_identity": review["business_identity"],
            "operating_status": review["operating_status"],
            "website_association": review["website_association"],
            "service_fit": review["service_fit"],
            "judgment_source": judgment_source,
            "review_event_count": str(event_count),
            "evidence_refs": json.dumps(evidence_refs, separators=(",", ":")),
            "owner_lookup_requests": json.dumps(lookups, separators=(",", ":")),
        })
    rows.sort(key=lambda row: row["case_id"])
    metrics = evaluate_rows(rows, predictions, enrollment=enrollment)
    return rows, metrics


def _write_private(path: Path, content: str) -> None:
    path = path.absolute()
    if path.is_symlink() or "private_review" not in path.parts:
        raise ValueError("review_outputs_must_stay_under_private_review")
    private_index = path.parts.index("private_review")
    current = Path(*path.parts[:private_index + 1])
    if current.is_symlink():
        raise ValueError("private_review_directory_invalid")
    current.mkdir(exist_ok=True, parents=True, mode=0o700)
    os.chmod(current, 0o700)
    for part in path.parts[private_index + 1:-1]:
        current = current / part
        if current.is_symlink():
            raise ValueError("private_review_directory_invalid")
        current.mkdir(exist_ok=True, mode=0o700)
        os.chmod(current, 0o700)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="") as handle:
            handle.write(content)
            handle.flush()
            os.fsync(handle.fileno())
        os.chmod(path, 0o400)
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("packet", "support", "submission", "appointment", "enrollment", "predictions", "output_dir"):
        parser.add_argument(f"--{name.replace('_', '-')}", type=Path, required=True)
    args = parser.parse_args()
    packet = json.loads(args.packet.read_text(encoding="utf-8"))
    support = json.loads(args.support.read_text(encoding="utf-8"))
    submission = json.loads(args.submission.read_text(encoding="utf-8"))
    owner_appointment = json.loads(args.appointment.read_text(encoding="utf-8"))
    enrollment = load_immutable_enrollment(args.enrollment)
    predictions = load_immutable_manifest(args.predictions)
    rows, metrics = bind_review_submission(
        packet=packet, support=support, submission=submission, owner_appointment=owner_appointment,
        enrollment=enrollment,
        predictions=predictions, expected_enrollment_sha256=EXPECTED_ENROLLMENT_SHA256,
        expected_prediction_sha256=EXPECTED_PREDICTION_SHA256,
    )
    output_dir = args.output_dir.absolute()
    if "private_review" not in output_dir.parts:
        parser.error("--output-dir must be owner-only under private_review/")
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    csv_path = output_dir / f"phase3i-bound-reviews-{stamp}.csv"
    metrics_path = output_dir / f"phase3i-review-metrics-{stamp}.json"
    columns = sorted(REQUIRED | set(CSV_EXTRA_COLUMNS))
    import io
    buffer = io.StringIO(newline="")
    writer = csv.DictWriter(buffer, fieldnames=columns)
    writer.writeheader()
    writer.writerows(rows)
    _write_private(csv_path, buffer.getvalue())
    try:
        _write_private(metrics_path, json.dumps({
            "status": "genuine_independent_reviews_bound",
            "enrollment_sha256": enrollment["enrollment_sha256"],
            "prediction_manifest_sha256": predictions["manifest_sha256"],
            "metrics_by_cohort": metrics,
        }, sort_keys=True, indent=2) + "\n")
    except BaseException:
        csv_path.unlink(missing_ok=True)
        raise
    print(json.dumps({"status": "bound_and_evaluated", "case_count": len(rows),
                      "cohort_count": len(metrics), "output_mode": "0400"}, sort_keys=True))


if __name__ == "__main__":
    main()
