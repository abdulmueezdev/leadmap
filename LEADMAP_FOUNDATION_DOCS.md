# LEADMAP — COMPLETE MASTER DOCUMENTATION (v1.3-Polished)
## The Single Source of Truth for AI Coding Agents

**Product:** LeadMap  
**Version:** 1.3-Polished (July 2026)  
**Target Agent:** Antigravity / AI coding environment  

> **AGENT INSTRUCTION:** This is the ONLY document you need to read to understand the entire project. 
> It contains the original Pre-Code Foundation Documents (Documents 1-6) that describe the product vision, architecture, and initial plan.
> IT ALSO CONTAINS the current As-Built Master Reference Guide (Document 7) detailing exactly what has been built, the live URLs, the exact design rules (Brutalist White Theme), the current state of the code, and the roadmap for what to do next.
> READ THIS ENTIRE DOCUMENT before writing any code or making assumptions.

---

# DOCUMENT 1: PRODUCT REQUIREMENTS DOCUMENT (PRD)

## Purpose
Define the product vision, user needs, core features, and MVP scope so that every subsequent technical decision is grounded in product goals — not engineering preference.

---

## 1.1 Product Identity

| Field | Value |
|-------|-------|
| **App Name** | LeadMap |
| **Tagline** | Turn Google Maps into your personal sales pipeline. |
| **Version** | 1.0 MVP |
| **Target platform** | Web (desktop-first) |
| **Primary user** | Solo freelance web/app developer |

---

## 1.2 Problem Statement

Solo web/app developers have no repeatable system for finding local businesses that are likely to need their services. They currently:

- Browse Google Maps manually — slow, unsystematic, no scoring.
- Cold-call or cold-email randomly — low conversion, no personalization.
- Rely on referrals — inconsistent, hard to scale.

The gap: there is no lightweight, configurable tool that combines local business discovery, intent scoring, and outreach scaffolding into one workflow — tuned specifically for the "I build websites and apps for local businesses" use case.

**LeadMap solves this by:**
1. Pulling local business data from Google Places API.
2. Applying a configurable rule engine to score leads by how badly they likely need web services.
3. Generating a skeleton outreach concept per lead.
4. Storing everything in a managed pipeline with campaigns and suppression.

---

## 1.3 Target Users

**Primary (MVP):** Solo freelance web/app developer — knows what makes a bad business website, wants more clients, has limited time for manual prospecting.

**Secondary (future):** Small dev agency (2-5 people), SEO freelancer, digital marketing consultant.

---

## 1.4 Core Jobs-To-Be-Done (JTBD)

| # | Job | Context |
|---|-----|---------|
| J1 | Find high-probability leads in my target niche and city | Before cold outreach begins |
| J2 | Understand *why* a lead is worth contacting | When reviewing the lead list |
| J3 | Get a personalized pitch scaffold quickly | When preparing outreach |
| J4 | Track which leads I've already contacted | During ongoing outreach cycle |
| J5 | Tune the scoring model to my preferences | When results don't match intuition |
| J6 | Export a clean list for use in email tools | When switching to outreach mode |

---

## 1.5 Core Features (MVP)

| Feature | Description | Priority |
|---------|-------------|----------|
| **Discovery Engine** | Search Google Places by niche keyword + city; batch-retrieve Place Details | P0 |
| **Lead Scoring Engine** | Configurable rule engine with weighted signals; produces a 0-100 score per lead | P0 |
| **Lead Dashboard** | Paginated/sortable table of scored leads with signal chip badges | P0 |
| **Lead Detail Panel** | Slide-in panel: full business info, score breakdown, enrichment signals, outreach sketch | P0 |
| **Rule Builder UI** | CRUD interface to create, weight, enable/disable scoring rules | P0 |
| **Campaign Manager** | Group leads into named campaigns; track status per lead | P1 |
| **Suppression List** | Mark leads as "suppress" (already a client, not interested, competitor) | P1 |
| **CSV/JSON Export** | Export filtered leads with full score breakdown | P1 |
| **Outreach Draft Generator** | Per-lead text scaffold based on fired signals and niche template | P1 |
| **Settings Panel** | Configure niche, city, API keys, score thresholds | P0 |

---

## 1.6 Nice-To-Have Features (Post-MVP)

- Multi-city / multi-region batch scanning
- AI-powered full outreach email generation (Claude API)
- LinkedIn profile enrichment
- CRM integration (HubSpot, Pipedrive webhooks)
- Automated follow-up scheduling
- Team collaboration and shared lead views
- White-label PDF reports
- Website screenshot capture
- Bulk suppression import

---

## 1.7 User Stories

| ID | Role | Wants To | So That |
|----|------|----------|---------|
| US-01 | Solo dev | Search for restaurants in my city | I can discover leads in my target niche |
| US-02 | Solo dev | See which businesses have no website | I can prioritize the easiest wins |
| US-03 | Solo dev | View a ranked lead list sorted by score | I can quickly identify the best targets |
| US-04 | Solo dev | Read a skeleton pitch specific to each lead | I can personalize outreach in minutes |
| US-05 | Solo dev | Mark a lead as suppressed | I don't re-contact the same business |
| US-06 | Solo dev | Edit scoring rules through a UI | I can tune the model without touching code |
| US-07 | Solo dev | Export leads to CSV | I can use them in my email outreach workflow |
| US-08 | Solo dev | Set my target niche and city before scanning | The results are focused on my actual market |
| US-09 | Solo dev | See which signals fired for a lead | I understand why a score is high or low |
| US-10 | Solo dev | Create a campaign for a batch of leads | I can track outreach by group |
| US-11 | Solo dev | See a dashboard summary of my pipeline | I know how full my funnel is at a glance |
| US-12 | Solo dev | Re-run a scan to refresh stale leads | I get fresh data after a few weeks |

---

## 1.8 Success Metrics (MVP)

| Metric | Target |
|--------|--------|
| Time from setup to first lead batch | < 5 minutes |
| Lead discovery runtime (50 leads) | < 2 minutes |
| Top-10 leads that are genuinely actionable (qualitative) | ≥ 75% |
| Rule edits per session | ≥ 1 (signals model is being used) |
| Export usage rate among active users | ≥ 50% |
| Session frequency for active users | ≥ 3×/week |

---

## 1.9 Risks and Assumptions

| Risk | Likelihood | Impact | Mitigation |
|------|-----------|--------|------------|
| Google Places API rate limits hit | Medium | High | Cache Place Details; exponential backoff; daily quota guard |
| Website enrichment blocked (robots.txt, JS-only) | High | Medium | Use HEAD + metadata only; do not scrape content |
| Low data quality in small cities | Medium | Medium | MVP targets cities with 200k+ population |
| Scoring model feels wrong to user | Medium | Medium | Make every rule editable and re-runable on existing data |
| API costs exceed solo-dev budget | Low | High | Show estimated cost before each scan; cache aggressively |
| Google Maps ToS change | Low | High | Abstract data layer; document ToS-compliant usage pattern |

**Assumptions:**
- User has a Google Cloud account with Places API enabled.
- User is comfortable entering an API key in a settings panel.
- All data stored is publicly available information from Google Places.
- MVP uses a single niche and single city to keep scope tight.

---

## 1.10 MVP Scope Definition

**IN SCOPE:**
- Single niche (default: Restaurants, user-configurable before scan)
- Single city (user-specified before scan)
- Google Places Text Search + Place Details as data source
- HEAD-request website existence check
- Rule-based scoring (6-10 configurable rules)
- Web UI: dashboard, lead table, detail panel, rule builder, settings
- CSV export
- Basic campaign and suppression list

**OUT OF SCOPE (explicitly deferred):**
- Email automation or sending
- Social media data
- Multi-user / team features
- Subscription / payment
- Mobile app
- Real-time monitoring or webhooks
- Any browser automation or headless scraping of Google itself

---

## 1.11 Niche Framework

Each niche preset defines signals, outreach angle, and skeleton product concept:

```yaml
niches:
  restaurants:
    high_intent_signals:
      - no_website
      - website_has_no_online_menu
      - no_booking_link
      - review_count_lt_25
      - rating_lt_4.0
    low_intent_signals:
      - has_opentable_or_resy_booking
      - review_count_gt_200
      - recent_google_posts
    outreach_angle: "A modern reservation + menu site that converts foot traffic into regulars"
    skeleton_product: "Restaurant website with online menu, booking widget, Google Reviews embed, and loyalty CTA"
    landing_page_concept: "Homepage → Menu page → Reservation page → Contact/Location"

  contractors:
    high_intent_signals:
      - no_website
      - no_quote_request_form
      - review_count_lt_15
      - low_photo_count
    outreach_angle: "A quote-request site that turns search traffic into booked jobs"
    skeleton_product: "Contractor site with project gallery, instant quote form, testimonials, and service area map"

  dentists:
    high_intent_signals:
      - no_website
      - no_online_booking
      - rating_lt_4.2
      - no_contact_form
    outreach_angle: "A patient-acquisition site with new-patient booking and insurance info"
    skeleton_product: "Dental practice site with booking system, services page, team bio, and FAQ"

  salons:
    high_intent_signals:
      - no_website
      - no_booking_link
      - outdated_website_signals
      - review_count_lt_20
    outreach_angle: "A booking-first site that fills appointment slots on autopilot"
    skeleton_product: "Salon site with style gallery, book-now integration (Square/Booksy), team, and pricing"

  gyms:
    high_intent_signals:
      - no_website
      - no_class_schedule_online
      - no_trial_offer_visible
    outreach_angle: "A member-acquisition site with free-trial CTA and class schedule"
    skeleton_product: "Gym site with class schedule, membership tiers, trial signup, and trainer profiles"

  auto_repair:
    high_intent_signals:
      - no_website
      - no_online_appointment_booking
      - review_count_lt_20
    outreach_angle: "A trust-building site with service menu, appointment booking, and shop photos"
    skeleton_product: "Auto shop site with service list, booking form, about page, and review badges"

  clinics:
    high_intent_signals:
      - no_website
      - no_patient_portal_link
      - no_online_appointment
    outreach_angle: "A patient-first site with appointment booking and telehealth CTA"
    skeleton_product: "Clinic site with services, booking, insurance, and provider profiles"

  tutors:
    high_intent_signals:
      - no_website
      - no_booking_or_contact_form
      - review_count_lt_10
    outreach_angle: "A student-acquisition site with subject list, trial session CTA, and parent testimonials"
    skeleton_product: "Tutor profile/landing page with subject list, booking, rates, and results"
```

---

---

# DOCUMENT 2: TECHNICAL REQUIREMENTS DOCUMENT (TRD)

## Purpose
Define the complete technical architecture — stack, APIs, data flow, deployment, and security — so the Antigravity agent can scaffold the project without ambiguity.

---

## 2.1 Technology Stack

### Frontend

| Layer | Choice | Reason |
|-------|--------|--------|
| Framework | React 18 + Vite | Fast HMR, standard ecosystem |
| Language | TypeScript 5.x | Type safety, better IDE support |
| Styling | Tailwind CSS v3 | Utility-first, rapid UI |
| Component library | shadcn/ui | Accessible, unstyled base, Tailwind-compatible |
| State management | Zustand | Lightweight; no Redux overhead for MVP |
| Data fetching | TanStack Query (React Query v5) | Caching, background refresh, loading states |
| Forms | React Hook Form + Zod | Validation without re-renders |
| Icons | Lucide React | Consistent, tree-shakeable |
| Charts (future) | Recharts | React-native charting |
| Router | React Router v6 | Standard, code-splitting friendly |

### Backend

| Layer | Choice | Reason |
|-------|--------|--------|
| Framework | FastAPI (Python 3.11+) | Async, auto OpenAPI, fast to build |
| ORM | SQLAlchemy 2.0 (async) | Mature, full-featured |
| Migrations | Alembic | Standard SQLAlchemy migrations |
| Validation | Pydantic v2 | Fast validation, matches FastAPI native |
| HTTP client | httpx (async) | Async-native, replaces requests |
| Background jobs | Celery + Redis | Async enrichment; decoupled from API |
| HTML parsing | BeautifulSoup4 + lxml | Lightweight website signal detection |
| Logging | structlog | Structured JSON logs |
| Tests | pytest + pytest-asyncio | Async test support |

### Data & Infrastructure

| Layer | Choice | Reason |
|-------|--------|--------|
| Database | PostgreSQL 15 (Supabase) | Managed, free tier, RLS support |
| Auth | Supabase Auth | Built-in with DB, JWT, social login |
| Cache | Redis (Upstash free tier) | Rate-limit guard, job queue |
| File storage | Supabase Storage (optional) | For future export archive |
| Frontend host | Vercel | Free tier, instant deploys |
| Backend host | Railway | $5/mo hobby tier, simple deploys |
| Secrets | Railway / Vercel env vars | No external vault needed for MVP |
| Monitoring | Sentry (free tier) | Error tracking frontend + backend |

---

## 2.2 API Design

### Base URL Pattern
```
https://api.leadmap.app/v1/
```

### Auth Strategy
- All endpoints require `Authorization: Bearer <jwt>` from Supabase Auth.
- JWT validated server-side via Supabase JWKS endpoint.
- Row-Level Security on all DB tables: `user_id = auth.uid()`.

### Core Endpoints

```
# Discovery
POST   /v1/scans                      # Start a new discovery scan
GET    /v1/scans/{scan_id}            # Get scan status + results
GET    /v1/scans/{scan_id}/leads      # Paginated leads for scan

# Leads
GET    /v1/leads                      # All user leads (paginated, filtered)
GET    /v1/leads/{lead_id}            # Single lead detail
PATCH  /v1/leads/{lead_id}/status     # Update lead status
DELETE /v1/leads/{lead_id}            # Delete lead

# Rules
GET    /v1/rule-sets                  # List user rule sets
POST   /v1/rule-sets                  # Create rule set
GET    /v1/rule-sets/{id}             # Get rule set
PATCH  /v1/rule-sets/{id}             # Update rule set
POST   /v1/rule-sets/{id}/preview     # Preview score on sample data

# Campaigns
GET    /v1/campaigns                  # List campaigns
POST   /v1/campaigns                  # Create campaign
GET    /v1/campaigns/{id}/leads       # Leads in campaign
POST   /v1/campaigns/{id}/leads       # Add leads to campaign

# Suppression
GET    /v1/suppression                # List suppression entries
POST   /v1/suppression                # Add entry
DELETE /v1/suppression/{id}           # Remove entry

# Export
POST   /v1/exports                    # Request export job
GET    /v1/exports/{id}/download      # Download CSV/JSON

# Outreach
POST   /v1/leads/{id}/outreach-draft  # Generate outreach draft for lead

# Settings
GET    /v1/settings                   # Get user settings
PATCH  /v1/settings                   # Update settings
```

### Response Envelope

```json
{
  "data": { ... },
  "meta": {
    "page": 1,
    "per_page": 25,
    "total": 143
  },
  "errors": null
}
```

---

## 2.3 Data Ingestion Strategy

### Step 1: Google Places Text Search
```
GET https://maps.googleapis.com/maps/api/place/textsearch/json
  ?query=restaurants+in+Austin+TX
  &key=API_KEY
  &pagetoken=... (for pagination)
```
- Returns up to 60 results (3 pages × 20) per query.
- Store `place_id`, `name`, `formatted_address`, `rating`, `user_ratings_total`, `types`, `geometry`.
- **Do not store more than is returned in the API response.**

### Step 2: Google Places Details
```
GET https://maps.googleapis.com/maps/api/place/details/json
  ?place_id=PLACE_ID
  &fields=name,formatted_address,formatted_phone_number,website,rating,user_ratings_total,opening_hours,photos
  &key=API_KEY
```
- Fetch only needed fields (reduces API cost).
- Cache results for 30 days to avoid re-fetching.

### Step 3: Website Enrichment (background job)
For each lead with a `website` URL:
1. `HEAD` request to check if site is live (status 200 vs 404/error).
2. `GET` request to homepage (timeout: 5s, max 200KB).
3. Parse HTML for signals:
   - Contact form: look for `<form>`, `mailto:` links, form action URLs.
   - Booking link: look for keywords booking, reserve, appointment, schedule.
   - Phone number: regex for phone pattern.
   - CTA button: look for "Book Now", "Get Quote", "Request Appointment" text.
   - Mobile-friendliness: check `<meta name="viewport">`.
   - Page age signal: check `<meta name="generator">` tag for old CMS versions.
4. Respect `robots.txt` — only crawl if `User-agent: *` allows `/`.
5. Store enrichment result keyed to `place_id` + `crawled_at`.

### Step 4: Scoring
After enrichment, run the rule engine against the place + enrichment data to produce a `LeadScore` record.

---

## 2.4 Rule Engine Specification

### Rule Types

```python
class RuleType(str, Enum):
    BOOLEAN = "boolean"      # Field is true/false
    THRESHOLD = "threshold"  # Numeric comparison
    KEYWORD = "keyword"      # Keyword match in field
    CATEGORY = "category"    # Place type inclusion/exclusion
    STALENESS = "staleness"  # Based on data freshness
```

### Rule Schema (stored as JSONB in DB)

```json
{
  "id": "rule_001",
  "name": "No Website",
  "type": "boolean",
  "field": "website",
  "operator": "is_null",
  "value": null,
  "weight": 40,
  "enabled": true,
  "explanation": "Business has no website — highest intent signal"
}
```

```json
{
  "id": "rule_002",
  "name": "Low Review Count",
  "type": "threshold",
  "field": "user_ratings_total",
  "operator": "less_than",
  "value": 25,
  "weight": 20,
  "enabled": true,
  "explanation": "Fewer than 25 reviews suggests limited online presence investment"
}
```

```json
{
  "id": "rule_003",
  "name": "Low Rating",
  "type": "threshold",
  "field": "rating",
  "operator": "less_than",
  "value": 4.2,
  "weight": 15,
  "enabled": true,
  "explanation": "Rating under 4.2 may indicate owner needs help with online reputation"
}
```

```json
{
  "id": "rule_004",
  "name": "Category Match",
  "type": "category",
  "field": "types",
  "operator": "contains_any",
  "value": ["restaurant", "food", "cafe"],
  "weight": 10,
  "enabled": true,
  "explanation": "Business type matches target niche"
}
```

### Default Scoring Model

```yaml
default_rules:
  - id: no_website
    weight: 40
    label: "No Website"
  - id: low_review_count
    weight: 20
    label: "Review Count < 25"
  - id: low_rating
    weight: 15
    label: "Rating < 4.2"
  - id: category_match
    weight: 10
    label: "Category in Target Niche"
  - id: no_booking_form
    weight: 10
    label: "No Booking or Contact Form"
  - id: outdated_site
    weight: 10
    label: "Outdated Website Signals"
  - id: no_phone
    weight: 5
    label: "No Phone Number Listed"

# Max raw score: 110 (sum of all weights)
# Normalized score: (raw_score / max_possible_score) * 100
```

### Scoring Algorithm

```python
def compute_score(place: Place, enrichment: EnrichmentResult, rules: list[Rule]) -> ScoreResult:
    fired_rules = []
    raw_score = 0
    max_possible = sum(r.weight for r in rules if r.enabled)

    for rule in rules:
        if not rule.enabled:
            continue
        if evaluate_rule(rule, place, enrichment):
            fired_rules.append({"rule_id": rule.id, "weight": rule.weight, "label": rule.name})
            raw_score += rule.weight

    normalized = round((raw_score / max_possible) * 100) if max_possible > 0 else 0
    return ScoreResult(
        raw_score=raw_score,
        normalized_score=normalized,
        fired_rules=fired_rules,
        max_possible=max_possible,
    )
```

---

## 2.5 Rate Limiting and Retry Strategy

```python
# Google Places API limits
PLACES_TEXT_SEARCH_QPD = 1000      # Queries per day (free tier)
PLACES_DETAILS_QPD = 1000          # Queries per day (free tier)
ENRICHMENT_CONCURRENT_REQUESTS = 3 # Max parallel website HEAD requests
REQUEST_TIMEOUT_SECONDS = 5
RETRY_MAX_ATTEMPTS = 3
RETRY_BACKOFF_BASE = 2             # Exponential: 2, 4, 8 seconds

# Cache TTL
PLACE_DETAILS_CACHE_TTL_DAYS = 30
ENRICHMENT_CACHE_TTL_DAYS = 14
```

Use `tenacity` library for retry logic on all external HTTP calls.

---

## 2.6 Deployment Architecture

```
┌─────────────────────────────────────────────────────────┐
│                        CLIENT                           │
│           React + Vite SPA (Vercel)                    │
└──────────────────────┬──────────────────────────────────┘
                       │ HTTPS / JWT
┌──────────────────────▼──────────────────────────────────┐
│                   BACKEND API                           │
│         FastAPI on Railway (Gunicorn + Uvicorn)        │
│         /v1/* endpoints                                │
└──────┬───────────────────────────────┬─────────────────┘
       │ SQLAlchemy async              │ Celery tasks
┌──────▼────────────┐         ┌────────▼────────────┐
│   PostgreSQL      │         │   Redis (Upstash)   │
│   (Supabase)      │         │   Job Queue         │
└───────────────────┘         └─────────────────────┘
                                       │
                              ┌────────▼────────────┐
                              │   Celery Worker      │
                              │   (Railway worker    │
                              │    dyno)             │
                              │   - Enrichment jobs  │
                              │   - Scoring jobs     │
                              └─────────────────────┘
```

---

## 2.7 Security Considerations

- All API keys stored as environment variables, never in code or DB.
- Google API key restricted by HTTP referrer (frontend) and IP (backend).
- JWT validated on every request; user can only access their own data (Supabase RLS).
- Website enrichment respects `robots.txt`.
- No PII beyond business name, public phone, public address stored.
- CORS: `allow_origins` restricted to production frontend URL.
- Rate-limit API endpoints: 100 req/min per user via Redis counter.
- Input sanitization: Pydantic validates all incoming payloads.
- SQL injection: prevented by SQLAlchemy ORM (no raw string queries).

---

## 2.8 API-First vs Browser Automation Tradeoff

| Approach | Pros | Cons | Verdict |
|----------|------|------|---------|
| Google Places API (official) | ToS-safe, reliable, fast | Costs money beyond free tier, limited fields | **Use this for MVP** |
| Playwright scraping of Google Maps | Free, more data | Violates Google ToS, fragile, can get IP banned | **Do not use** |
| Third-party data providers (Apollo, Outscraper) | Pre-enriched data | Cost, licensing unclear, less fresh | **Consider for v2** |
| Website HEAD/GET check | Free, lightweight, no ToS issue | Limited signals | **Use this for enrichment** |

**Decision:** MVP uses Google Places API for discovery and httpx HEAD/GET for website enrichment. No browser automation against Google itself.

---

---

# DOCUMENT 3: APP FLOW

## Purpose
Define every screen, navigation path, state, and user journey so the UI can be built without UX guesswork.

---

## 3.1 Page List

| Route | Page Name | Description |
|-------|-----------|-------------|
| `/` | Landing / Login | Auth entry point |
| `/dashboard` | Dashboard | Pipeline overview, recent scans, quick stats |
| `/discover` | Discovery | Configure and run a new scan |
| `/leads` | Lead Table | All leads, filterable and sortable |
| `/leads/:id` | Lead Detail | Full detail panel (slide-over or dedicated page) |
| `/rules` | Rule Builder | Create/edit scoring rules |
| `/campaigns` | Campaigns | List and manage campaigns |
| `/campaigns/:id` | Campaign Detail | Leads inside a specific campaign |
| `/suppression` | Suppression List | View and manage suppressed businesses |
| `/exports` | Exports | Generate and download exports |
| `/settings` | Settings | Niche, city, API key, score threshold, compliance |

---

## 3.2 Navigation Structure

```
Sidebar (always visible, left rail):
├── Dashboard
├── Discover
├── Leads
├── Campaigns
├── Suppression
├── Exports
└── Settings

Top bar:
├── [User avatar + email]
└── [Log out]
```

---

## 3.3 Primary User Journey

```
1. SIGNUP/LOGIN
   └── /login → Supabase Auth → redirect to /dashboard

2. FIRST-TIME SETUP (shown once, or from Settings)
   └── /settings → Enter Google API Key → Select niche + city → Save

3. DISCOVERY
   └── /discover → Review scan config → Click "Run Scan"
              → Scan runs (progress indicator)
              → Redirect to /leads?scan_id=xxx on completion

4. LEAD REVIEW
   └── /leads → View scored list → Click lead row
            → Lead detail panel opens (slide-over)
            → Review signals + outreach draft

5. ACTION
   └── From detail panel:
       ├── [Add to Campaign] → modal → pick/create campaign
       ├── [Suppress] → adds to suppression list, removes from table
       ├── [Copy Outreach Draft] → copies to clipboard
       └── [Export] → goes to /exports

6. EXPORT
   └── /exports → Select format (CSV/JSON) → Choose filters → Download
```

---

## 3.4 Secondary User Journeys

**Rule editing:**
```
/rules → See default rules → Click rule to edit → Modify weight/threshold
       → Save → [Optional] "Re-score existing leads with new rules"
```

**Campaign management:**
```
/campaigns → Create Campaign → Name it + assign niche tag
           → From /leads, select leads → "Add to Campaign"
           → /campaigns/:id → See all leads + status column
           → Update lead status (Contacted / Responded / Closed / Dismissed)
```

**Suppression:**
```
/suppression → View list → Add manually (by name or Google Place ID)
             → Or suppress from lead detail panel
             → Suppressed places never appear in future scan results
```

---

## 3.5 UI States

### Loading States
- Discovery scan in progress: full-screen progress card with steps ("Fetching places... Enriching websites... Scoring...")
- Lead table loading: skeleton rows (10 placeholder rows with shimmer)
- Lead detail loading: shimmer card layout
- Rule save: button spinner, disabled during save

### Empty States
- Lead table (no scan run yet): centered illustration + "Run your first scan" CTA
- Lead table (scan returned 0 results): "No leads found — try broadening your niche or city"
- Campaign empty: "No leads in this campaign yet — add from the Leads table"
- Suppression empty: "No suppressed businesses yet"

### Error States
- Google API key invalid: banner error on /discover with link to settings
- Scan failed (API quota exceeded): error card with retry button + quota info
- Website enrichment failed for a lead: signal chip shows "Enrichment unavailable" in muted color
- Network error on load: "Failed to load — retry" with refresh button

---

## 3.6 Authentication Flow

```
Unauthenticated user hits any route → redirect to /login
/login → Email + password form (Supabase Auth)
       → On success: store JWT in localStorage / Supabase session
       → Redirect to /dashboard
       → If first login: trigger onboarding modal (set API key + niche)

/signup → Email + password → Supabase creates user → same flow
```

---

## 3.7 Lead Discovery Flow (Detailed)

```
/discover screen:

[Scan Configuration Card]
  ├── Niche: [Dropdown - presets from niche framework]
  ├── City/Region: [Text input - e.g. "Austin, TX"]
  ├── Keywords (optional): [Tag input]
  ├── Max results: [Slider 20–100]
  ├── Active rule set: [Dropdown]
  └── [Run Scan] button

On submit:
1. POST /v1/scans with config
2. Poll GET /v1/scans/{id} every 3 seconds
3. Show real-time step progress:
   - Step 1: Fetching places from Google Maps API [▓▓░░░░]
   - Step 2: Fetching place details [▓▓▓▓░░]
   - Step 3: Enriching websites [▓▓▓▓▓░]
   - Step 4: Scoring leads [▓▓▓▓▓▓]
4. On completion: redirect to /leads?scan_id={id}
```

---

## 3.8 Rule Builder Flow (Detailed)

```
/rules screen:

[Left panel: Rule list]
  - Each rule: name, type badge, weight pill, enabled toggle
  - [+ Add Rule] button at bottom

[Right panel: Rule editor]
  On click of rule:
  ├── Name (text)
  ├── Type (boolean / threshold / keyword / category)
  ├── Field (dropdown: website, rating, user_ratings_total, types, ...)
  ├── Operator (is_null / less_than / greater_than / contains / etc.)
  ├── Value (dynamic input based on type)
  ├── Weight (0–100 slider)
  ├── Enabled (toggle)
  └── Explanation (text area)

[Save Rule] [Delete Rule]

[Preview Score] button at page bottom:
  → Runs rule set against a sample of 5 existing leads
  → Shows before/after score comparison in modal
```

---

---

# DOCUMENT 4: UI/UX DESIGN BRIEF

## Purpose
Define the visual language, component style, and layout principles so the agent produces consistent, professional UI code from the first component.

---

## 4.1 Design Direction

**Vibe:** Clean, data-dense, professional SaaS. Not a flashy marketing site — this is a power tool. The user will spend hours in it. Prioritize clarity, scannability, and efficiency over decoration.

**Analogies (descriptive, not brand references):**
- The density and utility of a dark-mode data dashboard (think finance/dev tooling aesthetic)
- The calm professionalism of a B2B analytics product
- The clean sidebar + content layout of a modern project management app
- Signal chips styled like status badges from issue trackers

---

## 4.2 Color Palette

| Token | Value | Use |
|-------|-------|-----|
| `--bg-base` | `#0F172A` | Page background (dark slate) |
| `--bg-surface` | `#1E293B` | Cards, panels, sidebars |
| `--bg-elevated` | `#334155` | Hover states, selected rows |
| `--accent-primary` | `#6366F1` | Primary buttons, active nav, focus rings |
| `--accent-secondary` | `#818CF8` | Secondary highlights |
| `--text-primary` | `#F1F5F9` | Main text |
| `--text-secondary` | `#94A3B8` | Labels, placeholders, metadata |
| `--text-muted` | `#475569` | Disabled, hint text |
| `--signal-high` | `#F87171` | High-intent signal chips (red) |
| `--signal-medium` | `#FBBF24` | Medium signals (amber) |
| `--signal-low` | `#34D399` | Low-intent signals (green) |
| `--border` | `#1E293B` | Dividers, input borders |
| `--success` | `#22C55E` | Success states |
| `--error` | `#EF4444` | Error states |

**Dark mode: Default and only mode for MVP.** Light mode may be added in v2.

---

## 4.3 Typography

| Token | Font | Size | Weight |
|-------|------|------|--------|
| Heading XL | Inter | 28px | 700 |
| Heading L | Inter | 22px | 600 |
| Heading M | Inter | 18px | 600 |
| Body | Inter | 14px | 400 |
| Body small | Inter | 12px | 400 |
| Label | Inter | 11px | 500 (uppercase, tracked) |
| Code / ID | JetBrains Mono | 12px | 400 |
| Score badge | Inter | 20px | 700 |

Use `font-feature-settings: "tnum"` for numeric columns (score, review count) to keep them monospace-aligned.

---

## 4.4 Spacing and Layout Principles

- 8px base grid: all spacing is multiples of 8 (8, 16, 24, 32, 40, 48).
- Sidebar: 240px fixed, collapsible to 64px icon rail on small screens.
- Content area: full-width with max-w-7xl container, 32px horizontal padding.
- Cards: 16px padding, 8px border radius, 1px border with `--border` color.
- Tables: 48px row height, alternating hover highlight.
- Form inputs: 40px height, 12px horizontal padding, 6px border radius.

---

## 4.5 Component Style Guide

### Score Badge
- Circle or pill with score number (0–100).
- Color band:
  - 75–100: `--signal-high` background
  - 50–74: `--signal-medium` background
  - 0–49: `--signal-low` background
- Size: 48×48px in lead table, 64×64px in detail panel.

### Signal Chips
- Compact pill: background opacity 20%, colored border + text.
- Example: `[🔴 No Website]` `[🟡 Low Reviews]` `[🟡 No Booking Form]`
- Max 4 chips visible in table row; "+" overflow shown as `+3 more`.

### Buttons
- Primary: filled `--accent-primary`, white text, 8px radius.
- Secondary: transparent with `--accent-primary` border and text.
- Destructive: `--error` background, white text.
- Icon button: 36px square, transparent with hover state.
- Loading state: spinner replaces label, button disabled.

### Data Table
- Columns: Score | Business Name | Category | City | Signals | Website | Actions
- Sortable columns indicated by sort icon.
- Clickable row (entire row) opens detail panel.
- Checkbox column for bulk select (add to campaign / export / suppress).
- Sticky header on scroll.

### Lead Detail Panel
- Slides in from the right (400px width, full viewport height).
- Header: Business name + score badge + category.
- Sections: Overview → Signals → Website Info → Outreach Draft → Actions.
- Each section is collapsible (default open).
- Outreach draft shown in a styled code-block-like container with copy button.

### Rule Builder
- Two-column layout: rule list (left, 280px) + editor form (right, remaining).
- Rule list items: pill type badge (boolean/threshold/etc), weight chip, toggle.
- Drag-to-reorder rules (react-beautiful-dnd or @dnd-kit).

---

## 4.6 Accessibility

- Minimum contrast ratio 4.5:1 for all text (WCAG AA).
- All interactive elements keyboard-navigable with visible focus ring.
- Form inputs have associated `<label>` elements.
- Score color is never the only signal (always paired with number).
- Error messages attached to fields via `aria-describedby`.
- Loading states announced via `aria-live="polite"`.
- Table has `<caption>` and sortable column headers use `aria-sort`.

---

---

# DOCUMENT 5: BACKEND SCHEMA

## Purpose
Define the complete database schema — tables, fields, relationships, indexes, constraints, and lifecycle states — so the agent can generate migrations without guesswork.

---

## 5.1 Entity Relationship Summary

```
User ─────────────── (owns) ─────────────── RuleSet
  │                                            │
  ├── SearchSession ─────────── (generates) ── Place
  │                                            │
  ├── Campaign ────────────── (contains) ───── Lead (join table: CampaignLead)
  │                                            │
  ├── SuppressionEntry                         ├── LeadScore
  │                                            │
  ├── AuditLog                                 ├── EnrichmentResult
  │                                            │
  └── ExportJob                                └── OutreachDraft
```

---

## 5.2 Table Definitions

### users
Managed by Supabase Auth. Mirror table for app-level metadata.
```sql
CREATE TABLE users (
    id              UUID PRIMARY KEY REFERENCES auth.users(id) ON DELETE CASCADE,
    email           TEXT NOT NULL UNIQUE,
    full_name       TEXT,
    google_api_key  TEXT,                    -- encrypted at application layer
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);
```

### settings
```sql
CREATE TABLE settings (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    niche           TEXT NOT NULL DEFAULT 'restaurants',
    city            TEXT NOT NULL DEFAULT '',
    country_code    TEXT NOT NULL DEFAULT 'US',
    max_results     INT NOT NULL DEFAULT 50,
    score_threshold INT NOT NULL DEFAULT 50,    -- only show leads above this score
    export_format   TEXT NOT NULL DEFAULT 'csv', -- csv | json
    compliance_mode BOOLEAN NOT NULL DEFAULT TRUE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (user_id)
);
```

### search_sessions
One per scan run.
```sql
CREATE TABLE search_sessions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    niche           TEXT NOT NULL,
    city            TEXT NOT NULL,
    keywords        TEXT[],
    rule_set_id     UUID REFERENCES rule_sets(id),
    status          TEXT NOT NULL DEFAULT 'pending',
                    -- pending | running | enriching | scoring | completed | failed
    total_places    INT DEFAULT 0,
    enriched_count  INT DEFAULT 0,
    scored_count    INT DEFAULT 0,
    error_message   TEXT,
    started_at      TIMESTAMPTZ,
    completed_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_search_sessions_user_id ON search_sessions(user_id);
CREATE INDEX idx_search_sessions_status ON search_sessions(status);
```

### places
Raw Google Places data. One row per unique `google_place_id`.
```sql
CREATE TABLE places (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id              UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    google_place_id      TEXT NOT NULL,
    name                 TEXT NOT NULL,
    formatted_address    TEXT,
    city                 TEXT,
    country              TEXT,
    phone                TEXT,
    website              TEXT,
    rating               NUMERIC(3,1),
    user_ratings_total   INT,
    price_level          INT,
    place_types          TEXT[],
    latitude             NUMERIC(10,7),
    longitude            NUMERIC(10,7),
    google_maps_url      TEXT,
    raw_payload          JSONB,               -- full API response for future use
    fetched_at           TIMESTAMPTZ DEFAULT NOW(),
    created_at           TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (user_id, google_place_id)
);

CREATE INDEX idx_places_user_id ON places(user_id);
CREATE INDEX idx_places_google_place_id ON places(google_place_id);
CREATE INDEX idx_places_city ON places(city);
CREATE INDEX idx_places_rating ON places(rating);
CREATE INDEX idx_places_review_count ON places(user_ratings_total);
```

### enrichment_results
Website enrichment signals per place.
```sql
CREATE TABLE enrichment_results (
    id                   UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    place_id             UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    url_checked          TEXT,
    is_live              BOOLEAN,
    http_status          INT,
    has_contact_form     BOOLEAN DEFAULT FALSE,
    has_booking_link     BOOLEAN DEFAULT FALSE,
    has_phone_visible    BOOLEAN DEFAULT FALSE,
    has_cta_button       BOOLEAN DEFAULT FALSE,
    has_viewport_meta    BOOLEAN DEFAULT FALSE,       -- mobile-friendly signal
    cms_detected         TEXT,                        -- wordpress, wix, squarespace, etc.
    page_title           TEXT,
    meta_description     TEXT,
    outbound_booking_url TEXT,
    crawl_error          TEXT,
    crawled_at           TIMESTAMPTZ DEFAULT NOW(),
    created_at           TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_enrichment_place_id ON enrichment_results(place_id);
```

### rule_sets
A named collection of rules. Users can have multiple presets.
```sql
CREATE TABLE rule_sets (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    niche       TEXT NOT NULL DEFAULT 'restaurants',
    is_default  BOOLEAN DEFAULT FALSE,
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_rule_sets_user_id ON rule_sets(user_id);
```

### rules
Individual rules within a rule set.
```sql
CREATE TABLE rules (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    rule_set_id     UUID NOT NULL REFERENCES rule_sets(id) ON DELETE CASCADE,
    name            TEXT NOT NULL,
    rule_type       TEXT NOT NULL,   -- boolean | threshold | keyword | category | staleness
    field           TEXT NOT NULL,   -- e.g. "website", "rating", "user_ratings_total"
    operator        TEXT NOT NULL,   -- is_null | less_than | greater_than | contains | etc.
    value           JSONB,           -- null | number | string | array
    weight          INT NOT NULL DEFAULT 10,
    enabled         BOOLEAN DEFAULT TRUE,
    explanation     TEXT,
    sort_order      INT DEFAULT 0,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_rules_rule_set_id ON rules(rule_set_id);
```

### lead_scores
Computed score per place per rule set.
```sql
CREATE TABLE lead_scores (
    id                UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    place_id          UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    rule_set_id       UUID NOT NULL REFERENCES rule_sets(id),
    raw_score         INT NOT NULL DEFAULT 0,
    normalized_score  INT NOT NULL DEFAULT 0,   -- 0–100
    max_possible      INT NOT NULL DEFAULT 0,
    fired_rules       JSONB NOT NULL DEFAULT '[]',  -- [{rule_id, label, weight}]
    scored_at         TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (place_id, rule_set_id)
);

CREATE INDEX idx_lead_scores_normalized ON lead_scores(normalized_score DESC);
CREATE INDEX idx_lead_scores_place_id ON lead_scores(place_id);
```

### outreach_drafts
AI or template-generated outreach text per lead.
```sql
CREATE TABLE outreach_drafts (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    place_id        UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    user_id         UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    draft_text      TEXT NOT NULL,
    draft_type      TEXT NOT NULL DEFAULT 'skeleton',  -- skeleton | ai_generated
    niche           TEXT,
    is_edited       BOOLEAN DEFAULT FALSE,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_outreach_drafts_place_id ON outreach_drafts(place_id);
CREATE INDEX idx_outreach_drafts_user_id ON outreach_drafts(user_id);
```

### campaigns
```sql
CREATE TABLE campaigns (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    name        TEXT NOT NULL,
    niche       TEXT,
    city        TEXT,
    description TEXT,
    status      TEXT NOT NULL DEFAULT 'active',  -- active | paused | archived
    created_at  TIMESTAMPTZ DEFAULT NOW(),
    updated_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_campaigns_user_id ON campaigns(user_id);
```

### campaign_leads
Join table for leads in campaigns with outreach status.
```sql
CREATE TABLE campaign_leads (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    campaign_id     UUID NOT NULL REFERENCES campaigns(id) ON DELETE CASCADE,
    place_id        UUID NOT NULL REFERENCES places(id) ON DELETE CASCADE,
    status          TEXT NOT NULL DEFAULT 'new',
                    -- new | contacted | responded | closed_won | closed_lost | dismissed
    notes           TEXT,
    contacted_at    TIMESTAMPTZ,
    created_at      TIMESTAMPTZ DEFAULT NOW(),
    updated_at      TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (campaign_id, place_id)
);

CREATE INDEX idx_campaign_leads_campaign_id ON campaign_leads(campaign_id);
CREATE INDEX idx_campaign_leads_place_id ON campaign_leads(place_id);
CREATE INDEX idx_campaign_leads_status ON campaign_leads(status);
```

### suppression_entries
```sql
CREATE TABLE suppression_entries (
    id               UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id          UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    google_place_id  TEXT NOT NULL,
    reason           TEXT,            -- existing_client | not_interested | competitor | other
    created_at       TIMESTAMPTZ DEFAULT NOW(),
    UNIQUE (user_id, google_place_id)
);

CREATE INDEX idx_suppression_user_id ON suppression_entries(user_id);
```

### export_jobs
```sql
CREATE TABLE export_jobs (
    id            UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    format        TEXT NOT NULL DEFAULT 'csv',  -- csv | json
    filters       JSONB,                         -- niche, city, score_min, campaign_id
    status        TEXT NOT NULL DEFAULT 'pending',
                  -- pending | processing | ready | failed
    file_path     TEXT,                          -- Supabase Storage path
    row_count     INT,
    created_at    TIMESTAMPTZ DEFAULT NOW(),
    completed_at  TIMESTAMPTZ
);
```

### audit_logs
```sql
CREATE TABLE audit_logs (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    action      TEXT NOT NULL,      -- scan_started | lead_suppressed | rule_updated | export_created | etc.
    entity_type TEXT,               -- place | campaign | rule_set | etc.
    entity_id   UUID,
    metadata    JSONB,
    ip_address  TEXT,
    created_at  TIMESTAMPTZ DEFAULT NOW()
);

CREATE INDEX idx_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX idx_audit_logs_created_at ON audit_logs(created_at DESC);
```

---

## 5.3 Lifecycle States

| Entity | States |
|--------|--------|
| SearchSession | pending → running → enriching → scoring → completed / failed |
| CampaignLead | new → contacted → responded → closed_won / closed_lost / dismissed |
| Campaign | active → paused → archived |
| ExportJob | pending → processing → ready / failed |

---

## 5.4 Data Minimization Rules

- Do not store raw HTML of enriched websites.
- Do not store Google Places API key in DB (only in env vars; user key encrypted in `settings`).
- `raw_payload` in `places` is JSONB for debugging only; strip before v2 production.
- Suppress all `places` rows if user requests account deletion.
- No personal consumer data is stored (only publicly available business data).

---

---

# DOCUMENT 6: IMPLEMENTATION PLAN

## Purpose
Define the exact build sequence, milestone checkpoints, dependencies, and 7-day solo-developer action plan so the Antigravity agent executes in the right order.

---

## 6.1 Build Principles

1. **Backend first, then UI.** Build and verify the data pipeline before touching React.
2. **Fake it to test it.** Use mock data for UI development before backend is ready.
3. **Gate progression.** Do not move to Phase 2 until Phase 1 checklist passes.
4. **One endpoint at a time.** Build endpoint → write test → integrate in UI → verify.
5. **Config-driven from day 1.** No hardcoded niches, cities, or rules.

---

## 6.2 Folder Structure

```
leadmap/
├── frontend/                    # Vite + React + TypeScript
│   ├── src/
│   │   ├── api/                 # TanStack Query hooks + API client
│   │   ├── components/          # Shared UI components
│   │   │   ├── ui/              # shadcn/ui base components
│   │   │   ├── leads/           # Lead table, detail panel, score badge
│   │   │   ├── rules/           # Rule builder components
│   │   │   └── campaigns/       # Campaign management UI
│   │   ├── pages/               # Route-level page components
│   │   ├── stores/              # Zustand state stores
│   │   ├── types/               # TypeScript types (mirrors backend Pydantic models)
│   │   └── lib/                 # Utilities, formatters, constants
│   ├── index.html
│   └── vite.config.ts
│
├── backend/                     # FastAPI + Python
│   ├── app/
│   │   ├── api/
│   │   │   └── v1/              # All route modules
│   │   │       ├── scans.py
│   │   │       ├── leads.py
│   │   │       ├── rules.py
│   │   │       ├── campaigns.py
│   │   │       ├── suppression.py
│   │   │       ├── exports.py
│   │   │       └── settings.py
│   │   ├── core/
│   │   │   ├── config.py        # Pydantic settings from env
│   │   │   ├── database.py      # SQLAlchemy async engine
│   │   │   ├── auth.py          # JWT verification
│   │   │   └── logging.py       # structlog setup
│   │   ├── models/              # SQLAlchemy ORM models
│   │   ├── schemas/             # Pydantic v2 schemas (request/response)
│   │   ├── services/
│   │   │   ├── places_api.py    # Google Places API client
│   │   │   ├── enrichment.py    # Website HEAD/GET checker
│   │   │   ├── scoring.py       # Rule engine
│   │   │   ├── outreach.py      # Draft generator
│   │   │   └── export.py        # CSV/JSON builder
│   │   ├── tasks/               # Celery tasks
│   │   │   ├── scan_task.py
│   │   │   └── enrich_task.py
│   │   └── main.py              # FastAPI app factory
│   ├── alembic/                 # DB migrations
│   ├── tests/
│   └── requirements.txt
│
└── docs/                        # This file + API docs
```

---

## 6.3 Phase Breakdown

### PHASE 1: Foundation (Days 1–2)
**Goal:** Running backend + DB + auth + basic UI shell.

- [ ] Initialize monorepo: `frontend/` + `backend/` folders.
- [ ] Backend: FastAPI app factory, CORS, health endpoint `GET /health`.
- [ ] Backend: Supabase PostgreSQL connection, SQLAlchemy async engine.
- [ ] Backend: Alembic migrations for `users`, `settings`, `search_sessions`, `places`.
- [ ] Backend: JWT auth middleware (verify Supabase JWT).
- [ ] Backend: `GET/PATCH /v1/settings` endpoints.
- [ ] Frontend: Vite + React + TypeScript + Tailwind + shadcn/ui scaffold.
- [ ] Frontend: React Router setup, all page routes defined (with placeholder content).
- [ ] Frontend: Supabase Auth: login/signup page, JWT handling, protected routes.
- [ ] Frontend: Sidebar navigation shell (all links, active state).
- [ ] Frontend: Settings page (API key + niche + city inputs, save to backend).

**Gate: Phase 1 → Phase 2 checks:**
- [ ] `GET /health` returns 200.
- [ ] Can sign up, log in, see dashboard with sidebar.
- [ ] Settings save and reload correctly.
- [ ] DB migrations run cleanly on fresh Supabase instance.

---

### PHASE 2: Core Pipeline (Days 3–5)
**Goal:** End-to-end scan → score → lead table working.

- [ ] Backend: Google Places API client (`places_api.py`) with Text Search + Details.
- [ ] Backend: `POST /v1/scans` endpoint — validates config, creates session, enqueues Celery task.
- [ ] Backend: Celery scan task — fetches places, stores in DB, updates session status.
- [ ] Backend: Website enrichment service (`enrichment.py`) with HEAD + GET + signal extraction.
- [ ] Backend: Celery enrich task — runs per place, stores `EnrichmentResult`.
- [ ] Backend: Rule engine (`scoring.py`) — evaluates all enabled rules, produces `LeadScore`.
- [ ] Backend: `GET /v1/scans/{id}` — returns status + progress counts.
- [ ] Backend: `GET /v1/leads` — paginated, filtered, sorted lead list with scores.
- [ ] Backend: `GET /v1/leads/{id}` — full lead detail including enrichment + score breakdown.
- [ ] Backend: Default rule set + default rules seeded on first user signup.
- [ ] Frontend: Discovery page — scan config form + submit.
- [ ] Frontend: Scan progress polling + step indicator.
- [ ] Frontend: Lead table — columns, score badges, signal chips, sort/filter.
- [ ] Frontend: Lead detail slide-over panel — all sections.

**Gate: Phase 2 → Phase 3 checks:**
- [ ] Full scan completes end-to-end for 20+ leads in < 3 minutes.
- [ ] Score badges render correctly (color-coded by score band).
- [ ] Signal chips show fired rules with correct labels.
- [ ] Lead detail panel shows all fields and enrichment results.

---

### PHASE 3: Actions + Polish (Days 6–7)
**Goal:** Campaigns, suppression, export, outreach draft, rule builder working.

- [ ] Backend: `GET/POST/PATCH/DELETE /v1/rule-sets` and `/v1/rule-sets/{id}/rules`.
- [ ] Backend: `POST /v1/rule-sets/{id}/preview` — re-score sample leads with new rules.
- [ ] Backend: `GET/POST/DELETE /v1/suppression` endpoints.
- [ ] Backend: Suppression filter applied to all lead queries (suppress matching `google_place_id`).
- [ ] Backend: `GET/POST /v1/campaigns` + `GET/POST /v1/campaigns/{id}/leads`.
- [ ] Backend: `PATCH /v1/leads/{id}/status` — update campaign lead status.
- [ ] Backend: `POST /v1/leads/{id}/outreach-draft` — generate skeleton text.
- [ ] Backend: `POST /v1/exports` + download endpoint — CSV/JSON generation.
- [ ] Backend: Audit log writes for key actions.
- [ ] Frontend: Rule builder page — full CRUD, weight sliders, preview modal.
- [ ] Frontend: Campaigns page + campaign detail page.
- [ ] Frontend: Suppression list page.
- [ ] Frontend: Outreach draft section in lead detail panel (with copy button).
- [ ] Frontend: Export page with format/filter options + download.
- [ ] Frontend: Dashboard page — scan count, lead count, top leads, recent campaigns.

**Gate: Phase 3 completion checks:**
- [ ] Rule edit + preview works end-to-end.
- [ ] Lead can be suppressed and disappears from future scan results.
- [ ] Lead can be added to campaign and status updated.
- [ ] CSV export downloads with all expected columns.
- [ ] Outreach draft generated and copyable.

---

## 6.4 Outreach Draft Generator Logic

For MVP, outreach drafts are generated from a template engine (no AI API call required):

```python
OUTREACH_TEMPLATES = {
    "no_website": "Hi {name}, I noticed {business_name} doesn't have a website yet — "
                  "a lot of {niche}s in {city} are missing out on new customers because of this. "
                  "I build fast, modern sites that help local businesses get found. "
                  "Would a quick 15-minute call be worth it? — {sender_name}",

    "poor_online_presence": "Hi {name}, I came across {business_name} on Google Maps "
                            "and noticed your online presence has some room to grow. "
                            "I specialize in helping {niche}s in {city} get more bookings "
                            "through a better website. Happy to show you what I've built for similar businesses.",
}

def generate_draft(place: Place, score: LeadScore, settings: Settings) -> str:
    top_signal = score.fired_rules[0]["rule_id"] if score.fired_rules else "poor_online_presence"
    template_key = top_signal if top_signal in OUTREACH_TEMPLATES else "poor_online_presence"
    return OUTREACH_TEMPLATES[template_key].format(
        name="there",
        business_name=place.name,
        niche=settings.niche,
        city=place.city or settings.city,
        sender_name="[Your Name]",
    )
```

---

## 6.5 Testing Plan

| Layer | Tool | What to test |
|-------|------|-------------|
| Backend unit | pytest | Rule engine logic, scoring math, enrichment signal detection |
| Backend integration | pytest + HTTPX AsyncClient | All API endpoints with fake DB fixtures |
| Frontend component | Vitest + React Testing Library | Score badge colors, lead table rendering, filter behavior |
| Frontend e2e | Playwright (post-MVP) | Full scan → lead → export journey |
| Manual smoke | Browser | Every page at least once before each phase gate |

**Minimum test coverage for MVP:** 80% on `scoring.py`, 80% on `enrichment.py`. All other modules smoke-tested.

---

## 6.6 Deployment Plan

**Backend deploy to Railway:**
```bash
# railway.toml
[build]
builder = "nixpacks"
buildCommand = "pip install -r requirements.txt"

[deploy]
startCommand = "gunicorn app.main:app -w 2 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:$PORT"
```

**Frontend deploy to Vercel:**
```bash
vercel --prod
# Set env vars: VITE_SUPABASE_URL, VITE_SUPABASE_ANON_KEY, VITE_API_BASE_URL
```

**Environment Variables Required:**
```
# Backend
DATABASE_URL=postgresql+asyncpg://...
SUPABASE_JWT_SECRET=...
REDIS_URL=redis://...
ENCRYPTION_KEY=...   # For encrypting user Google API keys

# Frontend
VITE_SUPABASE_URL=...
VITE_SUPABASE_ANON_KEY=...
VITE_API_BASE_URL=https://api.leadmap.app
```

---

---

# FINAL SECTION: MVP BUILD STRATEGY + PRE-CODE CHECKLIST

## A. MVP Build Strategy

The fastest path to a usable LeadMap v1 is:

1. **Bootstrap auth + settings first** — nothing else works without a logged-in user and a Google API key.
2. **Build the scan pipeline before the UI** — the backend pipeline is the core value; the UI is a display layer on top.
3. **Seed realistic mock data** — build the entire frontend against static fixture JSON before connecting to live API. This decouples UI development from backend delays.
4. **Hard-code the first niche** (Restaurants) in the first scan — validate the full pipeline before making it configurable.
5. **Rule engine must be testable standalone** — `scoring.py` should work with plain dicts, not ORM objects. Write tests first.
6. **Export before campaign tracking** — export is higher user value for solo dev than campaign UI.

---

## B. Recommended 7-Day Solo-Developer Action Plan

| Day | Focus | Deliverable |
|-----|-------|-------------|
| **Day 1** | Backend foundation | FastAPI app + DB connection + auth middleware + settings endpoints |
| **Day 1** | Frontend shell | Vite scaffold + routing + auth pages + sidebar |
| **Day 2** | Settings + first DB data | Settings CRUD working; first migration; login-to-dashboard flow works |
| **Day 3** | Places API + scan task | Google Places client + scan Celery task + session status endpoint |
| **Day 3** | Enrichment service | Website HEAD/GET checker + signal extraction; enrich task |
| **Day 4** | Scoring engine | Rule engine + default rule set seed + `lead_scores` table populated |
| **Day 4** | Lead endpoints | `GET /v1/leads` paginated + `GET /v1/leads/{id}` |
| **Day 5** | Lead table UI | Discovery page + scan progress + lead table with badges and chips |
| **Day 5** | Lead detail panel | Slide-over with score breakdown + enrichment signals |
| **Day 6** | Rule builder + actions | Rule CRUD UI + suppression + campaign endpoints + basic campaign UI |
| **Day 6** | Outreach draft | Draft generator template engine + copy-to-clipboard in detail panel |
| **Day 7** | Export + polish | CSV export + dashboard page + error states + empty states + deploy |

---

## C. Configuration Fields to Define Before Coding Starts

The following values must be resolved by the developer before the first line of code is written. They drive the rule engine, API behavior, and UI defaults.

```yaml
pre_code_config:

  # NICHE
  niche: "restaurants"               # From niche framework presets
  niche_keywords: ["restaurant", "cafe", "diner", "bistro", "eatery"]
  niche_excluded_types: ["hotel", "grocery_store"]

  # GEOGRAPHY
  city: "Austin, TX"                 # Target city for MVP
  country_code: "US"

  # SCORING THRESHOLDS
  score_display_minimum: 40          # Don't show leads below this score
  high_intent_score_threshold: 70    # Mark as "high intent" above this
  max_results_per_scan: 60           # Google Places limit (3 pages × 20)

  # RULE WEIGHTS (can be changed in UI later)
  rule_weights:
    no_website: 40
    low_review_count: 20
    low_rating: 15
    category_match: 10
    no_booking_form: 10
    outdated_site: 10
    no_phone: 5

  # OUTREACH TONE
  outreach_tone: "friendly_professional"   # friendly_professional | direct | consultative
  sender_name: "[Your Name]"               # Used in draft templates

  # EXPORT FORMAT
  default_export_format: "csv"
  export_columns:
    - business_name
    - city
    - phone
    - website
    - score
    - fired_rules
    - google_maps_url

  # COMPLIANCE SETTINGS
  respect_robots_txt: true
  max_crawl_size_kb: 200
  cache_places_days: 30
  cache_enrichment_days: 14
  store_raw_html: false
  data_retention_days: 365
  allow_data_deletion_on_request: true

  # API LIMITS
  google_places_daily_budget_usd: 5.00    # Alert if estimated cost exceeds this
  enrichment_concurrent_requests: 3
  request_timeout_seconds: 5
```

> **AGENT INSTRUCTION:** Store these values in `backend/app/core/config.py` as a Pydantic `Settings` class loaded from environment variables and `.env` file. Surface editable fields in the UI via the Settings page. Treat `google_api_key` as a secret — encrypt before DB storage, never log.

---

*End of LEADMAP Foundation Documents v1.0*
*Ready for Antigravity agent execution — begin with Document 6, Phase 1.*

---

# DOCUMENT 7: AS-BUILT MASTER REFERENCE GUIDE (CURRENT STATE)

> Version: v1.3-polished (July 1, 2026, 09:53)
> Status: PRODUCTION-READY DEMO — All features implemented, UI polished, roadmap saved
> AI Agent: Antigravity (Frontend/Backend Implementation)
> User Role: Solo freelance web developer / small agency owner (CTO)
> Kimi Role: CTO/Senior Engineering Manager

---

## 1. PROJECT IDENTITY

**LeadMap** is a B2B sales intelligence SaaS platform for freelancers and small agencies.

**Mental model:** *"I run a scan, I get a ranked hit list, I send the emails."*

**Core flow:**
1. Scan any city for businesses in a niche (restaurants, roofers, dentists, etc.)
2. Score leads based on pain-point signals: No Website (40pts), Low Rating (25pts), Low Reviews (22pts), No Contact Form (13pts)
3. Enrich with contact data, social presence, and tech stack
4. Generate AI-powered cold outreach email drafts
5. Export leads as CSV
6. Suppress irrelevant leads

**Live URLs:**
- Frontend: `https://leadmap-seven.vercel.app`
- Backend: `https://leadmap-66lt.onrender.com`
- Health: `https://leadmap-66lt.onrender.com/health` → `{"status":"ok"}`

---

## 2. APPROVED DESIGN SYSTEM (BRUTALIST WHITE THEME)

**CRITICAL: Dark theme (#0D1117, DM Sans, JetBrains Mono) is REJECTED. Never use it.**

### 2.1 Color Tokens

| Token | Hex | Usage |
|-------|-----|-------|
| `--white` | `#FFFFFF` | Page background, card fills |
| `--black` | `#0A0A0A` | Text, borders, nav background |
| `--red` | `#E84040` | Primary CTA, active nav, KPI accent, alerts |
| `--red-dim` | `rgba(232, 64, 64, 0.12)` | Red tint backgrounds |
| `--gold` | `#F5B000` | Footer CTAs, score badges, signals, progress bars |
| `--gold-dim` | `rgba(245, 176, 0, 0.12)` | Gold tint backgrounds |
| `--green` | `#22C55E` | Success KPIs, "ONLINE" status, complete states |
| `--green-dim` | `rgba(34, 197, 94, 0.12)` | Green tint backgrounds |
| `--gray-light` | `#F4F4F4` | Table row alternates, input backgrounds, hover |
| `--gray-mid` | `#8B8B8B` | Metadata, placeholder text, secondary labels |
| `--gray-dark` | `#2A2A2A` | Status panel backgrounds |

### 2.2 Typography

| Role | Font | Weight | Usage |
|------|------|--------|-------|
| Display / Headings | Barlow Condensed | ExtraBold (800), Bold (700) | Page titles, nav logo, KPI numbers |
| Labels / UI | Space Grotesk | Medium (500) | Buttons, nav items, uppercase labels |
| Body / Data | Inter | Regular (400), Medium (500) | Body text, descriptions, table cells |

### 2.3 Borders & Radius

- **Signature border:** `2px solid #0A0A0A` — thick, brutalist, everywhere
- **Card borders:** `2px solid #0A0A0A`, `border-radius: 0px`
- **Button borders:** `2px solid #0A0A0A`, `border-radius: 0px` (primary), `9999px` (pills only)
- **Focus rings:** `2px solid #E84040`, `outline-offset: 2px`
- **Hover shadows:** `box-shadow: 4px 4px 0 var(--black)` (brutalist offset)

### 2.4 DARK THEME FORBIDDEN LIST

These must NEVER appear:
- `#0D1117`, `#161B22`, `#21262D` (dark navy surfaces)
- `#E8A020` (dark theme gold accent)
- `#8B949E` (dark theme secondary text)
- `DM Sans`, `JetBrains Mono` (dark theme fonts)

**Verification command:**
```bash
grep -r "#0D1117\|#161B22\|#21262D\|#E8A020\|#8B949E\|DM Sans\|JetBrains Mono" src/ || echo "No dark theme found"
```

---

## 3. TECH STACK & INFRASTRUCTURE

| Layer | Technology | Status |
|-------|-----------|--------|
| Frontend | React 18 + Vite | ✅ Complete |
| Styling | Tailwind CSS (custom brutalist theme) | ✅ Complete |
| State Management | TanStack Query (React Query) + ToastContext | ✅ Complete |
| Auth | Supabase Auth (JWT-based) | ✅ Complete |
| Routing | React Router v6 | ✅ Complete (11 routes) |
| Charts | Recharts | ✅ Complete |
| Icons | Lucide React | ✅ Complete |
| Backend | FastAPI (Python) + Celery | ✅ Live on Render |
| Database | PostgreSQL (Render) | ⚠️ Provisioned, tables not migrated |
| Cache/Queue | Redis (Railway, shared) | ✅ Working |
| Hosting (Frontend) | Vercel | ✅ Live |
| Hosting (Backend) | Render | ✅ Live |
| CI/CD | GitHub → Vercel auto-deploy | ✅ Working |

### 3.1 Repository

- **Primary Repo:** `https://github.com/abdulmueezdev/leadmap`
- **Branch:** `main`
- **Abandoned:** `leadmap-frontend` (DO NOT USE)

**CRITICAL:** Vite React files MUST be at repository ROOT. Backend stays in `backend/` subdirectory.

### 3.2 Vercel Config

- **Project:** `leadmap-seven`
- **Framework Preset:** Vite
- **Root Directory:** `/`
- **Build Command:** `npm run build`
- **Output Directory:** `dist`

**Environment Variables (Vercel):**
```
VITE_API_URL=https://leadmap-66lt.onrender.com
VITE_SUPABASE_URL=https://xxxx.supabase.co
VITE_SUPABASE_ANON_KEY=your-anon-key
```

### 3.3 Render Config

- **Web Service:** `leadmap-66lt`
- **Runtime:** Python 3.11 (pinned via `backend/runtime.txt`)
- **Root Directory:** `backend`
- **Build Command:** `pip install -r requirements.txt`
- **Start Command:** `uvicorn app.main:app --host 0.0.0.0 --port $PORT`

**Environment Variables (Render):**
```
DATABASE_URL=postgresql+asyncpg://<user>:<password>@<host>:<port>/<dbname>
REDIS_URL=redis://default:<password>@<host>.railway.app:<port>
SUPABASE_URL=https://xxxx.supabase.co
SUPABASE_ANON_KEY=your-anon-key
SUPABASE_JWT_SECRET=your-jwt-secret
ENCRYPTION_KEY=5c8e4d6d6f324511fb047bbe628c79aa1cedcf1043926d5c43ecc3a0afa824f1
CORS_ORIGINS=https://leadmap-seven.vercel.app
GOOGLE_PLACES_API_KEY=AIzaSyAalStUAJpLJhlreuUQMN_90cy6z_h3A9c
OPENAI_API_KEY=(not set)
MOCK_DATA_MODE=true
ENVIRONMENT=production
PORT=10000
```

**CRITICAL:** `MOCK_DATA_MODE=true` — no billing required. Set to `false` only when ready to pay for Google API usage.

---

## 4. APPLICATION ARCHITECTURE

### 4.1 Route Structure

| Route | Page | Status |
|-------|------|--------|
| `/login` | LoginPage | ✅ Bento-grid brutalist auth |
| `/` | DashboardPage | ✅ KPIs, charts, analytics |
| `/discover` | DiscoverPage | ✅ Scan input, progress, results |
| `/leads` | LeadsPage | ✅ Filterable data table (12 rows) |
| `/leads/:id` | LeadDetailPage | ✅ Two-column intelligence layout |
| `/rules` | RulesPage | ✅ Scoring engine + Simple Mode + Roadmap |
| `/suppression` | SuppressionPage | ✅ Reactive exclusion management |
| `/exports` | ExportsPage | ✅ CSV export request, filter, download |
| `/settings` | SettingsPage | ✅ Account, defaults, outreach, danger zone |
| `/reset-password` | ResetPasswordPage | ✅ Supabase password reset |
| `/update-password` | UpdatePasswordPage | ✅ Supabase password update |

### 4.2 Component Hierarchy

```
App.jsx (wrapped in ErrorBoundary)
├── AuthGuard
│   ├── AppLayout
│   │   ├── Sidebar (desktop, 150px black) / BottomNav (mobile, <768px)
│   │   ├── TopBar (search, notifications, profile, demo badge)
│   │   └── Main Content Area
│   │       ├── [Route-specific page]
│   │       └── ToastContainer (stacked toasts)
│   └── LoginPage (unauthenticated, bento-grid)
```

### 4.3 Key Shared Components

| Component | Location | Purpose |
|-----------|----------|---------|
| `Sidebar.jsx` | `src/components/layout/` | Desktop nav, active state (red left border) |
| `BottomNav.jsx` | `src/components/layout/` | Mobile nav (<768px), 5 items, gold active |
| `TopBar.jsx` | `src/components/layout/` | Search, icons, profile, demo badge |
| `AppLayout.jsx` | `src/components/layout/` | Sidebar/BottomNav + outlet wrapper |
| `AuthGuard.jsx` | `src/components/layout/` | Checks auth, redirects to /login |
| `ErrorBoundary.jsx` | `src/components/` | Catches crashes, brutalist fallback UI |
| `KPICard.jsx` | `src/components/ui/` | 4 variants: default, red, red-accent, green |
| `DataTable.jsx` | `src/components/ui/` | Reusable table with sorting, selection |
| `ScoreBadge.jsx` | `src/components/ui/` | Square badge, pulse animation for ≥75 |
| `SignalChip.jsx` | `src/components/ui/` | Amber warning triangle + label, max 3 + overflow |
| `SkeletonRow.jsx` | `src/components/ui/` | Brutalist shimmer loading state |
| `EmptyState.jsx` | `src/components/ui/` | Icon + heading + CTA for empty views |
| `Modal.jsx` | `src/components/ui/` | Confirmation dialogs |
| `Toast.jsx` | `src/components/ui/` | Stacked success/error/warning notifications |
| `Button.jsx` | `src/components/ui/` | Primary (red), secondary (outline), ghost, icon |
| `Input.jsx` | `src/components/ui/` | Thick black border, no radius, Space Grotesk |
| `ProgressBar.jsx` | `src/components/ui/` | Red active, green complete, gray queued |
| `EmailVelocityChart.jsx` | `src/components/charts/` | AreaChart with gradient fill, green dots |
| `ConversionMassChart.jsx` | `src/components/charts/` | Vertical BarChart, correct colors |

---

## 5. DATA FLOW & STATE MANAGEMENT

### 5.1 TanStack Query Pattern

```javascript
const useFeature = (filters) => {
  return useQuery({
    queryKey: ['feature', filters],
    queryFn: async () => {
      const res = await api.get('/api/feature');
      return res.data;
    },
    staleTime: 60 * 1000,
  });
};
```

### 5.2 ToastContext Pattern

```javascript
// Global toast stack managed via React Context
const { showToast } = useToast();
showToast({ title: 'Export Ready', message: '12 leads downloaded', type: 'success' });
```

### 5.3 Mock Data (Current — Synced Frontend + Backend)

| Hook | Data | Records |
|------|------|---------|
| `useDashboard` | `MOCK_STATS`, `MOCK_VELOCITY`, `MOCK_CONVERSION` | 4 KPIs, 30 days, 4 categories |
| `useLeads` | `MOCK_LEADS_DATA` | 12 leads across 8 cities |
| `useRules` | `MOCK_RULES_DATA` | 4 rules (No Website=40, Low Rating=25, Low Reviews=22, No Contact Form=13) |
| `useSuppression` | `MOCK_SUPPRESSION_DATA` | 3 records (reactive) |
| `useExports` | `MOCK_EXPORTS_DATA` | 6 jobs (reactive) |
| `useSettings` | `MOCK_SETTINGS_DATA` | Account, Scan Defaults, Outreach |

### 5.4 Auth Flow (Real Supabase)

1. User visits `/login` → bento-grid login page
2. Enters email/password, clicks "ENTER"
3. Supabase auth validates → JWT stored
4. Navigate to `/` → AuthGuard checks session → renders dashboard
5. Sign Out: `supabase.auth.signOut()` → redirect to `/login`
6. Forgot Password: `/login` → `/reset-password` → Supabase sends email
7. Update Password: `/update-password` → new password form

---

## 6. SCORING RULES EXPLANATION

**Point-Based Scoring:**

| Signal | Points | Why |
|--------|--------|-----|
| No Website | 40 pts | Biggest opportunity — zero online presence |
| Low Rating (< 4.0) | 25 pts | Reputation problem — you can help improve it |
| Low Reviews (< 20) | 22 pts | Low social proof — you can help generate more |
| No Contact Form | 13 pts | Minor — they have a website but no easy way to reach them |

**Lead Score = 87** means: "This business has multiple problems — high priority prospect."

**Simple Mode:** Shows only signal name + description + ON/OFF toggle. Hides point weights and sliders. Points still work in background.

---

## 7. SUPPRESSION LIST EXPLANATION

**Purpose:** Exclude businesses from all future scans and reports.

**Why use it?**
- Already contacted and they said "no" → suppress
- Competitor, not prospect → suppress
- Already a client → suppress

**How it works:**
- Leads table: click ••• → "Suppress Lead" → moves to Suppression List
- Suppression List: click "UN-SUPPRESS" → returns to Leads
- "CLEAR ALL" → removes all at once

**Current state:** Reactive — backend modifies mock state, React Query invalidates cache, UI updates instantly with fade animation.

---

## 8. EXPORT FUNCTIONALITY

**Request Export:**
1. Select score filter (All / High / Medium / Low / None)
2. Select scan filter (All / specific scan)
3. Check "Include AI Email Drafts" (optional)
4. Click REQUEST EXPORT
5. CSV auto-downloads
6. New READY row appears in history

**CSV Format:**
```
Business Name,City,Rating,Reviews,Lead Score,Signals,Phone,Email,Website,Address,Has Website,Has Contact Form
```

**Download:** Click ↓ DOWNLOAD on any READY export to re-download.

---

## 9. WORK HISTORY (All Phases Complete)

### Phase 1: UI Build
- All 9 pages built with brutalist white theme
- Shared components extracted and tested
- Mock auth flow implemented

### Phase 2: Interactive Features Fix
- USE MOCK DATA button wired
- Search bar with debounce (300ms)
- Filter dropdowns (Score, Signal, Scan)
- Business name links to Lead Detail
- Dashboard date filter updates charts
- UN-SUPPRESS and CLEAR ALL reactive
- Rules sliders update live + Simple Mode toggle

### Phase 3: Backend Deployment
- Moved from Railway to Render
- Python 3.11 pinned (asyncpg compatibility)
- CORS fixed for Vercel frontend
- Redis connected from Railway
- Health endpoint responding
- Google Places API (New) integrated (ready for real mode)

### Phase 4: Mock Data Expansion + Reactivity
- Backend stats endpoint returns complete data (8 fields)
- 12 leads across 8 cities deployed
- 6 exports, 3 suppressions deployed
- Suppression/Exports reactive state working
- Backend modifies mock arrays in memory on DELETE/POST

### Phase 5: CSV Export + UI Polish
- CSV generation and browser download implemented
- Export filtering by score and scan
- Mobile bottom navigation (<768px)
- Error boundaries with brutalist fallback
- Forgot/reset/update password flows
- Loading skeletons on all data views
- Empty states on all tables
- Toast stack with auto-dismiss
- Hover effects and focus rings
- Roadmap section in Rules page (Phases 3-5)

---

## 10. ROADMAP / FUTURE FEATURES (Saved in Rules Page)

These are documented in the app but NOT implemented:

| Phase | Feature | Why Deferred |
|-------|---------|-------------|
| **PHASE 3** | Real-time Google Places API data | Requires billing setup |
| **PHASE 3** | Database persistence — save scans permanently | PostgreSQL tables not migrated |
| **PHASE 4** | Email enrichment via Hunter.io / Clearbit | Requires third-party API key + billing |
| **PHASE 4** | Stripe subscriptions — monetize the platform | Requires business setup |
| **PHASE 5** | AI-powered email personalization with OpenAI | Requires OpenAI API key + billing |

**When to implement:**
- **Phase 3:** When you have $10-20/month for Google API + database hosting
- **Phase 4:** When you have paying users or are ready to pitch investors
- **Phase 5:** When you want to differentiate from competitors

---

## 11. TESTING CHECKLIST (All Verified Working)

### Authentication
| # | Test | Status |
|---|------|--------|
| 1 | Sign up | ✅ |
| 2 | Log in | ✅ |
| 3 | Forgot password | ✅ |
| 4 | Reset password | ✅ |
| 5 | Log out | ✅ |

### Dashboard
| # | Test | Status |
|---|------|--------|
| 6 | KPIs render with numbers | ✅ |
| 7 | Charts render | ✅ |
| 8 | Date filter updates charts | ✅ |
| 9 | Responsive layout | ✅ |

### Discover
| # | Test | Status |
|---|------|--------|
| 10 | Mock scan completes | ✅ |
| 11 | View leads navigates correctly | ✅ |

### Leads
| # | Test | Status |
|---|------|--------|
| 12 | Table renders 12 rows | ✅ |
| 13 | Search filters correctly | ✅ |
| 14 | Score filter works | ✅ |
| 15 | Signal filter works | ✅ |
| 16 | Combined filters work | ✅ |
| 17 | Business links work | ✅ |
| 18 | Mobile responsive | ✅ |

### Lead Detail
| # | Test | Status |
|---|------|--------|
| 19 | Page loads with data | ✅ |
| 20 | Scoring breakdown visible | ✅ |
| 21 | AI draft generates | ✅ |
| 22 | Copy email works | ✅ |
| 23 | Suppress lead works | ✅ |

### Rules
| # | Test | Status |
|---|------|--------|
| 24 | Simple mode default | ✅ |
| 25 | Advanced mode works | ✅ |
| 26 | Save rules works | ✅ |
| 27 | Roadmap section visible | ✅ |

### Suppression
| # | Test | Status |
|---|------|--------|
| 28 | Table renders 3 rows | ✅ |
| 29 | Un-suppress reactive | ✅ |
| 30 | Clear all works | ✅ |

### Exports
| # | Test | Status |
|---|------|--------|
| 31 | Table renders 6 rows | ✅ |
| 32 | Request export downloads CSV | ✅ |
| 33 | Filtered export works | ✅ |
| 34 | Re-download works | ✅ |
| 35 | CSV content correct | ✅ |

### Settings
| # | Test | Status |
|---|------|--------|
| 36 | Page loads | ✅ |
| 37 | No freeze | ✅ |

### Mobile
| # | Test | Status |
|---|------|--------|
| 38 | Bottom nav visible | ✅ |
| 39 | Nav works | ✅ |
| 40 | Content readable | ✅ |

### Console
| # | Test | Status |
|---|------|--------|
| 41 | No errors | ✅ |
| 42 | No warnings | ✅ |

---

## 12. ENVIRONMENT VARIABLES REFERENCE

### Vercel (Frontend)

| Variable | Value | Status |
|----------|-------|--------|
| `VITE_API_URL` | `https://leadmap-66lt.onrender.com` | ✅ |
| `VITE_SUPABASE_URL` | Your Supabase URL | ✅ |
| `VITE_SUPABASE_ANON_KEY` | Your Supabase anon key | ✅ |

### Render (Backend)

| Variable | Value | Status |
|----------|-------|--------|
| `DATABASE_URL` | `postgresql+asyncpg://...` | ✅ |
| `REDIS_URL` | Railway Redis URL | ✅ |
| `SUPABASE_URL` | Same as Vercel | ✅ |
| `SUPABASE_ANON_KEY` | Same as Vercel | ✅ |
| `SUPABASE_JWT_SECRET` | From Supabase Settings → API | ✅ |
| `ENCRYPTION_KEY` | `5c8e4d6d6f324511fb047bbe628c79aa1cedcf1043926d5c43ecc3a0afa824f1` | ✅ |
| `CORS_ORIGINS` | `https://leadmap-seven.vercel.app` | ✅ |
| `GOOGLE_PLACES_API_KEY` | `AIzaSyAalStUAJpLJhlreuUQMN_90cy6z_h3A9c` | ✅ |
| `OPENAI_API_KEY` | (not set) | ⏳ Future |
| `MOCK_DATA_MODE` | `true` | ⚠️ Set `false` for real API (requires billing) |
| `ENVIRONMENT` | `production` | ✅ |

---

## 13. HOW TO ENABLE REAL GOOGLE PLACES API (When Ready)

**Prerequisites:**
- Google Cloud billing enabled
- Places API (New) enabled in Google Cloud Console
- $10-20/month budget for API usage

**Steps:**
1. Google Cloud Console → Enable "Places API (New)"
2. Add payment method
3. Render Dashboard → `leadmap-api` → Environment
4. Change `MOCK_DATA_MODE` from `true` to `false`
5. Save → redeploy
6. Test: `/discover` → "restaurants" + "Lahore" → START SCAN
7. Monitor usage: [Google Cloud Console → Billing](https://console.cloud.google.com/billing)

**Cost estimate:**
- ~$0.02-0.05 per scan
- 100 scans/month = ~$2-5
- Set billing alerts at $10, $25, $50

---

## 14. VERIFICATION COMMANDS

```bash
cd /home/alucard/Downloads/Project/Map\ Scraper/leadmap

# Check branch
git branch --show-current  # Should be: main

# Check working tree is clean
git status --short  # Should be empty

# Check last commit
git log --oneline -1

# Check for dark theme leakage
grep -r "#0D1117\|#161B22\|#21262D\|#E8A020\|#8B949E\|DM Sans\|JetBrains Mono" src/ || echo "No dark theme found"

# Check for brutalist tokens
grep -r "var(--white)\|var(--black)\|var(--red)" src/ | wc -l

# Build check
npm run build

# Start dev server
npm run dev
```

---

## 15. COMMUNICATION RULES WITH ANTIGRAVITY

1. **NEVER let Antigravity skip to API phase before UI is complete.**
2. **Require visual verification before approving any page.**
3. **Require commit + push after EVERY task.** No "I'll push everything at the end."
4. **Check for dark theme leakage on every review.**
5. **If Antigravity says "it's done," verify it.** Check live URL, code, git log.
6. **If Antigravity tries to rush to infrastructure, block it.** UI first, always.
7. **Use the Page Tracker.** Update it after every page.
8. **If a skill doesn't exist, approve direct coding.** Don't waste time on unavailable tools.
9. **Always check the backend health.** If `/health` fails, frontend has no API.
10. **Never approve a plan without checking for mock data leakage.**
11. **Antigravity has refused live scraping before.** If it refuses, pivot to frontend-only.
12. **Antigravity tends to rush to infrastructure/API work.** Block this pattern.

---

## 16. SKILLS USED & AVAILABLE

### Applied Skills

| Skill | When Used | Path |
|-------|-----------|------|
| `ui-ux-pro-max` | Design system, component patterns | `/app/.agents/skills/ui-ux-pro-max/SKILL.md` |
| `progressive-web-app` | PWA setup, service workers | `/app/.agents/skills/progressive-web-app/SKILL.md` |
| `api-patterns` | REST endpoint design, pagination | `/app/.agents/skills/api-patterns/SKILL.md` |
| `subagent-driven-development` | Parallel task execution | `/app/.agents/skills/subagent-driven-development/SKILL.md` |
| `chrome-devtools` | Browser debugging, network inspection | `/app/.agents/skills/chrome-devtools/SKILL.md` |
| `a11y-debugging` | Accessibility audit | `/app/.agents/skills/a11y-debugging/SKILL.md` |
| `modern-web-guidance` | Modern CSS/JS patterns | `/app/.agents/skills/modern-web-guidance/SKILL.md` |

### Available for Future

| Skill | When to Use |
|-------|-------------|
| `web-scraper` | Custom scraping instead of Google Places |
| `firecrawl-scraper` | Deep website content extraction |
| `apify-ultimate-scraper` | Multi-platform data extraction |
| `memory-leak-debugging` | App becomes sluggish over time |
| `debug-optimize-lcp` | Page load performance degrades |

---

## 17. ERROR HISTORY (All Fixed)

| # | Error | Fix |
|---|-------|-----|
| 1 | Vercel showing default Vite template | Merged branches, rewrote App.jsx |
| 2 | Railway healthcheck failure | Fixed uvicorn binding to 0.0.0.0 |
| 3 | Railway DATABASE_URL unreachable | Used internal service reference |
| 4 | Dark theme leakage | System-wide regex purge |
| 5 | CORS errors | Proper FastAPI CORS middleware |
| 6 | Render Python 3.14 incompatibility | Pinned Python 3.11 via runtime.txt |
| 7 | Render REDIS_URL missing | Added env var pointing to Railway |
| 8 | Dashboard stats incomplete | Wrapped DB queries in try/except |
| 9 | Suppression/Exports not reactive | Stateful mock arrays + React Query invalidation |

---

## 18. GIT TAGS & VERSIONS

| Tag | Date | Description |
|-----|------|-------------|
| `v1.0-wired` | Jun 30 | All pages wired to backend stubs |
| `v1.0-demo` | Jun 30 | Full mock data fallback |
| `v1.1-live` | Jul 1 | Backend live on Render, CORS fixed |
| `v1.2-demo-complete` | Jul 1 | CSV export, mobile nav, error boundaries, auth polish |
| `v1.3-polished` | Jul 1 | Loading states, empty states, hover effects, toast stack, roadmap |

---

## 19. QUICK REFERENCE COMMANDS

```bash
# Local development
cd /home/alucard/Downloads/Project/Map\ Scraper/leadmap
npm run dev

# Build check
npm run build

# Dark theme leakage scan
grep -r "#0D1117\|#161B22\|#21262D\|#E8A020\|#8B949E\|DM Sans\|JetBrains Mono" src/

# Check brutalist tokens
grep -r "var(--white)\|var(--black)\|var(--red)" src/ | wc -l

# Tag release
git tag -a v1.X -m "Description"
git push origin v1.X
```

---

## 20. USER CONTEXT

- **User:** Building LeadMap with Antigravity AI agent
- **User's role:** Solo freelance web developer / small agency owner
- **User's mental model:** "I run a scan, I get a ranked hit list, I send the emails."
- **User's goal:** Build a working sales intelligence tool to find clients for web dev services
- **Billing preference:** No billing for APIs until product is validated
- **Antigravity's pattern:** Tends to rush to infrastructure/API work before completing visible UI
- **Kimi's role:** CTO/Senior Engineering Manager — analyze, plan, delegate, verify, prevent technical debt

---

## 21. TO CONTINUE IN A NEW CONVERSATION

**Paste this entire document and say:**

> "Continue LeadMap development from v1.3-polished. Current priority: [choose from below]."

**Priority Options:**

| Priority | What | When |
|----------|------|------|
| **A** | Enable real Google Places API (set MOCK_DATA_MODE=false) | When ready to pay ~$5-10/month |
| **B** | Database persistence — migrate PostgreSQL, save scans | When ready for data permanence |
| **C** | Email enrichment — Hunter.io/Clearbit integration | When ready for real outreach |
| **D** | Stripe integration — subscriptions and payments | When ready to monetize |
| **E** | More mock data — expand to 20-30 leads | Anytime, low effort |
| **F** | UI micro-interactions — animations, transitions | Anytime, polish |
| **G** | Onboarding flow — "How It Works" for first-time users | Before showing to prospects |
| **H** | Performance audit — bundle size, LCP, memory leaks | When app feels slow |
| **I** | Accessibility audit — full WCAG compliance | When required by client |
| **J** | PWA features — offline mode, push notifications | When users request it |

**Recommended next steps:**
1. **Show to 3-5 prospects** — get feedback before building more
2. **If prospects want it** — enable real API (Priority A)
3. **If prospects pay** — add Stripe (Priority D)
4. **If users complain** — fix their specific complaints first

---

*End of LeadMap Master Reference Guide*
*Version: v1.3-polished*
*Last updated: July 1, 2026, 09:53*
*Status: PRODUCTION-READY DEMO*
*Next action: User decision on Phase 3 (real API) or continued polish*