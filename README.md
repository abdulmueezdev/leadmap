# LeadMap

Automated map scraping and lead scoring engine. LeadMap consists of a lightweight Python FastAPI backend with a Celery worker, and a pure HTML/JS frontend hosted as a static PWA.

## Features
- **Scraping**: Fetches leads from Google Places API.
- **Enrichment**: Extracts contact details, tech stack, and social links.
- **Scoring Engine**: Evaluates leads using customizable rule sets.
- **Outreach**: Generates personalized email drafts using intelligent templates.

## Local Setup (< 30 Minutes)

1. **Prerequisites**: Ensure you have Docker and Docker Compose installed.
2. **Clone the Repo**:
   ```bash
   git clone <repo_url>
   cd leadmap
   ```
3. **Set Environment Variables**:
   In the root directory, create a `.env` file:
   ```env
   SUPABASE_JWT_SECRET=your_jwt_secret
   GOOGLE_PLACES_API_KEY=your_google_key # Optional if MOCK_DATA_MODE=true
   ENCRYPTION_KEY=0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef
   MOCK_DATA_MODE=true
   ```
4. **Start the Backend**:
   ```bash
   docker-compose up -d
   ```
   This will spin up PostgreSQL, Redis, FastAPI (`http://localhost:8000`), and the Celery worker.

5. **Start the Frontend**:
   ```bash
   cd frontend
   npx http-server -p 8080
   ```
6. **Open LeadMap**: Navigate to `http://localhost:8080/login.html` and sign in.

## Environment Variable Reference

| Variable | Description |
|---|---|
| `DATABASE_URL` | PostgreSQL connection string (defaults to asyncpg container URL). |
| `REDIS_URL` | Redis connection string for Celery/Upstash caching. |
| `SUPABASE_JWT_SECRET` | Required. The JWT secret from your Supabase project settings. |
| `GOOGLE_PLACES_API_KEY` | Required if not mocking data. |
| `ENCRYPTION_KEY` | 64-character hex string for encrypting API keys at rest. |
| `MOCK_DATA_MODE` | Set to `true` to bypass Google Places API and return simulated leads. |
| `ENVIRONMENT` | Use `production` to disable Docs and enable strict CORS. |
| `CORS_ORIGINS` | Comma-separated list of allowed origins (e.g. `https://your-frontend.vercel.app`). |

## First Scan Walkthrough

1. Navigate to **Settings** and ensure **Mock Mode** is checked. Save settings.
2. Navigate to **Discover**. Enter `dentists` as your niche and `Dallas, TX` as the target city.
3. Click **Start Scan**. You will see the progress bar advance as Celery processes the mock leads.
4. Click **View Leads** to see the scored results.
5. Click the arrow icon next to a lead to view its details, then click **Generate Draft** to create an outreach email!

## Deployment Guide

### Backend (Railway)
1. Install Railway CLI: `npm i -g @railway/cli`.
2. Login and Link: `railway login && railway link`.
3. Deploy: `railway up` from the `backend/` directory.
4. In the Railway dashboard, configure all environment variables listed above. Set `ENVIRONMENT=production`.

### Frontend (Vercel)
1. Install Vercel CLI: `npm i -g vercel`.
2. Deploy: `vercel --prod` from the `frontend/` directory.
3. In the Vercel dashboard, configure `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and `API_BASE_URL` (pointing to your Railway URL).

### Final Setup
Add your new Vercel production URL to the `CORS_ORIGINS` variable in your Railway dashboard to allow cross-origin requests.

