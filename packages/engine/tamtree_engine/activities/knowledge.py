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

from tamtree_engine.activities.boundary import (
    run_error_boundary,
    worker_misconfigured,
)
from tamtree_engine.models import (
    IngestPlan,
    IngestResult,
    KbIngestComplete,
    KbIngestFail,
    KbIngestInput,
    KbStrandedSweepInput,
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
            raise worker_misconfigured("a KB store")
        return self._ctx.knowledge

    def _ingestor(self) -> Ingestor:
        if self._ctx.ingestor is None:
            raise worker_misconfigured("an ingestor")
        return self._ctx.ingestor

    @activity.defn
    @run_error_boundary
    async def prepare_ingest(self, inp: KbIngestInput) -> IngestPlan:
        """Flip the document to `ingesting` and read the KB + document config
        the heavy activity needs."""
        return await self._kb().prepare_ingest(inp.workspace_id, inp.document_id)

    @activity.defn
    @run_error_boundary
    async def run_ingest(self, plan: IngestPlan) -> IngestResult:
        """The heavy pipeline (fetch → parse → chunk → embed → upsert).

        `heartbeat` is handed over the same way `run_composer_turn` and
        `run_crew_segment` hand theirs (§20.2 / Rule 4): the pipeline lives in
        the server, so it cannot call `activity.heartbeat` itself.

        This docstring used to claim the pipeline was "heartbeated by the seam"
        while nothing in the ingest path called it, which made the activity's
        real ceiling the 90 s heartbeat window rather than the 30-minute
        `start_to_close` the workflow declares. A 20 MB PDF hit that as a bare
        `Heartbeat timeout`, three attempts running.
        """
        return await self._ingestor().ingest(plan, heartbeat=activity.heartbeat)

    @activity.defn
    @run_error_boundary
    async def complete_ingest(self, inp: KbIngestComplete) -> None:
        await self._kb().complete_ingest(
            inp.workspace_id, inp.document_id, chunk_count=inp.chunk_count
        )

    @activity.defn
    @run_error_boundary
    async def pending_children(self, inp: KbIngestInput) -> list[str]:
        """Knowledge indexing 1.3: the documents this one discovered that still
        wait for an ingest of their own."""
        return await self._kb().pending_children(inp.workspace_id, inp.document_id)

    @activity.defn
    @run_error_boundary
    async def advance_rebuild(self, inp: KbIngestInput) -> list[str]:
        """Knowledge indexing 2.3: after a document's ingest ends, move its
        knowledge base's rebuild on — swap when every document is in, retire
        the old generation — and return the documents to start again (the
        catch-up). Nothing to do for an ingestor that does not rebuild."""
        advance = getattr(self._ingestor(), "advance_rebuild", None)
        if advance is None:
            return []
        return list(await advance(inp.workspace_id, inp.document_id))

    @activity.defn
    @run_error_boundary
    async def advance_rebuilds(self, inp: KbStrandedSweepInput) -> KbSyncScan:
        """Knowledge indexing 2.3/2.4, from the stranded sweep: advance every
        running rebuild (one whose last document's own advance was lost) and
        retry the collections a drop failed to remove."""
        advance = getattr(self._ingestor(), "advance_rebuilds", None)
        if advance is None:
            return KbSyncScan()
        return KbSyncScan(kbs=await advance(limit=inp.max_documents))

    @activity.defn
    @run_error_boundary
    async def fail_ingest(self, inp: KbIngestFail) -> None:
        await self._kb().fail_ingest(inp.workspace_id, inp.document_id, error=inp.error)

    @activity.defn
    @run_error_boundary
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
    @run_error_boundary
    async def scan_stranded_documents(self, inp: KbStrandedSweepInput) -> KbSyncScan:
        """Knowledge indexing 1.4: documents left `pending` or `ingesting` —
        an ingest whose start failed after its row committed, a worker that died
        mid-pass. Empty without the scan seam, like `scan_due_kbs`."""
        if self._ctx.kb_sync is None:
            return KbSyncScan()
        kbs = await self._ctx.kb_sync.scan_stranded(
            now=datetime.now(UTC), older_than_s=inp.older_than_s, limit=inp.max_documents
        )
        return KbSyncScan(kbs=kbs)

    @activity.defn
    @run_error_boundary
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
