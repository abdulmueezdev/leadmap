"""Policy, cohort and cancellation regressions for Phase 2C."""
import asyncio
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.services.discovery_locations import get_location
from app.services.overture_places import OverturePlacesProvider, OvertureProviderError, _profile_metrics
from app.services.website_intelligence import REQUIRED_STATIC, static_complete
from app.services.website_intelligence.analyzers import analyze_identity, likely_client_rendered
from app.services.website_intelligence.parsing import choose_relevant_pages, parse_html
from app.services.website_intelligence.recommendations import (
    MINOR, POTENTIAL, SUPPORTED, build_recommendations,
)
from pilot_evidence import load_cohort


HOME = "https://sample.example.test/"


class StaticPolicyTests(unittest.TestCase):
    def test_cohort_reuse_and_mutation_rejection(self):
        first = load_cohort()
        self.assertEqual(load_cohort(), first)
        self.assertEqual(len(first["records"]), 12)
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "pins.json"
            import json
            first["records"][0]["name"] = "Replacement business"
            path.write_text(json.dumps(first))
            with self.assertRaisesRegex(ValueError, "cohort_digest"):
                load_cohort(path)

    def test_required_profile_rejects_missing_or_failed_stage(self):
        stages = dict.fromkeys(REQUIRED_STATIC, "completed")
        stages["website_resolution"] = "verified_official"
        self.assertTrue(static_complete(stages, identity_verified=True))
        for required in REQUIRED_STATIC:
            with self.subTest(required=required):
                self.assertFalse(static_complete({**stages, required:"failed"}, identity_verified=True))
                self.assertFalse(static_complete({k:v for k,v in stages.items() if k != required}, identity_verified=True))

    def test_static_content_under_root(self):
        sparse = parse_html(HOME, b'<div id="root"></div><script src="/app.js"></script>')
        rich = parse_html(HOME, b'<div id="root"><h1>Home</h1>' + b'<p>This page describes the plumbing service available to customers.</p>'*8 + b'</div>')
        self.assertTrue(likely_client_rendered(sparse))
        self.assertFalse(likely_client_rendered(rich))
        selection = choose_relevant_pages(HOME, [
            {"href":HOME + "boiler-service-plans.pdf", "text":"Service plans"},
            {"href":HOME + "contact", "text":"Contact"},
        ], 4)
        self.assertEqual(selection, [(HOME + "contact", "contact")])

    def test_recommendation_grade_and_required_evidence(self):
        def finding(code, state="observed_present", **values):
            return dict(finding_code=code, observation_status=state, source_url=HOME,
                        evidence_confidence="high", measurement_values=values)
        findings = [
            finding("seo.meta_description.missing", "observed_absent"),
            finding("mobile.viewport_meta.missing", "observed_absent"),
            finding("performance.html_response.slow", response_time_ms=3000),
            finding("capability.booking_link.detected"),
            finding("capability.booking_link.not_detected", "observed_absent"),
            finding("capability.phone_booking.detected"),
            finding("technology.cms.unknown"),
        ]
        context = dict(identity_verified=True, category="dentist", homepage=HOME)
        rows = build_recommendations(findings, **context)
        grades = {r["service_category"]:r["classification"] for r in rows}
        self.assertEqual(grades, {"technical_seo":MINOR, "mobile_optimization":POTENTIAL,
                                  "website_performance_optimization":POTENTIAL})
        self.assertTrue(all(row["evidence_indices"] and row["human_verification_required"] for row in rows))
        self.assertEqual(build_recommendations(findings, **{**context,"identity_verified":False}), [])
        self.assertEqual(build_recommendations(findings, complete=False, **context), [])
        self.assertEqual(build_recommendations([], **context), [])
        findings.append(finding("seo.title.missing", "observed_absent", head_present=True))
        seo = next(row for row in build_recommendations(findings, **context) if row["service_category"] == "technical_seo")
        self.assertEqual(seo["classification"], SUPPORTED)

    def test_identity_cases(self):
        business = {"name":"Waters Dental Ltd", "city":"Manchester", "country":"United Kingdom"}
        cases = (
            ("exact", "Waters Dental Ltd", "Based in Manchester", HOME, True),
            ("trading suffix", "Waters Dental", "Dental care in Manchester", HOME, True),
            ("multi-location", "Waters Dental", "Clinics in Manchester and Leeds", HOME, True),
            ("unrelated franchise branch", "Waters Dental", "Glasgow only", HOME, False),
            ("redirect destination", "Waters Dental", "Manchester practice", "https://new.example.test/", True),
            ("secondary contact page", "Waters Dental", "Visit our Manchester office", HOME+"contact", True),
            ("similar name", "Waters Dental Design", "Manchester laboratory", HOME, False),
            ("provider only", "Home", "Welcome", HOME, False),
        )
        for label, title, body, url, expected in cases:
            with self.subTest(label=label):
                page = parse_html(url, f"<html><head><title>{title}</title></head><body><p>{body}</p></body></html>".encode())
                self.assertEqual(analyze_identity(business, [page])["status"] == "verified_official", expected)

    def test_profiler_projects_only_numeric_diagnostics(self):
        self.assertEqual(_profile_metrics({"query":{"sql":"private", "total_time":3.2},
                                           "system":{"peak_temp_dir_size":0}}),
                         {"query_total_time":3.2, "system_peak_temp_dir_size":0})


class ProviderDeadlineTests(unittest.IsolatedAsyncioTestCase):
    async def test_stalled_native_child_is_reaped(self):
        real_create = asyncio.create_subprocess_exec
        processes = []
        async def spawn(*args, **kwargs):
            proc = await real_create(sys.executable, "-c", "import time; time.sleep(60)", **kwargs)
            processes.append(proc)
            return proc
        adapter = OverturePlacesProvider(timeout_seconds=0.1)
        with patch("app.services.overture_places.asyncio.create_subprocess_exec", side_effect=spawn):
            with self.assertRaises(OvertureProviderError) as failure:
                await adapter._attempt("plumbers", get_location("manchester_gb"), 5, None, 0.1)
        self.assertEqual(failure.exception.code, "provider_timeout")
        self.assertEqual(failure.exception.metadata["timeout_kind"], "query_deadline")
        self.assertTrue(failure.exception.metadata["child_reaped"])
        self.assertIsNotNone(processes[0].returncode)

    async def test_retry_exhaustion_cannot_return_empty_success(self):
        adapter = OverturePlacesProvider(timeout_seconds=0.1)
        attempts = AsyncMock(side_effect=[
            OvertureProviderError("provider_timeout", {"timeout_kind":"query_deadline"}),
            OvertureProviderError("provider_timeout", {"timeout_kind":"remote_io"}),
        ])
        with patch.object(adapter, "_attempt", attempts):
            with self.assertRaises(OvertureProviderError) as failure:
                await adapter.search("plumbers", "manchester_gb", 5)
        self.assertEqual(attempts.await_count, 2)
        self.assertEqual(failure.exception.code, "provider_timeout")
        self.assertEqual([v["timeout_kind"] for v in failure.exception.metadata["attempts"]],
                         ["query_deadline", "remote_io"])
