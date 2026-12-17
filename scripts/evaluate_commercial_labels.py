#!/usr/bin/env python3
"""Evaluate frozen automated predictions against independent CSV labels."""
import argparse
import csv
import json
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
REQUIRED = {"case_id", "cohort", "automated_classification", "prediction_frozen_at",
            "independent_reviewer_classification", "reviewer_id", "review_timestamp",
            "reviewer_rationale"}
REFERENCE_ROLES = {"owner", "independent_reviewer"}
KNOWN_ROLES = REFERENCE_ROLES | {"developer"}


def evaluate_rows(rows):
    cohorts = defaultdict(list)
    seen = set()
    for row in rows:
        if not REQUIRED <= row.keys():
            raise ValueError("CSV is missing required columns")
        case_id = row["case_id"].strip()
        cohort = row["cohort"].strip()
        if not case_id or not cohort or (cohort, case_id) in seen:
            raise ValueError("Case IDs must be present and unique within a cohort")
        seen.add((cohort, case_id))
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
            if reviewed_at.tzinfo is None or reviewed_at <= frozen_at:
                raise ValueError(f"Prediction was not frozen before timezone-aware review ({case_id})")
        cohorts[cohort].append(row)
    return {cohort: _metrics(items) for cohort, items in sorted(cohorts.items())}


def _metrics(items):
    confusion = Counter()
    determinate_reviewer = determinate_pair = ambiguous = unlabeled = 0
    non_independent = non_independent_positive = 0
    for row in items:
        prediction, label = row["automated_classification"].strip(), row["independent_reviewer_classification"].strip().casefold()
        if row.get("metrics_eligible", "").strip().casefold() in {"false", "0", "no"}:
            raise ValueError("purposeful diagnostic review queues cannot be used for commercial accuracy metrics")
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
        predicted = PREDICTIONS.get(prediction)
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
        "true_positive": tp, "false_positive": fp, "true_negative": tn, "false_negative": fn,
        "precision_numerator": tp, "precision_denominator": tp + fp,
        "recall_numerator": tp, "recall_denominator": tp + fn,
        "accuracy_numerator": tp + tn, "accuracy_denominator": determinate_pair,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "accuracy": (tp + tn) / determinate_pair if determinate_pair else None,
        "unscored_automated_ambiguous": determinate_reviewer - determinate_pair,
        "reference_basis": "independent_owner_or_reviewer_labels_only",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv_path", type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    with args.csv_path.open(newline="", encoding="utf-8") as handle:
        result = {"schema_version": 1, "cohorts": evaluate_rows(csv.DictReader(handle))}
    output = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if args.output:
        args.output.write_text(output, encoding="utf-8")
    else:
        print(output, end="")


if __name__ == "__main__":
    main()
