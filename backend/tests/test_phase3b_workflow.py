"""Deterministic validation for Phase 3B discovery and manual evidence inputs."""
import unittest

from pydantic import ValidationError

from app.api.v1.scans import OpportunityIntentRequest
from app.api.v1.website_research import WebsiteInvestigationInput
from app.services.overture_places import OverturePlacesProvider


class Phase3BInputTests(unittest.TestCase):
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

    def test_explicit_absence_requires_direct_business_confirmation(self):
        values = dict(status="absence_confirmed", search_scope="Direct call to business contact",
                      sources_checked=["direct_business_confirmation"], rationale="Business contact confirmed no website.",
                      remaining_uncertainty="Future plans are unknown.", verification_method="direct_business_confirmation")
        self.assertEqual(WebsiteInvestigationInput(**values).status, "absence_confirmed")
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "verification_method": "manual_web_search"})

    def test_website_corroboration_requires_sources_and_public_url(self):
        values = dict(status="independently_corroborated", candidate_website_url="HTTPS://Example.com/about",
                      search_scope="Official website linked from current local registry", sources_checked=["https://directory.example/entry"],
                      rationale="The business name and address match the official contact page.",
                      remaining_uncertainty="Owner identity was not directly confirmed.", verification_method="manual_web_search")
        self.assertEqual(WebsiteInvestigationInput(**values).candidate_website_url, "https://example.com/about")
        with self.assertRaises(ValidationError):
            WebsiteInvestigationInput(**{**values, "sources_checked": []})

    def test_single_category_provider_query_compatibility(self):
        self.assertEqual(OverturePlacesProvider._query.__annotations__["categories"], "list[str] | str")


if __name__ == "__main__":
    unittest.main()
