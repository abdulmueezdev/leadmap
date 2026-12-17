import copy
import hashlib
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.commercial_manifest import freeze_manifest
from scripts.evaluate_commercial_labels import evaluate_rows


class CommercialMetricTests(unittest.TestCase):
    def row(self, case, prediction, label="", cohort="representative", reviewed=False):
        return {"case_id": case, "cohort": cohort, "service": "plumbers",
                "automated_classification": prediction,
                "prediction_frozen_at": "2026-12-17T10:00:00+00:00",
                "independent_reviewer_classification": label,
                "reviewer_id": "owner-1" if reviewed else "",
                "review_timestamp": "2026-12-17T10:01:00+00:00" if reviewed else "",
                "reviewer_role": "owner" if reviewed else "",
                "judgment_source": "permitted_observation" if reviewed else "",
                "reviewer_rationale": "Evidence was checked in scope." if reviewed else "",
                "review_event_count": "1" if reviewed else ""}

    def manifest(self, rows):
        cases = []
        for row in rows:
            digest = hashlib.sha256(row["case_id"].encode()).hexdigest()
            cases.append({
                "case_id": row["case_id"], "cohort": row["cohort"], "service": row["service"],
                "source_provider": "overture_places", "source_record_ref": f"synthetic-ref-{row['case_id']}",
                "source_release": "2026-11-18.0", "applicable_licenses": ["CDLA-Permissive-2.0"],
                "attribution": "Overture and source data; synthetic unit-test manifest.",
                "source_rights_confirmed": True, "rights_confirmation_ref": "synthetic-rights-ref",
                "study_authorized": True, "study_authorization_ref": "synthetic-study-ref",
                "suppression_clear": True, "selection_plan_id": "synthetic-plan-v1",
                "selection_plan_created_at": "2026-12-17T08:00:00+00:00",
                "selected_at": "2026-12-17T09:00:00+00:00",
                "enrollment_frozen_at": "2026-12-17T09:30:00+00:00",
                "prediction_frozen_at": row["prediction_frozen_at"],
                "automated_classification": row["automated_classification"],
                "model_version": "synthetic-unit-test-model-v1",
                "input_sha256": digest, "evidence_sha256": hashlib.sha256((digest + "evidence").encode()).hexdigest(),
            })
        return freeze_manifest({
            "manifest_id": "phase3f-unit-test-v1",
            "manifest_frozen_at": "2026-12-17T10:00:00+00:00",
            "cases": cases,
        })

    def bind(self, rows, manifest):
        locked = {case["case_id"]: case for case in manifest["cases"]}
        for row in rows:
            case = locked[row["case_id"]]
            row.update({
                "manifest_id": manifest["manifest_id"],
                "manifest_sha256": manifest["manifest_sha256"],
                "service": case["service"],
                "metrics_eligible": "true",
                "automated_classification": case["automated_classification"],
                "prediction_frozen_at": case["prediction_frozen_at"],
                "prediction_digest": case["prediction_digest"],
            })
        return rows

    def evaluate(self, rows):
        manifest = self.manifest(rows)
        return evaluate_rows(self.bind(rows, manifest), manifest)

    def test_undefined_metrics_remain_null_until_determinate_reference_labels_exist(self):
        result = self.evaluate([self.row("a", "qualified"), self.row("b", "research_needed")])["representative"]
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["conditional_recall"])
        self.assertIsNone(result["end_to_end_qualification_recall"])
        self.assertIsNone(result["positive_reference_coverage"])
        self.assertIsNone(result["accuracy"])
        self.assertEqual(result["unlabeled_cases"], 2)
        self.assertEqual((result["coverage_numerator"], result["coverage_denominator"]), (0, 2))
        self.assertEqual((result["precision_numerator"], result["precision_denominator"]), (0, 0))
        self.assertEqual((result["conditional_recall_numerator"], result["conditional_recall_denominator"]), (0, 0))
        self.assertEqual(result["automated_abstentions_on_enrolled"], 1)

    def test_conditional_recall_end_to_end_recall_coverage_and_abstentions_are_separate(self):
        rows = [
            self.row("tp", "qualified", "positive", reviewed=True),
            self.row("abstain-positive", "research_needed", "positive", reviewed=True),
            self.row("fn", "low_opportunity", "positive", reviewed=True),
            self.row("fp", "qualified", "negative", reviewed=True),
            self.row("tn", "excluded", "negative", reviewed=True),
        ]
        result = self.evaluate(rows)["representative"]
        self.assertEqual((result["true_positive"], result["false_positive"], result["true_negative"], result["false_negative"]), (1, 1, 1, 1))
        self.assertEqual((result["positive_reference_cases"], result["positive_reference_decisive_predictions"]), (3, 2))
        self.assertEqual(result["conditional_recall"], 0.5)
        self.assertEqual(result["end_to_end_qualification_recall"], 1 / 3)
        self.assertEqual(result["positive_reference_coverage"], 2 / 3)
        self.assertEqual(result["positive_reference_abstentions"], 1)
        self.assertEqual(result["automated_abstentions_on_enrolled"], 1)
        self.assertEqual(result["automated_abstention_rate_on_enrolled"], 0.2)

    def test_cohort_separation_and_ambiguous_or_unscored_predictions(self):
        rows = [
            self.row("a", "promising", "positive", reviewed=True),
            self.row("b", "qualified", "ambiguous", reviewed=True),
            self.row("c", "outside_target", "positive", cohort="challenge", reviewed=True),
        ]
        results = self.evaluate(rows)
        rep = results["representative"]
        self.assertEqual(rep["scored_cases"], 0)
        self.assertEqual(rep["independent_ambiguous_labels"], 1)
        self.assertEqual(rep["positive_reference_cases"], 1)
        self.assertEqual(rep["positive_reference_abstentions"], 1)
        self.assertEqual(results["challenge"]["false_negative"], 1)

    def test_developer_self_review_is_excluded_from_positive_reference_denominators(self):
        dev = self.row("dev", "qualified", "positive", reviewed=True)
        dev["reviewer_role"] = "developer"
        owner = self.row("owner", "qualified", "negative", reviewed=True)
        result = self.evaluate([dev, owner])["representative"]
        self.assertEqual(result["non_independent_labels_excluded"], 1)
        self.assertEqual(result["non_independent_positive_labels_excluded"], 1)
        self.assertEqual(result["positive_reference_cases"], 0)
        self.assertIsNone(result["end_to_end_qualification_recall"])
        self.assertEqual(result["independent_determinate_labels"], 1)
        self.assertEqual(result["precision"], 0.0)

    def test_every_submission_must_match_the_frozen_manifest(self):
        row = self.row("case-a", "qualified", "positive", reviewed=True)
        manifest = self.manifest([row])
        submission = self.bind([dict(row)], manifest)[0]
        for field, value in (("manifest_sha256", "0" * 64), ("service", "roofers"),
                             ("automated_classification", "excluded"), ("prediction_digest", "f" * 64),
                             ("metrics_eligible", "false")):
            tampered = dict(submission)
            tampered[field] = value
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "does not match"):
                evaluate_rows([tampered], manifest)
        missing = self.row("missing", "qualified")
        missing.update(manifest_id=manifest["manifest_id"], manifest_sha256=manifest["manifest_sha256"],
                       metrics_eligible="true", prediction_digest="0" * 64)
        with self.assertRaisesRegex(ValueError, "outside the frozen manifest"):
            evaluate_rows([missing], manifest)
        with self.assertRaisesRegex(ValueError, "every frozen manifest case"):
            evaluate_rows([], manifest)
        with self.assertRaisesRegex(ValueError, "unique"):
            evaluate_rows([submission, dict(submission)], manifest)

    def test_manifest_tampering_and_review_before_manifest_freeze_fail_closed(self):
        row = self.row("case-a", "qualified", "positive", reviewed=True)
        manifest = self.manifest([row])
        submission = self.bind([dict(row)], manifest)[0]
        changed = copy.deepcopy(manifest)
        changed["cases"][0]["service"] = "roofers"
        with self.assertRaisesRegex(ValueError, "checksum"):
            evaluate_rows([submission], changed)
        submission["review_timestamp"] = "2026-12-17T10:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "frozen before timezone-aware review"):
            evaluate_rows([submission], manifest)

    def test_label_requires_judgment_source_rationale_and_audit_event(self):
        for field, value in (("judgment_source", ""), ("reviewer_rationale", "short"), ("review_event_count", "0")):
            row = self.row("case-a", "qualified", "positive", reviewed=True)
            row[field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                self.evaluate([row])


if __name__ == "__main__":
    unittest.main()
