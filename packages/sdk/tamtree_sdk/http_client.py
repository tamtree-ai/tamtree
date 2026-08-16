"""SEC-C1/C2 — `SafeHttpClient`: the only approved path to user-supplied URLs.

Every node reaches the network through `ctx.http()` (§17.3), so this client
carries SSRF policy everywhere: scheme allowlist, DNS resolution pinning,
private-range denial, per-hop redirect re-validation, egress allowlists on
resolved hosts, timeout and streamed response-size caps.
"""

from __future__ import annotations

import asyncio
import base64
import ipaddress
import socket
from typing import Any
from urllib.parse import urlparse, urlunparse

import httpx

__all__ = [
    "EgressPolicyError",
    "ResponseTooLargeError",
    "SafeHttpClient",
    "check_egress_host",
    "credential_auth_headers",
]


#: Built-in type names whose spelling differs from their `auth_kind`, for the
#: legacy callers that pass a literal type name and no `auth_kind`.
_AUTH_KIND_BY_BUILTIN_TYPE = {"basic_auth": "basic"}


def credential_auth_headers(
    type_: str, data: dict[str, str], *, auth_kind: str | None = None
) -> dict[str, str]:
    """The outbound HTTP auth header(s) a credential contributes to a request.
    Empty for a public/unknown credential or an OAuth credential that has not
    completed its flow yet (no access token). Single source of truth for auth
    headers across `test_connection`, the MCP client, connectors, and the
    polling-trigger fetch.

    `auth_kind` comes from the credential's merged spec and is what decides the
    shape of the header; `type_` is only the fallback for callers that pass a
    literal built-in name. A contributed type (`linkedin_api`, `google_api`, a
    future HubSpot) has `auth_kind="oauth2"` with a name of its own, so keying
    on the name alone silently returns `{}` — the credential connects, shows
    Connected, and every call it authenticates goes out bare.
    """
    # The two vocabularies are not identical: `auth_kind` is
    # `api_key | basic | bearer | oauth2` (CredentialFieldSpec, §7) while the
    # built-in *type name* for basic is `basic_auth`. Normalise onto auth_kind.
    kind = auth_kind or _AUTH_KIND_BY_BUILTIN_TYPE.get(type_, type_)
    if kind == "bearer":
        token = data.get("token", "").strip()
        return {"Authorization": f"Bearer {token}"} if token else {}
    if kind == "basic":
        username = data.get("username", "")
        password = data.get("password", "")
        if not (username or password):
            return {}
        raw = f"{username}:{password}".encode()
        return {"Authorization": f"Basic {base64.b64encode(raw).decode()}"}
    if kind == "api_key":
        # Guarded because `auth_kind="api_key"` is broader than the `api_key`
        # type itself — `aws_s3` and `aws_sigv4` share the kind but carry no
        # `api_key` field (they sign elsewhere). Emitting `Authorization: ""`
        # for them would be worse than emitting nothing.
        key = data.get("api_key", "").strip()
        if not key:
            return {}
        header = data.get("header_name") or "Authorization"
        return {header: key}
    if kind == "oauth2":
        token = data.get("access_token", "").strip()
        return {"Authorization": f"Bearer {token}"} if token else {}
    return {}


_DEFAULT_TIMEOUT = 30.0
_DEFAULT_MAX_BYTES = 25 * 1024 * 1024
_MAX_REDIRECTS = 5
_ALLOWED_SCHEMES = frozenset({"http", "https"})


class EgressPolicyError(ValueError):
    """Raised when a URL fails SSRF or egress-allowlist checks."""


class ResponseTooLargeError(ValueError):
    """Raised when a response exceeds the configured size cap."""


def _host_allowed(host: str, allowlist: list[str]) -> bool:
    if not allowlist:
        return True
    host_lower = host.lower().rstrip(".")
    for entry in allowlist:
        suffix = entry.lower().removeprefix("https://").removeprefix("http://").rstrip("/")
        if host_lower == suffix or host_lower.endswith(f".{suffix}"):
            return True
    return False


def _ip_blocked(
    addr: ipaddress.IPv4Address | ipaddress.IPv6Address, *, block_private: bool
) -> bool:
    if not block_private:
        return False
    if addr.is_loopback or addr.is_private or addr.is_link_local:
        return True
    if addr.is_multicast or addr.is_unspecified or addr.is_reserved:
        return True
    if isinstance(addr, ipaddress.IPv4Address) and addr in ipaddress.ip_network("100.64.0.0/10"):
        return True
    return isinstance(addr, ipaddress.IPv6Address) and addr in ipaddress.ip_network("fc00::/7")


async def _resolve_host(host: str, port: int) -> list[tuple[socket.AddressFamily, str]]:
    loop = asyncio.get_running_loop()
    try:
        infos = await loop.getaddrinfo(host, port, type=socket.SOCK_STREAM)
    except socket.gaierror as error:
        # A host that does not resolve raises `gaierror` (an OSError) here rather
        # than returning an empty list — so this, not the `if not infos` guard
        # below, is the real "unresolvable host" path. Convert it to the module's
        # one egress-failure type so every caller sees `EgressPolicyError`
        # (a ValueError) instead of a raw OSError escaping the fail-soft path.
        raise EgressPolicyError(f"could not resolve host {host!r}") from error
    if not infos:
        raise EgressPolicyError(f"could not resolve host {host!r}")
    return [(info[0], info[4][0]) for info in infos]


def _check_resolved(
    host: str, addresses: list[tuple[socket.AddressFamily, str]], *, block_private: bool
) -> str:
    for _, ip_str in addresses:
        addr = ipaddress.ip_address(ip_str)
        if _ip_blocked(addr, block_private=block_private):
            raise EgressPolicyError(f"egress to {host!r} ({ip_str}) is blocked")
    return addresses[0][1]


async def check_egress_host(
    host: str,
    port: int = 443,
    *,
    block_private: bool = True,
    egress_allowlist: list[str] | None = None,
) -> None:
    """Apply the SEC-C1/C2 egress policy to a bare hostname (SSRF guard for
    non-HTTP connectors like S3 and Postgres, which never touch ``ctx.http()``).

    Resolves ``host`` and rejects private/loopback/link-local/metadata ranges
    unless ``block_private`` is False, and enforces ``egress_allowlist`` — the
    same checks ``SafeHttpClient`` runs on a URL, so there is one egress policy.
    Raises ``EgressPolicyError`` when the host is disallowed.
    """
    if not host:
        raise EgressPolicyError("host must not be empty")
    if not _host_allowed(host, list(egress_allowlist or [])):
        raise EgressPolicyError(f"host {host!r} is not on the egress allowlist")
    addresses = await _resolve_host(host, port)
    _check_resolved(host, addresses, block_private=block_private)


async def _read_bounded(response: httpx.Response, max_bytes: int) -> bytes:
    chunks: list[bytes] = []
    total = 0
    async for chunk in response.aiter_bytes():
        total += len(chunk)
        if total > max_bytes:
            await response.aclose()
            raise ResponseTooLargeError(f"response exceeded max size of {max_bytes} bytes")
        chunks.append(chunk)
    return b"".join(chunks)


class SafeHttpClient:
    """Egress-policy-aware async HTTP client (SEC-C1/C2).

    Implements the ``httpx.AsyncClient`` surface used by nodes. Each ``request``
    returns a fully-buffered ``httpx.Response`` (size-capped while streaming).
    """

    def __init__(
        self,
        *,
        block_private: bool = True,
        egress_allowlist: list[str] | None = None,
        timeout: float = _DEFAULT_TIMEOUT,
        max_response_bytes: int = _DEFAULT_MAX_BYTES,
    ) -> None:
        self._block_private = block_private
        self._allowlist = list(egress_allowlist or [])
        self._timeout = timeout
        self._max_bytes = max_response_bytes
        self._client = httpx.AsyncClient(timeout=timeout, follow_redirects=False)

    async def aclose(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> SafeHttpClient:
        return self

    async def __aexit__(self, *args: object) -> None:
        await self.aclose()

    async def request(self, method: str, url: str | httpx.URL, **kwargs: Any) -> httpx.Response:
        current = httpx.URL(str(url))
        for hop in range(_MAX_REDIRECTS + 1):
            pinned = await self._pin_request(method, current, **kwargs)
            stream_response = await self._client.send(pinned, stream=True)
            redirect_codes = (301, 302, 303, 307, 308)
            if stream_response.status_code not in redirect_codes or hop == _MAX_REDIRECTS:
                body = await _read_bounded(stream_response, self._max_bytes)
                return httpx.Response(
                    status_code=stream_response.status_code,
                    headers=stream_response.headers,
                    content=body,
                    request=pinned,
                )
            location = stream_response.headers.get("location")
            await stream_response.aclose()
            if not location:
                raise EgressPolicyError("redirect response missing Location header")
            current = pinned.url.join(location)
            method = "GET" if stream_response.status_code in (301, 302, 303) else method
        raise EgressPolicyError(f"too many redirects (max {_MAX_REDIRECTS})")

    async def get(self, url: str | httpx.URL, **kwargs: Any) -> httpx.Response:
        return await self.request("GET", url, **kwargs)

    async def post(self, url: str | httpx.URL, **kwargs: Any) -> httpx.Response:
        return await self.request("POST", url, **kwargs)

    async def put(self, url: str | httpx.URL, **kwargs: Any) -> httpx.Response:
        return await self.request("PUT", url, **kwargs)

    async def patch(self, url: str | httpx.URL, **kwargs: Any) -> httpx.Response:
        return await self.request("PATCH", url, **kwargs)

    async def delete(self, url: str | httpx.URL, **kwargs: Any) -> httpx.Response:
        return await self.request("DELETE", url, **kwargs)

    async def head(self, url: str | httpx.URL, **kwargs: Any) -> httpx.Response:
        return await self.request("HEAD", url, **kwargs)

    async def _pin_request(self, method: str, url: httpx.URL, **kwargs: Any) -> httpx.Request:
        parsed = urlparse(str(url))
        if parsed.scheme not in _ALLOWED_SCHEMES:
            raise EgressPolicyError(f"unsupported URL scheme {parsed.scheme!r}")
        host = parsed.hostname
        if not host:
            raise EgressPolicyError("URL must include a host")
        if not _host_allowed(host, self._allowlist):
            raise EgressPolicyError(f"host {host!r} is not on the egress allowlist")
        port = parsed.port or (443 if parsed.scheme == "https" else 80)
        addresses = await _resolve_host(host, port)
        pinned_ip = _check_resolved(host, addresses, block_private=self._block_private)
        pinned_netloc = f"[{pinned_ip}]:{port}" if ":" in pinned_ip else f"{pinned_ip}:{port}"
        pinned_url = urlunparse(parsed._replace(netloc=pinned_netloc))
        headers = dict(kwargs.pop("headers", {}) or {})
        headers.setdefault("Host", host)
        # The URL host is now the pinned IP so the TCP dial can't be re-targeted
        # by DNS rebinding, but TLS SNI and cert-hostname verification must still
        # use the real hostname — an IP literal suppresses SNI entirely (RFC 6066)
        # and SNI-strict servers then abort the handshake. `sni_hostname` drives
        # httpcore's `server_hostname`, fixing both without moving the dial off
        # the validated IP.
        extensions = dict(kwargs.pop("extensions", {}) or {})
        extensions.setdefault("sni_hostname", host)
        return httpx.Request(method, pinned_url, headers=headers, extensions=extensions, **kwargs)
