from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from sqlalchemy.orm import selectinload
from pydantic import BaseModel
from typing import Optional, List
from uuid import UUID

from app.core.database import get_db
from app.core.auth import get_current_user
from app.models.all_models import RuleSet, Rule, Place
from app.services.scoring import score_place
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
    operator: str
    value: Optional[str] = None
    weight: int

class RuleUpdate(BaseModel):
    name: Optional[str] = None
    type: Optional[str] = None
    operator: Optional[str] = None
    value: Optional[str] = None
    weight: Optional[int] = None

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
            # Unset other defaults
            await db.execute(select(RuleSet).where(RuleSet.user_id == user_id, RuleSet.is_default == True))
            # (In a real app, do an update statement to set all others to False)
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
        "data": [{"id": str(r.id), "name": r.name, "type": r.type, "operator": r.operator, "value": r.value, "weight": r.weight} for r in rs.rules],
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
        operator=req.operator,
        value=req.value,
        weight=req.weight
    )
    db.add(rule)
    await db.commit()
    return {"data": {"id": str(rule.id), "name": rule.name}}

@router.patch("/{id}/rules/{rule_id}")
async def update_rule(id: UUID, rule_id: UUID, req: RuleUpdate, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rule = await db.get(Rule, rule_id)
    if not rule or rule.rule_set.user_id != user_id or rule.rule_set_id != id:
        raise HTTPException(status_code=404, detail="Rule not found")
        
    for k, v in req.dict(exclude_unset=True).items():
        setattr(rule, k, v)
    await db.commit()
    return {"data": {"id": str(rule.id), "name": rule.name}}

@router.delete("/{id}/rules/{rule_id}")
async def delete_rule(id: UUID, rule_id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rule = await db.get(Rule, rule_id)
    if not rule or rule.rule_set.user_id != user_id or rule.rule_set_id != id:
        raise HTTPException(status_code=404, detail="Rule not found")
    await db.delete(rule)
    await db.commit()
    return {"data": {"success": True}}

@router.post("/{id}/preview")
async def preview_rule_set(id: UUID, db: AsyncSession = Depends(get_db), user_id: UUID = Depends(get_current_user)):
    rs = await db.get(RuleSet, id, options=[selectinload(RuleSet.rules)])
    if not rs or rs.user_id != user_id:
        raise HTTPException(status_code=404, detail="RuleSet not found")
        
    # Get 5 sample leads
    res = await db.execute(select(Place).where(Place.user_id == user_id).limit(5))
    places = res.scalars().all()
    
    results = []
    for place in places:
        # We run the rule engine but don't commit to DB (or we can commit to LeadScore)
        score_record = await score_place(db, place, rs)
        results.append({
            "place_id": str(place.id),
            "name": place.name,
            "normalized_score": score_record.normalized_score,
            "fired_rules": score_record.fired_rules
        })
    return {
        "data": results,
        "meta": None,
        "errors": None
    }
