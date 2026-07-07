"""The engine's `FlowProvider` backed by `flow_versions` (§6.5): the worker
loads the immutable published snapshot for (flow, version) under the RLS
tenant context — never the mutable draft."""

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import PublishedFlow
from tamtree_sdk import FlowDefinition

__all__ = ["PostgresFlowProvider"]


class PostgresFlowProvider:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def load(self, workspace_id: str, flow_id: str, flow_version: int) -> FlowDefinition:
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
                {"workspace_id": workspace_id},
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT definition FROM flow_versions"
                        " WHERE flow_id = :flow_id AND version = :version"
                    ),
                    {"flow_id": flow_id, "version": flow_version},
                )
            ).first()
        if row is None:
            raise LookupError(f"no flow {flow_id!r} version {flow_version}")
        return FlowDefinition.model_validate(row.definition)

    async def resolve_published(self, workspace_id: str, flow_id: str) -> PublishedFlow | None:
        """P4.10 nesting: the flow's active published version and its routing
        queue, joined from `flows.active_version_id`. None when the flow was
        never published (crew-as-node / pipeline-as-tool then fails loudly)."""
        async with self._engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :workspace_id, true)"),
                {"workspace_id": workspace_id},
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT v.version, f.task_queue FROM flows f"
                        " JOIN flow_versions v ON v.id = f.active_version_id"
                        " WHERE f.id = :flow_id"
                    ),
                    {"flow_id": flow_id},
                )
            ).first()
        if row is None:
            return None
        return PublishedFlow(version=int(row.version), task_queue=str(row.task_queue))
