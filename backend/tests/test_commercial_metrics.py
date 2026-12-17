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
                "review_timestamp": "2026-12-17T10:01:00+00:00" if reviewed else ""}

    def test_undefined_metrics_remain_null_until_determinate_reference_labels_exist(self):
        result = evaluate_rows([self.row("a", "qualified"), self.row("b", "research_needed")])["representative"]
        self.assertIsNone(result["precision"])
        self.assertIsNone(result["recall"])
        self.assertIsNone(result["accuracy"])
        self.assertEqual(result["unlabeled_cases"], 2)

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


if __name__ == "__main__":
    unittest.main()
