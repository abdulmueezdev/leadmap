import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from app.services.overture_places import (
    _MAX_SELECTED_PLACE_FILES,
    _PROVIDER_COLUMNS,
    _select_place_files,
    _validate_provider_schema,
    _validated_place_path,
    normalize_feature,
    OvertureProviderError,
)


RELEASE = "2026-11-18.0"
PREFIX = f"s3://overturemaps-us-west-2/release/{RELEASE}/theme=places/type=place/"
BBOX = (-2.46, 53.34, -2.05, 53.60)


class FakeConnection:
    def __init__(self, rows=None, error=None):
        self.rows = rows or []
        self.error = error
        self.query = None
        self.params = None

    def execute(self, query, params):
        self.query = query
        self.params = params
        if self.error:
            raise self.error
        return self

    def fetchall(self):
        return self.rows


class OvertureStacTests(unittest.TestCase):
    def test_spatial_selection_uses_pinned_place_collection_and_validates_path(self):
        path = PREFIX + "part-00000.parquet"
        connection = FakeConnection([(path, 771_000_000, -3.0, 52.0, -1.0, 55.0)])
        paths, stats = _select_place_files(connection, RELEASE, BBOX)
        self.assertEqual(paths, [path])
        self.assertIn("collection = 'place'", connection.query)
        self.assertIn("bbox.xmin < ? AND bbox.xmax > ?", connection.query)
        self.assertEqual(connection.params[1:], [-2.05, -2.46, 53.60, 53.34])
        self.assertEqual(stats["stac_selected_file_count"], 1)
        self.assertEqual(stats["stac_selected_declared_bytes"], 771_000_000)

    def test_empty_spatial_selection_is_empty_without_wildcard_fallback(self):
        connection = FakeConnection()
        paths, stats = _select_place_files(connection, RELEASE, BBOX)
        self.assertEqual(paths, [])
        self.assertEqual(stats["stac_selected_file_count"], 0)
        self.assertNotIn("*", connection.query)

    def test_stac_failure_fails_closed(self):
        with self.assertRaises(OvertureProviderError) as raised:
            _select_place_files(FakeConnection(error=OSError("index unavailable")), RELEASE, BBOX)
        self.assertEqual(raised.exception.metadata["failure_kind"], "stac_index")
        self.assertNotIn("index unavailable", str(raised.exception))

    def test_only_pinned_aws_place_paths_are_accepted(self):
        for path in (
            "s3://other-bucket/release/2026-11-18.0/theme=places/type=place/part.parquet",
            PREFIX.replace(RELEASE, "2026-10-01.0") + "part.parquet",
            PREFIX + "../place/other.parquet",
            PREFIX + "part.parquet?token=ignored",
            "https://example.org/place.parquet",
        ):
            with self.subTest(path=path), self.assertRaises(OvertureProviderError):
                _validated_place_path(path, RELEASE)

    def test_file_count_and_declared_bytes_are_bounded(self):
        too_many = [
            (f"{PREFIX}part-{index}.parquet", 1, -3.0, 52.0, -1.0, 55.0)
            for index in range(_MAX_SELECTED_PLACE_FILES + 1)
        ]
        with self.assertRaises(OvertureProviderError) as raised:
            _select_place_files(FakeConnection(too_many), RELEASE, BBOX)
        self.assertEqual(raised.exception.metadata["failure_kind"], "stac_selection_limit")
        with self.assertRaises(OvertureProviderError) as raised:
            _select_place_files(FakeConnection([(PREFIX + "large.parquet", 2_500_000_001)]), RELEASE, BBOX)
        self.assertEqual(raised.exception.metadata["failure_kind"], "stac_selection_limit")

    def test_returned_provider_schema_is_checked_before_normalization(self):
        types = [
            "VARCHAR", "VARCHAR", "VARCHAR", "VARCHAR[]", "VARCHAR[]", "DOUBLE",
            "STRUCT(freeform VARCHAR)", "STRUCT(dataset VARCHAR)[]", "VARCHAR", "DOUBLE", "DOUBLE",
        ]
        _validate_provider_schema(list(_PROVIDER_COLUMNS), types)
        with self.assertRaises(OvertureProviderError) as raised:
            _validate_provider_schema(list(_PROVIDER_COLUMNS), types[:-1] + ["VARCHAR"])
        self.assertEqual(raised.exception.metadata["failure_kind"], "provider_schema")

    def test_unprojected_contact_fields_remain_unknown(self):
        normalized = normalize_feature({
            "id": "synthetic-fixture-id", "name": "Synthetic fixture business",
            "primary_category": "plumber", "categories": {"alternates": [], "hierarchy": []},
            "sources": [{"dataset": "Overture", "license": "CDLA-Permissive-2.0"}],
            "address": {"freeform": "Fixture address", "locality": "Fixture city", "country": "GB"},
            "latitude": 53.4, "longitude": -2.2,
        }, RELEASE)
        self.assertIsNone(normalized["website"])
        self.assertIsNone(normalized["phone"])
        self.assertEqual(normalized["website_status"], "unknown")
        self.assertEqual(normalized["field_states"]["website"], "unknown")


if __name__ == "__main__":
    unittest.main()
