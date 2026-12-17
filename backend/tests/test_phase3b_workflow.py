"""Deterministic validation for Phase 3C research integrity inputs."""
import unittest
from datetime import datetime, timedelta, timezone

from pydantic import ValidationError

from app.api.v1.scans import OpportunityIntentRequest
from app.api.v1.website_research import WebsiteInvestigationInput
from app.services.overture_places import OverturePlacesProvider


class Phase3CInputTests(unittest.TestCase):
    def test_service_specific_intent_validates_and_deduplicates_categories(self):
        request = OpportunityIntentRequest(
            service="technical_seo", categories=["dentists", "dentists", "restaurants"],
            indicators=["technical_metadata_review"], preferred_channels=["business_phone"],
        )
        self.assertEqual(request.categories, ["dentists", "restaurants"])
        with self.assertRaises(ValidationError):
            OpportunityIntentRequest(service="made_up", categories=["dentists"])
        with self.assertRaises(ValidationError):
            OpportunityIntentRequest(service="technical_seo", categories=["unknown"])

    def test_business_absence_is_only_a_user_attestation(self):
        values = dict(status="user_attested_absence", search_scope="Direct call to business contact",
                      sources_checked=[], rationale="Business contact reported that no website is currently used.",
                      remaining_uncertainty="Future plans are unknown.", verification_method="direct_business_confirmation")
        self.assertEqual(WebsiteInvestigationInput(**values).status, "user_attested_absence")
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "verification_method": "manual_web_search"})

    def test_user_attestation_cannot_claim_independent_verification(self):
        values = dict(status="user_attested_corroboration", candidate_website_url="HTTPS://Example.com/about",
                      search_scope="Two public directories and one business page checked", sources_checked=["https://directory.example/entry"],
                      rationale="The user reports that the business name and location matched.",
                      remaining_uncertainty="No independent reviewer or owner confirmation is recorded.", verification_method="manual_web_search")
        self.assertEqual(WebsiteInvestigationInput(**values).candidate_website_url, "https://example.com/about")
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "sources_checked": []})
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "status": "independently_corroborated"})
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "status": "verified_official"})

    def test_future_and_timezone_free_observation_times_are_rejected(self):
        values = dict(status="unknown", search_scope="Two directories checked for this business",
                      sources_checked=[], rationale="The provider has not given a website URL.",
                      remaining_uncertainty="No exhaustive search was performed.", verification_method="manual_web_search")
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "checked_at": "2027-01-01T12:00:00Z"})
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "checked_at": "2026-12-17T12:00:00"})

    def test_unsupported_or_misleading_indicators_are_rejected(self):
        with self.assertRaises(ValidationError):
            OpportunityIntentRequest(service="technical_seo", categories=["dentists"], indicators=["confirmed_seo_need"])

    def test_single_category_provider_query_compatibility(self):
        self.assertEqual(OverturePlacesProvider._query.__annotations__["categories"], "list[str] | str")


if __name__ == "__main__":
    unittest.main()
