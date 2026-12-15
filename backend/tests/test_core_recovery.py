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
