"""Fail-closed API guards for retained Lahore pilot copies."""

from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.services.regional_discovery import RegionalIndexError, ensure_regional_pilot_access


async def require_regional_pilot_access(db: AsyncSession, pilot_id: UUID | None) -> None:
    if pilot_id is None:
        return
    try:
        await ensure_regional_pilot_access(db, pilot_id)
    except RegionalIndexError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "code": exc.code,
                "message": "Lahore pilot data is unavailable while its authorization, storage, or retention gate is closed.",
            },
        ) from exc


async def require_user_pilot_access(db: AsyncSession, user_id: UUID, model) -> None:
    """Gate a user's retained rows in a model that carries regional_pilot_id."""
    pilot_column = getattr(model, "regional_pilot_id", None)
    user_column = getattr(model, "user_id", None)
    if pilot_column is None or user_column is None:
        return
    pilot_ids = (await db.scalars(
        select(pilot_column).where(user_column == user_id, pilot_column.is_not(None)).distinct()
    )).all()
    for pilot_id in pilot_ids:
        await require_regional_pilot_access(db, pilot_id)
