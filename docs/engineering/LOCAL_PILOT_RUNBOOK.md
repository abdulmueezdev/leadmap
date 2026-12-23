# Local Lahore Pilot Runbook

This procedure only works on the authorized Mac that holds the private pilot directory, database and credentials. A cloud runner, Linux host or another workstation must fail closed; do not copy the private configuration or index to make it work elsewhere.

## Readiness and startup

From the repository root:

1. Run `scripts/local_pilot.sh ready` when the existing PostgreSQL service is already running. This checks the host, protected storage, private runtime settings, database identity/migrations, source authorization, pilot expiry and active-index release/schema/count. It refreshes the storage attestation and runs a no-query preflight.
2. If the existing PostgreSQL service is stopped, run `scripts/local_pilot.sh start`. This starts the existing PostgreSQL 16.16 data directory only if its version, ownership, permissions and port are verified. It never runs `initdb`, resets data or stops an existing service. Then run `scripts/local_pilot.sh ready`.
3. To apply repository migrations, run `scripts/local_pilot.sh migrate`. This first passes the current authorization/storage preflight, applies only Alembic migrations to the existing database and reruns the no-query preflight.

The trusted private runtime file remains under the pilot credentials directory with owner-only permissions. The scripts parse it locally without shell evaluation, print only allowlisted status facts and never copy credentials into Git. Do not source it in a shell, print it, or place values into chat or logs.

## Bounded real UI validation

Only while owner authorization and preflight remain valid, run:

```sh
backend/.venv311/bin/python scripts/phase4d_live_pilot_smoke.py
```

The runner refreshes readiness before use, requires the expected local runtime components and a free loopback API port (`58380`), then starts short-lived loopback-only Redis, disposable local authentication, frontend, API and worker processes. It runs five fresh-process and five warm-session Discover UI trials for new website development, Lahore, restaurants and 20 results. It checks result attribution, readback, restart persistence, suppression/isolation and cancellation. A temporary test suppression is removed afterward. Website auditing is intentionally skipped because it is outside discovery timing. The temporary auth service, random passwords/signing key, Redis storage, browser state, runtime configuration and service logs are deleted when the runner exits. Test user rows and pilot-tagged scan/profile/result data created by the workflow remain in PostgreSQL and are subject to the normal pilot expiry cleanup.

To also exercise one live website audit through the same lead-detail flow, explicitly run `backend/.venv311/bin/python scripts/phase4d_live_pilot_smoke.py --include-live-website-audit`. This enables the existing bounded audit worker for that single provider-supplied candidate URL, with fixture mode off. The existing SSRF, robots, licensing, authorization, cancellation and retention gates still apply. The audit is outside the discovery timing window and its status is recorded without business-level fields in the sanitized evidence. No business is contacted.

The runner writes only aggregate timing arrays, counts and state flags to `docs/engineering/evidence/phase4d/live-discovery.json`. It does persist the authorized UI discovery results and study metadata in the existing pilot database under the pilot ID; those remain subject to the existing January 20, 2027 expiry/deletion policy. The runner does not query Overture remotely or re-ingest the index.

## Safety behavior

- If storage, encryption, Time Machine exclusion, private file permissions, authorization, database identity, migration head, index count/release/schema or pilot expiry cannot be verified, no UI query starts.
- The existing 30-day data retention and seven-day rollback period remain unchanged.
- Do not change backup settings, authorization records, role permissions or network scope to make preflight pass. Resolve such conditions through their existing owner process.
- Keep raw application/browser logs and all business rows private. Commit only sanitized aggregate evidence.
- At pilot expiry, use the existing authorized shutdown/retention process; do not extend the pilot or preserve derived prospects beyond the approved deadline.
