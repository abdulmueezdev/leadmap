# LeadMap

LeadMap is a React and FastAPI application for discovering and managing business leads. The authenticated /v1 API and PostgreSQL hold scan sessions, businesses, scores, settings, suppression entries and exports. Celery and Redis run discovery jobs.

![LeadMap Screenshot](src/assets/images/screenshots/screenshot-dashboard.png)

## Current status

- Phase 1C adds bounded Overture Maps Places discovery for Manchester, UK and Lahore, Pakistan, plus permission-confirmed CSV imports. See [Phase 1C results](docs/engineering/PHASE_1C_REPORT.md), [provider details](docs/engineering/OVERTURE_PROVIDER.md) and [real-data pilot](docs/engineering/REAL_DATA_PILOT.md).
- Phase 2 adds a bounded, evidence-based static website audit with manual URL association, durable findings/history, public contact extraction, technology observations and explainable recommendations. Browser-based layout/performance analysis and automated website resolution remain unavailable. See the [Phase 2 report](docs/engineering/PHASE_2_REPORT.md), [architecture](docs/engineering/WEBSITE_INTELLIGENCE_ARCHITECTURE.md), [pilot](docs/engineering/WEBSITE_AUDIT_PILOT.md) and [evidence bundle](docs/engineering/evidence/phase2/).
- Phase 2B repairs redirect/robots handling, system CA trust, duplicate finding persistence and queue backpressure. Its separate live cohort produced 9 completed and 3 partial audits from 12 selected eligible sites; the completion target of 10 was not met. External website browser inspection remains disabled. See the [Phase 2B report](docs/engineering/PHASE_2B_REPORT.md), [failure matrix](docs/engineering/LIVE_AUDIT_FAILURE_MATRIX.md), [network diagnostics](docs/engineering/NETWORK_DIAGNOSTICS.md), [retest](docs/engineering/LIVE_AUDIT_RETEST.md), [accuracy review](docs/engineering/ANALYZER_ACCURACY_REPORT.md) and [sanitized evidence bundle](docs/engineering/evidence/phase2b/).
- Current-tree credential scan passes. Historical candidate findings remain, and human rotation/revocation has not been confirmed. See [incident checklist](docs/engineering/SECURITY_INCIDENT.md).
- Google Places remains disabled for persistence, analysis and export. Overture source rows with unknown or separately restricted licenses are rejected. Overture exports include provider/source metadata and the CDLA-Permissive-2.0 agreement text when required. See [data policy](docs/engineering/DATA_POLICY_MATRIX.md).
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

Set VITE_SUPABASE_URL and VITE_SUPABASE_ANON_KEY in the root .env; configure SUPABASE_URL in backend/.env. If the project still signs tokens with HS256, configure SUPABASE_JWT_SECRET in the backend only. Generate a random 32-byte ENCRYPTION_KEY for encrypted provider credentials. Do not put secret/service-role keys in the browser environment. Keep GOOGLE_PLACES_STORAGE_APPROVED=false. Overture discovery uses the pinned public release configured by OVERTURE_RELEASE; queries are limited to the supported city catalog and the server's MAX_SCAN_RESULTS. Set MOCK_DATA_MODE=true only in a local/test server to expose the explicit fixture button; fixture results are synthetic and visibly labeled.

Run the migration and start the processes in separate terminals:

    cd backend
    PYTHONPATH=. .venv/bin/alembic upgrade head
    PYTHONPATH=. .venv/bin/uvicorn app.main:app --reload --port 8000

    cd backend
    PYTHONPATH=. .venv/bin/celery -A app.tasks.celery_app.celery_app worker --loglevel=info

    npm run dev

The API liveness URL is http://localhost:8000/health; readiness is http://localhost:8000/ready. Vite normally runs at http://localhost:5173.

## Reproducible local verification

The full runner checks requirements and port availability, creates a private temporary PostgreSQL cluster and Redis directory, applies fresh and upgrade migrations, protects the duplicate-row guard, runs backend/frontend tests and build, starts FastAPI and a non-eager Celery worker, runs database/API/browser scenarios, inspects RLS and schema, packages sanitized screenshots/network/migration evidence and checks the worktree for credential patterns. It stops only services it started. It never uses a production database. The Phase 2B full run and outcomes are recorded in [the Phase 2B report](docs/engineering/PHASE_2B_REPORT.md) and [evidence](docs/engineering/evidence/phase2b/).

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

Each run writes full private diagnostics under a mode-700 temporary EVIDENCE_DIR and refreshes the allowlisted shareable artifacts under docs/engineering/evidence/<phase>. The Phase 1B and 1C evidence directories are left unchanged when a Phase 2 run is selected. The package excludes raw logs, auth material, environment files, generated user identifiers and browser profiles.

The deterministic regression runner does not depend on Overture's network availability. Run the bounded live-data and website pilot with:

    ./scripts/run_real_overture_pilot.sh

This invokes the same isolated PostgreSQL/Redis/API/worker runner with four Overture niche/location scans capped at 20 results, a repeated scan, and (by default) a validation cohort of up to twelve provider-sourced business websites. Selection uses three eligible sites per niche/location stratum first, then eligible reserves; the twelve original Phase 2 hosts are excluded. Eligibility is decided only by safe DNS, robots, TLS, bounded HTML and distinct-host checks before analysis. The runner drains the fixture queue before switching to real HTTP, runs one audit concurrently with Overture, then uses batches capped at three. Worker concurrency is bounded at two. The Phase 2B full run used `OVERTURE_QUERY_TIMEOUT_SECONDS=90`; retries are bounded and recorded. It requires public internet access and may take several minutes. It never uses Google Places, Supabase production or a paid provider. To run only the Overture portion, explicitly set `LEADMAP_REAL_WEBSITE_PILOT=0`.

## Frontend checks

    npm test -- --reporter=dot
    npm run lint
    npm run build

## Backend checks

    cd backend
    PYTHONPATH=. .venv311/bin/python -m unittest discover -s tests -v

Migrations that add uniqueness requirements stop if they find duplicate legacy records; reconcile using an explicit backed-up data procedure. Downgrading removes data-bearing columns/tables and is not a backup restoration method.

### Phase 2C verification

Run the isolated checks independently from the repository root. Use the toolchain and port options described in the [Phase 2C report](docs/engineering/PHASE_2C_REPORT.md).

| Check | Command |
| --- | --- |
| A · Deterministic regression | `./scripts/verify_local.sh` |
| B · Manchester Overture smoke | `./scripts/run_provider_smoke.sh` |
| C · Pinned website audits | `./scripts/run_pinned_audits.sh` |
| D · Commercial review | `DATABASE_URL=postgresql://localhost/unused PYTHONPATH=backend backend/.venv311/bin/python scripts/evaluate_phase2c.py` |
| D · Static observation comparison | `DATABASE_URL=postgresql://localhost/unused PYTHONPATH=backend backend/.venv311/bin/python scripts/evaluate_live_analyzer_accuracy.py --phase2c` |

Install DuckDB's matching `httpfs` extension before running the provider check. See [Overture provider setup](docs/engineering/OVERTURE_PROVIDER.md).

### Phase 3 qualification

Open the qualification queue from Leads and create an ideal customer profile. Lead Detail shows the current service-specific qualification, associated findings, human review and immutable calculation history. Save selected qualifications from existing evidence in a bounded serial batch.

Run `./scripts/verify_local.sh` for deterministic database, worker, API and browser verification. Run `./scripts/run_provider_smoke.sh` and `./scripts/run_commercial_validation.sh` independently for a provider smoke and pinned licensed commercial study. The [Phase 3 report](docs/engineering/PHASE_3_REPORT.md) records evaluated gates; the [scoring reference](docs/engineering/SCORING_MODEL_REFERENCE.md) documents the formula.

### Phase 3B opportunity research

Discovery can be scoped to a service, up to three business categories, research indicators, location, contact channel preferences and a maximum of 20 candidates. Categories and location affect provider discovery; indicators are research hints only; preferred channels affect priority only and do not imply consent. Candidate status is separate from qualification. Lead detail includes append-only user-attested research; user statements cannot claim independent verification or erase a stronger website association. Qualification findings attach only to the currently associated website. See [opportunity-first discovery](docs/engineering/OPPORTUNITY_FIRST_DISCOVERY.md), [research candidate workflow](docs/engineering/RESEARCH_CANDIDATE_WORKFLOW.md), and the [Phase 3C report](docs/engineering/PHASE_3C_REPORT.md).

Phase 3C added pinned GitHub Actions checks, frozen commercial review data, and redacted secret-history reconciliation. Phase 3D extends CI to future `codex/phase*` branches and adds an offline owner review queue, challenge enrollment controls, and a security remediation handoff. See the [Phase 3D report](docs/engineering/PHASE_3D_REPORT.md), [commercial review runbook](docs/engineering/COMMERCIAL_REVIEW_RUNBOOK.md), [challenge enrollment guide](docs/engineering/CHALLENGE_COHORT_ENROLLMENT.md), [commercial validation protocol](docs/engineering/COMMERCIAL_VALIDATION_PROTOCOL.md), [CI coverage](docs/engineering/GITHUB_CI_REPORT.md), and [owner security actions](docs/engineering/OWNER_SECURITY_ACTIONS.md). Independent labels, challenge enrollment, historical credential remediation, and live authentication remain owner-controlled gates.
