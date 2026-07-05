"""§17.5 Vector store adapter — tenant isolation is unbypassable by construction.

Every method takes `workspace_id` and `kb_id`; an adapter that ignores them
fails the contract-test tenant-leakage suite. `VectorStoreAdapterBase`
provides the hybrid fallback: dense + keyword fused with RRF (k=60) when
`capabilities.native_hybrid` is False.
"""

from abc import ABC, abstractmethod
from typing import Any, Protocol, runtime_checkable

from pydantic import BaseModel, Field

RRF_K = 60


class Chunk(BaseModel):
    id: str
    document_id: str
    ord: int
    text: str
    embedding: list[float] | None
    metadata: dict[str, Any] = Field(default_factory=dict)


class ScoredChunk(BaseModel):
    chunk: Chunk
    score: float


class AdapterCapabilities(BaseModel):
    native_hybrid: bool = False
    native_keyword: bool = False


@runtime_checkable
class VectorStoreAdapter(Protocol):
    capabilities: AdapterCapabilities

    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None: ...

    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None: ...

    async def delete(
        self,
        workspace_id: str,
        kb_id: str,
        *,
        document_id: str | None = None,
        chunk_ids: list[str] | None = None,
    ) -> None: ...

    async def dense_search(
        self,
        workspace_id: str,
        kb_id: str,
        embedding: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]: ...

    async def keyword_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]: ...

    async def hybrid_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        embedding: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]: ...


def rrf_fuse(
    rankings: list[list[ScoredChunk]], *, k: int = RRF_K, top_k: int | None = None
) -> list[ScoredChunk]:
    """Reciprocal-rank fusion: score(c) = Σ over rankings 1/(k + rank_c), rank starting at 1.

    Ties break deterministically on chunk id.
    """
    scores: dict[str, float] = {}
    chunks: dict[str, Chunk] = {}
    for ranking in rankings:
        for rank, scored in enumerate(ranking, start=1):
            scores[scored.chunk.id] = scores.get(scored.chunk.id, 0.0) + 1.0 / (k + rank)
            chunks.setdefault(scored.chunk.id, scored.chunk)
    fused = [ScoredChunk(chunk=chunks[cid], score=score) for cid, score in scores.items()]
    fused.sort(key=lambda s: (-s.score, s.chunk.id))
    return fused if top_k is None else fused[:top_k]


class VectorStoreAdapterBase(ABC):
    """Base class adapters may extend; supplies the RRF hybrid fallback."""

    capabilities: AdapterCapabilities = AdapterCapabilities()

    @abstractmethod
    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None: ...

    @abstractmethod
    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None: ...

    @abstractmethod
    async def delete(
        self,
        workspace_id: str,
        kb_id: str,
        *,
        document_id: str | None = None,
        chunk_ids: list[str] | None = None,
    ) -> None: ...

    @abstractmethod
    async def dense_search(
        self,
        workspace_id: str,
        kb_id: str,
        embedding: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]: ...

    @abstractmethod
    async def keyword_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]: ...

    async def hybrid_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        embedding: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]:
        if self.capabilities.native_hybrid:
            raise NotImplementedError(
                "adapter declares native_hybrid=True; it must override hybrid_search()"
            )
        dense = await self.dense_search(workspace_id, kb_id, embedding, k, filters)
        keyword = await self.keyword_search(workspace_id, kb_id, query, k, filters)
        return rrf_fuse([dense, keyword], top_k=k)
