from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload
from pydantic import BaseModel, Field
from typing import Optional, List
from types import SimpleNamespace
from uuid import UUID

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.all_models import LeadScore, RuleSet, Rule, Place
from app.services.scoring import score_place
from app.services.data_policy import can_analyze
import structlog

logger = structlog.get_logger("api")
router = APIRouter()

class RuleSetCreate(BaseModel):
    name: str

class RuleSetUpdate(BaseModel):
    name: Optional[str] = None
    is_default: Optional[bool] = None

class RuleCreate(BaseModel):
    name: str
    type: str
    field: str
    operator: str
    value: Optional[str] = None
    weight: int = Field(ge=0, le=100)
    is_enabled: bool = True

class RuleUpdate(BaseModel):
    id: Optional[UUID] = None
    name: Optional[str] = None
    type: Optional[str] = None
    operator: Optional[str] = None
    value: Optional[str] = None
    weight: Optional[int] = Field(None, ge=0, le=100)
    field: Optional[str] = None
    is_enabled: Optional[bool] = None

class RuleBatchUpdate(BaseModel):
    rules: List[RuleUpdate]

# Rule Set CRUD
@router.get("")
async def get_rule_sets(db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    res = await db.execute(select(RuleSet).where(RuleSet.user_id == user_id).options(selectinload(RuleSet.rules)))
    rule_sets = res.scalars().all()
    return {
        "data": [{"id": str(rs.id), "name": rs.name, "is_default": rs.is_default, "rules_count": len(rs.rules)} for rs in rule_sets],
        "meta": None,
        "errors": None
    }

@router.post("")
async def create_rule_set(req: RuleSetCreate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rs = RuleSet(user_id=user_id, name=req.name)
    db.add(rs)
    await db.commit()
    return {"data": {"id": str(rs.id), "name": rs.name}}

@router.patch("/{id}")
async def update_rule_set(id: UUID, req: RuleSetUpdate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rs = await db.get(RuleSet, id)
    if not rs or rs.user_id != user_id:
        raise HTTPException(status_code=404, detail="RuleSet not found")
    
    if req.name is not None:
        rs.name = req.name
    if req.is_default is not None:
        if req.is_default:
            await db.execute(update(RuleSet).where(RuleSet.user_id == user_id, RuleSet.id != id).values(is_default=False))
        rs.is_default = req.is_default
    
    await db.commit()
    return {"data": {"id": str(rs.id), "name": rs.name, "is_default": rs.is_default}}

# Nested Rules CRUD
@router.get("/{id}/rules")
async def get_rules(id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rs = await db.get(RuleSet, id, options=[selectinload(RuleSet.rules)])
    if not rs or rs.user_id != user_id:
        raise HTTPException(status_code=404, detail="RuleSet not found")
    return {
        "data": [{"id": str(r.id), "rule_set_id": str(rs.id), "name": r.name, "type": r.type, "field": r.field, "operator": r.operator, "value": r.value, "weight": r.weight, "is_enabled": r.is_enabled} for r in rs.rules],
        "meta": None,
        "errors": None
    }

@router.post("/{id}/rules")
async def create_rule(id: UUID, req: RuleCreate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rs = await db.get(RuleSet, id)
    if not rs or rs.user_id != user_id:
        raise HTTPException(status_code=404, detail="RuleSet not found")
    
    rule = Rule(
        rule_set_id=rs.id,
        name=req.name,
        type=req.type,
        field=req.field,
        operator=req.operator,
        value=req.value,
        weight=req.weight,
        is_enabled=req.is_enabled,
    )
    db.add(rule)
    await db.commit()
    return {"data": {"id": str(rule.id), "name": rule.name}}

@router.patch("/{id}/rules/{rule_id}")
async def update_rule(id: UUID, rule_id: UUID, req: RuleUpdate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rule = await db.get(Rule, rule_id, options=[selectinload(Rule.rule_set)])
    if not rule or rule.rule_set.user_id != user_id or rule.rule_set_id != id:
        raise HTTPException(status_code=404, detail="Rule not found")
        
    for k, v in req.model_dump(exclude_unset=True, exclude={"id"}).items():
        setattr(rule, k, v)
    await db.commit()
    return {"data": {"id": str(rule.id), "name": rule.name}}

@router.patch("/{id}/rules")
async def update_rules(id: UUID, req: RuleBatchUpdate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rule_set = await db.get(RuleSet, id, options=[selectinload(RuleSet.rules)])
    if not rule_set or rule_set.user_id != user_id:
        raise HTTPException(status_code=404, detail="Rule set not found")
    updates = {rule.id: rule for rule in req.rules if rule.id is not None}
    existing = {rule.id: rule for rule in rule_set.rules}
    if len(updates) != len(req.rules) or not set(updates).issubset(existing):
        raise HTTPException(status_code=404, detail="Rule not found")
    for rule_id, request_data in updates.items():
        for field, value in request_data.model_dump(exclude_unset=True, exclude={"id"}).items():
            setattr(existing[rule_id], field, value)
    await db.commit()
    return {"data": {"updated": len(updates)}, "meta": None, "errors": None}

@router.delete("/{id}/rules/{rule_id}")
async def delete_rule(id: UUID, rule_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rule = await db.get(Rule, rule_id, options=[selectinload(Rule.rule_set)])
    if not rule or rule.rule_set.user_id != user_id or rule.rule_set_id != id:
        raise HTTPException(status_code=404, detail="Rule not found")
    await db.delete(rule)
    await db.commit()
    return {"data": {"success": True}}

@router.post("/{id}/preview")
async def preview_rule_set(id: UUID, req: Optional[RuleBatchUpdate] = None, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rs = await db.get(RuleSet, id, options=[selectinload(RuleSet.rules)])
    if not rs or rs.user_id != user_id:
        raise HTTPException(status_code=404, detail="RuleSet not found")
        
    # Get 5 sample leads
    res = await db.execute(select(Place).where(
        Place.user_id == user_id,
        Place.retention_allowed.is_(True),
        Place.analysis_allowed.is_(True),
    ).limit(5))
    places = [
        place for place in res.scalars().all()
        if can_analyze(place.source_provider, place.license_id, place.source_provenance)
    ]
    
    rules = [
        {"id": str(rule.id), "name": rule.name, "type": rule.type, "field": rule.field,
         "operator": rule.operator, "value": rule.value, "weight": rule.weight, "is_enabled": rule.is_enabled}
        for rule in rs.rules
    ]
    if req:
        updates = {rule.id: rule for rule in req.rules if rule.id is not None}
        existing_ids = {rule.id for rule in rs.rules}
        if len(updates) != len(req.rules) or not set(updates).issubset(existing_ids):
            raise HTTPException(status_code=404, detail="Rule not found")
        for item in rules:
            update_data = updates.get(UUID(item["id"]))
            if update_data:
                item.update(update_data.model_dump(exclude_unset=True, exclude={"id"}))
    preview_rules = SimpleNamespace(id=rs.id, rules=rules)

    results = []
    for place in places:
        current_score = await db.scalar(select(LeadScore).where(LeadScore.place_id == place.id, LeadScore.rule_set_id == rs.id))
        current_value = current_score.normalized_score if current_score else None
        score_record = await score_place(db, place, preview_rules)
        results.append({
            "place_id": str(place.id),
            "name": place.name,
            "current_score": current_value,
            "normalized_score": score_record.normalized_score,
            "fired_rules": score_record.fired_rules
        })
    return {
        "data": results,
        "meta": None,
        "errors": None
    }
