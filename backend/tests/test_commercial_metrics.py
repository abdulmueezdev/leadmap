import unittest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.evaluate_commercial_labels import evaluate_rows


class CommercialMetricTests(unittest.TestCase):
    def row(self, case, prediction, label="", cohort="representative", reviewed=False):
        return {"case_id": case, "cohort": cohort, "automated_classification": prediction,
                "prediction_frozen_at": "2026-12-17T10:00:00+00:00",
                "independent_reviewer_classification": label, "reviewer_id": "owner-1" if reviewed else "",
                "review_timestamp": "2026-12-17T10:01:00+00:00" if reviewed else "",
                "reviewer_role": "owner" if reviewed else "",
                "judgment_source": "permitted_observation" if reviewed else "",
                "reviewer_rationale": "Evidence was checked in scope." if reviewed else "",
                "review_event_count": "1" if reviewed else ""}

    def test_undefined_metrics_remain_null_until_determinate_reference_labels_exist(self):
        result = evaluate_rows([self.row("a", "qualified"), self.row("b", "research_needed")])["representative"]
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["recall"])
        self.assertIsNone(result["accuracy"])
        self.assertEqual(result["unlabeled_cases"], 2)
        self.assertEqual((result["coverage_numerator"], result["coverage_denominator"]), (0, 2))
        self.assertEqual((result["precision_numerator"], result["precision_denominator"]), (0, 0))
        self.assertEqual((result["recall_numerator"], result["recall_denominator"]), (0, 0))
        self.assertEqual((result["accuracy_numerator"], result["accuracy_denominator"]), (0, 0))

    def test_confusion_matrix_and_cohort_separation(self):
        rows = [self.row("a", "qualified", "positive", reviewed=True),
                self.row("b", "qualified", "negative", reviewed=True),
                self.row("c", "low_opportunity", "negative", reviewed=True),
                self.row("d", "outside_target", "positive", reviewed=True, cohort="challenge")]
        results = evaluate_rows(rows)
        rep = results["representative"]
        self.assertEqual((rep["true_positive"], rep["false_positive"], rep["true_negative"], rep["false_negative"]), (1, 1, 1, 0))
        self.assertEqual(rep["precision"], 0.5)
        self.assertEqual(rep["recall"], 1.0)
        self.assertEqual((rep["precision_numerator"], rep["precision_denominator"]), (1, 2))
        self.assertEqual((rep["recall_numerator"], rep["recall_denominator"]), (1, 1))
        self.assertEqual((rep["accuracy_numerator"], rep["accuracy_denominator"]), (2, 3))
        self.assertEqual(results["challenge"]["false_negative"], 1)

    def test_ambiguous_or_unscored_predictions_do_not_enter_confusion_matrix(self):
        result = evaluate_rows([self.row("a", "promising", "positive", reviewed=True),
                                self.row("b", "qualified", "ambiguous", reviewed=True)]) ["representative"]
        self.assertIsNone(result["precision"])
        self.assertEqual(result["scored_cases"], 0)
        self.assertEqual(result["independent_ambiguous_labels"], 1)
        self.assertEqual(result["unscored_automated_ambiguous"], 1)

    def test_invalid_or_duplicate_owner_labels_fail_closed(self):
        invalid = self.row("a", "qualified", "positive")
        with self.assertRaises(ValueError):
            evaluate_rows([invalid])
        with self.assertRaises(ValueError):
            evaluate_rows([self.row("a", "qualified"), self.row("a", "qualified")])

    def test_review_cannot_precede_frozen_prediction(self):
        row = self.row("a", "qualified", "positive", reviewed=True)
        row["review_timestamp"] = "2026-12-16T09:00:00+00:00"
        with self.assertRaises(ValueError):
            evaluate_rows([row])
        row["review_timestamp"] = row["prediction_frozen_at"]
        with self.assertRaises(ValueError):
            evaluate_rows([row])

    def test_developer_self_review_is_excluded_from_reference_metrics(self):
        dev = self.row("dev", "qualified", "positive", reviewed=True)
        dev["reviewer_role"] = "developer"
        owner = self.row("owner", "qualified", "negative", reviewed=True)
        result = evaluate_rows([dev, owner])["representative"]
        self.assertEqual(result["non_independent_labels_excluded"], 1)
        self.assertEqual(result["non_independent_positive_labels_excluded"], 1)
        self.assertEqual(result["independent_determinate_labels"], 1)
        self.assertEqual(result["precision"], 0.0)

    def test_label_requires_judgment_source_rationale_and_audit_event(self):
        for field, value in (("judgment_source", ""), ("reviewer_rationale", "short"), ("review_event_count", "0")):
            row = self.row("a", "qualified", "positive", reviewed=True)
            row[field] = value
            with self.assertRaises(ValueError):
                evaluate_rows([row])

    def test_diagnostic_queue_cannot_be_used_as_commercial_metrics(self):
        row = self.row("a", "qualified", "positive", reviewed=True)
        row["metrics_eligible"] = "false"
        with self.assertRaisesRegex(ValueError, "diagnostic review queues"):
            evaluate_rows([row])


if __name__ == "__main__":
    unittest.main()
