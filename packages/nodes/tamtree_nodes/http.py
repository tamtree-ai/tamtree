"""HTTP Request node (WS2). Reaches the network only through `ctx.http()`
(§17.3) so the SSRF/egress policy travels with the context — the node never
constructs its own client. Executes once per input item with per-item
parameter resolution (§6.6).

P14 Phase 2: the node moves binary both ways over that same seam. `Send file
from attachment` streams an input item's binary out as the request body (for
upload/generation APIs); `Response format = Binary file` stores the response
bytes via `ctx.put_binary` and emits a `BinaryRef` (both already
workspace-scoped post-T1), so a downstream `Save Asset` can persist a
generated file without the bytes ever entering Temporal history (§6.2). The
response size cap is the one `SafeHttpClient` already enforces while streaming
(SEC-C1/C2) — no second client, no second cap.

R1: `auth` binds a stored API-key credential (§7) instead of asking the author
to paste a key into `headers`. It exists *alongside* the headers param rather
than through it because expressions deliberately have no credential namespace —
params are persisted per run step, so a secret reachable from `{{ }}` would land
in run history."""

from typing import Any, ClassVar

from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest
from tamtree_plugin_sdk.http_client import credential_auth_headers

from tamtree_nodes.utility import _manifest

__all__ = ["HttpRequestNode"]

_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD")


_AUTH_MODES = ("none", "credential")


async def _credential_headers(ctx: ExecutionContext) -> dict[str, str]:
    """The auth header the step's bound API-key credential contributes.

    A missing binding or an empty key is an error for the reason `declarative.py`
    gives for its own refusal: an empty Authorization header produces an
    unauthenticated request the author believes is authenticated, and the 401
    that follows points at the wrong thing."""
    try:
        data = await ctx.credential("api_key")
    except KeyError as exc:
        raise ValueError(
            "'Authentication' is set to 'Use a saved API key', but no API key is "
            "attached to this step — attach one, or set Authentication back to 'None'"
        ) from exc
    headers = credential_auth_headers("api_key", data)
    if not any(value.strip() for value in headers.values()):
        raise ValueError(
            "the attached API key is empty — refusing to send an unauthenticated "
            "request this step declares as authenticated"
        )
    return headers


def _merge_auth(headers: dict[str, str], auth: dict[str, str]) -> None:
    """Add the credential's header, refusing a collision rather than picking a winner.

    Either winner is silent: the author reads their own `Authorization` in the
    editor while a different value goes out, or the key they attached never
    ships. Naming both sources once beats debugging that. Case-insensitive, like
    the `Content-Type` check on the send-binary path below."""
    for name, value in auth.items():
        collision = next((key for key in headers if key.lower() == name.lower()), None)
        if collision is not None:
            raise ValueError(
                f"header {collision!r} is set under 'Headers' and is also the header the "
                "attached API key uses — remove it from 'Headers', or set "
                "'Authentication' back to 'None'"
            )
        headers[name] = value


def _response_mime(response: Any) -> str:
    """The bare MIME type from a response's Content-Type (no parameters)."""
    raw = response.headers.get("content-type", "application/octet-stream")
    return raw.split(";", 1)[0].strip() or "application/octet-stream"


class HttpRequestNode:
    name: ClassVar[str] = "tamtree.http_request"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.http_request",
        display_name="HTTP Request",
        description="Calls a URL once per input item and outputs the response.",
        category="Flow",
        # §17.12 `declared`: what a later step can map from this one before it
        # has ever run. `body` is the endpoint's payload — untyped, because no
        # manifest can know it, and **optional**, because a binary-response run
        # emits the bytes as an attachment and no `body` at all. Declaring it
        # required would badge every binary run as drift.
        outputs=[
            {
                "name": "main",
                "output_schema": {
                    "type": "object",
                    "properties": {
                        "status": {"type": "integer", "examples": [200]},
                        "headers": {"type": "object"},
                        "body": {},
                    },
                    "required": ["status", "headers"],
                },
            }
        ],
        # Optional: a flow that calls a public URL needs no credential, and the
        # editor renders the slot from this declaration alone (ParamPanel).
        credentials=[{"type": "api_key", "required": False}],
        params=[
            {
                "name": "method",
                "label": "Method",
                "type": "options",
                "default": "GET",
                "options": [{"value": method, "label": method} for method in _METHODS],
            },
            {"name": "url", "label": "URL", "type": "string", "required": True},
            {"name": "query", "label": "Query parameters", "type": "json", "default": {}},
            {"name": "headers", "label": "Headers", "type": "json", "default": {}},
            {
                "name": "auth",
                "label": "Authentication",
                "type": "options",
                "default": "none",
                "options": [
                    {"value": "none", "label": "None"},
                    {"value": "credential", "label": "Use a saved API key"},
                ],
                "description": (
                    "Pick 'Use a saved API key' to attach a key from your saved "
                    "credentials instead of typing it into Headers. The key is never "
                    "stored in the flow and never appears in run history."
                ),
            },
            {"name": "body", "label": "JSON body", "type": "json", "default": None},
            {
                "name": "binary_property",
                "label": "Send file from attachment",
                "type": "string",
                "description": (
                    "Send an input item's binary attachment as the request body "
                    "(for upload/generation APIs). Overrides the JSON body when set."
                ),
            },
            {
                "name": "response_format",
                "label": "Response format",
                "type": "options",
                "default": "auto",
                "options": [
                    {"value": "auto", "label": "Automatic (JSON or text)"},
                    {"value": "binary", "label": "Binary file"},
                ],
            },
            {
                "name": "output_binary_property",
                "label": "Save file as",
                "type": "string",
                "default": "data",
                "description": "Attachment name to store the downloaded file under.",
                "display_options": {"show": {"response_format": ["binary"]}},
            },
        ],
    )

    async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]:
        items = ctx.input_items() or [Item()]
        client = ctx.http()
        outputs: list[Item] = []
        # Fetched at most once per step, not per item: the credential is bound to
        # the step, and each read writes a SEC-H1 decrypt-audit row.
        auth_headers: dict[str, str] | None = None
        for item in items:
            url = ctx.param("url", item=item)
            if not isinstance(url, str) or not url:
                raise ValueError("'url' must resolve to a non-empty string")
            method = str(ctx.param("method", item=item) or "GET").upper()
            if method not in _METHODS:
                raise ValueError(f"unsupported HTTP method {method!r}")
            headers = dict(ctx.param("headers", item=item) or {})
            query = ctx.param("query", item=item) or {}

            auth_mode = str(ctx.param("auth", item=item) or "none").lower()
            if auth_mode not in _AUTH_MODES:
                raise ValueError(f"unsupported authentication mode {auth_mode!r}")
            if auth_mode == "credential":
                if auth_headers is None:
                    auth_headers = await _credential_headers(ctx)
                _merge_auth(headers, auth_headers)

            # Egress: an input attachment becomes the raw request body (§Gap D
            # upload path). Its MIME rides Content-Type unless the caller set one.
            send_prop = ctx.param("binary_property", item=item)
            if send_prop:
                ref = (item.binary or {}).get(str(send_prop))
                if ref is None:
                    raise ValueError(f"no binary attachment {send_prop!r} on the input item")
                data = await ctx.get_binary(ref)
                if not any(key.lower() == "content-type" for key in headers):
                    headers["Content-Type"] = ref.mime_type
                response = await client.request(
                    method, url, headers=headers, params=query, content=data
                )
            else:
                body = ctx.param("body", item=item)
                response = await client.request(
                    method,
                    url,
                    headers=headers,
                    params=query,
                    json=body if body is not None else None,
                )

            # Ingress: store the response bytes and emit a ref, or parse as
            # before. The bytes are already size-capped by SafeHttpClient.
            if str(ctx.param("response_format", item=item) or "auto") == "binary":
                out_prop = str(ctx.param("output_binary_property", item=item) or "data")
                ref = await ctx.put_binary(response.content, _response_mime(response))
                outputs.append(
                    Item.model_validate(
                        {
                            "json": {
                                "status": response.status_code,
                                "headers": dict(response.headers),
                            },
                            "binary": {out_prop: ref},
                        }
                    )
                )
            else:
                content_type = response.headers.get("content-type", "")
                parsed: Any = response.json() if "json" in content_type else response.text
                outputs.append(
                    Item.model_validate(
                        {
                            "json": {
                                "status": response.status_code,
                                "headers": dict(response.headers),
                                "body": parsed,
                            }
                        }
                    )
                )
        return {"main": outputs}
