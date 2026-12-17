# GitHub Actions verification

The Phase 3B repository had no `.github/workflows` CI workflow. Phase 3C adds `.github/workflows/ci.yml` on the development branch. It uses read-only repository permission, pinned action commit SHAs, exact Python and Node versions, npm lockfile installation, pinned backend requirements, disposable PostgreSQL and Redis services, migration upgrade/drift checks, backend tests, Python compile, frontend lint/tests/build, and current-tree secret scanning. CI uses only placeholder test credentials and does not require Google, Overture, Supabase, or production credentials.

The complete local verifier additionally exercises populated legacy migration fixtures, production-shaped startup, forced-RLS two-tenant tests, separate worker processes, provider fixtures/timeouts, and browser flows. The initial local baseline before changes passed 87 backend tests, 18 frontend tests and 17 integration/browser scenarios. CI's workflow job is intentionally deterministic and does not claim this complete local integration coverage.

The workflow is branch-triggered for `codex/phase3c-research-integrity`, and runs on pull requests to `main` and manual dispatch. A GitHub Actions run URL and result will be added to this report only after the workflow has actually executed. No successful run is claimed yet.
