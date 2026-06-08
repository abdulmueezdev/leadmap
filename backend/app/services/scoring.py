import uuid
from typing import List
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from app.models.all_models import Place, RuleSet, Rule, EnrichmentResult, LeadScore, SearchSession

def evaluate_rule(rule: Rule, place: Place, enrichment: EnrichmentResult) -> bool:
    """Evaluate a single rule against a place and its enrichment data."""
    # Place fields
    if rule.type == "boolean":
        if rule.name == "No Website":
            return place.website is None
        elif rule.name == "No Phone":
            return place.phone is None
        elif rule.name == "No Booking Form":
            return enrichment is not None and enrichment.success and not enrichment.has_contact_form
        elif rule.name == "Outdated Site":
            # Heuristic for outdated site
            return enrichment is not None and enrichment.success and not enrichment.tech_stack
            
    elif rule.type == "threshold":
        if rule.name == "Low Review Count" and rule.operator == "less_than":
            return (place.user_ratings_total or 0) < float(rule.value)
        elif rule.name == "Low Rating" and rule.operator == "less_than":
            return (place.rating or 0.0) < float(rule.value)
            
    elif rule.type == "category":
        if rule.name == "Category Match" and rule.operator == "contains_any":
            target_types = set(rule.value.split(","))
            place_types = set(place.place_types or [])
            return bool(target_types.intersection(place_types))
            
    return False

async def score_place(db: AsyncSession, place: Place, rule_set: RuleSet):
    # Load enrichment
    result = await db.execute(select(EnrichmentResult).where(EnrichmentResult.place_id == place.id).order_by(EnrichmentResult.created_at.desc()))
    enrichment = result.scalars().first()

    total_score = 0
    fired_rules = []

    for rule in rule_set.rules:
        if evaluate_rule(rule, place, enrichment):
            total_score += rule.weight
            fired_rules.append(rule.name)

    # Upsert LeadScore
    query = select(LeadScore).where(LeadScore.place_id == place.id, LeadScore.rule_set_id == rule_set.id)
    score_res = await db.execute(query)
    score_record = score_res.scalars().first()

    normalized = min(total_score, 100)
    if not score_record:
        score_record = LeadScore(
            place_id=place.id,
            rule_set_id=rule_set.id,
            raw_score=total_score,
            normalized_score=normalized,
            fired_rules=fired_rules
        )
        db.add(score_record)
    else:
        score_record.raw_score = total_score
        score_record.normalized_score = normalized
        score_record.fired_rules = fired_rules

    return score_record

async def score_places_for_session(db: AsyncSession, session_id: str):
    session = await db.get(SearchSession, session_id)
    if not session:
        return
    
    # We should score all places from this session.
    # Currently places have user_id, but we need to tie them to the session.
    # Actually, all places for the user can be scored, or we just score newly fetched ones.
    # Since the user might run multiple scans, let's fetch all places for this user without scores for this rule set?
    # Or just all places for this user.
    res = await db.execute(select(Place).where(Place.user_id == session.user_id))
    places = res.scalars().all()

    if session.rule_set_id:
        rule_set = await db.get(RuleSet, session.rule_set_id, options=[selectinload(RuleSet.rules)])
    else:
        # Default rule set
        res = await db.execute(select(RuleSet).where(RuleSet.user_id == session.user_id, RuleSet.is_default == True).options(selectinload(RuleSet.rules)))
        rule_set = res.scalars().first()

    if not rule_set:
        return

    for place in places:
        await score_place(db, place, rule_set)
    
    await db.commit()
