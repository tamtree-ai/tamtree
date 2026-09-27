"""In-memory adapter (extending the RRF-fallback base) through the §17.5 contract base."""

from typing import Any

from tamtree_plugin_sdk import Chunk, ScoredChunk, VectorStoreAdapterBase
from tamtree_plugin_sdk.testing import VectorStoreAdapterContract


class InMemoryVectorStore(VectorStoreAdapterBase):
    def __init__(self) -> None:
        self._collections: dict[tuple[str, str], dict[str, Chunk]] = {}

    def _rows(self, workspace_id: str, kb_id: str) -> dict[str, Chunk]:
        return self._collections.setdefault((workspace_id, kb_id), {})

    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None:
        self._rows(workspace_id, kb_id)

    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None:
        rows = self._rows(workspace_id, kb_id)
        for chunk in chunks:
            rows[chunk.id] = chunk

    async def delete(
        self,
        workspace_id: str,
        kb_id: str,
        *,
        document_id: str | None = None,
        chunk_ids: list[str] | None = None,
    ) -> None:
        rows = self._rows(workspace_id, kb_id)
        for chunk_id in list(rows):
            chunk = rows[chunk_id]
            if (document_id is not None and chunk.document_id == document_id) or (
                chunk_ids is not None and chunk_id in chunk_ids
            ):
                del rows[chunk_id]

    async def dense_search(
        self,
        workspace_id: str,
        kb_id: str,
        embedding: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
        *,
        metric: str = "cosine",
    ) -> list[ScoredChunk]:
        # Accepted and ignored — this reference store always scores by inner
        # product. That an adapter may do exactly this and stay conformant is
        # what the parameter's default is for (D-K2).
        results = [
            ScoredChunk(
                chunk=chunk,
                score=sum(a * b for a, b in zip(embedding, chunk.embedding, strict=False)),
            )
            for chunk in self._rows(workspace_id, kb_id).values()
            if chunk.embedding is not None
        ]
        results.sort(key=lambda s: (-s.score, s.chunk.id))
        return results[:k]

    async def keyword_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]:
        terms = query.lower().split()
        results = [
            ScoredChunk(chunk=chunk, score=float(hits))
            for chunk in self._rows(workspace_id, kb_id).values()
            if (hits := sum(term in chunk.text.lower() for term in terms)) > 0
        ]
        results.sort(key=lambda s: (-s.score, s.chunk.id))
        return results[:k]


class TestInMemoryVectorStoreContract(VectorStoreAdapterContract):
    def make_adapter(self) -> InMemoryVectorStore:
        return InMemoryVectorStore()
