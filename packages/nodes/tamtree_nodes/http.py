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
(SEC-C1/C2) — no second client, no second cap."""

from typing import Any, ClassVar

from tamtree_sdk import ExecutionContext, Item, NodeManifest

from tamtree_nodes.utility import _manifest

__all__ = ["HttpRequestNode"]

_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD")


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
        for item in items:
            url = ctx.param("url", item=item)
            if not isinstance(url, str) or not url:
                raise ValueError("'url' must resolve to a non-empty string")
            method = str(ctx.param("method", item=item) or "GET").upper()
            if method not in _METHODS:
                raise ValueError(f"unsupported HTTP method {method!r}")
            headers = dict(ctx.param("headers", item=item) or {})
            query = ctx.param("query", item=item) or {}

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
