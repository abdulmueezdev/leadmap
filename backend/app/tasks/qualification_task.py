"""Bounded serial qualification batches over existing evidence."""
from datetime import datetime, timedelta
from uuid import UUID

from sqlalchemy import text

from app.core.database import AsyncSessionLocal, engine
from app.models.all_models import Place, QualificationBatch
from app.services.qualification_store import allowed, owned, profile_for, qualify
from app.services.regional_discovery import RegionalIndexError, ensure_regional_pilot_access
from app.tasks.celery_app import celery_app
from app.tasks.worker_loop import run_worker

BATCH_MAX = 20
BATCH_TIMEOUT = timedelta(minutes=10)
TERMINAL = {"completed", "failed", "cancelled"}


async def expire_batch(db, batch):
    if batch.status not in TERMINAL and batch.created_at + BATCH_TIMEOUT <= datetime.utcnow():
        batch.status = "cancelled" if batch.cancel_requested else "failed"
        batch.error_code = None if batch.cancel_requested else "qualification_deadline_elapsed"
        batch.completed_at = datetime.utcnow()
        await db.commit()


async def run_batch(batch_id: UUID, user_id: UUID):
    # This lock is held for only one batch. Late redelivery observes committed item checkpoints.
    async with engine.begin() as lane:
        acquired = await lane.scalar(text("SELECT pg_try_advisory_xact_lock(hashtextextended(:key, 0))"),
                                     {"key":"qualification-batch:" + str(batch_id)})
        if not acquired:
            return
        for _ in range(BATCH_MAX + 1):
            async with AsyncSessionLocal() as db:
                db.info["rls_user_id"] = str(user_id)
                row = await db.scalar(owned(QualificationBatch, user_id).where(
                    QualificationBatch.id == batch_id).with_for_update())
                if not row or row.status in TERMINAL:
                    return
                await expire_batch(db, row)
                if row.status in TERMINAL:
                    return
                profile = await profile_for(db, user_id, row.profile_id, lock=True)
                if row.cancel_requested or not profile or profile.revision != row.profile_revision or len(row.items) == len(row.place_ids):
                    row.status = "cancelled" if row.cancel_requested else (
                        "completed" if len(row.items) == len(row.place_ids) else "failed")
                    row.error_code = "profile_changed" if row.status == "failed" else None
                    row.completed_at = datetime.utcnow()
                    await db.commit()
                    return

                row.started_at = row.started_at or datetime.utcnow()
                row.status = "running"
                place_id = UUID(row.place_ids[len(row.items)])
                item = {"place_id":str(place_id)}
                try:
                    async with db.begin_nested():
                        place = await db.scalar(owned(Place, user_id).where(Place.id == place_id))
                        if allowed(place):
                            if profile.regional_pilot_id:
                                await ensure_regional_pilot_access(db, profile.regional_pilot_id)
                            if place.regional_pilot_id:
                                await ensure_regional_pilot_access(db, place.regional_pilot_id)
                            result = await qualify(db, user_id, place, profile, persist=True)
                            if profile.regional_pilot_id:
                                await ensure_regional_pilot_access(db, profile.regional_pilot_id)
                            if place.regional_pilot_id:
                                await ensure_regional_pilot_access(db, place.regional_pilot_id)
                            item.update(status="completed", result_id=result["id"])
                        else:
                            item.update(status="failed", error_code="lead_unavailable")
                except Exception:
                    item.update(status="failed", error_code="qualification_failed")
                row.items = [*row.items, item]
                await db.commit()


@celery_app.task(name="app.tasks.qualification_task.process_qualification_batch", acks_late=True,
                 reject_on_worker_lost=True)
def process_qualification_batch(batch_id: str, user_id: str):
    run_worker(run_batch(UUID(batch_id), UUID(user_id)))
