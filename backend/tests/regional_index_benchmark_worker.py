"""Aggregate-only synthetic local-index process benchmark worker."""

from __future__ import annotations

import asyncio
import json
import os
import statistics
import sys
import time
from uuid import UUID

from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.services.regional_discovery import search_many


async def run(user_id: UUID, count: int) -> dict[str, object]:
    engine = create_async_engine(os.environ["DATABASE_URL"], pool_size=1, max_overflow=0)
    sessions = async_sessionmaker(engine, expire_on_commit=False)
    elapsed: list[float] = []
    try:
        for _ in range(count):
            async with sessions() as db:
                db.info["rls_user_id"] = str(user_id)
                started = time.perf_counter()
                rows, metadata = await search_many(
                    db,
                    user_id,
                    ["dentists"],
                    "lahore_pk",
                    20,
                    research_service="new_website_development",
                    storage_checker=lambda: (True, "synthetic"),
                    authorization_checker=lambda: (True, "synthetic"),
                )
                elapsed.append(time.perf_counter() - started)
                if (len(rows) != 20 or metadata.get("tenant_suppressed_exclusions") != 2
                        or metadata.get("genuine_exhaustion") is not False
                        or metadata.get("eligible_candidates_ranked") != 2000
                        or metadata.get("candidates_examined") != 2002
                        or metadata.get("ranking_before_result_limit") is not True):
                    raise RuntimeError("synthetic_benchmark_assertion_failed")
    finally:
        await engine.dispose()
    return {
        "runs": count,
        "returned_per_run": 20,
        "suppressed_per_run": 2,
        "candidates_examined_per_run": 2002,
        "eligible_candidates_ranked_per_run": 2000,
        "ranking_before_result_limit": True,
        "median_index_seconds": round(statistics.median(elapsed), 5),
        "max_index_seconds": round(max(elapsed), 5),
    }


if __name__ == "__main__":
    result = asyncio.run(run(UUID(os.environ["LEADMAP_TEST_USER_A_ID"]), int(sys.argv[1])))
    print(json.dumps(result, sort_keys=True))
