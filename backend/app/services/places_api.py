"""Google Places Text Search (New) client with an explicit fixture mode."""

from __future__ import annotations

import asyncio
from typing import Any, Protocol

import httpx

from app.core.config import settings

PLACES_URL = "https://places.googleapis.com/v1/places:searchText"
FIELD_MASK = ",".join([
    "places.id", "places.displayName", "places.formattedAddress", "places.addressComponents",
    "places.nationalPhoneNumber", "places.websiteUri", "places.rating", "places.userRatingCount",
    "places.types", "places.location", "places.businessStatus", "nextPageToken",
])


class PlacesProviderError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


FIXTURE_PLACES = [
    {
        "source_provider": "fixture",
        "google_place_id": "fixture:leadmap-dental-001",
        "name": "Fixture Dental Office",
        "formatted_address": "100 Example Street, Austin, TX",
        "city": "Austin",
        "phone": None,
        "website": None,
        "website_status": "absent",
        "rating": 4.6,
        "user_ratings_total": 38,
        "place_types": ["dentist"],
        "latitude": 30.2672,
        "longitude": -97.7431,
    },
    {
        "source_provider": "fixture",
        "google_place_id": "fixture:leadmap-cafe-002",
        "name": "Fixture Corner Cafe",
        "formatted_address": "200 Sample Avenue, Austin, TX",
        "city": "Austin",
        "phone": None,
        "website": None,
        "website_status": "unknown",
        "rating": None,
        "user_ratings_total": None,
        "place_types": ["cafe", "restaurant"],
        "latitude": 30.2680,
        "longitude": -97.7440,
    },
    {
        "source_provider": "fixture",
        "google_place_id": "fixture:leadmap-dental-003",
        "name": "Fixture Neighborhood Dental",
        "formatted_address": "300 Sample Road, Austin, TX",
        "city": "Austin",
        "phone": None,
        "website": "https://fixture-signal.invalid",
        "website_status": "present",
        "rating": 2.9,
        "user_ratings_total": 5,
        "place_types": ["dentist"],
        "latitude": 30.2690,
        "longitude": -97.7450,
    },
]


class BusinessDiscoveryProvider(Protocol):
    async def text_search(self, query: str, city: str, max_results: int = 20) -> list[dict[str, Any]]: ...


class FixtureBusinessProvider:
    """Deterministic provider for local integration tests; never calls Google."""

    async def text_search(self, query: str, city: str, max_results: int = 20) -> list[dict[str, Any]]:
        normalized = " ".join(query.casefold().split())
        controls = {
            "fixture timeout": "provider_timeout",
            "fixture rate limit": "provider_rate_limited",
            "fixture invalid credentials": "provider_credentials_invalid",
            "fixture malformed response": "provider_invalid_response",
        }
        for marker, code in controls.items():
            if marker in normalized:
                raise PlacesProviderError(code)
        if "fixture empty" in normalized:
            return []
        if "fixture slow" in normalized:
            await asyncio.sleep(4)
        cap = max(1, min(int(max_results), settings.MAX_SCAN_RESULTS))
        rows = [dict(row, city=city or row.get("city")) for row in FIXTURE_PLACES[:cap]]
        if "fixture enrichment failure" in normalized and rows:
            rows[-1]["website"] = "https://fixture-enrichment-failure.invalid"
        return rows


def build_business_provider(
    api_key: str | None = None,
    fixture_mode: bool = False,
    provider: str = "google_places",
) -> BusinessDiscoveryProvider:
    if fixture_mode:
        return FixtureBusinessProvider()
    if provider == "overture_places":
        from app.services.overture_places import OverturePlacesProvider
        return OverturePlacesProvider()
    return GooglePlacesClient(api_key=api_key)


def _city_from_components(components: list[dict[str, Any]]) -> str | None:
    preferred = ("locality", "postal_town", "administrative_area_level_2")
    for kind in preferred:
        for component in components:
            if kind in component.get("types", []):
                return component.get("longText") or component.get("shortText")
    return None


class GooglePlacesClient:
    def __init__(self, api_key: str | None = None, fixture_mode: bool = False):
        self.api_key = api_key or settings.GOOGLE_PLACES_API_KEY
        self.fixture_mode = fixture_mode

    async def text_search(self, query: str, city: str, max_results: int = 20) -> list[dict[str, Any]]:
        cap = max(1, min(int(max_results), settings.MAX_SCAN_RESULTS))
        if self.fixture_mode:
            return await FixtureBusinessProvider().text_search(query, city, cap)
        if not settings.GOOGLE_PLACES_STORAGE_APPROVED:
            raise PlacesProviderError("provider_storage_not_approved")
        if not self.api_key:
            raise PlacesProviderError("provider_not_configured")

        results: list[dict[str, Any]] = []
        seen_ids: set[str] = set()
        page_token = None
        async with httpx.AsyncClient(timeout=httpx.Timeout(12.0), trust_env=False) as client:
            while len(results) < cap:
                page_size = min(20, cap - len(results))
                body: dict[str, Any] = {
                    "textQuery": f"{query} in {city}",
                    "pageSize": page_size,
                }
                if page_token:
                    body["pageToken"] = page_token
                payload = await self._request_page(client, body)
                for item in payload.get("places", []):
                    if item.get("businessStatus") == "CLOSED_PERMANENTLY":
                        continue
                    normalized = self._normalize(item)
                    provider_id = normalized.get("google_place_id")
                    if not provider_id or provider_id in seen_ids:
                        continue
                    seen_ids.add(provider_id)
                    results.append(normalized)
                    if len(results) >= cap:
                        break
                page_token = payload.get("nextPageToken")
                if not page_token:
                    break
                # The next-page token can take a short time to become active.
                await asyncio.sleep(1)
        return results[:cap]

    async def _request_page(self, client: httpx.AsyncClient, body: dict[str, Any]) -> dict[str, Any]:
        last_code = "provider_unavailable"
        for attempt in range(3):
            try:
                response = await client.post(
                    PLACES_URL,
                    json=body,
                    headers={
                        "X-Goog-Api-Key": self.api_key,
                        "X-Goog-FieldMask": FIELD_MASK,
                        "Content-Type": "application/json",
                    },
                )
            except httpx.TimeoutException:
                last_code = "provider_timeout"
            except httpx.RequestError:
                last_code = "provider_network_error"
            else:
                if response.status_code in {429, 500, 502, 503, 504}:
                    if response.status_code == 429:
                        # Google advises surfacing RESOURCE_EXHAUSTED rather than
                        # retrying search requests and consuming more quota.
                        raise PlacesProviderError("provider_rate_limited")
                    last_code = "provider_unavailable"
                elif response.status_code == 401:
                    raise PlacesProviderError("provider_credentials_invalid")
                elif response.status_code == 403:
                    raise PlacesProviderError("provider_access_denied")
                elif response.status_code == 400:
                    raise PlacesProviderError("provider_request_rejected")
                elif response.status_code != 200:
                    raise PlacesProviderError("provider_request_failed")
                else:
                    try:
                        data = response.json()
                    except ValueError as exc:
                        raise PlacesProviderError("provider_invalid_response") from exc
                    if not isinstance(data, dict) or not isinstance(data.get("places", []), list):
                        raise PlacesProviderError("provider_invalid_response")
                    if any(not isinstance(item, dict) for item in data.get("places", [])):
                        raise PlacesProviderError("provider_invalid_response")
                    return data
            if attempt < 2:
                await asyncio.sleep(0.4 * (2 ** attempt))
        raise PlacesProviderError(last_code)

    @staticmethod
    def _normalize(item: dict[str, Any]) -> dict[str, Any]:
        display_name = item.get("displayName") or {}
        location = item.get("location") or {}
        components = item.get("addressComponents") or []
        if not isinstance(display_name, dict) or not isinstance(location, dict) or not isinstance(components, list):
            raise PlacesProviderError("provider_invalid_response")
        return {
            "source_provider": "google_places",
            "google_place_id": item.get("id"),
            "name": display_name.get("text"),
            "formatted_address": item.get("formattedAddress"),
            "city": _city_from_components(components),
            "phone": item.get("nationalPhoneNumber"),
            "website": item.get("websiteUri"),
            "website_status": "present" if item.get("websiteUri") else "unknown",
            "rating": item.get("rating"),
            "user_ratings_total": item.get("userRatingCount"),
            "place_types": item.get("types"),
            "latitude": location.get("latitude"),
            "longitude": location.get("longitude"),
        }
