"""Bounded, side-effect-free HTML extraction for inspected public pages."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from html.parser import HTMLParser
from typing import Any
from urllib.parse import urljoin, urlsplit, urlunsplit

from .safety import normalize_http_url, same_site_candidate

_SOCIAL_HOSTS = {
    "facebook.com": "facebook",
    "instagram.com": "instagram",
    "linkedin.com": "linkedin",
    "tiktok.com": "tiktok",
    "x.com": "x",
    "twitter.com": "x",
    "youtube.com": "youtube",
}
_ROLE_MAILBOXES = {
    "admin", "appointments", "booking", "bookings", "contact", "enquiries", "inquiries",
    "hello", "info", "mail", "office", "reception", "reservations", "sales", "service", "support",
}


@dataclass
class PageObservations:
    page_url: str
    title: str | None = None
    head_present: bool = False
    description: str | None = None
    canonical_url: str | None = None
    robots_directive: str | None = None
    viewport: str | None = None
    h1: list[str] = field(default_factory=list)
    images: list[dict[str, str | None]] = field(default_factory=list)
    links: list[dict[str, str]] = field(default_factory=list)
    forms: list[dict[str, str | None]] = field(default_factory=list)
    scripts: list[str] = field(default_factory=list)
    script_count: int = 0
    client_render_root: bool = False
    styles: list[str] = field(default_factory=list)
    jsonld: list[dict[str, Any]] = field(default_factory=list)
    text_fragments: list[str] = field(default_factory=list)
    sitemap_refs: list[str] = field(default_factory=list)
    parse_errors: list[str] = field(default_factory=list)


class _LeadMapHTMLParser(HTMLParser):
    def __init__(self, page_url: str):
        super().__init__(convert_charrefs=True)
        self.page = PageObservations(page_url=page_url)
        self._title_depth = 0
        self._h1_depth = 0
        self._script_type: str | None = None
        self._script_parts: list[str] = []
        self._style_depth = 0
        self._style_parts: list[str] = []
        self._form: dict[str, str | None] | None = None
        self._anchor: dict[str, str] | None = None
        self._anchor_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key.casefold(): value or "" for key, value in attrs}
        tag = tag.casefold()
        root_ids = {"root", "app", "app-root", "root-app", "__next", "__nuxt", "__app"}
        if attr.get("id", "").casefold() in root_ids or any(
            key in attr for key in ("data-reactroot", "data-v-app", "ng-app")
        ):
            self.page.client_render_root = True
        if tag == "head":
            self.page.head_present = True
        elif tag == "title":
            self._title_depth += 1
        elif tag == "meta":
            name = attr.get("name", "").casefold()
            content = attr.get("content", "").strip()
            if name == "description" and content:
                self.page.description = content[:1000]
            elif name in {"robots", "googlebot"} and content:
                self.page.robots_directive = content[:300]
            elif name == "viewport" and content:
                self.page.viewport = content[:500]
        elif tag == "link":
            rel = {part.casefold() for part in attr.get("rel", "").split()}
            href = attr.get("href", "").strip()
            if "canonical" in rel and href:
                self.page.canonical_url = urljoin(self.page.page_url, href)[:2048]
            if "stylesheet" in rel and href:
                self.page.styles.append(urljoin(self.page.page_url, href)[:2048])
            if "sitemap" in rel and href:
                self.page.sitemap_refs.append(urljoin(self.page.page_url, href)[:2048])
        elif tag == "h1":
            self._h1_depth += 1
            self.page.h1.append("")
        elif tag == "img":
            self.page.images.append({"src": urljoin(self.page.page_url, attr.get("src", ""))[:2048], "alt": attr.get("alt")})
        elif tag == "a":
            href = attr.get("href", "").strip()
            if href:
                self._anchor = {"href": urljoin(self.page.page_url, href)[:2048]}
                self._anchor_parts = []
        elif tag == "form":
            self._form = {"action": urljoin(self.page.page_url, attr.get("action", ""))[:2048], "method": attr.get("method", "get").casefold()}
        elif tag == "script":
            self.page.script_count += 1
            self._script_type = attr.get("type", "").casefold()
            self._script_parts = []
            src = attr.get("src", "").strip()
            if src:
                self.page.scripts.append(urljoin(self.page.page_url, src)[:2048])
        elif tag == "style":
            self._style_depth += 1
            self._style_parts = []
        style = attr.get("style", "")
        if style:
            self.page.styles.append(style[:4096])
        if tag == "input" and self._form is not None:
            input_type = attr.get("type", "text").casefold()
            name = attr.get("name", "").casefold()
            self._form[f"input:{input_type}:{name}"] = "1"

    def handle_endtag(self, tag: str) -> None:
        tag = tag.casefold()
        if tag == "title" and self._title_depth:
            self._title_depth -= 1
        elif tag == "h1" and self._h1_depth:
            self._h1_depth -= 1
        elif tag == "a" and self._anchor is not None:
            self._anchor["text"] = " ".join(self._anchor_parts).strip()[:300]
            self.page.links.append(self._anchor)
            self._anchor = None
        elif tag == "form" and self._form is not None:
            self.page.forms.append(self._form)
            self._form = None
        elif tag == "script":
            if self._script_type == "application/ld+json":
                self._parse_jsonld("".join(self._script_parts))
            self._script_type = None
            self._script_parts = []
        elif tag == "style" and self._style_depth:
            self._style_depth -= 1
            self.page.styles.append("".join(self._style_parts)[:50_000])
            self._style_parts = []

    def handle_data(self, data: str) -> None:
        value = data.strip()
        if not value:
            return
        if self._title_depth and not self.page.title:
            self.page.title = value[:500]
        if self._h1_depth:
            self.page.h1[-1] = (self.page.h1[-1] + " " + value).strip()[:500]
        if self._anchor is not None:
            self._anchor_parts.append(value)
        if self._script_type == "application/ld+json":
            self._script_parts.append(data)
        if self._style_depth:
            self._style_parts.append(data)
        elif self._script_type is None:
            self.page.text_fragments.append(value[:2000])

    def _parse_jsonld(self, raw: str) -> None:
        if len(raw) > 100_000:
            self.page.parse_errors.append("structured_data_too_large")
            return
        try:
            parsed = json.loads(raw)
        except (json.JSONDecodeError, TypeError):
            self.page.parse_errors.append("invalid_structured_data")
            return
        stack = [parsed]
        while stack and len(self.page.jsonld) < 100:
            value = stack.pop()
            if isinstance(value, dict):
                if "@type" in value:
                    self.page.jsonld.append(value)
                for key in ("@graph", "itemListElement", "mainEntity"):
                    nested = value.get(key)
                    if isinstance(nested, (dict, list)):
                        stack.extend(nested if isinstance(nested, list) else [nested])
            elif isinstance(value, list):
                stack.extend(value)


def parse_html(page_url: str, body: bytes) -> PageObservations:
    text = body.decode("utf-8", errors="replace")
    parser = _LeadMapHTMLParser(page_url)
    try:
        parser.feed(text[:2_000_000])
        parser.close()
    except Exception:
        parser.page.parse_errors.append("html_parse_error")
    parser.page.links = parser.page.links[:500]
    parser.page.images = parser.page.images[:500]
    parser.page.scripts = parser.page.scripts[:500]
    parser.page.styles = parser.page.styles[:200]
    parser.page.forms = parser.page.forms[:100]
    parser.page.jsonld = parser.page.jsonld[:100]
    parser.page.text_fragments = parser.page.text_fragments[:5000]
    return parser.page


def jsonld_business_records(page: PageObservations) -> list[dict[str, Any]]:
    records: list[dict[str, Any]] = []
    for item in page.jsonld:
        raw_types = item.get("@type", [])
        types = raw_types if isinstance(raw_types, list) else [raw_types]
        type_names = {str(value).rsplit("/", 1)[-1].casefold() for value in types}
        if not type_names.intersection({"localbusiness", "organization", "dentist", "restaurant", "store", "professionalservice"}):
            continue
        address = item.get("address")
        if isinstance(address, dict):
            locality = " ".join(str(address.get(key) or "") for key in ("streetAddress", "addressLocality", "addressRegion", "postalCode", "addressCountry"))
        else:
            locality = str(address or "")
        records.append({
            "name": str(item.get("name") or "")[:300],
            "telephone": str(item.get("telephone") or "")[:100],
            "url": str(item.get("url") or "")[:2048],
            "address": locality[:500],
            "types": sorted(type_names),
        })
    return records


def page_priority(link: dict[str, str]) -> tuple[int, str] | None:
    # Domain names, query parameters and file names do not identify HTML page roles.
    try:
        path = urlsplit(link.get("href", "")).path.casefold()
    except ValueError:
        return None
    if re.search(r"\.(?:pdf|docx?|xlsx?|zip|jpe?g|png|gif|webp|avif|mp[34]|svg|css|js|xml|txt)/?$", path):
        return None
    target = f"{path} {link.get('text', '')}".casefold()
    patterns = (
        (0, "contact", ("contact", "get in touch", "enquir", "inquir")),
        (1, "about", ("about", "our team", "who we are")),
        (2, "services", ("service", "what we do", "treatment")),
        (3, "booking", ("booking", "appointment", "reservation", "book now")),
        (4, "menu", ("menu", "order online", "ordering")),
        (5, "locations", ("location", "opening hour", "hours", "visit us")),
    )
    for rank, label, words in patterns:
        if any(word in target for word in words):
            return rank, label
    return None


def choose_relevant_pages(root_url: str, links: list[dict[str, str]], limit: int) -> list[tuple[str, str]]:
    selected: dict[str, tuple[int, str]] = {}
    for link in links:
        priority = page_priority(link)
        if priority is None:
            continue
        href = link.get("href", "")
        if not same_site_candidate(href, root_url):
            continue
        try:
            normalized = normalize_http_url(href)
        except ValueError:
            continue
        parsed = urlsplit(normalized)
        normalized = urlunsplit((parsed.scheme, parsed.netloc, parsed.path, parsed.query, ""))
        if normalized == normalize_http_url(root_url):
            continue
        old = selected.get(normalized)
        if old is None or priority[0] < old[0]:
            selected[normalized] = priority
    ordered = sorted(selected.items(), key=lambda item: (item[1][0], item[0]))
    # Prefer a range of customer journeys before a second page of the same role.
    first_by_role = {}
    for url, (_, role) in ordered:
        first_by_role.setdefault(role, url)
    ordered.sort(key=lambda item: item[0] != first_by_role[item[1][1]])
    return [(url, label) for url, (_rank, label) in ordered[: max(0, limit - 1)]]


def social_platform(url: str) -> str | None:
    try:
        host = (urlsplit(url).hostname or "").casefold().removeprefix("www.")
    except ValueError:
        return None
    for domain, platform in _SOCIAL_HOSTS.items():
        if host == domain or host.endswith("." + domain):
            return platform
    return None


def general_mailto(url: str) -> str | None:
    if not url.casefold().startswith("mailto:"):
        return None
    return general_email(url[7:].split("?", 1)[0])


def general_email(value: str) -> str | None:
    address = value.strip().strip(".,;:<>\"'()[]{}").casefold()
    if len(address) > 254 or not re.fullmatch(r"[a-z0-9.!#$%&'*+/=?^_`{|}~-]+@[a-z0-9.-]+\.[a-z]{2,63}", address):
        return None
    local = address.split("@", 1)[0].split("+", 1)[0]
    if local not in _ROLE_MAILBOXES:
        return None
    return address


def phone_from_tel(url: str) -> tuple[str, str] | None:
    if not url.casefold().startswith("tel:"):
        return None
    display = url[4:].split("?", 1)[0].strip()[:80]
    digits = re.sub(r"\D", "", display)
    if not 7 <= len(digits) <= 15:
        return None
    normalized = f"+{digits}" if display.strip().startswith("+") else digits
    return normalized, display


def is_external_booking_link(link: dict[str, str], root_url: str) -> bool:
    target = f"{link.get('href', '')} {link.get('text', '')}".casefold()
    if not re.search(r"\b(?:book(?:\s+now)?|booking|appointments?|reservations?|reserve|order\s+online|online\s+ordering)\b", target):
        return False
    return not same_site_candidate(link.get("href", ""), root_url)
