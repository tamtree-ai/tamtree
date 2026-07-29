"""P6.2 managed `knowledge.search` tool (§17.6 ToolRuntime path).

A native tool agents call as `knowledge.search(kb_id, query, k, mode, threshold,
filters)`. Since P1.2 this module owns only the *tool* concerns — argument
coercion, and turning outcomes into a `ToolResult` an agent can read — while the
retrieval itself lives in `KnowledgeRetrievalService` (D-K10), shared with the
search endpoint, the RAG flow node and agent wiring.

Retrieved chunk ids travel back in the result so the step record can capture
them for the groundedness guardrail, which is a live consumer: the ids are the
ranked hits after the score floor, in rank order.

Retriever config (P6.7) is a KB default that each call may override, resolved by
the service:

- `k` — clamped to 1..50; falls back to the KB's `retriever_top_k`.
- `mode` — `hybrid | dense | keyword`; falls back to the KB's `retriever_mode`.
- `filters` — metadata equality map; **merged over** the KB's default filters
  (per-call keys win) and passed to the adapter's candidate query.
- `threshold` — a minimum score; falls back to the KB's `retriever_min_score`.
  Applied as a post-filter on the returned score (mode-dependent scale).
"""

import time
from typing import Any

from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine.stores import ModelResolver
from tamtree_sdk import PluginRegistry
from tamtree_sdk.tools import BinaryPutter, ToolLimits, ToolResult, ToolSpec

from tamtree_server.knowledge_retrieval import (
    KnowledgeBaseNotFoundError,
    KnowledgeRetrievalService,
)

__all__ = ["KnowledgeSearchRuntime"]

ENTRYPOINT = "knowledge.search"


class KnowledgeSearchRuntime:
    """`ToolRuntime` for the managed knowledge.search native tool."""

    name = ENTRYPOINT

    def __init__(
        self, *, engine: AsyncEngine, registry: PluginRegistry, models: ModelResolver
    ) -> None:
        self._retrieval = KnowledgeRetrievalService(engine=engine, registry=registry, models=models)

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: BinaryPutter | None = None,
    ) -> ToolResult:
        start = time.monotonic()
        kb_id = str(input.get("kb_id") or input.get("kb") or "")
        query = str(input.get("query") or "")
        if not kb_id or not query:
            return self._fail("kb_id and query are required", start)

        try:
            result = await self._retrieval.search(
                workspace_id,
                kb_id,
                query,
                k=_maybe_number(input.get("k")),
                mode=str(input.get("mode") or "") or None,
                filters=input.get("filters") if isinstance(input.get("filters"), dict) else None,
                threshold=_maybe_float(input.get("threshold")),
            )
        except KnowledgeBaseNotFoundError as error:
            return self._fail(str(error), start)
        except Exception as error:  # surface as a tool error, not a crash
            return self._fail(str(error), start)

        chunks = [
            {
                "id": chunk.id,
                "text": chunk.text,
                "score": chunk.score,
                "document_id": chunk.document_id,
                "ord": chunk.ord,
            }
            for chunk in result.chunks
        ]
        output: dict[str, Any] = {
            "chunks": chunks,
            "chunk_ids": list(result.chunk_ids),  # per-step capture (groundedness)
        }
        return ToolResult(ok=True, output=output, error=None, duration_ms=_elapsed_ms(start))

    def _fail(self, message: str, start: float) -> ToolResult:
        return ToolResult(ok=False, output=None, error=message, duration_ms=_elapsed_ms(start))


def _maybe_number(value: object) -> int | None:
    """A tool argument that should be an int. Anything unparseable becomes None
    so the service falls back to the KB default — a bad `k` from a model is not
    worth failing an otherwise valid search over."""
    if isinstance(value, bool) or not isinstance(value, (int, float, str)):
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _maybe_float(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    return float(value)


def _elapsed_ms(start: float) -> int:
    return int((time.monotonic() - start) * 1000)
