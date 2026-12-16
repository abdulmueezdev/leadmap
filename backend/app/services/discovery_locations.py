"""Small, explicit pilot catalog; boxes are search windows, not city borders."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class SearchLocation:
    id: str
    city: str
    region: str
    country: str
    country_code: str
    west: float
    south: float
    east: float
    north: float
    localities: tuple[str, ...]

    @property
    def bbox(self) -> tuple[float, float, float, float]:
        return self.west, self.south, self.east, self.north


LOCATIONS = {
    "manchester_gb": SearchLocation(
        id="manchester_gb", city="Manchester", region="Greater Manchester",
        country="United Kingdom", country_code="GB",
        west=-2.46, south=53.34, east=-2.05, north=53.60,
        localities=("manchester",),
    ),
    "lahore_pk": SearchLocation(
        id="lahore_pk", city="Lahore", region="Punjab",
        country="Pakistan", country_code="PK",
        west=74.05, south=31.27, east=74.58, north=31.72,
        localities=("lahore",),
    ),
}

MAX_BBOX_AREA_DEGREES_SQUARED = 0.25


def get_location(location_id: str) -> SearchLocation:
    try:
        location = LOCATIONS[location_id]
    except KeyError as exc:
        raise ValueError("location_unsupported") from exc
    west, south, east, north = location.bbox
    if not (-180 <= west < east <= 180 and -90 <= south < north <= 90):
        raise ValueError("location_invalid_bounds")
    if (east - west) * (north - south) > MAX_BBOX_AREA_DEGREES_SQUARED:
        raise ValueError("location_too_broad")
    return location


def public_location_catalog() -> list[dict[str, str]]:
    return [
        {
            "id": location.id,
            "city": location.city,
            "region": location.region,
            "country": location.country,
            "country_code": location.country_code,
            "accuracy_note": "Approximate bounded search area; address locality is also matched, but this is not a legal city-boundary test.",
        }
        for location in LOCATIONS.values()
    ]
