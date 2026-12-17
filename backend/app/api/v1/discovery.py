from fastapi import APIRouter, Depends

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.services.regional_discovery import regional_index_status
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
async def get_discovery_options(db=Depends(get_db), user_id=Depends(get_current_user)):
    index = await regional_index_status(db)
    provider_enabled = settings.OVERTURE_ENABLED and index["enabled"]
    return {
        "data": {
            "providers": [
                {"id": "overture_places", "label": "Local Overture index · Lahore", "enabled": provider_enabled,
                 "reason": None if provider_enabled else index["status"]},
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
            "release": index["release"] or settings.OVERTURE_RELEASE,
            "fixture_enabled": settings.MOCK_DATA_MODE,
            "regional_index": index,
        },
        "meta": None,
        "errors": None,
    }
