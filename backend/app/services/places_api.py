import json
from typing import List, Dict
import httpx
import redis.asyncio as redis
from tenacity import retry, wait_exponential, stop_after_attempt, retry_if_exception_type
from app.core.config import settings

class QuotaExceededError(Exception):
    pass

MOCK_PLACES = [
    # 5 with no website
    {
        "google_place_id": "mock_no_web_1",
        "name": "Joe's Local Diner",
        "formatted_address": "100 Main St, Austin, TX 78701",
        "city": "Austin",
        "phone": "+1-512-555-0100",
        "website": None,
        "rating": 4.5,
        "user_ratings_total": 120,
        "place_types": ["restaurant", "food"],
        "latitude": 30.2672,
        "longitude": -97.7431,
    },
    {
        "google_place_id": "mock_no_web_2",
        "name": "Austin Plumbing Pros",
        "formatted_address": "102 Main St, Austin, TX 78701",
        "city": "Austin",
        "phone": "+1-512-555-0101",
        "website": None,
        "rating": 4.8,
        "user_ratings_total": 55,
        "place_types": ["plumber", "contractor"],
        "latitude": 30.2673,
        "longitude": -97.7432,
    },
    {
        "google_place_id": "mock_no_web_3",
        "name": "Downtown Auto Repair",
        "formatted_address": "103 Main St, Austin, TX 78701",
        "city": "Austin",
        "phone": "+1-512-555-0102",
        "website": None,
        "rating": 4.1,
        "user_ratings_total": 45,
        "place_types": ["car_repair"],
        "latitude": 30.2674,
        "longitude": -97.7433,
    },
    {
        "google_place_id": "mock_no_web_4",
        "name": "Hill Country Landscaping",
        "formatted_address": "104 Main St, Austin, TX 78701",
        "city": "Austin",
        "phone": "+1-512-555-0103",
        "website": None,
        "rating": 4.9,
        "user_ratings_total": 15,
        "place_types": ["contractor"],
        "latitude": 30.2675,
        "longitude": -97.7434,
    },
    {
        "google_place_id": "mock_no_web_5",
        "name": "Sunset Cleaners",
        "formatted_address": "105 Main St, Austin, TX 78701",
        "city": "Austin",
        "phone": "+1-512-555-0104",
        "website": None,
        "rating": 3.9,
        "user_ratings_total": 12,
        "place_types": ["laundry"],
        "latitude": 30.2676,
        "longitude": -97.7435,
    },

    # 5 with website but no contact form (simulated in enrichment, but we provide website here)
    {
        "google_place_id": "mock_no_contact_1",
        "name": "Texas Steakhouse",
        "formatted_address": "200 Oak St, Austin, TX 78702",
        "city": "Austin",
        "phone": "+1-512-555-0200",
        "website": "http://example.com/no-contact-1",
        "rating": 4.6,
        "user_ratings_total": 300,
        "place_types": ["restaurant", "food"],
        "latitude": 30.2680,
        "longitude": -97.7440,
    },
    {
        "google_place_id": "mock_no_contact_2",
        "name": "Capital City Dental",
        "formatted_address": "201 Oak St, Austin, TX 78702",
        "city": "Austin",
        "phone": "+1-512-555-0201",
        "website": "http://example.com/no-contact-2",
        "rating": 4.7,
        "user_ratings_total": 85,
        "place_types": ["dentist"],
        "latitude": 30.2681,
        "longitude": -97.7441,
    },
    {
        "google_place_id": "mock_no_contact_3",
        "name": "Barton Springs Fitness",
        "formatted_address": "202 Oak St, Austin, TX 78702",
        "city": "Austin",
        "phone": "+1-512-555-0202",
        "website": "http://example.com/no-contact-3",
        "rating": 4.5,
        "user_ratings_total": 110,
        "place_types": ["gym", "health"],
        "latitude": 30.2682,
        "longitude": -97.7442,
    },
    {
        "google_place_id": "mock_no_contact_4",
        "name": "Eastside Salon",
        "formatted_address": "203 Oak St, Austin, TX 78702",
        "city": "Austin",
        "phone": "+1-512-555-0203",
        "website": "http://example.com/no-contact-4",
        "rating": 4.8,
        "user_ratings_total": 60,
        "place_types": ["beauty_salon"],
        "latitude": 30.2683,
        "longitude": -97.7443,
    },
    {
        "google_place_id": "mock_no_contact_5",
        "name": "Quick Fix Mechanics",
        "formatted_address": "204 Oak St, Austin, TX 78702",
        "city": "Austin",
        "phone": "+1-512-555-0204",
        "website": "http://example.com/no-contact-5",
        "rating": 4.2,
        "user_ratings_total": 45,
        "place_types": ["car_repair"],
        "latitude": 30.2684,
        "longitude": -97.7444,
    },

    # 5 with low rating (<4.2) and low reviews (<25)
    {
        "google_place_id": "mock_low_rating_1",
        "name": "Corner Cafe",
        "formatted_address": "300 Pine St, Austin, TX 78703",
        "city": "Austin",
        "phone": "+1-512-555-0300",
        "website": "http://example.com/low-1",
        "rating": 3.8,
        "user_ratings_total": 12,
        "place_types": ["restaurant", "cafe"],
        "latitude": 30.2690,
        "longitude": -97.7450,
    },
    {
        "google_place_id": "mock_low_rating_2",
        "name": "Cheap Cuts Barber",
        "formatted_address": "301 Pine St, Austin, TX 78703",
        "city": "Austin",
        "phone": "+1-512-555-0301",
        "website": "http://example.com/low-2",
        "rating": 3.5,
        "user_ratings_total": 8,
        "place_types": ["hair_care"],
        "latitude": 30.2691,
        "longitude": -97.7451,
    },
    {
        "google_place_id": "mock_low_rating_3",
        "name": "Bob's Handyman",
        "formatted_address": "302 Pine St, Austin, TX 78703",
        "city": "Austin",
        "phone": "+1-512-555-0302",
        "website": "http://example.com/low-3",
        "rating": 4.0,
        "user_ratings_total": 15,
        "place_types": ["contractor"],
        "latitude": 30.2692,
        "longitude": -97.7452,
    },
    {
        "google_place_id": "mock_low_rating_4",
        "name": "Main Street Clinic",
        "formatted_address": "303 Pine St, Austin, TX 78703",
        "city": "Austin",
        "phone": "+1-512-555-0303",
        "website": "http://example.com/low-4",
        "rating": 3.2,
        "user_ratings_total": 22,
        "place_types": ["doctor", "health"],
        "latitude": 30.2693,
        "longitude": -97.7453,
    },
    {
        "google_place_id": "mock_low_rating_5",
        "name": "Fast Tech Repair",
        "formatted_address": "304 Pine St, Austin, TX 78703",
        "city": "Austin",
        "phone": "+1-512-555-0304",
        "website": "http://example.com/low-5",
        "rating": 2.9,
        "user_ratings_total": 5,
        "place_types": ["electronics_store"],
        "latitude": 30.2694,
        "longitude": -97.7454,
    },

    # 5 with complete online presence (should score low)
    {
        "google_place_id": "mock_complete_1",
        "name": "Premium Dental Care",
        "formatted_address": "400 Elm St, Austin, TX 78704",
        "city": "Austin",
        "phone": "+1-512-555-0400",
        "website": "http://example.com/complete-1", # will simulate full features
        "rating": 4.9,
        "user_ratings_total": 450,
        "place_types": ["dentist", "health"],
        "latitude": 30.2700,
        "longitude": -97.7460,
    },
    {
        "google_place_id": "mock_complete_2",
        "name": "Austin Elite Fitness",
        "formatted_address": "401 Elm St, Austin, TX 78704",
        "city": "Austin",
        "phone": "+1-512-555-0401",
        "website": "http://example.com/complete-2",
        "rating": 4.8,
        "user_ratings_total": 320,
        "place_types": ["gym", "health"],
        "latitude": 30.2701,
        "longitude": -97.7461,
    },
    {
        "google_place_id": "mock_complete_3",
        "name": "Five Star Legal",
        "formatted_address": "402 Elm St, Austin, TX 78704",
        "city": "Austin",
        "phone": "+1-512-555-0402",
        "website": "http://example.com/complete-3",
        "rating": 4.9,
        "user_ratings_total": 150,
        "place_types": ["lawyer"],
        "latitude": 30.2702,
        "longitude": -97.7462,
    },
    {
        "google_place_id": "mock_complete_4",
        "name": "The Modern Salon",
        "formatted_address": "403 Elm St, Austin, TX 78704",
        "city": "Austin",
        "phone": "+1-512-555-0403",
        "website": "http://example.com/complete-4",
        "rating": 4.7,
        "user_ratings_total": 210,
        "place_types": ["beauty_salon"],
        "latitude": 30.2703,
        "longitude": -97.7463,
    },
    {
        "google_place_id": "mock_complete_5",
        "name": "Capital Fine Dining",
        "formatted_address": "404 Elm St, Austin, TX 78704",
        "city": "Austin",
        "phone": "+1-512-555-0404",
        "website": "http://example.com/complete-5",
        "rating": 4.8,
        "user_ratings_total": 560,
        "place_types": ["restaurant", "food"],
        "latitude": 30.2704,
        "longitude": -97.7464,
    },
]

class GooglePlacesClient:
    def __init__(self, api_key: str):
        self.api_key = api_key
        self.base_url = "https://maps.googleapis.com/maps/api/place"
        self.redis = redis.from_url(settings.REDIS_URL or "redis://localhost:6379/0", decode_responses=True)

    @retry(
        wait=wait_exponential(multiplier=1, min=2, max=10),
        stop=stop_after_attempt(3),
        retry=retry_if_exception_type((httpx.ReadTimeout, httpx.ConnectError))
    )
    async def _fetch(self, url: str, params: dict) -> dict:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(url, params=params)
            response.raise_for_status()
            data = response.json()
            if data.get("status") in ["OVER_QUERY_LIMIT", "REQUEST_DENIED"]:
                raise QuotaExceededError(
                    "Demo API key quota reached. Enable Mock Mode in Settings "
                    "or replace your key with a full Google Places API key."
                )
            return data

    async def _get_place_details(self, place_id: str) -> dict:
        cache_key = f"place_details:{place_id}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)

        data = await self._fetch(
            f"{self.base_url}/details/json",
            params={
                "place_id": place_id,
                "fields": "place_id,name,formatted_address,address_components,formatted_phone_number,website,rating,user_ratings_total,types,geometry",
                "key": self.api_key
            }
        )
        result = data.get("result", {})
        if result:
            await self.redis.set(cache_key, json.dumps(result), ex=86400 * 7) # 7 days cache
        return result

    async def _call_places_api(self, query: str, city: str) -> List[Dict]:
        cache_key = f"places_search_new:{query}:{city}"
        cached = await self.redis.get(cache_key)
        if cached:
            return json.loads(cached)
            
        url = "https://places.googleapis.com/v1/places:searchText"
        headers = {
            "Content-Type": "application/json",
            "X-Goog-Api-Key": self.api_key,
            "X-Goog-FieldMask": "places.displayName,places.formattedAddress,places.rating,places.userRatingCount,places.websiteUri,places.internationalPhoneNumber,places.id,places.types,places.location"
        }
        payload = {
            "textQuery": f"{query} in {city}",
            "pageSize": 20
        }

        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(url, headers=headers, json=payload)
            if response.status_code == 403:
                raise QuotaExceededError(
                    "API key quota reached or invalid permissions for Places API (New). "
                    "Enable Mock Mode in Settings or use a valid key."
                )
            response.raise_for_status()
            data = response.json()
            
        results = data.get("places", [])
        detailed_places = []
        for p in results:
            detailed_places.append({
                "google_place_id": p.get("id"),
                "name": p.get("displayName", {}).get("text", "Unknown"),
                "formatted_address": p.get("formattedAddress"),
                "city": city, # Simplification since address_components is not requested
                "phone": p.get("internationalPhoneNumber"),
                "website": p.get("websiteUri"),
                "rating": p.get("rating", 0),
                "user_ratings_total": p.get("userRatingCount", 0),
                "place_types": p.get("types", []),
                "latitude": p.get("location", {}).get("latitude"),
                "longitude": p.get("location", {}).get("longitude"),
            })

        await self.redis.set(cache_key, json.dumps(detailed_places), ex=86400) # 1 day cache
        return detailed_places

    async def text_search(self, query: str, city: str) -> List[Dict]:
        if False: # Forced to False for live testing. Originally: if settings.MOCK_DATA_MODE:
            return MOCK_PLACES
        return await self._call_places_api(query, city)
