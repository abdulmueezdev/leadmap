import asyncio
from celery import chain, chord
from app.tasks.celery_app import celery_app
from app.core.database import AsyncSessionLocal
from app.models.all_models import SearchSession, Place, LeadScore
from app.services.places_api import GooglePlacesClient
from app.services.scoring import score_place
from app.core.config import settings

async def async_fetch_and_store(session_id: str):
    async with AsyncSessionLocal() as db:
        session = await db.get(SearchSession, session_id)
        if not session:
            return []

        client = GooglePlacesClient(api_key="dummy_key") # We need decrypted key here ideally, or use mock mode.
        places_data = await client.text_search(query=session.query, city=session.city)
        
        place_ids = []
        for data in places_data:
            place = Place(
                user_id=session.user_id,
                google_place_id=data["google_place_id"],
                name=data["name"],
                formatted_address=data["formatted_address"],
                city=data["city"],
                phone=data["phone"],
                website=data["website"],
                rating=data["rating"],
                user_ratings_total=data["user_ratings_total"],
                place_types=data["place_types"],
                latitude=data["latitude"],
                longitude=data["longitude"]
            )
            db.add(place)
            await db.flush()
            place_ids.append(str(place.id))

        session.status = "enriching"
        session.places_fetched = len(place_ids)
        await db.commit()
        return place_ids

@celery_app.task(name="app.tasks.scan_task.fetch_and_store")
def fetch_and_store(session_id: str):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    place_ids = loop.run_until_complete(async_fetch_and_store(session_id))
    return place_ids

@celery_app.task(name="app.tasks.scan_task.score_and_complete")
def score_and_complete(results, session_id: str):
    try:
        loop = asyncio.get_event_loop()
    except RuntimeError:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
    loop.run_until_complete(async_score_and_complete(session_id))
    return {"status": "completed", "session_id": session_id}

async def async_score_and_complete(session_id: str):
    from app.services.scoring import score_places_for_session
    async with AsyncSessionLocal() as db:
        await score_places_for_session(db, session_id)
        session = await db.get(SearchSession, session_id)
        if session:
            session.status = "completed"
            session.places_enriched = session.places_fetched
            session.places_scored = session.places_fetched
            await db.commit()

def start_scan_workflow(session_id: str):
    # Avoid circular imports at module level
    from app.tasks.enrich_task import enrich_place
    
    # We use fetch_and_store -> (chord of enrich_place) -> score_and_complete
    # Since fetch_and_store returns place_ids, we need an intermediate task to spawn the chord,
    # OR we spawn the chord directly from fetch_and_store.
    # Celery best practice for dynamic chords: fetch_and_store spawns the chord.
    pass

@celery_app.task(name="app.tasks.scan_task.spawn_enrichment_chord")
def spawn_enrichment_chord(place_ids: list, session_id: str):
    from app.tasks.enrich_task import enrich_place
    if not place_ids:
        # Complete immediately
        return score_and_complete([], session_id)
    
    header = [enrich_place.s(place_id) for place_id in place_ids]
    callback = score_and_complete.s(session_id)
    chord_task = chord(header)(callback)
    return {"chord_id": chord_task.id}

def enqueue_scan(session_id: str):
    from app.tasks.celery_app import celery_app
    print(f"!!! enqueue_scan called for {session_id} !!!")
    if celery_app.conf.task_always_eager:
        place_ids = fetch_and_store(session_id)
        spawn_enrichment_chord(place_ids, session_id)
    else:
        workflow = chain(
            fetch_and_store.s(session_id),
            spawn_enrichment_chord.s(session_id)
        )
        workflow.apply_async()
