#!/usr/bin/env python3
"""Create a short-lived storage attestation for the isolated regional pilot.

The script prints only sanitized readiness facts. It never prints the database
URL, passwords, data directory, volume identifier, or filesystem paths.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
from pathlib import Path
import sys
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/leadmap_dry_run")

from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.services.regional_index_manager import validate_local_writer_url
from app.services.regional_storage import PILOT_PATHS, PILOT_ROOT, verify_pilot_storage


EXPECTED_DATABASE = "leadmap_phase3g_pilot"


def _json(payload: dict[str, Any]) -> None:
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")))


def _resolved_directory(value: str) -> Path:
    raw = Path(value)
    if not raw.is_absolute():
        raise ValueError("database_directory_not_absolute")
    resolved = raw.resolve(strict=True)
    if not resolved.is_dir() or resolved != raw:
        raise ValueError("database_directory_resolution_invalid")
    return resolved


async def _attest(execute: bool) -> tuple[dict[str, Any], int]:
    raw_url = os.environ.get("LEADMAP_REGIONAL_ADMIN_DATABASE_URL")
    if not raw_url:
        return {"status": "blocked", "code": "admin_database_not_configured"}, 2
    try:
        url = validate_local_writer_url(raw_url)
    except Exception as exc:
        return {"status": "blocked", "code": getattr(exc, "code", "database_url_invalid")}, 2
    engine = create_async_engine(url, pool_pre_ping=True,
                                 connect_args={"timeout": 5, "command_timeout": 15})
    try:
        async with engine.connect() as connection:
            identity = (await connection.execute(text("""
                SELECT current_user, current_database(),
                       coalesce(host(inet_server_addr()), 'unix_socket'),
                       coalesce((SELECT rolsuper FROM pg_roles WHERE rolname = current_user), false),
                       current_setting('data_directory'),
                       current_setting('temp_tablespaces'),
                       current_setting('log_directory'),
                       current_setting('listen_addresses'),
                       current_setting('port')
            """))).one()
            current_user, database, server, is_superuser, data_dir_raw, temp_tablespaces, log_directory, listen_addresses, port = identity
            if database != EXPECTED_DATABASE:
                return {"status": "blocked", "code": "database_identity_mismatch"}, 2
            if server not in {"127.0.0.1", "::1", "unix_socket"} or not is_superuser:
                return {"status": "blocked", "code": "admin_identity_or_locality_unverified"}, 2
            if listen_addresses not in {"127.0.0.1", "::1", "localhost", "127.0.0.1,::1", "localhost,127.0.0.1"}:
                return {"status": "blocked", "code": "database_listen_scope_unverified"}, 2
            if int(port) != int(os.environ.get("LEADMAP_REGIONAL_DATABASE_PORT", "48471")):
                return {"status": "blocked", "code": "database_port_unexpected"}, 2

            try:
                data_directory = _resolved_directory(data_dir_raw)
            except (OSError, ValueError):
                return {"status": "blocked", "code": "database_directory_resolution_invalid"}, 2
            wal_directory = data_directory / "pg_wal"
            temp_paths: dict[str, Path] = {}
            if temp_tablespaces.strip():
                rows = (await connection.execute(text("""
                    SELECT spcname, pg_tablespace_location(oid)
                    FROM pg_tablespace
                    WHERE spcname = ANY(string_to_array(:names, ','))
                """), {"names": temp_tablespaces})).all()
                if len(rows) != len([name for name in temp_tablespaces.split(",") if name]):
                    return {"status": "blocked", "code": "temporary_tablespace_unresolved"}, 2
                temp_paths = {f"temporary_tablespace_{index}": Path(path)
                              for index, (_, path) in enumerate(rows) if path}
            tablespace_rows = (await connection.execute(text("""
                SELECT spcname, pg_tablespace_location(oid)
                FROM pg_tablespace
                WHERE spcname NOT IN ('pg_default', 'pg_global')
            """))).all()
            tablespace_paths = {
                f"tablespace_{index}": Path(path)
                for index, (_, path) in enumerate(tablespace_rows) if path
            }
            for name, path in temp_paths.items():
                if not path.is_absolute():
                    return {"status": "blocked", "code": "temporary_tablespace_not_absolute"}, 2
            if any(not path.is_absolute() for path in tablespace_paths.values()):
                return {"status": "blocked", "code": "tablespace_not_absolute"}, 2

            log_path = Path(log_directory)
            if not log_path.is_absolute():
                log_path = data_directory / log_path
            paths = {
                **PILOT_PATHS,
                "database": data_directory,
                "wal": wal_directory,
                "temporary": temp_paths.get("temporary_tablespace_0", data_directory / "base"),
                "logs": log_path.resolve(strict=True),
            }
            paths.update(temp_paths)
            paths.update(tablespace_paths)
            credential_files = tuple(
                path for path in PILOT_PATHS["credentials"].iterdir()
                if path.is_file() or path.is_symlink()
            ) if PILOT_PATHS["credentials"].is_dir() else ()
            facts = verify_pilot_storage(
                paths, credential_files=credential_files, pilot_root=PILOT_ROOT,
            )
            ready = bool(
                facts["storage_status"] == "verified"
                and facts["retention_copy_status"] == "verified"
            )
            payload = {
                "status": "ready" if ready else "blocked",
                "database_connectivity": "verified",
                "database_identity": "verified_isolated_pilot" if database == EXPECTED_DATABASE else "blocked",
                "database_superuser": "verified_local_admin" if is_superuser else "blocked",
                "database_listener": "loopback_only" if server in {"127.0.0.1", "::1", "unix_socket"} else "blocked",
                "storage_status": facts["storage_status"],
                "retention_copy_status": facts["retention_copy_status"],
                "path_checks": facts["directory_checks"],
                "time_machine_status": facts["backup_status"],
                "attestation_written": False,
            }
            if not execute:
                return payload, 0 if ready else 2
            if not ready:
                return payload, 2
            await connection.execute(text("""
                INSERT INTO public.regional_storage_attestations (
                    id, data_directory, volume_uuid, device_identifier, device_number,
                    filevault_enabled, internal_apfs, paths_verified,
                    retention_copy_verified, verified_at
                ) VALUES (
                    1, :data_directory, :volume_uuid, :device_identifier, :device_number,
                    true, true, true, true, now()
                ) ON CONFLICT (id) DO UPDATE SET
                    data_directory = EXCLUDED.data_directory,
                    volume_uuid = EXCLUDED.volume_uuid,
                    device_identifier = EXCLUDED.device_identifier,
                    device_number = EXCLUDED.device_number,
                    filevault_enabled = EXCLUDED.filevault_enabled,
                    internal_apfs = EXCLUDED.internal_apfs,
                    paths_verified = EXCLUDED.paths_verified,
                    retention_copy_verified = EXCLUDED.retention_copy_verified,
                    verified_at = EXCLUDED.verified_at
            """), {
                "data_directory": data_dir_raw,
                "volume_uuid": facts["volume_uuid"],
                "device_identifier": facts["device"],
                "device_number": facts["device_number"],
            })
            await connection.commit()
            payload["attestation_written"] = True
            return payload, 0
    except Exception as exc:
        return {"status": "blocked", "code": f"attestation_failed_{type(exc).__name__}"}, 2
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--execute", action="store_true",
                        help="Write the one-row attestation only after every storage gate is verified.")
    args = parser.parse_args()
    payload, code = asyncio.run(_attest(args.execute))
    _json(payload)
    return code


if __name__ == "__main__":  # pragma: no cover - command line entry point
    raise SystemExit(main())
