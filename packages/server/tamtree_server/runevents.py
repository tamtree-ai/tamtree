"""OB-T1 (WS7): the §17.4 lifecycle stream, persisted.

Redis is the live transport and stays that way (§6.10) — but its stream
expires 24 h after the run's terminal event, and with it every think / act /
observe / guardrail the agent produced. `PersistentRunEventSink` composes with
`RedisRunEventStream` at the point the worker (and the API) wires its
`EventPublisher`: publish to Redis first — the live surface must not wait on
Postgres — then buffer the row and flush it to the month-partitioned
`run_events` table (OB-D1).

**Fail-soft, always.** Observability never fails a run: a Postgres hiccup logs
and drops the buffered rows, exactly the philosophy `telemetry.py` documents.
The live stream and the run itself are unaffected.

**Replay-safe (§19).** Every `publish` call site is inside a Temporal activity
or an HTTP handler — never a workflow body — so nothing here touches workflow
history. Verified against `activities/pipeline.py`, `activities/guardrails.py`
and `v1.py`; `workflows.py` never publishes.

**Token deltas are never persisted** (OB-D1/TD3): they are best-effort pub/sub
frames excluded from replay, and the assembled text is already in the step
output.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections.abc import AsyncIterator, Iterable
from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import ObjectStore
from tamtree_sdk.events import RunEvent, TokenEvent

from tamtree_server.events import TERMINAL_EVENTS, RedisRunEventStream
from tamtree_server.telemetry import record_llm_call

__all__ = [
    "CAPTURE_SETTING",
    "DEFAULT_RETENTION_DAYS",
    "MAX_RETENTION_DAYS",
    "MIN_RETENTION_DAYS",
    "PERSISTED_COLUMNS",
    "RETENTION_SETTING",
    "PersistentRunEventSink",
    "PgTraceStore",
]

logger = logging.getLogger("tamtree.runevents")

RETENTION_SETTING = "trace_retention_days"
CAPTURE_SETTING = "trace_capture_prompts"
DEFAULT_RETENTION_DAYS = 30
MIN_RETENTION_DAYS = 1
MAX_RETENTION_DAYS = 365

# Promoted out of `payload` so the read API can filter without a jsonb scan.
PERSISTED_COLUMNS = ("member", "iteration", "step_id")

_INSERT = (
    "INSERT INTO run_events"
    " (workspace_id, run_id, seq, event, member, iteration, step_id, payload)"
    " VALUES (:workspace_id, :run_id, :seq, :event, :member, :iteration, :step_id,"
    " CAST(:payload AS jsonb))"
)


def _row(event: RunEvent, workspace_id: str) -> dict[str, Any]:
    """One `run_events` row from a seq-stamped event."""
    return {
        "workspace_id": workspace_id,
        "run_id": event.run_id,
        "seq": event.seq,
        "event": event.event,
        "member": getattr(event, "member", None),
        "iteration": getattr(event, "iteration", None),
        "step_id": getattr(event, "step_id", None),
        "payload": event.model_dump_json(),
    }


class PersistentRunEventSink:
    """`EventPublisher` that publishes live *and* persists (OB-D1).

    Buffered: rows flush when the buffer fills, when `flush_interval_s` has
    elapsed since the last flush, or immediately on an event the user is
    waiting to see survive — a terminal event or an `awaiting_human` pause,
    which can park a run for hours with rows still in memory. `close_run`
    flushes too, so nothing is stranded when a run ends.
    """

    def __init__(
        self,
        inner: RedisRunEventStream,
        engine: AsyncEngine,
        *,
        batch_size: int = 32,
        flush_interval_s: float = 2.0,
    ) -> None:
        self._inner = inner
        self._engine = engine
        self._batch_size = batch_size
        self._flush_interval_s = flush_interval_s
        self._buffer: list[dict[str, Any]] = []
        self._last_flush = time.monotonic()
        self._lock: asyncio.Lock | None = None

    def _get_lock(self) -> asyncio.Lock:
        # Built lazily: the sink is constructed at boot, before the worker's
        # event loop exists.
        if self._lock is None:
            self._lock = asyncio.Lock()
        return self._lock

    async def publish(self, event: RunEvent, *, workspace_id: str) -> str:
        entry_id, stamped = await self._inner.publish_stamped(event, workspace_id=workspace_id)
        if stamped.event == "token":  # TD3: deltas are never persisted
            return entry_id
        async with self._get_lock():
            self._buffer.append(_row(stamped, workspace_id))
            due = (
                len(self._buffer) >= self._batch_size
                or stamped.event in TERMINAL_EVENTS
                or stamped.event == "awaiting_human"
                or (time.monotonic() - self._last_flush) >= self._flush_interval_s
            )
            if due:
                await self._flush_locked()
        return entry_id

    async def publish_token(self, event: TokenEvent) -> None:
        await self._inner.publish_token(event)

    async def close_run(self, run_id: str) -> None:
        async with self._get_lock():
            await self._flush_locked()
        await self._inner.close_run(run_id)

    async def flush(self) -> None:
        """Drain the buffer now (tests, shutdown)."""
        async with self._get_lock():
            await self._flush_locked()

    # -- reader side: pure delegation, so the sink is substitutable wherever
    # the API holds a `RunEventStream` (the SSE route).

    def subscribe(
        self, run_id: str, last_event_id: str | None = None, *, block_ms: int = 1_000
    ) -> AsyncIterator[tuple[str, RunEvent]]:
        return self._inner.subscribe(run_id, last_event_id, block_ms=block_ms)

    def subscribe_with_tokens(
        self, run_id: str, last_event_id: str | None = None, *, block_ms: int = 1_000
    ) -> AsyncIterator[tuple[str, RunEvent]]:
        return self._inner.subscribe_with_tokens(run_id, last_event_id, block_ms=block_ms)

    async def _flush_locked(self) -> None:
        """Write and clear the buffer. Never raises: the rows are dropped and
        the failure logged, because a trace row must not fail a run."""
        if not self._buffer:
            return
        pending, self._buffer = self._buffer, []
        self._last_flush = time.monotonic()
        by_workspace: dict[str, list[dict[str, Any]]] = {}
        for row in pending:
            by_workspace.setdefault(row["workspace_id"], []).append(row)
        try:
            async with self._engine.begin() as conn:
                for workspace_id, rows in by_workspace.items():
                    # RLS: the policy column is checked on INSERT too, so the
                    # setting is set inside the writing transaction (§7).
                    await conn.execute(
                        text("SELECT set_config('app.workspace_id', :ws, true)"),
                        {"ws": workspace_id},
                    )
                    await conn.execute(text(_INSERT), rows)
        except Exception:
            logger.warning(
                "run_events flush failed; dropped %d trace row(s)", len(pending), exc_info=True
            )
        _emit_llm_spans(pending)


def _emit_llm_spans(rows: list[dict[str, Any]]) -> None:
    """OB-T3: each captured model call as a `gen_ai.chat` span under its step.

    Emitted here rather than from `PostgresRunStore` because `llm_call` data
    reaches the server on the event stream, not through the run store — and
    this flush is activity-side, so the §19 replay-safety rule still holds.
    Runs after the DB write and independently of it: a Postgres hiccup must not
    also cost the operator their trace export.
    """
    for row in rows:
        if row["event"] != "llm_call":
            continue
        try:
            payload = json.loads(row["payload"])
            record_llm_call(
                run_id=row["run_id"],
                workspace_id=row["workspace_id"],
                step_id=str(payload.get("step_id") or ""),
                seq=int(row["seq"]),
                model=str(payload.get("model") or ""),
                provider=str(payload.get("provider") or ""),
                tokens_in=int(payload.get("tokens_in") or 0),
                tokens_out=int(payload.get("tokens_out") or 0),
                cost_usd=float(payload.get("cost_usd") or 0.0),
                duration_ms=int(payload.get("duration_ms") or 0),
            )
        except Exception:  # pragma: no cover - defensive: telemetry is never fatal
            logger.debug("llm_call span emission failed", exc_info=True)


def clamp_retention_days(value: int) -> int:
    return max(MIN_RETENTION_DAYS, min(MAX_RETENTION_DAYS, value))


class PgTraceStore:
    """`TraceStore` seam (§6.2 style): the retention sweep `TraceRetentionWorkflow`
    runs, on the worker's `tamtree_engine` login.

    Deletes are row-level, not partition drops: only the table's owner may
    detach or drop a partition, and the worker role is deliberately a
    non-owner (§10.1). Whole-partition reclamation belongs to the pending
    §10.4 partition workflow, which will own that DDL.
    """

    def __init__(self, engine: AsyncEngine, object_store: ObjectStore | None = None) -> None:
        self._engine = engine
        self._object_store = object_store

    async def capture_prompts_enabled(self, workspace_id: str) -> bool:
        """OB-T2/OB-D2: opt-in per workspace, off by default. Read per segment
        so a toggle needs no restart; `workspaces` is the tenant root and
        carries no RLS, the same read the retention sweep makes."""
        async with self._engine.begin() as conn:
            enabled = (
                await conn.execute(
                    text(
                        f"SELECT COALESCE((settings->>'{CAPTURE_SETTING}')::boolean, false)"
                        " FROM workspaces WHERE id = :ws"
                    ),
                    {"ws": workspace_id},
                )
            ).scalar_one_or_none()
        return bool(enabled)

    async def purge_expired_events(self, *, now: datetime, max_deletes_per_workspace: int) -> int:
        """Delete every `run_events` row past its workspace's retention window
        and reclaim the captured LLM payloads those rows referenced (OB-T2).
        Returns the number of rows deleted."""
        targets = await self._retention_targets()
        deleted = 0
        for workspace_id, retention_days in targets:
            cutoff = now - timedelta(days=retention_days)
            payload_refs: list[str] = []
            async with self._engine.begin() as conn:
                await conn.execute(
                    text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
                )
                # OB-T2: the bodies live in the object store; collect their keys
                # before the referencing rows go away. A no-op until capture
                # writes its first `llm_call` row.
                payload_refs = [
                    str(row.payload_ref)
                    for row in (
                        await conn.execute(
                            text(
                                "SELECT payload->>'payload_ref' AS payload_ref FROM run_events"
                                " WHERE workspace_id = :ws AND created_at < :cutoff"
                                " AND event = 'llm_call' AND payload->>'payload_ref' IS NOT NULL"
                                " LIMIT :limit"
                            ),
                            {
                                "ws": workspace_id,
                                "cutoff": cutoff,
                                "limit": max_deletes_per_workspace,
                            },
                        )
                    ).all()
                ]
                # Keyed on the primary key, not `ctid`: on a partitioned table
                # `ctid` is only unique *within* a partition, so a ctid-based
                # delete could match a row in the wrong month.
                result = await conn.execute(
                    text(
                        "DELETE FROM run_events WHERE (id, created_at) IN ("
                        " SELECT id, created_at FROM run_events"
                        " WHERE workspace_id = :ws AND created_at < :cutoff"
                        " LIMIT :limit)"
                    ),
                    {"ws": workspace_id, "cutoff": cutoff, "limit": max_deletes_per_workspace},
                )
                deleted += result.rowcount or 0
            await self._delete_payloads(payload_refs)
        return deleted

    async def _retention_targets(self) -> list[tuple[str, int]]:
        """(workspace_id, retention_days) for every workspace. `workspaces` is
        the tenant root (no RLS — the policy column *is* its id), the same
        deliberately cross-workspace read `list_online_targets` makes."""
        async with self._engine.begin() as conn:
            rows = (
                await conn.execute(
                    text(
                        "SELECT id,"
                        f" COALESCE((settings->>'{RETENTION_SETTING}')::int,"
                        f" {DEFAULT_RETENTION_DAYS}) AS retention_days"
                        " FROM workspaces"
                    )
                )
            ).all()
        return [(str(row.id), clamp_retention_days(int(row.retention_days))) for row in rows]

    async def _delete_payloads(self, refs: Iterable[str]) -> None:
        """Reclaim captured prompt/response bodies. Row-before-object ordering
        means a failure here leaves an orphaned object, never a row pointing at
        absent bytes (T9.2 GC reclaims it)."""
        if self._object_store is None:
            return
        for ref in refs:
            try:
                await self._object_store.delete(ref)
            except Exception:  # pragma: no cover - defensive: never fail the sweep
                logger.debug("trace payload delete failed for %s", ref, exc_info=True)
