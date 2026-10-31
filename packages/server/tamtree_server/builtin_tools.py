"""Runtimes for the first-party built-in tools (crew-essentials CE5).

`web_fetch`, `http_request` and `current_datetime`, registered in
`native_runtimes` under the entrypoints `tamtree_ai.builtin_tools` names. What
the model is told about each lives there; this module is only what happens when
one is called.

Every request goes out through `SafeHttpClient` with the deployment's
private-range posture (`egress_block_private_effective`, the same one MCP and
knowledge ingestion use), so the scheme allowlist, DNS pinning, private-range
denial and per-hop redirect checks all apply. Bodies are read under a size cap,
and what reaches the model is cut to a length a context can hold, with
`truncated` saying so.

A refusal or a network failure is a failed `ToolResult` with a sentence the
model can act on, never an exception: a crashed tool call ends the turn, and a
model told "that host is blocked" can try another source.
"""

import contextlib
import json
import time
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

import httpx
from tamtree_plugin_sdk.http_client import (
    EgressPolicyError,
    ResponseTooLargeError,
    SafeHttpClient,
    request_bounded,
)
from tamtree_plugin_sdk.tools import BinaryPutter, ToolLimits, ToolResult, ToolSpec

__all__ = [
    "CURRENT_DATETIME",
    "HTTP_REQUEST",
    "WEB_FETCH",
    "CurrentDatetimeRuntime",
    "HttpRequestRuntime",
    "WebFetchRuntime",
]

WEB_FETCH = "builtin.web_fetch"
HTTP_REQUEST = "builtin.http_request"
CURRENT_DATETIME = "builtin.current_datetime"

#: What a fetch may download before it is refused outright.
FETCH_MAX_BYTES = 5 * 1024 * 1024
#: What `http_request` may download; an API response, not a document.
REQUEST_MAX_BYTES = 1024 * 1024
#: What reaches the model. Past this the text is cut and `truncated` is set;
#: the harness offloads a large result to the scratch filesystem anyway.
MAX_TEXT_CHARS = 40_000

_METHODS = frozenset({"GET", "HEAD", "POST", "PUT", "PATCH", "DELETE"})
_TEXT_MIMES = frozenset(
    {"application/json", "application/xml", "application/javascript", "application/x-ndjson"}
)
# Response headers worth showing the model; the rest (cookies, caching, CDN
# chatter) cost context and say nothing it can use.
_SHOWN_HEADERS = ("content-type", "content-length", "location", "retry-after", "etag")

ClientFactory = Callable[[float], SafeHttpClient]


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)


def _fail(error: str, start: float) -> ToolResult:
    return ToolResult(ok=False, output=None, error=error, duration_ms=_elapsed_ms(start))


def _cut(text: str) -> tuple[str, bool]:
    if len(text) <= MAX_TEXT_CHARS:
        return text, False
    return text[:MAX_TEXT_CHARS], True


def _mime(response: httpx.Response) -> str:
    return (response.headers.get("content-type") or "").split(";")[0].strip().lower()


def _network_error(url: str, error: Exception) -> str:
    """The sentence a model reads when a request did not complete."""
    if isinstance(error, EgressPolicyError):
        return f"Tamtree blocked the request to {url}: {error}."
    if isinstance(error, ResponseTooLargeError):
        return f"The response from {url} was too large to read ({error})."
    if isinstance(error, httpx.TimeoutException):
        return f"The request to {url} timed out."
    return f"The request to {url} failed: {error}."


class _HttpBuiltin:
    """What `web_fetch` and `http_request` share: one egress-policed client per
    call, built with the call's timeout."""

    def __init__(
        self, *, block_private: bool = True, client_factory: ClientFactory | None = None
    ) -> None:
        self._client_factory = client_factory or (
            lambda timeout: SafeHttpClient(block_private=block_private, timeout=timeout)
        )

    def _client(self, limits: ToolLimits) -> SafeHttpClient:
        return self._client_factory(float(limits.timeout_s))


class WebFetchRuntime(_HttpBuiltin):
    """`web_fetch(url)`: GET a page and return its readable text.

    HTML goes through the same block parser knowledge ingestion uses for a
    website crawl (`tamtree_nodes.chunking.parse_blocks`), so scripts and
    styles are dropped the same way and there is one extractor, not two."""

    name = WEB_FETCH

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        start = time.monotonic()
        url = str(input.get("url") or "").strip()
        if not url:
            return _fail("web_fetch needs a url.", start)
        try:
            async with self._client(limits) as client:
                response = await request_bounded(client, "GET", url, max_bytes=FETCH_MAX_BYTES)
        except Exception as error:  # surfaced to the model, never a crash
            return _fail(_network_error(url, error), start)

        from tamtree_nodes.chunking import extract_title, parse_blocks

        mime = _mime(response)
        if mime.startswith("text/") or mime in _TEXT_MIMES or mime.endswith("/pdf") or not mime:
            blocks = parse_blocks(response.content, mime or "text/plain")
            text, truncated = _cut("\n\n".join(block.text for block in blocks))
            title = extract_title(blocks, uri=url)
        else:
            text, truncated, title = "", False, ""
        output: dict[str, Any] = {
            # The address the model asked for, which is the one it can cite;
            # the request's own URL carries the pinned IP.
            "url": url,
            "status": response.status_code,
            "content_type": mime,
            "title": title,
            "text": text,
            "truncated": truncated,
        }
        if not text and mime and not mime.startswith("text/"):
            output["note"] = f"The page is {mime}, which web_fetch cannot read as text."
        return ToolResult(ok=True, output=output, error=None, duration_ms=_elapsed_ms(start))


class HttpRequestRuntime(_HttpBuiltin):
    """`http_request(method, url, headers?, json?, body?)`.

    Side-effecting, so on an untrusted channel it parks on approval unless the
    attachment is `allow_autonomous`, and a retry with the same idempotency
    key returns the first result (`CompositeToolRuntime`). It attaches no
    stored credential (D2). Redirects are returned, not followed: following
    one re-sends this call's headers and body to wherever the far side
    points."""

    name = HTTP_REQUEST

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        start = time.monotonic()
        method = str(input.get("method") or "GET").upper()
        url = str(input.get("url") or "").strip()
        if method not in _METHODS:
            return _fail(
                f"http_request does not send {method}; use one of {sorted(_METHODS)}.", start
            )
        if not url:
            return _fail("http_request needs a url.", start)
        raw_headers = input.get("headers")
        headers = (
            {str(key): str(value) for key, value in raw_headers.items()}
            if isinstance(raw_headers, dict)
            else {}
        )
        kwargs: dict[str, Any] = {"headers": headers}
        if input.get("json") is not None:
            kwargs["json"] = input["json"]
        elif input.get("body") is not None:
            kwargs["content"] = str(input["body"]).encode()
        try:
            async with self._client(limits) as client:
                response = await request_bounded(
                    client,
                    method,
                    url,
                    max_bytes=REQUEST_MAX_BYTES,
                    follow_redirects=False,
                    **kwargs,
                )
        except Exception as error:  # surfaced to the model, never a crash
            return _fail(_network_error(url, error), start)

        body, truncated = _cut(response.content.decode("utf-8", errors="replace"))
        output: dict[str, Any] = {
            "status": response.status_code,
            "headers": {
                name: response.headers[name] for name in _SHOWN_HEADERS if name in response.headers
            },
            "body": body,
            "truncated": truncated,
        }
        if _mime(response) == "application/json" and not truncated:
            with contextlib.suppress(ValueError):  # not JSON after all: `body` stands
                output["json"] = json.loads(body)
        return ToolResult(ok=True, output=output, error=None, duration_ms=_elapsed_ms(start))


class CurrentDatetimeRuntime:
    """`current_datetime(timezone?)`: the time now, in UTC or a named zone."""

    name = CURRENT_DATETIME

    def __init__(self, *, clock: Callable[[], datetime] | None = None) -> None:
        self._clock = clock or (lambda: datetime.now(UTC))

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        start = time.monotonic()
        zone_name = str(input.get("timezone") or "UTC").strip() or "UTC"
        try:
            zone = ZoneInfo(zone_name)
        except (ZoneInfoNotFoundError, ValueError):
            return _fail(
                f"{zone_name!r} is not an IANA timezone; try a name like Europe/London.", start
            )
        now = self._clock().astimezone(zone)
        output = {
            "iso": now.isoformat(timespec="seconds"),
            "timezone": zone_name,
            "date": now.date().isoformat(),
            "time": now.strftime("%H:%M:%S"),
            "weekday": now.strftime("%A"),
            "unix": int(now.timestamp()),
        }
        return ToolResult(ok=True, output=output, error=None, duration_ms=_elapsed_ms(start))
