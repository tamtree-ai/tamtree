"""2.9.0 (Step Workbench 1.4/1.5): building the "Sent" record and dry-running.

A node that calls something outside Tamtree reports what it sent with
`ctx.report_sent`, and when `ctx.dry_run()` is true builds the same request and
skips the call. These helpers do both for the commonest case, an HTTP call:

    sent = SentLog()
    for item in ctx.input_items() or [Item()]:
        response = await send_or_dry_run(ctx, sent, "POST", url, headers=…, json=…)
        if response is None:  # a dry run: nothing went out
            outputs.append(Item.model_validate({"json": dry_run_json(headers={}, body=None)}))
            continue
        …
    sent.report(ctx)

The record is built from the request exactly as it would go out (URL with its
query, headers, encoded body), with no network involved. Redaction is the
platform's: the engine replaces credential values and secret-shaped keys
before the record is stored, so a node reports what it sent, unedited.
"""

from __future__ import annotations

import json as jsonlib
from typing import TYPE_CHECKING, Any

import httpx

if TYPE_CHECKING:
    from tamtree_plugin_sdk.context import ExecutionContext

__all__ = ["SentLog", "dry_run_json", "http_sent", "send_or_dry_run"]

#: Headers httpx adds on its own that say nothing the reader needs.
_NOISE_HEADERS = frozenset({"host", "content-length"})


def http_sent(
    method: str,
    url: str | httpx.URL,
    *,
    headers: dict[str, str] | None = None,
    params: Any = None,
    json: Any = None,
    content: bytes | str | None = None,
) -> dict[str, Any]:
    """The Sent record of one HTTP request, built the way httpx would send it."""
    request = httpx.Request(
        method.upper(),
        url,
        headers=headers,
        params=params,
        json=json,
        content=content,
    )
    raw = request.content
    body: Any = None
    if raw:
        content_type = request.headers.get("content-type", "")
        if "json" in content_type:
            try:
                body = jsonlib.loads(raw)
            except ValueError:
                body = raw.decode("utf-8", errors="replace")
        else:
            try:
                body = raw.decode("utf-8")
            except UnicodeDecodeError:
                body = f"<{len(raw)} bytes of {content_type or 'binary data'}>"
    return {
        "kind": "http",
        "method": request.method,
        "url": str(request.url.copy_with(query=None)),
        "query": dict(request.url.params.multi_items()),
        "headers": {
            key: value
            for key, value in request.headers.items()
            if key.lower() not in _NOISE_HEADERS
        },
        "body": body,
    }


class SentLog:
    """The Sent records of one step: one per call, reported once at the end."""

    def __init__(self) -> None:
        self.records: list[dict[str, Any]] = []

    def add(self, record: dict[str, Any]) -> None:
        self.records.append(record)

    def report(self, ctx: ExecutionContext) -> None:
        """One call reports its record; several report `{"kind", "calls"}`."""
        if not self.records:
            return
        if len(self.records) == 1:
            ctx.report_sent(self.records[0])
        else:
            ctx.report_sent({"kind": self.records[0].get("kind", "http"), "calls": self.records})


async def send_or_dry_run(
    ctx: ExecutionContext,
    sent: SentLog,
    method: str,
    url: str | httpx.URL,
    **kwargs: Any,
) -> httpx.Response | None:
    """Record the request; send it unless this is a dry run (then `None`)."""
    sent.add(
        http_sent(
            method,
            url,
            headers=kwargs.get("headers"),
            params=kwargs.get("params"),
            json=kwargs.get("json"),
            content=kwargs.get("content"),
        )
    )
    if ctx.dry_run():
        return None
    return await ctx.http().request(method, url, **kwargs)


def dry_run_json(**fields: Any) -> dict[str, Any]:
    """A dry-run output item's json: the declared shape, `status: "dry_run"`,
    with the fields only a real send can fill set to what the caller passes
    (normally `None`)."""
    return {"status": "dry_run", **fields}
