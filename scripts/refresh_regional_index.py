#!/usr/bin/env python3
"""Manual, pinned-release control for the Lahore regional pilot index."""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
# Read-only dry runs and admin actions use the explicit writer URL below; a
# non-connecting placeholder keeps Pydantic settings import from requiring the
# application's normal database URL before the CLI mode is known.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/leadmap_dry_run")

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.services.regional_discovery import (
    APPROVED_RELEASE_SCHEMAS,
    PILOT_AUTHORIZATION_FILE,
    RegionalIndexError,
    filevault_status,
    pilot_authorization_status,
    regional_index_status,
)
from app.services.regional_index_manager import (
    refresh_index,
    rollback_index,
    shutdown_pilot,
    prune_expired,
    validate_local_writer_url,
    writer_preflight,
)


def _print(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")))


async def _admin(action: str) -> dict:
    url = validate_local_writer_url(os.environ.get(
        "LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL",
    ))
    engine = create_async_engine(url, pool_pre_ping=True,
                                 connect_args={"timeout": 5, "command_timeout": 15})
    try:
        await writer_preflight(engine)
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        if action == "status":
            async with sessions() as db:
                status = await regional_index_status(db)
            return {"status": "checked", "regional_index": status}
        if action == "rollback":
            return await rollback_index(sessions)
        if action == "prune":
            return await prune_expired(sessions)
        if action == "shutdown":
            return await shutdown_pilot(sessions)
        raise RegionalIndexError("regional_index_admin_action_invalid")
    finally:
        await engine.dispose()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("refresh", "status", "rollback", "prune", "shutdown"))
    parser.add_argument("--release", choices=sorted(APPROVED_RELEASE_SCHEMAS),
                        default="2026-11-18.0")
    parser.add_argument("--execute", action="store_true",
                        help="Perform the real public Overture extraction after local authorization checks.")
    parser.add_argument("--workspace", type=Path,
                        default=Path.home() / "Library/Application Support/LeadMap/phase3g-stage")
    args = parser.parse_args()

    try:
        if args.action == "refresh" and not args.execute:
            auth_ok, auth_status = pilot_authorization_status(PILOT_AUTHORIZATION_FILE)
            storage_ok, storage_status = filevault_status()
            _print({
                "action": "refresh",
                "mode": "dry_run",
                "release": args.release,
                "schema_version": APPROVED_RELEASE_SCHEMAS[args.release],
                "authorization_status": auth_status,
                "storage_status": storage_status,
                "real_ingestion_ready": bool(auth_ok and storage_ok),
                "query_started": False,
                "records_persisted": 0,
            })
            return 0 if auth_ok and storage_ok else 2
        if args.action == "refresh":
            result = asyncio.run(refresh_index(args.release, args.workspace))
        else:
            result = asyncio.run(_admin(args.action))
        _print(result)
        return 0
    except RegionalIndexError as exc:
        _print({"action": args.action, "status": "blocked", "code": exc.code,
                "metadata": exc.metadata})
        return 2


if __name__ == "__main__":  # pragma: no cover - command line entry point
    raise SystemExit(main())
