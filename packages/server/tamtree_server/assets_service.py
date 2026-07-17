"""P14 Phase 1 — asset library service layer (`assets` table + object bytes).

Shared by the `/api/assets` control plane (app role) and the `Save/Load/List
Asset` nodes' AssetStore seam (engine role): both call these connection-scoped
helpers so the write-time dedupe, immutability, and key discipline live in one
place. Bytes always move through a `WorkspaceObjectStore` (Phase 0), so a key
can never resolve outside the run/request workspace.

Storage layout: the `assets.storage_key` column holds the per-asset object
*prefix* `ws/{ws}/assets/{asset_id}`, and the bytes live one segment deeper at
`{storage_key}/content`. That keeps the DDL's `storage_key` value verbatim
while staying delete-correct on every backend: `delete_prefix` appends a path
separator on the file/S3 backends, so a leaf object at exactly `storage_key`
would never be reclaimed — a per-asset subtree is removed cleanly by one
`delete_prefix(storage_key)`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine import WorkspaceObjectStore
from tamtree_sdk.ids import uuid7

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

# Mirrors the migration 0042 CHECK constraint.
ASSET_KINDS = ("image", "video", "audio", "font", "logo", "banner", "other")

_COLUMNS = (
    "id, workspace_id, name, kind, mime_type, size_bytes, storage_key, "
    "metadata, collection_id, created_by_run_id, content_hash, created_at, updated_at"
)


@dataclass(frozen=True)
class AssetRecord:
    """One `assets` row as plain data (the engine never sees server types)."""

    id: str
    workspace_id: str
    name: str
    kind: str
    mime_type: str
    size_bytes: int
    storage_key: str
    metadata: dict[str, Any]
    collection_id: str | None
    created_by_run_id: str | None
    content_hash: str | None
    created_at: datetime
    updated_at: datetime

    @property
    def source(self) -> str:
        """Provenance is derived, not stored: an uploaded asset has no creating
        run, a generated one does (proposal §Phase 1)."""
        return "generated" if self.created_by_run_id else "uploaded"

    @property
    def content_storage_key(self) -> str:
        """The dereferenceable object key for the bytes (a `BinaryRef` uses
        this, not the row's `storage_key` prefix)."""
        return content_key(self.storage_key)


def content_key(storage_key: str) -> str:
    return f"{storage_key}/content"


def detect_kind(mime_type: str) -> str:
    """Auto-detect `kind` from a MIME type. `logo`/`banner` are semantic (not
    MIME-derivable), so auto-detect never yields them — a caller sets those
    explicitly; everything unrecognized is `other`."""
    top, _, sub = mime_type.lower().partition("/")
    if top in {"image", "video", "audio"}:
        return top
    if top == "font" or "font" in sub or sub in {"vnd.ms-fontobject"}:
        return "font"
    return "other"


def _row_to_record(row: Any) -> AssetRecord:
    metadata = row.metadata
    if isinstance(metadata, str):  # some drivers hand jsonb back as text
        metadata = json.loads(metadata)
    return AssetRecord(
        id=str(row.id),
        workspace_id=str(row.workspace_id),
        name=row.name,
        kind=row.kind,
        mime_type=row.mime_type,
        size_bytes=int(row.size_bytes),
        storage_key=row.storage_key,
        metadata=dict(metadata or {}),
        collection_id=str(row.collection_id) if row.collection_id else None,
        created_by_run_id=str(row.created_by_run_id) if row.created_by_run_id else None,
        content_hash=row.content_hash,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


async def create_asset(
    conn: AsyncConnection,
    store: WorkspaceObjectStore,
    workspace_id: str,
    *,
    data: bytes,
    name: str,
    kind: str,
    mime_type: str,
    metadata: dict[str, Any] | None = None,
    created_by_run_id: str | None = None,
    dedupe: bool = True,
) -> AssetRecord:
    """Persist bytes + row, immutably. When `dedupe` (the default), a prior
    asset in this workspace with the same `content_hash` is returned as-is
    instead of storing a duplicate object/row (generation retries produce
    identical bytes). Pass `dedupe=False` to force a fresh id for identical
    bytes (explicit override).

    The store must already be a `WorkspaceObjectStore` bound to `workspace_id`
    — the key it writes is validated against the tenant before any backend
    call (Phase 0)."""
    if kind not in ASSET_KINDS:
        raise ValueError(f"unknown asset kind {kind!r}")
    content_hash = hashlib.sha256(data).hexdigest()

    if dedupe:
        existing = (
            await conn.execute(
                text(
                    f"SELECT {_COLUMNS} FROM assets "
                    "WHERE workspace_id = :ws AND content_hash = :hash "
                    "ORDER BY created_at ASC LIMIT 1"
                ),
                {"ws": workspace_id, "hash": content_hash},
            )
        ).first()
        if existing is not None:
            return _row_to_record(existing)

    asset_id = str(uuid7())
    storage_key = f"ws/{workspace_id}/assets/{asset_id}"
    await store.put_bytes(content_key(storage_key), data)

    row = (
        await conn.execute(
            text(
                "INSERT INTO assets "
                "(id, workspace_id, name, kind, mime_type, size_bytes, storage_key, "
                " metadata, created_by_run_id, content_hash) "
                "VALUES (:id, :ws, :name, :kind, :mime, :size, :key, "
                " CAST(:meta AS jsonb), :run, :hash) "
                f"RETURNING {_COLUMNS}"
            ),
            {
                "id": asset_id,
                "ws": workspace_id,
                "name": name,
                "kind": kind,
                "mime": mime_type,
                "size": len(data),
                "key": storage_key,
                "meta": json.dumps(metadata or {}),
                "run": created_by_run_id,
                "hash": content_hash,
            },
        )
    ).one()
    return _row_to_record(row)


async def get_asset(conn: AsyncConnection, workspace_id: str, asset_id: str) -> AssetRecord | None:
    row = (
        await conn.execute(
            text(f"SELECT {_COLUMNS} FROM assets WHERE id = :id"),
            {"id": asset_id},
        )
    ).first()
    return _row_to_record(row) if row is not None else None


async def resolve_asset(
    conn: AsyncConnection,
    workspace_id: str,
    *,
    asset_id: str | None = None,
    name: str | None = None,
) -> AssetRecord | None:
    """`Load Asset` lookup: by id, else by exact name (the most recent, so a
    `metadata.supersedes` revision chain resolves to the latest)."""
    if asset_id:
        return await get_asset(conn, workspace_id, asset_id)
    if name:
        row = (
            await conn.execute(
                text(
                    f"SELECT {_COLUMNS} FROM assets WHERE name = :name "
                    "ORDER BY created_at DESC LIMIT 1"
                ),
                {"name": name},
            )
        ).first()
        return _row_to_record(row) if row is not None else None
    return None


async def list_assets(
    conn: AsyncConnection,
    workspace_id: str,
    *,
    kind: str | None = None,
    source: str | None = None,
    tags: Sequence[str] | None = None,
    name_query: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    limit: int = 100,
    offset: int = 0,
) -> list[AssetRecord]:
    """List with the Phase 1 filters. `source` is derived from
    `created_by_run_id` null-ness (uploaded vs generated); `tags` match
    `metadata.tags` containment (all supplied tags must be present)."""
    clauses: list[str] = []
    params: dict[str, Any] = {"limit": limit, "offset": offset}
    if kind:
        clauses.append("kind = :kind")
        params["kind"] = kind
    if source == "uploaded":
        clauses.append("created_by_run_id IS NULL")
    elif source == "generated":
        clauses.append("created_by_run_id IS NOT NULL")
    if tags:
        clauses.append("metadata -> 'tags' @> CAST(:tags AS jsonb)")
        params["tags"] = json.dumps(list(tags))
    if name_query:
        clauses.append("name ILIKE :name_query")
        params["name_query"] = f"%{name_query}%"
    if created_after:
        clauses.append("created_at >= :created_after")
        params["created_after"] = created_after
    if created_before:
        clauses.append("created_at <= :created_before")
        params["created_before"] = created_before
    where = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    rows = (
        await conn.execute(
            text(
                f"SELECT {_COLUMNS} FROM assets {where} "
                "ORDER BY created_at DESC LIMIT :limit OFFSET :offset"
            ),
            params,
        )
    ).all()
    return [_row_to_record(row) for row in rows]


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
