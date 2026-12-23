import copy
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from scripts.commercial_manifest import freeze_manifest
from scripts.evaluate_commercial_labels import evaluate_rows
from scripts.phase3i_enrollment import (
    CHALLENGE_DIMENSIONS, CHALLENGE_SIZE, RELEASE, SERVICE, confidence_band,
    freeze_enrollment, load_immutable_enrollment, pseudonym, select_cohorts,
    validate_predictions_against_enrollment, write_immutable_enrollment,
)


def candidates(count=120):
    secret = bytes(range(32))
    rows = []
    for index in range(count):
        website = "unknown" if index % 3 else "present"
        rows.append({
            "case_id": pseudonym(secret, "case", f"synthetic-source-{index}"),
            "source_record_ref": pseudonym(secret, "source", f"synthetic-source-{index}"),
            "website_field_status": website,
            "phone_available": index % 4 != 0,
            "provider_confidence_band": ("low", "medium", "high", "missing")[index % 4],
            "source_provider": "overture_places",
            "source_release": RELEASE,
            "source_rights_confirmed": True,
            "study_authorized": True,
            "suppression_clear": True,
        })
    return rows


def enrollment_document(selected=None):
    seed = hashlib.sha256(b"private synthetic test sampling seed").hexdigest()
    selected = selected or select_cohorts(candidates(), seed)
    plan_id = "phase3i-plan-synthetic-v1"
    cases = []
    for cohort, rows in zip(("representative", "challenge"), selected):
        for row in rows:
            cases.append({
                "case_id": row["case_id"], "cohort": cohort, "service": SERVICE,
                "category": "restaurants", "location_id": "lahore_pk",
                "source_provider": "overture_places", "source_record_ref": row["source_record_ref"],
                "source_release": RELEASE, "applicable_licenses": ["CDLA-Permissive-2.0"],
                "attribution": "Synthetic test attribution.", "source_rights_confirmed": True,
                "rights_confirmation_ref": "synthetic-rights-ref", "study_authorized": True,
                "study_authorization_ref": "synthetic-study-ref", "suppression_clear": True,
                "suppression_clearance_ref": "synthetic-empty-ledger-ref",
                "selection_plan_id": plan_id,
                "selection_plan_created_at": "2026-12-21T08:00:00+00:00",
                "selected_at": "2026-12-21T09:00:00+00:00",
                "enrollment_frozen_at": "2026-12-21T09:30:00+00:00",
                "website_field_status": row["website_field_status"],
                "phone_available": row["phone_available"],
                "provider_confidence_band": row["provider_confidence_band"],
                "metrics_eligible": True,
            })
    return {
        "schema_version": 1, "manifest_id": "phase3i-enrollment-synthetic-v1",
        "selection_plan_id": plan_id,
        "selection_plan_created_at": "2026-12-21T08:00:00+00:00",
        "selected_at": "2026-12-21T09:00:00+00:00",
        "enrollment_frozen_at": "2026-12-21T09:30:00+00:00",
        "service": SERVICE, "category": "restaurants", "location_id": "lahore_pk",
        "source_provider": "overture_places", "source_release": RELEASE,
        "sampling_seed": seed,
        "sampling_seed_sha256": hashlib.sha256(bytes.fromhex(seed)).hexdigest(),
        "challenge_dimensions_in_scope": list(CHALLENGE_DIMENSIONS), "cases": cases,
    }


class Phase3IEnrollmentTests(unittest.TestCase):
    def test_sampling_is_seeded_stratified_and_disjoint(self):
        population = candidates()
        first = select_cohorts(population, "1" * 64)
        second = select_cohorts(population, "1" * 64)
        rep, challenge = first
        self.assertEqual([row["case_id"] for row in rep], [row["case_id"] for row in second[0]])
        self.assertEqual([row["case_id"] for row in challenge], [row["case_id"] for row in second[1]])
        self.assertEqual(len(rep), 30)
        self.assertEqual(len(challenge), CHALLENGE_SIZE)
        self.assertEqual(sum(row["website_field_status"] == "unknown" for row in rep), 21)
        self.assertEqual(sum(row["website_field_status"] == "present" for row in rep), 9)
        self.assertFalse({row["case_id"] for row in rep} & {row["case_id"] for row in challenge})
        self.assertGreater(len({(row["phone_available"], row["provider_confidence_band"]) for row in rep}), 1)

    def test_sampling_rejects_missing_quotas_duplicate_pseudonyms_or_unverified_rights(self):
        with self.assertRaisesRegex(ValueError, "quotas"):
            select_cohorts(candidates(30), "2" * 64)
        denied = candidates()
        denied[0]["source_rights_confirmed"] = False
        with self.assertRaisesRegex(ValueError, "only rights-authorized"):
            select_cohorts(denied, "3" * 64)
        duplicate = candidates()
        duplicate[1]["case_id"] = duplicate[0]["case_id"]
        with self.assertRaisesRegex(ValueError, "unique"):
            select_cohorts(duplicate, "4" * 64)
        with self.assertRaisesRegex(ValueError, "fixed at 20"):
            select_cohorts(candidates(), "5" * 64, challenge_size=19)

    def test_pre_score_enrollment_freezes_fixed_frame_and_rejects_inference_fields(self):
        document = enrollment_document()
        manifest = freeze_enrollment(document)
        self.assertEqual(manifest["case_count"], 50)
        self.assertEqual(manifest["enrollment_sha256"], hashlib.sha256(
            __import__("scripts.phase3i_enrollment", fromlist=["canonical_json"]).canonical_json(
                {key: value for key, value in manifest.items() if key != "enrollment_sha256"}
            )
        ).hexdigest())
        tampered = copy.deepcopy(document)
        tampered["cases"][0]["website_field_status"] = "absent"
        with self.assertRaisesRegex(ValueError, "must not be converted into absence"):
            freeze_enrollment(tampered)
        missing_challenge = copy.deepcopy(document)
        missing_challenge["cases"] = [case for case in missing_challenge["cases"] if case["cohort"] != "challenge"]
        with self.assertRaisesRegex(ValueError, "exactly 30 representative and 20 challenge"):
            freeze_enrollment(missing_challenge)

    def test_prediction_manifest_must_follow_and_match_the_frozen_enrollment(self):
        enrollment = freeze_enrollment(enrollment_document())
        predictions = []
        for row in enrollment["cases"]:
            digest = hashlib.sha256(row["case_id"].encode()).hexdigest()
            predictions.append({
                "case_id": row["case_id"], "cohort": row["cohort"], "service": row["service"],
                "source_provider": row["source_provider"], "source_record_ref": row["source_record_ref"],
                "source_release": row["source_release"], "applicable_licenses": row["applicable_licenses"],
                "attribution": row["attribution"], "source_rights_confirmed": True,
                "rights_confirmation_ref": row["rights_confirmation_ref"], "study_authorized": True,
                "study_authorization_ref": row["study_authorization_ref"], "suppression_clear": True,
                "selection_plan_id": row["selection_plan_id"],
                "selection_plan_created_at": row["selection_plan_created_at"],
                "selected_at": row["selected_at"], "enrollment_frozen_at": row["enrollment_frozen_at"],
                "prediction_frozen_at": "2026-12-21T10:00:00+00:00",
                "automated_classification": "research_needed", "model_version": "qualification-v2",
                "input_sha256": digest,
                "evidence_sha256": hashlib.sha256((digest + "evidence").encode()).hexdigest(),
            })
        manifest = freeze_manifest({
            "manifest_id": "phase3i-predictions-synthetic-v1",
            "manifest_frozen_at": "2026-12-21T10:15:00+00:00", "cases": predictions,
        })
        validate_predictions_against_enrollment(enrollment, manifest)
        changed = copy.deepcopy(manifest)
        changed["cases"][0]["source_record_ref"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "checksum"):
            validate_predictions_against_enrollment(enrollment, changed)
        short = freeze_manifest({
            "manifest_id": "phase3i-predictions-short-v1",
            "manifest_frozen_at": "2026-12-21T10:15:00+00:00", "cases": predictions[:-1],
        })
        with self.assertRaisesRegex(ValueError, "every frozen enrollment"):
            validate_predictions_against_enrollment(enrollment, short)
        with self.assertRaisesRegex(ValueError, "frozen in order"):
            freeze_manifest({
                "manifest_id": "phase3i-predictions-early-v1",
                "manifest_frozen_at": "2026-12-21T09:15:00+00:00",
                "cases": [dict(row, prediction_frozen_at="2026-12-21T09:00:00+00:00") for row in predictions],
            })

        review_rows = [{
            "manifest_id": manifest["manifest_id"], "manifest_sha256": manifest["manifest_sha256"],
            "case_id": row["case_id"], "cohort": row["cohort"], "service": row["service"],
            "metrics_eligible": "true", "automated_classification": row["automated_classification"],
            "prediction_frozen_at": row["prediction_frozen_at"], "prediction_digest": row["prediction_digest"],
            "independent_reviewer_classification": "", "reviewer_id": "", "review_timestamp": "",
            "reviewer_rationale": "", "reviewer_role": "", "judgment_source": "", "review_event_count": "0",
        } for row in manifest["cases"]]
        with self.assertRaisesRegex(ValueError, "pre-score enrollment"):
            evaluate_rows(review_rows, manifest)
        metrics = evaluate_rows(review_rows, manifest, enrollment=enrollment)
        for cohort in ("representative", "challenge"):
            result = metrics[cohort]
            self.assertIsNone(result["conditional_recall"])
            self.assertIsNone(result["end_to_end_qualification_recall"])
            self.assertIsNone(result["positive_reference_coverage"])
            self.assertEqual(result["coverage"], 0.0)
            self.assertEqual(result["automated_abstention_rate_on_enrolled"], 1.0)
            self.assertEqual(result["independent_determinate_labels"], 0)


    def test_private_enrollment_is_write_once_owner_only_and_read_back_checked(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "private_review" / "phase3i" / "enrollment.json"
            manifest = write_immutable_enrollment(enrollment_document(), destination)
            self.assertEqual(os.stat(destination).st_mode & 0o777, 0o400)
            self.assertEqual(os.stat(destination.parent).st_mode & 0o777, 0o700)
            self.assertEqual(load_immutable_enrollment(destination)["enrollment_sha256"],
                             manifest["enrollment_sha256"])
            with self.assertRaises(FileExistsError):
                write_immutable_enrollment(enrollment_document(), destination)
            with self.assertRaisesRegex(ValueError, "private_review"):
                write_immutable_enrollment(enrollment_document(), Path(temporary) / "public.json")

    def test_confidence_bands_are_fixed_and_missing_remains_missing(self):
        self.assertEqual([confidence_band(value) for value in (None, 0.5, 0.75, 0.9)],
                         ["missing", "low", "medium", "high"])


if __name__ == "__main__":
    unittest.main()
