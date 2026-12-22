#!/usr/bin/env python3
"""Check or start the existing authorized Lahore pilot without querying provider data.

This command reads the private regional-db.env only after verifying its owner,
mode, regular-file status, and non-symlink path. Credentials and subprocess
output are never printed or persisted. The `migrate` command applies repository
Alembic migrations to the already-existing pilot database; it never initializes
or resets that database.
"""

from __future__ import annotations

import argparse
import json
import os
import platform
import re
import shlex
import socket
import stat
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
sys.path.insert(0, str(BACKEND))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/leadmap_readiness_placeholder")

from app.services.regional_discovery import PILOT_AUTHORIZATION_FILE
from app.services.regional_index_manager import APPROVED_RELEASE_SCHEMAS
from app.services.regional_storage import PILOT_PATHS, PILOT_ROOT, verify_pilot_storage

PRIVATE_CONFIG = PILOT_ROOT / "credentials" / "regional-db.env"
PG_BIN = ROOT / ".toolchains" / "postgresql-16.16" / "bin"
PGDATA = PILOT_PATHS["database"]
PGPORT = 48471
EXPECTED_INDEX_COUNT = 1995
EXPECTED_RELEASE = "2026-11-18.0"
REQUIRED_SETTINGS = (
    "LEADMAP_REGIONAL_ADMIN_DATABASE_URL",
    "LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL",
)


class ReadinessError(RuntimeError):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


def _emit(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")))


def _private_file(path: Path) -> bool:
    try:
        if path.is_symlink() or not path.is_file():
            return False
        info = path.stat()
        return info.st_uid == os.getuid() and stat.S_IMODE(info.st_mode) & 0o077 == 0
    except OSError:
        return False


def _read_private_config() -> dict[str, str]:
    try:
        if PRIVATE_CONFIG.is_symlink() or not PRIVATE_CONFIG.is_file():
            raise ReadinessError("private_runtime_config_missing_or_symlinked")
        info = PRIVATE_CONFIG.stat()
        if info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) & 0o077:
            raise ReadinessError("private_runtime_config_permissions_unverified")
        flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0)
        descriptor = os.open(PRIVATE_CONFIG, flags)
        with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
            contents = stream.read(64 * 1024 + 1)
    except ReadinessError:
        raise
    except OSError as exc:
        raise ReadinessError("private_runtime_config_unreadable") from exc
    if len(contents) > 64 * 1024:
        raise ReadinessError("private_runtime_config_too_large")
    values: dict[str, str] = {}
    for raw_line in contents.splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[7:].lstrip()
        key, separator, raw_value = line.partition("=")
        if not separator or not re.fullmatch(r"[A-Z][A-Z0-9_]{1,100}", key.strip()):
            raise ReadinessError("private_runtime_config_format_invalid")
        key = key.strip()
        try:
            parts = shlex.split(raw_value.strip(), posix=True)
        except ValueError as exc:
            raise ReadinessError("private_runtime_config_format_invalid") from exc
        if len(parts) > 1:
            raise ReadinessError("private_runtime_config_format_ambiguous")
        value = parts[0] if parts else ""
        if not value or key in values:
            raise ReadinessError("private_runtime_config_duplicate_or_empty")
        values[key] = value
    missing = [key for key in REQUIRED_SETTINGS if not values.get(key)]
    if missing:
        raise ReadinessError("private_runtime_config_incomplete")
    configured_port = values.get("LEADMAP_REGIONAL_DATABASE_PORT", str(PGPORT))
    if configured_port != str(PGPORT):
        raise ReadinessError("database_port_unexpected")
    return values


def _run(argv: list[str], *, env: dict[str, str] | None = None, cwd: Path | None = None,
         timeout: float = 20) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(argv, cwd=str(cwd) if cwd else None, env=env,
                              capture_output=True, text=True, timeout=timeout, check=False)
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise ReadinessError(f"command_unavailable_{Path(argv[0]).name}") from exc


def _parse_json_result(result: subprocess.CompletedProcess[str], code: str) -> dict[str, Any]:
    if result.returncode != 0:
        try:
            payload = json.loads(result.stdout)
            reason = payload.get("code") if isinstance(payload, dict) else None
        except (ValueError, TypeError):
            reason = None
        if isinstance(reason, str) and re.fullmatch(r"[a-z0-9_]{1,80}", reason):
            raise ReadinessError(reason)
        raise ReadinessError(code)
    try:
        value = json.loads(result.stdout)
    except (ValueError, TypeError) as exc:
        raise ReadinessError(code) from exc
    if not isinstance(value, dict):
        raise ReadinessError(code)
    return value


def _check_host() -> dict[str, Any]:
    if platform.system() != "Darwin" or platform.machine() != "arm64":
        raise ReadinessError("authorized_mac_unavailable")
    if not PILOT_ROOT.exists() or PILOT_ROOT.is_symlink() or not PILOT_ROOT.is_dir():
        raise ReadinessError("pilot_storage_directory_unavailable")
    root_stat = PILOT_ROOT.stat()
    if root_stat.st_uid != os.getuid() or stat.S_IMODE(root_stat.st_mode) & 0o077:
        raise ReadinessError("pilot_storage_permissions_unverified")
    values = _read_private_config()
    credentials = tuple(
        path for path in PILOT_PATHS["credentials"].iterdir()
        if path.is_file() or path.is_symlink()
    )
    storage = verify_pilot_storage(credential_files=credentials, pilot_root=PILOT_ROOT)
    if storage["storage_status"] != "verified" or storage["retention_copy_status"] != "verified":
        raise ReadinessError("pilot_storage_or_retention_unverified")
    runtime = _run([str(PG_BIN / "pg_ctl"), "--version"], timeout=5)
    match = re.search(r"PostgreSQL\) (\d+\.\d+)(?:\s|$)", runtime.stdout) if runtime.returncode == 0 else None
    if not match or match.group(1) != "16.16":
        raise ReadinessError("bundled_postgresql_version_unverified")
    data_version = PGDATA / "PG_VERSION"
    try:
        version_file_ok = (not data_version.is_symlink() and data_version.is_file()
                           and data_version.stat().st_uid == os.getuid()
                           and data_version.read_text(encoding="ascii").strip() == "16")
    except OSError:
        version_file_ok = False
    if not version_file_ok:
        raise ReadinessError("existing_database_directory_unverified")
    return {"values": values, "storage": storage,
            "result": {"platform": "authorized_mac_arm64", "pilot_directory": "verified_private",
                       "runtime_config": "verified_private", "postgresql_runtime": "verified_16_16",
                       "storage_encryption": "verified", "retention_copy": "verified"}}


def _database_running() -> bool:
    result = _run([str(PG_BIN / "pg_ctl"), "-D", str(PGDATA), "status"], timeout=5)
    return result.returncode == 0


def _port_is_open() -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as client:
        client.settimeout(0.35)
        return client.connect_ex(("127.0.0.1", PGPORT)) == 0


def _safe_start() -> str:
    if _database_running():
        return "already_running"
    if _port_is_open():
        raise ReadinessError("expected_loopback_port_occupied")
    os.umask(0o077)
    log_path = PILOT_PATHS["logs"] / "postgresql-start.log"
    result = _run([
        str(PG_BIN / "pg_ctl"), "-D", str(PGDATA), "-l", str(log_path),
        "-o", f"-h 127.0.0.1 -p {PGPORT} -k {PILOT_PATHS['socket']}", "-w", "-t", "15", "start",
    ], timeout=25, env={"PATH": "/usr/bin:/bin:/usr/sbin:/sbin"})
    if result.returncode != 0 or not _database_running():
        raise ReadinessError("existing_database_start_failed")
    return "started_existing_database"


def _tool_env(values: dict[str, str]) -> dict[str, str]:
    env = os.environ.copy()
    env.update(values)
    env["LEADMAP_REGIONAL_DATABASE_PORT"] = str(PGPORT)
    env.setdefault("DATABASE_URL", values.get("LEADMAP_MIGRATOR_DATABASE_URL")
                   or values["LEADMAP_REGIONAL_ADMIN_DATABASE_URL"])
    return env


def _check_migrations(values: dict[str, str], *, apply: bool = False) -> None:
    env = _tool_env(values)
    migration_url = values.get("LEADMAP_MIGRATOR_DATABASE_URL") or values["LEADMAP_REGIONAL_ADMIN_DATABASE_URL"]
    env["DATABASE_URL"] = migration_url
    if apply:
        result = _run([sys.executable, "-m", "alembic", "upgrade", "head"],
                      env=env, cwd=BACKEND, timeout=90)
        if result.returncode != 0:
            raise ReadinessError("additive_database_migration_failed")
    heads = _run([sys.executable, "-m", "alembic", "heads"], env=env, cwd=BACKEND, timeout=30)
    current = _run([sys.executable, "-m", "alembic", "current"], env=env, cwd=BACKEND, timeout=30)
    head_revisions = set(re.findall(r"\b[0-9a-f]{12}\b", heads.stdout)) if heads.returncode == 0 else set()
    current_revisions = set(re.findall(r"\b[0-9a-f]{12}\b", current.stdout)) if current.returncode == 0 else set()
    if not head_revisions or len(head_revisions) != 1 or current_revisions != head_revisions:
        raise ReadinessError("database_migrations_not_current")
    check = _run([sys.executable, "-m", "alembic", "check"], env=env, cwd=BACKEND, timeout=45)
    if check.returncode != 0:
        raise ReadinessError("database_schema_check_failed")


def _preflight(values: dict[str, str]) -> tuple[dict[str, Any], dict[str, Any]]:
    env = _tool_env(values)
    attest = _parse_json_result(
        _run([sys.executable, str(ROOT / "scripts" / "attest_regional_storage.py"), "--execute"],
             env=env, cwd=ROOT, timeout=30),
        "storage_attestation_failed",
    )
    if attest.get("status") != "ready" or attest.get("attestation_written") is not True:
        raise ReadinessError("storage_attestation_not_refreshed")
    preflight = _parse_json_result(
        _run([sys.executable, str(ROOT / "scripts" / "refresh_regional_index.py"),
              "refresh", "--release", EXPECTED_RELEASE], env=env, cwd=ROOT, timeout=35),
        "authorization_preflight_failed",
    )
    if preflight.get("query_started") is not False or preflight.get("records_persisted") != 0:
        raise ReadinessError("no_query_preflight_invariant_failed")
    if preflight.get("real_ingestion_ready") is not True:
        raise ReadinessError("authorization_preflight_blocked")
    index_result = _parse_json_result(
        _run([sys.executable, str(ROOT / "scripts" / "refresh_regional_index.py"), "status"],
             env=env, cwd=ROOT, timeout=35),
        "regional_index_status_unavailable",
    )
    index = index_result.get("regional_index", {})
    if (index.get("status") != "ready" or index.get("record_count") != EXPECTED_INDEX_COUNT
            or index.get("release") != EXPECTED_RELEASE or index.get("schema_version") != "v2.0.0"):
        raise ReadinessError("expected_lahore_index_not_ready")
    return preflight, index


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("ready", "start", "migrate"), nargs="?", default="ready")
    args = parser.parse_args()
    try:
        host = _check_host()
        service = "running"
        if args.action in {"start", "migrate"}:
            service = _safe_start()
        elif not _database_running():
            raise ReadinessError("existing_database_not_running_run_start")
        if not _database_running():
            raise ReadinessError("existing_database_not_running")
        if args.action == "migrate":
            _preflight(host["values"])
            _check_migrations(host["values"], apply=True)
        else:
            _check_migrations(host["values"])
        _preflight(host["values"])
        result = {**host["result"], "status": "ready", "postgresql_service": service,
                  "database_migrations": "current", "authorization_preflight": "passed",
                  "active_lahore_index_records": EXPECTED_INDEX_COUNT,
                  "storage_attestation": "refreshed", "query_started": False,
                  "records_persisted": 0}
        _emit(result)
        return 0
    except ReadinessError as exc:
        _emit({"status": "blocked", "code": exc.code, "query_started": False, "records_persisted": 0})
        return 2
    except Exception as exc:
        _emit({"status": "blocked", "code": f"readiness_failed_{type(exc).__name__}",
               "query_started": False, "records_persisted": 0})
        return 2


if __name__ == "__main__":  # pragma: no cover - CLI boundary
    raise SystemExit(main())
