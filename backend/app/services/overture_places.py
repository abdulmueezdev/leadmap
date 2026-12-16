"""Bounded DuckDB adapter for the published Overture Places GeoParquet theme."""

from __future__ import annotations

import asyncio
import json
import os
import re
import sys
import tempfile
import time
from pathlib import Path
from typing import Any, Awaitable, Callable

from app.core.config import settings
from app.services.data_policy import DataPolicyError, OVERTURE_SOURCE_LICENSES, evaluate_overture_sources
from app.services.discovery_locations import SearchLocation, get_location


class OvertureProviderError(Exception):
    def __init__(self, code: str, metadata: dict | None = None):
        super().__init__(code)
        self.code = code
        self.metadata = metadata or {}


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


def _profile_metrics(profile: dict) -> dict:
    """DuckDB 2.0.1 groups measurements. SQL, operator text and paths stay private."""
    allowed = {
        "io": ("total_bytes_read", "total_read_operations", "total_read_time", "total_bytes_written"),
        "planner": ("binding_time", "total_time"), "physical_planner": ("total_time",),
        "query": ("total_time", "cpu_time", "total_rows_scanned", "total_row_groups_scanned",
                  "total_row_groups_to_scan"),
        "system": ("peak_buffer_memory", "peak_temp_dir_size", "total_bytes_spilled"),
    }
    return {f"{group}_{key}": profile[group][key] for group, keys in allowed.items() for key in keys
            if type(profile.get(group, {}).get(key)) in (int, float)}


class OverturePlacesProvider:
    def __init__(self, release: str | None = None, timeout_seconds: float | None = None):
        self.release = release or settings.OVERTURE_RELEASE
        self.timeout_seconds = timeout_seconds or settings.OVERTURE_QUERY_TIMEOUT_SECONDS
        if not _RELEASE_RE.fullmatch(self.release):
            raise OvertureProviderError("provider_release_invalid")

    def _query(
        self, categories: list[str] | str, location: SearchLocation, limit: int,
        temp_dir: Path,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        try:
            import duckdb
        except ImportError as exc:
            raise OvertureProviderError("provider_not_configured") from exc
        selected = [categories] if isinstance(categories, str) else list(dict.fromkeys(categories))
        if not selected or any(category not in CATEGORY_MAP for category in selected):
            raise OvertureProviderError("provider_unsupported_category")
        allowed = sorted({value for category in selected for value in CATEGORY_MAP[category]})
        import certifi
        stage = temp_dir / "stage"
        stage.write_text("initializing")
        spill = temp_dir / "spill"
        spill.mkdir()
        connection = None
        started = time.perf_counter()
        try:
            connection = duckdb.connect(":memory:")
            connection.execute("SET memory_limit='512MB'")
            connection.execute("SET max_temp_directory_size='128MB'")
            connection.execute("SET threads=2")
            connection.execute("SET temp_directory=?", [str(spill)])
            stage.write_text("httpfs")
            connection.execute("SET extension_directory=?", [os.environ["LEADMAP_DUCKDB_EXTENSIONS"]])
            connection.execute("LOAD httpfs")
            # DuckDB 2.0.1 expresses this setting in seconds.
            connection.execute("SET http_timeout=15")
            connection.execute("SET http_retries=1")
            connection.execute("SET s3_region='us-west-2'")
            connection.execute("SET enable_server_cert_verification=true")
            connection.execute("SET ca_cert_file=?", [certifi.where()])
            connection.execute("SET httpfs_enable_credential_refresh=false")
            connection.execute("CALL enable_logging('HTTP')")
            connection.execute("SET profiling_mode='detailed'")
            connection.execute("SET enable_profiling='json'")
            connection.execute("SET profiling_output=?", [str(temp_dir / "profile.json")])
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
            stage.write_text("remote_query")
            raw = connection.execute(query, params).fetchall()
            columns = [column[0] for column in connection.description]
            stage.write_text("normalizing")
            connection.execute("PRAGMA disable_profiling")
            diagnostics = {}
            try:
                profile = json.loads((temp_dir / "profile.json").read_text())
                diagnostics["profile"] = _profile_metrics(profile)
                if not diagnostics["profile"]:
                    diagnostics["telemetry_incomplete"] = True
            except (OSError, ValueError, AttributeError):
                diagnostics["telemetry_incomplete"] = True
            try:
                counts = connection.execute("""
                    SELECT count(*), count(*) FILTER (WHERE request.type='GET'),
                           sum(try_cast(coalesce(response.headers['content-length'], response.headers['Content-Length'])
                               AS BIGINT)) FILTER (WHERE request.type='GET'),
                           count(*) FILTER (WHERE response.status LIKE '5%'),
                           count(*) FILTER (WHERE request.type='GET' AND
                               try_cast(coalesce(response.headers['content-length'], response.headers['Content-Length'])
                               AS BIGINT) IS NOT NULL)
                    FROM duckdb_logs_parsed('HTTP')
                """).fetchone()
                diagnostics.update(http_requests=counts[0], http_gets=counts[1],
                                   get_declared_bytes=counts[2], server_errors=counts[3],
                                   gets_with_declared_length=counts[4])
            except (OSError, ValueError, duckdb.Error):
                diagnostics["telemetry_incomplete"] = True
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
                    item.stat().st_size for item in spill.rglob("*") if item.is_file()
                )
            except OSError:
                temporary_files_bytes_at_query_end = None
            stage.write_text("complete")
            return rows[:limit], {
                **diagnostics,
                "release": self.release,
                "query_seconds": round(elapsed, 3),
                "rows_examined": len(raw),
                "duplicates_removed": duplicate_count,
                "location_id": location.id,
                "bbox": list(location.bbox),
                "category": selected[0] if len(selected) == 1 else None,
                "categories": selected,
                "network_bytes": None,
                "temporary_files_bytes_at_query_end": temporary_files_bytes_at_query_end,
            }
        except OvertureProviderError:
            raise
        except Exception as exc:
            message = str(exc).casefold()
            if "timeout" in message or "timed out" in message:
                raise OvertureProviderError("provider_timeout", {"timeout_kind": "remote_io"}) from exc
            kind = "remote_query"
            for label, words in (
                ("extension", ("extension", "httpfs.duckdb_extension")),
                ("dns", ("resolve host", "name resolution", "could not resolve")),
                ("tls", ("certificate", "ssl error", "tls handshake")),
                ("memory", ("out of memory", "memory limit")),
                ("storage", ("http 404", "not found", "access denied", "no files found")),
                ("connectivity", ("connection refused", "connection reset", "failed to connect")),
                ("planning", ("binder error", "parser error", "catalog error")),
            ):
                if any(word in message for word in words):
                    kind = label
                    break
            raise OvertureProviderError("provider_unavailable", {"failure_kind":kind,
                                         "exception_type":type(exc).__name__}) from exc
        finally:
            if connection is not None:
                connection.close()

    async def _attempt(self, categories, location, limit, cancelled, timeout):
        """Run native I/O in one owned process so even a stalled TCP read can be stopped."""
        started = time.monotonic()
        metadata = {"stage": "startup", "deadline_seconds": timeout}
        with tempfile.TemporaryDirectory(prefix="leadmap-overture-") as directory:
            progress = Path(directory) / "stage"
            # No production secrets or .env file in the public-data query process.
            env = {
                "PYTHONPATH": str(Path(__file__).resolve().parents[2]),
                "LEADMAP_DUCKDB_EXTENSIONS": str(Path.home() / ".duckdb" / "extensions"),
                "DATABASE_URL": "postgresql://localhost/unused",
                "PYTHONDONTWRITEBYTECODE": "1",
            }
            process = await asyncio.create_subprocess_exec(
                sys.executable, "-m", "app.services.overture_places",
                self.release, json.dumps(categories), location.id, str(limit), str(os.getpid()), str(timeout),
                cwd=directory, env=env, stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.DEVNULL,
            )
            output = asyncio.create_task(process.communicate())
            try:
                while not output.done():
                    remaining = timeout - (time.monotonic() - started)
                    if remaining <= 0:
                        raise OvertureProviderError("provider_timeout", {"timeout_kind": "query_deadline"})
                    if cancelled:
                        try:
                            if await asyncio.wait_for(cancelled(), timeout=min(remaining, 3)):
                                raise OvertureProviderError("scan_cancelled")
                        except asyncio.TimeoutError as exc:
                            raise OvertureProviderError("provider_timeout", {"timeout_kind": "cancel_check_timeout"}) from exc
                    await asyncio.wait({output}, timeout=min(0.2, remaining))
                raw, _ = await output
                if process.returncode or not raw:
                    raise OvertureProviderError("provider_query_process_failed",
                                                {"exit_code":process.returncode})
                try:
                    response = json.loads(raw)
                except (ValueError, UnicodeError) as exc:
                    raise OvertureProviderError("provider_invalid_response") from exc
                if response.get("error"):
                    raise OvertureProviderError(response["error"], response.get("metadata"))
                result = response.get("result")
                if (not isinstance(result, list) or len(result) != 2 or not isinstance(result[0], list)
                        or not isinstance(result[1], dict) or result[1].get("release") != self.release
                        or (not result[0] and result[1].get("rows_examined") != 0)):
                    raise OvertureProviderError("provider_invalid_response")
                rows, stats = result
                return rows, stats, metadata
            except OvertureProviderError as exc:
                metadata.update(exc.metadata)
                exc.metadata = metadata
                raise
            finally:
                try:
                    stage = progress.read_text()
                    if stage in {"initializing", "httpfs", "remote_query", "normalizing", "complete"}:
                        metadata["stage"] = stage
                except OSError:
                    pass
                if process.returncode is None:
                    try:
                        process.terminate()
                    except ProcessLookupError:
                        pass
                    try:
                        await asyncio.wait_for(process.wait(), 2)
                    except asyncio.TimeoutError:
                        try:
                            process.kill()
                        except ProcessLookupError:
                            pass
                await output
                metadata["child_reaped"] = process.returncode is not None
                metadata["elapsed_seconds"] = round(time.monotonic() - started, 3)

    async def search(
        self,
        category: str,
        location_id: str,
        max_results: int,
        cancelled: Callable[[], Awaitable[bool]] | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        return await self.search_many([category], location_id, max_results, cancelled)

    async def search_many(
        self,
        categories: list[str],
        location_id: str,
        max_results: int,
        cancelled: Callable[[], Awaitable[bool]] | None = None,
    ) -> tuple[list[dict[str, Any]], dict[str, Any]]:
        try:
            location = get_location(location_id)
        except ValueError as exc:
            raise OvertureProviderError(str(exc)) from exc
        categories = list(dict.fromkeys(categories))
        if not categories or any(category not in CATEGORY_MAP for category in categories):
            raise OvertureProviderError("provider_unsupported_category")
        limit = max(1, min(int(max_results), settings.MAX_SCAN_RESULTS))
        deadline = time.monotonic() + settings.SCAN_TIMEOUT_SECONDS - 32
        attempts = []
        meta = {"release":self.release, "category":categories[0] if len(categories) == 1 else None,
                "categories":categories, "location_id":location_id, "attempts":attempts}
        for attempt in (1, 2):
            if cancelled and await cancelled():
                raise OvertureProviderError("scan_cancelled", meta)
            try:
                rows, stats, details = await self._attempt(
                    categories, location, limit, cancelled, min(self.timeout_seconds, max(0.1, deadline-time.monotonic()))
                )
                attempts.append({**details, "outcome":"completed", "attempt":attempt})
                return rows, {**stats, **meta}
            except OvertureProviderError as exc:
                attempts.append({**exc.metadata, "outcome":exc.code, "attempt":attempt})
                retry = (attempt == 1 and exc.code == "provider_timeout"
                         and exc.metadata.get("timeout_kind") in {"query_deadline", "remote_io"}
                         and deadline - time.monotonic() > self.timeout_seconds + 1)
                if not retry:
                    raise OvertureProviderError(exc.code, meta) from exc
                await asyncio.sleep(0.5)
        raise OvertureProviderError("provider_timeout", meta)

    async def text_search(self, query: str, city: str, max_results: int = 20) -> list[dict[str, Any]]:
        category = query.casefold().replace(" ", "_")
        location_id = city.casefold().replace(" ", "_")
        rows, _ = await self.search(category, location_id, max_results)
        return rows


def _query_worker() -> None:
    """Child protocol carries only normalized results, metrics or an allowlisted error code."""
    import threading

    release, categories_arg, location_id, limit, parent_pid, seconds = sys.argv[1:]
    try:
        categories = json.loads(categories_arg)
    except ValueError:
        categories = [categories_arg]
    if isinstance(categories, str):
        categories = [categories]
    original = int(parent_pid)
    expires = time.monotonic() + float(seconds) + 5

    def watchdog():
        # Worker loss closes this query too, including when the broker redelivers its scan.
        while os.getppid() == original and time.monotonic() < expires:
            time.sleep(0.25)
        os._exit(70)

    threading.Thread(target=watchdog, daemon=True).start()
    try:
        result = OverturePlacesProvider(release)._query(categories, get_location(location_id),
                                                       max(1, min(60, int(limit))), Path.cwd())
        response = {"result": result}
    except OvertureProviderError as exc:
        response = {"error": exc.code, "metadata": exc.metadata}
    except Exception:
        response = {"error": "provider_unavailable"}
    sys.stdout.write(json.dumps(response, default=str))


if __name__ == "__main__":
    _query_worker()
