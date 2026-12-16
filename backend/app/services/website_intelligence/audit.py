"""Bounded orchestration for one evidence-preserving website audit."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime
from typing import Any, Awaitable, Callable

from app.core.config import settings
from . import ANALYZER_VERSION, BROWSER_ANALYSIS_STATUS
from .analyzers import (
    UNKNOWN,
    analyze_availability,
    analyze_capabilities,
    analyze_identity,
    analyze_inspection_failure,
    analyze_mobile,
    analyze_performance,
    analyze_technical_seo,
    analyze_technologies,
    likely_client_rendered,
    make_finding,
)
from .parsing import PageObservations, choose_relevant_pages, parse_html
from .safety import SafeWebsiteClient, WebsiteInspectionError


class WebsiteAuditCancelled(Exception):
    pass


async def inspect_website(
    business: dict[str, Any],
    website_url: str,
    *,
    cancelled: Callable[[], Awaitable[bool]],
    progress: Callable[[int, int], Awaitable[None]],
    resolver=None,
    transport=None,
) -> dict[str, Any]:
    started = time.monotonic()
    pages: list[PageObservations] = []
    page_rows: list[dict[str, Any]] = []
    page_metrics: dict[str, dict[str, Any]] = {}
    findings: list[dict[str, Any]] = []
    page_failures: list[dict[str, Any]] = []
    sitemap_refs: list[str] = []
    fetch_values: list[dict[str, Any]] = []
    planned: list[tuple[str, str]] = [(website_url, "homepage")]

    async def check_cancelled() -> None:
        if await cancelled():
            raise WebsiteAuditCancelled()

    async with SafeWebsiteClient(resolver=resolver, transport=transport) as client:
        await check_cancelled()
        try:
            homepage = await client.fetch(website_url)
        except WebsiteInspectionError as exc:
            metric, finding = analyze_inspection_failure(website_url, exc.code, exc.details)
            findings.append(finding)
            metric["inspection_timestamp"] = datetime.utcnow().isoformat()
            metric["elapsed_ms"] = round((time.monotonic() - started) * 1000)
            page_rows.append({
                "ordinal": 0,
                "page_role": "homepage",
                "page_url": website_url,
                "final_url": None,
                "outcome": metric["failure_category"],
                "http_status": metric.get("http_status") or metric.get("robots_status"),
                "redirect_count": metric.get("redirect_count", 0),
                "content_type": metric.get("content_type"),
                "response_time_ms": None,
                "response_bytes": None,
                "tls_verified": None,
                "robots_allowed": False if exc.code == "robots_disallowed" else None,
            })
            return {
                "status": "failed",
                "error_code": exc.code,
                "identity_status": "candidate_uncertain",
                "identity_confidence": "low",
                "identity_evidence": [],
                "pages": page_rows,
                "findings": findings,
                "contacts": [],
                "recommendations": [],
                "analyzer_status": {
                    "website_resolution": "candidate_inspection_failed",
                    "availability": "inspection_failed",
                    "page_discovery": "not_run",
                    "mobile_static": "not_run",
                    "browser": BROWSER_ANALYSIS_STATUS,
                    "performance_static": "not_run",
                    "technical_seo": "not_run",
                    "conversion_capabilities": "not_run",
                    "technology_detection": "not_run",
                    "public_contacts": "not_run",
                    "recommendations": "not_run",
                },
                "metrics": {
                    "failure": metric,
                    "pages_inspected": 0,
                    "pages_attempted": 1,
                    "page_failures": page_failures,
                    "sitemap_references": [],
                    "html_response_bytes": 0,
                    "raw_network_bytes": None,
                    "raw_network_bytes_status": "not_measured_by_http_client",
                    "duration_ms": round((time.monotonic() - started) * 1000),
                    "temporary_storage_bytes": 0,
                },
            }

        homepage_page = parse_html(homepage.final_url, homepage.body)
        pages.append(homepage_page)
        homepage_fetch = {
            "requested_url": homepage.requested_url,
            "final_url": homepage.final_url,
            "status_code": homepage.status_code,
            "redirect_count": homepage.redirect_count,
            "redirects": list(homepage.redirects),
            "https_available": homepage.tls_verified,
            "content_type": homepage.content_type,
            "response_time_ms": homepage.elapsed_ms,
            "response_bytes": len(homepage.body),
            "robots_response_bytes": homepage.robots_response_bytes,
            "inspection_timestamp": datetime.utcnow().isoformat(),
        }
        fetch_values.append(homepage_fetch)
        sitemap_refs.extend(homepage.sitemap_refs)
        page_metrics[homepage_page.page_url] = {
            "response_time_ms": homepage.elapsed_ms,
            "response_bytes": len(homepage.body),
            "robots_response_bytes": homepage.robots_response_bytes,
            "redirect_count": homepage.redirect_count,
            "tls_verified": homepage.tls_verified,
            "sitemap_refs": list(homepage.sitemap_refs),
        }
        page_rows.append({
            "ordinal": 0,
            "page_role": "homepage",
            "page_url": homepage.requested_url,
            "final_url": homepage.final_url,
            "outcome": "success",
            "http_status": homepage.status_code,
            "redirect_count": homepage.redirect_count,
            "content_type": homepage.content_type,
            "response_time_ms": homepage.elapsed_ms,
            "response_bytes": len(homepage.body),
            "tls_verified": homepage.tls_verified,
            "robots_allowed": True,
        })
        _availability_metrics, availability_findings = analyze_availability(homepage_fetch)
        findings.extend(availability_findings)

        planned.extend(choose_relevant_pages(website_url, homepage_page.links, settings.WEBSITE_MAX_PAGES))
        await progress(0, len(planned))
        for ordinal, (page_url, page_role) in enumerate(planned[1:], start=1):
            await check_cancelled()
            await progress(ordinal, len(planned))
            try:
                fetched = await client.fetch(page_url)
            except WebsiteInspectionError as exc:
                failure_metric, failure_finding = analyze_inspection_failure(page_url, exc.code, exc.details)
                page_failures.append({"url": page_url, "page_role": page_role, **failure_metric})
                findings.append(failure_finding)
                page_rows.append({
                    "ordinal": ordinal,
                    "page_role": page_role,
                    "page_url": page_url,
                    "final_url": None,
                    "outcome": failure_metric["failure_category"],
                    "http_status": failure_metric.get("http_status") or failure_metric.get("robots_status"),
                    "redirect_count": failure_metric.get("redirect_count", 0),
                    "content_type": failure_metric.get("content_type"),
                    "response_time_ms": None,
                    "response_bytes": None,
                    "tls_verified": None,
                    "robots_allowed": False if exc.code == "robots_disallowed" else None,
                })
                continue
            await check_cancelled()
            observations = parse_html(fetched.final_url, fetched.body)
            pages.append(observations)
            page_metrics[observations.page_url] = {
                "response_time_ms": fetched.elapsed_ms,
                "response_bytes": len(fetched.body),
                "robots_response_bytes": fetched.robots_response_bytes,
                "redirect_count": fetched.redirect_count,
                "tls_verified": fetched.tls_verified,
                "sitemap_refs": list(fetched.sitemap_refs),
            }
            sitemap_refs.extend(fetched.sitemap_refs)
            page_rows.append({
                "ordinal": ordinal,
                "page_role": page_role,
                "page_url": page_url,
                "final_url": fetched.final_url,
                "outcome": "success",
                "http_status": fetched.status_code,
                "redirect_count": fetched.redirect_count,
                "content_type": fetched.content_type,
                "response_time_ms": fetched.elapsed_ms,
                "response_bytes": len(fetched.body),
                "tls_verified": fetched.tls_verified,
                "robots_allowed": True,
            })
            fetch_values.append({
                "requested_url": fetched.requested_url,
                "final_url": fetched.final_url,
                "status_code": fetched.status_code,
                "redirect_count": fetched.redirect_count,
                "redirects": list(fetched.redirects),
                "https_available": fetched.tls_verified,
                "content_type": fetched.content_type,
                "response_time_ms": fetched.elapsed_ms,
                "response_bytes": len(fetched.body),
                "robots_response_bytes": fetched.robots_response_bytes,
                "inspection_timestamp": datetime.utcnow().isoformat(),
            })

    await check_cancelled()
    business_category = str(business.get("primary_category") or "")
    if not business_category and isinstance(business.get("place_types"), list):
        business_category = ", ".join(str(value) for value in business["place_types"][:10])
    identity = analyze_identity(business, pages)
    identity_status = identity["status"]
    identity_observation = (
        "The inspected pages contained business-name and location or published-phone evidence consistent with this record."
        if identity_status == "verified_official"
        else "The inspected pages did not provide enough business-specific evidence to verify this site as official."
    )
    findings.append(make_finding(
        f"identity.{identity_status}",
        "Website identity independently corroborated" if identity_status == "verified_official" else "Website association remains uncertain",
        identity_observation,
        category="website_identity",
        status="observed_present" if identity_status == "verified_official" else UNKNOWN,
        severity="info",
        confidence=identity["confidence"],
        source_url=identity["evidence"][0]["source_url"] if identity["evidence"] else homepage.final_url,
        method="business_name_location_phone_and_jsonld",
        values={"identity_evidence": identity["evidence"]},
        limitations=identity["limitation"],
    ))

    findings.extend(analyze_mobile(pages))
    findings.extend(analyze_performance(pages, page_metrics))
    findings.extend(analyze_technical_seo(pages))
    capability_findings, contacts = analyze_capabilities(pages, website_url, business_category)
    findings.extend(capability_findings)
    findings.extend(analyze_technologies(pages))
    static_markup_incomplete = bool(pages) and all(likely_client_rendered(page) for page in pages)

    recommendations = []
    if identity_status == "verified_official":
        from .recommendations import build_recommendations

        recommendations = build_recommendations(findings, identity_verified=True, category=business_category)

    await progress(len(planned), len(planned))
    has_page_failure = bool(page_failures)
    status = "partial" if has_page_failure or BROWSER_ANALYSIS_STATUS != "completed" else "completed"
    analyzer_status = {
        "website_resolution": "verified_official" if identity_status == "verified_official" else "candidate_uncertain",
        "availability": "completed",
        "page_discovery": "partial_static_markup" if static_markup_incomplete else "completed",
        "mobile_static": "partial_static_markup" if static_markup_incomplete else "completed_static_only",
        "browser": BROWSER_ANALYSIS_STATUS,
        "performance_static": "completed_static_only",
        "technical_seo": "partial_static_markup" if static_markup_incomplete else "completed",
        "conversion_capabilities": "partial_static_markup" if static_markup_incomplete else "completed",
        "technology_detection": "completed",
        "public_contacts": "partial_static_markup" if static_markup_incomplete else "completed",
        "recommendations": "completed" if identity_status == "verified_official" else "withheld_identity_unverified",
    }
    duration_ms = round((time.monotonic() - started) * 1000)
    return {
        "status": status,
        "error_code": "page_inspection_incomplete" if has_page_failure else None,
        "identity_status": identity_status,
        "identity_confidence": identity["confidence"],
        "identity_evidence": identity["evidence"],
        "pages": page_rows,
        "findings": findings,
        "contacts": contacts,
        "recommendations": recommendations,
        "analyzer_status": analyzer_status,
        "metrics": {
            "homepage": _availability_metrics,
            "page_count": len(pages),
            "pages_inspected": [page.page_url for page in pages],
            "pages_attempted": len(planned),
            "failed_pages": page_failures,
            "sitemap_references": sorted(set(sitemap_refs))[:10],
            "html_response_bytes": sum(item["response_bytes"] for item in fetch_values),
            "application_response_bytes": sum(item["response_bytes"] + item.get("robots_response_bytes", 0) for item in fetch_values),
            "raw_network_bytes": None,
            "raw_network_bytes_status": "dns_tls_and_transport_overhead_not_measured",
            "duration_ms": duration_ms,
            "temporary_storage_bytes": 0,
            "browser_analysis": "disabled_unisolated",
            "static_markup_incomplete": static_markup_incomplete,
        },
    }
