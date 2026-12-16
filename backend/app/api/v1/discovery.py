from fastapi import APIRouter

from app.core.config import settings
from app.services.discovery_locations import public_location_catalog
from app.services.overture_places import CATEGORY_LABELS
from app.services.qualification import CHANNELS, SERVICES

OPPORTUNITY_INDICATORS = {
    "website_missing", "website_identity_uncertain", "mobile_rendering_check", "performance_recheck",
    "technical_metadata_review", "booking_workflow_check", "contact_path_check", "ordering_path_check",
    "secure_transport_check",
}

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
            "services": [{"id": value, "label": value.replace("_", " ").title()} for value in SERVICES],
            "opportunity_indicators": [{"id": value, "label": value.replace("_", " ").title()}
                                       for value in sorted(OPPORTUNITY_INDICATORS)],
            "contact_channels": [{"id": value, "label": value.replace("_", " ").title()} for value in CHANNELS],
            "locations": public_location_catalog(),
            "maximum_results": settings.MAX_SCAN_RESULTS,
            "release": settings.OVERTURE_RELEASE,
            "fixture_enabled": settings.MOCK_DATA_MODE,
        },
        "meta": None,
        "errors": None,
    }
