"""Create mode-0600 disposable test credentials and connection files."""

from __future__ import annotations

import os
import secrets
import shlex
import uuid
from pathlib import Path


root = Path(os.environ["LEADMAP_RUNTIME_ROOT"])
pg_port = os.environ["LEADMAP_PGPORT"]
redis_port = os.environ["LEADMAP_REDISPORT"]
api_port = os.environ["LEADMAP_APIPORT"]
frontend_port = os.environ["LEADMAP_FRONTEND_PORT"]
auth_port = os.environ["LEADMAP_AUTHPORT"]
pg_bin = Path(os.environ["LEADMAP_PG_BIN"])
redis_bin = Path(os.environ["LEADMAP_REDIS_BIN"])
chrome = Path(os.environ["PUPPETEER_EXECUTABLE_PATH"])

migrator_password = secrets.token_hex(32)
app_password = secrets.token_hex(32)
regional_operator_password = secrets.token_hex(32)
values = {
    "LEADMAP_RUNTIME_ROOT": str(root),
    "LEADMAP_PGDATA": str(root / "pgdata"),
    "LEADMAP_PGSOCKET": str(root / "pgsocket"),
    "LEADMAP_REDIS_DATA": str(root / "redis-data"),
    "LEADMAP_PGPORT": pg_port,
    "LEADMAP_REDISPORT": redis_port,
    "LEADMAP_APIPORT": api_port,
    "LEADMAP_AUTHPORT": auth_port,
    "LEADMAP_PG_CTL": str(pg_bin / "pg_ctl"),
    "LEADMAP_PSQL": str(pg_bin / "psql"),
    "LEADMAP_REDIS_CLI": str(redis_bin / "redis-cli"),
    "LEADMAP_REDIS_SERVER": str(redis_bin / "redis-server"),
    "LEADMAP_MIGRATOR_PASSWORD": migrator_password,
    "LEADMAP_APP_PASSWORD": app_password,
    "LEADMAP_REGIONAL_OPERATOR_PASSWORD": regional_operator_password,
    "LEADMAP_TEST_DB_PASSWORD": secrets.token_hex(32),
    "LEADMAP_MIGRATOR_DATABASE_URL": f"postgresql+asyncpg://leadmap_migrator:{migrator_password}@127.0.0.1:{pg_port}/leadmap_e2e",
    "LEADMAP_APP_DATABASE_URL": f"postgresql+asyncpg://leadmap_app:{app_password}@127.0.0.1:{pg_port}/leadmap_e2e",
    "LEADMAP_REGIONAL_OPERATOR_DATABASE_URL": f"postgresql+asyncpg://leadmap_regional_operator:{regional_operator_password}@127.0.0.1:{pg_port}/leadmap_e2e",
    "SUPABASE_URL": f"http://127.0.0.1:{auth_port}",
    "SUPABASE_JWT_SECRET": secrets.token_urlsafe(48),
    "ENCRYPTION_KEY": secrets.token_hex(32),
    "REDIS_URL": f"redis://127.0.0.1:{redis_port}/0",
    "MOCK_DATA_MODE": "true",
    "GOOGLE_PLACES_STORAGE_APPROVED": "false",
    "MAX_SCAN_RESULTS": "60",
    "OVERTURE_ENABLED": os.environ.get("OVERTURE_ENABLED", "true"),
    "OVERTURE_RELEASE": os.environ.get("OVERTURE_RELEASE", "2026-11-18.0"),
    "OVERTURE_QUERY_TIMEOUT_SECONDS": os.environ.get("OVERTURE_QUERY_TIMEOUT_SECONDS", "45"),
    "SCAN_TIMEOUT_SECONDS": os.environ.get("SCAN_TIMEOUT_SECONDS", "120"),
    "ENRICHMENT_TIMEOUT_SECONDS": "3",
    "CORS_ORIGINS": f"http://127.0.0.1:{frontend_port}",
    "ENVIRONMENT": "integration",
    "LOG_LEVEL": "INFO",
    "VITE_API_URL": f"http://127.0.0.1:{api_port}",
    "VITE_SUPABASE_URL": f"http://127.0.0.1:{auth_port}",
    "VITE_SUPABASE_ANON_KEY": f"local-fixture-{secrets.token_hex(12)}",
    "LEADMAP_FRONTEND_URL": f"http://127.0.0.1:{frontend_port}",
    "LEADMAP_FRONTEND_ORIGIN": f"http://127.0.0.1:{frontend_port}",
    "LEADMAP_API_URL": f"http://127.0.0.1:{api_port}",
    "LEADMAP_AUTH_URL": f"http://127.0.0.1:{auth_port}",
    "LEADMAP_EVIDENCE_DIR": str(root / "evidence"),
    "LEADMAP_TEST_AUTH_PASSWORD": secrets.token_urlsafe(32),
    "LEADMAP_TEST_USER_A_ID": str(uuid.uuid4()),
    "LEADMAP_TEST_USER_B_ID": str(uuid.uuid4()),
    "LEADMAP_TEST_USER_C_ID": str(uuid.uuid4()),
    "LEADMAP_TEST_USER_D_ID": str(uuid.uuid4()),
    "LEADMAP_TEST_USER_A_EMAIL": "alice@example.com",
    "LEADMAP_TEST_USER_B_EMAIL": "bob@example.com",
    "LEADMAP_TEST_USER_C_EMAIL": "carol@example.com",
    "LEADMAP_TEST_USER_D_EMAIL": "dana@example.com",
    "LEADMAP_CELERY_VISIBILITY_TIMEOUT": "5",
    "PUPPETEER_EXECUTABLE_PATH": str(chrome),
}
values["DATABASE_URL"] = values["LEADMAP_APP_DATABASE_URL"]
(root / "runtime.env").write_text(
    "".join(f"{key}={shlex.quote(value)}\n" for key, value in values.items()), encoding="utf-8"
)
(root / "runtime.env").chmod(0o600)

pgpass = root / "pgpass"
pgpass.write_text(
    f"127.0.0.1:{pg_port}:*:*:{migrator_password}\n"
    f"localhost:{pg_port}:*:*:{migrator_password}\n",
    encoding="utf-8",
)
pgpass.chmod(0o600)

(root / "roles.sql").write_text(
    "CREATE ROLE leadmap_regional_index_ingestor NOLOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB NOINHERIT NOBYPASSRLS;\n"
    "CREATE ROLE leadmap_migrator LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB NOINHERIT NOBYPASSRLS PASSWORD '"
    + migrator_password
    + "';\nCREATE ROLE leadmap_app LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB NOINHERIT NOBYPASSRLS PASSWORD '"
    + app_password
    + "';\nCREATE ROLE leadmap_regional_operator LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS PASSWORD '"
    + regional_operator_password
    + "';\n",
    encoding="utf-8",
)
(root / "roles.sql").chmod(0o600)
