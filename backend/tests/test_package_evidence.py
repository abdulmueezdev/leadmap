"""Focused checks for phase-scoped allowlisted evidence packaging."""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "scripts"))

import package_evidence


class PackageEvidenceTests(unittest.TestCase):
    def test_phase4e_commercial_api_routes_are_allowlisted_without_raw_ids(self):
        value = package_evidence.safe_network({
            "responses": [
                {"method": "POST", "path": "/v1/prospects/:id/proposals", "status": 201},
                {"method": "PATCH", "path": "/v1/project-plans/:id", "status": 200},
                {"method": "POST", "path": "/v1/commercial/pricing-preview", "status": 200},
                {"method": "GET", "path": "/v1/prospects/123e4567/private/proposals", "status": 200},
            ],
        })

        self.assertEqual(value["request_count"], 3)
        self.assertIn("POST /v1/prospects/:id/proposals 201", value["unique_responses"])
        self.assertIn("PATCH /v1/project-plans/:id 200", value["unique_responses"])
        self.assertIn("POST /v1/commercial/pricing-preview 200", value["unique_responses"])
        self.assertFalse(any("123e4567" in path for path in value["unique_responses"]))

    def test_phase4e_is_an_available_sanitized_report_target(self):
        self.assertIn("phase4e", package_evidence.PHASE_CHOICES)
        self.assertIn("phase4f", package_evidence.PHASE_CHOICES)
        self.assertIn("10-commercial-research-plan-and-proposal.png", package_evidence.PHASE4E_SCREENSHOTS)
        self.assertIn("11-commercial-proposal-after-frontend-restart.png", package_evidence.PHASE4E_SCREENSHOTS)
        self.assertIn("12-commercial-workspace-mobile.png", package_evidence.PHASE4E_SCREENSHOTS)


if __name__ == "__main__":
    unittest.main()
