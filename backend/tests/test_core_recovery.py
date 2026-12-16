"""Unit-level recovery checks that do not need PostgreSQL, Redis, or live APIs."""

import json
import time
import unittest
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch
from uuid import UUID

import httpx
import jwt
from fastapi.testclient import TestClient
from cryptography.hazmat.primitives.asymmetric import rsa

from app.core.auth import verify_supabase_token
from app.core.config import Settings, settings
from app.main import app
from app.models.all_models import LeadScore
from app.services.places_api import GooglePlacesClient, PlacesProviderError
from app.services.scoring import score_place
from app.services.data_policy import DataPolicyError, can_analyze, can_export, can_retain, evaluate_overture_sources, evaluate_user_import
from app.services.discovery_locations import get_location
from app.services.overture_places import CATEGORY_MAP, OvertureProviderError, normalize_feature


class TokenValidationTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original_url = settings.SUPABASE_URL
        self.original_secret = settings.SUPABASE_JWT_SECRET
        settings.SUPABASE_URL = "https://leadmap-test.supabase.co"
        settings.SUPABASE_JWT_SECRET = "unit-test-only-signing-secret-with-safe-length"
        self.user_id = UUID("b4d67f48-ffb9-4a45-9ca0-980bd7bc99cb")

    def tearDown(self):
        settings.SUPABASE_URL = self.original_url
        settings.SUPABASE_JWT_SECRET = self.original_secret

    def token(self, **overrides):
        claims = {
            "sub": str(self.user_id),
            "iss": f"{settings.SUPABASE_URL}/auth/v1",
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int(time.time()) + 300,
        }
        claims.update(overrides)
        return jwt.encode(claims, settings.SUPABASE_JWT_SECRET, algorithm="HS256")

    async def test_valid_token_returns_verified_subject(self):
        self.assertEqual(await verify_supabase_token(self.token()), self.user_id)

    async def test_rejects_invalid_claims_and_signature(self):
        cases = [
            self.token(aud="anon"),
            self.token(iss="https://wrong.example/auth/v1"),
            self.token(exp=int(time.time()) - 60),
            self.token(role="service_role"),
            self.token(sub="not-a-uuid"),
            jwt.encode(
                {
                    "sub": str(self.user_id),
                    "iss": f"{settings.SUPABASE_URL}/auth/v1",
                    "aud": "authenticated",
                    "role": "authenticated",
                    "exp": int(time.time()) + 300,
                },
                "incorrect-test-secret-with-safe-length",
                algorithm="HS256",
            ),
        ]
        for token in cases:
            with self.subTest(token=token[:12]):
                with self.assertRaises(jwt.InvalidTokenError):
                    await verify_supabase_token(token)


    async def test_valid_asymmetric_token_uses_published_jwks(self):
        private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        jwk = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(private_key.public_key()))
        jwk.update({"kid": "unit-kid", "alg": "RS256", "use": "sig"})
        claims = {
            "sub": str(self.user_id),
            "iss": f"{settings.SUPABASE_URL}/auth/v1",
            "aud": "authenticated",
            "role": "authenticated",
            "exp": int(time.time()) + 300,
        }
        token = jwt.encode(claims, private_key, algorithm="RS256", headers={"kid": "unit-kid"})
        with patch("app.core.auth._get_jwks", new=AsyncMock(return_value={"unit-kid": jwk})):
            self.assertEqual(await verify_supabase_token(token), self.user_id)


class ConfigurationTests(unittest.TestCase):
    def test_http_auth_url_is_limited_to_loopback_integration(self):
        base = {"DATABASE_URL": "postgresql://localhost/db"}
        local = Settings.model_validate({**base, "ENVIRONMENT": "integration", "SUPABASE_URL": "http://127.0.0.1:4176"})
        self.assertEqual(local.SUPABASE_URL, "http://127.0.0.1:4176")
        for environment, url in (
            ("production", "http://127.0.0.1:4176"),
            ("integration", "http://auth.example.test"),
        ):
            with self.subTest(environment=environment, url=url):
                with self.assertRaises(ValueError):
                    Settings.model_validate({**base, "ENVIRONMENT": environment, "SUPABASE_URL": url})

class MiddlewareTests(unittest.TestCase):
    def test_health_is_public_and_application_routes_require_auth(self):
        with TestClient(app) as client:
            self.assertEqual(client.get("/health").status_code, 200)
            self.assertEqual(client.get("/v1/scans").status_code, 401)
            self.assertEqual(client.get("/api/leads").status_code, 401)


class ScoringTests(unittest.IsolatedAsyncioTestCase):
    async def test_disabled_rules_and_unknown_values_do_not_score(self):
        class FakeDb:
            def __init__(self):
                self.added = []

            async def scalar(self, _query):
                return None

            def add(self, item):
                self.added.append(item)

        db = FakeDb()
        place = SimpleNamespace(
            id=UUID("2f7609c3-1c45-4aae-b7c8-8679ce25b996"),
            rating=None,
            user_ratings_total=None,
            website=None,
            website_status="absent",
            phone=None,
            city="Sampletown",
            name="Fixture Business",
            place_types=[],
        )
        rule_set = SimpleNamespace(
            id=UUID("6a0f83f0-bdc5-4ae9-a8ad-6f2159244401"),
            rules=[
                SimpleNamespace(id="r1", name="No website", field="website", operator="is_null", value=None, weight=10, is_enabled=True),
                SimpleNamespace(id="r2", name="Low rating", field="rating", operator="less_than", value="4", weight=50, is_enabled=True),
                SimpleNamespace(id="r3", name="Disabled bonus", field="phone", operator="is_null", value=None, weight=40, is_enabled=False),
            ],
        )

        score = await score_place(db, place, rule_set)

        self.assertEqual(score.raw_score, 10)
        self.assertEqual(score.max_possible, 60)
        self.assertEqual(score.normalized_score, 17)
        self.assertEqual([item["name"] for item in score.fired_rules], ["No website"])
        self.assertIsInstance(db.added[0], LeadScore)

    async def test_website_absence_is_distinct_from_unknown_and_present(self):
        from app.services.scoring import _matches

        rule = SimpleNamespace(field="website", operator="is_null", value=None, is_enabled=True)
        absent = SimpleNamespace(website=None, website_status="absent")
        unknown = SimpleNamespace(website=None, website_status="unknown")
        present = SimpleNamespace(website="https://fixture.invalid", website_status="present")

        self.assertEqual(_matches(rule, absent, None)[0], True)
        self.assertEqual(_matches(rule, unknown, None)[0], False)
        self.assertEqual(_matches(rule, present, None)[0], False)

    async def test_unknown_enrichment_and_missing_metrics_do_not_fire_rules(self):
        from app.services.scoring import _matches

        place = SimpleNamespace(
            website="https://fixture.invalid", website_status="present",
            rating=None, user_ratings_total=None,
        )
        rules = [
            SimpleNamespace(field="rating", operator="less_than", value="3.5", is_enabled=True),
            SimpleNamespace(field="user_ratings_total", operator="less_than", value="10", is_enabled=True),
            SimpleNamespace(field="has_contact_form", operator="is_null", value=None, is_enabled=True),
        ]
        failed_enrichment = SimpleNamespace(success=False, has_contact_form=None)

        self.assertFalse(_matches(rules[0], place, failed_enrichment)[0])
        self.assertFalse(_matches(rules[1], place, failed_enrichment)[0])
        self.assertFalse(_matches(rules[2], place, failed_enrichment)[0])

        successful_enrichment = SimpleNamespace(success=True, has_contact_form=True)
        self.assertFalse(_matches(rules[2], place, successful_enrichment)[0])


class ProviderPolicyTests(unittest.TestCase):
    def test_initial_niche_catalog_maps_to_release_taxonomy_values(self):
        self.assertEqual(len(CATEGORY_MAP), 10)
        self.assertIn("plumbing", CATEGORY_MAP["plumbers"])
        self.assertIn("roofing", CATEGORY_MAP["roofers"])

    def test_overture_policy_requires_known_sources_and_preserves_license(self):
        sources = [{"dataset": "Meta"}, {"dataset": "Overture"}]
        policy = evaluate_overture_sources(sources)
        self.assertTrue(policy["retention_allowed"] and policy["analysis_allowed"] and policy["export_allowed"])
        self.assertEqual(policy["license_id"], "CDLA-Permissive-2.0")
        self.assertIn("Overture Maps Foundation", policy["attribution"])
        record_provenance = {"provider": "overture_places", "sources": sources}
        self.assertTrue(can_retain("overture_places", policy["license_id"], record_provenance))
        self.assertTrue(can_analyze("overture_places", policy["license_id"], record_provenance))
        self.assertTrue(can_export("overture_places", policy["license_id"], record_provenance))
        self.assertFalse(can_export("overture_places", "Apache-2.0", record_provenance))
        with self.assertRaises(DataPolicyError):
            evaluate_overture_sources([{"dataset": "Meta", "license": "Apache-2.0"}])
        with self.assertRaises(DataPolicyError):
            evaluate_overture_sources([{"dataset": "UnreviewedSource"}])
        with self.assertRaises(DataPolicyError):
            evaluate_overture_sources([{"dataset": "Foursquare"}])

    def test_google_never_becomes_persistable_when_legacy_flag_is_true(self):
        original = settings.GOOGLE_PLACES_STORAGE_APPROVED
        settings.GOOGLE_PLACES_STORAGE_APPROVED = True
        try:
            self.assertFalse(can_retain("google_places", "unknown", {"provider": "google_places"}))
            self.assertFalse(can_analyze("google_places", "unknown", {"provider": "google_places"}))
            self.assertFalse(can_export("google_places", "unknown", {"provider": "google_places"}))
        finally:
            settings.GOOGLE_PLACES_STORAGE_APPROVED = original

    def test_user_import_requires_permission_and_rejects_restricted_origins(self):
        with self.assertRaises(DataPolicyError):
            evaluate_user_import("user supplied", False)
        for source in ("Google Maps export", "Yelp places file", "HERE maps listing"):
            with self.subTest(source=source), self.assertRaises(DataPolicyError):
                evaluate_user_import(source, True)
        self.assertTrue(evaluate_user_import("business-owned directory", True)["export_allowed"])

    def test_v2_overture_normalization_preserves_hierarchy_and_unknown_metrics(self):
        item = normalize_feature({
            "id": "overture-123", "name": "Sample Dental Clinic", "sources": [{"dataset": "Meta"}, {"dataset": "Overture"}],
            "primary_category": "general_dentistry",
            "categories": {"alternates": ["cosmetic_dentistry"], "hierarchy": ["health_care", "dental_clinic", "general_dentistry"]},
            "websites": [], "phones": [], "socials": [],
            "address": {"freeform": "1 Main Street", "locality": "Manchester", "country": "United Kingdom"},
            "latitude": 53.48, "longitude": -2.24, "confidence": 0.92, "operating_status": None,
        }, "2026-11-18.0")
        self.assertEqual(item["source_provider"], "overture_places")
        self.assertEqual(item["external_provider_id"], "overture-123")
        self.assertEqual(item["secondary_categories"], ["cosmetic_dentistry", "health_care", "dental_clinic"])
        self.assertEqual(item["rating"], None)
        self.assertEqual(item["field_states"]["rating"], "unknown")
        self.assertEqual(item["field_states"]["website"], "unknown")
        self.assertEqual(item["operating_status"], "unknown")
        self.assertEqual(item["source_data_version"], "2026-11-18.0")

    def test_closed_overture_business_is_not_normalized(self):
        with self.assertRaises(OvertureProviderError) as raised:
            normalize_feature({
                "id": "closed", "name": "Closed Dentist", "sources": [{"dataset": "Meta"}, {"dataset": "Overture"}],
                "primary_category": "dental_clinic", "categories": {}, "operating_status": "permanently_closed",
            }, "2026-11-18.0")
        self.assertEqual(raised.exception.code, "provider_record_closed")

    def test_location_catalog_is_bounded_and_unambiguous(self):
        self.assertEqual(get_location("manchester_gb").country_code, "GB")
        with self.assertRaises(ValueError):
            get_location("manchester")


class PlacesClientTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.original_approval = settings.GOOGLE_PLACES_STORAGE_APPROVED
        settings.GOOGLE_PLACES_STORAGE_APPROVED = True

    def tearDown(self):
        settings.GOOGLE_PLACES_STORAGE_APPROVED = self.original_approval

    async def test_429_is_surfaced_without_retry(self):
        calls = []
        transport = httpx.MockTransport(lambda request: (calls.append(request) or httpx.Response(429, json={"error": "limited"})))
        real_client = httpx.AsyncClient
        factory = lambda **kwargs: real_client(transport=transport, **kwargs)
        with patch("httpx.AsyncClient", side_effect=factory), patch("app.services.places_api.asyncio.sleep", new=AsyncMock()):
            client = GooglePlacesClient(api_key="unit-test-key")
            with self.assertRaises(PlacesProviderError) as raised:
                await client.text_search("dentists", "Sampletown", 10)

        self.assertEqual(raised.exception.code, "provider_rate_limited")
        self.assertEqual(len(calls), 1)

    async def test_invalid_provider_credentials_are_not_retried(self):
        calls = []
        transport = httpx.MockTransport(lambda request: (calls.append(request) or httpx.Response(401, json={"error": "denied"})))
        real_client = httpx.AsyncClient
        factory = lambda **kwargs: real_client(transport=transport, **kwargs)
        with patch("httpx.AsyncClient", side_effect=factory):
            with self.assertRaises(PlacesProviderError) as raised:
                await GooglePlacesClient(api_key="unit-test-key").text_search("dentists", "Sampletown", 10)
        self.assertEqual(raised.exception.code, "provider_credentials_invalid")
        self.assertEqual(len(calls), 1)

    async def test_network_failures_use_a_bounded_retry_count(self):
        calls = []

        def fail(request):
            calls.append(request)
            raise httpx.ConnectError("offline", request=request)

        real_client = httpx.AsyncClient
        factory = lambda **kwargs: real_client(transport=httpx.MockTransport(fail), **kwargs)
        with patch("httpx.AsyncClient", side_effect=factory), patch("app.services.places_api.asyncio.sleep", new=AsyncMock()):
            with self.assertRaises(PlacesProviderError) as raised:
                await GooglePlacesClient(api_key="unit-test-key").text_search("dentists", "Sampletown", 10)
        self.assertEqual(raised.exception.code, "provider_network_error")
        self.assertEqual(len(calls), 3)

    async def test_paginates_up_to_requested_cap(self):
        page = 0

        def respond(_request):
            nonlocal page
            page += 1
            if page == 1:
                return httpx.Response(200, json={
                    "places": [{"id": "place-1", "displayName": {"text": "One"}}],
                    "nextPageToken": "next-page",
                })
            return httpx.Response(200, json={
                "places": [{"id": "place-2", "displayName": {"text": "Two"}}],
            })

        transport = httpx.MockTransport(respond)
        real_client = httpx.AsyncClient
        factory = lambda **kwargs: real_client(transport=transport, **kwargs)
        with patch("httpx.AsyncClient", side_effect=factory), patch("app.services.places_api.asyncio.sleep", new=AsyncMock()):
            results = await GooglePlacesClient(api_key="unit-test-key").text_search("dentists", "Sampletown", 2)

        self.assertEqual([item["google_place_id"] for item in results], ["place-1", "place-2"])
        self.assertEqual(page, 2)

    async def test_empty_provider_response_is_a_valid_empty_result(self):
        transport = httpx.MockTransport(lambda _request: httpx.Response(200, json={"places": []}))
        real_client = httpx.AsyncClient
        factory = lambda **kwargs: real_client(transport=transport, **kwargs)
        with patch("httpx.AsyncClient", side_effect=factory):
            results = await GooglePlacesClient(api_key="unit-test-key").text_search("dentists", "Sampletown", 10)
        self.assertEqual(results, [])


if __name__ == "__main__":
    unittest.main()
