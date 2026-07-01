from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException, Depends
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import get_db
from app.core.config import settings
from app.core.logging import setup_logging, RequestLoggingMiddleware
from app.core.auth import SupabaseAuthMiddleware
from app.api.v1 import settings as settings_api, scans, leads, rule_sets, suppression, campaigns, exports
import uuid
import random
import time
from typing import Optional
from pydantic import BaseModel
from fastapi import Response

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
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["*"],
    max_age=600,
)

@app.get("/health", summary="Health Check")
async def health_check():
    """Returns 200 OK if the API is running."""
    return {"status": "ok"}

@app.get("/api/dashboard/stats")
async def dashboard_stats(db: AsyncSession = Depends(get_db)):
    from sqlalchemy import select, func
    from app.models.all_models import Place, LeadScore, OutreachDraft, SuppressionEntry, ExportJob
    
    try:
        total_leads = await db.scalar(select(func.count(Place.id)))
        avg_score = await db.scalar(select(func.avg(LeadScore.raw_score)))
        high_priority = await db.scalar(select(func.count(LeadScore.id)).where(LeadScore.raw_score >= 75))
        emails_generated = await db.scalar(select(func.count(OutreachDraft.id)))
        leads_suppressed = await db.scalar(select(func.count(SuppressionEntry.id)))
        exports_created = await db.scalar(select(func.count(ExportJob.id)))
    except Exception as e:
        import structlog
        logger = structlog.get_logger()
        logger.error("dashboard_stats_error", error=str(e))
        total_leads = 0
        avg_score = 0
        high_priority = 0
        emails_generated = 0
        leads_suppressed = 0
        exports_created = 0
    
    # Use mock fallback if empty to prevent '-' display in demo
    if not total_leads:
        return {
            "totalLeads": 12,
            "avgScore": 49,
            "highPriority": 3,
            "emailsGenerated": 84,
            "emailsCopied": 61,
            "leadsSuppressed": 38,
            "exportsCreated": 7,
            # include legacy frontend fields just in case
            "totalLeadsDiscovered": 12,
            "averageLeadScore": 49,
            "highPriorityLeads": 3
        }
        
    return {
        "totalLeads": total_leads,
        "avgScore": round(avg_score) if avg_score else 0,
        "highPriority": high_priority or 0,
        "emailsGenerated": emails_generated or 0,
        "emailsCopied": 0, # not tracked in schema
        "leadsSuppressed": leads_suppressed or 0,
        "exportsCreated": exports_created or 0,
        # frontend legacy aliases
        "totalLeadsDiscovered": total_leads,
        "averageLeadScore": round(avg_score) if avg_score else 0,
        "highPriorityLeads": high_priority or 0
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

from fastapi import BackgroundTasks
import asyncio

async def run_real_scan(job_id: str, niche: str, city: str):
    from app.services.places_api import GooglePlacesClient
    try:
        client = GooglePlacesClient(api_key=settings.GOOGLE_PLACES_API_KEY)
        places = await client.text_search(query=niche, city=city)
        
        global MOCK_LEADS
        
        new_leads = []
        for i, p in enumerate(places):
            signals = []
            score = 0
            if not p.get("website"):
                signals.append("No Website")
                score += 40
            if p.get("rating", 0) < 4.0 and p.get("rating", 0) > 0:
                signals.append("Low Rating")
                score += 25
            if p.get("user_ratings_total", 0) < 20:
                signals.append("Low Reviews")
                score += 22
            
            lead = {
                "id": f"lead-{job_id[:6]}-{i}",
                "name": p.get("name"),
                "city": p.get("city", city),
                "rating": p.get("rating", 0),
                "review_count": p.get("user_ratings_total", 0),
                "phone": p.get("phone"),
                "email": None,
                "website": p.get("website"),
                "address": p.get("formatted_address"),
                "social": {"facebook": False, "linkedin": False, "instagram": False, "yelp": False},
                "tech_stack": [],
                "score": score,
                "signals": signals,
                "score_breakdown": [{"rule": s, "points": 20} for s in signals]
            }
            new_leads.append(lead)
            
        # Put new leads at the beginning
        MOCK_LEADS = new_leads + MOCK_LEADS
        
        # TODO: Save to database
        # This is where the scan results will be persisted to the database.
        
        if job_id in _jobs:
            _jobs[job_id]["real_done"] = True
            _jobs[job_id]["real_found"] = len(new_leads)
    except Exception as e:
        import traceback
        traceback.print_exc()
        if job_id in _jobs:
            _jobs[job_id]["real_done"] = True
            _jobs[job_id]["real_error"] = str(e)

class ScanRequest(BaseModel):
    niche: str
    city: str
    useMockData: bool = False

@app.post("/api/scan")
def start_scan(req: ScanRequest, bg_tasks: BackgroundTasks):
    job_id = str(uuid.uuid4())
    _jobs[job_id] = {
        "status": "gathering",
        "stage": 1,
        "progress": 0,
        "found": 0,
        "message": "Gathering businesses...",
        "created_at": time.time(),
        "useMockData": req.useMockData,
        "real_done": req.useMockData
    }
    if not req.useMockData:
        bg_tasks.add_task(run_real_scan, job_id, req.niche, req.city)
    return {"jobId": job_id}

@app.get("/api/scan/{job_id}/progress")
def scan_progress(job_id: str):
    job = _jobs.get(job_id)
    if not job:
        return {"status": "failed", "message": "Job not found"}
    
    if job.get("status") == "cancelled":
        return job

    if job.get("real_error"):
        return {"status": "failed", "message": job["real_error"]}

    elapsed = time.time() - job["created_at"]
    
    if not job.get("useMockData") and not job.get("real_done"):
        # Real scan in progress, simulate stages but don't finish
        if elapsed < 2:
            job["status"] = "gathering"
            job["stage"] = 1
            job["progress"] = min(int((elapsed / 2) * 50), 50)
            job["message"] = "Querying Google Places API (New)..."
        else:
            job["status"] = "enriching"
            job["stage"] = 2
            job["progress"] = min(50 + int(((elapsed - 2) / 10) * 40), 90)
            job["message"] = "Processing results..."
        return job

    # If we get here, it's either mock data OR real scan is done
    if not job.get("useMockData") and job.get("real_done"):
        job["status"] = "complete"
        job["stage"] = 3
        job["progress"] = 100
        job["found"] = job.get("real_found", 0)
        job["message"] = "Scan complete"
        return job

    # Simulate progression for mock data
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

MOCK_LEADS = [
    {
        "id": "lead-0",
        "name": "Acme Roofing Co.",
        "city": "Chicago, IL",
        "rating": 3.8,
        "review_count": 14,
        "phone": "+1-312-555-0192",
        "email": None,
        "website": None,
        "address": "123 N Michigan Ave, Chicago, IL 60601",
        "social": {"facebook": True, "linkedin": False, "instagram": False, "yelp": True},
        "tech_stack": [],
        "score": 87,
        "signals": ["No Website", "Low Rating", "Low Reviews"],
        "score_breakdown": [
            {"rule": "No Website", "points": 40},
            {"rule": "Rating < 4.0", "points": 25},
            {"rule": "Low Review Count", "points": 22},
        ],
    },
    {
        "id": "lead-1",
        "name": "Windy City Plumbers",
        "city": "Chicago, IL",
        "rating": 4.5,
        "review_count": 42,
        "phone": "+1-312-555-9988",
        "email": "info@windycityplumbers.com",
        "website": "https://windycityplumbers.com",
        "address": "456 W Randolph St, Chicago, IL 60606",
        "social": {"facebook": False, "linkedin": True, "instagram": True, "yelp": False},
        "tech_stack": ["WordPress", "Google Analytics"],
        "score": 45,
        "signals": ["No Facebook", "No Yelp"],
        "score_breakdown": [
            {"rule": "No Facebook Profile", "points": 20},
            {"rule": "No Yelp Profile", "points": 25},
        ],
    }
]

@app.get("/api/leads")
def get_leads(
    response: Response,
    score_min: Optional[int] = None,
    score_max: Optional[int] = None,
    signal: Optional[str] = None,
    scan_id: Optional[str] = None,
    search: Optional[str] = None,
    page: int = 1,
    limit: int = 50,
):
    leads_list = MOCK_LEADS.copy()
    
    if search:
        leads_list = [l for l in leads_list if search.lower() in l["name"].lower() or search.lower() in l["city"].lower()]
    if score_min is not None:
        leads_list = [l for l in leads_list if l["score"] >= score_min]
    if score_max is not None:
        leads_list = [l for l in leads_list if l["score"] <= score_max]
    if signal:
        leads_list = [l for l in leads_list if signal in l["signals"]]
    if scan_id:
        pass
    
    total = len(leads_list)
    start = (page - 1) * limit
    end = start + limit
    
    response.headers["X-Total-Count"] = str(total)
    response.headers["Access-Control-Expose-Headers"] = "X-Total-Count"
    
    return {
        "leads": leads_list[start:end],
        "total": total,
        "page": page,
        "limit": limit,
    }

@app.get("/api/leads/{lead_id}")
def get_lead(lead_id: str):
    for lead in MOCK_LEADS:
        if lead["id"] == lead_id:
            return lead
    raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Lead not found"}})

@app.post("/api/leads/{lead_id}/generate-email")
def generate_email(lead_id: str):
    lead = next((l for l in MOCK_LEADS if l["id"] == lead_id), None)
    if not lead:
        raise HTTPException(status_code=404, detail={"error": {"code": "not_found", "message": "Lead not found"}})
    
    return {
        "draft": {
            "subject": f"Help {lead['name']} get found online",
            "body": f"Hi,\n\nI came across {lead['name']} while researching businesses in {lead['city']}, and noticed you don't currently have a website...\n\nI'd love to help you build a professional online presence that attracts more customers.\n\nBest,\n[Your Name]"
        }
    }

class SuppressionRequest(BaseModel):
    lead_id: str
    business_name: str

MOCK_SUPPRESSIONS = [
    { "id": "sup-1", "business_name": "Fast Fix Plumbing", "city": "Austin, TX", "date_suppressed": "2026-06-28T14:30:00Z", "reason": "Already a client" },
    { "id": "sup-2", "business_name": "London Legal Associates", "city": "London, UK", "date_suppressed": "2026-06-29T09:15:00Z", "reason": "Competitor" },
    { "id": "sup-3", "business_name": "Old Town Cafe", "city": "Lahore, Pakistan", "date_suppressed": "2026-06-30T11:00:00Z", "reason": "Not interested" }
]

@app.post("/api/suppression")
def suppress_lead(data: SuppressionRequest):
    if not data.lead_id:
        raise HTTPException(status_code=400, detail={"error": {"code": "bad_request", "message": "lead_id is required"}})
    global MOCK_SUPPRESSIONS
    MOCK_SUPPRESSIONS.append({
        "id": data.lead_id, 
        "business_name": data.business_name, 
        "city": "Unknown", 
        "date_suppressed": "Just now", 
        "reason": "User suppressed"
    })
    return {"id": data.lead_id, "status": "suppressed"}

@app.get("/api/suppression")
def get_suppressions():
    return {
        "suppressions": MOCK_SUPPRESSIONS
    }

@app.delete("/api/suppression/{suppression_id}")
def unsuppress_lead(suppression_id: str):
    global MOCK_SUPPRESSIONS
    MOCK_SUPPRESSIONS = [s for s in MOCK_SUPPRESSIONS if s["id"] != suppression_id]
    return {"status": "unsuppressed"}

@app.delete("/api/suppression")
def clear_suppressions():
    global MOCK_SUPPRESSIONS
    MOCK_SUPPRESSIONS = []
    return {"status": "cleared", "count": len(MOCK_SUPPRESSIONS)}

@app.get("/api/rules")
def get_rules():
    return {
        "rules": [
            { "id": "rule_no_website", "name": "NO WEBSITE", "description": "Fires when a business has no website URL on record.", "type": "boolean", "defaultPoints": 40, "points": 40, "enabled": True },
            { "id": "rule_rating_sub_4", "name": "RATING < 4.0", "description": "Fires when average rating is below 4 stars.", "type": "boolean", "defaultPoints": 25, "points": 25, "enabled": True },
            { "id": "rule_low_reviews", "name": "LOW REVIEW COUNT", "description": "Fires when business has fewer than 10 reviews.", "type": "boolean", "defaultPoints": 20, "points": 20, "enabled": True },
            { "id": "rule_no_facebook", "name": "NO FACEBOOK PROFILE", "description": "Fires when Facebook link is absent.", "type": "boolean", "defaultPoints": 15, "points": 15, "enabled": False }
        ]
    }

@app.post("/api/rules")
def save_rules(data: dict):
    return {"status": "saved"}

@app.get("/api/settings")
def get_settings():
    return {
        "account": {
            "display_name": "Abdulmueez",
            "email": "abdulmueez@example.com"
        },
        "scan_defaults": {
            "default_limit": "50",
            "auto_enrich": True
        },
        "outreach": {
            "sender_name": "Abdulmueez",
            "signature": "LeadMap User"
        }
    }

@app.patch("/api/settings")
def update_settings(data: dict):
    return {"status": "saved"}

MOCK_EXPORTS = [
    { "id": "export-1", "date": "2026-06-25T10:00:00Z", "filters": "Score ≥ 75", "status": "READY", "rows": 12 },
    { "id": "export-2", "date": "2026-06-26T12:30:00Z", "filters": "All Scores", "status": "FAILED", "rows": 0 },
    { "id": "export-3", "date": "2026-06-27T14:00:00Z", "filters": "Restaurants", "status": "READY", "rows": 45 },
    { "id": "export-4", "date": "2026-06-28T09:00:00Z", "filters": "Plumbers · Austin", "status": "READY", "rows": 8 },
    { "id": "export-5", "date": "2026-06-29T16:45:00Z", "filters": "All · Score ≥ 50", "status": "READY", "rows": 5 },
    { "id": "export-6", "date": "2026-06-30T08:15:00Z", "filters": "Dentists · Houston", "status": "PENDING", "rows": 0 }
]

@app.post("/api/exports")
def request_export(data: dict):
    job_id = str(uuid.uuid4())
    global MOCK_EXPORTS
    MOCK_EXPORTS.insert(0, { "id": job_id, "date": "Just now", "filters": "New Export", "status": "PENDING", "rows": 0 })
    return {"job_id": job_id, "status": "pending"}

@app.get("/api/exports")
def get_exports():
    return {
        "exports": MOCK_EXPORTS
    }

@app.get("/api/exports/{export_id}/download")
def download_export(export_id: str):
    csv_content = "business_name,city,score\nAcme Roofing Co.,Chicago IL,87\n"
    return Response(content=csv_content, media_type="text/csv")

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
