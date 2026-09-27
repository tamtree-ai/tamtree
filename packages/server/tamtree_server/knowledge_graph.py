"""P10.1 (D-K13) the storage half of GraphRAG-lite.

`tamtree_ai.graph_extract` asks a model what a handful of chunks are about;
everything here is what happens to the answer — canonicalize it, upsert it,
link it to the chunks it came from, and garbage-collect whatever the last
version of the document was the only reason for keeping.

**Reachable from both write paths, because a knowledge base must not end up half
graphed.** `ChunkWriter` is the one tail both the built-in ingest and
`knowledge_upsert` go through (P9.1), so the graph hangs off that tail rather
than off the ingest pipeline — the alternative is a KB whose uploaded documents
have entities and whose pipeline-written documents silently do not, which reads
as a retrieval bug long before anyone suspects the writer.

**The links are cleared on every write, whether or not the graph is enabled.**
Chunk ids are minted per write, so a document's old links point at chunks that no
longer exist the moment it is re-indexed. Leaving them would make P10.2 expand
into vectors that were deleted — the failure would look like a graph returning
nothing, which is exactly what a user who turned the graph *off* would also see,
and the two would be indistinguishable. Clearing unconditionally costs one
indexed DELETE on a table that is empty for every KB that never enabled this.
"""

import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from typing import TYPE_CHECKING, Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_engine.stores import ModelResolver
from tamtree_kernel.ids import uuid7

if TYPE_CHECKING:
    from tamtree_ai.graph_extract import GraphExtraction

logger = logging.getLogger(__name__)

__all__ = [
    "GraphChunk",
    "GraphResult",
    "GraphWriter",
    "clear_document_links",
    "gc_orphan_entities",
]


@dataclass(frozen=True)
class GraphChunk:
    """One stored chunk, as the graph needs it: the id it was written under and
    the text that was written. Deliberately not the whole `Chunk` — the embedding
    is megabytes of float the extractor has no use for."""

    id: str
    text: str


@dataclass(frozen=True)
class GraphResult:
    entities: int = 0
    relations: int = 0
    prompt_tokens: int = 0
    completion_tokens: int = 0
    #: What to tell the user, or `''`. An honest empty extraction is not a
    #: warning: a document that names nothing has no entities, and saying so
    #: every sync would train people to ignore the field.
    warning: str = ""


async def clear_document_links(conn: AsyncConnection, kb_id: str, document_id: str) -> None:
    """Drop one document's chunk↔entity links. RLS scopes the workspace."""
    await conn.execute(
        text("DELETE FROM kb_chunk_entities WHERE kb_id = :kb AND document_id = :doc"),
        {"kb": kb_id, "doc": document_id},
    )


async def gc_orphan_entities(conn: AsyncConnection, kb_id: str) -> None:
    """Delete entities this KB no longer mentions anywhere.

    Scoped to the knowledge base rather than the document: an entity is shared —
    "Acme" is one row however many documents name it — so whether it survives is
    a question about the KB, and asking it per document would either keep every
    entity forever or delete ones another document still links to.

    Relations need no statement of their own: `kb_relations` cascades from both
    endpoints, and a relation whose endpoint was collected is not a relation.
    """
    await conn.execute(
        text(
            "DELETE FROM kb_entities e WHERE e.kb_id = :kb AND NOT EXISTS"
            " (SELECT 1 FROM kb_chunk_entities ce WHERE ce.entity_id = e.id)"
        ),
        {"kb": kb_id},
    )


class GraphWriter:
    """Extract a document's graph and store it (D-K13).

    Never raises for anything the model did or failed to do. By the time this
    runs the chunks are embedded, stored and searchable, so failing the document
    here would mark it `error` while its content is perfectly retrievable — a
    status that is simply untrue. Extraction problems come back as
    `GraphResult.warning`, which the ingest pipeline puts on the document row
    where the user is already looking for this kind of news (P6.2).
    """

    def __init__(self, *, engine: AsyncEngine, models: ModelResolver) -> None:
        self._engine = engine
        self._models = models

    async def clear_document(self, workspace_id: str, kb_id: str, document_id: str) -> None:
        """Forget everything the previous version of this document contributed.

        Links and GC in **one transaction**, so no concurrent read ever sees an
        entity that has been orphaned but not yet collected — which would show up
        in the explorer (P10.3) as a node with no edges and no chunks.
        """
        async with self._engine.begin() as conn:
            await _scope(conn, workspace_id)
            await clear_document_links(conn, kb_id, document_id)
            await gc_orphan_entities(conn, kb_id)

    async def build_document(
        self,
        *,
        workspace_id: str,
        kb_id: str,
        document_id: str,
        chunks: Sequence[GraphChunk],
        graph_profile: str,
        run_id: str | None = None,
        heartbeat: Callable[[], None] | None = None,
    ) -> GraphResult:
        """Extract and store the graph for one document's chunks.

        Assumes `clear_document` has already run for this document — the caller
        does that unconditionally, so doing it again here would be a second
        transaction for a table that is already empty.

        `heartbeat` is the ingest activity's, beaten once per batch (§6.5).
        Batching alone was never enough to stay inside the 90 s window: a
        document of a few thousand chunks is a few hundred model calls, and the
        `graphing` stage report fires once, before the first of them.
        """
        from tamtree_ai.graph_extract import GRAPH_BATCH_SIZE, extract_graph

        if not chunks:
            return GraphResult()
        profile = await self._models.resolve_profile(workspace_id, graph_profile or None)
        if profile is None:
            # Not an exception: the graph is opt-in, the document is already
            # indexed, and "the model profile you named is gone" is a
            # configuration problem the user fixes and re-indexes for.
            logger.warning(
                "graph profile %r not found; document %s was indexed without a graph",
                graph_profile,
                document_id,
            )
            return GraphResult(warning="the model for the knowledge graph wasn't found")

        batches = [
            list(chunks[start : start + GRAPH_BATCH_SIZE])
            for start in range(0, len(chunks), GRAPH_BATCH_SIZE)
        ]
        # Canonical → entity id, accumulated across the whole document. A model
        # naming "Acme" in one batch and relating to it in the next then still
        # resolves, and a name it never listed as an entity still does not — a
        # relation may not conjure a node into existence.
        known: dict[str, str] = {}
        entities = relations = prompt_tokens = completion_tokens = 0
        failed = 0
        first_warning = ""

        for batch in batches:
            if heartbeat is not None:
                heartbeat()
            extraction = await extract_graph(profile, [chunk.text for chunk in batch])
            prompt_tokens += extraction.prompt_tokens
            completion_tokens += extraction.completion_tokens
            if extraction.warning:
                failed += 1
                first_warning = first_warning or extraction.warning
                continue
            if not extraction.entities:
                continue
            written = await self._write_batch(
                workspace_id=workspace_id,
                kb_id=kb_id,
                document_id=document_id,
                batch=batch,
                extraction=extraction,
                known=known,
            )
            entities += written[0]
            relations += written[1]

        await self._ledger_graph(
            workspace_id,
            document_id,
            profile,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            run_id=run_id,
        )
        warning = ""
        if failed:
            warning = (
                f"The knowledge graph is incomplete: {failed} of {len(batches)} passes "
                f"produced nothing ({first_warning})."
            )
        return GraphResult(
            entities=entities,
            relations=relations,
            prompt_tokens=prompt_tokens,
            completion_tokens=completion_tokens,
            warning=warning,
        )

    async def _write_batch(
        self,
        *,
        workspace_id: str,
        kb_id: str,
        document_id: str,
        batch: list[GraphChunk],
        extraction: "GraphExtraction",
        known: dict[str, str],
    ) -> tuple[int, int]:
        """Upsert one call's entities, links and relations. Returns the counts.

        One transaction per batch rather than per document: a long document is
        many model calls over many seconds, and holding a write transaction open
        across all of them would keep a row lock for the length of an ingest.
        """
        entity_count = 0
        relation_count = 0
        async with self._engine.begin() as conn:
            await _scope(conn, workspace_id)
            for entity in extraction.entities:
                if not 0 <= entity.index < len(batch):
                    continue
                entity_id = await self._upsert_entity(
                    conn,
                    workspace_id=workspace_id,
                    kb_id=kb_id,
                    name=entity.name,
                    canonical=entity.canonical,
                    kind=entity.type,
                    description=entity.description,
                )
                entity_count += 1
                # First type wins for a given canonical. The alternative — one
                # entry per (canonical, type) — would make a relation ambiguous
                # exactly when the model was inconsistent about types, which is
                # the case it is least able to resolve.
                known.setdefault(entity.canonical, entity_id)
                await conn.execute(
                    text(
                        "INSERT INTO kb_chunk_entities"
                        " (workspace_id, kb_id, document_id, chunk_id, entity_id)"
                        " VALUES (:ws, :kb, :doc, :chunk, :entity)"
                        " ON CONFLICT (chunk_id, entity_id) DO NOTHING"
                    ),
                    {
                        "ws": workspace_id,
                        "kb": kb_id,
                        "doc": document_id,
                        "chunk": batch[entity.index].id,
                        "entity": entity_id,
                    },
                )
            for relation in extraction.relations:
                source = known.get(relation.source)
                target = known.get(relation.target)
                if source is None or target is None or source == target:
                    continue
                await conn.execute(
                    text(
                        "INSERT INTO kb_relations"
                        " (id, workspace_id, kb_id, source_entity_id, target_entity_id, label)"
                        " VALUES (:id, :ws, :kb, :source, :target, :label)"
                        " ON CONFLICT (kb_id, source_entity_id, target_entity_id, label)"
                        " DO NOTHING"
                    ),
                    {
                        "id": str(uuid7()),
                        "ws": workspace_id,
                        "kb": kb_id,
                        "source": source,
                        "target": target,
                        "label": relation.label,
                    },
                )
                relation_count += 1
        return entity_count, relation_count

    async def _upsert_entity(
        self,
        conn: AsyncConnection,
        *,
        workspace_id: str,
        kb_id: str,
        name: str,
        canonical: str,
        kind: str,
        description: str,
    ) -> str:
        """Find or create one entity, and return its id.

        The **first** description wins, and later mentions only fill an empty one.
        A description is one model's gloss on one passage; letting the last write
        win would make the entity's blurb depend on chunk ordering, which changes
        whenever the chunking settings do. The display `name` is likewise the
        first spelling seen — "Acme" stays "Acme" rather than becoming "ACME"
        because a later passage shouted.
        """
        row = (
            await conn.execute(
                text(
                    "INSERT INTO kb_entities"
                    " (id, workspace_id, kb_id, name, canonical, type, description)"
                    " VALUES (:id, :ws, :kb, :name, :canonical, :type, :description)"
                    " ON CONFLICT (kb_id, canonical, type) DO UPDATE"
                    " SET description = CASE WHEN kb_entities.description = ''"
                    "     THEN EXCLUDED.description ELSE kb_entities.description END"
                    " RETURNING id"
                ),
                {
                    "id": str(uuid7()),
                    "ws": workspace_id,
                    "kb": kb_id,
                    "name": name,
                    "canonical": canonical,
                    "type": kind,
                    "description": description,
                },
            )
        ).one()
        return str(row.id)

    async def _ledger_graph(
        self,
        workspace_id: str,
        document_id: str,
        profile: dict[str, Any],
        *,
        prompt_tokens: int,
        completion_tokens: int,
        run_id: str | None,
    ) -> None:
        """Spend for the extraction calls (BC "Cost"), as one row per document.

        `node_id` is `kb-graph:{document_id}` — distinct from `kb-ingest:` and
        `kb-prep:` so the three costs of one ingest stay separable, and unique per
        document, which is what makes the `IS NOT DISTINCT FROM` dedupe hold
        across the activity's retries exactly as it does for embeddings.

        One row for every call the document took, not one per call: the ledger's
        unit is the work a user asked for, and a 400-chunk document would
        otherwise write 80 rows nobody wants to read.
        """
        if not prompt_tokens and not completion_tokens:
            return
        provider = str(profile.get("provider") or "")
        model = str(profile.get("model") or "")
        try:
            cost = await self._graph_cost(provider, model, prompt_tokens, completion_tokens)
            async with self._engine.begin() as conn:
                await _scope(conn, workspace_id)
                await conn.execute(
                    text(
                        "INSERT INTO usage_ledger (workspace_id, run_id, node_id,"
                        " provider, model, tokens_in, tokens_out, cost_usd)"
                        " SELECT :ws, :run_id, :node_id, :provider, :model, :tin, :tout, :cost"
                        " WHERE NOT EXISTS (SELECT 1 FROM usage_ledger"
                        " WHERE run_id IS NOT DISTINCT FROM :run_id AND node_id = :node_id"
                        " AND workspace_id = :ws)"
                    ),
                    {
                        "ws": workspace_id,
                        "run_id": run_id,
                        "node_id": f"kb-graph:{document_id}",
                        "provider": provider,
                        "model": model,
                        "tin": prompt_tokens,
                        "tout": completion_tokens,
                        "cost": cost,
                    },
                )
        except Exception:
            logger.warning(
                "could not ledger graph spend for document %s", document_id, exc_info=True
            )

    async def _graph_cost(
        self, provider: str, model: str, prompt_tokens: int, completion_tokens: int
    ) -> Decimal:
        """Priced like the summarize call — both directions, because extraction
        bills output tokens too and writing 0 would understate it."""
        from tamtree_ai.pricing import step_cost_usd

        rates = await self._models.resolve_pricing(provider, model)
        if rates is None:
            return Decimal(0)
        return step_cost_usd(
            prompt_tokens,
            completion_tokens,
            input_per_1k=rates["input_per_1k"],
            output_per_1k=rates["output_per_1k"],
        )


async def _scope(conn: AsyncConnection, workspace_id: str) -> None:
    await conn.execute(
        text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
    )
