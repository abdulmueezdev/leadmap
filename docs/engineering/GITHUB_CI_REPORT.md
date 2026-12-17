# GitHub Actions verification

## Workflow policy

`.github/workflows/ci.yml` now triggers push verification on `codex/phase*` branches, pull requests to `main`, and manual dispatch. It retains `contents: read`, actions pinned to full commit SHAs, Python 3.11.11, Node 22.23.5, disposable PostgreSQL 16.11 and Redis 7.4.2, placeholder-only test values, frontend lint/test/build, backend tests, migration upgrade/drift checks, compile checks, and current-tree secret scanning. No production/provider credentials are required.

`scripts/validate_workflows.sh` runs checksummed actionlint v1.7.12 when its release archive can be retrieved, then applies the repository's CI policy validator. If offline DNS blocks the download, it parses YAML with Ruby Psych and reports the limitation explicitly before running the same policy checks. The completed Phase 3D local regression retrieved the archive, verified its checksum, and passed actionlint; offline fallback remains explicit for restricted environments.

## Branch protection and CI status

The connected GitHub API reported the Phase 3D branch and `main` as unprotected with no required status checks. The current GitHub connection has push permission but not repository administration. The repository owner must add a ruleset covering `main` and future `codex/phase*` development branches and require the `LeadMap CI / verify` check before merge. Until that is configured, branch protection is not claimed.

The Phase 3D branch's own workflow run and final commit result will be recorded here after GitHub execution. A successful Phase 3C run is historical evidence only and does not satisfy the Phase 3D gate.

## Local/CI coverage boundary

The deterministic GitHub job runs disposable database migrations, backend/frontend suites, compile checks, and secret scanning. `./scripts/verify_local.sh` additionally exercises populated legacy migrations, API/browser scenarios, Redis/worker recovery, forced RLS and tenant isolation, and the serial audit lane. Neither a successful workflow nor local tests resolve live authentication or the historical-credential incident. See [owner security actions](OWNER_SECURITY_ACTIONS.md).
