"""Compatibility enrichment for discovery scans using the safe HTTP client."""

from __future__ import annotations

import re
from typing import Any

import httpx

from app.core.config import settings
from app.services.website_intelligence.safety import SafeWebsiteClient, WebsiteInspectionError


class EnrichmentService:
    @staticmethod
    def _extract_signals(html: str) -> dict[str, Any]:
        lower = html.lower()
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
                "wix": "wixstatic.com" in lower or "wix.com/site" in lower,
                "squarespace": "squarespace.com" in lower,
            },
        }

    async def enrich_url(self, url: str | None) -> dict[str, Any]:
        if not url:
            return {"success": False, "error_code": "missing_website"}
        try:
            async with SafeWebsiteClient() as client:
                fetched = await client.fetch(url, max_bytes=settings.MAX_ENRICHMENT_BYTES)
        except WebsiteInspectionError as exc:
            return {"success": False, "error_code": exc.code}
        except (httpx.TimeoutException, httpx.RequestError):
            return {"success": False, "error_code": "website_unavailable"}
        except Exception:
            return {"success": False, "error_code": "enrichment_failed"}
        return {
            "success": True,
            "http_status": fetched.status_code,
            "signals": self._extract_signals(fetched.body.decode("utf-8", errors="replace")),
        }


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
