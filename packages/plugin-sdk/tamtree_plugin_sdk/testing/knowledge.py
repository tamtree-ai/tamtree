"""`InMemoryKnowledgeProvider` — a `KnowledgeProvider` over a dict (2.12.0).

For tests that need a provider-backed knowledge base without a service behind it,
and as the reference `KnowledgeProviderContract` runs against. It implements every
optional Protocol, so a test can exercise ingest, delete and health through one
object; a test that needs a provider *without* one subclasses and deletes it.

"Search" is term overlap, not ranking: the point is to exercise what sits around
a provider (backing dispatch, payload shaping, isolation), and ranking quality is
proved against real stores elsewhere.
"""

from __future__ import annotations

import re
from typing import Any, ClassVar

from tamtree_plugin_sdk.knowledge_provider import (
    IngestDocument,
    IngestOutcome,
    ProviderCapabilities,
    ProviderHealth,
    RetrievalRequest,
)
from tamtree_plugin_sdk.retrieval import (
    Citation,
    RetrievalPayload,
    RetrievalUsed,
    RetrievedChunk,
)

__all__ = ["InMemoryKnowledgeProvider"]

_WORD = re.compile(r"\w+")


def _terms(text: str) -> set[str]:
    return {word.lower() for word in _WORD.findall(text)}


class InMemoryKnowledgeProvider:
    """One chunk per ingested document, keyed by `(workspace_id, kb_id)`."""

    name: ClassVar[str] = "memory"

    def __init__(self) -> None:
        self.capabilities = ProviderCapabilities(filters=True, ingest=True)
        self._docs: dict[tuple[str, str], dict[str, IngestDocument]] = {}
        self.requests: list[RetrievalRequest] = []

    async def search(self, request: RetrievalRequest) -> RetrievalPayload:
        self.requests.append(request)
        wanted = _terms(" ".join([request.query, *request.variants]))
        scored: list[tuple[float, IngestDocument]] = []
        for doc in self._docs.get((request.workspace_id, request.kb_id), {}).values():
            if any(doc.metadata.get(key) != value for key, value in request.filters.items()):
                continue
            overlap = len(wanted & _terms(self._text(doc)))
            if overlap:
                scored.append((overlap / max(len(wanted), 1), doc))
        scored.sort(key=lambda pair: (-pair[0], pair[1].document_id))
        if request.threshold is not None:
            scored = [pair for pair in scored if pair[0] >= request.threshold]
        chunks = [
            RetrievedChunk(
                id=f"{doc.document_id}:0",
                document_id=doc.document_id,
                document_title=doc.title,
                ord=0,
                text=self._text(doc),
                score=score,
                metadata=dict(doc.metadata),
                citation=Citation(uri=doc.uri, title=doc.title, provider_doc_id=doc.document_id),
            )
            for score, doc in scored[: request.k]
        ]
        return RetrievalPayload(
            chunks=chunks,
            chunk_ids=[chunk.id for chunk in chunks],
            used=RetrievalUsed(mode="provider", k=request.k, alpha=None),
        )

    async def ingest(
        self, workspace_id: str, kb_id: str, docs: list[IngestDocument]
    ) -> list[IngestOutcome]:
        store = self._docs.setdefault((workspace_id, kb_id), {})
        outcomes: list[IngestOutcome] = []
        for doc in docs:
            try:
                self._text(doc)
            except UnicodeDecodeError as error:
                outcomes.append(IngestOutcome(document_id=doc.document_id, error=str(error)))
                continue
            store[doc.document_id] = doc
            outcomes.append(
                IngestOutcome(
                    document_id=doc.document_id, provider_doc_id=doc.document_id, chunk_count=1
                )
            )
        return outcomes

    async def delete(self, workspace_id: str, kb_id: str, doc_ids: list[str]) -> None:
        store = self._docs.get((workspace_id, kb_id), {})
        for doc_id in doc_ids:
            store.pop(doc_id, None)

    async def health(self) -> ProviderHealth:
        return ProviderHealth(ok=True, latency_ms=0.0)

    def seed(self, workspace_id: str, kb_id: str, texts: dict[str, str], **metadata: Any) -> None:
        """Synchronous seeding for tests that are not exercising `ingest`."""
        store = self._docs.setdefault((workspace_id, kb_id), {})
        for doc_id, text in texts.items():
            store[doc_id] = IngestDocument(
                document_id=doc_id,
                title=doc_id,
                mime_type="text/plain",
                content=text.encode(),
                metadata=dict(metadata),
            )

    @staticmethod
    def _text(doc: IngestDocument) -> str:
        return doc.content.decode("utf-8")
