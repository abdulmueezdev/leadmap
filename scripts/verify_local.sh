#!/usr/bin/env bash
set -Eeuo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
MODE="${1:-regression}"
EVIDENCE_PHASE="${LEADMAP_EVIDENCE_PHASE:-phase3}"
export LEADMAP_EVIDENCE_PHASE="$EVIDENCE_PHASE"
EVIDENCE_OUTPUT="$ROOT/docs/engineering/evidence/$EVIDENCE_PHASE/$MODE"
unset LEADMAP_REAL_OVERTURE_PILOT LEADMAP_REAL_WEBSITE_PILOT
export OVERTURE_ENABLED=true OVERTURE_RELEASE=2026-11-18.0
export OVERTURE_QUERY_TIMEOUT_SECONDS=90 SCAN_TIMEOUT_SECONDS=1800
case "$MODE" in
  regression) VERIFY_COMMAND="./scripts/verify_local.sh"; export OVERTURE_QUERY_TIMEOUT_SECONDS=45 SCAN_TIMEOUT_SECONDS=120 ;;
  provider) VERIFY_COMMAND="./scripts/run_provider_smoke.sh" ;;
  pinned) VERIFY_COMMAND="./scripts/run_pinned_audits.sh"; export OVERTURE_ENABLED=false ;;
  commercial_serial) VERIFY_COMMAND="./scripts/run_commercial_validation.sh"; export OVERTURE_ENABLED=false ;;
  extended) VERIFY_COMMAND="./scripts/run_real_overture_pilot.sh"; export LEADMAP_REAL_OVERTURE_PILOT=1 ;;
  *) printf 'FAIL | Unknown verification mode.\n' >&2; exit 1 ;;
esac
PYTHON_BIN="${LEADMAP_PYTHON_BIN:-$ROOT/.toolchains/python/cpython-3.11.11-macos-aarch64-none/bin/python3}"
PG_BIN="${LEADMAP_PG_BIN:-$ROOT/.toolchains/postgresql-16.16/bin}"
REDIS_BIN="${LEADMAP_REDIS_BIN:-$ROOT/.toolchains/redis-8.12.2/bin}"
VENV_PYTHON="$ROOT/backend/.venv311/bin/python"
PGPORT="${LEADMAP_PGPORT:-55432}"
REDISPORT="${LEADMAP_REDISPORT:-56379}"
APIPORT="${LEADMAP_APIPORT:-8000}"
FRONTEND_PORT="${LEADMAP_FRONTEND_PORT:-4173}"
AUTHPORT="${LEADMAP_AUTHPORT:-4174}"
RUNTIME=""
PG_STARTED=0
REDIS_PID=""

die() { printf 'FAIL | %s\n' "$1" >&2; exit 1; }
cleanup() {
  local code=$?
  trap - EXIT INT TERM
  if [[ "$PG_STARTED" -eq 1 && -n "$RUNTIME" ]]; then
    "$PG_BIN/pg_ctl" -D "$RUNTIME/pgdata" stop -m fast -w >/dev/null 2>&1 || true
  fi
  if [[ -n "$REDIS_PID" ]] && kill -0 "$REDIS_PID" >/dev/null 2>&1; then
    kill -TERM "$REDIS_PID" >/dev/null 2>&1 || true
    wait "$REDIS_PID" >/dev/null 2>&1 || true
  fi
  if [[ -n "$RUNTIME" ]]; then printf 'CLEANUP | verification services stopped\nEVIDENCE_DIR | %s/evidence\n' "$RUNTIME"; fi
  local result=FAIL
  if [[ "$code" -eq 0 ]]; then result=PASS; fi
  printf 'result=%s exit=%d\n' "$result" "$code" >"$EVIDENCE_OUTPUT/runner-result.txt"
  exit "$code"
}
mkdir -p "$EVIDENCE_OUTPUT"
printf 'result=RUNNING\n' >"$EVIDENCE_OUTPUT/runner-result.txt"
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

[[ -x "$PYTHON_BIN" ]] || die "Select an isolated Python 3.11 interpreter with LEADMAP_PYTHON_BIN."
[[ -x "$VENV_PYTHON" ]] || die "Create backend/.venv311 and install backend/requirements.txt first."
[[ -x "$PG_BIN/initdb" && -x "$PG_BIN/pg_ctl" && -x "$PG_BIN/psql" ]] || die "Set LEADMAP_PG_BIN to the verified PostgreSQL bin directory."
[[ -x "$REDIS_BIN/redis-server" && -x "$REDIS_BIN/redis-cli" ]] || die "Set LEADMAP_REDIS_BIN to the verified Redis bin directory."
if [[ "$MODE" == regression || "$MODE" == extended ]]; then command -v node >/dev/null && command -v npm >/dev/null || die "Node.js and npm are required."; fi
[[ "$("$PYTHON_BIN" -c 'import sys; print(sys.version_info[:2])')" == "(3, 11)" ]] || die "Selected Python must be 3.11."
[[ "$("$VENV_PYTHON" -c 'import sys; print(sys.version_info[:2])')" == "(3, 11)" ]] || die "backend/.venv311 must use Python 3.11."
[[ "$("$VENV_PYTHON" -c 'import duckdb; print(duckdb.__version__)')" == "2.0.1" ]] || die "Install the pinned backend/requirements.txt DuckDB dependency (2.0.1)."

CHROME="${PUPPETEER_EXECUTABLE_PATH:-$ROOT/.toolchains/puppeteer/chrome/mac_arm-150.0.7871.24/chrome-mac-arm64/Google Chrome for Testing.app/Contents/MacOS/Google Chrome for Testing}"
[[ "$MODE" == provider || "$MODE" == pinned || "$MODE" == commercial_serial || -x "$CHROME" ]] || die "Install Chrome for Testing with npx puppeteer browsers install chrome."
RUNTIME="$(mktemp -d "${TMPDIR:-/private/tmp}/leadmap-verify.XXXXXX")"
chmod 700 "$RUNTIME"
mkdir -m 700 "$RUNTIME/pgsocket" "$RUNTIME/redis-data" "$RUNTIME/evidence"

LEADMAP_RUNTIME_ROOT="$RUNTIME" LEADMAP_PGPORT="$PGPORT" LEADMAP_REDISPORT="$REDISPORT" \
LEADMAP_APIPORT="$APIPORT" LEADMAP_FRONTEND_PORT="$FRONTEND_PORT" LEADMAP_AUTHPORT="$AUTHPORT" \
LEADMAP_PG_BIN="$PG_BIN" LEADMAP_REDIS_BIN="$REDIS_BIN" PUPPETEER_EXECUTABLE_PATH="$CHROME" \
"$PYTHON_BIN" "$ROOT/scripts/create_test_runtime.py"

PORTS="$PGPORT $REDISPORT $APIPORT $FRONTEND_PORT $AUTHPORT" "$PYTHON_BIN" -c 'import os,socket; [(lambda s,p: (s.bind(("127.0.0.1",p)),s.close()))(socket.socket(),int(p)) for p in os.environ["PORTS"].split()]' \
  || die "A verification port is occupied; no existing service was stopped."
set -a; source "$RUNTIME/runtime.env"; set +a
export PGPASSFILE="$RUNTIME/pgpass" PUPPETEER_SKIP_DOWNLOAD=true
EVIDENCE="$RUNTIME/evidence"
printf 'LEADMAP_PGPORT=%s LEADMAP_REDISPORT=%s LEADMAP_APIPORT=%s LEADMAP_FRONTEND_PORT=%s LEADMAP_AUTHPORT=%s %s\n' \
  "$PGPORT" "$REDISPORT" "$APIPORT" "$FRONTEND_PORT" "$AUTHPORT" "$VERIFY_COMMAND" >"$EVIDENCE/exact-command.txt"
record_pass() { printf '%s=PASS\n' "$1" >>"$EVIDENCE/verified-steps.txt"; }
NODE_VERSION="$(node --version 2>/dev/null || printf unavailable)"
REDIS_VERSION="$($REDIS_BIN/redis-server --version | awk '{print $3}' | sed 's/^v=//')"
printf 'CHECK | Python 3.11 Node %s PostgreSQL %s Redis %s\n' "$NODE_VERSION" "$($PG_BIN/postgres --version | awk '{print $3}')" "$REDIS_VERSION"
printf 'RUN | validate GitHub Actions workflow\n'
"$ROOT/scripts/validate_workflows.sh" >"$EVIDENCE/workflow-validation.log" 2>&1
cat "$EVIDENCE/workflow-validation.log"
record_pass workflow_configuration
printf 'runtime_versions | Python %s | Node %s | PostgreSQL %s | Redis %s\n' \
  "$("$PYTHON_BIN" --version 2>&1 | awk '{print $2}')" \
  "$NODE_VERSION" \
  "$($PG_BIN/postgres --version | awk '{print $3}')" \
  "$REDIS_VERSION" >"$EVIDENCE/runtime-versions.txt"
if [[ "$MODE" == regression || "$MODE" == extended ]]; then
  printf 'RUN | npm ci\n'
  npm ci >"$EVIDENCE/npm-ci.log" 2>&1
  record_pass npm_ci
  printf 'PASS | npm ci exit=0\n'
fi

"$PG_BIN/initdb" -D "$RUNTIME/pgdata" -U postgres --auth-local=trust --auth-host=scram-sha-256 --encoding=UTF8 --no-locale >"$EVIDENCE/initdb.log" 2>&1
"$PG_BIN/pg_ctl" -D "$RUNTIME/pgdata" -l "$RUNTIME/postgres.log" -o "-h 127.0.0.1 -p $PGPORT -k $RUNTIME/pgsocket" start -w >"$EVIDENCE/postgres-start.log" 2>&1
PG_STARTED=1
"$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=postgres user=postgres" -v ON_ERROR_STOP=1 -f "$RUNTIME/roles.sql" >"$EVIDENCE/roles.log" 2>&1
for db in leadmap_e2e leadmap_upgrade leadmap_duplicate_guard; do
  "$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=postgres user=postgres" -v ON_ERROR_STOP=1 -c "CREATE DATABASE $db OWNER leadmap_migrator;" >"$EVIDENCE/database-$db.log" 2>&1
done
"$REDIS_BIN/redis-server" --bind 127.0.0.1 --port "$REDISPORT" --protected-mode yes --dir "$RUNTIME/redis-data" --appendonly yes --daemonize no >"$RUNTIME/redis.log" 2>&1 &
REDIS_PID=$!
for attempt in $(seq 1 50); do
  if "$REDIS_BIN/redis-cli" -h 127.0.0.1 -p "$REDISPORT" ping >/dev/null 2>&1; then break; fi
  kill -0 "$REDIS_PID" >/dev/null 2>&1 || die "Redis fixture failed to start."
  sleep 0.1
done
"$REDIS_BIN/redis-cli" -h 127.0.0.1 -p "$REDISPORT" ping | rg -q '^PONG$' || die "Redis fixture is not ready."
printf 'PASS | isolated PostgreSQL and Redis started\n'

MIGRATOR_URL="$LEADMAP_MIGRATOR_DATABASE_URL"
UPGRADE_URL="${MIGRATOR_URL%/leadmap_e2e}/leadmap_upgrade"
DUPLICATE_URL="${MIGRATOR_URL%/leadmap_e2e}/leadmap_duplicate_guard"
apply_grants() {
  local db_name="$1"
  "$PG_BIN/psql" "host=127.0.0.1 port=$PGPORT dbname=$db_name user=leadmap_migrator sslmode=disable" \
    -v ON_ERROR_STOP=1 \
    -c "GRANT CONNECT ON DATABASE $db_name TO leadmap_app, leadmap_regional_operator; GRANT USAGE ON SCHEMA public TO leadmap_app, leadmap_regional_operator; GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO leadmap_app; REVOKE ALL ON alembic_version FROM leadmap_app; REVOKE UPDATE, DELETE ON proposal_revisions FROM leadmap_app; GRANT SELECT, INSERT ON proposal_revisions TO leadmap_app;" \
    >"$EVIDENCE/grants-$db_name.log" 2>&1
}

printf 'RUN | fresh PostgreSQL migrations\n'
(cd "$ROOT/backend" && DATABASE_URL="$MIGRATOR_URL" "$VENV_PYTHON" -m alembic -c alembic.ini upgrade head) >"$EVIDENCE/migration-fresh.log" 2>&1
(cd "$ROOT/backend" && DATABASE_URL="$MIGRATOR_URL" "$VENV_PYTHON" -m alembic -c alembic.ini check) >"$EVIDENCE/alembic-check-fresh.log" 2>&1
apply_grants leadmap_e2e
"$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=leadmap_e2e user=postgres" \
  -v ON_ERROR_STOP=1 -f "$ROOT/scripts/provision_regional_index_role.sql" \
  >"$EVIDENCE/regional-role-provisioning.log" 2>&1
printf 'PASS | fresh migration head=b7c4f0e2a931 drift=none\n'

record_pass fresh_migrations
if [[ "$MODE" == provider || "$MODE" == pinned || "$MODE" == commercial_serial ]]; then
  export DATABASE_URL="$LEADMAP_APP_DATABASE_URL" PYTHONPATH="$ROOT/backend"
  mkdir -m 700 "$RUNTIME/task-tmp"
  export TMPDIR="$RUNTIME/task-tmp"
  printf 'RUN | isolated live %s pilot\n' "$MODE"
  if [[ "$MODE" == commercial_serial ]]; then
    "$VENV_PYTHON" "$ROOT/backend/tests/live_qualification_pilot.py"
  else
    "$VENV_PYTHON" "$ROOT/backend/tests/live_pilot.py" "$MODE"
  fi
  exit 0
fi

printf 'RUN | previous-revision upgrade\n'
(cd "$ROOT/backend" && DATABASE_URL="$UPGRADE_URL" "$VENV_PYTHON" -m alembic -c alembic.ini upgrade 8cf9868b468c) >"$EVIDENCE/migration-upgrade-base.log" 2>&1
"$PG_BIN/psql" "host=127.0.0.1 port=$PGPORT dbname=leadmap_upgrade user=leadmap_migrator sslmode=disable" -v ON_ERROR_STOP=1 -f "$ROOT/backend/tests/fixtures/upgrade_legacy.sql" >"$EVIDENCE/upgrade-fixture.log" 2>&1
(cd "$ROOT/backend" && DATABASE_URL="$UPGRADE_URL" "$VENV_PYTHON" -m alembic -c alembic.ini upgrade head) >"$EVIDENCE/migration-upgrade-head.log" 2>&1
(cd "$ROOT/backend" && DATABASE_URL="$UPGRADE_URL" "$VENV_PYTHON" -m alembic -c alembic.ini check) >"$EVIDENCE/alembic-check-upgrade.log" 2>&1
apply_grants leadmap_upgrade
UPGRADE_INSPECTION="$("$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=leadmap_upgrade user=postgres" -Atc "SELECT (SELECT version_num FROM alembic_version)||'|'||(SELECT status FROM search_sessions WHERE id='10000000-0000-4000-8000-000000000004')||'|'||(SELECT places_fetched FROM search_sessions WHERE id='10000000-0000-4000-8000-000000000004')||'|'||(SELECT max_results FROM search_sessions WHERE id='10000000-0000-4000-8000-000000000004')||'|'||(SELECT mock_data_mode FROM search_sessions WHERE id='10000000-0000-4000-8000-000000000004')||'|'||(SELECT count(*) FROM users)||'|'||(SELECT count(*) FROM places)||'|'||(SELECT count(*) FROM lead_scores)||'|'||(SELECT website_status FROM places WHERE id='10000000-0000-4000-8000-000000000005');")"
printf '%s\n' "$UPGRADE_INSPECTION" >"$EVIDENCE/upgrade-inspection.txt"
[[ "$UPGRADE_INSPECTION" == "b7c4f0e2a931|gathering|1|20|false|1|1|1|unknown" ]] || die "Synthetic records did not survive the full schema upgrade."
printf 'PASS | upgrade base=8cf9868b468c head=b7c4f0e2a931 legacy_rows=preserved\n'

record_pass upgrade_migrations
printf 'RUN | duplicate legacy guard\n'
(cd "$ROOT/backend" && DATABASE_URL="$DUPLICATE_URL" "$VENV_PYTHON" -m alembic -c alembic.ini upgrade 8cf9868b468c) >"$EVIDENCE/migration-duplicate-base.log" 2>&1
"$PG_BIN/psql" "host=127.0.0.1 port=$PGPORT dbname=leadmap_duplicate_guard user=leadmap_migrator sslmode=disable" -v ON_ERROR_STOP=1 -f "$ROOT/backend/tests/fixtures/duplicate_legacy.sql" >"$EVIDENCE/duplicate-fixture.log" 2>&1
set +e
(cd "$ROOT/backend" && DATABASE_URL="$DUPLICATE_URL" "$VENV_PYTHON" -m alembic -c alembic.ini upgrade head) >"$EVIDENCE/migration-duplicate-expected-failure.log" 2>&1
DUPLICATE_EXIT=$?
set -e
[[ "$DUPLICATE_EXIT" -ne 0 ]] || die "Duplicate legacy rows unexpectedly passed the uniqueness guard."
DUPLICATE_ROWS="$("$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=leadmap_duplicate_guard user=postgres" -Atc "SELECT count(*) FROM places;")"
DUPLICATE_REVISION="$("$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=leadmap_duplicate_guard user=postgres" -Atc "SELECT version_num FROM alembic_version;")"
[[ "$DUPLICATE_ROWS" == "2" && "$DUPLICATE_REVISION" == "8cf9868b468c" ]] || die "Duplicate guard changed legacy rows or revision."
rg -q 'duplicate rows exist' "$EVIDENCE/migration-duplicate-expected-failure.log" || die "Migration failed for a reason other than the duplicate-row guard."
printf 'PASS | duplicate guard exit=%s preserved_rows=2 revision=8cf9868b468c\n' "$DUPLICATE_EXIT"

record_pass duplicate_guard
printf 'RUN | Python 3.11 backend tests and compile check\n'
(cd "$ROOT/backend" && DATABASE_URL="$LEADMAP_APP_DATABASE_URL" PYTHONPYCACHEPREFIX="$RUNTIME/pycache" "$VENV_PYTHON" -m unittest discover -s tests -v) >"$EVIDENCE/backend-unit.log" 2>&1
rg 'Ran [0-9]+ tests|^OK$' "$EVIDENCE/backend-unit.log" | tail -2
PYTHONPYCACHEPREFIX="$RUNTIME/pycache" "$PYTHON_BIN" -m compileall -q "$ROOT/backend/app" "$ROOT/backend/alembic" "$ROOT/backend/tests"
printf 'compileall=PASS\n' >"$EVIDENCE/compile-check.txt"
printf 'PASS | Python compile check exit=0\n'

printf 'RUN | frontend tests lint and build\n'
npm test -- --reporter=dot >"$EVIDENCE/frontend-tests.log" 2>&1
npm run lint >"$EVIDENCE/frontend-lint.log" 2>&1
record_pass frontend_lint
rg 'Test Files|Tests ' "$EVIDENCE/frontend-tests.log" | tail -2
printf 'PASS | frontend lint exit=0\n'
export LEADMAP_FRONTEND_DIST="$RUNTIME/frontend-dist"
npm run build -- --outDir "$LEADMAP_FRONTEND_DIST" >"$EVIDENCE/frontend-build.log" 2>&1
rg 'dist/assets/index-.*js|built in|Some chunks' "$EVIDENCE/frontend-build.log" | tail -3 || true

printf 'RUN | API Redis worker database and browser integration\n'
export DATABASE_URL="$LEADMAP_APP_DATABASE_URL" PYTHONPATH="$ROOT/backend"
PYTHONPYCACHEPREFIX="$RUNTIME/pycache" "$VENV_PYTHON" "$ROOT/backend/tests/integration_e2e.py" | tee "$EVIDENCE/integration-run.log"
printf 'RUN | offline owner-review browser flow\n'
node "$ROOT/scripts/phase3d_review_browser_test.mjs" | tee "$EVIDENCE/phase3d-review-browser.log"
record_pass phase3d_browser_review

printf 'RUN | redacted reachable-history secret audit\n'
set +e
"$PYTHON_BIN" "$ROOT/scripts/secret_audit.py" --history >"$EVIDENCE/secret-audit-history.log" 2>&1
HISTORY_AUDIT_EXIT=$?
set -e
[[ "$HISTORY_AUDIT_EXIT" -eq 0 || "$HISTORY_AUDIT_EXIT" -eq 1 ]] || die "History check could not run."
printf 'HISTORY_AUDIT_EXIT | %s (findings remain a human incident gate)\n' "$HISTORY_AUDIT_EXIT"

"$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=leadmap_e2e user=postgres" -Atc \
  "SELECT 'revision='||(SELECT version_num FROM alembic_version)||chr(10)||'app_data_tables='||(SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r' AND c.relname <> 'alembic_version')||chr(10)||'forced_rls_tables='||(SELECT count(*) FROM pg_class c JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r' AND c.relname <> 'alembic_version' AND c.relrowsecurity AND c.relforcerowsecurity)||chr(10)||'policies='||(SELECT count(*) FROM pg_policies WHERE schemaname='public');" \
  >"$EVIDENCE/schema-inspection.txt"
"$PG_BIN/psql" "host=$RUNTIME/pgsocket port=$PGPORT dbname=leadmap_e2e user=postgres" -Atc \
  "SELECT 'COLUMN|'||table_name||'.'||column_name||'|'||data_type||'|'||is_nullable FROM information_schema.columns WHERE table_schema='public' AND table_name <> 'alembic_version' UNION ALL SELECT 'CONSTRAINT|'||conrelid::regclass::text||'|'||conname||'|'||pg_get_constraintdef(oid) FROM pg_constraint WHERE connamespace='public'::regnamespace UNION ALL SELECT 'INDEX|'||tablename||'|'||indexname||'|'||indexdef FROM pg_indexes WHERE schemaname='public' ORDER BY 1;" \
  >"$EVIDENCE/schema-catalog.txt"

printf 'RUN | redacted current-worktree secret audit\n'
"$PYTHON_BIN" "$ROOT/scripts/secret_audit.py" --worktree >"$EVIDENCE/secret-audit-worktree.log" 2>&1
cat "$EVIDENCE/secret-audit-worktree.log"
printf 'RUN | sanitize allowlisted verification evidence\n'
"$PYTHON_BIN" "$ROOT/scripts/package_evidence.py" --source "$EVIDENCE" --output "$EVIDENCE_OUTPUT" --phase "$EVIDENCE_PHASE"
printf 'RUN | redacted current-worktree secret audit after evidence packaging\n'
"$PYTHON_BIN" "$ROOT/scripts/secret_audit.py" --worktree >"$EVIDENCE/secret-audit-worktree.log" 2>&1
cat "$EVIDENCE/secret-audit-worktree.log"
printf 'PASS | local verification complete\nRUNTIME_DIR | %s\n' "$RUNTIME"
