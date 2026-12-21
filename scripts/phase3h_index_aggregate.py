#!/usr/bin/env python3
"""Print aggregate-only Lahore pilot availability facts for Phase 3H.

Requires the private regional database environment to be loaded. No business
rows, names, contact values, URLs, provider identifiers, credentials, or paths
are selected or printed.
"""
from __future__ import annotations

import asyncio
import json
import os
import sys
from collections import OrderedDict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "backend"))
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://127.0.0.1/leadmap_dry_run")

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.models.all_models import RegionalIndexControl, RegionalIndexEntry
from app.services.overture_places import CATEGORY_MAP
from app.services.regional_discovery import regional_index_status
from app.services.regional_index_manager import validate_local_writer_url


async def main() -> None:
    raw = os.environ.get("LEADMAP_REGIONAL_ADMIN_DATABASE_URL")
    url = validate_local_writer_url(raw)
    engine = create_async_engine(url, pool_pre_ping=True,
                                 connect_args={"timeout": 5, "command_timeout": 15})
    try:
        sessions = async_sessionmaker(engine, expire_on_commit=False)
        async with sessions() as db:
            index_status = await regional_index_status(db)
            revision_id = await db.scalar(select(RegionalIndexControl.current_revision_id).where(
                RegionalIndexControl.location_id == "lahore_pk"))
            if not revision_id or index_status.get("status") != "ready":
                raise RuntimeError("active_lahore_index_not_ready")
            scope = RegionalIndexEntry.revision_id == revision_id
            row = (await db.execute(select(
                func.count().label("total"),
                func.count().filter(RegionalIndexEntry.website.is_not(None)).label("website_present"),
                func.count().filter(RegionalIndexEntry.website.is_(None)).label("website_unknown"),
                func.count().filter(func.cardinality(RegionalIndexEntry.website_candidates) > 0).label("website_candidates"),
                func.count().filter(RegionalIndexEntry.phone.is_not(None)).label("phone_present"),
                func.count().filter(func.cardinality(RegionalIndexEntry.phone_candidates) > 0).label("phone_candidates"),
                func.count().filter(RegionalIndexEntry.website.is_not(None) & RegionalIndexEntry.phone.is_not(None)).label("website_and_phone"),
                func.count().filter(RegionalIndexEntry.website.is_(None) & RegionalIndexEntry.phone.is_(None)).label("neither_website_nor_phone"),
                func.count().filter(RegionalIndexEntry.website.is_not(None) & (func.jsonb_array_length(RegionalIndexEntry.website_source_provenance) > 0)).label("websites_with_field_provenance"),
                func.count().filter(RegionalIndexEntry.phone.is_not(None) & (func.jsonb_array_length(RegionalIndexEntry.phone_source_provenance) > 0)).label("phones_with_field_provenance"),
            ).where(scope))).mappings().one()
            primary_rows = (await db.execute(select(
                RegionalIndexEntry.primary_category, func.count()
            ).where(scope).group_by(RegionalIndexEntry.primary_category)
             .order_by(func.count().desc(), RegionalIndexEntry.primary_category))).all()
            primary = OrderedDict((name, int(count)) for name, count in primary_rows)
            supported = OrderedDict()
            for category, terms in CATEGORY_MAP.items():
                metrics = (await db.execute(select(
                    func.count().label("total"),
                    func.count().filter(RegionalIndexEntry.website.is_not(None)).label("website_present"),
                    func.count().filter(RegionalIndexEntry.website.is_(None)).label("website_unknown"),
                    func.count().filter(RegionalIndexEntry.phone.is_not(None)).label("phone_present"),
                    func.count().filter(RegionalIndexEntry.operating_status == "open").label("open"),
                    func.count().filter(RegionalIndexEntry.operating_status == "unknown").label("operating_status_unknown"),
                ).where(scope, RegionalIndexEntry.category_terms.overlap(list(terms))))).mappings().one()
                supported[category] = {key: int(value) for key, value in metrics.items()}
            operating_rows = (await db.execute(select(
                RegionalIndexEntry.operating_status, func.count()
            ).where(scope).group_by(RegionalIndexEntry.operating_status))).all()
            output = {
                "status": "aggregate_only",
                "index": {
                    "location_id": index_status.get("location_id"),
                    "release": index_status.get("release"),
                    "schema_version": index_status.get("schema_version"),
                    "record_count": index_status.get("record_count"),
                    "status": index_status.get("status"),
                },
                "availability": {key: int(value) for key, value in row.items()},
                "supported_category_counts": supported,
                "primary_category_counts": primary,
                "operating_status_counts": {key: int(value) for key, value in operating_rows},
                "schema_limitations": {
                    "provider_email_field": "not_collected",
                    "official_website_identity": "not_established_by_provider_presence",
                    "website_absence": "not_established_by_unknown_status",
                    "contact_consent": "not_inferred_from_public_business_phone_or_website",
                },
            }
            print(json.dumps(output, sort_keys=True, separators=(",", ":")))
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
