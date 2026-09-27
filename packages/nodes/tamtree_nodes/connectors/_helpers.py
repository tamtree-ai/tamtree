"""Shared helpers for P5.6 launch connectors."""

from __future__ import annotations

from typing import Any, Final

from tamtree_plugin_sdk import ExecutionContext, Item, NodeManifest


def connector_manifest(**overrides: Any) -> NodeManifest:
    base: dict[str, Any] = {
        "display_name": "",
        "description": "",
        "category": "Connectors",
        "kind": "action",
        "inputs": [{"name": "main"}],
        "outputs": [{"name": "main"}],
        "params": [],
        "credentials": [],
    }
    return NodeManifest.model_validate(base | overrides)


#: What every connector below emits (§17.12 `declared` provenance): the shape
#: `response_item` writes, declared right beside it so the two cannot drift
#: apart quietly. `body` is the vendor's payload and is deliberately untyped —
#: "we know there is one, we do not know its shape" is the honest statement,
#: and it still gets the author a `body` field to map before anything runs.
#:
#: Not folded into `connector_manifest`'s defaults on purpose: the same factory
#: builds the S3 and Postgres nodes, which emit something else entirely, and a
#: default here would declare a shape they do not produce — the exact silent
#: lie the contract pipeline exists to prevent. Each response-shaped connector
#: opts in by passing `outputs=[response_port()]`.
RESPONSE_SCHEMA: Final[dict[str, Any]] = {
    "type": "object",
    "properties": {
        "status": {"type": "integer", "examples": [200]},
        "headers": {"type": "object"},
        "body": {},
    },
    "required": ["status", "headers", "body"],
}


def response_port(name: str = "main") -> dict[str, Any]:
    """The main output port of a connector that emits `response_item`."""
    return {"name": name, "output_schema": RESPONSE_SCHEMA}


def response_item(*, status: int, body: Any, headers: dict[str, str] | None = None) -> Item:
    return Item.model_validate(
        {
            "json": {
                "status": status,
                "headers": headers or {},
                "body": body,
            }
        }
    )


async def bearer_token(ctx: ExecutionContext, credential_type: str, *, field: str = "token") -> str:
    cred = await ctx.credential(credential_type)
    token = cred.get(field) or cred.get("access_token") or cred.get("api_key")
    if not token:
        raise ValueError(f"credential {credential_type!r} is missing {field!r}")
    return str(token)
