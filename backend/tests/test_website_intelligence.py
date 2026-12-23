"""Deterministic analyzer and network-policy tests; no public site access."""

from __future__ import annotations

import asyncio
import errno
import socket
import unittest
from unittest.mock import patch

import httpx
import httpcore

from app.core.config import settings
from app.services.website_intelligence.analyzers import (
    OBSERVED_ABSENT,
    OBSERVED_PRESENT,
    UNKNOWN,
    analyze_inspection_failure,
    analyze_capabilities,
    analyze_identity,
    analyze_mobile,
    analyze_performance,
    analyze_technical_seo,
    analyze_technologies,
)
from app.services.website_intelligence.audit import WebsiteAuditCancelled, inspect_website
from app.services.website_intelligence.fixtures import fixture_resolver, fixture_transport
from app.services.website_intelligence.parsing import (
    PageObservations,
    choose_relevant_pages,
    general_mailto,
    parse_html,
    phone_from_tel,
)
from app.services.website_intelligence.recommendations import build_recommendations
from app.services.website_intelligence.safety import (
    SafeWebsiteClient,
    WebsiteInspectionError,
    _PinnedNetworkBackend,
    normalize_http_url,
    robots_allows,
    resolve_public_addresses,
)
from app.tasks.website_audit_task import _finding_key

INFO_EMAIL = "info" + chr(64) + "example.test"
PERSONAL_EMAIL = "alex" + chr(64) + "example.test"
PUBLIC_FIXTURE_EMAIL = "hello" + chr(64) + "fixture.example.test"


class _ChunkStream(httpx.AsyncByteStream):
    async def __aiter__(self):
        yield b"x" * 80
        yield b"y" * 80

    async def aclose(self):
        return None


class WebsiteUrlSafetyTests(unittest.IsolatedAsyncioTestCase):
    def test_rejects_unsafe_url_syntax_and_ports(self):
        for value in (
            "javascript:alert(1)",
            "file:///etc/passwd",
            "http://user:secret" + chr(64) + "example.test/",
            "http://example.test:8080/",
            "http://localhost/",
            "http://host.local/",
            "https://example.test\\@127.0.0.1/",
        ):
            with self.subTest(value=value), self.assertRaises(WebsiteInspectionError):
                normalize_http_url(value)

    def test_normalizes_public_http_url_and_drops_fragment(self):
        self.assertEqual(normalize_http_url(" HTTPS://ExAmPlE.com/a#b "), "https://example.com/a")

    def test_normalizes_trailing_dot_and_idn_host(self):
        self.assertEqual(normalize_http_url("https://Bücher.example./"), "https://xn--bcher-kva.example/")

    async def test_blocks_private_ipv4_and_ipv6_dns_answers(self):
        for address in ("127.0.0.1", "10.0.0.9", "169.254.1.2", "::1", "fe80::1", "fc00::1", "64:ff9b::a00:1", "::ffff:8.8.8.8"):
            with self.subTest(address=address), self.assertRaises(WebsiteInspectionError) as caught:
                await resolve_public_addresses("example.test", 443, resolver=lambda *_: [address])
            self.assertEqual(caught.exception.code, "restricted_host")

    async def test_mixed_public_and_private_dns_answers_fail_closed(self):
        with self.assertRaises(WebsiteInspectionError) as caught:
            await resolve_public_addresses(
                "example.test", 443, resolver=lambda *_: ["1.1.1.1", "127.0.0.1"]
            )
        self.assertEqual(caught.exception.code, "restricted_host")
        self.assertEqual(caught.exception.details["address_classification"], "contains_non_public_address")
        self.assertEqual(caught.exception.details["non_public_address_count"], 1)

    async def test_empty_dns_result_is_a_resolver_failure(self):
        with self.assertRaises(WebsiteInspectionError) as caught:
            await resolve_public_addresses("example.test", 443, resolver=lambda *_: [])
        self.assertEqual(caught.exception.code, "dns_failure")
        self.assertEqual(caught.exception.details["address_classification"], "no_addresses")

    async def test_dns_failure_classes_distinguish_missing_name_temporary_failure_timeout_and_network(self):
        cases = (
            (socket.gaierror(getattr(socket, "EAI_NONAME", -2), "not found"), "dns_failure", "name_not_found"),
            (socket.gaierror(getattr(socket, "EAI_AGAIN", -3), "temporary"), "dns_temporary_failure", "temporary_resolver_failure"),
            (OSError(errno.ENETUNREACH, "network unavailable"), "network_connectivity_failure", "network_unreachable"),
        )
        for exception, expected_code, expected_class in cases:
            async def resolver(_host, _port, error=exception):
                raise error

            with self.subTest(expected_code=expected_code), self.assertRaises(WebsiteInspectionError) as caught:
                await resolve_public_addresses("example.test", 443, resolver=resolver)
            self.assertEqual(caught.exception.code, expected_code)
            self.assertEqual(caught.exception.details["address_classification"], expected_class)
            self.assertNotIn("not found", caught.exception.details.get("sanitized_error_message", ""))

        async def slow_resolver(_host, _port):
            await asyncio.sleep(0.02)

        with patch("app.services.website_intelligence.safety.DNS_LOOKUP_TIMEOUT_SECONDS", 0.001), \
                self.assertRaises(WebsiteInspectionError) as timeout:
            await resolve_public_addresses("example.test", 443, resolver=slow_resolver)
        self.assertEqual(timeout.exception.code, "dns_timeout")
        self.assertEqual(timeout.exception.details["address_classification"], "resolver_timeout")

    def test_dns_failure_categories_remain_unknown_not_website_absence(self):
        for code, category in (
            ("dns_failure", "dns_failure"),
            ("dns_temporary_failure", "dns_temporary_failure"),
            ("dns_timeout", "dns_timeout"),
            ("dns_resolver_failure", "dns_resolver_failure"),
            ("network_connectivity_failure", "network_connectivity_failure"),
        ):
            with self.subTest(code=code):
                metrics, finding = analyze_inspection_failure("https://example.test/", code)
                self.assertEqual(metrics["failure_category"], category)
                self.assertEqual(finding["observation_status"], "inspection_failed")
                self.assertIn("does not establish permanent website failure", finding["scope_limitations"])

    async def test_accepts_mixed_public_ipv4_ipv6_and_calls_resolver_once(self):
        calls = []

        def resolver(host, port):
            calls.append((host, port))
            return ["1.1.1.1", "2606:4700:4700::1111"]

        addresses = await resolve_public_addresses("example.test", 443, resolver=resolver)
        self.assertEqual(addresses, ["1.1.1.1", "2606:4700:4700::1111"])
        self.assertEqual(calls, [("example.test", 443)])

    async def test_pinned_backend_tries_only_prevalidated_alternate_addresses(self):
        class Backend:
            def __init__(self):
                self.tried = []

            async def connect_tcp(self, address, port, **_kwargs):
                self.tried.append((address, port))
                if len(self.tried) == 1:
                    raise httpcore.ConnectError("IPv6 path unavailable")
                return "connected"

        pinned = _PinnedNetworkBackend({"example.test": ("2606:4700:4700::1111", "1.1.1.1")})
        pinned.backend = Backend()
        self.assertEqual(await pinned.connect_tcp(b"example.test", 443), "connected")
        self.assertEqual(pinned.backend.tried, [("2606:4700:4700::1111", 443), ("1.1.1.1", 443)])


class SafeWebsiteClientTests(unittest.IsolatedAsyncioTestCase):
    async def _fetch(self, handler, url="https://site.example.test/"):
        transport = httpx.MockTransport(handler)
        with patch.object(settings, "WEBSITE_DOMAIN_MIN_INTERVAL_SECONDS", 0.1):
            async with SafeWebsiteClient(resolver=lambda *_: ["93.184.216.34"], transport=transport) as client:
                return await client.fetch(url)

    async def test_success_validates_robots_and_reads_html(self):
        seen = []

        async def handler(request):
            seen.append(request.url.path)
            if request.url.path == "/robots.txt":
                return httpx.Response(404, request=request)
            return httpx.Response(200, text="<html><title>Fixture</title></html>", headers={"content-type": "text/html"}, request=request)

        result = await self._fetch(handler)
        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.final_url, "https://site.example.test/")
        self.assertIsNone(result.tls_verified, "MockTransport does not establish or verify TLS")
        self.assertEqual(result.body, b"<html><title>Fixture</title></html>")
        self.assertEqual(seen, ["/robots.txt", "/"])

    async def test_rejects_dns_rebinding_before_any_http_request(self):
        answers = iter([["93.184.216.34"], ["127.0.0.1"]])
        seen = []

        async def handler(request):
            seen.append(request.url.path)
            return httpx.Response(404, request=request)

        transport = httpx.MockTransport(handler)
        async def resolver(*_args):
            return next(answers)

        with patch.object(settings, "WEBSITE_DOMAIN_MIN_INTERVAL_SECONDS", 0.1):
            async with SafeWebsiteClient(resolver=resolver, transport=transport) as client:
                with self.assertRaises(WebsiteInspectionError) as caught:
                    await client.fetch("https://rebind.example.test/")
        self.assertEqual(caught.exception.code, "restricted_host")
        self.assertEqual(seen, ["/robots.txt"])
        self.assertNotIn("/", seen, "the rebound page destination must not be contacted")

    async def test_revalidates_redirect_destination_before_request(self):
        seen = []

        async def handler(request):
            seen.append(request.url.host)
            if request.url.path == "/robots.txt":
                return httpx.Response(404, request=request)
            return httpx.Response(302, headers={"location": "http://127.0.0.1/admin"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "restricted_host")
        self.assertNotIn("127.0.0.1", seen)

    async def test_revalidates_cross_authority_robots_redirect_before_request(self):
        seen = []

        async def handler(request):
            seen.append((request.url.host, request.url.path))
            return httpx.Response(302, headers={"location": "http://127.0.0.1/private"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "restricted_host")
        self.assertEqual(seen, [("site.example.test", "/robots.txt")])

    async def test_robots_disallow_is_fail_closed(self):
        async def handler(request):
            if request.url.path == "/robots.txt":
                return httpx.Response(200, text="User-agent: *\nDisallow: /\n", request=request)
            return httpx.Response(200, text="<html></html>", headers={"content-type": "text/html"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "robots_disallowed")

    async def test_robots_redirect_is_followed_and_recorded(self):
        seen = []

        async def handler(request):
            seen.append((request.url.host, request.url.path))
            if request.url.host == "site.example.test" and request.url.path == "/robots.txt":
                return httpx.Response(301, headers={"location": "https://cdn.example.test/policies/site.txt"}, request=request)
            if request.url.path == "/policies/site.txt":
                return httpx.Response(200, text="User-agent: *\nAllow: /\n", headers={"content-type": "text/plain"}, request=request)
            return httpx.Response(200, text="<html><h1>Public site</h1></html>", headers={"content-type": "text/html"}, request=request)

        result = await self._fetch(handler)
        self.assertEqual(result.robots_status, 200)
        self.assertEqual(result.robots_policy, "rules_allow")
        self.assertEqual(len(result.robots_redirects), 1)
        self.assertEqual(result.robots_redirects[0]["to_url"], "https://cdn.example.test/policies/site.txt")
        self.assertEqual(seen[-1], ("site.example.test", "/"))

    async def test_robots_five_redirects_are_supported(self):
        redirects = []

        async def handler(request):
            if request.url.path == "/robots.txt":
                return httpx.Response(302, headers={"location": "/rules/1"}, request=request)
            if request.url.path.startswith("/rules/"):
                step = int(request.url.path.rsplit("/", 1)[1])
                redirects.append(step)
                if step < 5:
                    return httpx.Response(302, headers={"location": f"/rules/{step + 1}"}, request=request)
                return httpx.Response(200, text="User-agent: *\nAllow: /\n", request=request)
            return httpx.Response(200, text="<html><h1>Public site</h1></html>", headers={"content-type": "text/html"}, request=request)

        result = await self._fetch(handler)
        self.assertEqual(len(result.robots_redirects), 5)
        self.assertEqual(redirects, [1, 2, 3, 4, 5])

    async def test_robots_sixth_redirect_stops_without_fetching_destination(self):
        seen = []

        async def handler(request):
            seen.append(request.url.path)
            step = 0 if request.url.path == "/robots.txt" else int(request.url.path.rsplit("/", 1)[1])
            return httpx.Response(302, headers={"location": f"/rules/{step + 1}"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "robots_redirect_limit")
        self.assertNotIn("/rules/6", seen)

    async def test_robots_403_is_unavailable_not_explicit_disallow(self):
        seen = []

        async def handler(request):
            seen.append(request.url.path)
            if request.url.path == "/robots.txt":
                return httpx.Response(403, request=request)
            return httpx.Response(200, text="<html></html>", headers={"content-type": "text/html"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "robots_unavailable")
        self.assertEqual(caught.exception.details["robots_status"], 403)
        self.assertEqual(caught.exception.details["robots_failure_class"], "unavailable_fail_closed")
        self.assertEqual(seen, ["/robots.txt"])

    async def test_robots_5xx_is_unreachable_and_fail_closed(self):
        async def handler(request):
            return httpx.Response(503, headers={"retry-after": "5"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "robots_unreachable")
        self.assertEqual(caught.exception.details["robots_status"], 503)

    async def test_transient_robots_503_retries_once_then_continues(self):
        attempts = 0

        async def handler(request):
            nonlocal attempts
            if request.url.path == "/robots.txt":
                attempts += 1
                if attempts == 1:
                    return httpx.Response(503, headers={"retry-after": "0"}, request=request)
                return httpx.Response(404, request=request)
            return httpx.Response(200, text="<html><h1>Public site</h1></html>", headers={"content-type": "text/html"}, request=request)

        result = await self._fetch(handler)
        self.assertEqual(attempts, 2)
        self.assertEqual(result.robots_request_attempts, 2)

    def test_robots_group_precedence_longest_match_and_encoding(self):
        ua = "LeadMapAuditBot/1.0"
        self.assertTrue(robots_allows([
            "User-agent: *", "Disallow: /",
            "User-agent: leadmapauditbot", "Disallow: /private/",
            "User-agent: LeadMapAuditBot", "Allow: /private/a",
        ], ua, "https://example.test/private/a"))
        self.assertFalse(robots_allows(["User-agent: *", "Disallow: /private/$"], ua, "https://example.test/private/"))
        self.assertTrue(robots_allows(["User-agent: *", "Disallow: /private$"], ua, "https://example.test/private/child"))
        self.assertFalse(robots_allows(["User-agent: *", "Disallow: /caf%C3%A9"], ua, "https://example.test/café"))
        self.assertFalse(robots_allows(["User-agent: *", "Disallow: /a%2Fb"], ua, "https://example.test/a%2fb"))
        self.assertTrue(robots_allows(["User-agent: *", "Disallow:", "Allow: /private"], ua, "https://example.test/private"))

    def test_specific_robots_group_replaces_wildcard_and_allow_wins_tie(self):
        ua = "LeadMapAuditBot/1.0"
        self.assertTrue(robots_allows([
            "User-agent: *", "Disallow: /",
            "User-agent: otherbot", "Allow: /",
            "User-agent: LeadMapAuditBot", "Allow: /",
        ], ua, "https://example.test/public"))
        self.assertTrue(robots_allows([
            "User-agent: *", "Disallow: /private$", "Allow: /private$",
        ], ua, "https://example.test/private"))

    async def test_http_server_status_is_preserved(self):
        async def handler(request):
            if request.url.path == "/robots.txt":
                return httpx.Response(404, request=request)
            return httpx.Response(503, text="busy", request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "server_error")
        self.assertEqual(caught.exception.details["http_status"], 503)

    async def test_auth_forbidden_and_rate_limit_are_classified_separately(self):
        for status, expected in ((401, "access_requires_auth"), (403, "access_forbidden"), (429, "rate_limited")):
            async def handler(request, response_status=status):
                if request.url.path == "/robots.txt":
                    return httpx.Response(404, request=request)
                return httpx.Response(response_status, request=request)

            with self.subTest(status=status), self.assertRaises(WebsiteInspectionError) as caught:
                await self._fetch(handler)
            self.assertEqual(caught.exception.code, expected)
            self.assertEqual(caught.exception.details["http_status"], status)

    async def test_unsupported_content_type_is_not_parsed_as_html(self):
        async def handler(request):
            if request.url.path == "/robots.txt":
                return httpx.Response(404, request=request)
            return httpx.Response(200, text="{}", headers={"content-type": "application/json"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "unsupported_content_type")
        self.assertEqual(caught.exception.details["content_type"], "application/json")

    async def test_tls_certificate_failure_is_classified(self):
        async def handler(request):
            raise httpx.ConnectError("certificate verify failed", request=request)

        with self.assertRaises(WebsiteInspectionError) as caught:
            await self._fetch(handler)
        self.assertEqual(caught.exception.code, "certificate_error")

    async def test_oversized_declared_and_streamed_responses_are_bounded(self):
        async def declared_handler(request):
            if request.url.path == "/robots.txt":
                return httpx.Response(404, request=request)
            return httpx.Response(200, content=b"x", headers={"content-type": "text/html", "content-length": "1000001"}, request=request)

        with self.assertRaises(WebsiteInspectionError) as declared:
            await self._fetch(declared_handler)
        self.assertEqual(declared.exception.code, "response_too_large")

        original_max = settings.WEBSITE_MAX_RESPONSE_BYTES
        settings.WEBSITE_MAX_RESPONSE_BYTES = 100
        try:
            async def streamed_handler(request):
                if request.url.path == "/robots.txt":
                    return httpx.Response(404, request=request)
                return httpx.Response(200, stream=_ChunkStream(), headers={"content-type": "text/html"}, request=request)
            with self.assertRaises(WebsiteInspectionError) as streamed:
                await self._fetch(streamed_handler)
            self.assertEqual(streamed.exception.code, "response_too_large")
        finally:
            settings.WEBSITE_MAX_RESPONSE_BYTES = original_max

    async def test_legitimate_homepage_slightly_above_old_cap_remains_bounded_and_readable(self):
        original_max = settings.WEBSITE_MAX_RESPONSE_BYTES
        settings.WEBSITE_MAX_RESPONSE_BYTES = 1_000_000
        try:
            body = b"<html><body>" + (b"x" * 600_000) + b"</body></html>"

            async def handler(request):
                if request.url.path == "/robots.txt":
                    return httpx.Response(404, request=request)
                return httpx.Response(200, content=body, headers={"content-type": "text/html"}, request=request)

            result = await self._fetch(handler)
            self.assertEqual(len(result.body), len(body))
        finally:
            settings.WEBSITE_MAX_RESPONSE_BYTES = original_max


class HtmlAnalyzerTests(unittest.TestCase):
    def test_extracts_seo_mobile_links_structured_business_and_safe_contact(self):
        html = f"""<html><head><title>Fixture Dental</title><meta name="description" content="Care">
<meta name="viewport" content="width=device-width, initial-scale=1"><link rel="canonical" href="/">
<script type="application/ld+json">{{"@type":"Dentist","name":"Fixture Dental","telephone":"+15125550100","address":{{"addressLocality":"Austin"}}}}</script>
<script src="/wp-content/site.js"></script></head><body><h1>Fixture Dental</h1>
<a href="/contact">Contact</a><a href="https://bookings.external.test/book">Book appointment</a>
<a href="mailto:{INFO_EMAIL}">Info</a><a href="mailto:{PERSONAL_EMAIL}">Person</a>
<a href="tel:+15125550100">Phone</a><a href="tel:+15125550100">Duplicate</a><img src="/a.jpg" alt="">
<style>.fixed {{ width: 1200px }}</style></body></html>"""
        page = parse_html("https://fixture.example.test/", html.encode())
        self.assertEqual(page.title, "Fixture Dental")
        self.assertEqual(page.viewport, "width=device-width, initial-scale=1")
        self.assertEqual(len(page.h1), 1)
        self.assertEqual(len(page.jsonld), 1)
        self.assertEqual(general_mailto("mailto:" + INFO_EMAIL), INFO_EMAIL)
        self.assertIsNone(general_mailto("mailto:" + PERSONAL_EMAIL))
        self.assertEqual(phone_from_tel("tel:+15125550100")[0], "+15125550100")
        pages = choose_relevant_pages(page.page_url, page.links, 5)
        self.assertEqual(len(pages), 1)
        self.assertTrue(pages[0][0].endswith("/contact"))
        contacts, contacts_rows = analyze_capabilities([page], page.page_url, "dentist")
        self.assertTrue(any(item["finding_code"] == "capability.booking_link.detected" for item in contacts))
        self.assertEqual(len([item for item in contacts_rows if item["contact_type"] == "business_phone"]), 1)
        self.assertEqual(len([item for item in contacts_rows if item["contact_type"] == "business_email"]), 1)

    def test_unknown_technology_is_not_reported_as_absent(self):
        page = PageObservations(page_url="https://example.test/", title="Example")
        findings = analyze_technologies([page])
        self.assertEqual(findings[0]["finding_code"], "technology.unknown")
        self.assertEqual(findings[0]["observation_status"], UNKNOWN)

    def test_mobile_static_findings_do_not_claim_rendered_overflow(self):
        page = PageObservations(page_url="https://example.test/", viewport=None, styles=[".wide { width: 1200px }"])
        findings = analyze_mobile([page])
        self.assertIn("mobile.viewport_meta.missing", {item["finding_code"] for item in findings})
        fixed = next(item for item in findings if item["finding_code"] == "mobile.fixed_width_css.indicator")
        self.assertIn("does not prove rendered overflow", fixed["scope_limitations"])

    def test_responsive_max_width_is_not_reported_as_fixed_width(self):
        page = PageObservations(
            page_url="https://example.test/",
            styles=[".container { max-width: 1200px; width: 100%; }"],
        )
        codes = {item["finding_code"] for item in analyze_mobile([page])}
        self.assertNotIn("mobile.fixed_width_css.indicator", codes)

    def test_external_stylesheet_url_is_not_scanned_as_css(self):
        page = PageObservations(
            page_url="https://example.test/",
            styles=["https://cdn.example.test/theme.css?width:1200px"],
        )
        codes = {item["finding_code"] for item in analyze_mobile([page])}
        self.assertNotIn("mobile.fixed_width_css.indicator", codes)

    def test_url_parameter_inside_css_is_not_a_width_declaration(self):
        page = PageObservations(
            page_url="https://example.test/",
            styles=[".hero { background: url('/image?width:1200px') center; }"],
        )
        codes = {item["finding_code"] for item in analyze_mobile([page])}
        self.assertNotIn("mobile.fixed_width_css.indicator", codes)

    def test_fixed_width_indicator_requires_at_least_one_thousand_pixels(self):
        page = PageObservations(
            page_url="https://example.test/",
            styles=[".wide { width: 1200px } .narrow { min-width: 1000px }"],
        )
        fixed = [item for item in analyze_mobile([page]) if item["finding_code"] == "mobile.fixed_width_css.indicator"]
        self.assertEqual(len(fixed), 1)
        self.assertEqual(fixed[0]["measurement_values"]["width_px"], [1000, 1200])

    def test_technical_seo_uses_only_observed_markup(self):
        page = PageObservations(page_url="https://example.test/", title=None, description=None, h1=[], images=[])
        findings = analyze_technical_seo([page])
        codes = {item["finding_code"] for item in findings}
        self.assertIn("seo.title.missing", codes)
        self.assertIn("seo.meta_description.missing", codes)
        self.assertIn("seo.local_business_schema.not_detected", codes)
        self.assertNotIn("ranking", " ".join(item["observation"] for item in findings).casefold())

    def test_sparse_javascript_shell_keeps_unseen_capabilities_and_seo_unknown(self):
        page = parse_html(
            "https://restaurant.example.test/",
            b'<html><head><meta name="viewport" content="width=device-width"></head>'
            b'<body><div id="app"></div><script src="/assets/app.js"></script></body></html>',
        )
        self.assertEqual(page.script_count, 1)
        capability_findings, _contacts = analyze_capabilities([page], page.page_url, "restaurant")
        capabilities = {item["finding_code"]: item["observation_status"] for item in capability_findings}
        self.assertEqual(capabilities["capability.menu.unknown"], UNKNOWN)
        self.assertEqual(capabilities["capability.contact_page.unknown"], UNKNOWN)
        self.assertEqual(capabilities["capability.form.unknown"], UNKNOWN)
        self.assertEqual(capabilities["capability.booking_link.unknown"], UNKNOWN)
        self.assertFalse(any(code.endswith("not_detected") for code in capabilities))
        seo = {item["finding_code"]: item["observation_status"] for item in analyze_technical_seo([page])}
        self.assertEqual(seo["seo.h1.unknown"], UNKNOWN)
        self.assertEqual(seo["seo.local_business_schema.unknown"], UNKNOWN)

    def test_verified_identity_requires_name_and_local_evidence(self):
        page = parse_html("https://fixture.example.test/", b'<html><head><title>Fixture Dental</title></head><body>Austin</body></html>')
        verified = analyze_identity({"name": "Fixture Dental", "city": "Austin"}, [page])
        unrelated = analyze_identity({"name": "Fixture Dental", "city": "Dallas"}, [page])
        self.assertEqual(verified["status"], "verified_official")
        self.assertEqual(unrelated["status"], "candidate_uncertain")

    def test_no_service_suggestion_without_verified_identity_or_supporting_finding(self):
        finding = {"finding_code": "mobile.viewport_meta.missing", "observation_status": OBSERVED_ABSENT}
        self.assertEqual(build_recommendations([finding], identity_verified=False, category="dentist"), [])
        self.assertEqual(build_recommendations([], identity_verified=True, category="dentist"), [])

    def test_facebook_link_is_not_mistaken_for_booking_and_duplicate_contacts_dedupe(self):
        page = parse_html("https://practice.example.test/", f"""<html><body>
            <a href="https://facebook.com/practice">Facebook</a>
            <a href="mailto:{'info' + chr(64) + 'practice.example'}">Email</a>
            <a href="mailto:{'info' + chr(64) + 'practice.example'}">Email us</a>
            <p>For inquiries contact {'info' + chr(64) + 'practice.example'}</p>
        </body></html>""".encode())
        findings, contacts = analyze_capabilities([page], page.page_url, "dentist")
        codes = {finding["finding_code"] for finding in findings}
        self.assertIn("capability.booking_link.not_detected", codes)
        self.assertEqual(sum(contact["contact_type"] == "business_email" for contact in contacts), 1)


class WebsiteFindingPersistenceKeyTests(unittest.TestCase):
    def test_duplicate_signals_on_same_page_get_unique_deterministic_keys(self):
        finding = {
            "finding_code": "seo.title.present",
            "source_url": "https://business.example/contact",
        }
        keys = [_finding_key(finding, occurrence) for occurrence in range(3)]
        self.assertEqual(len(set(keys)), 3)
        self.assertEqual(keys[0], _finding_key(finding, 0))
        self.assertTrue(all(len(key) <= 160 for key in keys))


class WebsiteAuditPipelineTests(unittest.IsolatedAsyncioTestCase):
    async def _audit(self, host="healthy.example.test", business_name="Fixture Neighborhood Dental", cancelled=None):
        progress = []

        async def is_cancelled():
            return bool(cancelled and cancelled())

        async def on_progress(current, total):
            progress.append((current, total))

        business = {"name": business_name, "city": "Austin", "phone": None, "primary_category": "dentist", "place_types": ["dentist"]}
        with patch.object(settings, "WEBSITE_DOMAIN_MIN_INTERVAL_SECONDS", 0.1):
            result = await inspect_website(
                business,
                f"https://{host}/",
                cancelled=is_cancelled,
                progress=on_progress,
                resolver=fixture_resolver,
                transport=fixture_transport(),
            )
        return result, progress

    async def test_static_fixture_audit_completes_supported_analyzers_with_browser_disabled(self):
        result, progress = await self._audit()
        self.assertEqual(result["status"], "completed")
        self.assertEqual(result["identity_status"], "verified_official")
        self.assertTrue(result["pages"])
        self.assertIn("browser", result["analyzer_status"])
        self.assertEqual(result["analyzer_status"]["browser"], "disabled_unisolated")
        self.assertEqual(result["analyzer_status"]["supported_static_pipeline"], "completed")
        self.assertGreater(result["metrics"]["application_response_bytes"], 0)
        self.assertEqual(result["metrics"]["raw_network_bytes"], None)
        self.assertTrue(progress)

    async def test_unrelated_candidate_has_no_recommendations(self):
        result, _ = await self._audit(host="unrelated.example.test")
        self.assertEqual(result["identity_status"], "candidate_uncertain")
        self.assertEqual(result["recommendations"], [])
        identity = next(item for item in result["findings"] if item["category"] == "website_identity")
        self.assertEqual(identity["observation_status"], UNKNOWN)

    async def test_partial_page_failure_retains_successful_homepage_and_marks_incomplete(self):
        result, _ = await self._audit(host="partial.example.test")
        self.assertEqual(result["status"], "partial")
        self.assertTrue(any(page["outcome"] == "success" for page in result["pages"]))
        self.assertTrue(any(page["outcome"] == "server_error" for page in result["pages"]))
        self.assertTrue(any(request.get("error_code") == "server_error" for request in result["metrics"]["request_history"]))
        self.assertGreater(result["metrics"]["application_response_bytes"], 0)

    async def test_analyzer_failure_preserves_other_findings_and_records_partial_state(self):
        async def cancelled(): return False
        async def progress(_current, _total): return None
        business = {"name": "Fixture Neighborhood Dental", "city": "Austin", "primary_category": "dentist"}
        with patch.object(settings, "WEBSITE_DOMAIN_MIN_INTERVAL_SECONDS", 0.1), patch(
            "app.services.website_intelligence.audit.analyze_mobile", side_effect=RuntimeError("fixture analyzer fault")
        ):
            result = await inspect_website(
                business, "https://healthy.example.test/", cancelled=cancelled, progress=progress,
                resolver=fixture_resolver, transport=fixture_transport(),
            )
        codes = {finding["finding_code"] for finding in result["findings"]}
        self.assertEqual(result["status"], "partial")
        self.assertIn("availability.http_response.success", codes)
        self.assertIn("analyzer.mobile_static.failed", codes)
        self.assertEqual(result["analyzer_status"]["mobile_static"], "failed")

    async def test_cancellation_stops_before_network_inspection(self):
        async def cancelled():
            return True

        async def progress(_current, _total):
            return None

        with self.assertRaises(WebsiteAuditCancelled):
            await inspect_website(
                {"name": "Fixture Neighborhood Dental", "city": "Austin"},
                "https://healthy.example.test/",
                cancelled=cancelled,
                progress=progress,
                resolver=fixture_resolver,
                transport=fixture_transport(),
            )


if __name__ == "__main__":
    unittest.main()
