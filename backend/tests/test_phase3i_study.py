import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.prepare_phase3i_review_packet import _permitted_evidence


class Phase3IStudyPacketTests(unittest.TestCase):
    def test_review_evidence_includes_only_successful_robots_allowed_pages(self):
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
                {"evidence_ref": "allowed-ref", "source_url": permitted_url,
                 "finding_code": "permitted", "title": "Permitted title", "observation": "raw text excluded"},
                {"evidence_ref": "denied-ref", "source_url": denied_url,
                 "finding_code": "must_not_be_reviewed", "title": "Denied title"},
            ],
        }
        urls, findings = _permitted_evidence(audit)
        self.assertEqual(urls, [permitted_url])
        self.assertEqual([row["finding_code"] for row in findings], ["permitted"])
        self.assertNotIn("observation", findings[0])


if __name__ == "__main__":
    unittest.main()
