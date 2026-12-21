import copy
import hashlib
import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.bind_phase3i_reviews import bind_review_submission
from scripts.commercial_manifest import freeze_manifest
from scripts.phase3i_enrollment import CHALLENGE_DIMENSIONS, RELEASE, SERVICE, freeze_enrollment
from scripts.prepare_phase3i_review_packet import build_review_materials


def _fixtures():
    seed = hashlib.sha256(b"phase3i blinded-review synthetic seed").hexdigest()
    cases = []
    for i in range(50):
        case_id = f"case-{i + 1:032x}"
        cohort = "representative" if i < 30 else "challenge"
        cases.append({
            "case_id": case_id, "cohort": cohort, "service": SERVICE,
            "category": "restaurants", "location_id": "lahore_pk",
            "source_provider": "overture_places", "source_record_ref": f"{i + 1:064x}",
            "source_release": RELEASE, "applicable_licenses": ["CC0-1.0"],
            "attribution": "Synthetic test attribution.", "source_rights_confirmed": True,
            "rights_confirmation_ref": "synthetic-rights-ref", "study_authorized": True,
            "study_authorization_ref": "synthetic-study-ref", "suppression_clear": True,
            "suppression_clearance_ref": "synthetic-empty-ledger-ref",
            "selection_plan_id": "phase3i-plan-synthetic-v1",
            "selection_plan_created_at": "2026-12-21T08:00:00+00:00",
            "selected_at": "2026-12-21T09:00:00+00:00",
            "enrollment_frozen_at": "2026-12-21T09:30:00+00:00",
            "website_field_status": "unknown" if i < 21 or i >= 30 else "present",
            "phone_available": bool(i % 2), "provider_confidence_band": "medium",
            "metrics_eligible": True,
        })
    enrollment = freeze_enrollment({
        "schema_version": 1, "manifest_id": "phase3i-enrollment-synthetic-v1",
        "selection_plan_id": "phase3i-plan-synthetic-v1",
        "selection_plan_created_at": "2026-12-21T08:00:00+00:00",
        "selected_at": "2026-12-21T09:00:00+00:00",
        "enrollment_frozen_at": "2026-12-21T09:30:00+00:00",
        "service": SERVICE, "category": "restaurants", "location_id": "lahore_pk",
        "source_provider": "overture_places", "source_release": RELEASE,
        "sampling_seed": seed, "sampling_seed_sha256": hashlib.sha256(bytes.fromhex(seed)).hexdigest(),
        "challenge_dimensions_in_scope": list(CHALLENGE_DIMENSIONS), "cases": cases,
    })
    prediction_rows = []
    for case in enrollment["cases"]:
        digest = hashlib.sha256(case["case_id"].encode()).hexdigest()
        prediction_rows.append({
            key: case[key] for key in (
                "case_id", "cohort", "service", "source_provider", "source_record_ref",
                "source_release", "applicable_licenses", "attribution", "source_rights_confirmed",
                "rights_confirmation_ref", "study_authorized", "study_authorization_ref",
                "suppression_clear", "selection_plan_id", "selection_plan_created_at", "selected_at",
                "enrollment_frozen_at",
            )
        } | {
            "prediction_frozen_at": "2026-12-21T10:00:00+00:00",
            "automated_classification": "research_needed", "model_version": "qualification-v2",
            "input_sha256": digest, "evidence_sha256": hashlib.sha256((digest + "evidence").encode()).hexdigest(),
        })
    predictions = freeze_manifest({
        "manifest_id": "phase3i-predictions-synthetic-v1",
        "manifest_frozen_at": "2026-12-21T10:15:00+00:00", "cases": prediction_rows,
    })
    case_map = {
        "enrollment_sha256": enrollment["enrollment_sha256"],
        "cases": [{"case_id": case["case_id"], "name": f"Synthetic restaurant {i + 1}",
                   "primary_category": "restaurants", "candidate_website_url": None}
                  for i, case in enumerate(enrollment["cases"])],
    }
    website = {"cases": {case["case_id"]: {
        "status": "completed", "dns_status": "resolved_public", "error_code": None,
        "metrics": {"pages_inspected": 1},
        "pages": [{"robots_allowed": True, "outcome": "success", "final_url": "https://example.test/"},
                  {"robots_allowed": False, "outcome": "blocked_robots", "final_url": "https://example.test/private"}],
        "findings": [{"evidence_ref": hashlib.sha256(case["case_id"].encode()).hexdigest(),
                       "finding_code": "seo.title.present", "title": "Page title present",
                       "source_url": "https://example.test/", "observation": "Synthetic raw observation"},
                      {"evidence_ref": "bad", "finding_code": "blocked", "title": "Blocked page",
                       "source_url": "https://example.test/private"}],
    } for case in enrollment["cases"]}}
    return enrollment, predictions, case_map, website


class Phase3IReviewTests(unittest.TestCase):
    def setUp(self):
        self.enrollment, self.predictions, self.case_map, self.website = _fixtures()

    def _build(self):
        return build_review_materials(
            self.enrollment, self.predictions, self.case_map, self.website,
            shuffle=lambda rows: rows.reverse(),
            alias_factory=iter(f"review-{n:020x}" for n in range(1, 51)).__next__,
            packet_id="synthetic-packet-id",
            expected_enrollment_sha256=self.enrollment["enrollment_sha256"],
            expected_prediction_sha256=self.predictions["manifest_sha256"],
        )

    def test_packet_order_aliases_and_metadata_are_blinded(self):
        packet, support = self._build()
        manifest_order = [case["case_id"] for case in self.enrollment["cases"]]
        support_order = [case["internal_case_id"] for case in support["cases"]]
        self.assertNotEqual(manifest_order, support_order)
        self.assertEqual([row["case_ref"] for row in packet["cases"]],
                         [row["case_ref"] for row in support["cases"]])
        serialized = str(packet).casefold()
        for prohibited in ("representative", "challenge", "research_needed", "prediction_digest",
                           "qualification-v2", "website_field_status", "phone_available"):
            self.assertNotIn(prohibited, serialized)
        self.assertNotIn("case-", serialized)
        self.assertTrue(all(case["review"]["decision"] == "" for case in packet["cases"]))
        self.assertEqual(support["cases"][0]["permitted_source_urls"], ["https://example.test/"])
        self.assertNotIn("observation", str(support))
        self.assertNotIn("private", str(support))

    def test_packet_builder_rejects_manifest_or_support_mismatch(self):
        changed = copy.deepcopy(self.predictions)
        changed["cases"].pop()
        with self.assertRaises(ValueError):
            build_review_materials(
                self.enrollment, changed, self.case_map, self.website,
                expected_enrollment_sha256=self.enrollment["enrollment_sha256"],
                expected_prediction_sha256=self.predictions["manifest_sha256"],
            )

    def test_local_reviewer_page_has_no_background_network_or_browser_storage(self):
        page = (ROOT / "docs/engineering/review/phase3i-reviewer.html").read_text(encoding="utf-8")
        lowered = page.casefold()
        for forbidden_api in ("fetch(", "xmlhttprequest", "localstorage", "sessionstorage", "sendbeacon("):
            self.assertNotIn(forbidden_api, lowered)
        for required in ("reviewername", "reviewerrole", "experience", "relationship", "independent",
                         "business_identity", "operating_status", "website_association", "service_fit",
                         "showSaveFilePicker", "owner_lookup_requests"):
            self.assertIn(required.casefold(), lowered)

    def test_binder_requires_owner_appointed_independent_reviewer_and_both_manifests(self):
        packet, support = self._build()
        now = datetime.now(timezone.utc).isoformat()
        owner_appointment = {
            "schema_version": 1, "owner_appointment_reference": "synthetic-owner-appointment",
            "owner_name_or_pseudonym": "Synthetic owner", "reviewer_name_or_pseudonym": "Synthetic human reviewer",
            "owner_decision": "appointed", "owner_confirmed": True,
            "authorized_local_session": True, "appointment_date_utc": now,
        }
        submission = {
            "packet_id": packet["packet_id"],
            "reviewer": {
                "name_or_pseudonym": "Synthetic human reviewer",
                "professional_role": "Local business researcher",
                "relevant_experience": "Synthetic experience for a unit test only.",
                "relationship_to_project": "Synthetic no relationship assertion for test.",
                "owner_appointment_reference": "synthetic-owner-appointment",
                "willing_to_participate": True, "independence_confirmed": True,
                "data_handling_accepted": True, "owner_appointment_confirmed": True,
            },
            "owner_appointment": owner_appointment,
            "cases": [{"case_ref": row["case_ref"], "review": {
                "business_identity": "unknown", "operating_status": "unknown",
                "website_association": "unknown", "service_fit": "unknown",
                "decision": "ambiguous", "rationale": "Synthetic fixture provides insufficient evidence.",
                "evidence_refs": [], "judgment_source": "insufficient_evidence",
                "owner_lookup_requests": ["operating_status"], "review_timestamp": now,
                "review_event_count": 1,
            }} for row in packet["cases"]],
        }
        rows, metrics = bind_review_submission(
            packet=packet, support=support, submission=submission, owner_appointment=owner_appointment,
            enrollment=self.enrollment, predictions=self.predictions,
            expected_enrollment_sha256=self.enrollment["enrollment_sha256"],
            expected_prediction_sha256=self.predictions["manifest_sha256"],
        )
        self.assertEqual(len(rows), 50)
        self.assertEqual(metrics["representative"]["independent_ambiguous_labels"], 30)
        self.assertEqual(metrics["challenge"]["independent_ambiguous_labels"], 20)

        submission["reviewer"]["owner_appointment_confirmed"] = False
        with self.assertRaisesRegex(ValueError, "owner_appointment_confirmed"):
            bind_review_submission(
                packet=packet, support=support, submission=submission, owner_appointment=owner_appointment,
                enrollment=self.enrollment, predictions=self.predictions,
                expected_enrollment_sha256=self.enrollment["enrollment_sha256"],
                expected_prediction_sha256=self.predictions["manifest_sha256"],
            )

        with self.assertRaisesRegex(ValueError, "prediction_checksum_mismatch"):
            bind_review_submission(
                packet=packet, support=support, submission={**submission, "reviewer": {
                    **submission["reviewer"], "owner_appointment_confirmed": True}},
                owner_appointment=owner_appointment,
                enrollment=self.enrollment, predictions=self.predictions,
                expected_enrollment_sha256=self.enrollment["enrollment_sha256"],
                expected_prediction_sha256="0" * 64,
            )

    def test_binder_rejects_missing_case_and_packet_tampering(self):
        packet, support = self._build()
        now = datetime.now(timezone.utc).isoformat()
        owner_appointment = {
            "schema_version": 1, "owner_appointment_reference": "synthetic-owner-appointment",
            "owner_name_or_pseudonym": "Synthetic owner", "reviewer_name_or_pseudonym": "Synthetic reviewer",
            "owner_decision": "appointed", "owner_confirmed": True,
            "authorized_local_session": True, "appointment_date_utc": now,
        }
        submission = {"packet_id": packet["packet_id"], "reviewer": {
            "name_or_pseudonym": "Synthetic reviewer", "professional_role": "Researcher",
            "relevant_experience": "Synthetic experience for test purposes.",
            "relationship_to_project": "No relationship for fixture only.",
            "owner_appointment_reference": "synthetic-owner-appointment",
            "willing_to_participate": True, "independence_confirmed": True,
            "data_handling_accepted": True, "owner_appointment_confirmed": True,
        }, "owner_appointment": owner_appointment, "cases": [{"case_ref": row["case_ref"], "review": {
            "business_identity": "unknown", "operating_status": "unknown", "website_association": "unknown",
            "service_fit": "unknown", "decision": "ambiguous", "rationale": "Synthetic fixture review only.",
            "evidence_refs": [], "judgment_source": "insufficient_evidence", "owner_lookup_requests": [],
            "review_timestamp": now, "review_event_count": 1,
        }} for row in packet["cases"][:-1]]}
        kwargs = dict(packet=packet, support=support, submission=submission, owner_appointment=owner_appointment,
                      enrollment=self.enrollment, predictions=self.predictions,
                      expected_enrollment_sha256=self.enrollment["enrollment_sha256"],
                      expected_prediction_sha256=self.predictions["manifest_sha256"])
        with self.assertRaisesRegex(ValueError, "all_50_randomized_cases"):
            bind_review_submission(**kwargs)
        tampered_packet = copy.deepcopy(packet)
        tampered_packet["cases"][0]["market"] = "changed"
        with self.assertRaisesRegex(ValueError, "packet_checksum_mismatch"):
            bind_review_submission(**{**kwargs, "packet": tampered_packet})


if __name__ == "__main__":
    unittest.main()
