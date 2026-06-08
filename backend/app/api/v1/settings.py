from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select
from pydantic import BaseModel, Field
from typing import Optional
import uuid
import base64
from cryptography.fernet import Fernet

from app.core.database import get_db
from app.core.config import settings as app_settings
from app.models.all_models import Settings, User
from app.services.seed import seed_default_rules

router = APIRouter(prefix="/settings", tags=["settings"])

raw_key = bytes.fromhex(app_settings.ENCRYPTION_KEY) if app_settings.ENCRYPTION_KEY else b""
fernet = Fernet(base64.urlsafe_b64encode(raw_key) if raw_key else b"")

class SettingsResponse(BaseModel):
    niche: Optional[str]
    target_city: Optional[str]
    mock_data_mode: bool
    score_display_minimum: int
    high_intent_threshold: int
    outreach_tone: str
    user_first_name: Optional[str]
    google_api_key_configured: bool

    class Config:
        from_attributes = True

class SettingsUpdateRequest(BaseModel):
    google_api_key: Optional[str] = None
    niche: Optional[str] = None
    target_city: Optional[str] = None
    mock_data_mode: Optional[bool] = None
    score_display_minimum: Optional[int] = Field(None, ge=0, le=100)
    high_intent_threshold: Optional[int] = Field(None, ge=0, le=100)
    outreach_tone: Optional[str] = None
    user_first_name: Optional[str] = None

@router.get("", response_model=dict)
async def get_settings(request: Request, db: AsyncSession = Depends(get_db)):
    """
    Get user settings. Creates default settings if they don't exist.
    Also triggers the idempotent default rules seed.
    """
    user_id = uuid.UUID(request.state.user_id)
    
    # Ensure user exists in our DB to satisfy FK constraints
    user = await db.execute(select(User).where(User.id == user_id))
    if not user.scalar_one_or_none():
        new_user = User(id=user_id, email=f"{user_id}@placeholder.com") # Supabase manages real email
        db.add(new_user)
        await db.commit()

    # Seed default rules idempotently
    await seed_default_rules(user_id, db)
    
    result = await db.execute(select(Settings).where(Settings.user_id == user_id))
    user_settings = result.scalar_one_or_none()
    
    if not user_settings:
        user_settings = Settings(user_id=user_id)
        db.add(user_settings)
        await db.commit()
        await db.refresh(user_settings)
        
    response_data = SettingsResponse(
        niche=user_settings.niche,
        target_city=user_settings.target_city,
        mock_data_mode=user_settings.mock_data_mode,
        score_display_minimum=user_settings.score_display_minimum,
        high_intent_threshold=user_settings.high_intent_threshold,
        outreach_tone=user_settings.outreach_tone,
        user_first_name=user_settings.user_first_name,
        google_api_key_configured=bool(user_settings.google_api_key_encrypted)
    )
    
    return {"data": response_data.model_dump(), "meta": None, "errors": None}

@router.patch("", response_model=dict)
async def update_settings(update_req: SettingsUpdateRequest, request: Request, db: AsyncSession = Depends(get_db)):
    """
    Update user settings.
    """
    user_id = uuid.UUID(request.state.user_id)
    
    result = await db.execute(select(Settings).where(Settings.user_id == user_id))
    user_settings = result.scalar_one_or_none()
    
    if not user_settings:
        # Create user if missing
        user = await db.execute(select(User).where(User.id == user_id))
        if not user.scalar_one_or_none():
            db.add(User(id=user_id, email=f"{user_id}@placeholder.com"))
            await db.flush()
        user_settings = Settings(user_id=user_id)
        db.add(user_settings)
    
    update_data = update_req.model_dump(exclude_unset=True)
    
    if "google_api_key" in update_data:
        key = update_data.pop("google_api_key")
        if key:
            user_settings.google_api_key_encrypted = fernet.encrypt(key.encode()).decode()
        else:
            user_settings.google_api_key_encrypted = None
            
    for k, v in update_data.items():
        setattr(user_settings, k, v)
        
    await db.commit()
    await db.refresh(user_settings)
    
    response_data = SettingsResponse(
        niche=user_settings.niche,
        target_city=user_settings.target_city,
        mock_data_mode=user_settings.mock_data_mode,
        score_display_minimum=user_settings.score_display_minimum,
        high_intent_threshold=user_settings.high_intent_threshold,
        outreach_tone=user_settings.outreach_tone,
        user_first_name=user_settings.user_first_name,
        google_api_key_configured=bool(user_settings.google_api_key_encrypted)
    )
    
    return {"data": response_data.model_dump(), "meta": None, "errors": None}
