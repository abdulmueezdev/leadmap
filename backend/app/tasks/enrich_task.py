import asyncio
from app.tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.all_models import Place, EnrichmentResult
from app.services.enrichment import EnrichmentService

async def async_enrich_place(place_id: str):
    async with AsyncSessionLocal() as db:
        place = await db.get(Place, place_id)
        if not place:
            return {"place_id": place_id, "status": "not_found"}
        
        # Check if already enriched
        # Actually, we can just overwrite or update
        
        website = place.website
        if not website:
            return {"place_id": place_id, "status": "no_website"}

        service = EnrichmentService()
        result_data = await service.enrich_url(website)
        
        # Save enrichment result
        er = EnrichmentResult(
            place_id=place.id,
            is_live=result_data.get("signals", {}).get("is_live"),
            success=result_data.get("success", False),
            error_message=result_data.get("error") or result_data.get("details"),
            has_contact_form=result_data.get("signals", {}).get("has_contact_form", False),
            emails_found=result_data.get("signals", {}).get("emails_found", []),
            social_links=result_data.get("signals", {}).get("social_links", []),
            tech_stack=result_data.get("signals", {}).get("tech_stack", {})
        )
        db.add(er)
        await db.commit()
        return {"place_id": place_id, "status": "enriched"}

# Celery supports rate limiting. We use rate_limit if needed.
# For strictly 3 concurrent, we rely on celery worker pool size or a distributed lock.
# We'll set a standard rate limit for now.
@celery_app.task(name="app.tasks.enrich_task.enrich_place", rate_limit="10/s")
def enrich_place(place_id: str):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    return loop.run_until_complete(async_enrich_place(place_id))
