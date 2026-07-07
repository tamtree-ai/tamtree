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
from typing import Any

from sqlalchemy import text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine
from tamtree_engine import RunLifecycleStatus, StepRecord, TriggeredRun, validate_transition
from tamtree_engine.lifecycle import TERMINAL_STATUSES
from tamtree_sdk.ids import uuid7

__all__ = ["PostgresRunStore"]


class PostgresRunStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def _begin(self, conn: AsyncConnection, workspace_id: str) -> None:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
            {"workspace_id": workspace_id},
        )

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
                sets += ", completed_at = now()"
            if error is not None:
                sets += ", error = CAST(:error AS jsonb)"
                params["error"] = _as_json(error)
            await conn.execute(text(f"UPDATE runs SET {sets} WHERE id = :run_id"), params)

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
            }
            updated = await conn.execute(
                text(
                    "UPDATE run_steps SET status = :status, output_ref = :output_ref,"
                    " duration_ms = :duration_ms, error = CAST(:error AS jsonb),"
                    " updated_at = now()"
                    " WHERE run_id = :run_id AND node_id = :node_id"
                ),
                params,
            )
            if updated.rowcount == 0:
                await conn.execute(
                    text(
                        "INSERT INTO run_steps (run_id, workspace_id, step_index, node_id,"
                        " node_type, status, output_ref, duration_ms, error)"
                        " VALUES (:run_id, :workspace_id, :step_index, :node_id,"
                        " :node_type, :status, :output_ref, :duration_ms,"
                        " CAST(:error AS jsonb))"
                    ),
                    params,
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
        (a Schedule can fire mid-deactivation; skip, don't fail). The
        idempotency key (unique per fire) makes activity retries replay the
        original run instead of starting a second one."""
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


def _as_json(value: dict[str, str]) -> str:
    return json.dumps(value)
