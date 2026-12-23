"""Owner qualification profiles, review, priority queue and durable batches."""
from datetime import datetime
import asyncio
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.database import get_db
from app.models.all_models import Place, QualificationBatch, QualificationProfile, QualificationResult, QualificationReview
from app.services.qualification import CLASSIFICATIONS, PRESETS, ProfileInput
from app.services.qualification_store import allowed, owned, profile_for, qualify, result_payload, review_payload
from app.services.website_intelligence.recommendations import SERVICES
from app.tasks.qualification_task import BATCH_MAX, BATCH_TIMEOUT, TERMINAL, expire_batch, process_qualification_batch
from app.api.v1.pilot_access import require_regional_pilot_access, require_user_pilot_access

router = APIRouter(prefix="/qualification", tags=["Qualification"])
MAX_QUEUE_LEADS = 100


def envelope(data, meta=None):
    return {"data":data, "meta":meta, "errors":None}


def profile_payload(profile):
    return {"id":str(profile.id), "revision":profile.revision, **profile.config,
            "updated_at":profile.updated_at.isoformat()+"Z"}


async def require_profile(db, user, profile_id, *, lock=False):
    profile = await profile_for(db, user, profile_id, lock=lock)
    if not profile:
        raise HTTPException(404, "Qualification profile not found")
    await require_regional_pilot_access(db, profile.regional_pilot_id)
    return profile


async def require_place(db, user, place_id):
    place = await db.scalar(owned(Place, user).where(Place.id == place_id))
    if not allowed(place):
        raise HTTPException(404, "Lead not found")
    await require_regional_pilot_access(db, place.regional_pilot_id)
    return place


async def validate_exclusions(db, user, request):
    if request.excluded_businesses:
        visible = set((await db.scalars(owned(Place, user).with_only_columns(Place.id).where(
            Place.id.in_(request.excluded_businesses)))).all())
        if not set(request.excluded_businesses) <= visible:
            raise HTTPException(422, "One or more excluded businesses are unavailable")


@router.get("/profiles")
async def profiles(db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    await require_user_pilot_access(db, user, QualificationProfile)
    rows = await db.scalars(owned(QualificationProfile, user).order_by(QualificationProfile.name))
    return envelope([profile_payload(row) for row in rows],
                    {"presets":[{"name":name,"services":services} for name,services in PRESETS.items()]})


@router.post("/profiles", status_code=201)
async def create_profile(request:ProfileInput, db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    await validate_exclusions(db, user, request)
    row = QualificationProfile(user_id=user, name=request.name, config=request.model_dump(mode="json"))
    db.add(row)
    await db.commit()
    return envelope(profile_payload(row))


@router.put("/profiles/{profile_id}")
async def update_profile(profile_id:UUID, request:ProfileInput,
                         db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    row = await require_profile(db, user, profile_id, lock=True)
    await validate_exclusions(db, user, request)
    config = request.model_dump(mode="json")
    if row.config != config:
        row.name, row.config, row.updated_at = request.name, config, datetime.utcnow()
        row.revision += 1
        await db.commit()
    return envelope(profile_payload(row))


@router.get("/profiles/{profile_id}/leads/{place_id}")
async def lead_qualification(profile_id:UUID, place_id:UUID,
                             db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    profile = await require_profile(db, user, profile_id)
    place = await require_place(db, user, place_id)
    current = await qualify(db, user, place, profile, persist=False)
    history = (await db.scalars(owned(QualificationResult, user).where(
        QualificationResult.place_id == place_id, QualificationResult.profile_id == profile_id,
    ).order_by(QualificationResult.calculated_at.desc()).limit(30))).all()
    return envelope({"current":current,"history":[result_payload(row,current=str(row.id)==current["id"]) for row in history]})


@router.post("/profiles/{profile_id}/leads/{place_id}")
async def recalculate(profile_id:UUID, place_id:UUID, db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    profile = await require_profile(db, user, profile_id, lock=True)
    place = await require_place(db, user, place_id)
    result = await qualify(db, user, place, profile, persist=True)
    await db.commit()
    return envelope(result)


class ReviewInput(BaseModel):
    state: Literal["confirmed","dismissed","research"]
    reason: str = Field(min_length=1, max_length=500)
    observation: str | None = Field(default=None, max_length=500)

    @field_validator("reason")
    @classmethod
    def clean_reason(cls, value):
        if not value.strip():
            raise ValueError("Enter an assessment reason")
        return value.strip()


@router.post("/results/{result_id}/services/{service}/reviews", status_code=201)
async def review(result_id:UUID, service:str, request:ReviewInput,
                 db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    row = await db.scalar(owned(QualificationResult, user).where(QualificationResult.id == result_id))
    if row is None or service not in {v["service"] for v in row.result["services"]}:
        raise HTTPException(404, "Service qualification not found")
    # Lock profile first, consistent with recalculation and batch processing.
    profile = await require_profile(db, user, row.profile_id, lock=True)
    place = await require_place(db, user, row.place_id)
    current = await qualify(db, user, place, profile, persist=False)
    if current["id"] != str(result_id):
        raise HTTPException(409, "Qualification has changed. Save a current result before reviewing.")
    if current["status"] == "excluded" and all(not s["evidence_ids"] for s in current["services"]):
        raise HTTPException(409, "An excluded lead has no reviewable opportunity")
    review_row = QualificationReview(user_id=user, result_id=row.id, service=service,
                                     state=request.state, reason=request.reason,
                                     observation=(request.observation or "").strip() or None)
    db.add(review_row)
    await db.flush()
    result = await qualify(db, user, place, profile, persist=True)
    await db.commit()
    return envelope({"review":review_payload(review_row),"qualification":result})


@router.get("/profiles/{profile_id}/queue")
async def qualification_queue(profile_id:UUID, service:str|None=None, status:str|None=None,
                              db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    profile = await require_profile(db, user, profile_id)
    await require_user_pilot_access(db, user, Place)
    if (service and service not in SERVICES) or (status and status not in CLASSIFICATIONS):
        raise HTTPException(422, "Unsupported qualification filter")
    window = (await db.scalars(owned(Place, user).where(Place.retention_allowed.is_(True),
        Place.analysis_allowed.is_(True)).order_by(Place.created_at.desc(),Place.id).limit(MAX_QUEUE_LEADS+1))).all()
    rows = []
    for place in window[:MAX_QUEUE_LEADS]:
        if not allowed(place):
            continue
        result = await qualify(db, user, place, profile, persist=False)
        if service:
            summary = next((row for row in result["services"] if row["service"] == service), None)
            if summary is None:
                continue
            matching_status = summary["status"]
            priority = summary["priority"]["value"]
        else:
            matching_status, priority = result["status"], result["priority"]["value"]
        if status and matching_status != status:
            continue
        rows.append({"name":place.name,"city":place.city,"classification":matching_status,"eligible_priority":priority, **result})
    rows.sort(key=lambda row: (row["eligible_priority"] is None, -(row["eligible_priority"] or 0), row["name"].casefold()))
    return envelope(rows, {"window":MAX_QUEUE_LEADS,"truncated":len(window)>MAX_QUEUE_LEADS})


class BatchInput(BaseModel):
    request_key: UUID
    place_ids: list[UUID] = Field(min_length=1, max_length=BATCH_MAX)


def batch_payload(batch):
    return {"id":str(batch.id), "profile_id":str(batch.profile_id), "profile_revision":batch.profile_revision,
            "status":batch.status, "cancel_requested":batch.cancel_requested, "processed":len(batch.items),
            "total":len(batch.place_ids), "items":batch.items, "error_code":batch.error_code,
            **{field:getattr(batch,field).isoformat()+"Z" if getattr(batch,field) else None
               for field in ("created_at","started_at","completed_at")}}


@router.post("/profiles/{profile_id}/batches", status_code=202)
async def start_batch(profile_id:UUID, request:BatchInput, db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    await db.execute(text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"), {"key":"qualification-user:" + str(user)})
    profile = await require_profile(db, user, profile_id)
    ids = list(dict.fromkeys(request.place_ids))
    old = await db.scalar(owned(QualificationBatch, user).where(QualificationBatch.request_key == request.request_key))
    if old:
        if old.profile_id != profile_id or old.place_ids != [str(v) for v in ids]:
            raise HTTPException(409, "Request key belongs to another batch")
        return envelope(batch_payload(old))
    active = (await db.scalars(owned(QualificationBatch, user).where(QualificationBatch.status.not_in(TERMINAL)))).all()
    now = datetime.utcnow()
    for batch in active:
        if batch.created_at + BATCH_TIMEOUT <= now:
            batch.status = "cancelled" if batch.cancel_requested else "failed"
            batch.error_code = None if batch.cancel_requested else "qualification_deadline_elapsed"
            batch.completed_at = now
        else:
            raise HTTPException(429, "One qualification batch is already active. Open its status or cancel it first.")
    places = (await db.scalars(owned(Place, user).where(Place.id.in_(ids)))).all()
    if len(places) != len(ids) or not all(allowed(place) for place in places):
        raise HTTPException(404, "One or more selected leads are unavailable")
    for place in places:
        await require_regional_pilot_access(db, place.regional_pilot_id)
    row = QualificationBatch(user_id=user, profile_id=profile.id, profile_revision=profile.revision,
                             request_key=request.request_key, place_ids=[str(v) for v in ids])
    db.add(row)
    await db.commit()
    try:
        await asyncio.to_thread(process_qualification_batch.apply_async, args=[str(row.id),str(user)], retry=False)
    except Exception:
        row.status, row.error_code = "failed", "dispatch_unavailable"
        row.completed_at = datetime.utcnow()
        await db.commit()
    return envelope(batch_payload(row))


async def require_batch(db, user, batch_id, *, check_pilot_access=True):
    row = await db.scalar(owned(QualificationBatch, user).where(QualificationBatch.id == batch_id).with_for_update())
    if not row:
        raise HTTPException(404, "Qualification batch not found")
    await expire_batch(db, row)
    if check_pilot_access:
        profile = await db.get(QualificationProfile, row.profile_id)
        if profile:
            await require_regional_pilot_access(db, profile.regional_pilot_id)
        ids = [UUID(value) for value in row.place_ids if isinstance(value, str)]
        if ids:
            pilot_ids = (await db.scalars(owned(Place, user).with_only_columns(Place.regional_pilot_id).where(
                Place.id.in_(ids), Place.regional_pilot_id.is_not(None),
            ).distinct())).all()
            for pilot_id in pilot_ids:
                await require_regional_pilot_access(db, pilot_id)
    return row


@router.get("/batches/{batch_id}")
async def batch_status(batch_id:UUID, db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    return envelope(batch_payload(await require_batch(db,user,batch_id)))


@router.post("/batches/{batch_id}/cancel")
async def cancel_batch(batch_id:UUID, db:AsyncSession=Depends(get_db), user:UUID=Depends(get_current_user)):
    row = await require_batch(db, user, batch_id, check_pilot_access=False)
    if row.status not in TERMINAL:
        row.cancel_requested = True
        if row.status == "pending":
            row.status, row.completed_at = "cancelled", datetime.utcnow()
        await db.commit()
    return envelope(batch_payload(row))
