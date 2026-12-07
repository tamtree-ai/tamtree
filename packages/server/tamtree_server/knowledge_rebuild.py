"""Rebuilds: build a new index generation, then swap (knowledge indexing 2.3),
and drops that are retried until they happen (2.4).

A knowledge base's row holds the settings it *should* have: its embedding
profile, its connection, its metric. Its active generation holds the ones its
vectors were actually made with, and keeps serving search with them. When the
two differ the KB needs a rebuild, and a rebuild is how they meet:

1. `begin_rebuild` records a `building` generation on the KB's settings. Every
   document that can be read again is queued; while it runs, any new or
   changed document goes to the building generation too (`write_generation`).
2. Each ingest that ends calls `RebuildCoordinator.advance`, and so does the
   stranded sweep every five minutes. It counts where the rebuild stands,
   queues again any document an ingest finished into the active generation
   after the rebuild began (the catch-up), and swaps once every document is
   in: the building generation becomes active, the old one `retiring`.
3. `swap` can also be asked for with documents still missing ("swap with N
   not rebuilt"); those are marked Not searchable, not Failed.
4. `cancel` drops the building generation. A document that exists only there
   (added during the rebuild) is queued again, into the active generation.
5. A retired, cancelled or deleted KB's collection is dropped after the
   database change commits. A drop that fails is a tombstone, retried by the
   sweep (2.4).

The rows are the job: nothing here holds state between calls, so a worker
restart, a lost signal or a crashed sweep leaves nothing to recover but what
the next `advance` reads.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from tamtree_server.db.tenant import set_tenant
from tamtree_server.knowledge_generations import (
    ACTIVE,
    BUILDING,
    RETIRING,
    Generation,
    empty_index,
    ensure_generations,
    generations,
)
from tamtree_server.vector_store_resolution import resolve_kb_adapter

__all__ = [
    "NOT_SEARCHABLE",
    "RebuildCoordinator",
    "RebuildError",
    "RebuildProgress",
    "begin_rebuild",
    "cancel_rebuild",
    "needs_rebuild",
    "rebuild_progress",
    "swap_generation",
]

_log = logging.getLogger(__name__)

#: A document the swap left out of the index: it was not rebuilt. Not a
#: failure of its own, which is why it is not `error`; re-ingesting it adds it.
NOT_SEARCHABLE = "not_searchable"

#: Documents that will not reach the building generation without someone
#: acting: an ingest that failed, an upload whose file is gone, one already
#: left out by an earlier swap, and anything a workflow wrote (nothing can read
#: it again; its workflow writing it again lands it in the building generation).
_CANNOT_REBUILD = (
    "(d.status IN ('error', 'needs_reupload', 'not_searchable')"
    " OR (d.source_kind = 'workflow' AND d.parent_document_id IS NULL))"
)


class RebuildError(Exception):
    """A rebuild cannot start or change state. `code` is the API's error code."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


@dataclass(frozen=True)
class RebuildProgress:
    generation: int
    generation_id: str
    started_at: datetime
    total: int
    done: int
    failed: int
    embed_profile: str
    connection_id: str | None
    metric: str

    @property
    def pending(self) -> int:
        return max(0, self.total - self.done - self.failed)


async def rebuild_progress(conn: AsyncConnection, kb_id: str) -> RebuildProgress | None:
    """Where the KB's rebuild stands, counted from the documents themselves,
    or `None` when none is running."""
    row = (
        await conn.execute(
            text(
                "SELECT g.id, g.generation, g.started_at, g.embed_profile, g.connection_id,"
                " g.metric,"
                " (SELECT count(*) FROM kb_documents d WHERE d.kb_id = g.kb_id) AS total,"
                " (SELECT count(*) FROM kb_documents d WHERE d.kb_id = g.kb_id"
                "  AND d.generation_id = g.id) AS done,"
                " (SELECT count(*) FROM kb_documents d WHERE d.kb_id = g.kb_id"
                f"  AND d.generation_id IS DISTINCT FROM g.id AND {_CANNOT_REBUILD}) AS failed"
                " FROM kb_index_generations g WHERE g.kb_id = :kb AND g.state = 'building'"
            ),
            {"kb": kb_id},
        )
    ).first()
    if row is None:
        return None
    return RebuildProgress(
        generation=int(row.generation),
        generation_id=str(row.id),
        started_at=row.started_at,
        total=int(row.total),
        done=int(row.done),
        failed=int(row.failed),
        embed_profile=str(row.embed_profile or ""),
        connection_id=str(row.connection_id) if row.connection_id is not None else None,
        metric=str(row.metric or "cosine"),
    )


async def needs_rebuild(conn: AsyncConnection, kb_id: str) -> bool:
    """The KB's settings differ from what its vectors were made with, so they
    apply only once a rebuild swaps. False for a KB with nothing indexed: its
    settings apply on its next write."""
    found = (
        await conn.execute(
            text(
                "SELECT 1 FROM kb_index_generations g JOIN knowledge_bases k ON k.id = g.kb_id"
                " WHERE g.kb_id = :kb AND g.state = 'active' AND g.embed_model <> ''"
                " AND (g.embed_profile <> k.embed_profile"
                "  OR g.connection_id IS DISTINCT FROM k.vector_store_connection_id"
                "  OR g.metric <> k.distance_metric)"
            ),
            {"kb": kb_id},
        )
    ).first()
    return found is not None


async def begin_rebuild(conn: AsyncConnection, kb_id: str) -> Generation:
    """Record the building generation on the KB's own settings, and clear
    every document's change-detection state so its re-ingest is a real one,
    not a "nothing changed" skip that would never reach the new generation."""
    await ensure_generations(conn, kb_id)
    row = (
        await conn.execute(
            text(
                "INSERT INTO kb_index_generations (workspace_id, kb_id, generation,"
                " connection_id, embed_profile, embed_model, dim, metric, state,"
                " documents_total)"
                " SELECT k.workspace_id, k.id,"
                " (SELECT coalesce(max(generation), -1) + 1 FROM kb_index_generations"
                "  WHERE kb_id = k.id),"
                " k.vector_store_connection_id, k.embed_profile, '', 0, k.distance_metric,"
                " 'building', (SELECT count(*) FROM kb_documents d WHERE d.kb_id = k.id)"
                " FROM knowledge_bases k WHERE k.id = :kb"
                " RETURNING id"
            ),
            {"kb": kb_id},
        )
    ).first()
    if row is None:
        raise RebuildError("not_found", f"knowledge base {kb_id} not found")
    await conn.execute(
        text(
            "UPDATE kb_documents SET content_hash = '', config_fingerprint = '' WHERE kb_id = :kb"
        ),
        {"kb": kb_id},
    )
    building = next(g for g in await generations(conn, kb_id) if g.id == str(row.id))
    return building


async def swap_generation(conn: AsyncConnection, kb_id: str, *, allow_missing: bool) -> bool:
    """Make the building generation the one search reads. Without
    `allow_missing`, only once every document is in it. Documents left out
    are marked Not searchable. Returns whether it swapped."""
    progress = await rebuild_progress(conn, kb_id)
    if progress is None:
        return False
    if not allow_missing and (progress.pending or progress.failed):
        return False
    await conn.execute(
        text(
            "UPDATE kb_index_generations SET state = 'retiring'"
            " WHERE kb_id = :kb AND state = 'active'"
        ),
        {"kb": kb_id},
    )
    await conn.execute(
        text(
            "UPDATE kb_index_generations SET state = 'active', finished_at = now(),"
            " documents_total = :total, documents_done = :done, documents_failed = :failed"
            " WHERE id = :id"
        ),
        {
            "id": progress.generation_id,
            "total": progress.total,
            "done": progress.done,
            "failed": progress.total - progress.done,
        },
    )
    # The KB row is the active generation's record (2.2): its model and width.
    await conn.execute(
        text(
            "UPDATE knowledge_bases k SET active_generation = g.generation,"
            " embed_model = g.embed_model, embed_dim = g.dim, updated_at = now()"
            " FROM kb_index_generations g WHERE g.id = :id AND k.id = g.kb_id"
        ),
        {"id": progress.generation_id},
    )
    # What did not make it: Not searchable, with what to do. An upload
    # waiting for its file keeps saying so, which is the more useful sentence.
    await conn.execute(
        text(
            "UPDATE kb_documents SET status = :status, ingest_stage = '',"
            " warning = 'Not in the rebuilt index. Re-ingest it to add it.', updated_at = now()"
            " WHERE kb_id = :kb AND generation_id IS DISTINCT FROM :id"
            " AND status <> 'needs_reupload'"
        ),
        {"status": NOT_SEARCHABLE, "kb": kb_id, "id": progress.generation_id},
    )
    return True


async def cancel_rebuild(conn: AsyncConnection, kb_id: str) -> tuple[Generation, list[str]]:
    """Forget the building generation. Returns it (for its collection to be
    dropped once this commits) and the documents that existed only in it,
    which go back to the active generation through a fresh ingest."""
    found = [g for g in await generations(conn, kb_id) if g.state == BUILDING]
    if not found:
        raise RebuildError("no_rebuild", "this knowledge base is not being rebuilt")
    building = found[-1]
    active = next((g for g in await generations(conn, kb_id) if g.state == ACTIVE), None)
    only_there = [
        str(row.id)
        for row in (
            await conn.execute(
                text(
                    "SELECT d.id FROM kb_documents d JOIN kb_index_generations g"
                    " ON g.id = d.generation_id"
                    " WHERE d.kb_id = :kb AND g.id = :id AND d.created_at >= g.started_at"
                ),
                {"kb": kb_id, "id": building.id},
            )
        ).all()
    ]
    # Everything else it holds is still in the active generation.
    await conn.execute(
        text(
            "UPDATE kb_documents SET generation_id = :active"
            " WHERE kb_id = :kb AND generation_id = :building AND NOT (id = ANY(:only))"
        ),
        {
            "active": active.id if active is not None else None,
            "kb": kb_id,
            "building": building.id,
            "only": only_there,
        },
    )
    if only_there:
        await conn.execute(
            text(
                "UPDATE kb_documents SET status = 'pending', content_hash = '',"
                " config_fingerprint = '', updated_at = now() WHERE id = ANY(:ids)"
            ),
            {"ids": only_there},
        )
    await conn.execute(text("DELETE FROM kb_index_generations WHERE id = :id"), {"id": building.id})
    return building, only_there


class RebuildCoordinator:
    """The steps that reach the store: advance a rebuild (which may retire a
    generation) and drop what is retired, recording what could not be
    dropped. Shared by the ingest worker, the sweep and the API."""

    def __init__(self, *, engine: AsyncEngine, registry: Any) -> None:
        self._engine = engine
        self._registry = registry

    async def advance(self, workspace_id: str, kb_id: str) -> list[str]:
        """Move the KB's rebuild on: queue the catch-up, swap when every
        document is in, and drop retired generations. Returns the documents
        to start an ingest for. Safe to call any number of times, from any
        number of workers: the building row is locked while it is read."""
        catch_up: list[str] = []
        async with self._engine.begin() as conn:
            await set_tenant(conn, workspace_id)
            building = (
                await conn.execute(
                    text(
                        "SELECT id, started_at FROM kb_index_generations"
                        " WHERE kb_id = :kb AND state = 'building' FOR UPDATE"
                    ),
                    {"kb": kb_id},
                )
            ).first()
            if building is not None:
                # An ingest that finished into the active generation after the
                # rebuild began (it started just before) holds the document's
                # newest version in the generation about to be retired.
                catch_up = [
                    str(row.id)
                    for row in (
                        await conn.execute(
                            text(
                                "SELECT id FROM kb_documents WHERE kb_id = :kb"
                                " AND status = 'ready'"
                                " AND generation_id IS DISTINCT FROM :id"
                                " AND (ingest_progress->>'finished_at')::timestamptz"
                                "  >= :started"
                            ),
                            {"kb": kb_id, "id": building.id, "started": building.started_at},
                        )
                    ).all()
                ]
                if catch_up:
                    await conn.execute(
                        text(
                            "UPDATE kb_documents SET status = 'pending', content_hash = '',"
                            " config_fingerprint = '', updated_at = now()"
                            " WHERE id = ANY(:ids)"
                        ),
                        {"ids": catch_up},
                    )
                else:
                    await swap_generation(conn, kb_id, allow_missing=False)
        await self.retire(workspace_id, kb_id)
        return catch_up

    async def retire(self, workspace_id: str, kb_id: str) -> None:
        """Drop every retiring generation's collection and forget it."""
        async with self._engine.begin() as conn:
            await set_tenant(conn, workspace_id)
            retiring = [g for g in await generations(conn, kb_id) if g.state == RETIRING]
            vector_store = await self._vector_store(conn, kb_id)
        for generation in retiring:
            await self.drop(
                workspace_id,
                connection_id=generation.connection_id,
                vector_store=vector_store,
                key=generation.key,
                kb_id=kb_id,
                reason="retired",
            )
            async with self._engine.begin() as conn:
                await set_tenant(conn, workspace_id)
                await conn.execute(
                    text("DELETE FROM kb_index_generations WHERE id = :id"),
                    {"id": generation.id},
                )

    async def drop(
        self,
        workspace_id: str,
        *,
        connection_id: str | None,
        vector_store: str,
        key: str,
        kb_id: str | None,
        reason: str,
    ) -> bool:
        """Drop one collection. A failure is recorded as a tombstone for the
        sweep to retry, never raised: the database change that made it
        unwanted has already happened. Returns whether it was dropped."""
        try:
            async with self._engine.begin() as conn:
                await set_tenant(conn, workspace_id)
                adapter = await resolve_kb_adapter(
                    conn,
                    self._registry,
                    workspace_id=workspace_id,
                    vector_store=vector_store,
                    connection_id=connection_id,
                )
            await empty_index(adapter, workspace_id, key)
            return True
        except Exception as error:  # the store's own errors are not typed for us
            _log.warning("could not drop collection %s; recording it", key, exc_info=True)
            async with self._engine.begin() as conn:
                await set_tenant(conn, workspace_id)
                await conn.execute(
                    text(
                        "INSERT INTO kb_store_tombstones (workspace_id, connection_id,"
                        " vector_store, index_key, kb_id, reason, last_error)"
                        " VALUES (:ws, :connection, :store, :key, :kb, :reason, :error)"
                    ),
                    {
                        "ws": workspace_id,
                        "connection": connection_id,
                        "store": vector_store,
                        "key": key,
                        "kb": kb_id,
                        "reason": reason,
                        "error": type(error).__name__,
                    },
                )
            return False

    async def retry_tombstones(self, workspace_id: str, *, limit: int = 50) -> int:
        """Try every recorded drop again; forget the ones that succeed.
        Returns how many were dropped. A tombstone whose connection is gone
        stays, so the Vector stores page can say so (3.4)."""
        async with self._engine.begin() as conn:
            await set_tenant(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "SELECT t.id, t.connection_id, t.vector_store, t.index_key"
                        " FROM kb_store_tombstones t JOIN vector_store_connections c"
                        " ON c.id = t.connection_id"
                        " ORDER BY t.last_attempt_at LIMIT :limit"
                    ),
                    {"limit": limit},
                )
            ).all()
        dropped = 0
        for row in rows:
            error = ""
            try:
                async with self._engine.begin() as conn:
                    await set_tenant(conn, workspace_id)
                    adapter = await resolve_kb_adapter(
                        conn,
                        self._registry,
                        workspace_id=workspace_id,
                        vector_store=str(row.vector_store or ""),
                        connection_id=str(row.connection_id),
                    )
                await empty_index(adapter, workspace_id, str(row.index_key))
            except Exception as failure:  # retried next sweep
                error = type(failure).__name__
            async with self._engine.begin() as conn:
                await set_tenant(conn, workspace_id)
                if error:
                    await conn.execute(
                        text(
                            "UPDATE kb_store_tombstones SET attempts = attempts + 1,"
                            " last_error = :error, last_attempt_at = now() WHERE id = :id"
                        ),
                        {"error": error, "id": row.id},
                    )
                else:
                    dropped += 1
                    await conn.execute(
                        text("DELETE FROM kb_store_tombstones WHERE id = :id"), {"id": row.id}
                    )
        return dropped

    async def rebuilding(self, workspace_id: str) -> list[str]:
        """The workspace's KBs with a rebuild running or a generation
        retiring, for the sweep to advance."""
        async with self._engine.begin() as conn:
            await set_tenant(conn, workspace_id)
            rows = (
                await conn.execute(
                    text(
                        "SELECT DISTINCT kb_id FROM kb_index_generations"
                        " WHERE state IN ('building', 'retiring')"
                    )
                )
            ).all()
        return [str(row.kb_id) for row in rows]

    @staticmethod
    async def _vector_store(conn: AsyncConnection, kb_id: str) -> str:
        found = (
            await conn.execute(
                text("SELECT vector_store FROM knowledge_bases WHERE id = :kb"), {"kb": kb_id}
            )
        ).first()
        return str(found.vector_store or "") if found is not None else ""
