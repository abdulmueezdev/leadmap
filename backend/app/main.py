from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import setup_logging, RequestLoggingMiddleware
from app.core.auth import SupabaseAuthMiddleware
from app.api.v1 import settings as settings_api, scans, leads, rule_sets, suppression, campaigns, exports

# Initialize structlog
setup_logging(settings.LOG_LEVEL)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Any startup logic like verifying DB connections or starting Redis connections can go here
    yield
    # Any teardown logic goes here

app = FastAPI(
    title="LeadMap API",
    version="1.0.0",
    description="Backend API for LeadMap B2B lead generation platform",
    lifespan=lifespan
)

app.add_middleware(RequestLoggingMiddleware)
app.add_middleware(SupabaseAuthMiddleware)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/health", summary="Health Check")
async def health_check():
    """Returns 200 OK if the API is running."""
    return {"status": "ok"}

@app.get("/api/dashboard/stats")
def dashboard_stats():
    return {
        "emailsGenerated": 84,
        "emailsCopied": 61,
        "leadsSuppressed": 38,
        "exportsCreated": 7
    }

@app.get("/api/dashboard/email-velocity")
def email_velocity(days: int = 30):
    return [
        {"name": "2025-06-01", "velocity": 12},
        {"name": "2025-06-02", "velocity": 15},
        {"name": "2025-06-03", "velocity": 10},
        {"name": "2025-06-04", "velocity": 22},
        {"name": "2025-06-05", "velocity": 18},
        {"name": "2025-06-06", "velocity": 30},
        {"name": "2025-06-07", "velocity": 25},
    ]

@app.get("/api/dashboard/conversion-mass")
def conversion_mass():
    return [
        {"name": "Restaurants", "mass": 45},
        {"name": "Roofing", "mass": 67},
        {"name": "Plumbers", "mass": 54},
        {"name": "Lawyers", "mass": 23},
    ]

# Include routers
app.include_router(settings_api.router, prefix="/v1")
app.include_router(scans.router, prefix="/v1/scans", tags=["Scans"])
app.include_router(leads.router, prefix="/v1/leads", tags=["Leads"])
app.include_router(rule_sets.router, prefix="/v1/rule-sets", tags=["Rule Sets"])
app.include_router(suppression.router, prefix="/v1/suppression", tags=["Suppression"])
app.include_router(campaigns.router, prefix="/v1/campaigns", tags=["Campaigns"])
app.include_router(exports.router, prefix="/v1/exports", tags=["Exports"])

if __name__ == "__main__":
    import uvicorn
    import os
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
