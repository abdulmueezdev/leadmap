"""Supabase JWT validation and database identity bootstrap."""

from __future__ import annotations

import asyncio
import time
from typing import Any
from uuid import UUID

import httpx
import jwt
from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db
from app.models.all_models import User

_jwks: dict[str, Any] | None = None
_jwks_loaded_at = 0.0
_jwks_lock = asyncio.Lock()
_ASYMMETRIC_ALGORITHMS = {"RS256", "ES256"}


class AuthKeysUnavailable(RuntimeError):
    pass


async def _get_jwks(force_refresh: bool = False) -> dict[str, Any]:
    global _jwks, _jwks_loaded_at
    if not settings.SUPABASE_URL:
        raise RuntimeError("Supabase issuer is not configured")
    if not force_refresh and _jwks and time.monotonic() - _jwks_loaded_at < 600:
        return _jwks
    async with _jwks_lock:
        if not force_refresh and _jwks and time.monotonic() - _jwks_loaded_at < 600:
            return _jwks
        url = f"{settings.SUPABASE_URL}/auth/v1/.well-known/jwks.json"
        try:
            async with httpx.AsyncClient(timeout=5.0, trust_env=False) as client:
                response = await client.get(url)
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise AuthKeysUnavailable("Signing keys are unavailable") from exc
        keys = payload.get("keys")
        if not isinstance(keys, list):
            raise AuthKeysUnavailable("Invalid signing key response")
        _jwks = {key["kid"]: key for key in keys if isinstance(key, dict) and key.get("kid")}
        _jwks_loaded_at = time.monotonic()
        return _jwks


async def verify_supabase_token(token: str) -> UUID:
    """Validate signature and required Supabase access-token claims."""
    if not settings.SUPABASE_URL:
        raise RuntimeError("Supabase issuer is not configured")
    header = jwt.get_unverified_header(token)
    algorithm = header.get("alg")
    if algorithm == "HS256" and settings.SUPABASE_JWT_SECRET:
        key: Any = settings.SUPABASE_JWT_SECRET
    elif algorithm in _ASYMMETRIC_ALGORITHMS:
        kid = header.get("kid")
        if not kid:
            raise jwt.InvalidTokenError("Signing key id is missing")
        keys = await _get_jwks()
        jwk = keys.get(kid)
        if jwk is None:
            jwk = (await _get_jwks(force_refresh=True)).get(kid)
        if jwk is None or jwk.get("alg", algorithm) != algorithm or jwk.get("use", "sig") != "sig":
            raise jwt.InvalidTokenError("Signing key is not trusted")
        key = jwt.PyJWK.from_dict(jwk, algorithm=algorithm).key
    else:
        raise jwt.InvalidTokenError("Unsupported signing algorithm")

    claims = jwt.decode(
        token,
        key=key,
        algorithms=[algorithm],
        audience="authenticated",
        issuer=f"{settings.SUPABASE_URL}/auth/v1",
        options={"require": ["exp", "sub", "aud", "iss"]},
        leeway=15,
    )
    if claims.get("role") != "authenticated":
        raise jwt.InvalidTokenError("Token role is not authenticated")
    try:
        return UUID(claims["sub"])
    except (KeyError, ValueError, TypeError) as exc:
        raise jwt.InvalidTokenError("Token subject is invalid") from exc


async def get_current_user(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> UUID:
    """Return the verified user id and ensure its FK row exists."""
    user_id = getattr(request.state, "user_id", None)
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Unauthorized")
    existing = await db.scalar(select(User.id).where(User.id == user_id))
    if existing is None:
        # Supabase is the identity provider. Do not copy email or other profile data
        # into the app database merely to satisfy application foreign keys.
        statement = insert(User).values(id=user_id, email=f"{user_id}@auth.leadmap.invalid")
        await db.execute(statement.on_conflict_do_nothing(index_elements=[User.id]))
        await db.commit()
    return UUID(str(user_id))
