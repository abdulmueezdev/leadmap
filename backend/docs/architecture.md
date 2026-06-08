# Architecture

## Container Diagram

The system follows a standard microservices-style container architecture.

```mermaid
C4Container
    title Container Diagram for LeadMap

    Person(user, "User", "A user of LeadMap")
    
    System_Boundary(leadmap, "LeadMap System") {
        Container(frontend, "Frontend Application", "HTML, Vanilla JS, CSS (Vercel)", "Provides the user interface for scan configuration and lead management")
        Container(api, "Backend API", "Python, FastAPI (Railway)", "Provides REST APIs for frontend and orchestrates operations")
        Container(worker, "Background Worker", "Python, Celery (Railway)", "Executes long-running map scanning and data enrichment tasks asynchronously")
        
        ContainerDb(database, "PostgreSQL Database", "Supabase", "Stores user profiles, rulesets, campaigns, scan sessions, and leads")
        ContainerDb(auth, "Authentication System", "Supabase Auth", "Handles user sign up, login, and JWT issuance")
        ContainerDb(redis, "Redis Cache & Broker", "Upstash / Redis", "Message broker for Celery and caching for API rate limits")
    }
    
    System_Ext(google_places, "Google Places API", "External API")
    System_Ext(websites, "Lead Websites", "External Sites")

    Rel(user, frontend, "Uses", "HTTPS")
    Rel(frontend, api, "Makes API calls to", "JSON/HTTPS")
    Rel(frontend, auth, "Authenticates via", "HTTPS")
    
    Rel(api, auth, "Validates JWT tokens via", "HTTPS")
    Rel(api, database, "Reads from and writes to", "SQL/Asyncpg")
    Rel(api, redis, "Enqueues tasks and checks rate limits", "Redis Protocol")
    
    Rel(worker, redis, "Pulls tasks from", "Redis Protocol")
    Rel(worker, database, "Writes scan results to", "SQL/Asyncpg")
    
    Rel(worker, google_places, "Fetches places from", "HTTPS")
    Rel(worker, websites, "Scrapes HTML from", "HTTPS")
```

## Containers Summary

1. **Frontend Application**: A static PWA served via Vercel. It consists of pure HTML/CSS/JS without any build steps (no React/Vite/npm). 
2. **Backend API**: A FastAPI server running on Railway. Connects directly to the PostgreSQL database for CRUD operations, checks auth JWTs from Supabase, and dispatches Celery tasks to Redis.
3. **Background Worker**: A Celery process running on Railway that executes `scan_task` and `enrich_task`. It communicates directly with Google Places and targets external websites.
4. **PostgreSQL Database**: Supabase-hosted Postgres. Handles all relational data including `places`, `lead_scores`, `rule_sets`, `campaigns`, and `suppression_entries`.
5. **Authentication System**: Supabase Auth handles user sessions via the `@supabase/supabase-js` library on the frontend. The backend validates JWTs symmetrically.
6. **Redis Cache & Broker**: An Upstash or Railway-hosted Redis instance that powers Celery's task queue and FastAPI's Tenacity caching logic.
