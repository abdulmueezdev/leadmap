"""Bounded, source-first extraction of the manually pinned Lahore Overture index."""

from __future__ import annotations

import os
import resource
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Iterator

from app.services.discovery_locations import get_location
from app.services.overture_places import (
    CATEGORY_MAP,
    OvertureProviderError,
    _POLICY_REJECTIONS,
    _select_place_files,
    normalize_feature,
)
from app.services.regional_discovery import APPROVED_RELEASE_SCHEMAS, RegionalIndexError


REGIONAL_COLUMNS = (
    "id", "name", "primary_category", "alternates", "category_hierarchy", "confidence",
    "address", "sources", "operating_status", "latitude", "longitude", "websites", "phones",
)
REGIONAL_TYPES = {
    "id": ("VARCHAR", "STRING"),
    "name": ("VARCHAR", "STRING"),
    "primary_category": ("VARCHAR", "STRING"),
    "alternates": ("VARCHAR[]", "STRING[]"),
    "category_hierarchy": ("VARCHAR[]", "STRING[]"),
    "confidence": ("DOUBLE", "FLOAT", "REAL"),
    "address": ("STRUCT(",),
    "sources": ("STRUCT(",),
    "operating_status": ("VARCHAR", "STRING"),
    "latitude": ("DOUBLE", "FLOAT", "REAL"),
    "longitude": ("DOUBLE", "FLOAT", "REAL"),
    "websites": ("VARCHAR[]", "STRING[]"),
    "phones": ("VARCHAR[]", "STRING[]"),
}
MAX_SOURCE_RECORDS = 100_000


def validate_release(release: str) -> str:
    expected = APPROVED_RELEASE_SCHEMAS.get(release)
    if not expected:
        raise RegionalIndexError("regional_index_release_unapproved")
    return expected


def _validate_regional_schema(columns: list[str], types: list[str]) -> None:
    if columns != list(REGIONAL_COLUMNS) or len(types) != len(columns):
        raise RegionalIndexError("regional_index_schema_invalid")
    for name, data_type in zip(columns, types):
        if not data_type.upper().startswith(REGIONAL_TYPES[name]):
            raise RegionalIndexError("regional_index_schema_invalid")


def _peak_rss_kib() -> int:
    peak = int(resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)
    return peak // 1024 if sys.platform == "darwin" else peak


def _http_metrics(connection: Any) -> dict[str, int | None]:
    try:
        row = connection.execute("""
            SELECT count(*) FILTER (WHERE request.type='GET'),
                   sum(try_cast(coalesce(response.headers['content-length'], response.headers['Content-Length'])
                       AS BIGINT)) FILTER (WHERE request.type='GET'),
                   count(*) FILTER (WHERE response.status LIKE '5%')
            FROM duckdb_logs_parsed('HTTP')
        """).fetchone()
        return {"network_get_count": int(row[0] or 0), "network_bytes": int(row[1] or 0),
                "network_server_errors": int(row[2] or 0)}
    except Exception:
        return {"network_get_count": None, "network_bytes": None, "network_server_errors": None}


def _within_lahore(record: dict[str, Any], location) -> bool:
    address = record.get("address") if isinstance(record.get("address"), dict) else {}
    latitude, longitude = record.get("latitude"), record.get("longitude")
    return (
        address.get("country") == location.country_code
        and isinstance(address.get("locality"), str)
        and address["locality"].casefold() in location.localities
        and isinstance(latitude, (int, float)) and location.south <= float(latitude) <= location.north
        and isinstance(longitude, (int, float)) and location.west <= float(longitude) <= location.east
    )


def _category_match(record: dict[str, Any], terms: set[str]) -> bool:
    primary = record.get("primary_category")
    hierarchy = (record.get("categories") or {})
    categories = list(hierarchy.get("alternates") or []) + list(hierarchy.get("hierarchy") or [])
    return primary in terms or bool(terms.intersection(categories))


def iter_lahore_record_batches(
    release: str,
    working_directory: Path,
    *,
    batch_size: int = 128,
) -> Iterator[tuple[list[dict[str, Any]], dict[str, Any]]]:
    """Yield only normalized, rights-approved rows; unapproved rows never reach disk."""
    schema_version = validate_release(release)
    location = get_location("lahore_pk")
    try:
        import duckdb
    except ImportError as exc:
        raise RegionalIndexError("regional_index_provider_unavailable") from exc

    working_directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(working_directory, 0o700)
    spill_directory = working_directory / "spill-disabled"
    spill_directory.mkdir(mode=0o700, exist_ok=True)
    connection = None
    started = time.perf_counter()
    metrics: dict[str, Any] = {
        "release": release,
        "schema_version": schema_version,
        "location_id": location.id,
        "bbox": list(location.bbox),
        "candidate_count": 0,
        "policy_rejected": 0,
        "invalid_records": 0,
        "geographic_exclusions": 0,
        "duplicates_removed": 0,
        "eligible_records": 0,
        "websites_available": 0,
        "phones_available": 0,
        "selected_file_count": 0,
        "selected_declared_bytes": 0,
        "temporary_bytes_at_query_end": 0,
    }
    seen_ids: set[str] = set()
    categories = set(term for value in CATEGORY_MAP.values() for term in value)
    terms = sorted(categories)
    try:
        connection = duckdb.connect(":memory:")
        connection.execute("SET memory_limit='512MB'")
        connection.execute("SET max_temp_directory_size='0B'")
        connection.execute("SET threads=2")
        connection.execute("SET temp_directory=?", [str(spill_directory)])
        connection.execute("SET enable_object_cache=false")
        extensions = os.environ.get("LEADMAP_DUCKDB_EXTENSIONS")
        if not extensions:
            raise RegionalIndexError("regional_index_provider_unavailable")
        connection.execute("SET extension_directory=?", [extensions])
        connection.execute("SET autoinstall_known_extensions=false")
        connection.execute("SET autoload_known_extensions=false")
        connection.execute("LOAD httpfs")
        import certifi
        connection.execute("SET http_timeout=15")
        connection.execute("SET http_retries=1")
        connection.execute("SET s3_region='us-west-2'")
        connection.execute("SET enable_server_cert_verification=true")
        connection.execute("SET ca_cert_file=?", [certifi.where()])
        connection.execute("SET httpfs_enable_credential_refresh=false")
        connection.execute("CALL enable_logging('HTTP')")

        paths, stac_metrics = _select_place_files(connection, release, location.bbox)
        metrics["selected_file_count"] = stac_metrics["stac_selected_file_count"]
        metrics["selected_declared_bytes"] = stac_metrics["stac_selected_declared_bytes"]
        if not paths:
            metrics.update(_http_metrics(connection))
            metrics["duration_seconds"] = round(time.perf_counter() - started, 3)
            metrics["peak_process_rss_kib"] = _peak_rss_kib()
            yield [], dict(metrics)
            return

        # The only interpolated values are STAC paths already validated against
        # the exact release and Places theme. All query filters are parameters.
        source = "[" + ", ".join("'" + path + "'" for path in paths) + "]"
        query = f"""
            SELECT id, names.primary AS name,
                   taxonomy.primary AS primary_category, taxonomy.alternates AS alternates,
                   taxonomy.hierarchy AS category_hierarchy,
                   confidence, addresses[1] AS address, sources, operating_status,
                   (bbox.ymin + bbox.ymax) / 2.0 AS latitude,
                   (bbox.xmin + bbox.xmax) / 2.0 AS longitude,
                   websites, phones
            FROM read_parquet({source}, union_by_name=true)
            WHERE bbox.xmin BETWEEN ? AND ? AND bbox.ymin BETWEEN ? AND ?
              AND addresses[1].country = ?
              AND lower(addresses[1].locality) IN ({', '.join('?' for _ in location.localities)})
              AND names.primary IS NOT NULL AND taxonomy.primary IS NOT NULL
              AND (taxonomy.primary IN ({', '.join('?' for _ in terms)})
                   OR list_has_any(taxonomy.hierarchy, ?)
                   OR list_has_any(taxonomy.alternates, ?))
              AND operating_status IS DISTINCT FROM 'permanently_closed'
            LIMIT ?
        """
        west, south, east, north = location.bbox
        params = [west, east, south, north, location.country_code]
        params.extend(value.casefold() for value in location.localities)
        params.extend(terms)
        params.extend([terms, terms, MAX_SOURCE_RECORDS + 1])
        cursor = connection.execute(query, params)
        columns = [item[0] for item in cursor.description]
        types = [str(item[1]) for item in cursor.description]
        _validate_regional_schema(columns, types)

        while True:
            raw = cursor.fetchmany(batch_size)
            if not raw:
                break
            accepted: list[dict[str, Any]] = []
            for values in raw:
                metrics["candidate_count"] += 1
                if metrics["candidate_count"] > MAX_SOURCE_RECORDS:
                    raise RegionalIndexError("regional_index_candidate_limit", {
                        "candidate_limit": MAX_SOURCE_RECORDS,
                        "release": release,
                        "selected_file_count": metrics["selected_file_count"],
                    })
                row = dict(zip(columns, values))
                row["categories"] = {
                    "alternates": row.pop("alternates", None),
                    "hierarchy": row.pop("category_hierarchy", None),
                }
                if not _within_lahore(row, location) or not _category_match(row, categories):
                    metrics["geographic_exclusions"] += 1
                    continue
                if isinstance(row.get("address"), dict):
                    row["address"] = {**row["address"], "country": location.country}
                try:
                    normalized = normalize_feature(row, release)
                except OvertureProviderError as exc:
                    if exc.code in _POLICY_REJECTIONS:
                        metrics["policy_rejected"] += 1
                        continue
                    if exc.code == "provider_record_closed":
                        continue
                    metrics["invalid_records"] += 1
                    continue
                provider_id = normalized["external_provider_id"]
                if provider_id in seen_ids:
                    metrics["duplicates_removed"] += 1
                    continue
                seen_ids.add(provider_id)
                normalized["source_provenance"]["collection_method"] = "manual source-filtered regional extraction"
                normalized["source_provenance"]["location_scope"] = {
                    "location_id": location.id,
                    "bounding_box": list(location.bbox),
                    "country_code": location.country_code,
                    "localities": list(location.localities),
                }
                accepted.append(normalized)
                metrics["eligible_records"] += 1
                metrics["websites_available"] += int(normalized["website"] is not None)
                metrics["phones_available"] += int(normalized["phone"] is not None)
            if accepted:
                yield accepted, dict(metrics)

        metrics.update(_http_metrics(connection))
        metrics["duration_seconds"] = round(time.perf_counter() - started, 3)
        metrics["peak_process_rss_kib"] = _peak_rss_kib()
        try:
            metrics["temporary_bytes_at_query_end"] = sum(
                entry.stat().st_size for entry in spill_directory.rglob("*") if entry.is_file()
            )
        except OSError:
            metrics["temporary_bytes_at_query_end"] = None
        if metrics["temporary_bytes_at_query_end"] != 0:
            raise RegionalIndexError("regional_index_spill_detected", metrics)
        yield [], dict(metrics)
    except RegionalIndexError:
        raise
    except OvertureProviderError as exc:
        raise RegionalIndexError("regional_index_provider_unavailable", {"failure_kind": exc.code}) from exc
    except Exception as exc:
        raise RegionalIndexError("regional_index_provider_unavailable", {"failure_kind": type(exc).__name__}) from exc
    finally:
        if connection is not None:
            connection.close()
        # Any DuckDB spill artifact is a hard failure above; cleanup runs on all
        # exits, including a manual interrupt or process-level query error.
        if spill_directory.exists():
            for path in sorted(spill_directory.rglob("*"), reverse=True):
                if path.is_file() or path.is_symlink():
                    path.unlink(missing_ok=True)
                elif path.is_dir():
                    path.rmdir()
            spill_directory.rmdir()
