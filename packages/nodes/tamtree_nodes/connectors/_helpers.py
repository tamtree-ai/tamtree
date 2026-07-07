"""Shared helpers for P5.6 launch connectors."""

from __future__ import annotations

from typing import Any

from tamtree_sdk import ExecutionContext, Item, NodeManifest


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
