from __future__ import annotations

import asyncio
import unittest
from datetime import datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4
from unittest.mock import patch

from app.services.opportunity_research import (
    SERVICE_RESEARCH_GUIDANCE,
    assess_research_candidate,
    prioritize_before_limit,
    research_sort_key,
)
from app.services.website_intelligence.recommendations import SERVICES
from app.models.all_models import RegionalIndexEntry
from app.services import regional_discovery
from app.services.discovery_locations import get_location
from app.services.regional_index_integrity import entry_sha256


class OpportunityResearchTests(unittest.TestCase):
    def test_every_existing_service_has_explicit_research_guidance(self):
        self.assertEqual(set(SERVICE_RESEARCH_GUIDANCE), set(SERVICES))
        for guidance in SERVICE_RESEARCH_GUIDANCE.values():
            for key in ("categories", "signals", "required_evidence", "missing_information",
                        "contradictions", "next_action", "qualification"):
                self.assertTrue(guidance[key], key)

    def test_category_specific_service_relevance_is_separate_from_need(self):
        booking = assess_research_candidate("booking_system_integration", categories=["dentist"])
        ordering = assess_research_candidate("online_ordering", categories=["restaurant"])
        irrelevant_booking = assess_research_candidate("booking_system_integration", categories=["plumber"])
        broad_redesign = assess_research_candidate("website_redesign", categories=["plumber"])
        self.assertEqual(booking["service_relevance"], "relevant")
        self.assertEqual(ordering["service_relevance"], "relevant")
        self.assertEqual(irrelevant_booking["label"], "Not relevant to selected service")
        self.assertEqual(broad_redesign["service_relevance"], "relevant")
        self.assertNotIn("need", booking["reason"].casefold())

    def test_missing_website_does_not_raise_new_website_priority_or_infer_absence(self):
        missing = {
            "external_provider_id": "fixture-b",
            "primary_category": "restaurant",
            "website": None,
            "operating_status": "open",
        }
        present = {
            "external_provider_id": "fixture-a",
            "primary_category": "restaurant",
            "website": "https://synthetic.example.test",
            "operating_status": "open",
        }
        ranked = prioritize_before_limit([missing, present], "new_website_development", 2)
        self.assertEqual([row["external_provider_id"] for row in ranked], ["fixture-a", "fixture-b"])
        missing_assessment = assess_research_candidate(
            "new_website_development", categories=["restaurant"], operating_status="open",
        )
        self.assertEqual(missing_assessment["label"], "Limited research information")
        self.assertIn("does not establish", " ".join(missing_assessment["missing_information"]))
        self.assertNotIn("website absence", " ".join(missing_assessment["available_evidence"]).casefold())

    def test_unverified_site_and_unknown_operation_need_more_evidence(self):
        result = assess_research_candidate(
            "website_redesign", categories=["restaurant"], website_url="https://synthetic.example.test",
            website_association_status="candidate_uncertain", operating_status="unknown",
        )
        self.assertEqual(result["label"], "Additional evidence needed")
        self.assertIn("official association", " ".join(result["missing_information"]))
        self.assertIn("operating status", " ".join(result["missing_information"]))
        self.assertNotEqual(result["evidence_quality"], "verified current")

    def test_conflicting_stale_and_failed_audit_evidence_are_explicit_and_conservative(self):
        conflict = assess_research_candidate(
            "technical_seo", categories=["restaurant"], website_url="https://synthetic.example.test",
            website_association_status="verified_official", operating_status="open",
            investigation_status="contradicted",
        )
        stale = assess_research_candidate(
            "technical_seo", categories=["restaurant"], website_url="https://synthetic.example.test",
            website_association_status="verified_official", operating_status="open",
            audit_status="completed", audit_freshness="stale",
        )
        failed = assess_research_candidate(
            "website_maintenance", categories=["restaurant"], website_url="https://synthetic.example.test",
            website_association_status="candidate_uncertain", operating_status="open",
            audit_status="failed", audit_error_code="dns_failure",
        )
        self.assertEqual(conflict["label"], "Additional evidence needed")
        self.assertTrue(conflict["contradictions"])
        self.assertEqual(stale["evidence_freshness"], "stale")
        self.assertEqual(stale["label"], "Additional evidence needed")
        self.assertIn("does not establish", failed["audit_failure_explanation"])
        self.assertEqual(failed["label"], "Additional evidence needed")

    def test_ready_research_is_not_a_qualification_or_probability(self):
        result = assess_research_candidate(
            "technical_seo", categories=["restaurant"], website_url="https://synthetic.example.test",
            website_association_status="verified_official", operating_status="open",
        )
        self.assertEqual(result["label"], "Ready for further research")
        self.assertIn("not qualification", result["reason"].casefold())
        self.assertTrue(result["qualification_note"])
        self.assertFalse(any(key in result for key in ("score", "probability", "qualified")))

    def test_ranking_runs_before_result_limit_and_equal_priority_ties_are_stable(self):
        candidates = [
            {"external_provider_id": "fixture-c", "primary_category": "restaurant", "website": None,
             "operating_status": "open"},
            {"external_provider_id": "fixture-b", "primary_category": "restaurant",
             "website": "https://synthetic-b.example.test", "operating_status": "open"},
            {"external_provider_id": "fixture-a", "primary_category": "restaurant",
             "website": "https://synthetic-a.example.test", "operating_status": "open"},
        ]
        first = prioritize_before_limit(candidates, "website_redesign", 2)
        second = prioritize_before_limit(list(reversed(candidates)), "website_redesign", 2)
        self.assertEqual([row["external_provider_id"] for row in first], ["fixture-a", "fixture-b"])
        self.assertEqual([row["external_provider_id"] for row in first], [row["external_provider_id"] for row in second])
        equal = [
            {"external_provider_id": "fixture-z", "primary_category": "restaurant", "website": None,
             "operating_status": "unknown"},
            {"external_provider_id": "fixture-a", "primary_category": "restaurant", "website": None,
             "operating_status": "unknown"},
        ]
        self.assertLess(research_sort_key(equal[1], "new_website_development"),
                        research_sort_key(equal[0], "new_website_development"))

    def test_unknown_service_fails_closed(self):
        with self.assertRaises(ValueError):
            assess_research_candidate("unapproved_service", categories=["restaurant"])
        with self.assertRaises(ValueError):
            prioritize_before_limit([], "unapproved_service", 20)

    def test_regional_search_ranks_the_full_bounded_candidate_page_before_result_cap(self):
        location = get_location("lahore_pk")
        revision_id = uuid4()
        control = SimpleNamespace(
            current_revision_id=revision_id, status="active",
            pilot_expires_at=datetime.utcnow() + timedelta(days=7),
        )
        revision = SimpleNamespace(
            id=revision_id, status="active", source_data_version="2026-11-18.0",
            source_schema_version="v2.0.0",
        )
        entry_columns = [column.name for column in RegionalIndexEntry.__table__.columns]

        def entry(provider_id, website):
            row = SimpleNamespace(
                revision_id=revision_id, external_provider_id=provider_id,
                name=f"Synthetic fixture {provider_id}", formatted_address=None,
                city="Lahore", country="Pakistan", phone=None, phone_candidates=[],
                phone_source_provenance=[], website=website, website_candidates=[website] if website else [],
                website_source_provenance=[], website_status="present" if website else "unknown",
                primary_category="restaurant", secondary_categories=[], category_terms=["restaurant"],
                latitude=31.5, longitude=74.2, provider_confidence=None, operating_status="open",
                source_provenance={"sources": [{"dataset": "meta", "license": "CDLA-Permissive-2.0"}]},
                applicable_licenses=["CDLA-Permissive-2.0"], license_id="CDLA-Permissive-2.0",
                attribution="Synthetic fixture attribution", field_states={},
                collected_at=datetime.utcnow(), record_sha256="",
            )
            row.record_sha256 = entry_sha256(row, entry_columns)
            return row

        rows = [entry("fixture-a", None), entry("fixture-b", "https://synthetic.example.test")]

        class Result:
            def __init__(self, *, revision_result=False, rows_result=None):
                self.revision_result = revision_result
                self.rows_result = rows_result or []

            def scalar_one_or_none(self):
                return revision if self.revision_result else None

            def all(self):
                return self.rows_result

            def scalars(self):
                return self

        class FakeSession:
            def __init__(self):
                self.execute_count = 0

            async def get(self, model, _key):
                return control

            async def scalar(self, _query):
                return control

            async def execute(self, _query):
                self.execute_count += 1
                if self.execute_count == 1:
                    return Result(revision_result=True)
                if self.execute_count == 2:
                    return Result()  # Tenant suppression query.
                return Result(rows_result=rows)

        async def ready_status(*_args, **_kwargs):
            return {"enabled": True, "status": "ready", "release": "2026-11-18.0"}

        async def run():
            with patch.object(regional_discovery, "regional_index_status", side_effect=ready_status):
                return await regional_discovery.search_many(
                    FakeSession(), uuid4(), ["restaurants"], "lahore_pk", 1,
                    research_service="new_website_development",
                    authorization_checker=lambda: (True, "authorized"),
                    storage_checker=lambda: (True, "verified"),
                )

        result, metadata = asyncio.run(run())
        self.assertEqual(len(result), 1, metadata)
        self.assertEqual(result[0]["external_provider_id"], "fixture-b")
        self.assertEqual(metadata["eligible_candidates_ranked"], 2)
        self.assertTrue(metadata["ranking_before_result_limit"])
        self.assertTrue(metadata["query_completed"])


if __name__ == "__main__":
    unittest.main()
