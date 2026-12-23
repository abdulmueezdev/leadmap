import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.build_phase3d_review_packet import build_packet, inventory_for, sanitized_packet, write_private


class Phase3DReviewPacketTests(unittest.TestCase):
    def setUp(self):
        self.cohorts = {
            "representative": [self.record("rep")],
            "challenge": [self.record("challenge")],
        }
        self.decisions = [
            self.decision("rep", "promising", "booking_system_integration"),
            self.decision("challenge", "low_opportunity", "website_maintenance"),
            self.decision("unavailable", "research_needed", "new_website_development"),
            self.decision("restricted", "research_needed", "website_redesign"),
        ]
        self.cohorts["representative"].extend([
            self.record("unavailable", website=""),
            self.record("restricted", provider="unsupported_provider"),
        ])
        self.audits = {"cases": [
            self.audit_case("rep", "completed", "verified_official", True),
            self.audit_case("challenge", "completed", "verified_official", False),
            self.audit_case("unavailable", None, None, None),
            self.audit_case("restricted", "completed", "verified_official", True),
        ]}

    @staticmethod
    def record(ref, website="https://public.example.test/", provider="overture_places"):
        return {"lead_ref": ref, "source_provider": provider, "applicable_licenses": ["CDLA-Permissive-2.0"],
                "source_data_version": "fixture-release", "attribution": "Fixture attribution",
                "primary_category": "plumbing", "city": "Example City", "country": "GB", "website": website}

    @staticmethod
    def decision(ref, classification, service):
        return {"lead_ref": ref, "group": "challenge" if ref == "challenge" else "representative",
                "service": service, "qualification": classification, "automated_evidence": ["finding-1"],
                "review": "developer-only-judgment", "reviewer_rationale": "private developer reference",
                "business": "private business name", "candidate": "https://candidate.example.test/"}

    @staticmethod
    def audit_case(ref, status, identity, robots_allowed):
        pages = [] if status is None else [{"page_url": f"https://example.org/{ref}",
                                            "page_role": "homepage", "outcome": "read",
                                            "http_status": 200, "robots_allowed": robots_allowed}]
        return {"lead_ref": ref, "qualification": {"model_version": "qualification-v2", "qualification_ref": f"q-{ref}"},
                "audit": {"audit_ref": f"audit-{ref}", "status": status, "identity_status": identity,
                          "identity_confidence": "medium", "pages": pages,
                          "findings": [{"id": "finding-1", "finding_code": "viewport_missing",
                                        "observation_status": "observed_absent", "confidence": "high",
                                        "source_url": f"https://example.org/{ref}",
                                        "measurement_values": {"viewport_count": 0}}],
                          "snapshot_sha256": f"digest-{ref}"}}

    def test_packet_omits_developer_review_names_candidate_and_contact_fields(self):
        packet = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
        self.assertEqual(len(packet["case_records"]), 3)
        self.assertFalse(packet["metrics_eligible"])
        serialized = str(packet)
        self.assertNotIn("developer-only-judgment", serialized)
        self.assertNotIn("private developer reference", serialized)
        self.assertNotIn("private business name", serialized)
        self.assertNotIn("candidate.example.test", serialized)
        self.assertTrue(all(case["review"] is None and case["review_history"] == [] for case in packet["case_records"]))
        self.assertEqual({case["cohort"] for case in packet["case_records"]}, {"representative", "challenge"})

    def test_only_robots_permitted_page_urls_are_included(self):
        packet = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
        negative = next(c for c in packet["case_records"] if c["review_stratum"] == "negative_example")
        self.assertEqual(negative["permitted_source_urls"], [])
        self.assertFalse(negative["original_evidence"][0]["source_url_permitted"])
        positive = next(c for c in packet["case_records"] if c["review_stratum"] == "positive_candidate")
        self.assertEqual(positive["permitted_source_urls"], ["https://example.org/rep"])

    def test_private_hosts_and_tracking_queries_are_removed_from_source_links(self):
        rep = self.audits["cases"][0]["audit"]
        rep["pages"] = [{"page_url": "https://example.org/rep?token=secret-value#contact",
                          "page_role": "homepage", "outcome": "read", "http_status": 200,
                          "robots_allowed": True}]
        rep["findings"][0]["source_url"] = "https://example.org/rep?token=secret-value#contact"
        challenge = self.audits["cases"][1]["audit"]
        challenge["pages"] = [{"page_url": "http://10.0.0.5/admin", "page_role": "homepage",
                                "outcome": "read", "http_status": 200, "robots_allowed": True}]
        challenge["findings"][0]["source_url"] = "http://10.0.0.5/admin"

        packet = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
        positive = next(row for row in packet["case_records"] if row["review_stratum"] == "positive_candidate")
        negative = next(row for row in packet["case_records"] if row["review_stratum"] == "negative_example")
        self.assertEqual(positive["permitted_source_urls"], ["https://example.org/rep"])
        self.assertNotIn("secret-value", str(positive))
        self.assertEqual(negative["permitted_source_urls"], [])

    def test_inventory_contains_aggregate_counts_without_urls_or_row_ids(self):
        packet = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
        inventory = inventory_for(packet)
        self.assertEqual(inventory["selected_case_count"], 3)
        self.assertEqual(inventory["completed_human_reviews"], 0)
        self.assertFalse(inventory["source_urls_or_reviewer_notes_in_inventory"])
        self.assertNotIn("case_records", inventory)
        self.assertNotIn("case_id", str(inventory))

    def test_sanitized_packet_preserves_prediction_and_case_ids_without_source_urls(self):
        packet = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
        packet["case_records"][0]["review"] = {"reviewer_id": "private-reviewer", "rationale": "private note"}
        packet["case_records"][0]["review_history"] = [{"reviewer_id": "private-reviewer", "rationale": "private note"}]
        public = sanitized_packet(packet)
        self.assertEqual([r["case_id"] for r in public["case_records"]], [r["case_id"] for r in packet["case_records"]])
        self.assertEqual([r["prediction"]["prediction_digest"] for r in public["case_records"]],
                         [r["prediction"]["prediction_digest"] for r in packet["case_records"]])
        self.assertNotIn("permitted_source_urls", str(public))
        self.assertNotIn("https://", str(public))
        self.assertNotIn("private business name", str(public))
        self.assertNotIn("business_case_id", public["case_records"][0])
        self.assertNotIn("private-reviewer", str(public))
        self.assertNotIn("private note", str(public))
        self.assertIsNone(public["case_records"][0]["review"])
        self.assertEqual(public["case_records"][0]["review_history"], [])
        self.assertNotIn("audit_ref", public["case_records"][0]["observation_scope"])
        self.assertEqual(public["case_records"][0]["location"], "GB")
        self.assertTrue(all(ref.startswith("evidence-") for row in public["case_records"] for ref in row["prediction"]["evidence_references"]))
        self.assertTrue(all(ref.startswith("evidence-") for row in public["case_records"] for ref in (item["evidence_ref"] for item in row["original_evidence"])))
        self.assertFalse(public["owner_only"])

    def test_rebuild_preserves_history_for_the_same_frozen_predictions(self):
        first = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
        row = first["case_records"][0]
        row["review"] = {"classification": "ambiguous", "reviewer_id": "owner-pseudonym"}
        row["review_history"] = [{"sequence": 1, "action": "recorded", "current": row["review"]}]
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "private" / "review.json"
            write_private(first, target)
            mode = os.stat(target).st_mode & 0o777
            rebuilt = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
            write_private(rebuilt, target)
            saved = json.loads(target.read_text(encoding="utf-8"))
            self.assertEqual(mode, 0o600)
            self.assertEqual(saved["evaluation_id"], first["evaluation_id"])
            self.assertEqual(saved["case_records"][0]["review"], row["review"])
            self.assertEqual(saved["case_records"][0]["review_history"], row["review_history"])
            self.assertEqual(list(target.parent.glob("review.archive.*.json")), [])

    def test_changed_prediction_archives_prior_packet_and_gets_new_evaluation_id(self):
        first = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
        first["case_records"][0]["review"] = {"classification": "positive", "reviewer_id": "owner-pseudonym"}
        with tempfile.TemporaryDirectory() as tmp:
            target = Path(tmp) / "private" / "review.json"
            write_private(first, target)
            updated = build_packet(self.cohorts, self.decisions, self.audits, per_stratum=1)
            updated["case_records"][0]["prediction"]["prediction_digest"] = "new-frozen-prediction-digest"
            write_private(updated, target)
            saved = json.loads(target.read_text(encoding="utf-8"))
            archives = list(target.parent.glob("review.archive.*.json"))
            self.assertNotEqual(saved["evaluation_id"], first["evaluation_id"])
            self.assertIsNone(saved["case_records"][0]["review"])
            self.assertEqual(len(archives), 1)
            archived = json.loads(archives[0].read_text(encoding="utf-8"))
            self.assertEqual(archived["case_records"][0]["review"]["classification"], "positive")
            self.assertEqual(os.stat(archives[0]).st_mode & 0o777, 0o600)


if __name__ == "__main__":
    unittest.main()
