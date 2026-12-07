"""Index generations: which collection a knowledge base's vectors are in
(knowledge indexing 2.1 and 2.2; ADR "build new, then swap").

A knowledge base's index is versioned. Each generation is one collection in a
vector store, recorded in `kb_index_generations` with the connection it lives
in, the embedding profile and model that made its vectors, their width and
metric, and its state:

- `active`: the one search reads (`knowledge_bases.active_generation`).
- `building`: the one a rebuild is filling. New and changed documents go here,
  so a document added mid-rebuild is searchable after the swap.
- `retiring`: the one a swap replaced, until it is dropped.

**Addressing without a data-plane change (2.1).** Core passes an *index key*
in the `kb_id` slot of every adapter call. Generation 0 is the KB's id, so
every collection made before generations keeps its name; later ones are
`{kb_id}-g{n}`. `index_key` is the only place that spelling exists.

**Where the provenance lives.** `knowledge_bases.embed_model`/`embed_dim` stay
the record of the *active* generation's vectors, as they always were; the
active row mirrors them. A building generation carries its own.

**A KB with no row** — made by the previous release during a rollout, or
seeded straight into the table by a test — has an implicit generation 0 built
from its own columns. Reads use it as is; the first write records it.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection
from tamtree_plugin_sdk.vectorstore import (
    CollectionLifecycle,
    CollectionMetricError,
    VectorStoreAdapter,
)

from tamtree_server.vector_store_resolution import resolve_kb_adapter

__all__ = [
    "ACTIVE",
    "BUILDING",
    "RETIRING",
    "Generation",
    "Target",
    "active_generation",
    "empty_index",
    "ensure_generations",
    "ensure_index",
    "generation_targets",
    "generations",
    "index_key",
    "mirror_active_generation",
    "reset_generations",
    "write_generation",
]

ACTIVE = "active"
BUILDING = "building"
RETIRING = "retiring"


def index_key(kb_id: str, generation: int) -> str:
    """What goes in an adapter call's `kb_id` slot for one generation of a KB.

    Generation 0 is the KB's own id, which is what every collection was named
    from before generations, so none of them moves. A lowercase uuid plus
    `-g{n}` is a valid Qdrant collection segment and passes OpenSearch's index
    name rules unchanged."""
    return kb_id if generation <= 0 else f"{kb_id}-g{generation}"


@dataclass(frozen=True)
class Generation:
    kb_id: str
    generation: int
    state: str
    connection_id: str | None
    embed_profile: str = ""
    embed_model: str = ""
    dim: int = 0
    metric: str = "cosine"
    #: `None` for the implicit generation 0 of a KB with no row yet.
    id: str | None = None

    @property
    def key(self) -> str:
        return index_key(self.kb_id, self.generation)


@dataclass(frozen=True)
class Target:
    """A generation and the adapter bound to its connection."""

    generation: Generation
    adapter: VectorStoreAdapter

    @property
    def key(self) -> str:
        return self.generation.key


_COLUMNS = "id, kb_id, generation, state, connection_id, embed_profile, embed_model, dim, metric"


def _from_row(row: Any) -> Generation:
    return Generation(
        id=str(row.id),
        kb_id=str(row.kb_id),
        generation=int(row.generation),
        state=str(row.state),
        connection_id=str(row.connection_id) if row.connection_id is not None else None,
        embed_profile=str(row.embed_profile or ""),
        embed_model=str(row.embed_model or ""),
        dim=int(row.dim or 0),
        metric=str(row.metric or "cosine"),
    )


async def _implicit(conn: AsyncConnection, kb_id: str) -> Generation | None:
    row = (
        await conn.execute(
            text(
                "SELECT backing, vector_store_connection_id, embed_profile, embed_model,"
                " embed_dim, distance_metric FROM knowledge_bases WHERE id = :kb"
            ),
            {"kb": kb_id},
        )
    ).first()
    if row is None or row.backing != "vector_store":
        return None
    return Generation(
        kb_id=kb_id,
        generation=0,
        state=ACTIVE,
        connection_id=(
            str(row.vector_store_connection_id)
            if row.vector_store_connection_id is not None
            else None
        ),
        embed_profile=str(row.embed_profile or ""),
        embed_model=str(row.embed_model or ""),
        dim=int(row.embed_dim or 0),
        metric=str(row.distance_metric or "cosine"),
    )


async def generations(conn: AsyncConnection, kb_id: str) -> list[Generation]:
    """Every generation of a vector-store KB, oldest first; the implicit
    generation 0 when it has no row; nothing for any other KB."""
    rows = (
        await conn.execute(
            text(
                f"SELECT {_COLUMNS} FROM kb_index_generations WHERE kb_id = :kb ORDER BY generation"
            ),
            {"kb": kb_id},
        )
    ).all()
    if rows:
        return [_from_row(row) for row in rows]
    implicit = await _implicit(conn, kb_id)
    return [implicit] if implicit is not None else []


async def active_generation(conn: AsyncConnection, kb_id: str) -> Generation | None:
    """The generation search reads."""
    return next((g for g in await generations(conn, kb_id) if g.state == ACTIVE), None)


async def ensure_generations(conn: AsyncConnection, kb_id: str) -> None:
    """Record a KB's implicit generation 0 as a row, if it has none yet."""
    await conn.execute(
        text(
            "INSERT INTO kb_index_generations (workspace_id, kb_id, generation,"
            " connection_id, embed_profile, embed_model, dim, metric, state)"
            " SELECT workspace_id, id, active_generation, vector_store_connection_id,"
            " embed_profile, embed_model, embed_dim, distance_metric, 'active'"
            " FROM knowledge_bases k WHERE id = :kb AND backing = 'vector_store'"
            " AND NOT EXISTS (SELECT 1 FROM kb_index_generations g WHERE g.kb_id = k.id)"
            " ON CONFLICT (kb_id, generation) DO NOTHING"
        ),
        {"kb": kb_id},
    )


async def write_generation(conn: AsyncConnection, kb_id: str) -> Generation | None:
    """Where a new or changed document goes: the building generation while a
    rebuild runs, the active one otherwise. Records an implicit generation 0
    first, so the document can name the row that holds it."""
    await ensure_generations(conn, kb_id)
    found = await generations(conn, kb_id)
    building = [g for g in found if g.state == BUILDING]
    if building:
        return building[-1]
    return next((g for g in found if g.state == ACTIVE), None)


async def generation_targets(
    conn: AsyncConnection,
    registry: Any,
    *,
    workspace_id: str,
    kb_id: str,
    vector_store: str,
    connection_id: str | None,
    adapter: VectorStoreAdapter | None = None,
) -> list[Target]:
    """Every generation of the KB with the adapter of its own connection.

    What a delete or a GDPR erase walks: a document can be in the active and
    the building generation at once, and a store move builds in a different
    connection from the one the KB row names. `adapter`, when given, is the
    one already bound to `connection_id`, and is reused for it."""
    bound: dict[str | None, VectorStoreAdapter] = {}
    if adapter is not None:
        bound[connection_id] = adapter
    targets: list[Target] = []
    for generation in await generations(conn, kb_id):
        cid = generation.connection_id or connection_id
        if cid not in bound:
            bound[cid] = await resolve_kb_adapter(
                conn,
                registry,
                workspace_id=workspace_id,
                vector_store=vector_store,
                connection_id=cid,
            )
        targets.append(Target(generation=generation, adapter=bound[cid]))
    return targets


async def ensure_index(
    adapter: VectorStoreAdapter, workspace_id: str, key: str, dim: int, metric: str
) -> str | None:
    """Make sure the generation's collection exists at `dim`, built with
    `metric` where the store can say so (`CollectionLifecycle`).

    Returns the metric the collection actually has when it differs from the
    one asked for: a collection made before 2.17.0 was always built for cosine
    whatever the KB said, and refusing every write to it over that would take
    the KB offline for a fact nobody can change in place. The caller records
    the truth instead. A width mismatch still raises `CollectionWidthError`."""
    if isinstance(adapter, CollectionLifecycle):
        try:
            await adapter.create(workspace_id, key, dim, metric)
        except CollectionMetricError as error:
            await adapter.ensure_collection(workspace_id, key, dim)
            return error.stored_metric
        return None
    await adapter.ensure_collection(workspace_id, key, dim)
    return None


async def empty_index(adapter: VectorStoreAdapter, workspace_id: str, key: str) -> None:
    """Remove everything in one generation's collection. Dropped where the
    store can (`CollectionLifecycle`), so the next write may build it at
    another width or metric; emptied otherwise."""
    if isinstance(adapter, CollectionLifecycle):
        await adapter.drop(workspace_id, key)
    else:
        await adapter.delete(workspace_id, key)


async def reset_generations(conn: AsyncConnection, kb_id: str) -> None:
    """After a whole-KB purge, the KB has one empty generation again (the
    in-place stopgap until rebuilds build a new one and swap, 2.3).

    Any other generation is forgotten (its collection was purged with the
    rest); the active row takes the KB's current connection, profile and
    metric, with no model or width until the next write records them; and no
    document is held anywhere."""
    # A KB that no longer lives in a vector store keeps no generation at all.
    await conn.execute(
        text(
            "DELETE FROM kb_index_generations WHERE kb_id = :kb AND (state <> 'active'"
            " OR NOT EXISTS (SELECT 1 FROM knowledge_bases WHERE id = :kb"
            " AND backing = 'vector_store'))"
        ),
        {"kb": kb_id},
    )
    await conn.execute(
        text(
            "UPDATE kb_index_generations g SET connection_id = k.vector_store_connection_id,"
            " embed_profile = k.embed_profile, metric = k.distance_metric,"
            " embed_model = '', dim = 0, documents_total = 0, documents_done = 0,"
            " documents_failed = 0, started_at = now(), finished_at = NULL"
            " FROM knowledge_bases k WHERE k.id = g.kb_id AND g.kb_id = :kb"
        ),
        {"kb": kb_id},
    )
    await conn.execute(
        text("UPDATE kb_documents SET generation_id = NULL WHERE kb_id = :kb"), {"kb": kb_id}
    )


async def mirror_active_generation(conn: AsyncConnection, kb_id: str) -> None:
    """Copy the KB row's index settings onto its active generation, after a
    settings change that rebuilds nothing (until 2.3 makes those rebuilds):
    the KB row is the active generation's record, and the two must agree."""
    await conn.execute(
        text(
            "UPDATE kb_index_generations g SET connection_id = k.vector_store_connection_id,"
            " embed_profile = k.embed_profile, embed_model = k.embed_model,"
            " dim = k.embed_dim, metric = k.distance_metric"
            " FROM knowledge_bases k WHERE k.id = g.kb_id AND g.kb_id = :kb"
            " AND g.state = 'active'"
        ),
        {"kb": kb_id},
    )
