import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.validate_phase3d_enrollment import DIMENSIONS, validate_rows


class Phase3DChallengeEnrollmentTests(unittest.TestCase):
    def row(self, index, dimension):
        return {
            "case_id": f"challenge-{index:012x}",
            "source_provider": "overture_places",
            "source_record_ref": f"source-{index:012x}",
            "source_release": "approved-release",
            "applicable_licenses": "CDLA-Permissive-2.0",
            "attribution": "Source attribution reference",
            "source_rights_basis": "licensed_provider",
            "rights_confirmation_ref": "rights-private-ref-123",
            "data_rights_confirmed": "yes",
            "suppression_clear": "yes",
            "category": "plumbing",
            "location": "Example City, GB",
            "challenge_dimension": dimension,
            "selection_plan_id": "frame-2026-v1",
            "selection_plan_created_at": "2026-12-16T09:00:00Z",
            "selected_before_predictions": "yes",
            "selected_at": "2026-12-17T10:00:00Z",
            "prediction_frozen_at": "",
            "website_url": "",
            "website_url_rights_confirmed": "",
            "observation_permission_confirmed": "",
            "no_url_reason": "Provider record contains no website field",
        }

    def test_target_cohort_requires_rights_suppression_and_all_frozen_dimensions(self):
        dimensions = sorted(DIMENSIONS)
        rows = [self.row(i + 1, dimensions[i % len(dimensions)]) for i in range(11)]
        summary = validate_rows(rows)
        self.assertTrue(summary["ready_to_freeze_predictions"])
        self.assertEqual(summary["total_challenge_cases"], 15)
        self.assertEqual(summary["missing_challenge_dimensions"], [])

    def test_unknown_provider_suppression_and_unsafe_website_fail_closed(self):
        row = self.row(1, sorted(DIMENSIONS)[0])
        row.update(source_provider="google_places", suppression_clear="no",
                   website_url="http://127.0.0.1/admin", website_url_rights_confirmed="yes",
                   observation_permission_confirmed="yes", no_url_reason="")
        summary = validate_rows([row])
        self.assertFalse(summary["ready_to_freeze_predictions"])
        fields = {error[1] for error in summary["errors"]}
        self.assertTrue({"source_provider", "suppression_clear", "website_url"} <= fields)

    def test_empty_template_is_not_misreported_as_enrolled(self):
        summary = validate_rows([])
        self.assertEqual(summary["new_case_count"], 0)
        self.assertEqual(summary["total_challenge_cases"], 4)
        self.assertFalse(summary["ready_to_freeze_predictions"])
        self.assertFalse(summary["contains_case_identifiers_or_urls"])

    def test_prediction_must_be_frozen_after_preselected_cases(self):
        row = self.row(1, sorted(DIMENSIONS)[0])
        row["prediction_frozen_at"] = "2026-12-17T09:59:59Z"
        summary = validate_rows([row])
        self.assertFalse(summary["ready_to_freeze_predictions"])
        self.assertIn("prediction_frozen_at", {error[1] for error in summary["errors"]})

    def test_selection_plan_must_precede_selection(self):
        row = self.row(1, sorted(DIMENSIONS)[0])
        row["selection_plan_created_at"] = "2026-12-17T10:00:01Z"
        summary = validate_rows([row])
        self.assertIn("selection_plan_created_at", {error[1] for error in summary["errors"]})

    def test_rejects_tracking_query_and_non_global_or_placeholder_urls(self):
        for url in ("https://example.org/?token=private", "http://10.0.0.1/", "https://sample.test/"):
            row = self.row(1, sorted(DIMENSIONS)[0])
            row.update(website_url=url, website_url_rights_confirmed="yes",
                       observation_permission_confirmed="yes", no_url_reason="")
            summary = validate_rows([row])
            self.assertIn("website_url", {error[1] for error in summary["errors"]}, url)


if __name__ == "__main__":
    unittest.main()
