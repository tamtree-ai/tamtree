"""§17.5 knowledge-indexing seam — the node-facing `Indexer` (P9.1, D-K11).

`ctx.indexing()` is how a node *writes* into a knowledge base, the way
`ctx.knowledge()` is how it reads: the `tamtree.knowledge_upsert` node hands
over text and gets back the documents it landed in. The server binds a concrete
indexer per run (an adapter over `KnowledgeIndexService`, which shares the
chunk→embed→store tail with the built-in ingest), so nodes never import the
engine or the server.

**Everything here is scoped to a knowledge base, and that is the design, not an
omission** (D-K17). There is no raw counterpart — no `embed`, no
`vectorstore_upsert`, no way for a workflow to name an embedding model or
address a vector store on its own. The KB supplies both, so what a pipeline
indexes and what a search reads can never disagree about the vector space; the
drift guard that enforces the pairing (P3.4) sits behind this seam rather than
being something each node has to remember.

Lives in the SDK for the reason `retrieval.py` does: `ExecutionContext.indexing()`
has to name the type, and the SDK may not import any other Tamtree package
(import-linter Rule 5). The engine re-exports the names from `stores.py`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol, runtime_checkable

__all__ = ["IndexItem", "IndexResult", "IndexedItem", "Indexer"]


@dataclass(frozen=True)
class IndexItem:
    """One piece of text on its way into a knowledge base.

    `doc_key` is the idempotency handle: two upserts carrying the same key
    address the same document, and the second **replaces** the first's chunks
    rather than adding to them. Left empty, the implementation derives one from
    the text, which makes a re-run of an unchanged pipeline a no-op instead of a
    KB full of duplicates.

    `is_chunk` says the text has already been split — by `tamtree.knowledge_chunk`
    upstream, or by the author's own Code node — so the indexer must store it as
    it stands instead of re-splitting text that was deliberately shaped.
    """

    text: str
    metadata: dict[str, Any] = field(default_factory=dict)
    doc_key: str = ""
    is_chunk: bool = False


@dataclass(frozen=True)
class IndexedItem:
    """Where one input item landed.

    One per *input* item, in order, so a node can attach the outcome to the item
    it came from without re-deriving the key. Items sharing a `doc_key` merge
    into one document and therefore report the same `document_id` and the same
    `chunk_count` — the count is the whole document's, not this item's share of
    it, because a chunk boundary can fall between two items' text.
    """

    doc_key: str
    document_id: str
    chunk_count: int
    #: True when the document's content and config were unchanged, so nothing
    #: was re-embedded. Worth surfacing rather than hiding: a pipeline that runs
    #: hourly over a slow-moving corpus should be able to see that it cost
    #: nothing.
    skipped: bool = False


@dataclass(frozen=True)
class IndexResult:
    #: Distinct documents written (or skipped), not input items.
    documents: int
    #: Chunks now stored across those documents.
    chunks: int
    items: list[IndexedItem]


@runtime_checkable
class Indexer(Protocol):
    """Write into a knowledge base from inside a run.

    The KB's own chunking strategy, embedding profile, vector store and prep
    config all apply — a node names none of them, which is what makes an indexed
    document indistinguishable from one the built-in ingest produced.

    `run_id` / `workflow_id` / `node_id` are provenance, recorded on the
    document so the KB can say which pipeline fed it (P9.3), and attribution:
    a redaction performed here belongs to a run, unlike the built-in ingest's,
    so it reaches that run's trust status.

    Tenant scoping is not the node's responsibility and not negotiable: the
    implementation scopes every write by `workspace_id`, so a stale or forged
    `kb_id` yields a "not found" error rather than another tenant's knowledge
    base (BC3).
    """

    async def upsert(
        self,
        workspace_id: str,
        kb_id: str,
        items: list[IndexItem],
        *,
        run_id: str = "",
        workflow_id: str = "",
        node_id: str = "",
    ) -> IndexResult: ...
