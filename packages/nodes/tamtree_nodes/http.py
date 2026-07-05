"""HTTP Request node (WS2). Reaches the network only through `ctx.http()`
(§17.3) so the SSRF/egress policy travels with the context — the node never
constructs its own client. Executes once per input item with per-item
parameter resolution (§6.6)."""

from typing import Any, ClassVar

from tamtree_sdk import ExecutionContext, Item, NodeManifest

from tamtree_nodes.utility import _manifest

__all__ = ["HttpRequestNode"]

_METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE", "HEAD")


class HttpRequestNode:
    name: ClassVar[str] = "tamtree.http_request"
    manifest: ClassVar[NodeManifest] = _manifest(
        name="tamtree.http_request",
        display_name="HTTP Request",
        description="Calls a URL once per input item and outputs the response.",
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
            headers = ctx.param("headers", item=item) or {}
            query = ctx.param("query", item=item) or {}
            body = ctx.param("body", item=item)
            response = await client.request(
                method,
                url,
                headers=headers,
                params=query,
                json=body if body is not None else None,
            )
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
