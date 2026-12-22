"""Contract tests for user-entered prospect fields and manual pipeline rules."""
import unittest
from datetime import timezone
from uuid import uuid4

from pydantic import ValidationError

from app.api.v1.prospects import (
    NoteCreate, ProspectPatch, STAGE_LABELS, STAGE_TRANSITIONS, StageUpdate, _activity, _prospect_payload,
)
from app.models.all_models import Place, Prospect, ProspectActivity
from app.services.website_intelligence.recommendations import SERVICES


class ProspectContractTests(unittest.TestCase):
    def test_manual_stage_graph_requires_explicit_intermediate_actions(self):
        self.assertEqual(set(STAGE_LABELS), {
            "saved_for_research", "research_in_progress", "research_reviewed", "contact_planned",
            "contacted", "in_discussion", "proposal_prepared", "won", "lost", "archived",
        })
        self.assertNotIn("contacted", STAGE_TRANSITIONS["saved_for_research"])
        self.assertNotIn("won", STAGE_TRANSITIONS["contacted"])
        self.assertIn("contacted", STAGE_TRANSITIONS["contact_planned"])
        self.assertEqual(StageUpdate(stage="contacted", version=2).stage, "contacted")

    def test_priority_and_service_interest_are_user_validated_fields(self):
        patch = ProspectPatch(version=1, priority="high", service_interests=[SERVICES[0], SERVICES[1]])
        self.assertEqual(patch.priority, "high")
        self.assertEqual(len(patch.service_interests), 2)
        with self.assertRaises(ValidationError):
            ProspectPatch(version=1, priority="qualified")
        with self.assertRaises(ValidationError):
            ProspectPatch(version=1, service_interests=["unapproved_service"])
        with self.assertRaises(ValidationError):
            ProspectPatch(version=1, service_interests=[SERVICES[0], SERVICES[0]])

    def test_follow_up_requires_timezone_and_normalizes_to_utc(self):
        value = ProspectPatch(version=1, follow_up_at="2027-01-10T12:30:00+05:00")
        self.assertEqual(value.follow_up_at.tzinfo, timezone.utc)
        with self.assertRaises(ValidationError):
            ProspectPatch(version=1, follow_up_at="2027-01-10T12:30:00")

    def test_notes_are_trimmed_and_cannot_be_empty(self):
        self.assertEqual(NoteCreate(note="  Verify the public source date. ").note,
                         "Verify the public source date.")
        with self.assertRaises(ValidationError):
            NoteCreate(note="   ")

    def test_activity_is_append_only_user_entered_data(self):
        prospect = Prospect(
            id=uuid4(), user_id=uuid4(), place_id=uuid4(), regional_pilot_id=None,
            stage="research_in_progress", priority="high", service_interests=[SERVICES[0]], version=1,
        )
        entry = _activity(prospect, "note_added", {"note": "Synthetic note"})
        self.assertEqual(entry.actor_kind, "user")
        self.assertEqual(entry.payload["note"], "Synthetic note")
        self.assertEqual(entry.event_type, "note_added")
        self.assertIsNotNone(entry.created_at.tzinfo)
        payload = _prospect_payload(prospect, Place(name="Synthetic fixture", source_provider="fixture"))
        self.assertFalse(payload["user_entered_fields_are_independent_evidence"])

    def test_database_model_contains_tenant_unique_keys_and_retention_fields(self):
        prospect_constraints = {constraint.name for constraint in Prospect.__table__.constraints}
        activity_constraints = {constraint.name for constraint in ProspectActivity.__table__.constraints}
        self.assertIn("uq_prospects_tenant_place", prospect_constraints)
        self.assertIn("fk_prospects_tenant_place", prospect_constraints)
        self.assertIn("fk_prospect_activity_tenant_prospect", activity_constraints)
        self.assertIn("regional_pilot_id", Prospect.__table__.c)
        self.assertIn("regional_pilot_id", ProspectActivity.__table__.c)
        self.assertTrue(Prospect.__table__.c.follow_up_at.type.timezone)


if __name__ == "__main__":
    unittest.main()
