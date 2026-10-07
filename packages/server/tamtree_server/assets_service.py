"""P14 Phase 1 — asset library service layer (`assets` table + object bytes).

The connection-scoped core (`create_asset`/`get_asset`/`resolve_asset`/
`list_assets` + `AssetRecord`/`content_key`/`detect_kind`/`ASSET_KINDS`) now
lives in `tamtree_engine.assets` so the `Save/Load/List Asset` nodes'
`AssetStore` seam (engine role) and this `/api/assets` control plane (app role)
share one implementation. It is re-exported here so `assets_api` and its tests
keep importing from `tamtree_server.assets_service` unchanged.

`list_asset_groups` is server-side too: it joins `runs`/`flows` for the
workflow name, which is control-plane reading the engine role need not do.
So is `asset_facets` — the library's chip counts are a UI concern.

Only `update_asset`/`delete_asset` stay server-side: the engine DB role has no
UPDATE/DELETE grant (migration 0044) and asset immutability means a node never
edits or removes a library row — mutation is the `/api/assets` control plane's
job alone.
"""

from __future__ import annotations

import json
import os
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_engine.assets import (
    _COLUMNS,
    ASSET_KINDS,
    AssetRecord,
    _row_to_record,
    asset_filter_sql,
    content_key,
    create_asset,
    detect_kind,
    get_asset,
    list_assets,
    resolve_asset,
)

__all__ = [
    "ASSET_KINDS",
    "AssetFacets",
    "AssetGroup",
    "AssetRecord",
    "asset_facets",
    "content_key",
    "create_asset",
    "delete_asset",
    "detect_kind",
    "get_asset",
    "list_asset_groups",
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
    workspace_id: str,
    asset_id: str,
) -> str | None:
    """Delete the row and return its `storage_key` prefix so the caller can drop
    the object subtree **after** the transaction commits (R5). Returns None when
    the id does not resolve in this workspace (RLS-scoped).

    Ordering rationale: destroying the bytes inside the row-DELETE transaction
    risked a committed row pointing at already-deleted bytes if the process
    crashed in the window. Committing the row first flips the only residual
    failure to an orphaned *object* (row gone, bytes remain) — invisible to
    users and reclaimed by the daily orphan sweep (`gc_orphan_objects`, which
    drops an `assets/{id}` prefix with no row once it is a day old).
    `DELETE … RETURNING` gets the row's key in one statement (app role holds
    DELETE + SELECT), so the read no longer precedes the delete (K4)."""
    row = (
        await conn.execute(
            text("DELETE FROM assets WHERE id = :id RETURNING storage_key"),
            {"id": asset_id},
        )
    ).first()
    return row.storage_key if row is not None else None


@dataclass(frozen=True)
class AssetGroup:
    """One *output* in the library: every asset a run saved, or a single
    uploaded asset on its own. `key` is the run id, else the asset id."""

    key: str
    run_id: str | None
    flow_id: str | None
    flow_name: str | None
    created_at: datetime
    items: list[AssetRecord]

    @property
    def title(self) -> str:
        """What the user calls the output: the files' shared name stem
        ("The Thriving Plant" for `The Thriving Plant.mp4`, `.srt`, …), else
        the workflow's name, else the first file's name."""
        if len(self.items) == 1:
            return self.items[0].name
        names = [os.path.splitext(item.name)[0] for item in self.items]
        stem = os.path.commonprefix(names).rstrip(" .-_")
        return stem or self.flow_name or self.items[0].name

    @property
    def cover(self) -> AssetRecord | None:
        """The asset that pictures the output: an image named like a cover,
        then one named like a thumbnail, then any image, then a video."""
        images = [item for item in self.items if item.kind in {"image", "logo", "banner"}]
        for hint in ("cover", "thumbnail"):
            for image in images:
                if hint in image.name.lower():
                    return image
        if images:
            return images[0]
        return next((item for item in self.items if item.kind == "video"), None)

    @property
    def size_bytes(self) -> int:
        return sum(item.size_bytes for item in self.items)


async def list_asset_groups(
    conn: AsyncConnection,
    workspace_id: str,
    *,
    kind: str | None = None,
    source: str | None = None,
    tags: Sequence[str] | None = None,
    name_query: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    limit: int = 24,
    offset: int = 0,
) -> tuple[list[AssetGroup], int]:
    """The library grouped by the run that saved it, newest output first, plus
    the total number of groups. Filters apply to the assets *before* grouping,
    so a group holds only its matching files, and paging is by group — a run's
    files never straddle two pages. A deduped asset sits in the group of the run
    that first wrote it (`created_by_run_id`), not every run that saved it."""
    where, params = asset_filter_sql(
        kind=kind,
        source=source,
        tags=tags,
        name_query=name_query,
        created_after=created_after,
        created_before=created_before,
    )
    grouped = (
        f"SELECT COALESCE(created_by_run_id, id) AS group_key, max(created_at) AS latest "
        f"FROM assets {where} GROUP BY 1"
    )
    total = (await conn.execute(text(f"SELECT count(*) FROM ({grouped}) g"), params)).scalar_one()
    rows = (
        await conn.execute(
            text(
                f"WITH page AS ({grouped} "
                "ORDER BY latest DESC, group_key LIMIT :limit OFFSET :offset) "
                f"SELECT {', '.join('a.' + c.strip() for c in _COLUMNS.split(','))}, "
                "p.group_key, p.latest, r.flow_id, f.name AS flow_name "
                f"FROM (SELECT * FROM assets {where}) a "
                "JOIN page p ON p.group_key = COALESCE(a.created_by_run_id, a.id) "
                "LEFT JOIN runs r ON r.id = a.created_by_run_id "
                "LEFT JOIN flows f ON f.id = r.flow_id "
                "ORDER BY p.latest DESC, p.group_key, a.name, a.id"
            ),
            {**params, "limit": limit, "offset": offset},
        )
    ).all()
    groups: list[AssetGroup] = []
    for row in rows:
        key = str(row.group_key)
        if not groups or groups[-1].key != key:
            groups.append(
                AssetGroup(
                    key=key,
                    run_id=str(row.created_by_run_id) if row.created_by_run_id else None,
                    flow_id=str(row.flow_id) if row.flow_id else None,
                    flow_name=row.flow_name,
                    created_at=row.latest,
                    items=[],
                )
            )
        groups[-1].items.append(_row_to_record(row))
    return groups, int(total)


@dataclass(frozen=True)
class AssetFacets:
    """How many files each filter value would match, for the library's chips.
    Each dimension is counted with every *other* filter applied but not its
    own, so picking a kind leaves the other kinds' chips visible and counted.
    Tags apply every filter: they combine by containment (AND), so the useful
    counts are the tags that co-occur with the ones already picked."""

    kinds: list[tuple[str, int]]
    sources: dict[str, int]
    tags: list[tuple[str, int]]


async def asset_facets(
    conn: AsyncConnection,
    workspace_id: str,
    *,
    kind: str | None = None,
    source: str | None = None,
    tags: Sequence[str] | None = None,
    name_query: str | None = None,
    created_after: datetime | None = None,
    created_before: datetime | None = None,
    tag_limit: int = 12,
) -> AssetFacets:
    common: dict[str, Any] = {
        "tags": tags,
        "name_query": name_query,
        "created_after": created_after,
        "created_before": created_before,
    }

    where, params = asset_filter_sql(source=source, **common)
    kinds = (
        await conn.execute(
            text(
                f"SELECT kind, count(*) AS n FROM assets {where} "
                "GROUP BY kind ORDER BY n DESC, kind"
            ),
            params,
        )
    ).all()

    where, params = asset_filter_sql(kind=kind, **common)
    sources = (
        await conn.execute(
            text(
                "SELECT count(*) FILTER (WHERE created_by_run_id IS NULL) AS uploaded, "
                "count(*) FILTER (WHERE created_by_run_id IS NOT NULL) AS generated "
                f"FROM assets {where}"
            ),
            params,
        )
    ).one()

    where, params = asset_filter_sql(kind=kind, source=source, **common)
    array_only = f"{where} AND" if where else "WHERE"
    tag_rows = (
        await conn.execute(
            text(
                "SELECT tag, count(*) AS n FROM assets, "
                "jsonb_array_elements_text(metadata -> 'tags') AS tag "
                f"{array_only} jsonb_typeof(metadata -> 'tags') = 'array' "
                "GROUP BY tag ORDER BY n DESC, tag LIMIT :tag_limit"
            ),
            {**params, "tag_limit": tag_limit},
        )
    ).all()

    return AssetFacets(
        kinds=[(row.kind, int(row.n)) for row in kinds],
        sources={"uploaded": int(sources.uploaded), "generated": int(sources.generated)},
        tags=[(row.tag, int(row.n)) for row in tag_rows],
    )
