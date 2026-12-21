import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.run_phase3i_study import _blind_case


class Phase3IStudyPacketTests(unittest.TestCase):
    def test_blind_packet_cites_only_successful_robots_allowed_pages(self):
        case = {
            "case_id": "case-" + "a" * 32,
            "service": "new_website_development",
            "category": "restaurants",
            "location_id": "lahore_pk",
            "source_release": "2026-11-18.0",
            "applicable_licenses": ["CDLA-Permissive-2.0"],
            "source_record_ref": "b" * 64,
        }
        permitted_url = "https://example.test/about"
        denied_url = "https://example.test/private"
        audit = {
            "status": "completed",
            "error_code": None,
            "metrics": {"pages_inspected": 2},
            "pages": [
                {"robots_allowed": True, "outcome": "success", "final_url": permitted_url,
                 "page_url": permitted_url},
                {"robots_allowed": False, "outcome": "blocked_robots", "final_url": denied_url,
                 "page_url": denied_url},
            ],
            "findings": [
                {"source_url": permitted_url, "finding_code": "permitted"},
                {"source_url": denied_url, "finding_code": "must_not_be_reviewed"},
            ],
        }
        packet_case = _blind_case(case, audit)
        self.assertEqual(packet_case["permitted_source_urls"], [permitted_url])
        self.assertEqual(packet_case["source_citations"], [permitted_url])
        self.assertEqual([row["finding_code"] for row in packet_case["audit_scope"]["findings"]], ["permitted"])
        self.assertNotIn("cohort", packet_case)
        self.assertFalse({"automated_classification", "prediction_digest", "model_version"} & set(packet_case))


if __name__ == "__main__":
    unittest.main()
