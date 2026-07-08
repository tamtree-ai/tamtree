"""§6.5 knowledge-ingestion activities (P6.1) for `KbIngestWorkflow`.

This module owns everything Temporal-shaped; the two seams do the work:
`KbStore` (document status machine + config reads) and `Ingestor` (the heavy
fetch → parse → chunk → embed → upsert pipeline). Both live in the server so
the engine never imports the AI/nodes stacks (§20.2).
"""

from temporalio import activity
from temporalio.exceptions import ApplicationError

from tamtree_engine.models import (
    IngestPlan,
    IngestResult,
    KbIngestComplete,
    KbIngestFail,
    KbIngestInput,
)
from tamtree_engine.runtime import RuntimeContext
from tamtree_engine.stores import Ingestor, KbStore

__all__ = ["KbIngestActivities"]


class KbIngestActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    def _kb(self) -> KbStore:
        if self._ctx.knowledge is None:
            raise ApplicationError("worker booted without a KB store", non_retryable=True)
        return self._ctx.knowledge

    def _ingestor(self) -> Ingestor:
        if self._ctx.ingestor is None:
            raise ApplicationError("worker booted without an ingestor", non_retryable=True)
        return self._ctx.ingestor

    @activity.defn
    async def prepare_ingest(self, inp: KbIngestInput) -> IngestPlan:
        """Flip the document to `ingesting` and read the KB + document config
        the heavy activity needs."""
        return await self._kb().prepare_ingest(inp.workspace_id, inp.document_id)

    @activity.defn
    async def run_ingest(self, plan: IngestPlan) -> IngestResult:
        """The heavy pipeline (fetch → parse → chunk → embed → upsert),
        heartbeated by the seam via long start-to-close + retries."""
        return await self._ingestor().ingest(plan)

    @activity.defn
    async def complete_ingest(self, inp: KbIngestComplete) -> None:
        await self._kb().complete_ingest(
            inp.workspace_id, inp.document_id, chunk_count=inp.chunk_count
        )

    @activity.defn
    async def fail_ingest(self, inp: KbIngestFail) -> None:
        await self._kb().fail_ingest(inp.workspace_id, inp.document_id, error=inp.error)
