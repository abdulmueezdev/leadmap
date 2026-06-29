from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings
from app.core.logging import setup_logging, RequestLoggingMiddleware
from app.core.auth import SupabaseAuthMiddleware
from app.api.v1 import settings as settings_api, scans, leads, rule_sets, suppression, campaigns, exports
import uuid
import random
import time
from pydantic import BaseModel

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

_jobs = {}

class ScanRequest(BaseModel):
    niche: str
    city: str
    useMockData: bool = False

@app.post("/api/scan")
def start_scan(req: ScanRequest):
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "status": "gathering",
        "stage": 1,
        "progress": 0,
        "found": 0,
        "message": "Gathering businesses...",
        "created_at": time.time(),
    }
    return {"jobId": job_id}

@app.get("/api/scan/{job_id}/progress")
def scan_progress(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        return {"status": "failed", "message": "Job not found"}
    
    if job.get("status") == "cancelled":
        return job

    # Simulate progression
    elapsed = time.time() - job["created_at"]
    if elapsed < 5:
        job["status"] = "gathering"
        job["stage"] = 1
        job["progress"] = min(int((elapsed / 5) * 100), 100)
        job["found"] = random.randint(10, 30)
        job["message"] = "Gathering businesses..."
    elif elapsed < 10:
        job["status"] = "enriching"
        job["stage"] = 2
        job["progress"] = min(int(((elapsed - 5) / 5) * 100), 100)
        job["message"] = "Enriching profiles..."
    elif elapsed < 15:
        job["status"] = "scoring"
        job["stage"] = 3
        job["progress"] = min(int(((elapsed - 10) / 5) * 100), 100)
        job["message"] = "Scoring leads..."
    else:
        job["status"] = "complete"
        job["stage"] = 3
        job["progress"] = 100
        job["found"] = random.randint(20, 50)
        job["message"] = "Scan complete"
    
    return job

@app.post("/api/scan/{job_id}/cancel")
def cancel_scan(job_id: str):
    if job_id in _jobs:
        _jobs[job_id]["status"] = "cancelled"
        return {"status": "cancelled"}
    return {"status": "not_found"}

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
