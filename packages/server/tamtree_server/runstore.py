"""§6.2 `runs`/`run_steps` persistence — the engine's `RunStore` protocol
backed by Postgres.

The worker is the single status writer; every transition takes the run's
row lock, enforces the §6.2 state machine (`validate_transition`), and is
an idempotent no-op when the status is already in place (at-least-once
activity retries). Step writes upsert on (run_id, node_id). All statements
run inside a transaction carrying `app.workspace_id`, so RLS applies —
the worker connects as the non-owner `tamtree_engine` role (§10.1).
"""

import json
import logging
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_engine import (
    RunLifecycleStatus,
    StepRecord,
    TriggeredRun,
    UsageTotals,
    validate_transition,
)
from tamtree_engine.lifecycle import TERMINAL_STATUSES
from tamtree_sdk.ids import uuid7

from tamtree_server import telemetry
from tamtree_server.concurrency import concurrency_exceeded

__all__ = ["PostgresPluginGate", "PostgresRunStore"]

logger = logging.getLogger(__name__)

# SEC-H1: engine-fired triggers (schedules, error handlers) are run triggers
# too — same `run.trigger` action the API surfaces use, written under the
# worker role's 0024 INSERT grant.
_AUDIT_INSERT = text(
    "INSERT INTO audit_log (workspace_id, actor_role, action, target_type,"
    " target_id, outcome, metadata)"
    " VALUES (:ws, 'system', :action, 'flow', :flow, :outcome, CAST(:metadata AS jsonb))"
)


class PostgresRunStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def _begin(self, conn: AsyncConnection, workspace_id: str) -> None:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )

    async def _audit_fire_skip(
        self, workspace_id: str, flow_id: str, *, trigger: str, action: str
    ) -> None:
        """SEC-H1: a fire silently skipped by a workspace gate — the P4.9
        budget kill-switch (`budget.kill_switch`) or the P9.7 concurrent-run
        quota (`run.concurrency_skip`) — leaves a denied row (the HTTP
        surfaces get a caller-visible 402/429 instead; skipped fires have no
        caller). Its own best-effort transaction — the skip itself must
        never fail."""
        try:
            async with self._engine.begin() as conn:
                await self._begin(conn, workspace_id)
                await conn.execute(
                    _AUDIT_INSERT,
                    {
                        "ws": workspace_id,
                        "action": action,
                        "flow": flow_id,
                        "outcome": "denied",
                        "metadata": json.dumps({"trigger": trigger, "reason": "fire_skipped"}),
                    },
                )
        except Exception:
            logger.warning("%s audit write failed", action, exc_info=True)

    async def transition_run(
        self,
        workspace_id: str,
        run_id: str,
        status: RunLifecycleStatus,
        *,
        error: dict[str, str] | None = None,
    ) -> None:
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            row = (
                await conn.execute(
                    text("SELECT status FROM runs WHERE id = :run_id FOR UPDATE"),
                    {"run_id": run_id},
                )
            ).first()
            if row is None:
                raise LookupError(f"run {run_id!r} not found in workspace {workspace_id!r}")
            if not validate_transition(row.status, status):
                return  # idempotent retry
            params: dict[str, Any] = {"run_id": run_id, "status": status}
            sets = "status = :status, updated_at = now()"
            if status == "running":
                sets += ", started_at = COALESCE(started_at, now())"
            if status in TERMINAL_STATUSES:
                # P4.9 §6.5 record_usage: roll the per-step usage up onto the
                # run row in the same terminal transition.
                sets += (
                    ", completed_at = now()"
                    ", tokens_in = (SELECT COALESCE(SUM(tokens_in), 0)"
                    "   FROM run_steps WHERE run_id = :run_id)"
                    ", tokens_out = (SELECT COALESCE(SUM(tokens_out), 0)"
                    "   FROM run_steps WHERE run_id = :run_id)"
                    ", total_cost_usd = (SELECT COALESCE(SUM(cost_usd), 0)"
                    "   FROM run_steps WHERE run_id = :run_id)"
                )
            if error is not None:
                sets += ", error = CAST(:error AS jsonb)"
                params["error"] = _as_json(error)
            updated = await conn.execute(
                text(
                    f"UPDATE runs SET {sets} WHERE id = :run_id"
                    " RETURNING flow_id, started_at, completed_at,"
                    " tokens_in, tokens_out, total_cost_usd"
                ),
                params,
            )
            terminal_row = updated.first() if status in TERMINAL_STATUSES else None
        # P9.5 observability: emit once, after the terminal transition commits,
        # from this activity/handler context (never a workflow body → replay-safe).
        if terminal_row is not None:
            duration_seconds: float | None = None
            if terminal_row.started_at is not None and terminal_row.completed_at is not None:
                duration_seconds = (
                    terminal_row.completed_at - terminal_row.started_at
                ).total_seconds()
            telemetry.record_run_finished(
                run_id=run_id,
                workspace_id=workspace_id,
                flow_id=str(terminal_row.flow_id) if terminal_row.flow_id else None,
                status=status,
                duration_seconds=duration_seconds,
                tokens_in=int(terminal_row.tokens_in or 0),
                tokens_out=int(terminal_row.tokens_out or 0),
                cost_usd=float(terminal_row.total_cost_usd or 0),
            )

    async def record_step(self, record: StepRecord) -> None:
        async with self._engine.begin() as conn:
            await self._begin(conn, record.workspace_id)
            params: dict[str, Any] = {
                "run_id": record.run_id,
                "workspace_id": record.workspace_id,
                "node_id": record.node_id,
                "node_type": record.node_type,
                "step_index": record.step_index,
                "status": record.status,
                "output_ref": record.output_ref,
                "duration_ms": record.duration_ms,
                "error": _as_json(record.error) if record.error is not None else None,
                "tokens_in": record.tokens_in,
                "tokens_out": record.tokens_out,
                "cost_usd": record.cost_usd,
            }
            updated = await conn.execute(
                text(
                    "UPDATE run_steps SET status = :status, output_ref = :output_ref,"
                    " duration_ms = :duration_ms, error = CAST(:error AS jsonb),"
                    " tokens_in = :tokens_in, tokens_out = :tokens_out,"
                    " cost_usd = :cost_usd, updated_at = now()"
                    " WHERE run_id = :run_id AND node_id = :node_id"
                ),
                params,
            )
            if updated.rowcount == 0:
                await conn.execute(
                    text(
                        "INSERT INTO run_steps (run_id, workspace_id, step_index, node_id,"
                        " node_type, status, output_ref, duration_ms, error,"
                        " tokens_in, tokens_out, cost_usd)"
                        " VALUES (:run_id, :workspace_id, :step_index, :node_id,"
                        " :node_type, :status, :output_ref, :duration_ms,"
                        " CAST(:error AS jsonb), :tokens_in, :tokens_out, :cost_usd)"
                    ),
                    params,
                )
            if record.tokens_in or record.tokens_out or record.cost_usd:
                # P4.9 append-only ledger row, in the same transaction as the
                # step write and exactly once per (run_id, node_id) — the
                # NOT EXISTS guard absorbs at-least-once activity retries.
                # (Retried attempts that fail before recording under-count;
                # the final recorded attempt is what ledgers.)
                await conn.execute(
                    text(
                        "INSERT INTO usage_ledger (workspace_id, run_id, node_id,"
                        " provider, model, tokens_in, tokens_out, cost_usd)"
                        " SELECT :workspace_id, :run_id, :node_id, :provider,"
                        " :model, :tokens_in, :tokens_out, :cost_usd"
                        " WHERE NOT EXISTS (SELECT 1 FROM usage_ledger"
                        " WHERE run_id = :run_id AND node_id = :node_id)"
                    ),
                    params | {"provider": record.provider, "model": record.model},
                )
        # P9.5 observability: count the terminal step + emit its gen_ai span
        # (per-step token/cost as attributes) after the write commits.
        telemetry.record_step_finished(record)

    async def budget_exceeded(self, workspace_id: str) -> bool:
        """P4.9 kill-switch check: month-to-date `usage_ledger` spend against
        the workspace's enabled budget. One round trip; the ledger sum only
        runs when an enabled budget row exists."""
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            row = (
                await conn.execute(
                    text(
                        "SELECT b.monthly_limit_usd <= ("
                        " SELECT COALESCE(SUM(l.cost_usd), 0) FROM usage_ledger l"
                        " WHERE l.workspace_id = b.workspace_id"
                        " AND l.created_at >= date_trunc('month', now())"
                        ") AS exceeded"
                        " FROM budgets b WHERE b.workspace_id = :ws AND b.enabled"
                    ),
                    {"ws": workspace_id},
                )
            ).first()
        return bool(row.exceeded) if row is not None else False

    async def usage_totals(self, workspace_id: str, run_id: str) -> UsageTotals:
        """P4.9 §6.5 record_usage read-back: the run's summed step usage."""
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            row = (
                await conn.execute(
                    text(
                        "SELECT COALESCE(SUM(tokens_in), 0) AS tokens_in,"
                        " COALESCE(SUM(tokens_out), 0) AS tokens_out,"
                        " COALESCE(SUM(cost_usd), 0) AS total_cost_usd"
                        " FROM run_steps WHERE run_id = :run_id"
                    ),
                    {"run_id": run_id},
                )
            ).first()
        if row is None:
            return UsageTotals()
        return UsageTotals(
            tokens_in=int(row.tokens_in),
            tokens_out=int(row.tokens_out),
            total_cost_usd=row.total_cost_usd,
        )

    async def clear_conversation(
        self, workspace_id: str, conversation_id: str, *, workflow_id: str
    ) -> None:
        """§6.9 `finalize_conversation`: compare-and-swap NULL — only the
        workflow the pointer still names may clear it, so a successor
        started by a racing message keeps its pointer. Idempotent (a retry
        matches zero rows)."""
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            await conn.execute(
                text(
                    "UPDATE conversations SET current_workflow_id = NULL, updated_at = now()"
                    " WHERE id = :id AND current_workflow_id = :workflow_id"
                ),
                {"id": conversation_id, "workflow_id": workflow_id},
            )

    async def create_triggered_run(
        self, workspace_id: str, flow_id: str, trigger_type: str, *, idempotency_key: str
    ) -> TriggeredRun | None:
        """§6.2 "created by the schedule" (P3.3): one queued run pinned to
        the published version — None when the flow is inactive/unpublished
        (a Schedule can fire mid-deactivation; skip, don't fail), when the
        budget kill-switch is on, or when the P9.7 concurrent-run quota is
        reached. The idempotency key (unique per fire) makes activity
        retries replay the original run instead of starting a second one."""
        if await self.budget_exceeded(workspace_id):
            # P4.9: schedule/webhook fires have no HTTP surface for a 402 —
            # the fire is skipped exactly like an inactive flow.
            await self._audit_fire_skip(
                workspace_id, flow_id, trigger=trigger_type, action="budget.kill_switch"
            )
            return None
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            flow = (
                await conn.execute(
                    text(
                        "SELECT f.task_queue, f.is_active, v.version"
                        " FROM flows f JOIN flow_versions v ON v.id = f.active_version_id"
                        " WHERE f.id = :id"
                    ),
                    {"id": flow_id},
                )
            ).first()
            if flow is None or not flow.is_active:
                return None
            # P9.7 concurrent-run quota, in the INSERT's own transaction
            # (advisory-lock exact). A replayed fire whose original run is
            # still live counts toward the cap — hand the original back
            # instead of skipping, or the queued row would never be started.
            if await concurrency_exceeded(conn, workspace_id):
                existing = (
                    await conn.execute(
                        text("SELECT id FROM runs WHERE idempotency_key = :key"),
                        {"key": idempotency_key},
                    )
                ).first()
                if existing is not None:
                    return TriggeredRun(
                        run_id=str(existing.id),
                        flow_version=int(flow.version),
                        task_queue=str(flow.task_queue),
                    )
                # fresh fire over the cap: fall through to the skip + audit
            else:
                run_id = str(uuid7())
                try:
                    async with conn.begin_nested():
                        await conn.execute(
                            text(
                                "INSERT INTO runs (id, workspace_id, flow_id, flow_version,"
                                " status, trigger_type, idempotency_key)"
                                " VALUES (:id, :ws, :flow_id, :version, 'queued', :trigger, :key)"
                            ),
                            {
                                "id": run_id,
                                "ws": workspace_id,
                                "flow_id": flow_id,
                                "version": int(flow.version),
                                "trigger": trigger_type,
                                "key": idempotency_key,
                            },
                        )
                        # SEC-H1: inside the nested block so a replayed fire
                        # rolls the row back with the duplicate INSERT.
                        await conn.execute(
                            _AUDIT_INSERT,
                            {
                                "ws": workspace_id,
                                "action": "run.trigger",
                                "flow": flow_id,
                                "outcome": "success",
                                "metadata": json.dumps({"run_id": run_id, "trigger": trigger_type}),
                            },
                        )
                except IntegrityError:  # replayed fire: hand back the original run
                    existing = (
                        await conn.execute(
                            text("SELECT id FROM runs WHERE idempotency_key = :key"),
                            {"key": idempotency_key},
                        )
                    ).first()
                    if existing is None:
                        raise
                    run_id = str(existing.id)
                return TriggeredRun(
                    run_id=run_id,
                    flow_version=int(flow.version),
                    task_queue=str(flow.task_queue),
                )
        # Over the cap with no replay to hand back: skip + audit, exactly
        # like the budget kill-switch (its own best-effort transaction).
        await self._audit_fire_skip(
            workspace_id, flow_id, trigger=trigger_type, action="run.concurrency_skip"
        )
        return None

    async def create_error_run(
        self, workspace_id: str, flow_id: str, *, failed_run_id: str, idempotency_key: str
    ) -> TriggeredRun | None:
        """P9.2 error workflows: one queued `trigger_type='error'` run of the
        handler flow. Published is enough — unlike triggered runs the handler
        needs no active trigger registration — but it must be a pipeline (the
        error payload arrives as trigger items). Skips (never fails) on an
        unpublished/non-pipeline handler, when the budget kill-switch is on,
        when the P9.7 concurrent-run quota is reached, and when the failed
        run was itself an error run (no cascades). Idempotent per
        `idempotency_key` like `create_triggered_run`."""
        if await self.budget_exceeded(workspace_id):
            await self._audit_fire_skip(
                workspace_id, flow_id, trigger="error", action="budget.kill_switch"
            )
            return None
        async with self._engine.begin() as conn:
            await self._begin(conn, workspace_id)
            failed = (
                await conn.execute(
                    text("SELECT trigger_type FROM runs WHERE id = :id"),
                    {"id": failed_run_id},
                )
            ).first()
            if failed is not None and str(failed.trigger_type) == "error":
                return None
            flow = (
                await conn.execute(
                    text(
                        "SELECT f.task_queue, f.flow_type, v.version"
                        " FROM flows f JOIN flow_versions v ON v.id = f.active_version_id"
                        " WHERE f.id = :id"
                    ),
                    {"id": flow_id},
                )
            ).first()
            if flow is None or str(flow.flow_type) != "pipeline":
                return None
            # P9.7 concurrent-run quota — same shape as `create_triggered_run`:
            # a replayed dispatch hands back its still-live original run; a
            # fresh dispatch over the cap is skipped (audited below).
            if await concurrency_exceeded(conn, workspace_id):
                existing = (
                    await conn.execute(
                        text("SELECT id FROM runs WHERE idempotency_key = :key"),
                        {"key": idempotency_key},
                    )
                ).first()
                if existing is not None:
                    return TriggeredRun(
                        run_id=str(existing.id),
                        flow_version=int(flow.version),
                        task_queue=str(flow.task_queue),
                    )
                # fresh dispatch over the cap: fall through to the skip + audit
            else:
                run_id = str(uuid7())
                try:
                    async with conn.begin_nested():
                        await conn.execute(
                            text(
                                "INSERT INTO runs (id, workspace_id, flow_id, flow_version,"
                                " status, trigger_type, idempotency_key)"
                                " VALUES (:id, :ws, :flow_id, :version, 'queued', 'error', :key)"
                            ),
                            {
                                "id": run_id,
                                "ws": workspace_id,
                                "flow_id": flow_id,
                                "version": int(flow.version),
                                "key": idempotency_key,
                            },
                        )
                        await conn.execute(
                            _AUDIT_INSERT,
                            {
                                "ws": workspace_id,
                                "action": "run.trigger",
                                "flow": flow_id,
                                "outcome": "success",
                                "metadata": json.dumps(
                                    {
                                        "run_id": run_id,
                                        "trigger": "error",
                                        "failed_run_id": failed_run_id,
                                    }
                                ),
                            },
                        )
                except IntegrityError:  # replayed dispatch: hand back the original run
                    existing = (
                        await conn.execute(
                            text("SELECT id FROM runs WHERE idempotency_key = :key"),
                            {"key": idempotency_key},
                        )
                    ).first()
                    if existing is None:
                        raise
                    run_id = str(existing.id)
                return TriggeredRun(
                    run_id=run_id,
                    flow_version=int(flow.version),
                    task_queue=str(flow.task_queue),
                )
        await self._audit_fire_skip(
            workspace_id, flow_id, trigger="error", action="run.concurrency_skip"
        )
        return None


class PostgresPluginGate:
    """§17.8 `PluginGate` backed by `workspace_plugins`: the plugins a
    workspace has explicitly disabled. Read once per step by the worker so an
    in-flight run stops using a node whose plugin was turned off mid-run. The
    single-column read runs under the RLS tenant context, like every other
    engine query (§10.1)."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def disabled_plugins(self, workspace_id: str) -> frozenset[str]:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
                {"workspace_id": workspace_id},
            )
            rows = (
                await conn.execute(
                    text(
                        "SELECT plugin_name FROM workspace_plugins"
                        " WHERE workspace_id = :ws AND enabled = false"
                    ),
                    {"ws": workspace_id},
                )
            ).all()
        return frozenset(str(row.plugin_name) for row in rows)


def _as_json(value: dict[str, str]) -> str:
    return json.dumps(value)
