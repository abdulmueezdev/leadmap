"""Bounded orchestration for one evidence-preserving website audit."""

from __future__ import annotations

import asyncio
import time
from datetime import datetime
from typing import Any, Awaitable, Callable

from app.core.config import settings
from . import BROWSER_ANALYSIS_STATUS, REQUIRED_STATIC, static_complete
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
    stage_callback: Callable[[str], Awaitable[None]] | None = None,
) -> dict[str, Any]:
    started = time.monotonic()
    pages: list[PageObservations] = []
    page_rows: list[dict[str, Any]] = []
    page_metrics: dict[str, dict[str, Any]] = {}
    findings: list[dict[str, Any]] = []
    page_failures: list[dict[str, Any]] = []
    analyzer_failures: list[dict[str, str]] = []
    sitemap_refs: list[str] = []
    fetch_values: list[dict[str, Any]] = []
    planned: list[tuple[str, str]] = [(website_url, "homepage")]

    async def check_cancelled() -> None:
        if await cancelled():
            raise WebsiteAuditCancelled()

    def record_analyzer_failure(name: str, category: str, source_url: str, exc: Exception) -> None:
        analyzer_failures.append({"analyzer": name, "exception_type": type(exc).__name__})
        findings.append(make_finding(
            f"analyzer.{name}.failed",
            f"{name.replace('_', ' ').capitalize()} analysis could not be completed",
            "This analyzer failed before producing a result. Other completed observations were retained.",
            category=category,
            status="inspection_failed",
            severity="info",
            confidence="low",
            source_url=source_url,
            method="static_html",
            values={"analyzer": name, "exception_type": type(exc).__name__},
            limitations="No finding or absence claim was inferred from this analyzer failure.",
        ))

    def safe_analyze(name: str, category: str, source_url: str, call, fallback):
        try:
            return call()
        except Exception as exc:
            record_analyzer_failure(name, category, source_url, exc)
            return fallback

    async with SafeWebsiteClient(
        resolver=resolver,
        transport=transport,
        stage_callback=stage_callback,
    ) as client:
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
                    **dict.fromkeys(REQUIRED_STATIC, "not_run"),
                    "website_resolution": "candidate_inspection_failed",
                    "availability": "inspection_failed",
                    "browser": BROWSER_ANALYSIS_STATUS,
                    "pipeline_stage": "failed",
                    "supported_static_pipeline": "failed",
                },
                "metrics": {
                    "failure": metric,
                    "traffic": dict(client.traffic),
                    "application_response_bytes": client.traffic["response_body_bytes"],
                    "pages_inspected": 0,
                    "pages_attempted": 1,
                    "page_failures": page_failures,
                    "sitemap_references": [],
                    "html_response_bytes": 0,
                    "raw_network_bytes": None,
                    "raw_network_bytes_status": "not_measured_by_http_client",
                    "duration_ms": round((time.monotonic() - started) * 1000),
                    "temporary_storage_bytes": 0,
                    "request_history": [{
                        "requested_url": website_url,
                        "stage": metric.get("stage"),
                        "error_code": exc.code,
                        "http_status": metric.get("http_status"),
                        "robots_status": metric.get("robots_status"),
                        "robots_redirects": metric.get("robots_redirects", []),
                        "redirects": metric.get("redirects", []),
                        "dns_resolutions": metric.get("dns_resolutions", []),
                        "failure_details": {
                            key: value for key, value in metric.items()
                            if key not in {"failure_category", "error_code", "original_url", "inspection_timestamp", "elapsed_ms"}
                        },
                    }],
                },
            }

        try:
            homepage_page = parse_html(homepage.final_url, homepage.body)
            if "html_parse_error" in homepage_page.parse_errors:
                raise ValueError("incomplete_homepage_parse")
            pages.append(homepage_page)
        except Exception as exc:
            homepage_page = None
            page_failures.append({
                "url": homepage.final_url,
                "page_role": "homepage",
                "failure_category": "html_parse_failure",
                "exception_type": type(exc).__name__,
            })
            record_analyzer_failure("html_parsing", "availability", homepage.final_url, exc)
        homepage_fetch = {
            "requested_url": homepage.requested_url,
            "final_url": homepage.final_url,
            "status_code": homepage.status_code,
            "redirect_count": homepage.redirect_count,
            "redirects": list(homepage.redirects),
            "robots_status": homepage.robots_status,
            "robots_policy": homepage.robots_policy,
            "robots_redirects": list(homepage.robots_redirects),
            "robots_request_attempts": homepage.robots_request_attempts,
            "dns_resolutions": list(homepage.dns_resolutions),
            "request_attempts": homepage.request_attempts,
            "https_available": homepage.tls_verified,
            "content_type": homepage.content_type,
            "response_time_ms": homepage.elapsed_ms,
            "response_bytes": len(homepage.body),
            "robots_response_bytes": homepage.robots_response_bytes,
            "inspection_timestamp": datetime.utcnow().isoformat(),
        }
        fetch_values.append(homepage_fetch)
        sitemap_refs.extend(homepage.sitemap_refs)
        page_metrics[homepage.final_url] = {
            "response_time_ms": homepage.elapsed_ms,
            "response_bytes": len(homepage.body),
            "robots_response_bytes": homepage.robots_response_bytes,
            "redirect_count": homepage.redirect_count,
            "redirects": list(homepage.redirects),
            "tls_verified": homepage.tls_verified,
            "robots_status": homepage.robots_status,
            "robots_policy": homepage.robots_policy,
            "robots_redirects": list(homepage.robots_redirects),
            "robots_request_attempts": homepage.robots_request_attempts,
            "dns_resolutions": list(homepage.dns_resolutions),
            "request_attempts": homepage.request_attempts,
            "sitemap_refs": list(homepage.sitemap_refs),
        }
        page_rows.append({
            "ordinal": 0,
            "page_role": "homepage",
            "page_url": homepage.requested_url,
            "final_url": homepage.final_url,
            "outcome": "success" if homepage_page is not None else "html_parse_failure",
            "http_status": homepage.status_code,
            "redirect_count": homepage.redirect_count,
            "content_type": homepage.content_type,
            "response_time_ms": homepage.elapsed_ms,
            "response_bytes": len(homepage.body),
            "tls_verified": homepage.tls_verified,
            "robots_allowed": True,
        })
        _availability_metrics, availability_findings = safe_analyze(
            "availability", "availability", homepage.final_url,
            lambda: analyze_availability(homepage_fetch), ({}, []),
        )
        findings.extend(availability_findings)

        if homepage_page is not None:
            try:
                planned.extend((url, role) for url, role in choose_relevant_pages(
                    homepage.final_url, homepage_page.links, settings.WEBSITE_MAX_PAGES
                ) if url != homepage.requested_url)
            except Exception as exc:
                record_analyzer_failure("page_discovery", "availability", homepage.final_url, exc)
        if stage_callback:
            await stage_callback("discovering_pages")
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
                fetch_values.append({
                    "requested_url": page_url,
                    "final_url": None,
                    "status_code": failure_metric.get("http_status"),
                    "robots_status": failure_metric.get("robots_status"),
                    "robots_redirects": failure_metric.get("robots_redirects", []),
                    "redirects": failure_metric.get("redirects", []),
                    "stage": failure_metric.get("stage"),
                    "error_code": exc.code,
                    "failure_category": failure_metric.get("failure_category"),
                    "failure_details": {
                        key: value for key, value in failure_metric.items()
                        if key not in {"failure_category", "error_code", "original_url"}
                    },
                    "inspection_timestamp": datetime.utcnow().isoformat(),
                })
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
            fetch_values.append({
                "requested_url": fetched.requested_url,
                "final_url": fetched.final_url,
                "status_code": fetched.status_code,
                "redirect_count": fetched.redirect_count,
                "redirects": list(fetched.redirects),
                "robots_status": fetched.robots_status,
                "robots_policy": fetched.robots_policy,
                "robots_redirects": list(fetched.robots_redirects),
                "robots_request_attempts": fetched.robots_request_attempts,
                "dns_resolutions": list(fetched.dns_resolutions),
                "request_attempts": fetched.request_attempts,
                "https_available": fetched.tls_verified,
                "content_type": fetched.content_type,
                "response_time_ms": fetched.elapsed_ms,
                "response_bytes": len(fetched.body),
                "robots_response_bytes": fetched.robots_response_bytes,
                "inspection_timestamp": datetime.utcnow().isoformat(),
            })
            page_metrics[fetched.final_url] = {
                "response_time_ms": fetched.elapsed_ms,
                "response_bytes": len(fetched.body),
                "robots_response_bytes": fetched.robots_response_bytes,
                "redirect_count": fetched.redirect_count,
                "redirects": list(fetched.redirects),
                "tls_verified": fetched.tls_verified,
                "robots_status": fetched.robots_status,
                "robots_policy": fetched.robots_policy,
                "robots_redirects": list(fetched.robots_redirects),
                "robots_request_attempts": fetched.robots_request_attempts,
                "dns_resolutions": list(fetched.dns_resolutions),
                "request_attempts": fetched.request_attempts,
                "sitemap_refs": list(fetched.sitemap_refs),
            }
            sitemap_refs.extend(fetched.sitemap_refs)
            try:
                observations = parse_html(fetched.final_url, fetched.body)
                if "html_parse_error" in observations.parse_errors:
                    raise ValueError("incomplete_page_parse")
            except Exception as exc:
                page_failures.append({
                    "url": fetched.final_url,
                    "page_role": page_role,
                    "failure_category": "html_parse_failure",
                    "exception_type": type(exc).__name__,
                })
                record_analyzer_failure("html_parsing", "availability", fetched.final_url, exc)
                page_rows.append({
                    "ordinal": ordinal,
                    "page_role": page_role,
                    "page_url": page_url,
                    "final_url": fetched.final_url,
                    "outcome": "html_parse_failure",
                    "http_status": fetched.status_code,
                    "redirect_count": fetched.redirect_count,
                    "content_type": fetched.content_type,
                    "response_time_ms": fetched.elapsed_ms,
                    "response_bytes": len(fetched.body),
                    "tls_verified": fetched.tls_verified,
                    "robots_allowed": True,
                })
                continue
            pages.append(observations)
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

    await check_cancelled()
    if stage_callback:
        await stage_callback("analyzing_static_html")
    business_category = str(business.get("primary_category") or "")
    if not business_category and isinstance(business.get("place_types"), list):
        business_category = ", ".join(str(value) for value in business["place_types"][:10])
    identity = safe_analyze(
        "website_identity", "website_identity", homepage.final_url,
        lambda: analyze_identity(business, pages),
        {"status": "candidate_uncertain", "confidence": "low", "evidence": [], "limitation": "Identity analysis failed; the association remains unverified."},
    )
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

    findings.extend(safe_analyze(
        "mobile_static", "mobile", homepage.final_url,
        lambda: analyze_mobile(pages), [],
    ))
    findings.extend(safe_analyze(
        "performance_static", "performance", homepage.final_url,
        lambda: analyze_performance(pages, page_metrics), [],
    ))
    findings.extend(safe_analyze(
        "technical_seo", "technical_seo", homepage.final_url,
        lambda: analyze_technical_seo(pages), [],
    ))
    capability_findings, contacts = safe_analyze(
        "conversion_capabilities", "conversion_capabilities", homepage.final_url,
        lambda: analyze_capabilities(pages, homepage.final_url, business_category), ([], []),
    )
    findings.extend(capability_findings)
    findings.extend(safe_analyze(
        "technology_detection", "technology", homepage.final_url,
        lambda: analyze_technologies(pages), [],
    ))
    static_markup_incomplete = bool(pages) and any(
        safe_analyze(
            "static_scope", "availability", page.page_url,
            lambda page=page: likely_client_rendered(page), True,
        )
        for page in pages
    )

    recommendations = []
    if identity_status == "verified_official":
        from .recommendations import build_recommendations

        recommendations = safe_analyze(
            "recommendations", "conversion_capabilities", homepage.final_url,
            lambda: build_recommendations(
                findings, identity_verified=True, category=business_category,
                complete=not (page_failures or static_markup_incomplete or analyzer_failures),
                provider_phone=bool(business.get("phone")), homepage=homepage.final_url,
            ), [],
        )

    await progress(len(planned), len(planned))
    has_page_failure = bool(page_failures)
    failed_analyzers = {item["analyzer"] for item in analyzer_failures}
    analyzer_status = {
        "website_resolution": "verified_official" if identity_status == "verified_official" else "candidate_uncertain",
        "html_parsing": "failed" if "html_parsing" in failed_analyzers else "completed",
        "identity_analysis": "failed" if "website_identity" in failed_analyzers else "completed",
        "availability": "failed" if "availability" in failed_analyzers else "completed",
        "page_discovery": (
            "failed" if "page_discovery" in failed_analyzers
            else "partial_static_markup" if static_markup_incomplete else "completed"
        ),
        "mobile_static": (
            "failed" if "mobile_static" in failed_analyzers
            else "partial_static_markup" if static_markup_incomplete else "completed_static_only"
        ),
        "browser": BROWSER_ANALYSIS_STATUS,
        "performance_static": "failed" if "performance_static" in failed_analyzers else "completed_static_only",
        "technical_seo": (
            "failed" if "technical_seo" in failed_analyzers
            else "partial_static_markup" if static_markup_incomplete else "completed"
        ),
        "conversion_capabilities": (
            "failed" if "conversion_capabilities" in failed_analyzers
            else "partial_static_markup" if static_markup_incomplete else "completed"
        ),
        "technology_detection": "failed" if "technology_detection" in failed_analyzers else "completed",
        "public_contacts": (
            "failed" if "conversion_capabilities" in failed_analyzers
            else "partial_static_markup" if static_markup_incomplete else "completed"
        ),
        "recommendations": (
            "failed" if "recommendations" in failed_analyzers
            else "completed" if identity_status == "verified_official" else "withheld_identity_unverified"
        ),
        "pipeline_stage": "completed",
        "analyzer_failures": analyzer_failures,
        "static_scope_assessment": "failed" if "static_scope" in failed_analyzers else "completed",
    }
    if has_page_failure and analyzer_status["page_discovery"] == "completed":
        analyzer_status["page_discovery"] = "partial_page_inspection"
    complete = not (analyzer_failures or page_failures or static_markup_incomplete) and static_complete(
        analyzer_status, identity_verified=identity_status == "verified_official",
    )
    status = "completed" if complete else "partial"
    analyzer_status["supported_static_pipeline"] = status
    duration_ms = round((time.monotonic() - started) * 1000)
    return {
        "status": status,
        "error_code": (
            "page_inspection_incomplete" if has_page_failure
            else "analyzer_failure" if analyzer_failures
            else "static_markup_incomplete" if static_markup_incomplete
            else "required_stage_incomplete" if not complete else None
        ),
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
            "request_history": fetch_values,
            "analyzer_failures": analyzer_failures,
            "sitemap_references": sorted(set(sitemap_refs))[:10],
            "html_response_bytes": sum(item.get("response_bytes") or 0 for item in fetch_values),
            "traffic": dict(client.traffic),
            "application_response_bytes": client.traffic["response_body_bytes"],
            "raw_network_bytes": None,
            "raw_network_bytes_status": "dns_tls_and_transport_overhead_not_measured",
            "duration_ms": duration_ms,
            "temporary_storage_bytes": 0,
            "browser_analysis": "disabled_unisolated",
            "static_markup_incomplete": static_markup_incomplete,
        },
    }
