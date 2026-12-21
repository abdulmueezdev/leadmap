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
    pilot_authorization_status,
    regional_index_status,
)
from app.services.regional_index_manager import (
    _source_policy_status,
    refresh_index,
    rollback_index,
    shutdown_pilot,
    prune_expired,
    check_source_eligibility,
    validate_local_writer_url,
    writer_preflight,
)
from app.services.regional_storage import verify_pilot_storage
from app.services.regional_storage import PILOT_PATHS
from app.core.config import settings


def _print(payload: dict) -> None:
    print(json.dumps(payload, sort_keys=True, separators=(",", ":")))


async def _admin(action: str) -> dict:
    url = validate_local_writer_url(os.environ.get(
        "LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL",
    ))
    engine = create_async_engine(url, pool_pre_ping=True,
                                 connect_args={"timeout": 5, "command_timeout": 15})
    try:
        await writer_preflight(engine, require_storage=action not in {"prune", "shutdown"})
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


async def _dry_run_preflight(release: str) -> dict:
    authorization_ok, authorization_code = pilot_authorization_status(PILOT_AUTHORIZATION_FILE)
    source_ok, source_code = _source_policy_status(release)
    storage = verify_pilot_storage()
    features_ok = settings.REGIONAL_INDEX_ENABLED and settings.OVERTURE_ENABLED
    database = {
        "connectivity": "not_configured",
        "identity": "not_verified",
        "role": "not_verified",
        "rls": "not_verified",
        "storage_attestation": "not_verified",
    }
    writer_url = os.environ.get("LEADMAP_REGIONAL_INDEX_WRITER_DATABASE_URL")
    if writer_url:
        try:
            url = validate_local_writer_url(writer_url)
            engine = create_async_engine(url, pool_pre_ping=True,
                                         connect_args={"timeout": 5, "command_timeout": 15})
            try:
                ready = await writer_preflight(engine)
            finally:
                await engine.dispose()
            database = {
                "connectivity": ready["database_connectivity"],
                "identity": ready["database_identity"],
                "role": ready["role_status"],
                "rls": ready["rls_status"],
                "storage_attestation": ready["database_storage_attestation"],
            }
        except RegionalIndexError as exc:
            database["connectivity"] = (
                "verified" if exc.code in {
                    "regional_index_writer_identity_unverified",
                    "regional_index_writer_role_unscoped",
                    "regional_index_writer_rls_unverified",
                    "regional_index_writer_storage_unverified",
                } else "blocked"
            )
            failed_component = {
                "regional_index_writer_identity_unverified": "identity",
                "regional_index_writer_role_unscoped": "role",
                "regional_index_writer_rls_unverified": "rls",
                "regional_index_writer_storage_unverified": "storage_attestation",
            }.get(exc.code)
            if failed_component:
                database[failed_component] = "blocked"
            database["failure_code"] = exc.code
    ready = bool(
        authorization_ok and source_ok
        and storage["storage_status"] == "verified"
        and storage["retention_copy_status"] == "verified"
        and database["connectivity"] == "verified"
        and database["identity"] == "verified_isolated_pilot"
        and database["role"] == "scoped_operator_and_ingestor_verified"
        and database["rls"] == "verified"
        and database["storage_attestation"] == "verified"
        and features_ok
    )
    return {
        "action": "refresh",
        "mode": "dry_run",
        "release": release,
        "schema_version": APPROVED_RELEASE_SCHEMAS.get(release),
        "owner_approval": "verified" if authorization_ok else authorization_code,
        "source_policy": "verified" if source_ok else source_code,
        "actual_storage": storage,
        "database": database,
        "feature_configuration": "enabled" if features_ok else "disabled",
        "real_ingestion_ready": ready,
        "query_started": False,
        "records_persisted": 0,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("refresh", "source-check", "status", "rollback", "prune", "shutdown"))
    parser.add_argument("--release", choices=sorted(APPROVED_RELEASE_SCHEMAS),
                        default="2026-11-18.0")
    parser.add_argument("--execute", action="store_true",
                        help="Run a transient source-check, or perform a real refresh after all authorization checks.")
    parser.add_argument("--workspace", type=Path,
                        default=PILOT_PATHS["stage"])
    args = parser.parse_args()

    try:
        if args.action == "source-check":
            if not args.execute:
                raise RegionalIndexError("regional_index_source_check_requires_execute")
            result = asyncio.run(check_source_eligibility(args.release))
            _print(result)
            return 0 if result["source_eligibility_resolved"] else 2
        if args.action == "refresh" and not args.execute:
            result = asyncio.run(_dry_run_preflight(args.release))
            _print(result)
            return 0 if result["real_ingestion_ready"] else 2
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
