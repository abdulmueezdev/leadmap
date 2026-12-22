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

    def test_phase4f_browser_metrics_keep_only_sanitized_counts_and_asset_paths(self):
        network = package_evidence.safe_network({
            "responses": [
                {"method": "GET", "path": "/v1/prospects/dashboard", "status": 200},
                {"method": "POST", "path": "/v1/commercial/pricing-preview", "status": 422},
            ],
            "failed_requests": [],
            "http_errors": [{"method": "POST", "path": "/v1/commercial/pricing-preview", "status": 422}],
            "responsive_route_checks": 36,
            "auth_viewport_checks": 12,
            "mobile_navigation_keyboard_check": True,
        })
        self.assertIn("GET /v1/prospects/dashboard 200", network["unique_responses"])
        self.assertEqual(network["expected_pricing_validation_error_count"], 1)
        self.assertEqual(network["unexpected_http_error_count"], 0)
        self.assertEqual(network["responsive_route_checks"], 36)
        self.assertEqual(network["auth_viewport_checks"], 12)
        self.assertTrue(network["mobile_navigation_keyboard_check"])

        metrics = package_evidence.safe_initial_route({
            "assets": [
                {"path": "/assets/index-A1b2.js", "type": "javascript", "transfer_bytes": 120, "encoded_body_bytes": 100},
                {"path": "/assets/login-C3d4.js", "type": "javascript", "transfer_bytes": 70, "encoded_body_bytes": 50},
                {"path": "/private/token?value=secret", "type": "javascript", "transfer_bytes": 9, "encoded_body_bytes": 8},
            ],
            "discovery_route_additional_javascript_chunks": 1,
        })
        self.assertEqual(metrics["javascript_requests"], 2)
        self.assertEqual(metrics["encoded_body_bytes"], 150)
        self.assertEqual(metrics["discovery_route_additional_javascript_chunks"], 1)
        self.assertNotIn("secret", str(metrics))

    def test_phase4f_worker_measurements_remain_sanitized_and_limited(self):
        value = package_evidence.safe_worker_timing({
            "fixture": "synthetic integration fixture",
            "overlap_repetitions": 3,
            "scan_start_wait_ms": {"min": 42.1, "max": 76.5},
            "persisted_overlap_ms": {"min": 304.5, "max": 355.2},
            "normal_worker_visibility_timeout_seconds": 1800,
            "redelivery_test_visibility_timeout_seconds": 20,
            "serial_audit_admission": "contains no identifiers",
        })
        self.assertEqual(value["repetitions"], 3)
        self.assertEqual(value["measurements"]["scan_submit_to_persisted_start_ms"]["max"], 76.5)
        self.assertIn("11.44-second audit task", value["historical_root_cause"])
        self.assertEqual(value["visibility_timeout_seconds"]["normal_integration_worker"], 1800)
        self.assertNotIn("serial_audit_admission", value)

    def test_phase4f_only_recognizes_same_successful_logout_response_cancellation(self):
        evidence = {
            "responses": [{
                "method": "POST", "path": "/auth/v1/logout", "status": 204,
            }],
            "failed_requests": [{
                "method": "POST", "source": "auth", "path": "/auth/v1/logout",
                "reason": "net::ERR_ABORTED", "response_status": 204,
            }],
            "logout_diagnostics": [{
                "path": "/auth/v1/logout", "response_status": 204,
                "loading_failure": {"canceled": True},
                "stack_frames": [{"path": "/private/path/that-must-not-be-exported"}],
            }],
        }

        summary = package_evidence.safe_network(evidence)

        self.assertEqual(summary["failed_request_count"], 1)
        self.assertEqual(summary["verified_post_response_logout_abort_count"], 1)
        self.assertEqual(summary["unexpected_failed_request_count"], 0)
        self.assertEqual(summary["successful_logout_response_count"], 1)
        self.assertNotIn("private/path", str(summary))

    def test_phase4f_does_not_allow_another_failed_request_or_unverified_logout_abort(self):
        evidence = {
            "responses": [{"method": "POST", "path": "/auth/v1/logout", "status": 204}],
            "failed_requests": [
                {"method": "POST", "source": "auth", "path": "/auth/v1/logout",
                 "reason": "net::ERR_ABORTED", "response_status": 204},
                {"method": "GET", "source": "api", "path": "/v1/leads", "reason": "net::ERR_FAILED"},
            ],
            "logout_diagnostics": [{
                "path": "/auth/v1/logout", "response_status": 204,
                "loading_failure": {"canceled": True},
            }],
        }

        summary = package_evidence.safe_network(evidence)

        self.assertEqual(summary["verified_post_response_logout_abort_count"], 0)
        self.assertEqual(summary["unexpected_failed_request_count"], 2)

    def test_phase4f_only_allows_the_expected_pricing_validation_console_message(self):
        evidence = {
            "console_error_count": 1,
            "console_errors": [{
                "message": "Failed to load resource",
                "path": "/v1/commercial/pricing-preview",
            }],
        }

        summary = package_evidence.safe_network(evidence)

        self.assertEqual(summary["expected_pricing_validation_console_error_count"], 1)
        self.assertEqual(summary["unexpected_console_error_count"], 0)
        evidence["console_error_count"] = 2
        evidence["console_errors"].append({"message": "Unexpected failure", "path": "/v1/leads"})
        summary = package_evidence.safe_network(evidence)
        self.assertEqual(summary["unexpected_console_error_count"], 1)


if __name__ == "__main__":
    unittest.main()
