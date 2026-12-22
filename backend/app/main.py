from contextlib import asynccontextmanager

import structlog
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.api.v1 import campaigns, commercial_workspace, dashboard, discovery, exports, imports, leads, prospects, qualification, rule_sets, scans, settings as settings_api, suppression, website_intelligence, website_research
from app.core.auth import verify_supabase_token
from app.core.config import settings
from app.core.database import AsyncSessionLocal

logger = structlog.get_logger("leadmap")


@asynccontextmanager
async def lifespan(app: FastAPI):
    yield


app = FastAPI(title="LeadMap API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def require_supabase_access_token(request: Request, call_next):
    # Liveness/readiness are infrastructure probes. Every application endpoint,
    # including future routers, requires a validated Supabase access token.
    if request.url.path in {"/health", "/ready"} or request.method == "OPTIONS":
        return await call_next(request)
    authorization = request.headers.get("authorization", "")
    scheme, _, token = authorization.partition(" ")
    if scheme.lower() != "bearer" or not token or len(token) > 16384:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    try:
        user_id = await verify_supabase_token(token)
    except RuntimeError:
        logger.error("auth_configuration_unavailable")
        return JSONResponse({"detail": "Authentication is unavailable"}, status_code=503)
    except Exception:
        return JSONResponse({"detail": "Unauthorized"}, status_code=401)
    request.state.user_id = str(user_id)
    return await call_next(request)


@app.get("/health", tags=["Infrastructure"])
async def liveness():
    return {"status": "ok"}


@app.get("/ready", tags=["Infrastructure"])
async def readiness():
    try:
        async with AsyncSessionLocal() as db:
            await db.execute(text("SELECT 1"))
    except Exception:
        logger.error("readiness_database_unavailable")
        return JSONResponse({"status": "not_ready"}, status_code=503)
    return {"status": "ready", "database": "ok"}


app.include_router(settings_api.router, prefix="/v1")
app.include_router(dashboard.router, prefix="/v1/dashboard", tags=["Dashboard"])
app.include_router(scans.router, prefix="/v1/scans", tags=["Scans"])
app.include_router(discovery.router, prefix="/v1/discovery", tags=["Discovery"])
app.include_router(imports.router, prefix="/v1/imports", tags=["Imports"])
app.include_router(leads.router, prefix="/v1/leads", tags=["Leads"])
app.include_router(prospects.router, prefix="/v1/prospects", tags=["Prospects"])
app.include_router(commercial_workspace.router, prefix="/v1", tags=["Commercial workspace"])
app.include_router(website_intelligence.router, prefix="/v1", tags=["Website intelligence"])
app.include_router(website_research.router, prefix="/v1", tags=["Website research"])
app.include_router(qualification.router, prefix="/v1")
app.include_router(rule_sets.router, prefix="/v1/rule-sets", tags=["Rule Sets"])
app.include_router(suppression.router, prefix="/v1/suppression", tags=["Suppression"])
app.include_router(campaigns.router, prefix="/v1/campaigns", tags=["Campaigns"])
app.include_router(exports.router, prefix="/v1/exports", tags=["Exports"])
