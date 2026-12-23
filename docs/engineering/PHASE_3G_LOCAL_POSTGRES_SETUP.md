# Phase 3G local PostgreSQL setup

This records the non-secret setup performed for the isolated Lahore pilot. The
database is a local development pilot, not a production service. All retained
database, WAL, temporary, staging, logs, and runtime configuration paths are
under the encrypted, Time Machine-excluded pilot root.

## Provisioning performed

1. Created private directories beneath
   `~/Library/Application Support/LeadMap/phase3g-pilot` for the PostgreSQL
   data directory, Unix socket, stage, logs, and credentials. Directories are
   mode `0700`.
2. Initialized the empty PostgreSQL cluster with the repository-bundled 16.16
   runtime:

   ```sh
   PILOT_ROOT="$HOME/Library/Application Support/LeadMap/phase3g-pilot"
   PG_BIN="$PWD/.toolchains/postgresql-16.16/bin"
   "$PG_BIN/initdb" \
     -D "$PILOT_ROOT/database/pgdata" \
     -U macbook \
     --auth-local=peer \
     --auth-host=scram-sha-256 \
     --encoding=UTF8 \
     --no-locale \
     --no-instructions
   ```

3. Configured PostgreSQL to listen only on `127.0.0.1`, port `48471`, with its
   Unix socket beneath the pilot root. Local socket authentication uses peer;
   the only TCP host rule is `127.0.0.1/32` with SCRAM-SHA-256. Logging is
   private, and SSL is disabled because the server accepts loopback traffic
   only.
4. Started the server with the bundled `pg_ctl`, then verified the listener
   and SQL-reported database identity, listener address, port, and data
   directory. No system PostgreSQL installation was added.
5. Created the isolated `leadmap_phase3g_pilot` database and the migrator,
   application, regional operator, regional ingestor capability, and storage
   attestor roles. Random role credentials are held only in
   `credentials/regional-db.env`, mode `0600`. The admin, migrator, and
   restricted writer connection values are not printed, committed, or copied
   into this report.
6. Applied Alembic migrations through `d9734f2b0a65`, applied
   `scripts/provision_regional_index_role.sql`, and verified that Alembic
   reports no new upgrade operations. The ordinary application role is not a
   member of the regional ingestor capability and cannot read the storage
   attestation table.
7. Ran the OS-backed storage attestation. The current no-query check confirms
   database identity, scoped role, RLS, fresh storage attestation, all seven
   private same-volume paths, FileVault, APFS, Time Machine exclusion, and
   retention-copy status.

## Connection configuration

The private runtime file is:

`~/Library/Application Support/LeadMap/phase3g-pilot/credentials/regional-db.env`

Its verified mode is 0600. It carries the admin, migrator, restricted writer,
and application connection values plus the expected port. The application
connection is used only by local discovery; it is not granted the regional
ingestion capability. Never
put those values in source, command arguments, shell history, screenshots,
logs, or verification evidence. Load them from the private file only when
running local administration commands:

```sh
PILOT_ROOT="$HOME/Library/Application Support/LeadMap/phase3g-pilot"
set -a
source "$PILOT_ROOT/credentials/regional-db.env"
set +a
```

The private runtime configuration also sets `LEADMAP_DUCKDB_EXTENSIONS` to
the existing DuckDB extension cache. A local smoke check using DuckDB 2.0.1
loaded `httpfs` with automatic downloads disabled. The check made no provider
request. No extension was installed or downloaded during this activation.

## Safe verification commands

From the repository root, after loading the private runtime file:

```sh
cd backend
export DATABASE_URL="$LEADMAP_MIGRATOR_DATABASE_URL"
./.venv311/bin/python -m alembic -c alembic.ini check
cd ..
backend/.venv311/bin/python scripts/attest_regional_storage.py
backend/.venv311/bin/python scripts/refresh_regional_index.py status
backend/.venv311/bin/python scripts/refresh_regional_index.py refresh --release 2026-11-18.0
```

These are status and no-query checks. They do not fetch Overture data. The two authorization conditions were later resolved with independent storage
and transient record-level source-policy evidence. The refreshed no-query
preflight passed before ingestion and again after restart. A bounded refresh
activated 1,995 eligible records; post-restart index status and local discovery
were verified. See [PHASE_3G_ACTIVATION_REPORT.md](PHASE_3G_ACTIVATION_REPORT.md)
for sanitized evidence. The private runtime file and its connection values
remain outside Git.
