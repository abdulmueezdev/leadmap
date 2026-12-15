# LeadMap

LeadMap is a React and FastAPI application for discovering and managing business leads. The authenticated /v1 API and PostgreSQL hold scan sessions, businesses, scores, settings, suppression entries and exports. Celery and Redis run discovery jobs.

![LeadMap Screenshot](src/assets/images/screenshots/screenshot-dashboard.png)

## Current status

- Local Phase 1B verification passed on isolated PostgreSQL, Redis, API, worker, auth fixture and Chrome. See [Phase 1B results](docs/engineering/PHASE_1B_REPORT.md) and [integration evidence](docs/engineering/INTEGRATION_TEST_REPORT.md).
- Current-tree credential scan passes. Historical candidate findings remain, and human rotation/revocation has not been confirmed. See [incident checklist](docs/engineering/SECURITY_INCIDENT.md).
- Live Google Places scanning and Google-sourced exports remain disabled. Provider use, retention and exports need an explicit rights review. See [provider strategy](docs/engineering/DATA_PROVIDER_STRATEGY.md).
- Outreach generation and account-wide deletion are unavailable and are shown as such in the UI.

## Requirements

- Node.js 22 with npm and the committed package lockfile.
- Python 3.11 for backend runtime and local verification.
- PostgreSQL 16 or compatible supported PostgreSQL, Redis, and Chrome for Testing for the full browser integration runner.
- Docker Compose is optional. It was not available on the verified host; native binaries were used.

## Local setup

From the repository root:

    docker compose up -d postgres redis
    cp .env.example .env
    cp backend/.env.example backend/.env
    npm ci
    python3.11 -m venv backend/.venv
    backend/.venv/bin/pip install -r backend/requirements.txt

Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in the root .env; configure SUPABASE_URL in backend/.env. If the project still signs tokens with HS256, configure SUPABASE_JWT_SECRET in the backend only. Generate a random 32-byte ENCRYPTION_KEY for encrypted provider credentials. Do not put secret/service-role keys in the browser environment. Keep GOOGLE_PLACES_STORAGE_APPROVED=false. Set MOCK_DATA_MODE=true only to enable explicit fixture scans.

Run the migration and start the processes in separate terminals:

    cd backend
    PYTHONPATH=. .venv/bin/alembic upgrade head
    PYTHONPATH=. .venv/bin/uvicorn app.main:app --reload --port 8000

    cd backend
    PYTHONPATH=. .venv/bin/celery -A app.tasks.celery_app.celery_app worker --loglevel=info

    npm run dev

The API liveness URL is http://localhost:8000/health; readiness is http://localhost:8000/ready. Vite normally runs at http://localhost:5173.

## Reproducible local verification

The full runner checks requirements and port availability, creates a private temporary PostgreSQL cluster and Redis directory, applies fresh and upgrade migrations, protects the duplicate-row guard, runs backend/frontend tests and build, starts FastAPI and a non-eager Celery worker, runs database/API/browser scenarios, inspects RLS and schema, packages sanitized screenshots/network/migration evidence and checks the worktree for credential patterns. It stops only services it started. It never uses a production database.

Prepare the supported runtime and then run:

    python3.11 -m venv backend/.venv311
    backend/.venv311/bin/pip install -r backend/requirements.txt
    npm ci
    ./scripts/verify_local.sh

If tool binaries are not in the ignored .toolchains directory, set these paths for the runner:

    LEADMAP_PYTHON_BIN=/path/to/python3.11
    LEADMAP_PG_BIN=/path/to/postgresql/bin
    LEADMAP_REDIS_BIN=/path/to/redis/bin
    PUPPETEER_EXECUTABLE_PATH=/path/to/chrome

If default ports are occupied, override them with LEADMAP_PGPORT, LEADMAP_REDISPORT, LEADMAP_APIPORT, LEADMAP_FRONTEND_PORT and LEADMAP_AUTHPORT. The runner checks before use and exits without stopping existing services if a port is busy.

Each run writes full private diagnostics under a mode-700 temporary EVIDENCE_DIR and refreshes the allowlisted shareable artifacts at docs/engineering/evidence/phase1b. The evidence pack excludes raw logs, auth material, environment files, generated user identifiers and browser profiles.

## Frontend checks

    npm test -- --reporter=dot
    npm run lint
    npm run build

## Backend checks

    cd backend
    PYTHONPATH=. .venv311/bin/python -m unittest discover -s tests -v

Migrations that add uniqueness requirements stop if they find duplicate legacy records; reconcile using an explicit backed-up data procedure. Downgrading removes data-bearing columns/tables and is not a backup restoration method.
