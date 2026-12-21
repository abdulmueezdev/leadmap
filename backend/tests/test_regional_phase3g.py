from __future__ import annotations

import asyncio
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
from app.services.regional_discovery import (
    RegionalIndexError,
    SOURCE_ELIGIBILITY_PENDING,
    pilot_authorization_status,
)
from app.services.regional_index_integrity import entry_sha256
from app.services.regional_index_manager import _source_policy_status, _validate_record, validate_local_writer_url
from app.services import regional_index_manager, regional_storage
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

    def test_preflight_rights_authorization_and_expiry_are_separate_gates(self):
        self.assertEqual(_source_policy_status("2026-11-18.0"),
                         (True, "verified_known_sources_unknown_denied"))
        self.assertFalse(_source_policy_status("2026-12-16.0")[0])
        with tempfile.TemporaryDirectory(prefix="phase3g-auth-fixture-", dir=str(Path.cwd())) as directory:
            auth_path = Path(directory) / "owner-authorization.json"
            payload = {
                "status": "approved_for_internal_pilot",
                "scope": "internal Lahore, Pakistan technical discovery pilot",
                "real_ingestion_permitted_now": True,
                "initially_approved_release": "2026-11-18.0",
                "retention_days_max": 30,
                "rollback_days_max": 7,
                "blockers": [],
                "expires_at": "2099-01-01T00:00:00Z",
            }
            auth_path.write_text(json.dumps(payload), encoding="utf-8")
            auth_path.chmod(0o600)
            self.assertEqual(pilot_authorization_status(auth_path), (True, "authorized"))
            payload["blockers"] = ["storage prerequisite unresolved"]
            auth_path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(pilot_authorization_status(auth_path),
                             (False, "authorization_conditions_unresolved"))
            payload["blockers"] = [SOURCE_ELIGIBILITY_PENDING]
            auth_path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(pilot_authorization_status(auth_path),
                             (False, "authorization_conditions_unresolved"))
            self.assertEqual(pilot_authorization_status(auth_path, allow_source_check_only=True),
                             (True, "source_check_only"))
            payload["blockers"] = [SOURCE_ELIGIBILITY_PENDING, "another unresolved condition"]
            auth_path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(pilot_authorization_status(auth_path, allow_source_check_only=True),
                             (False, "authorization_conditions_unresolved"))
            payload["blockers"] = [SOURCE_ELIGIBILITY_PENDING]
            payload["expires_at"] = "2000-01-01T00:00:00Z"
            auth_path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(pilot_authorization_status(auth_path, allow_source_check_only=True),
                             (False, "authorization_expired"))
            payload["blockers"] = []
            auth_path.write_text(json.dumps(payload), encoding="utf-8")
            self.assertEqual(pilot_authorization_status(auth_path), (False, "authorization_expired"))

    def test_source_check_is_transient_aggregate_only_and_cleans_stage(self):
        with tempfile.TemporaryDirectory(prefix="phase3g-source-check-", dir=str(Path.cwd())) as directory:
            root = Path(directory)
            auth_path = root / "owner-authorization.json"
            payload = {
                "status": "approved_for_internal_pilot",
                "scope": "internal Lahore, Pakistan technical discovery pilot",
                "real_ingestion_permitted_now": True,
                "initially_approved_release": "2026-11-18.0",
                "retention_days_max": 30,
                "rollback_days_max": 7,
                "blockers": [SOURCE_ELIGIBILITY_PENDING],
                "expires_at": "2099-01-01T00:00:00Z",
            }
            auth_path.write_text(json.dumps(payload), encoding="utf-8")
            auth_path.chmod(0o600)
            stage_root = root / "stage"
            stage_root.mkdir(mode=0o700)

            async def fake_worker(release, workdir, consume_batch):
                await consume_batch([{
                    "license_id": "CDLA-Permissive-2.0",
                    "applicable_licenses": ["CDLA-Permissive-2.0"],
                    "source_provenance": {"source_datasets": ["meta", "microsoft"]},
                }])
                return {
                    "release": release,
                    "schema_version": "v2.0.0",
                    "candidate_count": 1,
                    "policy_rejected": 0,
                    "invalid_records": 0,
                    "geographic_exclusions": 0,
                    "duplicates_removed": 0,
                    "eligible_records": 1,
                    "websites_available": 0,
                    "phones_available": 0,
                    "selected_file_count": 1,
                    "selected_declared_bytes": 512,
                    "network_get_count": 1,
                    "network_bytes": 512,
                    "network_server_errors": 0,
                    "duration_seconds": 0.01,
                    "peak_process_rss_kib": 1024,
                    "temporary_bytes_at_query_end": 0,
                    "query_completed": True,
                    "persisted_record_count": 1,
                }

            with patch.dict(regional_index_manager.PILOT_PATHS, {"stage": stage_root}), \
                    patch.object(regional_index_manager, "verify_pilot_storage", return_value={
                        "storage_status": "verified", "retention_copy_status": "verified",
                    }), \
                    patch.object(regional_index_manager, "_source_policy_status",
                                 return_value=(True, "verified_known_sources_unknown_denied")), \
                    patch.object(regional_index_manager, "_run_worker", side_effect=fake_worker), \
                    patch.object(regional_index_manager, "create_async_engine",
                                 side_effect=AssertionError("source_check_must_not_connect_to_database")), \
                    patch.object(regional_index_manager.settings, "REGIONAL_INDEX_ENABLED", True), \
                    patch.object(regional_index_manager.settings, "OVERTURE_ENABLED", True):
                result = asyncio.run(regional_index_manager.check_source_eligibility(
                    "2026-11-18.0", authorization_path=auth_path,
                ))

            self.assertEqual(result["status"], "source_check_completed")
            self.assertTrue(result["source_eligibility_resolved"])
            self.assertEqual(result["dataset_record_counts"], {"meta": 1, "microsoft": 1})
            self.assertEqual(result["license_record_counts"], {"CDLA-Permissive-2.0": 1})
            self.assertEqual(result["records_persisted"], 0)
            self.assertFalse(result["provider_row_values_retained"])
            self.assertEqual(list(stage_root.iterdir()), [])

    def test_storage_attestation_uses_resolved_device_and_time_machine_exclusion(self):
        with tempfile.TemporaryDirectory(prefix="phase3g-storage-fixture-", dir=str(Path.cwd())) as directory:
            root = Path(directory)
            data_volume = root / "data-volume"
            pilot = root / "pilot"
            database = pilot / "database"
            data_volume.mkdir(mode=0o700)
            pilot.mkdir(mode=0o700)
            database.mkdir(mode=0o700)
            device_number = data_volume.stat().st_dev
            facts = {
                "platform_supported": True, "filevault": True, "internal_apfs": True,
                "volume_uuid": "synthetic-volume", "device": "synthetic-device",
                "device_number": device_number,
            }
            backup = {
                "destination_status": "none_configured", "local_snapshot_count": 0,
                "pilot_directory_excluded": True, "pilot_directory_included": False,
                "checks_available": True,
            }
            with patch.object(regional_storage, "DATA_VOLUME", data_volume), \
                    patch.object(regional_storage, "mac_volume_facts", return_value=facts), \
                    patch.object(regional_storage, "_time_machine_facts", return_value=backup):
                verified = regional_storage.verify_pilot_storage(
                    {"database": database}, pilot_root=pilot,
                )
                self.assertEqual(verified["storage_status"], "verified")
                self.assertEqual(verified["retention_copy_status"], "verified")
                backup["pilot_directory_excluded"] = False
                backup["pilot_directory_included"] = True
                blocked = regional_storage.verify_pilot_storage(
                    {"database": database}, pilot_root=pilot,
                )
                self.assertEqual(blocked["storage_status"], "verified")
                self.assertEqual(blocked["retention_copy_status"], "blocked")

    def test_host_storage_prefix_is_not_encryption_evidence(self):
        with patch.object(regional_storage.platform, "system", return_value="Linux"):
            facts = regional_storage.mac_volume_facts(Path("/System/Volumes/Data"))
        self.assertFalse(facts["filevault"])
        self.assertFalse(facts["internal_apfs"])
        self.assertIsNone(facts["device_number"])


if __name__ == "__main__":
    unittest.main()
