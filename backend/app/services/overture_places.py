"""Bounded DuckDB adapter for the published Overture Places GeoParquet theme."""

from __future__ import annotations

import asyncio
import re
import shutil
import tempfile
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.core.config import settings
from app.services.data_policy import DataPolicyError, OVERTURE_SOURCE_LICENSES, evaluate_overture_sources
from app.services.discovery_locations import SearchLocation, get_location


class OvertureProviderError(Exception):
    def __init__(self, code: str):
        super().__init__(code)
        self.code = code


# Values are actual v2 taxonomy labels. Matching traverses the documented
# hierarchy, so broad categories such as restaurant include their descendants.
CATEGORY_MAP: dict[str, tuple[str, ...]] = {
    "dentists": ("dentist", "dental_clinic"),
    "restaurants": ("restaurant",),
    "cafes": ("cafe", "coffee_shop"),
    "plumbers": ("plumbing", "plumber"),
    "roofers": ("roofing", "roofer", "roofing_contractor"),
    "electricians": ("electrician",),
    "auto_repair": ("automotive_repair",),
    "gyms": ("gym",),
    "beauty_salons": ("beauty_salon",),
    "real_estate_agencies": ("real_estate_agent",),
}

CATEGORY_LABELS = {
    "dentists": "Dentists",
    "restaurants": "Restaurants",
    "cafes": "Cafes",
    "plumbers": "Plumbers",
    "roofers": "Roofers",
    "electricians": "Electricians",
    "auto_repair": "Auto repair shops",
    "gyms": "Gyms",
    "beauty_salons": "Beauty salons",
    "real_estate_agencies": "Real estate agencies",
}

_RELEASE_RE = re.compile(r"^20\d\d-\d\d-\d\d\.\d+$")
_SOURCE_TEMPLATE = "s3://overturemaps-us-west-2/release/{release}/theme=places/type=place/*"


def _first(values: Any) -> str | None:
    if not isinstance(values, (list, tuple)):
        return None
    return next((str(value).strip() for value in values if isinstance(value, str) and value.strip()), None)


def _valid_public_url(value: str | None) -> str | None:
    if not value:
        return None
    from urllib.parse import urlsplit

    parsed = urlsplit(value.strip())
    if parsed.scheme not in {"http", "https"} or not parsed.hostname or parsed.username or parsed.password:
        return None
    return value.strip()


def normalize_feature(row: dict[str, Any], release: str) -> dict[str, Any]:
    """Normalize a v2 Place while preserving source rights and unknown states."""
    feature_id = row.get("id")
    name = row.get("name")
    sources = row.get("sources")
    if not isinstance(feature_id, str) or not feature_id.strip() or not isinstance(name, str) or not name.strip():
        raise OvertureProviderError("provider_invalid_response")
    try:
        policy = evaluate_overture_sources(sources)
    except DataPolicyError as exc:
        raise OvertureProviderError(exc.code) from exc
    categories = row.get("categories") if isinstance(row.get("categories"), dict) else {}
    primary = row.get("primary_category")
    if not isinstance(primary, str) or not primary:
        raise OvertureProviderError("provider_invalid_response")
    secondary = categories.get("alternates")
    if not isinstance(secondary, list):
        secondary = []
    hierarchy = categories.get("hierarchy")
    if not isinstance(hierarchy, list):
        hierarchy = []
    secondary = list(dict.fromkeys(
        [value for value in secondary + hierarchy if isinstance(value, str) and value and value != primary]
    ))
    website = _valid_public_url(_first(row.get("websites")))
    phone = _first(row.get("phones"))
    socials = [_valid_public_url(url) for url in row.get("socials", []) if isinstance(url, str)] if isinstance(row.get("socials"), list) else []
    address = row.get("address") if isinstance(row.get("address"), dict) else {}
    latitude, longitude = row.get("latitude"), row.get("longitude")
    if latitude is not None and (not isinstance(latitude, (int, float)) or not -90 <= float(latitude) <= 90):
        raise OvertureProviderError("provider_invalid_response")
    if longitude is not None and (not isinstance(longitude, (int, float)) or not -180 <= float(longitude) <= 180):
        raise OvertureProviderError("provider_invalid_response")
    status = row.get("operating_status")
    if status == "permanently_closed":
        raise OvertureProviderError("provider_record_closed")
    if status not in {None, "open", "temporarily_closed"}:
        status = None
    return {
        "source_provider": "overture_places",
        "external_provider_id": feature_id,
        "google_place_id": None,
        "name": name.strip(),
        "formatted_address": address.get("freeform"),
        "city": address.get("locality"),
        "country": address.get("country"),
        "phone": phone,
        "website": website,
        "website_status": "present" if website else "unknown",
        "rating": None,
        "user_ratings_total": None,
        "place_types": [primary, *[value for value in secondary if isinstance(value, str)]],
        "primary_category": primary,
        "secondary_categories": [value for value in secondary if isinstance(value, str)],
        "latitude": float(latitude) if latitude is not None else None,
        "longitude": float(longitude) if longitude is not None else None,
        "provider_confidence": row.get("confidence") if isinstance(row.get("confidence"), (int, float)) else None,
        "operating_status": status or "unknown",
        "source_data_version": release,
        "source_provenance": {
            "provider": "overture_places",
            "release": release,
            "sources": sources,
            "source_datasets": policy["source_datasets"],
            "collection_method": "DuckDB remote GeoParquet query; Places theme only",
            "social_urls": socials,
            "field_states": {
                "name": "provider_supplied",
                "address": "provider_supplied" if address.get("freeform") else "unknown",
                "category": "provider_supplied",
                "location": "provider_bbox_center",
                "rating": "unknown",
                "review_count": "unknown",
                "website": "present" if website else "unknown",
                "phone": "present" if phone else "unknown",
            },
        },
        "applicable_licenses": policy["applicable_licenses"],
        "license_id": policy["license_id"],
        "attribution": policy["attribution"],
        "retention_allowed": policy["retention_allowed"],
        "analysis_allowed": policy["analysis_allowed"],
        "export_allowed": policy["export_allowed"],
        "field_states": {
            "name": "provider_supplied",
            "address": "provider_supplied" if address.get("freeform") else "unknown",
            "category": "provider_supplied",
            "location": "provider_bbox_center",
            "rating": "unknown",
            "review_count": "unknown",
            "website": "present" if website else "unknown",
            "phone": "present" if phone else "unknown",
        },
    }


def _safe_nested(row: Any) -> dict[str, Any]:
    if not isinstance(row, dict):
        return {}
    return row


class OverturePlacesProvider:
    def __init__(self, release: str | None = None, timeout_seconds: float | None = None):
        self.release = release or settings.OVERTURE_RELEASE
        self.timeout_seconds = timeout_seconds or settings.OVERTURE_QUERY_TIMEOUT_SECONDS
        if not _RELEASE_RE.fullmatch(self.release):
            raise OvertureProviderError("provider_release_invalid")

    def _query(
        self, category: str, location: SearchLocation, limit: int,
        connection_holder: dict[str, Any] | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        try:
            import duckdb
        except ImportError as exc:
            raise OvertureProviderError("provider_not_configured") from exc
        allowed = CATEGORY_MAP.get(category)
        if allowed is None:
            raise OvertureProviderError("provider_unsupported_category")
        temp_dir = Path(tempfile.mkdtemp(prefix="leadmap-overture-"))
        connection = None
        started = time.perf_counter()
        try:
            connection = duckdb.connect(":memory:")
            if connection_holder is not None:
                connection_holder["connection"] = connection
            connection.execute("SET memory_limit='512MB'")
            connection.execute("SET max_temp_directory_size='128MB'")
            connection.execute("SET threads=2")
            connection.execute(f"SET temp_directory='{temp_dir.as_posix()}'")
            connection.execute("SET http_timeout=15000")
            connection.execute("SET http_retries=1")
            connection.execute("SET s3_region='us-west-2'")
            connection.execute("SET enable_object_cache=true")
            connection.execute("INSTALL httpfs")
            connection.execute("LOAD httpfs")
            source = _SOURCE_TEMPLATE.format(release=self.release)
            allowed_sources = sorted(
                key for key, rule in OVERTURE_SOURCE_LICENSES.items()
                if rule.retention_allowed and rule.analysis_allowed and rule.export_allowed
            )
            source_sql = ", ".join("'" + value.replace("'", "''") + "'" for value in allowed_sources)
            query = f"""
                SELECT id, version, names.primary AS name, basic_category,
                       taxonomy.primary AS primary_category, taxonomy.alternates AS alternates,
                       taxonomy.hierarchy AS category_hierarchy,
                       confidence, websites, socials, phones, addresses[1] AS address,
                       sources, operating_status,
                       (bbox.ymin + bbox.ymax) / 2.0 AS latitude,
                       (bbox.xmin + bbox.xmax) / 2.0 AS longitude
                FROM read_parquet('{source}')
                WHERE bbox.xmin BETWEEN ? AND ?
                  AND bbox.ymin BETWEEN ? AND ?
                  AND addresses[1].country = ?
                  AND lower(addresses[1].locality) IN ({', '.join('?' for _ in location.localities)})
                  AND names.primary IS NOT NULL
                  AND taxonomy.primary IS NOT NULL
                  AND (
                    taxonomy.primary IN ({', '.join('?' for _ in allowed)})
                    OR list_has_any(taxonomy.hierarchy, ?)
                  )
                  AND operating_status IS DISTINCT FROM 'permanently_closed'
                  AND len(sources) > 0
                  AND len(list_filter(list_transform(sources, lambda source: lower(source.dataset)), lambda source: source IN ({source_sql}))) = len(sources)
                ORDER BY id
                LIMIT ?
            """
            west, south, east, north = location.bbox
            params = [west, east, south, north, location.country_code]
            params.extend(locality.casefold() for locality in location.localities)
            params.extend(allowed)
            params.extend([list(allowed), limit])
            raw = connection.execute(query, params).fetchall()
            columns = [column[0] for column in connection.description]
            rows: list[dict[str, Any]] = []
            duplicate_count = 0
            seen_ids: set[str] = set()
            for values in raw:
                row = dict(zip(columns, values))
                categories = {
                    "alternates": row.pop("alternates", None),
                    "hierarchy": row.pop("category_hierarchy", None),
                }
                row["categories"] = categories
                if isinstance(row.get("address"), dict) and row["address"].get("country") == location.country_code:
                    row["address"] = {**row["address"], "country": location.country}
                if row.get("id") in seen_ids:
                    duplicate_count += 1
                    continue
                seen_ids.add(row.get("id"))
                try:
                    rows.append(normalize_feature(row, self.release))
                except OvertureProviderError as exc:
                    if exc.code == "provider_record_closed":
                        continue
                    raise
            elapsed = time.perf_counter() - started
            try:
                temporary_files_bytes_at_query_end = sum(
                    item.stat().st_size for item in temp_dir.rglob("*") if item.is_file()
                )
            except OSError:
                temporary_files_bytes_at_query_end = None
            return rows[:limit], {
                "release": self.release,
                "query_seconds": round(elapsed, 3),
                "rows_examined": len(raw),
                "duplicates_removed": duplicate_count,
                "location_id": location.id,
                "bbox": list(location.bbox),
                "category": category,
                "network_bytes": None,
                "temporary_files_bytes_at_query_end": temporary_files_bytes_at_query_end,
            }
        except OvertureProviderError:
            raise
        except Exception as exc:
            message = str(exc).casefold()
            if "interrupt" in message or "interrupted" in message:
                raise OvertureProviderError("provider_query_interrupted") from exc
            if "timeout" in message or "timed out" in message:
                raise OvertureProviderError("provider_timeout") from exc
            raise OvertureProviderError("provider_unavailable") from exc
        finally:
            if connection is not None:
                if connection_holder is not None:
                    connection_holder.pop("connection", None)
                connection.close()
            shutil.rmtree(temp_dir, ignore_errors=True)

    async def search(
        self,
        category: str,
        location_id: str,
        max_results: int,
        cancelled: Callable[[], Awaitable[bool]] | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        try:
            location = get_location(location_id)
        except ValueError as exc:
            raise OvertureProviderError(str(exc)) from exc
        if category not in CATEGORY_MAP:
            raise OvertureProviderError("provider_unsupported_category")
        limit = max(1, min(int(max_results), settings.MAX_SCAN_RESULTS))
        loop = asyncio.get_running_loop()
        holder: dict[str, Any] = {}

        def run() -> tuple[list[dict[str, Any]], dict[str, Any]]:
            return self._query(category, location, limit, holder)

        task = asyncio.create_task(asyncio.to_thread(run))
        start = loop.time()
        interrupt_code: str | None = None
        while not task.done():
            if cancelled and await cancelled():
                interrupt_code = "scan_cancelled"
                connection = holder.get("connection")
                if connection is not None:
                    connection.interrupt()
                break
            if loop.time() - start > self.timeout_seconds:
                interrupt_code = "provider_timeout"
                connection = holder.get("connection")
                if connection is not None:
                    connection.interrupt()
                break
            await asyncio.sleep(0.1)
        if interrupt_code:
            try:
                await task
            except Exception:
                pass
            raise OvertureProviderError(interrupt_code)
        try:
            return await task
        except OvertureProviderError:
            raise
        except Exception as exc:
            raise OvertureProviderError("provider_unavailable") from exc

    async def text_search(self, query: str, city: str, max_results: int = 20) -> list[dict[str, Any]]:
        category = query.casefold().replace(" ", "_")
        location_id = city.casefold().replace(" ", "_")
        rows, _ = await self.search(category, location_id, max_results)
        return rows
