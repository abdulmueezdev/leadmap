from uuid import UUID

from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.auth import get_current_user
from app.core.config import settings
from app.core.database import get_db
from app.models.all_models import LeadScore, OutreachDraft, Place, RuleSet

router = APIRouter()


@router.get("/stats")
async def dashboard_stats(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    lead_filter = [Place.user_id == user_id]
    if not settings.GOOGLE_PLACES_STORAGE_APPROVED:
        lead_filter.append(Place.source_provider != "google_places")
    total_leads = await db.scalar(select(func.count(Place.id)).where(*lead_filter)) or 0
    email_drafts = await db.scalar(select(func.count(OutreachDraft.id)).where(OutreachDraft.user_id == user_id)) or 0
    default_rule_set_id = await db.scalar(
        select(RuleSet.id).where(RuleSet.user_id == user_id, RuleSet.is_default.is_(True))
    )
    if default_rule_set_id:
        score_query = select(LeadScore.normalized_score).join(Place, Place.id == LeadScore.place_id).where(
            Place.user_id == user_id,
            LeadScore.rule_set_id == default_rule_set_id,
        )
        if not settings.GOOGLE_PLACES_STORAGE_APPROVED:
            score_query = score_query.where(Place.source_provider != "google_places")
        scores = score_query.subquery()
        average_score = await db.scalar(select(func.avg(scores.c.normalized_score)))
        high_priority = await db.scalar(select(func.count()).select_from(scores).where(scores.c.normalized_score >= 75)) or 0
    else:
        average_score = None
        high_priority = 0
    return {
        "data": {
            "totalLeadsDiscovered": total_leads,
            "averageLeadScore": round(float(average_score)) if average_score is not None else 0,
            "highPriorityLeads": high_priority,
            "emailsGenerated": email_drafts,
        },
        "meta": None,
        "errors": None,
    }
