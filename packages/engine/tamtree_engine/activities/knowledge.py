"""§6.5 knowledge-ingestion activities (P6.1) for `KbIngestWorkflow`, plus the
D-K7 re-sync sweep's two.

This module owns everything Temporal-shaped; the seams do the work: `KbStore`
(document status machine + config reads), `Ingestor` (the heavy fetch → parse →
chunk → embed → upsert pipeline) and `KbSyncScanner` (which KBs are due). All
three live in the server so the engine never imports the AI/nodes stacks
(§20.2).
"""

from datetime import UTC, datetime

from temporalio import activity
from temporalio.exceptions import ApplicationError

from tamtree_engine.models import (
    IngestPlan,
    IngestResult,
    KbIngestComplete,
    KbIngestFail,
    KbIngestInput,
    KbSyncScan,
    KbSyncSweepInput,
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

    @activity.defn
    async def scan_due_kbs(self, inp: KbSyncSweepInput) -> KbSyncScan:
        """P6.1 (D-K7): which knowledge bases are due a re-sync, and which of
        their documents can be re-fetched.

        A worker booted without the scan seam — the CLI local runner, the
        kernel smoke — has nothing to sweep and reports an empty scan rather
        than failing the schedule, matching the retention and partition ticks.
        """
        if self._ctx.kb_sync is None:
            return KbSyncScan()
        kbs = await self._ctx.kb_sync.scan_due(now=datetime.now(UTC), limit=inp.max_kbs)
        return KbSyncScan(kbs=kbs)

    @activity.defn
    async def mark_kbs_synced(self, inp: KbSyncScan) -> int:
        """Stamp `last_synced_at` on the KBs this tick enqueued.

        Deliberately a second activity rather than part of the scan: stamping
        before the ingests are started would drop a whole period of freshness
        if the sweep died in between, whereas stamping after can at worst
        re-enqueue documents the hash skip then completes without embedding.
        """
        if self._ctx.kb_sync is None or not inp.kbs:
            return 0
        return await self._ctx.kb_sync.mark_synced(now=datetime.now(UTC), kbs=inp.kbs)
