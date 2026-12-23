"""Fail-closed, bounded HTTP access for public business websites."""

from __future__ import annotations

import asyncio
import datetime
import errno
import email.utils
import inspect
import ipaddress
import re
import socket
import ssl
import threading
import time
from dataclasses import dataclass
from typing import Awaitable, Callable
from urllib.parse import urljoin, urlsplit, urlunsplit

import httpcore
import httpx
import truststore
from httpcore._backends.auto import AutoBackend

from app.core.config import settings

REDIRECT_CODES = {301, 302, 303, 307, 308}
MAX_ROBOTS_REDIRECTS = 5
MAX_PINNED_ADDRESSES = 4
DNS_LOOKUP_TIMEOUT_SECONDS = 3.0
_HOST_RATE_LOCK = threading.Lock()
_HOST_NEXT_REQUEST: dict[str, float] = {}
_HTTP_SLOTS = threading.BoundedSemaphore(2)


class WebsiteInspectionError(ValueError):
    def __init__(self, code: str, **details):
        super().__init__(code)
        self.code = code
        self.details = details


@dataclass(frozen=True)
class FetchResult:
    requested_url: str
    final_url: str
    status_code: int
    redirect_count: int
    content_type: str
    elapsed_ms: int
    body: bytes
    tls_verified: bool
    robots_response_bytes: int = 0
    robots_status: int | None = None
    robots_policy: str = "unknown"
    robots_redirects: tuple[dict[str, object], ...] = ()
    robots_request_attempts: int = 0
    dns_resolutions: tuple[dict[str, object], ...] = ()
    redirects: tuple[dict[str, object], ...] = ()
    request_attempts: int = 0
    sitemap_refs: tuple[str, ...] = ()


@dataclass(frozen=True)
class RobotsDecision:
    allowed: bool
    policy: str
    status_code: int
    response_bytes: int
    redirects: tuple[dict[str, object], ...]
    sitemap_refs: tuple[str, ...] = ()
    request_attempts: int = 1


@dataclass(frozen=True)
class BoundedResponse:
    status_code: int
    headers: dict[str, str]
    body: bytes
    attempts: int
    response_bytes_received: int


def _canonical_robot_octets(value: str) -> str:
    """Normalize URI octets for RFC 9309 matching without decoding reserved escapes."""
    output: list[str] = []
    index = 0
    unreserved = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-._~"
    while index < len(value):
        char = value[index]
        if char == "%" and index + 2 < len(value) and re.fullmatch(r"[0-9A-Fa-f]{2}", value[index + 1:index + 3]):
            octet = int(value[index + 1:index + 3], 16)
            decoded = chr(octet)
            output.append(decoded if decoded in unreserved else f"%{octet:02X}")
            index += 3
            continue
        if ord(char) > 0x7E or ord(char) < 0x21:
            output.extend(f"%{octet:02X}" for octet in char.encode("utf-8"))
        else:
            output.append(char)
        index += 1
    return "".join(output)


def _robot_target(url: str) -> str:
    parsed = urlsplit(url)
    target = parsed.path or "/"
    if parsed.query:
        target += "?" + parsed.query
    return _canonical_robot_octets(target)


def _robot_rule(pattern: str) -> tuple[re.Pattern[str], int]:
    normalized = _canonical_robot_octets(pattern)
    anchored = normalized.endswith("$")
    if anchored:
        normalized = normalized[:-1]
    pieces: list[str] = []
    specificity = 0
    index = 0
    while index < len(normalized):
        char = normalized[index]
        if char == "*":
            pieces.append(".*")
            index += 1
            continue
        if char == "%" and index + 2 < len(normalized) and re.fullmatch(r"[0-9A-F]{2}", normalized[index + 1:index + 3]):
            pieces.append(re.escape(normalized[index:index + 3]))
            specificity += 1
            index += 3
            continue
        pieces.append(re.escape(char))
        specificity += 1
        index += 1
    suffix = "$" if anchored else ""
    return re.compile("^" + "".join(pieces) + suffix), specificity


def robots_allows(lines: list[str], user_agent: str, url: str) -> bool:
    """Parse the matching RFC 9309 groups and apply longest-match Allow/Disallow."""
    groups: list[dict[str, object]] = []
    current: dict[str, object] | None = None
    for raw_line in lines:
        line = raw_line.split("#", 1)[0].strip()
        if not line or ":" not in line:
            continue
        name, value = line.split(":", 1)
        name = name.strip().casefold()
        value = value.strip()
        if name == "user-agent":
            if current is None or current["has_rules"]:
                current = {"agents": [], "rules": [], "has_rules": False}
                groups.append(current)
            if value:
                current["agents"].append(value.casefold())
        elif name in {"allow", "disallow"}:
            if current is not None and current["agents"] and value:
                current["rules"].append((name, value))
                current["has_rules"] = True

    token = user_agent.split("/", 1)[0].split(None, 1)[0].casefold()
    matches = [group for group in groups if token in group["agents"]]
    if not matches:
        matches = [group for group in groups if "*" in group["agents"]]
    rules: list[tuple[str, re.Pattern[str], int]] = []
    for group in matches:
        for directive, pattern in group["rules"]:
            compiled, specificity = _robot_rule(pattern)
            rules.append((directive, compiled, specificity))
    target = _robot_target(url)
    matched = [(directive, size) for directive, pattern, size in rules if pattern.match(target)]
    if not matched:
        return True
    longest = max(size for _directive, size in matched)
    # An Allow rule wins a tie, as required by RFC 9309.
    return any(directive == "allow" and size == longest for directive, size in matched)


def _retry_after_delay(value: str | None) -> float | None:
    if not value:
        return 0.25
    try:
        delay = float(value)
    except ValueError:
        try:
            when = email.utils.parsedate_to_datetime(value)
            if when.tzinfo is None:
                when = when.replace(tzinfo=datetime.timezone.utc)
            delay = (when - datetime.datetime.now(datetime.timezone.utc)).total_seconds()
        except (TypeError, ValueError, OverflowError):
            return 0.25
    delay = max(0.0, delay)
    # A longer Retry-After exceeds this request's small retry budget; stop now.
    return delay if delay <= 2.0 else None


def normalize_http_url(url: str) -> str:
    if not isinstance(url, str) or len(url) > 2048:
        raise WebsiteInspectionError("invalid_url")
    value = url.strip()
    if not value or any(ord(char) < 0x20 or char == "\\" for char in value):
        raise WebsiteInspectionError("invalid_url")
    try:
        parsed = urlsplit(value)
        port = parsed.port
    except ValueError as exc:
        raise WebsiteInspectionError("invalid_url") from exc
    if parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname:
        raise WebsiteInspectionError("invalid_url")
    if parsed.username is not None or parsed.password is not None:
        raise WebsiteInspectionError("invalid_url")
    if port is not None and port != (443 if parsed.scheme.lower() == "https" else 80):
        raise WebsiteInspectionError("invalid_url")
    host = parsed.hostname.rstrip(".").casefold()
    if not host or host in {"localhost", "metadata.google.internal"} or host.endswith((".local", ".internal")):
        raise WebsiteInspectionError("restricted_host")
    if "%" in host:
        # Reject IPv6 zone identifiers and percent-encoded host ambiguity.
        raise WebsiteInspectionError("invalid_url")
    try:
        ipaddress.ip_address(host)
    except ValueError:
        try:
            host = host.encode("idna").decode("ascii")
        except UnicodeError as exc:
            raise WebsiteInspectionError("invalid_url") from exc
        if not re.fullmatch(r"(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?)(?:\.(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?))*", host):
            raise WebsiteInspectionError("invalid_url")
    netloc = f"[{host}]" if ":" in host else host
    if port is not None:
        netloc = f"{netloc}:{port}"
    path = parsed.path or "/"
    return urlunsplit((parsed.scheme.lower(), netloc, path, parsed.query, ""))


async def resolve_public_addresses(host: str, port: int, resolver=None) -> list[str]:
    try:
        literal = ipaddress.ip_address(host)
        addresses = [literal]
    except ValueError:
        if resolver is None:
            loop = asyncio.get_running_loop()
            try:
                rows = await asyncio.wait_for(
                    loop.getaddrinfo(host, port, type=socket.SOCK_STREAM),
                    timeout=DNS_LOOKUP_TIMEOUT_SECONDS,
                )
            except (OSError, asyncio.TimeoutError) as exc:
                code, details = _dns_error_details(exc)
                raise WebsiteInspectionError(code, stage="dns_resolution", **details) from exc
            try:
                addresses = [ipaddress.ip_address(row[4][0]) for row in rows]
            except (IndexError, ValueError) as exc:
                raise WebsiteInspectionError(
                    "dns_failure",
                    stage="dns_resolution",
                    address_classification="invalid_resolver_response",
                    resolver_exception_type=type(exc).__name__,
                    resolver_message="The system resolver returned an invalid address record.",
                ) from exc
        else:
            try:
                result = resolver(host, port)
                if inspect.isawaitable(result):
                    result = await asyncio.wait_for(result, timeout=DNS_LOOKUP_TIMEOUT_SECONDS)
                addresses = [ipaddress.ip_address(value) for value in result]
            except Exception as exc:
                code, details = _dns_error_details(exc)
                raise WebsiteInspectionError(code, stage="dns_resolution", **details) from exc
    # Fail closed if any answer is non-public; selecting only a public answer
    # would leave rebinding and mixed-answer behavior ambiguous.
    if not addresses:
        raise WebsiteInspectionError(
            "dns_failure",
            stage="dns_resolution",
            address_classification="no_addresses",
            resolver_exception_type="ResolverReturnedNoAddresses",
            resolver_message="The resolver returned no destination addresses.",
        )
    non_public_count = sum(
        1 for address in addresses
        if not address.is_global
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
        or address.is_loopback
        or address.is_link_local
        or isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None
    )
    if non_public_count:
        families = sorted({"IPv6" if address.version == 6 else "IPv4" for address in addresses})
        raise WebsiteInspectionError(
            "restricted_host",
            stage="dns_resolution",
            address_classification="contains_non_public_address",
            resolved_address_count=len(addresses),
            address_family_count=len(families),
            non_public_address_count=non_public_count,
        )
    return list(dict.fromkeys(str(address) for address in addresses))


def _dns_error_details(exc: BaseException) -> tuple[str, dict[str, object]]:
    """Separate a DNS answer failure from resolver timeout and host-network errors."""
    error_number = getattr(exc, "errno", None)
    error_name = next((name for name in dir(socket)
                       if name.startswith("EAI_") and getattr(socket, name) == error_number), None)
    network_errors = {errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH}
    if isinstance(exc, asyncio.TimeoutError):
        return "dns_timeout", {
            "address_classification": "resolver_timeout",
            "resolver_exception_type": type(exc).__name__,
            "resolver_error_code": "TIMEOUT",
            "sanitized_error_message": "The DNS lookup exceeded its bounded time limit.",
        }
    if error_number in network_errors or getattr(exc, "winerror", None) in network_errors:
        return "network_connectivity_failure", {
            "address_classification": "network_unreachable",
            "resolver_exception_type": type(exc).__name__,
            "resolver_error_number": error_number,
            "sanitized_error_message": "The local network path was unavailable during DNS resolution.",
        }
    if isinstance(exc, socket.gaierror) and error_number == getattr(socket, "EAI_AGAIN", object()):
        return "dns_temporary_failure", {
            "address_classification": "temporary_resolver_failure",
            "resolver_exception_type": type(exc).__name__,
            "resolver_error_code": error_name,
            "resolver_error_number": error_number,
            "sanitized_error_message": "The DNS resolver reported a temporary failure.",
        }
    if isinstance(exc, socket.gaierror) and error_number in {
        getattr(socket, "EAI_NONAME", object()), getattr(socket, "EAI_NODATA", object()),
    }:
        return "dns_failure", {
            "address_classification": "name_not_found",
            "resolver_exception_type": type(exc).__name__,
            "resolver_error_code": error_name,
            "resolver_error_number": error_number,
            "sanitized_error_message": "The DNS resolver returned no address for this hostname at the time checked.",
        }
    return "dns_resolver_failure", {
        "address_classification": "resolver_error",
        "resolver_exception_type": type(exc).__name__,
        "resolver_error_code": error_name,
        "resolver_error_number": error_number,
        "sanitized_error_message": "The DNS resolver could not complete the lookup.",
    }


class _PinnedNetworkBackend:
    """Connect to the validated IP while retaining URL hostname for TLS SNI."""

    def __init__(self, address_map: dict[str, tuple[str, ...]]):
        self.address_map = address_map
        self.backend = AutoBackend()

    @staticmethod
    def _host_text(host) -> str:
        return host.decode("ascii") if isinstance(host, bytes) else str(host)

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        name = self._host_text(host).casefold().rstrip(".")
        addresses = self.address_map.get(name, ())
        if not addresses:
            raise httpcore.ConnectError("unvalidated destination")
        last_error = None
        for address in addresses[:MAX_PINNED_ADDRESSES]:
            # Keep alternate-family fallback bounded. Every candidate was
            # validated before it entered this map; no connection-time DNS is used.
            attempt_timeout = min(timeout, 3.0) if timeout is not None else 3.0
            try:
                return await self.backend.connect_tcp(
                    address,
                    port,
                    timeout=attempt_timeout,
                    local_address=local_address,
                    socket_options=socket_options,
                )
            except (httpcore.ConnectError, httpcore.ConnectTimeout, OSError) as exc:
                last_error = exc
        if last_error is not None:
            raise last_error
        raise httpcore.ConnectError("no validated address available")

    async def connect_unix_socket(self, path, timeout=None, socket_options=None):
        raise httpcore.ConnectError("unix sockets are disabled")

    async def sleep(self, seconds: float) -> None:
        await self.backend.sleep(seconds)


class _PinnedHTTPTransport(httpx.AsyncHTTPTransport):
    def __init__(self, address_map: dict[str, tuple[str, ...]]):
        # Use httpcore's explicit network backend to pin DNS to the validated
        # public address. The request URL remains the original hostname, so
        # TLS verification and SNI still cover the certificate's real name.
        tls_context = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        tls_context.check_hostname = True
        tls_context.verify_mode = ssl.CERT_REQUIRED
        super().__init__(verify=tls_context, trust_env=False, limits=httpx.Limits(max_connections=1, max_keepalive_connections=0))
        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=tls_context,
            max_connections=1,
            max_keepalive_connections=0,
            keepalive_expiry=0,
            http1=True,
            http2=False,
            retries=0,
            network_backend=_PinnedNetworkBackend(address_map),
        )


async def _wait_host_rate_limit(host: str) -> None:
    now = time.monotonic()
    with _HOST_RATE_LOCK:
        if len(_HOST_NEXT_REQUEST) > 4096:
            _HOST_NEXT_REQUEST.update({key: until for key, until in list(_HOST_NEXT_REQUEST.items()) if until > now})
            for key, until in list(_HOST_NEXT_REQUEST.items()):
                if until <= now:
                    _HOST_NEXT_REQUEST.pop(key, None)
        next_request = _HOST_NEXT_REQUEST.get(host, 0.0)
        _HOST_NEXT_REQUEST[host] = max(now, next_request) + settings.WEBSITE_DOMAIN_MIN_INTERVAL_SECONDS
    if next_request > now:
        await asyncio.sleep(next_request - now)


class SafeWebsiteClient:
    """Bounded GET-only inspector; no browser, forms, auth or external crawling."""

    user_agent = "LeadMapAuditBot/1.0 (user-selected public business website audit for LeadMap)"

    def __init__(
        self,
        *,
        resolver=None,
        transport: httpx.AsyncBaseTransport | None = None,
        stage_callback: Callable[[str], Awaitable[None]] | None = None,
    ):
        self._resolver = resolver
        self._stage_callback = stage_callback
        self._address_map: dict[str, tuple[str, ...]] = {}
        self._resolution_history: list[dict[str, object]] = []
        self.traffic = {"requests": 0, "robots_requests": 0, "page_requests": 0, "responses": 0,
                        "retries": 0, "response_body_bytes": 0, "identity_bytes": 0,
                        "encoded_bytes": 0, "decompressed_bytes": None, "network_bytes": None}
        self._uses_verified_transport = transport is None
        if transport is None:
            transport = _PinnedHTTPTransport(self._address_map)
        self._client = httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(
                connect=settings.WEBSITE_CONNECT_TIMEOUT_SECONDS,
                read=settings.WEBSITE_READ_TIMEOUT_SECONDS,
                write=settings.WEBSITE_REQUEST_TIMEOUT_SECONDS,
                pool=settings.WEBSITE_CONNECT_TIMEOUT_SECONDS,
            ),
            headers={"User-Agent": self.user_agent, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1", "Accept-Encoding": "identity"},
            trust_env=False,
            follow_redirects=False,
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=0),
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_exc):
        await self._client.aclose()

    async def _stage(self, name: str) -> None:
        if self._stage_callback is not None:
            await self._stage_callback(name)

    async def _validated_host(self, url: str) -> tuple[str, int]:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").casefold().rstrip(".")
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        try:
            addresses = await resolve_public_addresses(host, port, self._resolver)
        except WebsiteInspectionError as exc:
            failed_resolution = {
                "host": host,
                "port": port,
                "outcome": "failed",
                "error_code": exc.code,
                **{key: value for key, value in exc.details.items() if key != "stage"},
            }
            self._resolution_history.append(failed_resolution)
            details = dict(exc.details)
            details.setdefault("dns_resolutions", [failed_resolution])
            raise WebsiteInspectionError(exc.code, **details) from exc
        self._address_map[host] = tuple(addresses[:MAX_PINNED_ADDRESSES])
        self._resolution_history.append({
            "host": host,
            "port": port,
            "outcome": "validated_public",
            "resolved_address_count": len(addresses),
            "address_families": sorted({"IPv6" if ipaddress.ip_address(address).version == 6 else "IPv4" for address in addresses}),
            "connected_address_pinned": True,
        })
        return host, port

    async def _read_robots(self, url: str) -> RobotsDecision:
        parsed = urlsplit(url)
        robots_url = urlunsplit((parsed.scheme, parsed.netloc, "/robots.txt", "", ""))
        initial_robots_url = robots_url
        redirects: list[dict[str, object]] = []
        response_bytes = 0
        request_attempts = 0
        for redirect_count in range(MAX_ROBOTS_REDIRECTS + 1):
            await self._stage("resolving_robots_destination")
            try:
                host, _port = await self._validated_host(robots_url)
            except WebsiteInspectionError as exc:
                details = dict(exc.details)
                details["stage"] = "robots_dns_resolution"
                details["robots_url"] = robots_url
                details["robots_redirects"] = redirects
                raise WebsiteInspectionError(
                    exc.code,
                    **details,
                ) from exc
            await _wait_host_rate_limit(host)
            await self._stage("fetching_robots")
            response = await self._request_bounded(
                robots_url, settings.WEBSITE_MAX_ROBOTS_BYTES, stage="robots"
            )
            status, headers, body = response.status_code, response.headers, response.body
            response_bytes += response.response_bytes_received
            request_attempts += response.attempts

            if status in REDIRECT_CODES:
                location = headers.get("location")
                if not location or redirect_count >= MAX_ROBOTS_REDIRECTS:
                    raise WebsiteInspectionError(
                        "robots_redirect_limit", stage="robots", robots_url=robots_url,
                        robots_status=status, robots_redirects=redirects,
                        robots_failure_class="redirect_limit",
                    )
                try:
                    destination = normalize_http_url(urljoin(robots_url, location))
                except WebsiteInspectionError as exc:
                    raise WebsiteInspectionError(
                        exc.code, stage="robots_redirect", robots_url=robots_url,
                        robots_status=status, robots_redirects=redirects,
                        robots_failure_class="unsafe_redirect",
                    ) from exc
                redirects.append({
                    "from_url": robots_url,
                    "to_url": destination,
                    "status_code": status,
                    "kind": "permanent" if status in {301, 308} else "temporary",
                })
                robots_url = destination
                continue

            if status == 404:
                return RobotsDecision(
                    True, "not_found_allowed", status, response_bytes,
                    tuple(redirects), request_attempts=request_attempts,
                )
            if 400 <= status < 500:
                # RFC 9309 calls 4xx robots results unavailable and permits
                # crawling. LeadMap uses a stricter policy for access-control,
                # rate-limit and other ambiguous responses: stop without
                # calling them explicit Disallow rules.
                raise WebsiteInspectionError(
                    "robots_unavailable", stage="robots", robots_url=robots_url,
                    robots_status=status, robots_redirects=redirects,
                    robots_failure_class="unavailable_fail_closed",
                )
            if status >= 500:
                raise WebsiteInspectionError(
                    "robots_unreachable", stage="robots", robots_url=robots_url,
                    robots_status=status, robots_redirects=redirects,
                    robots_failure_class="unreachable_fail_closed",
                )
            if not 200 <= status < 300:
                raise WebsiteInspectionError(
                    "robots_unreachable", stage="robots", robots_url=robots_url,
                    robots_status=status, robots_redirects=redirects,
                    robots_failure_class="unreachable_fail_closed",
                )
            if headers.get("content-encoding", "identity").lower() not in {"", "identity"}:
                raise WebsiteInspectionError(
                    "unsupported_content_encoding", stage="robots", robots_url=robots_url,
                    robots_status=status, robots_redirects=redirects,
                    robots_failure_class="unsupported_response_encoding",
                )
            content_type = headers.get("content-type", "").split(";", 1)[0].strip().casefold()
            if content_type and content_type != "text/plain":
                raise WebsiteInspectionError(
                    "robots_invalid_content_type", stage="robots", robots_url=robots_url,
                    robots_status=status, content_type=content_type,
                    robots_redirects=redirects, robots_failure_class="invalid_robots_response",
                )
            lines = body.decode("utf-8", errors="replace").splitlines()
            sitemaps = [
                line.split(":", 1)[1].strip()
                for line in lines
                if line.split("#", 1)[0].strip().casefold().startswith("sitemap:")
                and ":" in line.split("#", 1)[0]
            ]
            allowed = robots_allows(lines, self.user_agent, url)
            if not allowed:
                raise WebsiteInspectionError(
                    "robots_disallowed", stage="robots", robots_url=robots_url,
                    robots_status=status, robots_redirects=redirects,
                    robots_failure_class="explicit_disallow",
                )
            return RobotsDecision(
                True, "rules_allow", status, response_bytes, tuple(redirects),
                tuple(sitemaps[:10]), request_attempts,
            )

        raise WebsiteInspectionError(
            "robots_redirect_limit", stage="robots", robots_url=initial_robots_url,
            robots_redirects=redirects, robots_failure_class="redirect_limit",
        )

    async def _request_bounded(self, url: str, byte_limit: int, *, stage: str) -> BoundedResponse:
        received = 0
        for attempt in range(1, 3):
            self.traffic["requests"] += 1
            self.traffic["robots_requests" if stage == "robots" else "page_requests"] += 1
            self.traffic["retries"] += int(attempt > 1)
            try:
                status, headers, body = await asyncio.wait_for(
                    self._get_bounded(url, byte_limit),
                    timeout=settings.WEBSITE_REQUEST_TOTAL_SECONDS,
                )
            except asyncio.TimeoutError as exc:
                if attempt == 1:
                    await asyncio.sleep(0.25)
                    continue
                raise WebsiteInspectionError(
                    "request_timeout", stage=stage, request_url=url, attempt_count=attempt,
                    sanitized_error_message="The request exceeded its total time budget.",
                ) from exc
            except httpx.TimeoutException as exc:
                if attempt == 1:
                    await asyncio.sleep(0.25)
                    continue
                raise WebsiteInspectionError(
                    "request_timeout", stage=stage, request_url=url, attempt_count=attempt,
                    request_exception_type=type(exc).__name__,
                    sanitized_error_message="The request exceeded its connection or read timeout.",
                ) from exc
            except httpx.ConnectError as exc:
                code, diagnostics = _connect_error_details(exc, stage=stage)
                if attempt == 1 and code == "connection_failure":
                    await asyncio.sleep(0.25)
                    continue
                details = {
                    **diagnostics,
                    "stage": stage,
                    "request_url": url,
                    "attempt_count": attempt,
                }
                raise WebsiteInspectionError(
                    code, **details,
                ) from exc
            except httpx.RequestError as exc:
                if attempt == 1:
                    await asyncio.sleep(0.25)
                    continue
                raise WebsiteInspectionError(
                    "connection_failure", stage=stage, request_url=url, attempt_count=attempt,
                    request_exception_type=type(exc).__name__,
                    sanitized_error_message="The request could not be completed after one retry.",
                ) from exc
            except WebsiteInspectionError as exc:
                details = dict(exc.details)
                details.setdefault("stage", stage)
                details.setdefault("request_url", url)
                details.setdefault("attempt_count", attempt)
                raise WebsiteInspectionError(exc.code, **details) from exc

            received += len(body)
            if status in {502, 503, 504} and attempt == 1:
                delay = _retry_after_delay(headers.get("retry-after"))
                if delay is not None:
                    await asyncio.sleep(delay)
                    continue
            return BoundedResponse(status, headers, body, attempt, received)
        raise WebsiteInspectionError("request_timeout", stage=stage, request_url=url, attempt_count=2)

    async def _get_bounded(self, url: str, byte_limit: int) -> tuple[int, dict[str, str], bytes]:
        async with self._client.stream("GET", url) as response:
            headers = {key.casefold(): value for key, value in response.headers.items()}
            self.traffic["responses"] += 1
            identity = headers.get("content-encoding", "identity").lower() in {"", "identity"}

            def count(size):
                self.traffic["response_body_bytes"] += size
                self.traffic["identity_bytes" if identity else "encoded_bytes"] += size

            declared = headers.get("content-length", "")
            if declared.isdigit() and int(declared) > byte_limit:
                raise WebsiteInspectionError("response_too_large", http_status=response.status_code, declared_bytes=int(declared))
            # MockTransport responses built with `content=` are already buffered
            # by httpx. Production transports remain streamed below; this branch
            # keeps deterministic fixtures subject to the exact same byte cap.
            if response.is_stream_consumed:
                body = response.content
                count(len(body))
                if len(body) > byte_limit:
                    raise WebsiteInspectionError("response_too_large", http_status=response.status_code, downloaded_bytes=len(body))
                return response.status_code, headers, body
            body = bytearray()
            async for chunk in response.aiter_raw():
                count(len(chunk))
                body.extend(chunk)
                if len(body) > byte_limit:
                    raise WebsiteInspectionError("response_too_large", http_status=response.status_code, downloaded_bytes=len(body))
            return response.status_code, headers, bytes(body)

    async def fetch(self, initial_url: str, *, max_bytes: int | None = None) -> FetchResult:
        url = normalize_http_url(initial_url)
        requested_url = url
        resolution_history_start = len(self._resolution_history)
        redirects: list[dict[str, object]] = []
        robots_response_bytes = 0
        robots_status: int | None = None
        robots_policy = "unknown"
        robots_redirect_history: list[dict[str, object]] = []
        robots_request_attempts = 0
        acquired = _HTTP_SLOTS.acquire(blocking=False)
        if not acquired:
            raise WebsiteInspectionError("inspection_capacity", stage="queue_capacity")
        try:
            for redirect_count in range(settings.WEBSITE_MAX_REDIRECTS + 1):
                url = normalize_http_url(url)
                robots = await self._read_robots(url)
                robots_status = robots.status_code
                robots_policy = robots.policy
                robots_response_bytes += robots.response_bytes
                robots_redirect_history.extend(
                    {"scope_url": url, **redirect} for redirect in robots.redirects
                )
                robots_request_attempts += robots.request_attempts
                # Resolve and pin again immediately before the target request;
                # the transport never performs a second DNS lookup.
                await self._stage("resolving_page_destination")
                host, _port = await self._validated_host(url)
                await _wait_host_rate_limit(host)
                response_started = time.monotonic()
                await self._stage("fetching_page")
                byte_limit = max_bytes if max_bytes is not None else settings.WEBSITE_MAX_RESPONSE_BYTES
                response = await self._request_bounded(url, byte_limit, stage="page")
                status_code, headers, body = response.status_code, response.headers, response.body
                if status_code in REDIRECT_CODES:
                    location = headers.get("location")
                    if not location or redirect_count >= settings.WEBSITE_MAX_REDIRECTS:
                        raise WebsiteInspectionError(
                            "redirect_limit", stage="page", http_status=status_code,
                            redirect_count=len(redirects), redirects=redirects,
                        )
                    try:
                        destination = normalize_http_url(urljoin(url, location))
                    except WebsiteInspectionError as exc:
                        raise WebsiteInspectionError(
                            exc.code, stage="page_redirect", http_status=status_code,
                            redirect_count=len(redirects), redirects=redirects,
                        ) from exc
                    redirects.append({
                        "from_url": url,
                        "to_url": destination,
                        "status_code": status_code,
                        "kind": "permanent" if status_code in {301, 308} else "temporary",
                    })
                    # The next loop revalidates both DNS and robots for the
                    # redirect destination before issuing the request.
                    url = destination
                    continue
                if status_code == 401:
                    raise WebsiteInspectionError("access_requires_auth", stage="page", http_status=status_code, redirect_count=len(redirects), redirects=redirects)
                if status_code == 403:
                    raise WebsiteInspectionError("access_forbidden", stage="page", http_status=status_code, redirect_count=len(redirects), redirects=redirects)
                if status_code == 429:
                    raise WebsiteInspectionError("rate_limited", stage="page", http_status=status_code, redirect_count=len(redirects), redirects=redirects)
                if status_code >= 500:
                    raise WebsiteInspectionError("server_error", stage="page", http_status=status_code, redirect_count=len(redirects), redirects=redirects)
                if status_code < 200 or status_code >= 300:
                    raise WebsiteInspectionError("http_error", stage="page", http_status=status_code, redirect_count=len(redirects), redirects=redirects)
                content_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if content_type not in {"text/html", "application/xhtml+xml"}:
                    raise WebsiteInspectionError("unsupported_content_type", stage="page", http_status=status_code, content_type=content_type, redirects=redirects)
                if headers.get("content-encoding", "identity").lower() not in {"", "identity"}:
                    raise WebsiteInspectionError("unsupported_content_encoding", stage="page", http_status=status_code, content_type=content_type, redirects=redirects)
                elapsed_ms = round((time.monotonic() - response_started) * 1000)
                return FetchResult(
                    requested_url=requested_url,
                    final_url=url,
                    status_code=status_code,
                    redirect_count=len(redirects),
                    content_type=content_type,
                    elapsed_ms=elapsed_ms,
                    body=body,
                    tls_verified=(urlsplit(url).scheme == "https") if self._uses_verified_transport else (False if urlsplit(url).scheme == "http" else None),
                    robots_response_bytes=robots_response_bytes,
                    robots_status=robots_status,
                    robots_policy=robots_policy,
                    robots_redirects=tuple(robots_redirect_history),
                    robots_request_attempts=robots_request_attempts,
                    dns_resolutions=tuple(self._resolution_history[resolution_history_start:]),
                    redirects=tuple(redirects),
                    request_attempts=response.attempts,
                    sitemap_refs=robots.sitemap_refs,
                )
            raise WebsiteInspectionError("redirect_limit")
        finally:
            _HTTP_SLOTS.release()


def _exception_chain(exc: BaseException) -> list[BaseException]:
    found: list[BaseException] = []
    pending = [exc]
    seen: set[int] = set()
    while pending and len(found) < 12:
        current = pending.pop()
        if id(current) in seen:
            continue
        seen.add(id(current))
        found.append(current)
        if current.__cause__ is not None:
            pending.append(current.__cause__)
        if current.__context__ is not None:
            pending.append(current.__context__)
        nested = getattr(current, "exceptions", None)
        if isinstance(nested, tuple):
            pending.extend(item for item in nested if isinstance(item, BaseException))
    return found


def _connect_error_details(exc: BaseException, *, stage: str) -> tuple[str, dict[str, object]]:
    chain = _exception_chain(exc)
    messages = " ".join(str(item) for item in chain).casefold()
    if "unvalidated destination" in messages:
        return "restricted_host", {
            "stage": stage,
            "connection_exception_type": type(exc).__name__,
            "sanitized_error_message": "The connection destination was not present in the validated address set.",
        }
    network_error = next((item for item in chain if isinstance(item, OSError)
                          and getattr(item, "errno", None) in {
                              errno.ENETDOWN, errno.ENETUNREACH, errno.EHOSTUNREACH,
                          }), None)
    if network_error is not None:
        return "network_connectivity_failure", {
            "stage": stage,
            "connection_exception_type": type(exc).__name__,
            "connection_error_number": getattr(network_error, "errno", None),
            "sanitized_error_message": "The local network path to the validated public address was unavailable.",
        }
    verification = next((item for item in chain if isinstance(item, ssl.SSLCertVerificationError)), None)
    if verification is not None or "certificate verify failed" in messages:
        return "certificate_error", {
            "stage": stage,
            "connection_exception_type": type(exc).__name__,
            "tls_exception_type": type(verification).__name__ if verification else None,
            "tls_verify_code": getattr(verification, "verify_code", None),
            "tls_verify_message": str(getattr(verification, "verify_message", "certificate verification failed"))[:160],
            "sanitized_error_message": "TLS certificate verification failed; the certificate was not accepted.",
        }
    tls_error = next((item for item in chain if isinstance(item, ssl.SSLError)), None)
    if tls_error is not None or any(token in messages for token in ("ssl", "tls", "handshake")):
        return "tls_handshake_failure", {
            "stage": stage,
            "connection_exception_type": type(exc).__name__,
            "tls_exception_type": type(tls_error).__name__ if tls_error else None,
            "sanitized_error_message": "TLS negotiation failed before an HTTP response was received.",
        }
    return "connection_failure", {
        "stage": stage,
        "connection_exception_type": type(exc).__name__,
        "sanitized_error_message": "The TCP connection could not be established.",
    }


def same_site_candidate(url: str, root_url: str) -> bool:
    try:
        candidate_host = (urlsplit(normalize_http_url(url)).hostname or "").casefold().removeprefix("www.")
        root_host = (urlsplit(normalize_http_url(root_url)).hostname or "").casefold().removeprefix("www.")
        return candidate_host == root_host
    except WebsiteInspectionError:
        return False
