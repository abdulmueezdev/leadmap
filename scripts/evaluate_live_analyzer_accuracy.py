#!/usr/bin/env python3
"""Recheck allowlisted Phase 2B pages and emit a value-redacted decision sample.

The fetch path uses SafeWebsiteClient, including pinned public DNS, strict TLS,
robots checks, redirect validation, response caps, and the LeadMap user agent.
Only categorical observations and public source URLs are written; page bodies,
contact values, business names, provider IDs, and audit IDs are never emitted.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import re
from collections import Counter
from datetime import datetime, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from app.services.website_intelligence.analyzers import (
    analyze_availability,
    analyze_capabilities,
    analyze_mobile,
    analyze_performance,
    analyze_technical_seo,
    analyze_technologies,
)
from app.services.website_intelligence.parsing import parse_html
from app.services.website_intelligence.safety import SafeWebsiteClient, WebsiteInspectionError


ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "docs/engineering/evidence/phase2b/website-audit-pilot.json"
OUTPUT = ROOT / "docs/engineering/evidence/phase2b/analyzer-accuracy-sample.json"
BOOKING = re.compile(r"\b(?:book(?:\s+now)?|booking|appointments?|reservations?|reserve|order\s+online|online\s+ordering)\b", re.I)
CONTACT = re.compile(r"\b(?:contact|inquir(?:y|ies)|enquir(?:y|ies)|get in touch)\b", re.I)


def public_source(url: str) -> str:
    """Keep a public page path while dropping query strings and fragments."""
    p = urlsplit(url)
    return urlunsplit((p.scheme, p.netloc, p.path or "/", "", ""))


def page_key(url: str) -> tuple[str, str]:
    p = urlsplit(url)
    host = (p.hostname or "").casefold().removeprefix("www.")
    return host, (p.path or "/").rstrip("/") or "/"


def tri(value: bool | None) -> str:
    return "positive" if value is True else "negative" if value is False else "unknown"


class ObservationParser(HTMLParser):
    """Independent, value-redacting second-pass HTML observations."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.title = False
        self.description = False
        self.viewport = False
        self.canonical = False
        self.robots = False
        self.h1_count = 0
        self.visible_chars = 0
        self.in_body = False
        self.form_count = 0
        self.image_count = 0
        self.missing_alt_count = 0
        self.schema_business = False
        self.wordpress_marker = False
        self.contact_link = False
        self.booking_link = False
        self.mailto = False
        self.tel = False
        self.public_email = False
        self.public_phone = False
        self.social_profile = False
        self.business_messaging = False
        self.fixed_width_css = False
        self._in_title = False
        self._in_h1 = False
        self._in_anchor = False
        self._anchor_target = ""
        self._anchor_text: list[str] = []
        self._in_script = False
        self._script_type = ""
        self._script_text: list[str] = []
        self._in_style = False
        self._style_text: list[str] = []

    @staticmethod
    def _business_schema(raw: str) -> bool:
        try:
            obj = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            return False
        stack = [obj]
        while stack:
            current = stack.pop()
            if isinstance(current, dict):
                value = current.get("@type")
                types = value if isinstance(value, list) else [value]
                if any(isinstance(item, str) and item.casefold() in {"localbusiness", "organization"} for item in types):
                    return True
                for key in ("@graph", "itemListElement", "mainEntity"):
                    nested = current.get(key)
                    if isinstance(nested, (dict, list)):
                        stack.extend(nested if isinstance(nested, list) else [nested])
            elif isinstance(current, list):
                stack.extend(current)
        return False

    @staticmethod
    def _business_email(value: str) -> bool:
        # Independently apply the public role-mailbox policy without retaining
        # or printing the address itself.
        clean = value.strip(".,;:<>\"'()[]{}")
        if not re.fullmatch(r"(?i)[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,63}", clean):
            return False
        local = clean.casefold().split("@", 1)[0].split("+", 1)[0]
        return local in {"admin", "appointments", "booking", "bookings", "contact", "enquiries", "inquiries", "hello", "info", "mail", "office", "reception", "reservations", "sales", "service", "support"}

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "body":
            self.in_body = True
        tag = tag.casefold()
        a = {k.casefold(): v or "" for k, v in attrs}
        if tag == "title":
            self._in_title = True
        elif tag == "h1":
            self.h1_count += 1
            self._in_h1 = True
        elif tag == "meta":
            name = a.get("name", "").casefold()
            if name == "description" and a.get("content", "").strip():
                self.description = True
            if name == "viewport" and a.get("content", "").strip():
                self.viewport = True
            if name in {"robots", "googlebot"} and a.get("content", "").strip():
                self.robots = True
            if name == "generator" and "wordpress" in a.get("content", "").casefold():
                self.wordpress_marker = True
        elif tag == "link":
            rel = {part.casefold() for part in a.get("rel", "").split()}
            self.canonical |= "canonical" in rel and bool(a.get("href", "").strip())
        elif tag == "form":
            self.form_count += 1
        elif tag == "img":
            self.image_count += 1
            self.missing_alt_count += int(not a.get("alt", "").strip())
        elif tag == "a":
            self._in_anchor = True
            self._anchor_target = a.get("href", "")
            self._anchor_text = []
        elif tag == "script":
            self._in_script = True
            self._script_type = a.get("type", "").casefold()
            self._script_text = []
            src = a.get("src", "").casefold()
            self.wordpress_marker |= "/wp-content/" in src or "/wp-includes/" in src
        elif tag == "style":
            self._in_style = True
            self._style_text = []
        style = a.get("style", "")
        self.fixed_width_css |= any(int(value) >= 1000 for value in re.findall(r"(?:^|[;{]\s*)(?:width|min-width)\s*:\s*(\d{4,})px\b", style, re.I))

    def handle_endtag(self, tag: str) -> None:
        if tag == "body":
            self.in_body = False
        tag = tag.casefold()
        if tag == "title":
            self._in_title = False
        elif tag == "h1":
            self._in_h1 = False
        elif tag == "a" and self._in_anchor:
            target = self._anchor_target.casefold()
            text = " ".join(self._anchor_text)
            self.contact_link |= bool(CONTACT.search(target + " " + text))
            self.booking_link |= bool(BOOKING.search(target + " " + text))
            if target.startswith("mailto:"):
                self.mailto = True
                self.public_email |= self._business_email(target[7:].split("?", 1)[0])
            if target.startswith("tel:"):
                self.tel = True
                self.public_phone = True
            host = (urlsplit(target).hostname or "").removeprefix("www.")
            social_domains = {"facebook.com", "instagram.com", "linkedin.com", "tiktok.com", "x.com", "twitter.com", "youtube.com"}
            self.social_profile |= host in social_domains or any(host.endswith("." + domain) for domain in social_domains)
            self.business_messaging |= bool(re.search(r"(?:wa\.me/|api\.whatsapp\.com/send|whatsapp\.com/)", target, re.I))
            self._in_anchor = False
            self._anchor_target = ""
            self._anchor_text = []
        elif tag == "script" and self._in_script:
            if self._script_type == "application/ld+json":
                raw = "".join(self._script_text)
                self.schema_business |= self._business_schema(raw)
                self.public_phone |= bool(re.search(r"(?i)[\"']telephone[\"']\s*:\s*[\"'][^\"']+", raw))
            self._in_script = False
            self._script_text = []
        elif tag == "style" and self._in_style:
            self.fixed_width_css |= any(int(value) >= 1000 for value in re.findall(r"(?:^|[;{]\s*)(?:width|min-width)\s*:\s*(\d{4,})px\b", "".join(self._style_text), re.I))
            self._in_style = False
            self._style_text = []

    def handle_data(self, data: str) -> None:
        if self.in_body and not (self._in_style or self._in_script):
            self.visible_chars += len(data.strip())
        if self._in_title and data.strip():
            self.title = True
        if self._in_anchor:
            self._anchor_text.append(data[:300])
        if self._in_script and self._script_type == "application/ld+json":
            self._script_text.append(data)
        if self._in_style:
            self._style_text.append(data)
        elif re.search(r"(?i)[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,63}", data):
            for value in re.findall(r"(?i)[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,63}", data):
                self.public_email |= self._business_email(value)

    def safe_result(self) -> dict[str, object]:
        return {
            "title": self.title,
            "meta_description": self.description,
            "viewport": self.viewport,
            "canonical": self.canonical,
            "robots_directive": self.robots,
            "h1_count": self.h1_count,
            "form_count": self.form_count,
            "image_count": self.image_count,
            "missing_alt_count": self.missing_alt_count,
            "business_schema": self.schema_business,
            "wordpress_marker": self.wordpress_marker,
            "contact_link": self.contact_link,
            "booking_link": self.booking_link,
            "mailto_link": self.mailto,
            "tel_link": self.tel,
            "public_email": self.public_email,
            "public_phone": self.public_phone,
            "social_profile": self.social_profile,
            "business_messaging": self.business_messaging,
            "fixed_width_css_indicator": self.fixed_width_css,
        }


def expected_for(feature: str, obs: dict[str, object], dynamic: bool) -> str:
    if feature in {"title", "meta_description", "viewport", "canonical", "robots_directive", "business_schema"}:
        value = bool(obs[feature])
        if feature in {"title", "meta_description", "viewport", "business_schema"} and not value and dynamic:
            return "unknown"
        return tri(value)
    if feature == "h1":
        count = int(obs["h1_count"])
        if count == 0 and dynamic:
            return "unknown"
        return "negative" if count == 0 else "positive"
    if feature == "image_alt_issue":
        count = int(obs["image_count"])
        if count == 0:
            return "unknown"
        return tri(int(obs["missing_alt_count"]) > 0)
    if feature == "fixed_width_css":
        return tri(bool(obs["fixed_width_css_indicator"]))
    if feature in {"contact_link", "booking_link", "form", "public_contact"}:
        if feature == "form":
            value = int(obs["form_count"]) > 0
        elif feature == "public_contact":
            value = bool(obs["mailto_link"] or obs["tel_link"])
        else:
            value = bool(obs[feature])
        if not value and dynamic:
            return "unknown"
        return tri(value)
    return "unknown"


def actual_from_finding(finding: dict[str, object]) -> str:
    status = finding.get("observation_status")
    return {"observed_present": "positive", "observed_absent": "negative", "unknown": "unknown"}.get(str(status), "unknown")


FEATURE_CODES = {
    "availability": {"availability.http_response.success", "availability.http_response.failure"},
    "title": {"seo.title.present", "seo.title.missing", "seo.title.unknown"},
    "meta_description": {"seo.meta_description.present", "seo.meta_description.missing", "seo.meta_description.unknown"},
    "viewport": {"mobile.viewport_meta.present", "mobile.viewport_meta.missing", "mobile.viewport_meta.unknown"},
    "fixed_width_css": {"mobile.fixed_width_css.indicator"},
    "canonical": {"seo.canonical.present"},
    "robots_directive": {"seo.robots_directive.present", "seo.robots_directive.noindex"},
    "h1": {"seo.h1.present", "seo.h1.not_detected", "seo.h1.unknown", "seo.multiple_h1.detected"},
    "business_schema": {"seo.local_business_schema.present", "seo.local_business_schema.not_detected", "seo.local_business_schema.unknown"},
    "image_alt_issue": {"seo.image_alt_coverage.measured"},
    "contact_link": {"capability.contact_page.detected", "capability.contact_page.not_detected", "capability.contact_page.unknown"},
    "form": {"capability.form.detected", "capability.form.not_detected", "capability.form.unknown"},
    "booking_link": {"capability.booking_link.detected", "capability.booking_link.not_detected", "capability.booking_link.unknown"},
}


def outcome(expected: str, actual: str) -> str:
    if expected == "unknown" or actual == "unknown":
        return "ambiguous"
    if expected == actual:
        return "TP" if expected == "positive" else "TN"
    return "FP" if actual == "positive" else "FN"


def classify_page(finding_code: str) -> str:
    positive = {
        "seo.title.present", "seo.meta_description.present", "mobile.viewport_meta.present",
        "seo.canonical.present", "seo.robots_directive.present", "seo.robots_directive.noindex",
        "seo.h1.present", "seo.multiple_h1.detected", "seo.local_business_schema.present",
        "seo.image_alt_coverage.measured", "availability.http_response.success",
    }
    negative = {
        "seo.title.missing", "seo.meta_description.missing", "mobile.viewport_meta.missing",
        "seo.h1.not_detected", "seo.local_business_schema.not_detected", "availability.http_response.failure",
    }
    if finding_code in positive:
        return "positive"
    if finding_code in negative:
        return "negative"
    return "unknown"


def add_row(rows: list[dict[str, object]], *, audit_label: str, feature: str, source_pages: list[str], finding: dict[str, object] | None, expected: str, manual_observation: str, note: str = "") -> None:
    code = str((finding or {}).get("finding_code") or "no_finding")
    actual = actual_from_finding(finding) if finding else "unknown"
    if feature in {"identity", "performance_real_user", "booking_functionality"}:
        expected = "unknown"
    rows.append({
        "decision_id": f"D{len(rows)+1:03d}",
        "audit_label": audit_label,
        "analyzer": feature,
        "automated_finding": code,
        "automated_classification": actual,
        "manual_observation": manual_observation,
        "expected_classification": expected,
        "actual_classification": actual,
        "outcome": outcome(expected, actual),
        "source_pages": [public_source(x) for x in source_pages],
        "limitations": note,
    })


async def build(input_path=INPUT, phase="2B") -> dict[str, object]:
    evidence = json.loads(input_path.read_text())
    if phase == "3":
        evidence["cohort"] = "phase3-qualification-completed-audits"
        evidence["audits"] = [{**case["audit"], "audit_status":case["audit"]["status"],
                               "provider_website_url":case["audit"]["website"], "category":case["niche"]}
                              for case in evidence["cases"] if case["audit"]]
    if phase == "2C":
        manifest = ROOT / "docs/engineering/cohorts/manchester-static-v1.json"
        categories = {row["lead_ref"]: row["category"] for row in json.loads(manifest.read_text())["records"]}
        for item in evidence["audits"]:
            item.update(audit_status=item["status"], provider_website_url=item["website"],
                        category=categories[item["lead_ref"]])
    completed = [a for a in evidence["audits"] if a.get("audit_status") == "completed"]
    rows: list[dict[str, object]] = []
    fetch_summary: Counter[str] = Counter()
    async with SafeWebsiteClient() as client:
        for index, audit in enumerate(completed, 1):
            audit_label = audit.get("audit_ref", f"A{index:02d}")
            findings = audit.get("findings", [])
            successful_pages = [p for p in audit.get("pages", []) if p.get("outcome") == "success" and p.get("page_url")]
            deduped: dict[tuple[str, str], dict[str, object]] = {}
            for page in successful_pages:
                deduped.setdefault(page_key(str(page["page_url"])), page)
            observations: dict[tuple[str, str], dict[str, object]] = {}
            fetches: dict[tuple[str, str], dict[str, object]] = {}
            fetched_results = {}
            page_observations = {}
            for key, page in deduped.items():
                source_url = str(page["page_url"])
                try:
                    result = await client.fetch(source_url)
                    raw_html = result.body.decode("utf-8", errors="replace")[:2_000_000]
                    parsed_page = parse_html(result.final_url, result.body)
                    fetched_results[key] = result
                    page_observations[key] = parsed_page
                    parser = ObservationParser()
                    parser.feed(raw_html)
                    parser.close()
                    obs = parser.safe_result()
                    obs["wordpress_marker"] = bool(obs["wordpress_marker"] or re.search(r"wp-content|wp-includes|wordpress", raw_html[:300_000], re.I))
                    obs["dynamic_shell"] = bool(re.search(r"(?:id=[\"'](?:root|app|__next|__nuxt)[\"']|data-reactroot|data-v-app|ng-app)", raw_html[:300_000], re.I))
                    if phase in {"2C", "3"} and parser.visible_chars >= 300:
                        obs["dynamic_shell"] = False
                    obs["status_code"] = result.status_code
                    obs["response_bytes"] = len(result.body)
                    obs["response_time_ms"] = result.elapsed_ms
                    obs["tls_verified"] = result.tls_verified
                    obs["robots_allowed"] = result.robots_policy in {"rules_allow", "not_found_allowed"}
                    obs["robots_policy"] = result.robots_policy
                    obs["final_url"] = public_source(result.final_url)
                    observations[key] = obs
                    fetches[key] = {"status": "fetched", "http_status": result.status_code, "robots_policy": result.robots_policy, "tls_verified": result.tls_verified}
                    fetch_summary["fetched"] += 1
                except WebsiteInspectionError as exc:
                    fetches[key] = {"status": "unavailable", "error_code": exc.code, "stage": exc.details.get("stage")}
                    fetch_summary["unavailable"] += 1

            # Re-run the current analyzer functions over the freshly fetched
            # cohort pages. This avoids scoring stale findings from an earlier
            # revision while keeping the network path identical and bounded.
            findings = []
            pages_for_analyzers = [page_observations[page_key(str(p["page_url"]))] for p in successful_pages if page_key(str(p["page_url"])) in page_observations]
            page_metrics = {}
            for page in successful_pages:
                key = page_key(str(page["page_url"]))
                result = fetched_results.get(key)
                parsed_page = page_observations.get(key)
                if result is None or parsed_page is None:
                    continue
                page_metrics[parsed_page.page_url] = {"response_time_ms": result.elapsed_ms, "response_bytes": len(result.body)}
            if pages_for_analyzers:
                home_key = page_key(str(successful_pages[0]["page_url"]))
                home_result = fetched_results.get(home_key)
                if home_result is not None:
                    availability_input = {
                        "requested_url": home_result.requested_url,
                        "final_url": home_result.final_url,
                        "status_code": home_result.status_code,
                        "redirect_count": home_result.redirect_count,
                        "redirects": list(home_result.redirects),
                        "tls_verified": home_result.tls_verified,
                        "content_type": home_result.content_type,
                        "elapsed_ms": home_result.elapsed_ms,
                        "response_bytes": len(home_result.body),
                    }
                    _availability_metrics, availability_findings = analyze_availability(availability_input)
                    findings.extend(availability_findings)
                findings.extend(analyze_mobile(pages_for_analyzers))
                findings.extend(analyze_performance(pages_for_analyzers, page_metrics))
                findings.extend(analyze_technical_seo(pages_for_analyzers))
                capability_findings, current_contacts = analyze_capabilities(
                    pages_for_analyzers,
                    str(audit.get("provider_website_url") or successful_pages[0]["page_url"]),
                    str(audit.get("category") or ""),
                )
                findings.extend(capability_findings)
                findings.extend(analyze_technologies(pages_for_analyzers))
            else:
                current_contacts = []

            for feature, codes in FEATURE_CODES.items():
                matching = [f for f in findings if f.get("finding_code") in codes]
                if feature in {"contact_link", "form", "booking_link"}:
                    # These findings aggregate all inspected pages; a negative is
                    # adjudicable only if every original successful page refetched.
                    source_pages = [str(p["page_url"]) for p in successful_pages]
                    page_obs = [observations.get(page_key(str(p["page_url"]))) for p in successful_pages]
                    complete_fetch = bool(page_obs) and all(x is not None for x in page_obs)
                    combined = {
                        "dynamic_shell": any(bool(x and x.get("dynamic_shell")) for x in page_obs),
                        "form_count": sum(int(x.get("form_count", 0)) for x in page_obs if x),
                        "contact_link": any(bool(x and x.get("contact_link")) for x in page_obs),
                        "booking_link": any(bool(x and x.get("booking_link")) for x in page_obs),
                    }
                    candidate = matching[0] if matching else None
                    if candidate:
                        expected = expected_for(feature, combined, bool(combined["dynamic_shell"])) if complete_fetch else "unknown"
                        add_row(rows, audit_label=audit_label, feature=feature, source_pages=source_pages, finding=candidate, expected=expected, manual_observation=f"independent static replay: {expected}; all inspected pages refetched={complete_fetch}", note="A detected link/form is not proof that a booking or submission workflow works.")
                else:
                    by_source = {page_key(str(f.get("source_url", ""))): f for f in matching if f.get("source_url")}
                    for page in successful_pages:
                        source_url = str(page["page_url"])
                        key = page_key(source_url)
                        obs = observations.get(key)
                        if obs is None:
                            continue
                        finding = by_source.get(key)
                        if finding is None:
                            continue
                        if feature == "availability":
                            expected = "positive" if int(obs["status_code"]) in range(200, 300) else "negative"
                            manual = f"independent safe GET returned HTTP {obs['status_code']}"
                        elif feature == "h1":
                            expected = expected_for(feature, obs, bool(obs["dynamic_shell"]))
                            manual = f"independent static replay observed {obs['h1_count']} H1 element(s)"
                        elif feature == "image_alt_issue":
                            expected = expected_for(feature, obs, bool(obs["dynamic_shell"]))
                            manual = f"independent static replay measured {obs['missing_alt_count']} missing alt value(s) across {obs['image_count']} image(s)"
                        else:
                            expected = expected_for(feature, obs, bool(obs["dynamic_shell"]))
                            manual = f"independent static replay: {expected}"
                        add_row(rows, audit_label=audit_label, feature=feature, source_pages=[source_url], finding=finding, expected=expected, manual_observation=manual)

            technology = next((f for f in findings if str(f.get("finding_code", "")).startswith("technology.")), None)
            if technology:
                source_pages = [str(p["page_url"]) for p in successful_pages]
                page_obs = [observations.get(page_key(str(p["page_url"]))) for p in successful_pages]
                all_fetched = bool(page_obs) and all(x is not None for x in page_obs)
                if technology.get("finding_code") == "technology.wordpress.detected":
                    expected = tri(any(bool(x and x.get("wordpress_marker")) for x in page_obs)) if all_fetched else "unknown"
                    manual = f"independent static replay WordPress marker: {expected}"
                else:
                    expected = "unknown"
                    manual = "no supported signature is independently adjudicated; unknown does not mean absent"
                add_row(rows, audit_label=audit_label, feature="technology_detection", source_pages=source_pages, finding=technology, expected=expected, manual_observation=manual, note="Static technology signatures do not establish version or quality; unknown is not a negative.")

            # Public contacts are evaluated only as channel types; the dataset
            # never contains an address, phone number, or contact label.
            source_pages = [str(p["page_url"]) for p in successful_pages]
            page_obs = [observations.get(page_key(str(p["page_url"]))) for p in successful_pages]
            all_fetched = bool(page_obs) and all(x is not None for x in page_obs)
            expected_types = set()
            if all_fetched:
                if any(bool(x and x.get("public_email")) for x in page_obs): expected_types.add("business_email")
                if any(bool(x and x.get("public_phone")) for x in page_obs): expected_types.add("business_phone")
                if any(bool(x and x.get("social_profile")) for x in page_obs): expected_types.add("social_profile")
                if any(bool(x and x.get("business_messaging")) for x in page_obs): expected_types.add("business_messaging")
            actual_types = {str(item.get("contact_type")) for item in current_contacts if isinstance(item, dict) and isinstance(item.get("contact_type"), str)}
            if expected_types or actual_types:
                actual = "positive" if actual_types else "negative"
                expected = ("positive" if expected_types else "negative") if all_fetched else "unknown"
                rows.append({
                    "decision_id": f"D{len(rows)+1:03d}", "audit_label": audit_label,
                    "analyzer": "public_contact_channel_types", "automated_finding": "public_contact_types",
                    "automated_classification": actual, "manual_observation": f"independent replay contact channel types={sorted(expected_types) if all_fetched else 'unavailable'}; automated channel types={sorted(actual_types)}",
                    "expected_classification": expected, "actual_classification": actual,
                    "outcome": outcome(expected, actual), "source_pages": [public_source(x) for x in source_pages],
                    "limitations": "Channel presence only; no contact value is stored and deliverability is not established."
                })

            # Identity cannot be adjudicated after the sanitized evidence removed
            # provider business names, addresses, phones, and record IDs.
            identity = next((f for f in audit.get("findings", []) if f.get("finding_code", "").startswith("identity.")), None)
            if identity:
                add_row(rows, audit_label=audit_label, feature="website_identity", source_pages=[str(p["page_url"]) for p in successful_pages[:1]], finding=identity, expected="unknown", manual_observation="provider identity facts unavailable in sanitized evidence", note="Unverifiable without the original business name and provider record; excluded from accuracy denominator.")

            add_row(rows, audit_label=audit_label, feature="mobile_rendered_usability", source_pages=[str(p["page_url"]) for p in successful_pages[:1]], finding=None, expected="unknown", manual_observation="no isolated mobile browser rendering was performed", note="Viewport metadata and fixed-width CSS are static hints, not mobile usability results.")
            booking = next((f for f in findings if f.get("finding_code", "").startswith("capability.booking_link.")), None)
            add_row(rows, audit_label=audit_label, feature="booking_functionality", source_pages=[str(p["page_url"]) for p in successful_pages[:1]], finding=booking, expected="unknown", manual_observation="booking link detection does not prove that an appointment workflow functions", note="No booking link was followed and no form was submitted.")

            # Static HTTP timing/bytes are retained as scope evidence, not treated
            # as user-experience ground truth.
            perf = [f for f in findings if str(f.get("finding_code", "")).startswith("performance.")]
            if perf:
                add_row(rows, audit_label=audit_label, feature="real_user_performance", source_pages=[str(p["page_url"]) for p in successful_pages[:1]], finding=perf[0], expected="unknown", manual_observation="static response timing/size is an environment sample, not browser or user performance", note="Ambiguous by design; no browser performance analyzer was enabled.")

    scored = [r for r in rows if r["outcome"] in {"TP", "FP", "TN", "FN"}]
    counts = Counter(r["outcome"] for r in rows)
    correct = counts["TP"] + counts["TN"]
    positive_decisions = [r for r in scored if r["expected_classification"] == "positive"]
    predicted_positive = [r for r in scored if r["actual_classification"] == "positive"]
    precision = counts["TP"] / (counts["TP"] + counts["FP"]) if counts["TP"] + counts["FP"] else None
    recall = counts["TP"] / (counts["TP"] + counts["FN"]) if counts["TP"] + counts["FN"] else None
    category_metrics = {}
    for name in sorted({str(r["analyzer"]) for r in scored}):
        subset = [r for r in scored if r["analyzer"] == name]
        category_metrics[name] = {
            "n": len(subset),
            "correct": sum(r["outcome"] in {"TP", "TN"} for r in subset),
            "accuracy": round(sum(r["outcome"] in {"TP", "TN"} for r in subset) / len(subset), 4) if subset else None,
        }
    return {
        "phase": phase,
        "cohort": evidence.get("cohort", "phase2b_validation_completed_audits"),
        "method": "The current analyzers and a separately implemented HTML parser process the same safely re-fetched pages from completed persisted audits. This is developer-run parser agreement. Bodies and contact values are omitted.",
        "source_evidence": str(input_path.relative_to(ROOT)),
        "created_at_utc": datetime.now(timezone.utc).isoformat(),
        "eligible_completed_audits": len(completed),
        "unique_pages_refetched": sum(fetch_summary.values()),
        "fetch_summary": dict(fetch_summary),
        "accuracy_summary": {
            "decisions_total": len(rows),
            "manually_adjudicated": len(scored),
            "ambiguous_or_unverifiable": counts["ambiguous"],
            "true_positive": counts["TP"], "false_positive": counts["FP"],
            "true_negative": counts["TN"], "false_negative": counts["FN"],
            "accuracy": round(correct / len(scored), 4) if scored else None,
            "precision": round(precision, 4) if precision is not None else None,
            "recall": round(recall, 4) if recall is not None else None,
            "category_metrics": category_metrics,
            "positive_material_opportunity_precision": None,
        },
        "not_evaluated_or_ambiguous": [
            "official identity without provider business facts", "real booking functionality without interacting with the destination",
            "real-user/browser performance", "mobile rendered usability", "contact deliverability", "technology not exposed by static signatures"
        ],
        "decisions": rows,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--output", type=Path)
    phase = parser.add_mutually_exclusive_group()
    phase.add_argument("--phase2c", action="store_true")
    phase.add_argument("--phase3", action="store_true")
    args = parser.parse_args()
    base = ROOT / "docs/engineering/evidence/phase2c"
    if args.phase3:
        base = ROOT / "docs/engineering/evidence/phase3"
        args.output = args.output or base / "static-accuracy.json"
        result = asyncio.run(build(base / "commercial_serial/result.json", "3"))
    elif args.phase2c:
        args.output = args.output or base / "static-accuracy.json"
        result = asyncio.run(build(base / "pinned/result.json", "2C"))
    else:
        args.output = args.output or OUTPUT
        result = asyncio.run(build())
    args.output.write_text(json.dumps(result, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"output": str(args.output), **result["accuracy_summary"], "fetch_summary": result["fetch_summary"]}, sort_keys=True))
    return 0 if result["accuracy_summary"]["manually_adjudicated"] >= 60 else 2


if __name__ == "__main__":
    raise SystemExit(main())
