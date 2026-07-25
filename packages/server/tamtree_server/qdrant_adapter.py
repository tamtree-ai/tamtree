"""P6.3 Qdrant `VectorStoreAdapter` (§17.5) — an external, horizontally-scalable
vector store a workspace can point a KB at instead of the built-in pgvector.

Registered as a first-party plugin via `tamtree.plugins`, but only when
`configure(url=...)` has run at boot AND `qdrant-client` is importable
(shipped as the optional `tamtree-server[qdrant]` extra). When either is absent
`register()` is a no-op, so the default pgvector-only install is unaffected and
`qdrant-client` never imports at module load — the entry point stays cheap.

**Tenant isolation is by construction.** Postgres RLS does not reach an external
store, so isolation is enforced through the collection namespace: every KB lives
in its own collection `tt-{workspace_id}-{kb_id}`. A caller scoped to workspace B
that forges workspace A's `kb_id` addresses `tt-{B}-{kb_A}`, which was never
created, so every read returns `[]` and every write is a no-op — the same
guarantee RLS gives pgvector, expressed as a naming invariant.

**Point ids.** Qdrant point ids must be an unsigned int or a UUID, so each chunk
id maps deterministically to `uuid5(_POINT_NS, chunk.id)`. The original chunk id,
document id, ord, text and metadata all ride in the point payload; searches
reconstruct `Chunk` from the payload, never from the point id.

Capabilities: `native_hybrid=False`, `native_keyword=False`. Hybrid therefore
uses the base class's RRF (k=60) fallback over dense + keyword. Keyword is
*filter-grade*, not BM25: a full-text payload index on `text` supplies unscored
candidates through one `MatchText` clause per query token, OR'd via `should`
(a single multi-word `MatchText` ANDs its tokens, zeroing recall whenever the
terms span chunks); candidates are then ranked in Python by query-token
occurrence, ties on chunk id. Good enough to fuse into hybrid recall; callers
wanting production lexical scoring stay on pgvector's tsvector path.
"""

from __future__ import annotations

import re
import uuid
from collections.abc import Sequence
from typing import TYPE_CHECKING, Any

from tamtree_sdk import PluginRegistry
from tamtree_sdk.groups import GROUP_VECTOR_STORES
from tamtree_sdk.vectorstore import (
    AdapterCapabilities,
    Chunk,
    ScoredChunk,
    VectorStoreAdapterBase,
)

if TYPE_CHECKING:
    from qdrant_client import AsyncQdrantClient

__all__ = ["QdrantAdapter", "configure", "register"]

# Stable namespace for chunk-id -> Qdrant point-id (uuid5) mapping. Fixed for all
# time: changing it would orphan every previously-written point.
_POINT_NS = uuid.UUID("6f9b8d2e-1c3a-5e47-9a10-7d2f4b8c1e30")

_TOKEN_RE = re.compile(r"[a-z0-9]+")

_url: str | None = None
_api_key: str | None = None


def configure(*, url: str | None, api_key: str | None = None) -> None:
    """Called from API/worker boot before ``registry.discover()`` (mirrors
    `pgvector_adapter.configure`). A falsy `url` leaves Qdrant unregistered.

    Deprecated (§17.8 M1, §20.3): these module globals only work because this
    file sits inside `tamtree_server` and boot can import it directly. Once the
    adapter is extracted to its own distribution it reads
    `registry.host.setting()` for `TAMTREE_QDRANT_URL` / `TAMTREE_QDRANT_API_KEY`
    instead — both are on the host settings allowlist for exactly that reason.
    Kept until then so the extraction is one behaviour-neutral change, not two.
    """
    global _url, _api_key
    _url = url or None
    _api_key = api_key or None


def register(registry: PluginRegistry) -> None:
    if _url is None:
        return
    try:  # optional extra — absent in the default install
        import qdrant_client  # noqa: F401
    except ImportError:
        return
    registry.register(
        GROUP_VECTOR_STORES,
        "qdrant",
        QdrantAdapter(_url, _api_key),
        plugin="tamtree-server",
    )


def _tokenize(text: str) -> list[str]:
    """WORD-style tokens (lowercased alphanumerics), matching the Qdrant text
    index's tokenizer closely enough to rank the points it returns."""
    return _TOKEN_RE.findall(text.lower())


class QdrantAdapter(VectorStoreAdapterBase):
    """Qdrant adapter — one collection per (workspace, kb)."""

    name = "qdrant"
    capabilities = AdapterCapabilities(native_hybrid=False, native_keyword=False)

    def __init__(self, url: str, api_key: str | None) -> None:
        self._url = url
        self._api_key = api_key
        self._client_obj: AsyncQdrantClient | None = None

    @property
    def _client(self) -> AsyncQdrantClient:
        """Lazily construct the async client (construction does not connect, so
        this is safe to build once per adapter and reuse)."""
        if self._client_obj is None:
            from qdrant_client import AsyncQdrantClient

            self._client_obj = AsyncQdrantClient(url=self._url, api_key=self._api_key)
        return self._client_obj

    @staticmethod
    def _collection(workspace_id: str, kb_id: str) -> str:
        return f"tt-{workspace_id}-{kb_id}"

    @staticmethod
    def _point_id(chunk_id: str) -> str:
        return str(uuid.uuid5(_POINT_NS, chunk_id))

    async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None:
        """Create the KB's collection (cosine) if missing. A width change only
        happens on a reindex; drop and recreate so the vector size matches."""
        from qdrant_client import models as qm

        coll = self._collection(workspace_id, kb_id)
        client = self._client
        if await client.collection_exists(coll):
            info = await client.get_collection(coll)
            size = getattr(info.config.params.vectors, "size", None)
            if size == dim:
                return
            await client.delete_collection(coll)
        await client.create_collection(
            coll,
            vectors_config=qm.VectorParams(size=dim, distance=qm.Distance.COSINE),
        )
        # Full-text index over `text` powers the filter-grade keyword candidate fetch.
        await client.create_payload_index(
            coll,
            field_name="text",
            field_schema=qm.TextIndexParams(
                type=qm.TextIndexType.TEXT,
                tokenizer=qm.TokenizerType.WORD,
                min_token_len=2,
                max_token_len=30,
                lowercase=True,
            ),
        )

    async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None:
        from qdrant_client import models as qm

        points = [
            qm.PointStruct(
                id=self._point_id(chunk.id),
                vector=list(chunk.embedding),
                payload={
                    "chunk_id": chunk.id,
                    "document_id": chunk.document_id,
                    "ord": chunk.ord,
                    "text": chunk.text,
                    "metadata": chunk.metadata,
                },
            )
            for chunk in chunks
            if chunk.embedding is not None  # a vector store has nothing to store otherwise
        ]
        if not points:
            return
        coll = self._collection(workspace_id, kb_id)
        client = self._client
        # Missing collection = a (workspace, kb) that was never established for
        # this caller (e.g. a forged kb_id): no-op, never auto-create (§7.1).
        if not await client.collection_exists(coll):
            return
        # wait=True so a subsequent search in the same request sees the writes.
        await client.upsert(coll, points=points, wait=True)

    async def delete(
        self,
        workspace_id: str,
        kb_id: str,
        *,
        document_id: str | None = None,
        chunk_ids: list[str] | None = None,
    ) -> None:
        from qdrant_client import models as qm

        coll = self._collection(workspace_id, kb_id)
        client = self._client
        if not await client.collection_exists(coll):
            return
        if chunk_ids is not None:
            selector: Any = qm.PointIdsList(points=[self._point_id(cid) for cid in chunk_ids])
        elif document_id is not None:
            selector = qm.FilterSelector(
                filter=qm.Filter(
                    must=[
                        qm.FieldCondition(key="document_id", match=qm.MatchValue(value=document_id))
                    ]
                )
            )
        else:  # neither filter — purge the whole KB (empty filter matches all points)
            selector = qm.FilterSelector(filter=qm.Filter())
        await client.delete(coll, points_selector=selector, wait=True)

    async def dense_search(
        self,
        workspace_id: str,
        kb_id: str,
        embedding: list[float],
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]:
        from qdrant_client import models as qm

        coll = self._collection(workspace_id, kb_id)
        client = self._client
        if not await client.collection_exists(coll):
            return []
        conditions = _metadata_conditions(filters)
        resp = await client.query_points(
            coll,
            query=list(embedding),
            limit=k,
            with_payload=True,
            query_filter=qm.Filter(must=conditions) if conditions else None,
        )
        return [
            ScoredChunk(chunk=_chunk_from_payload(p.payload), score=float(p.score))
            for p in resp.points
        ]

    async def keyword_search(
        self,
        workspace_id: str,
        kb_id: str,
        query: str,
        k: int,
        filters: dict[str, Any] | None = None,
    ) -> list[ScoredChunk]:
        from qdrant_client import models as qm

        coll = self._collection(workspace_id, kb_id)
        client = self._client
        if not await client.collection_exists(coll):
            return []
        tokens = _tokenize(query)
        if not tokens:
            return []
        # Filter-grade candidate fetch: any-token presence, unscored. One
        # MatchText per token OR'd via `should`; a single multi-word MatchText
        # would AND the tokens and miss chunks matching only some of them. The
        # token-OR is nested as a *required* sub-filter in `must` so it stays
        # mandatory alongside the P6.7 metadata equality conditions (a top-level
        # `should` next to `must` would go optional).
        token_or = qm.Filter(
            should=[
                qm.FieldCondition(key="text", match=qm.MatchText(text=token)) for token in tokens
            ]
        )
        points, _next = await client.scroll(
            coll,
            scroll_filter=qm.Filter(must=[token_or, *_metadata_conditions(filters)]),
            limit=max(k * 4, 20),
            with_payload=True,
            with_vectors=False,
        )
        # …then rank in Python by query-token occurrence, ties broken on chunk id.
        ranked = sorted(
            points,
            key=lambda p: (-_token_score(p.payload, tokens), _payload_chunk_id(p.payload)),
        )
        return [
            ScoredChunk(
                chunk=_chunk_from_payload(p.payload),
                score=float(_token_score(p.payload, tokens)),
            )
            for p in ranked[:k]
        ]


def _metadata_conditions(filters: dict[str, Any] | None) -> list[Any]:
    """`FieldCondition`s for a metadata equality filter (P6.7). Chunk metadata
    rides in the `metadata` payload sub-object, so keys address `metadata.<key>`;
    each entry is an exact `MatchValue`. Empty/None filter = no conditions."""
    if not filters:
        return []
    from qdrant_client import models as qm

    return [
        qm.FieldCondition(key=f"metadata.{key}", match=qm.MatchValue(value=value))
        for key, value in filters.items()
    ]


def _token_score(payload: Any, tokens: Sequence[str]) -> int:
    text = str((payload or {}).get("text", "")).lower()
    return sum(text.count(token) for token in tokens)


def _payload_chunk_id(payload: Any) -> str:
    return str((payload or {}).get("chunk_id", ""))


def _chunk_from_payload(payload: Any) -> Chunk:
    pl = payload or {}
    return Chunk(
        id=str(pl["chunk_id"]),
        document_id=str(pl["document_id"]),
        ord=int(pl["ord"]),
        text=str(pl["text"]),
        embedding=None,
        metadata=pl.get("metadata") or {},
    )
