from fastapi import APIRouter

from app.core.config import settings
from app.services.discovery_locations import public_location_catalog
from app.services.overture_places import CATEGORY_LABELS

router = APIRouter()


@router.get("/options")
async def get_discovery_options():
    return {
        "data": {
            "providers": [
                {"id": "overture_places", "label": "Overture Maps Places", "enabled": settings.OVERTURE_ENABLED},
                {"id": "google_places", "label": "Google Places", "enabled": False, "reason": "Not approved for storage, analysis, or export."},
                {"id": "user_import", "label": "Your CSV file", "enabled": True},
            ],
            "categories": [{"id": key, "label": value} for key, value in CATEGORY_LABELS.items()],
            "locations": public_location_catalog(),
            "maximum_results": settings.MAX_SCAN_RESULTS,
            "release": settings.OVERTURE_RELEASE,
            "fixture_enabled": settings.MOCK_DATA_MODE,
        },
        "meta": None,
        "errors": None,
    }
