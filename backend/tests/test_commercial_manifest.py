import copy
import hashlib
import os
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from scripts.commercial_manifest import (
    freeze_manifest,
    load_immutable_manifest,
    validate_manifest,
    write_immutable_manifest,
)


def sample_document():
    digest = hashlib.sha256(b"synthetic test input").hexdigest()
    evidence = hashlib.sha256(b"synthetic test evidence").hexdigest()
    return {
        "manifest_id": "phase3f-fixture-v1",
        "manifest_frozen_at": "2026-12-17T10:30:00+00:00",
        "cases": [{
            "case_id": "synthetic-case-001", "cohort": "representative", "service": "plumbers",
            "source_provider": "overture_places", "source_record_ref": "synthetic-private-reference",
            "source_release": "2026-11-18.0", "applicable_licenses": ["CDLA-Permissive-2.0"],
            "attribution": "Synthetic fixture attribution.", "source_rights_confirmed": True,
            "rights_confirmation_ref": "synthetic-rights-approval", "study_authorized": True,
            "study_authorization_ref": "synthetic-study-approval", "suppression_clear": True,
            "selection_plan_id": "synthetic-plan-v1",
            "selection_plan_created_at": "2026-12-17T08:00:00+00:00",
            "selected_at": "2026-12-17T09:00:00+00:00",
            "enrollment_frozen_at": "2026-12-17T09:30:00+00:00",
            "prediction_frozen_at": "2026-12-17T10:00:00+00:00",
            "automated_classification": "research_needed", "model_version": "synthetic-model-v1",
            "input_sha256": digest, "evidence_sha256": evidence,
        }],
    }


class CommercialManifestTests(unittest.TestCase):
    def test_freeze_requires_rights_authorization_suppression_and_correct_order(self):
        for field, value in (("source_rights_confirmed", False), ("study_authorized", False),
                             ("suppression_clear", False)):
            document = sample_document()
            document["cases"][0][field] = value
            with self.subTest(field=field), self.assertRaises(ValueError):
                freeze_manifest(document)
        document = sample_document()
        document["cases"][0]["selected_at"] = "2026-12-17T10:00:00+00:00"
        with self.assertRaisesRegex(ValueError, "frozen in order"):
            freeze_manifest(document)

    def test_frozen_manifest_has_per_case_and_envelope_digests(self):
        manifest = freeze_manifest(sample_document())
        validated = validate_manifest(manifest)
        self.assertEqual(validated["case_count"], 1)
        self.assertTrue(validated["cases"][0]["metrics_eligible"])
        changed = copy.deepcopy(manifest)
        changed["cases"][0]["automated_classification"] = "qualified"
        with self.assertRaisesRegex(ValueError, "checksum"):
            validate_manifest(changed)

    def test_write_once_private_manifest_is_read_only_and_rejects_overwrite(self):
        with tempfile.TemporaryDirectory() as temporary:
            destination = Path(temporary) / "private_review" / "phase3f.json"
            manifest = write_immutable_manifest(sample_document(), destination)
            self.assertEqual(os.stat(destination).st_mode & 0o777, 0o400)
            self.assertEqual(os.stat(destination.parent).st_mode & 0o777, 0o700)
            self.assertEqual(load_immutable_manifest(destination)["manifest_sha256"], manifest["manifest_sha256"])
            os.chmod(destination, 0o444)
            with self.assertRaisesRegex(ValueError, "owner-readable only"):
                load_immutable_manifest(destination)
            os.chmod(destination, 0o400)
            with self.assertRaises(FileExistsError):
                write_immutable_manifest(sample_document(), destination)
            with self.assertRaisesRegex(ValueError, "private_review"):
                write_immutable_manifest(sample_document(), Path(temporary) / "public.json")


if __name__ == "__main__":
    unittest.main()
