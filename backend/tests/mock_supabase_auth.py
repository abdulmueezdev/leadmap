"""Disposable local Supabase Auth-compatible fixture for browser integration tests."""

from __future__ import annotations

import hmac
import os
import time
from uuid import UUID

import jwt
from fastapi import FastAPI, Header, HTTPException, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse, Response


def _users() -> dict[str, tuple[str, str]]:
    password = os.environ["LEADMAP_TEST_AUTH_PASSWORD"]
    return {
        os.environ["LEADMAP_TEST_USER_A_EMAIL"].lower(): (os.environ["LEADMAP_TEST_USER_A_ID"], password),
        os.environ["LEADMAP_TEST_USER_B_EMAIL"].lower(): (os.environ["LEADMAP_TEST_USER_B_ID"], password),
        os.environ["LEADMAP_TEST_USER_C_EMAIL"].lower(): (os.environ["LEADMAP_TEST_USER_C_ID"], password),
        os.environ["LEADMAP_TEST_USER_D_EMAIL"].lower(): (os.environ["LEADMAP_TEST_USER_D_ID"], password),
    }


def _user_payload(user_id: str, email: str) -> dict:
    return {
        "id": str(UUID(user_id)),
        "aud": "authenticated",
        "role": "authenticated",
        "email": email,
        "app_metadata": {"provider": "email", "providers": ["email"]},
        "user_metadata": {},
        "created_at": "2026-01-01T00:00:00Z",
    }


def _issue(email: str, user_id: str) -> str:
    now = int(time.time())
    return jwt.encode(
        {
            "aud": "authenticated",
            "exp": now + 3600,
            "iat": now,
            "iss": f"{os.environ['SUPABASE_URL']}/auth/v1",
            "role": "authenticated",
            "sub": str(UUID(user_id)),
            "email": email,
        },
        os.environ["SUPABASE_JWT_SECRET"],
        algorithm="HS256",
    )


app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.environ.get("LEADMAP_FRONTEND_ORIGIN", "http://127.0.0.1:4173")],
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["authorization", "apikey", "content-type", "x-client-info", "x-supabase-api-version"],
)


@app.post("/auth/v1/token")
async def token(request: Request, grant_type: str = ""):
    if grant_type != "password":
        raise HTTPException(status_code=400, detail="Unsupported local auth grant")
    body = await request.json()
    email = str(body.get("email", "")).strip().lower()
    password = str(body.get("password", ""))
    account = _users().get(email)
    if account is None or not hmac.compare_digest(password, account[1]):
        return JSONResponse(status_code=400, content={"message": "Invalid login credentials", "error": "invalid_grant"})
    user_id = account[0]
    expires_in = 3600
    return {
        "access_token": _issue(email, user_id),
        "token_type": "bearer",
        "expires_in": expires_in,
        "expires_at": int(time.time()) + expires_in,
        "refresh_token": os.urandom(32).hex(),
        "user": _user_payload(user_id, email),
    }


@app.get("/auth/v1/user")
async def user(authorization: str | None = Header(default=None)):
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        claims = jwt.decode(
            authorization[7:],
            os.environ["SUPABASE_JWT_SECRET"],
            algorithms=["HS256"],
            audience="authenticated",
            issuer=f"{os.environ['SUPABASE_URL']}/auth/v1",
        )
        user_id = str(UUID(claims["sub"]))
        email = str(claims["email"])
    except Exception as exc:
        raise HTTPException(status_code=401, detail="Unauthorized") from exc
    return _user_payload(user_id, email)


@app.post("/auth/v1/logout")
async def logout():
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@app.get("/health")
async def health():
    return {"status": "ok", "mode": "disposable-auth-fixture"}
