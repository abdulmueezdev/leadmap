"""Deterministic public-site-shaped HTTP responses for integration tests only."""

from __future__ import annotations

import asyncio
import os
import re
import time
from pathlib import Path

import httpx

FIXTURE_IP = "93.184.216.34"
INFO_EMAIL = "info" + chr(64) + "example.test"
HELLO_EMAIL = "hello" + chr(64) + "fixture.example.test"


def fixture_resolver(host: str, _port: int) -> list[str]:
    if not host.endswith(".example.test"):
        return ["127.0.0.1"]
    return [FIXTURE_IP]


def fixture_transport() -> httpx.MockTransport:
    async def handler(request: httpx.Request) -> httpx.Response:
        host = request.url.host
        path = request.url.path
        if not host.endswith(".example.test"):
            return httpx.Response(403, request=request)
        if path == "/robots.txt":
            if host.startswith("robots-blocked."):
                return httpx.Response(200, text="User-agent: *\nDisallow: /\n", request=request)
            return httpx.Response(404, request=request)
        if host.startswith("redirect-private.") and path == "/":
            return httpx.Response(302, headers={"location": "http://127.0.0.1/admin"}, request=request)
        if host.startswith("timeout."):
            raise httpx.ReadTimeout("fixture timeout", request=request)
        if host.startswith("slow.") and path == "/":
            await asyncio.sleep(4)
        if host.startswith("overlap.") and path == "/":
            barrier_id = request.url.params.get("barrier")
            runtime_root = os.environ.get("LEADMAP_RUNTIME_ROOT")
            if barrier_id and re.fullmatch(r"[a-f0-9]{32}", barrier_id) and runtime_root:
                barrier = Path(runtime_root) / "phase4a-overlap-barriers" / barrier_id
                barrier.mkdir(parents=True, exist_ok=True)
                (barrier / "reached").write_text("ready\n", encoding="ascii")
                deadline = time.monotonic() + 15
                while not (barrier / "release").exists() and time.monotonic() < deadline:
                    await asyncio.sleep(0.025)
                if not (barrier / "release").exists():
                    raise httpx.ReadTimeout("bounded integration barrier expired", request=request)
        if host.startswith("review.") and path == "/":
            body = """<html><head><meta name="description" content="Fixture dental care"></head>
<body><h1>Fixture Dental Office</h1><p>Local practice in Austin, TX.</p><p>Serving families in Manchester.</p>
<a href="/contact">Contact the practice</a></body></html>"""
            return httpx.Response(200, text=body, headers={"content-type": "text/html"}, request=request)
        if host.startswith(("opportunity.", "slow.", "overlap.")) and path == "/":
            body = f"""<html><head><title>Fixture Neighborhood Dental</title>
<script type="application/ld+json">{{"@type":"Dentist","name":"Fixture Neighborhood Dental","address":{{"addressLocality":"Austin","addressRegion":"TX"}}}}</script>
</head><body><h1>Fixture Neighborhood Dental</h1><p>Serving Austin, TX and Manchester. Public inquiries: {HELLO_EMAIL}</p>
<a href="https://www.facebook.com/fixture-dental">Facebook</a></body></html>"""
            return httpx.Response(200, text=body, headers={"content-type": "text/html; charset=utf-8"}, request=request)
        if path == "/contact" and host.startswith("partial."):
            return httpx.Response(503, text="temporary", request=request)
        if path in {"/contact", "/appointments", "/about", "/services", "/menu", "/locations"}:
            if path == "/contact":
                body = f"""<html><head><title>Contact Fixture Neighborhood Dental</title><meta name="description" content="Contact the practice"></head><body><h1>Contact Fixture Neighborhood Dental</h1><form action="/contact" method="post"><input name="message"></form><a href="mailto:{INFO_EMAIL}">Email reception</a><a href="tel:+15125550100">Call us</a></body></html>"""
            elif path == "/appointments":
                body = "<html><head><title>Appointments</title></head><body><h1>Appointment information</h1></body></html>"
            else:
                body = f"<html><head><title>{path.strip('/').title()}</title></head><body><h1>{path.strip('/').title()}</h1></body></html>"
            return httpx.Response(200, text=body, headers={"content-type": "text/html; charset=utf-8"}, request=request)
        if host.startswith("unrelated."):
            body = """<html><head><title>Riverside Dental Studio</title><meta name="description" content="Family dentistry"></head><body><h1>Riverside Dental Studio</h1><p>Cedar Falls</p><a href="/contact">Contact us</a></body></html>"""
        else:
            body = f"""<html><head>
<title>Fixture Neighborhood Dental | Austin</title>
<meta name="description" content="Dental care in Austin">
<meta name="viewport" content="width=device-width, initial-scale=1">
<link rel="canonical" href="https://healthy.example.test/">
<link rel="stylesheet" href="/styles.css">
<script src="/wp-content/themes/practice/site.js"></script>
<script type="application/ld+json">{{"@context":"https://schema.org","@type":"Dentist","name":"Fixture Neighborhood Dental","telephone":"+15125550100","address":{{"@type":"PostalAddress","addressLocality":"Austin","addressRegion":"TX"}}}}</script>
</head><body><h1>Fixture Neighborhood Dental</h1>
<a href="/contact">Contact</a><a href="/appointments">Appointments</a><a href="/about">About</a>
<a href="https://booking.external.test/fixture">Book online</a>
<a href="mailto:{INFO_EMAIL}">Email us</a><a href="tel:+15125550100">Call us</a>
<a href="https://www.facebook.com/fixture-dental">Facebook</a>
<img src="/team.jpg" alt="Our dental team">
</body></html>"""
        return httpx.Response(200, text=body, headers={"content-type": "text/html; charset=utf-8"}, request=request)

    return httpx.MockTransport(handler)
