#!/usr/bin/env python3
"""Evaluate frozen automated predictions against independent CSV labels."""
import argparse
import csv
import json
import sys
from datetime import datetime
from collections import Counter, defaultdict
from pathlib import Path

PREDICTIONS = {
    "qualified": "positive",
    "low_opportunity": "negative",
    "outside_target": "negative",
    "excluded": "negative",
}
LABELS = {"positive", "negative", "ambiguous"}
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.commercial_manifest import load_immutable_manifest, validate_manifest
from scripts.phase3i_enrollment import load_immutable_enrollment, validate_predictions_against_enrollment


REQUIRED = {"manifest_id", "manifest_sha256", "case_id", "cohort", "service",
            "metrics_eligible", "automated_classification", "prediction_frozen_at", "prediction_digest",
            "independent_reviewer_classification", "reviewer_id", "review_timestamp",
            "reviewer_rationale"}
REFERENCE_ROLES = {"owner", "independent_reviewer"}
KNOWN_ROLES = REFERENCE_ROLES | {"developer"}


def _is_true(value):
    return str(value).strip().casefold() in {"true", "1", "yes"}


def evaluate_rows(rows, manifest, *, enrollment=None):
    manifest = validate_manifest(manifest)
    if manifest["manifest_id"].startswith("phase3i-") and enrollment is None:
        raise ValueError("Phase 3I review requires the immutable pre-score enrollment manifest")
    if enrollment is not None:
        validate_predictions_against_enrollment(enrollment, manifest)
    manifest_cases = {case["case_id"]: case for case in manifest["cases"]}
    cohorts = defaultdict(list)
    seen = set()
    for row in rows:
        if not REQUIRED <= row.keys():
            raise ValueError("CSV is missing required columns")
        case_id = row["case_id"].strip()
        cohort = row["cohort"].strip()
        if not case_id or not cohort or case_id in seen:
            raise ValueError("Case IDs must be present and unique in the frozen manifest")
        seen.add(case_id)
        frozen_case = manifest_cases.get(case_id)
        if frozen_case is None:
            raise ValueError("Review submission contains a case outside the frozen manifest")
        locked = {
            "manifest_id": manifest["manifest_id"],
            "manifest_sha256": manifest["manifest_sha256"],
            "case_id": frozen_case["case_id"],
            "cohort": frozen_case["cohort"],
            "service": frozen_case["service"],
            "metrics_eligible": "true",
            "automated_classification": frozen_case["automated_classification"],
            "prediction_frozen_at": frozen_case["prediction_frozen_at"],
            "prediction_digest": frozen_case["prediction_digest"],
        }
        if any(
            (not _is_true(row[key]) if key == "metrics_eligible" else str(row[key]).strip() != value)
            for key, value in locked.items()
        ):
            raise ValueError("Review submission does not match the immutable enrollment and prediction manifest")
        prediction = row["automated_classification"].strip()
        label = row["independent_reviewer_classification"].strip().casefold()
        frozen_text = row["prediction_frozen_at"].strip()
        if not frozen_text:
            raise ValueError(f"Automated prediction must have a frozen timestamp ({case_id})")
        try:
            frozen_at = datetime.fromisoformat(frozen_text.replace("Z", "+00:00"))
        except ValueError as exc:
            raise ValueError(f"Invalid prediction freeze timestamp ({case_id})") from exc
        if frozen_at.tzinfo is None:
            raise ValueError(f"Prediction freeze timestamp must include a timezone ({case_id})")
        if prediction not in {*PREDICTIONS, "promising", "research_needed", "unlabeled"}:
            raise ValueError(f"Unsupported automated classification for {case_id}")
        if label and label not in LABELS:
            raise ValueError(f"Unsupported independent classification for {case_id}")
        if label and (not row["reviewer_id"].strip() or not row["review_timestamp"].strip()):
            raise ValueError(f"A completed independent label requires reviewer and timestamp ({case_id})")
        if row["review_timestamp"].strip():
            try:
                reviewed_at = datetime.fromisoformat(row["review_timestamp"].strip().replace("Z", "+00:00"))
            except ValueError as exc:
                raise ValueError(f"Invalid reviewer timestamp ({case_id})") from exc
            manifest_frozen_at = datetime.fromisoformat(manifest["manifest_frozen_at"].replace("Z", "+00:00"))
            if reviewed_at.tzinfo is None or reviewed_at <= frozen_at or reviewed_at <= manifest_frozen_at:
                raise ValueError(f"Manifest and prediction must be frozen before timezone-aware review ({case_id})")
        cohorts[cohort].append(row)
    if seen != set(manifest_cases):
        raise ValueError("Review submission must contain every frozen manifest case exactly once")
    return {cohort: _metrics(items) for cohort, items in sorted(cohorts.items())}


def _metrics(items):
    confusion = Counter()
    determinate_reviewer = determinate_pair = ambiguous = unlabeled = 0
    non_independent = non_independent_positive = 0
    enrolled_abstentions = positive_references = decisive_positive_references = 0
    positive_reference_abstentions = 0
    for row in items:
        prediction, label = row["automated_classification"].strip(), row["independent_reviewer_classification"].strip().casefold()
        predicted = PREDICTIONS.get(prediction)
        if not predicted:
            enrolled_abstentions += 1
        if not label:
            unlabeled += 1
            continue
        role = row.get("reviewer_role", "").strip().casefold()
        if role not in KNOWN_ROLES:
            raise ValueError(f"A completed review requires an approved reviewer role ({row['case_id']})")
        if not row.get("judgment_source", "").strip():
            raise ValueError(f"A completed review requires its judgment source ({row['case_id']})")
        try:
            event_count = int(row.get("review_event_count", "").strip())
        except (TypeError, ValueError) as exc:
            raise ValueError(f"A completed review requires an audit history ({row['case_id']})") from exc
        if event_count < 1:
            raise ValueError(f"A completed review requires an audit history ({row['case_id']})")
        if len(row.get("reviewer_rationale", "").strip()) < 12:
            raise ValueError(f"A completed review requires a brief rationale ({row['case_id']})")
        if role == "developer":
            non_independent += 1
            non_independent_positive += label == "positive"
            continue
        if label == "ambiguous":
            ambiguous += 1
            continue
        determinate_reviewer += 1
        if label == "positive":
            positive_references += 1
            if predicted:
                decisive_positive_references += 1
            else:
                positive_reference_abstentions += 1
        if predicted:
            determinate_pair += 1
            confusion[(label, predicted)] += 1
    tp = confusion[("positive", "positive")]
    fp = confusion[("negative", "positive")]
    tn = confusion[("negative", "negative")]
    fn = confusion[("positive", "negative")]
    return {
        "enrolled_cases": len(items), "independent_determinate_labels": determinate_reviewer,
        "independent_ambiguous_labels": ambiguous, "unlabeled_cases": unlabeled,
        "non_independent_labels_excluded": non_independent,
        "non_independent_positive_labels_excluded": non_independent_positive,
        "scored_cases": determinate_pair,
        "coverage_numerator": determinate_pair, "coverage_denominator": len(items),
        "coverage": determinate_pair / len(items) if items else None,
        "automated_abstentions_on_enrolled": enrolled_abstentions,
        "automated_abstention_rate_on_enrolled": enrolled_abstentions / len(items) if items else None,
        "unscored_automated_abstentions": determinate_reviewer - determinate_pair,
        "true_positive": tp, "false_positive": fp, "true_negative": tn, "false_negative": fn,
        "precision_numerator": tp, "precision_denominator": tp + fp,
        "conditional_recall_numerator": tp, "conditional_recall_denominator": decisive_positive_references,
        "positive_reference_cases": positive_references,
        "positive_reference_decisive_predictions": decisive_positive_references,
        "positive_reference_abstentions": positive_reference_abstentions,
        "positive_reference_coverage_numerator": decisive_positive_references,
        "positive_reference_coverage_denominator": positive_references,
        "accuracy_numerator": tp + tn, "accuracy_denominator": determinate_pair,
        "precision": tp / (tp + fp) if tp + fp else None,
        "conditional_recall": tp / decisive_positive_references if decisive_positive_references else None,
        "end_to_end_qualification_recall": tp / positive_references if positive_references else None,
        "positive_reference_coverage": decisive_positive_references / positive_references if positive_references else None,
        "accuracy": (tp + tn) / determinate_pair if determinate_pair else None,
        "reference_basis": "independent_owner_or_reviewer_labels_only",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--manifest", type=Path, required=True, help="Read-only private enrollment and prediction manifest")
    parser.add_argument("--enrollment", type=Path, help="Immutable pre-score enrollment manifest (required for Phase 3I)")
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    manifest = load_immutable_manifest(args.manifest)
    if manifest["manifest_id"].startswith("phase3i-") and args.enrollment is None:
        parser.error("--enrollment is required for Phase 3I prediction manifests")
    enrollment = load_immutable_enrollment(args.enrollment) if args.enrollment else None
    with args.csv_path.open(newline="", encoding="utf-8") as handle:
        result = {
            "schema_version": 2,
            "manifest_id": manifest["manifest_id"],
            "manifest_sha256": manifest["manifest_sha256"],
            "cohorts": evaluate_rows(csv.DictReader(handle), manifest, enrollment=enrollment),
        }
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
