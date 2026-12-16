"""Fail-closed, bounded HTTP access for public business websites."""

from __future__ import annotations

import asyncio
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
from urllib.robotparser import RobotFileParser

import httpcore
import httpx
from httpcore._backends.auto import AutoBackend

from app.core.config import settings

REDIRECT_CODES = {301, 302, 303, 307, 308}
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
    redirects: tuple[dict[str, object], ...] = ()
    sitemap_refs: tuple[str, ...] = ()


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
                    timeout=3.0,
                )
            except (OSError, asyncio.TimeoutError) as exc:
                raise WebsiteInspectionError("dns_failure") from exc
            addresses = [ipaddress.ip_address(row[4][0]) for row in rows]
        else:
            try:
                result = resolver(host, port)
                if inspect.isawaitable(result):
                    result = await asyncio.wait_for(result, timeout=3.0)
                addresses = [ipaddress.ip_address(value) for value in result]
            except Exception as exc:
                raise WebsiteInspectionError("dns_failure") from exc
    # Fail closed if any answer is non-public; selecting only a public answer
    # would leave rebinding and mixed-answer behavior ambiguous.
    if not addresses or any(
        not address.is_global
        or address.is_reserved
        or address.is_multicast
        or address.is_unspecified
        or address.is_loopback
        or address.is_link_local
        or isinstance(address, ipaddress.IPv6Address) and address.ipv4_mapped is not None
        for address in addresses
    ):
        raise WebsiteInspectionError("restricted_host")
    return [str(address) for address in addresses]


class _PinnedNetworkBackend:
    """Connect to the validated IP while retaining URL hostname for TLS SNI."""

    def __init__(self, address_map: dict[str, str]):
        self.address_map = address_map
        self.backend = AutoBackend()

    @staticmethod
    def _host_text(host) -> str:
        return host.decode("ascii") if isinstance(host, bytes) else str(host)

    async def connect_tcp(self, host, port, timeout=None, local_address=None, socket_options=None):
        name = self._host_text(host).casefold().rstrip(".")
        address = self.address_map.get(name)
        if not address:
            raise httpcore.ConnectError("unvalidated destination")
        return await self.backend.connect_tcp(
            address,
            port,
            timeout=timeout,
            local_address=local_address,
            socket_options=socket_options,
        )

    async def connect_unix_socket(self, path, timeout=None, socket_options=None):
        raise httpcore.ConnectError("unix sockets are disabled")

    async def sleep(self, seconds: float) -> None:
        await self.backend.sleep(seconds)


class _PinnedHTTPTransport(httpx.AsyncHTTPTransport):
    def __init__(self, address_map: dict[str, str]):
        # Use httpcore's explicit network backend to pin DNS to the validated
        # public address. The request URL remains the original hostname, so
        # TLS verification and SNI still cover the certificate's real name.
        super().__init__(verify=True, trust_env=False, limits=httpx.Limits(max_connections=1, max_keepalive_connections=0))
        self._pool = httpcore.AsyncConnectionPool(
            ssl_context=ssl.create_default_context(),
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

    user_agent = "LeadMapBot/1.0 (+https://leadmap.example/website-audits)"

    def __init__(self, *, resolver=None, transport: httpx.AsyncBaseTransport | None = None):
        self._resolver = resolver
        self._address_map: dict[str, str] = {}
        if transport is None:
            transport = _PinnedHTTPTransport(self._address_map)
        self._client = httpx.AsyncClient(
            transport=transport,
            timeout=httpx.Timeout(settings.WEBSITE_REQUEST_TIMEOUT_SECONDS),
            headers={"User-Agent": self.user_agent, "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1", "Accept-Encoding": "identity"},
            trust_env=False,
            follow_redirects=False,
            limits=httpx.Limits(max_connections=1, max_keepalive_connections=0),
        )

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_exc):
        await self._client.aclose()

    async def _validated_host(self, url: str) -> tuple[str, int]:
        parsed = urlsplit(url)
        host = (parsed.hostname or "").casefold().rstrip(".")
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        addresses = await resolve_public_addresses(host, port, self._resolver)
        self._address_map[host] = addresses[0]
        return host, port

    async def _read_robots(self, url: str) -> tuple[bool, list[str], int]:
        parsed = urlsplit(url)
        robots_url = urlunsplit((parsed.scheme, parsed.netloc, "/robots.txt", "", ""))
        await self._validated_host(robots_url)
        await _wait_host_rate_limit(parsed.hostname or "")
        try:
            status, headers, body = await self._get_bounded(robots_url, settings.WEBSITE_MAX_ROBOTS_BYTES)
        except httpx.TimeoutException as exc:
            raise WebsiteInspectionError("request_timeout") from exc
        except httpx.ConnectError as exc:
            raise WebsiteInspectionError(_connect_error_code(exc)) from exc
        except httpx.RequestError as exc:
            raise WebsiteInspectionError("connection_failure") from exc
        if status == 404:
            return True, [], 0
        if status != 200:
            raise WebsiteInspectionError("robots_disallowed", robots_status=status)
        if headers.get("content-encoding", "identity").lower() not in {"", "identity"}:
            raise WebsiteInspectionError("unsupported_content_encoding", robots_status=status)
        lines = body.decode("utf-8", errors="replace").splitlines()
        parser = RobotFileParser()
        parser.parse(lines)
        sitemaps = [line.split(":", 1)[1].strip() for line in lines if line.strip().casefold().startswith("sitemap:") and ":" in line]
        return parser.can_fetch(self.user_agent, url), sitemaps[:10], len(body)

    async def _get_bounded(self, url: str, byte_limit: int) -> tuple[int, dict[str, str], bytes]:
        async with self._client.stream("GET", url) as response:
            headers = {key.casefold(): value for key, value in response.headers.items()}
            declared = headers.get("content-length", "")
            if declared.isdigit() and int(declared) > byte_limit:
                raise WebsiteInspectionError("response_too_large", http_status=response.status_code, declared_bytes=int(declared))
            # MockTransport responses built with `content=` are already buffered
            # by httpx. Production transports remain streamed below; this branch
            # keeps deterministic fixtures subject to the exact same byte cap.
            if response.is_stream_consumed:
                body = response.content
                if len(body) > byte_limit:
                    raise WebsiteInspectionError("response_too_large", http_status=response.status_code, downloaded_bytes=len(body))
                return response.status_code, headers, body
            body = bytearray()
            async for chunk in response.aiter_raw():
                body.extend(chunk)
                if len(body) > byte_limit:
                    raise WebsiteInspectionError("response_too_large", http_status=response.status_code, downloaded_bytes=len(body))
            return response.status_code, headers, bytes(body)

    async def fetch(self, initial_url: str, *, max_bytes: int | None = None) -> FetchResult:
        url = normalize_http_url(initial_url)
        requested_url = url
        redirects: list[dict[str, object]] = []
        robots_response_bytes = 0
        acquired = _HTTP_SLOTS.acquire(blocking=False)
        if not acquired:
            raise WebsiteInspectionError("inspection_capacity")
        try:
            for redirect_count in range(settings.WEBSITE_MAX_REDIRECTS + 1):
                url = normalize_http_url(url)
                host, _port = await self._validated_host(url)
                robots_allowed, sitemaps, robots_response_bytes = await self._read_robots(url)
                if not robots_allowed:
                    raise WebsiteInspectionError("robots_disallowed")
                # Resolve and pin again immediately before the target request;
                # the transport never performs a second DNS lookup.
                host, _port = await self._validated_host(url)
                await _wait_host_rate_limit(host)
                response_started = time.monotonic()
                try:
                    byte_limit = max_bytes if max_bytes is not None else settings.WEBSITE_MAX_RESPONSE_BYTES
                    status_code, headers, body = await self._get_bounded(url, byte_limit)
                except httpx.TimeoutException as exc:
                    raise WebsiteInspectionError("request_timeout") from exc
                except httpx.ConnectError as exc:
                    raise WebsiteInspectionError(_connect_error_code(exc)) from exc
                except httpx.RequestError as exc:
                    raise WebsiteInspectionError("connection_failure") from exc
                if status_code in REDIRECT_CODES:
                    location = headers.get("location")
                    if not location or redirect_count >= settings.WEBSITE_MAX_REDIRECTS:
                        raise WebsiteInspectionError("redirect_limit", http_status=status_code, redirect_count=len(redirects))
                    try:
                        destination = normalize_http_url(urljoin(url, location))
                    except WebsiteInspectionError as exc:
                        raise WebsiteInspectionError(exc.code, http_status=status_code, redirect_count=len(redirects)) from exc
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
                if status_code in {401, 403, 429}:
                    raise WebsiteInspectionError("access_blocked", http_status=status_code, redirect_count=len(redirects))
                if status_code >= 500:
                    raise WebsiteInspectionError("server_error", http_status=status_code, redirect_count=len(redirects))
                if status_code < 200 or status_code >= 300:
                    raise WebsiteInspectionError("http_error", http_status=status_code, redirect_count=len(redirects))
                content_type = headers.get("content-type", "").split(";", 1)[0].strip().lower()
                if content_type not in {"text/html", "application/xhtml+xml"}:
                    raise WebsiteInspectionError("unsupported_content_type", http_status=status_code, content_type=content_type)
                if headers.get("content-encoding", "identity").lower() not in {"", "identity"}:
                    raise WebsiteInspectionError("unsupported_content_encoding", http_status=status_code, content_type=content_type)
                elapsed_ms = round((time.monotonic() - response_started) * 1000)
                return FetchResult(
                    requested_url=requested_url,
                    final_url=url,
                    status_code=status_code,
                    redirect_count=len(redirects),
                    content_type=content_type,
                    elapsed_ms=elapsed_ms,
                    body=body,
                    tls_verified=urlsplit(url).scheme == "https",
                    robots_response_bytes=robots_response_bytes,
                    redirects=tuple(redirects),
                    sitemap_refs=tuple(sitemaps),
                )
            raise WebsiteInspectionError("redirect_limit")
        finally:
            _HTTP_SLOTS.release()


def _connect_error_code(exc: BaseException) -> str:
    text = str(exc).casefold()
    if "certificate" in text or "ssl" in text or "tls" in text:
        return "certificate_error"
    if "unvalidated destination" in text:
        return "restricted_host"
    return "connection_failure"


def same_site_candidate(url: str, root_url: str) -> bool:
    try:
        candidate_host = (urlsplit(normalize_http_url(url)).hostname or "").casefold().removeprefix("www.")
        root_host = (urlsplit(normalize_http_url(root_url)).hostname or "").casefold().removeprefix("www.")
        return candidate_host == root_host
    except WebsiteInspectionError:
        return False
