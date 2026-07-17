"""P14 Phase 1 — Asset Library core (the `assets` table) + the node-facing
`DbAssetStore`.

Lives in the engine (not the server) so both the `/api/assets` control plane
(app role) and the `Save/Load/List Asset` nodes' `AssetStore` seam (engine
role, via `ctx.assets`) share one implementation of the write-time dedupe,
immutability, and key discipline. Server → engine imports are allowed, so
`tamtree_server.assets_service` re-exports these; nodes reach them only
through the SDK `AssetStore` Protocol (nodes never import the engine).

`update_asset`/`delete_asset` stay server-side: the engine DB role is granted
INSERT + SELECT only (migration 0042), and asset immutability means a node
never edits or removes a library row.

Storage layout: `assets.storage_key` holds the per-asset object *prefix*
`ws/{ws}/assets/{asset_id}`; the bytes live one segment deeper at
`{storage_key}/content` (`content_key`). That keeps the DDL's `storage_key`
verbatim while staying delete-correct on every backend — a leaf object at
exactly `storage_key` would survive `delete_prefix`, but a per-asset subtree
is reclaimed cleanly by one `delete_prefix(storage_key)`.
"""

from __future__ import annotations

import hashlib
import json
from collections.abc import Callable, Sequence
from contextlib import AbstractAsyncContextManager
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_sdk.assets import AssetInfo, AssetSource
from tamtree_sdk.ids import uuid7
from tamtree_sdk.items import BinaryRef

from tamtree_engine.stores import WorkspaceObjectStore

__all__ = [
    "ASSET_KINDS",
    "AssetRecord",
    "AssetTxFactory",
    "DbAssetStore",
    "content_key",
    "create_asset",
    "detect_kind",
    "get_asset",
    "list_assets",
    "resolve_asset",
]

# Mirrors the migration 0042 CHECK constraint.
ASSET_KINDS = ("image", "video", "audio", "font", "logo", "banner", "other")

_COLUMNS = (
    "id, workspace_id, name, kind, mime_type, size_bytes, storage_key, "
    "metadata, collection_id, created_by_run_id, content_hash, created_at, updated_at"
)

# A worker-boot seam: opens a transaction bound to the engine DB role (RLS
# `app.workspace_id` is set *inside* it by `DbAssetStore`). `AsyncEngine.begin`
# satisfies it, so the server threads the DB handle by passing `db_engine.begin`.
AssetTxFactory = Callable[[], AbstractAsyncContextManager[AsyncConnection]]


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


def _to_info(record: AssetRecord) -> AssetInfo:
    return AssetInfo(
        id=record.id,
        workspace_id=record.workspace_id,
        name=record.name,
        kind=record.kind,
        mime_type=record.mime_type,
        size_bytes=record.size_bytes,
        storage_key=record.storage_key,
        content_hash=record.content_hash,
        created_by_run_id=record.created_by_run_id,
        created_at=record.created_at,
        updated_at=record.updated_at,
        metadata=record.metadata,
        collection_id=record.collection_id,
    )


class DbAssetStore:
    """The SDK `AssetStore` (§17.3) backed by the `assets` table — what
    `ctx.assets` hands a node. Bound to one workspace (and, for `save`, one
    run): every operation opens a transaction and sets the RLS
    `app.workspace_id` before touching the table, so a node can never read or
    write another workspace's library (`resolve`/`list` by name never filter
    `workspace_id` explicitly — they lean on RLS, so the `set_config`
    discipline is load-bearing).

    Bytes always move through a `WorkspaceObjectStore` bound to the same
    workspace (Phase 0), so a forged key can never dereference outside the
    tenant."""

    def __init__(
        self,
        *,
        connect: AssetTxFactory,
        object_store: WorkspaceObjectStore,
        workspace_id: str,
        run_id: str | None,
    ) -> None:
        self._connect = connect
        self._object_store = object_store
        self._workspace_id = workspace_id
        self._run_id = run_id

    async def _tx(self, conn: AsyncConnection) -> None:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"),
            {"ws": self._workspace_id},
        )

    async def save(
        self,
        *,
        data: bytes | BinaryRef,
        name: str,
        mime_type: str,
        kind: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> AssetInfo:
        if isinstance(data, BinaryRef):
            raw = await self._object_store.get_bytes(data.storage_key)
            if raw is None:
                raise KeyError(f"no binary at {data.storage_key!r}")
        else:
            raw = data
        resolved_kind = kind or detect_kind(mime_type)
        async with self._connect() as conn:
            await self._tx(conn)
            record = await create_asset(
                conn,
                self._object_store,
                self._workspace_id,
                data=raw,
                name=name,
                kind=resolved_kind,
                mime_type=mime_type,
                metadata=metadata,
                created_by_run_id=self._run_id,
            )
        return _to_info(record)

    async def resolve(
        self, *, asset_id: str | None = None, name: str | None = None
    ) -> AssetInfo | None:
        async with self._connect() as conn:
            await self._tx(conn)
            record = await resolve_asset(conn, self._workspace_id, asset_id=asset_id, name=name)
        return _to_info(record) if record is not None else None

    async def list(
        self,
        *,
        kind: str | None = None,
        source: AssetSource | None = None,
        tags: Sequence[str] | None = None,
        name_query: str | None = None,
        created_after: datetime | None = None,
        created_before: datetime | None = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[AssetInfo]:
        async with self._connect() as conn:
            await self._tx(conn)
            records = await list_assets(
                conn,
                self._workspace_id,
                kind=kind,
                source=source,
                tags=tags,
                name_query=name_query,
                created_after=created_after,
                created_before=created_before,
                limit=limit,
                offset=offset,
            )
        return [_to_info(r) for r in records]
