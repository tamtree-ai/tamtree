"""P14 Phase 1 — asset library service layer (`assets` table + object bytes).

The connection-scoped core (`create_asset`/`get_asset`/`resolve_asset`/
`list_assets` + `AssetRecord`/`content_key`/`detect_kind`/`ASSET_KINDS`) now
lives in `tamtree_engine.assets` so the `Save/Load/List Asset` nodes'
`AssetStore` seam (engine role) and this `/api/assets` control plane (app role)
share one implementation. It is re-exported here so `assets_api` and its tests
keep importing from `tamtree_server.assets_service` unchanged.

Only `update_asset`/`delete_asset` stay server-side: the engine DB role has no
UPDATE/DELETE grant (migration 0042) and asset immutability means a node never
edits or removes a library row — mutation is the `/api/assets` control plane's
job alone.
"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import WorkspaceObjectStore
from tamtree_engine.assets import (
    _COLUMNS,
    ASSET_KINDS,
    AssetRecord,
    _row_to_record,
    content_key,
    create_asset,
    detect_kind,
    get_asset,
    list_assets,
    resolve_asset,
)

__all__ = [
    "ASSET_KINDS",
    "AssetRecord",
    "content_key",
    "create_asset",
    "delete_asset",
    "detect_kind",
    "get_asset",
    "list_assets",
    "resolve_asset",
    "update_asset",
]


async def update_asset(
    conn: AsyncConnection,
    workspace_id: str,
    asset_id: str,
    *,
    name: str | None = None,
    metadata: dict[str, Any] | None = None,
) -> AssetRecord | None:
    """Editable metadata only — the bytes are immutable (a revision is a new
    id). No-op fields are left untouched."""
    sets: list[str] = ["updated_at = now()"]
    params: dict[str, Any] = {"id": asset_id}
    if name is not None:
        sets.append("name = :name")
        params["name"] = name
    if metadata is not None:
        sets.append("metadata = CAST(:meta AS jsonb)")
        params["meta"] = json.dumps(metadata)
    row = (
        await conn.execute(
            text(f"UPDATE assets SET {', '.join(sets)} WHERE id = :id RETURNING {_COLUMNS}"),
            params,
        )
    ).first()
    return _row_to_record(row) if row is not None else None


async def delete_asset(
    conn: AsyncConnection,
    store: WorkspaceObjectStore,
    workspace_id: str,
    asset_id: str,
) -> bool:
    """Remove the row and the object subtree. Returns False when the id does
    not resolve in this workspace (RLS-scoped). The object is dropped after the
    row so a crash between the two leaves an orphan object (swept later), never
    a dangling row pointing at absent bytes."""
    record = await get_asset(conn, workspace_id, asset_id)
    if record is None:
        return False
    await conn.execute(text("DELETE FROM assets WHERE id = :id"), {"id": asset_id})
    await store.delete_prefix(record.storage_key)
    return True
