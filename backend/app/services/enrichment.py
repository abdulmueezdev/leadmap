"""Bounded website inspection with public-address and redirect validation."""

from __future__ import annotations

import asyncio
import ipaddress
import re
import socket
import threading
import time
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit
from urllib.robotparser import RobotFileParser

import httpx

from app.core.config import settings

_REDIRECT_CODES = {301, 302, 303, 307, 308}
_HOST_RATE_LOCK = threading.Lock()
_HOST_NEXT_REQUEST: dict[str, float] = {}


class EnrichmentService:
    def __init__(self) -> None:
        self.timeout = httpx.Timeout(settings.ENRICHMENT_TIMEOUT_SECONDS)
        self.user_agent = "LeadMapBot/1.0"

    @staticmethod
    async def _wait_host_rate_limit(url: str) -> None:
        host = (urlsplit(url).hostname or "").casefold()
        now = time.monotonic()
        with _HOST_RATE_LOCK:
            if len(_HOST_NEXT_REQUEST) > 1024:
                active_requests = {
                    name: deadline
                    for name, deadline in _HOST_NEXT_REQUEST.items()
                    if deadline > now
                }
                _HOST_NEXT_REQUEST.clear()
                _HOST_NEXT_REQUEST.update(active_requests)
            next_request = _HOST_NEXT_REQUEST.get(host, 0.0)
            _HOST_NEXT_REQUEST[host] = max(now, next_request) + 1.0
        if next_request > now:
            await asyncio.sleep(next_request - now)

    @staticmethod
    def _normalize_url(url: str) -> str:
        parsed = urlsplit(url.strip())
        if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
            raise ValueError("invalid_url")
        if parsed.username or parsed.password or parsed.port not in {None, 80, 443}:
            raise ValueError("invalid_url")
        hostname = parsed.hostname.rstrip(".").lower()
        if hostname in {"localhost", "metadata.google.internal"} or hostname.endswith(".local"):
            raise ValueError("restricted_host")
        normalized = urlunsplit((parsed.scheme.lower(), parsed.netloc, parsed.path or "/", parsed.query, ""))
        return normalized

    async def _validate_public_host(self, url: str) -> None:
        parsed = urlsplit(url)
        host = parsed.hostname
        if not host:
            raise ValueError("invalid_url")
        try:
            ip = ipaddress.ip_address(host)
            addresses = [ip]
        except ValueError:
            try:
                records = await asyncio.wait_for(
                    asyncio.to_thread(socket.getaddrinfo, host, parsed.port or (443 if parsed.scheme == "https" else 80), 0, socket.SOCK_STREAM),
                    timeout=3.0,
                )
            except Exception as exc:
                raise ValueError("dns_unavailable") from exc
            addresses = [ipaddress.ip_address(record[4][0]) for record in records]
        if not addresses or any(not address.is_global for address in addresses):
            raise ValueError("restricted_host")

    async def _robots_allowed(self, client: httpx.AsyncClient, url: str) -> bool:
        parsed = urlsplit(url)
        robots_url = urlunsplit((parsed.scheme, parsed.netloc, "/robots.txt", "", ""))
        await self._validate_public_host(robots_url)
        try:
            await self._wait_host_rate_limit(robots_url)
            async with client.stream("GET", robots_url, follow_redirects=False) as response:
                if response.status_code == 404:
                    return True
                if response.status_code in {401, 403}:
                    return False
                if response.status_code != 200:
                    return False
                body = await self._read_limited(response, limit=64_000)
        except Exception:
            return False
        parser = RobotFileParser()
        parser.parse(body.decode("utf-8", errors="replace").splitlines())
        return parser.can_fetch(self.user_agent, url)

    @staticmethod
    async def _read_limited(response: httpx.Response, limit: int) -> bytes:
        declared = response.headers.get("content-length")
        if declared and declared.isdigit() and int(declared) > limit:
            raise ValueError("response_too_large")
        chunks = bytearray()
        async for chunk in response.aiter_bytes():
            chunks.extend(chunk)
            if len(chunks) > limit:
                raise ValueError("response_too_large")
        return bytes(chunks)

    async def _download(self, initial_url: str) -> tuple[bytes, int, str]:
        url = self._normalize_url(initial_url)
        headers = {"User-Agent": self.user_agent, "Accept": "text/html"}
        async with httpx.AsyncClient(timeout=self.timeout, headers=headers, trust_env=False, follow_redirects=False) as client:
            for redirects in range(4):
                url = self._normalize_url(url)
                await self._validate_public_host(url)
                if not await self._robots_allowed(client, url):
                    raise ValueError("robots_disallowed_or_unavailable")
                await self._validate_public_host(url)
                await self._wait_host_rate_limit(url)
                async with client.stream("GET", url, follow_redirects=False) as response:
                    if response.status_code in _REDIRECT_CODES:
                        location = response.headers.get("location")
                        if not location or redirects == 3:
                            raise ValueError("redirect_limit")
                        url = urljoin(url, location)
                        continue
                    if response.status_code < 200 or response.status_code >= 300:
                        raise ValueError("website_unavailable")
                    content_type = response.headers.get("content-type", "").lower()
                    if "text/html" not in content_type:
                        raise ValueError("unsupported_content_type")
                    body = await self._read_limited(response, settings.MAX_ENRICHMENT_BYTES)
                    return body, response.status_code, url
        raise ValueError("redirect_limit")

    @staticmethod
    def _extract_signals(html: str) -> dict[str, Any]:
        lower = html.lower()
        # Capture only addresses a business explicitly exposed as a mailto
        # contact link. Do not infer or scrape arbitrary page text addresses.
        emails = sorted(set(re.findall(
            r"href=[\"']mailto:([a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+)",
            html,
            flags=re.IGNORECASE,
        )))
        socials = sorted(set(re.findall(
            r"href=[\"'](https?://(?:www\.)?(?:facebook|instagram|twitter|x|linkedin)\.com[^\"']*)[\"']",
            html,
            flags=re.IGNORECASE,
        )))
        booking_link = bool(re.search(r"<a\b[^>]*href=[\"'][^\"']*(?:book|booking|appointment|reservation)[^\"']*[\"']", lower))
        return {
            "is_live": True,
            "has_contact_form": bool(re.search(r"<form\b", lower) and re.search(r"contact|message|inquir", lower)),
            "has_booking_link": booking_link,
            "has_viewport_meta": bool(re.search(r"<meta\b[^>]*name=[\"']viewport[\"']", lower)),
            "emails_found": emails,
            "social_links": socials,
            "tech_stack": {
                "wordpress": "wp-content" in lower or "wp-includes" in lower,
                "shopify": "cdn.shopify.com" in lower,
                "wix": "wix.com" in lower,
                "squarespace": "squarespace.com" in lower,
            },
        }

    async def enrich_url(self, url: str | None) -> dict[str, Any]:
        if not url:
            return {"success": False, "error_code": "missing_website"}
        try:
            body, status, _ = await self._download(url)
        except ValueError as exc:
            return {"success": False, "error_code": str(exc)}
        except (httpx.TimeoutException, httpx.RequestError):
            return {"success": False, "error_code": "website_unavailable"}
        except Exception:
            return {"success": False, "error_code": "enrichment_failed"}
        return {"success": True, "http_status": status, "signals": self._extract_signals(body.decode("utf-8", errors="replace"))}


class FixtureEnrichmentService:
    """Deterministic website outcomes for fixture scans; performs no HTTP."""

    async def enrich_url(self, url: str | None) -> dict[str, Any]:
        if not url:
            return {"success": False, "error_code": "missing_website"}
        if "fixture-enrichment-failure" in url:
            return {"success": False, "error_code": "website_unavailable"}
        return {
            "success": True,
            "http_status": 200,
            "signals": {
                "is_live": True,
                "has_contact_form": True,
                "has_booking_link": False,
                "has_viewport_meta": True,
                "emails_found": [],
                "social_links": [],
                "tech_stack": {"wordpress": False, "shopify": False, "wix": False, "squarespace": False},
            },
        }
