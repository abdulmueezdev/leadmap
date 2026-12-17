from __future__ import annotations

import json
import os
import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import duckdb

from app.services.overture_places import OvertureProviderError, normalize_feature
from app.services.regional_discovery import RegionalIndexError
from app.services.regional_index_integrity import entry_sha256
from app.services.regional_index_manager import _validate_record, validate_local_writer_url
from app.services.regional_ingestion import (
    REGIONAL_COLUMNS,
    _validate_regional_schema,
    iter_lahore_record_batches,
    validate_release,
)


class _FakeHttpLogs:
    def fetchone(self):
        return (0, 0, 0)


class _DuckDBAdapter:
    """Keep the real DuckDB local Parquet query; intercept only network setup/logging."""

    def __init__(self, connection):
        self.connection = connection
        self.cursor = None

    def execute(self, sql, parameters=None):
        statement = sql.lstrip().upper()
        if statement.startswith(("SET ", "LOAD ", "CALL ", "PRAGMA DISABLE_PROFILING")):
            return self
        if "DUCKDB_LOGS_PARSED('HTTP')" in statement:
            return _FakeHttpLogs()
        self.cursor = self.connection.execute(sql, parameters or [])
        return self

    @property
    def description(self):
        return self.cursor.description

    def fetchmany(self, size):
        return self.cursor.fetchmany(size)

    def close(self):
        self.connection.close()


class Phase3GUnitTests(unittest.TestCase):
    @staticmethod
    def _create_fixture_parquet(path: Path, *, invalid_website_type: bool = False) -> None:
        connection = duckdb.connect(":memory:")
        websites = "'https://synthetic.example.org'" if invalid_website_type else "['https://synthetic.example.org']"
        websites_2 = "'https://synthetic-restricted.example.org'" if invalid_website_type else "['https://synthetic-restricted.example.org']"
        connection.execute(f"""
            CREATE TABLE source AS
            SELECT 'synthetic-fixture-only-1'::VARCHAR AS id,
                   {{'primary': 'Synthetic fixture only, not a business'}} AS names,
                   {{'primary': 'dentist', 'alternates': ['dentist'],
                     'hierarchy': ['healthcare', 'dentist']}} AS taxonomy,
                   0.8::DOUBLE AS confidence,
                   [{{'freeform': 'Synthetic address only', 'locality': 'Lahore', 'country': 'PK'}}] AS addresses,
                   [{{'property': '/websites', 'dataset': 'meta', 'license': 'CDLA-Permissive-2.0', 'record_id': 'fixture-1'}},
                    {{'property': '/phones', 'dataset': 'microsoft', 'license': 'CDLA-Permissive-2.0', 'record_id': 'fixture-2'}}] AS sources,
                   'open'::VARCHAR AS operating_status,
                   {{'xmin': 74.2::DOUBLE, 'ymin': 31.5::DOUBLE,
                     'xmax': 74.2::DOUBLE, 'ymax': 31.5::DOUBLE}} AS bbox,
                   {websites} AS websites,
                   ['+920000000000'] AS phones
            UNION ALL
            SELECT 'synthetic-fixture-only-2',
                   {{'primary': 'Synthetic restricted fixture, not a business'}},
                   {{'primary': 'dentist', 'alternates': [], 'hierarchy': ['dentist']}},
                   0.7,
                   [{{'freeform': 'Synthetic address only', 'locality': 'Lahore', 'country': 'PK'}}],
                   [{{'property': '', 'dataset': 'foursquare', 'license': 'Apache-2.0', 'record_id': 'fixture-3'}}],
                   'open',
                   {{'xmin': 74.21, 'ymin': 31.51, 'xmax': 74.21, 'ymax': 31.51}},
                   {websites_2},
                   ['+920000000001']
        """)
        connection.execute(f"COPY source TO '{path.as_posix()}' (FORMAT PARQUET)")
        connection.close()

    def _run_local_extraction(self, parquet_path: Path, workdir: Path):
        import app.services.regional_ingestion as ingestion

        original_connect = duckdb.connect

        def local_connection(*args, **kwargs):
            return _DuckDBAdapter(original_connect(*args, **kwargs))

        with patch.object(ingestion, "_select_place_files", return_value=(
            [str(parquet_path)], {"stac_selected_file_count": 1, "stac_selected_declared_bytes": parquet_path.stat().st_size,
                                  "stac_select_seconds": 0.0},
        )), patch.object(duckdb, "connect", side_effect=local_connection), patch.dict(
            os.environ, {"LEADMAP_DUCKDB_EXTENSIONS": str(workdir)},
        ):
            return list(iter_lahore_record_batches("2026-11-18.0", workdir))

    def test_pinned_release_and_regional_schema_fail_closed(self):
        self.assertEqual(validate_release("2026-11-18.0"), "v2.0.0")
        with self.assertRaises(RegionalIndexError) as unapproved:
            validate_release("2026-12-16.0")
        self.assertEqual(unapproved.exception.code, "regional_index_release_unapproved")
        _validate_regional_schema(list(REGIONAL_COLUMNS), [
            "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR[]", "VARCHAR[]", "DOUBLE",
            "STRUCT(freeform VARCHAR)", "STRUCT(property VARCHAR)", "VARCHAR",
            "DOUBLE", "DOUBLE", "VARCHAR[]", "VARCHAR[]",
        ])
        with self.assertRaises(RegionalIndexError) as invalid:
            _validate_regional_schema(list(REGIONAL_COLUMNS[:-1]), ["VARCHAR"] * (len(REGIONAL_COLUMNS) - 1))
        self.assertEqual(invalid.exception.code, "regional_index_schema_invalid")

    def test_field_level_provenance_gates_provider_contact_candidates(self):
        feature = {
            "id": "synthetic-fixture-only",
            "name": "Synthetic fixture only, not a business",
            "primary_category": "dentist",
            "categories": {"alternates": [], "hierarchy": ["healthcare", "dentist"]},
            "sources": [
                {"dataset": "meta", "license": "CDLA-Permissive-2.0", "property": "/websites"},
                {"dataset": "microsoft", "license": "CDLA-Permissive-2.0", "property": "/phones"},
            ],
            "address": {"locality": "Lahore", "country": "Pakistan"},
            "latitude": 31.5,
            "longitude": 74.2,
            "operating_status": "open",
            "websites": ["https://synthetic.example.org"],
            "phones": ["+920000000000"],
            "socials": ["https://social.example.org/fixture"],
        }
        normalized = normalize_feature(feature, "2026-11-18.0")
        self.assertEqual(normalized["website"], "https://synthetic.example.org")
        self.assertEqual(normalized["phone"], "+920000000000")
        self.assertNotIn("socials", normalized)
        self.assertEqual(normalized["source_provenance"]["field_provenance"]["website"][0]["property"], "/websites")
        feature["sources"] = [{"dataset": "meta", "license": "CDLA-Permissive-2.0", "property": ""}]
        feature["phones"] = []
        fallback = normalize_feature(feature, "2026-11-18.0")
        self.assertEqual(fallback["website"], "https://synthetic.example.org")

    def test_local_parquet_query_filters_policy_and_repeats_bounded(self):
        with tempfile.TemporaryDirectory(prefix="phase3g-synthetic-") as directory:
            root = Path(directory)
            parquet_path = root / "synthetic-source.parquet"
            self._create_fixture_parquet(parquet_path)
            durations = []
            for run in range(5):
                workdir = root / f"work-{run}"
                workdir.mkdir(mode=0o700)
                started = time.perf_counter()
                batches = self._run_local_extraction(parquet_path, workdir)
                durations.append(time.perf_counter() - started)
                rows = [record for batch, _ in batches for record in batch]
                final_metrics = batches[-1][1]
                self.assertEqual(len(rows), 1)
                self.assertIn("Synthetic fixture only", rows[0]["name"])
                self.assertEqual(final_metrics["candidate_count"], 2)
                self.assertEqual(final_metrics["policy_rejected"], 1)
                self.assertEqual(final_metrics["temporary_bytes_at_query_end"], 0)
                self.assertEqual(final_metrics["network_get_count"], 0)
                self.assertEqual(rows[0]["source_data_version"], "2026-11-18.0")
                self.assertTrue(rows[0]["source_provenance"]["field_provenance"]["website"])
            print("SYNTHETIC_REGIONAL_EXTRACTION | runs=5 rows_per_run=1 policy_rejections_per_run=1 "
                  f"median_seconds={sorted(durations)[2]:.4f} max_seconds={max(durations):.4f} network_gets=0 spill_bytes=0")

    def test_schema_mismatch_and_location_or_rights_gates_reject_before_persistence(self):
        with tempfile.TemporaryDirectory(prefix="phase3g-synthetic-schema-") as directory:
            root = Path(directory)
            parquet_path = root / "synthetic-wrong-schema.parquet"
            self._create_fixture_parquet(parquet_path, invalid_website_type=True)
            workdir = root / "work"
            workdir.mkdir(mode=0o700)
            with self.assertRaises(RegionalIndexError) as mismatch:
                self._run_local_extraction(parquet_path, workdir)
            self.assertEqual(mismatch.exception.code, "regional_index_schema_invalid")

        allowed_source = {"provider": "overture_places", "release": "2026-11-18.0",
                          "sources": [{"dataset": "meta", "license": "CDLA-Permissive-2.0"}],
                          "field_provenance": {"website": [], "phone": []}}
        record = {
            "source_provider": "overture_places", "external_provider_id": "synthetic-fixture-only",
            "name": "Synthetic fixture only, not a business", "source_data_version": "2026-11-18.0",
            "country": "Pakistan", "city": "Lahore", "latitude": 31.5, "longitude": 74.2,
            "place_types": ["dentist"], "primary_category": "dentist", "license_id": "CDLA-Permissive-2.0",
            "applicable_licenses": ["CDLA-Permissive-2.0"], "attribution": "Synthetic test attribution",
            "source_provenance": allowed_source, "field_states": {"website": "unknown"},
        }
        row = _validate_record(record, "2026-11-18.0")
        self.assertEqual(row["country"], "Pakistan")
        record["latitude"] = 40.0
        with self.assertRaises(RegionalIndexError) as outside:
            _validate_record(record, "2026-11-18.0")
        self.assertEqual(outside.exception.code, "regional_index_location_mismatch")

    def test_integrity_hash_detects_mutation_and_writer_url_requires_loopback(self):
        entry = {"revision_id": uuid4(), "external_provider_id": "synthetic-fixture-only",
                 "name": "Synthetic fixture only, not a business", "collected_at": "2026-12-18T00:00:00"}
        first = entry_sha256(entry)
        entry["name"] = "changed test value"
        self.assertNotEqual(first, entry_sha256(entry))
        parsed = validate_local_writer_url("postgresql+asyncpg://leadmap_local@127.0.0.1/leadmap_local_test")
        self.assertEqual(parsed.host, "127.0.0.1")
        with self.assertRaises(RegionalIndexError) as network:
            validate_local_writer_url("postgresql+asyncpg://db.invalid/leadmap_local_test")
        self.assertEqual(network.exception.code, "regional_index_writer_not_local")


if __name__ == "__main__":
    unittest.main()
