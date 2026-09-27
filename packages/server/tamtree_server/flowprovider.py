"""The engine's `FlowProvider` backed by `flow_versions` (§6.5): the worker
loads the immutable published snapshot for (flow, version) under the RLS
tenant context — never the mutable draft."""

from uuid import UUID

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import PublishedFlow
from tamtree_kernel import FlowDefinition

__all__ = ["PostgresFlowProvider"]


def _as_flow_uuid(flow_id: str) -> str | None:
    """Return a canonical UUID string, or None when `flow_id` is not a UUID.

    `flow_id` reaches this provider from model output (pipeline-as-tool passes
    the `run_pipeline` argument straight through), and `flows.id` /
    `flow_versions.flow_id` are `uuid` columns. Binding a hallucinated business
    id like ``SHP-006`` therefore raised `asyncpg.DataError` — an unclassified
    escape the boundary called `platform.unexpected`, failing the whole run for
    what §6.14 treats as a `resource` miss the agent is supposed to be handed
    back. `InMemoryFlowProvider` never had the fault (its lookup is a dict), so
    normalizing here is what restores parity with the `FlowProvider` contract
    rather than a new rule for callers to remember."""
    try:
        return str(UUID(str(flow_id).strip()))
    except ValueError:
        return None


class PostgresFlowProvider:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def load(self, workspace_id: str, flow_id: str, flow_version: int) -> FlowDefinition:
        flow_uuid = _as_flow_uuid(flow_id)
        if flow_uuid is None:
            raise LookupError(f"no flow {flow_id!r} version {flow_version}")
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
                    {"flow_id": flow_uuid, "version": flow_version},
                )
            ).first()
        if row is None:
            raise LookupError(f"no flow {flow_id!r} version {flow_version}")
        return FlowDefinition.model_validate(row.definition)

    async def resolve_published(self, workspace_id: str, flow_id: str) -> PublishedFlow | None:
        """P4.10 nesting: the flow's active published version and its routing
        queue, joined from `flows.active_version_id`. None when the flow was
        never published (crew-as-node / pipeline-as-tool then fails loudly)."""
        flow_uuid = _as_flow_uuid(flow_id)
        if flow_uuid is None:
            return None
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
                    {"flow_id": flow_uuid},
                )
            ).first()
        if row is None:
            return None
        return PublishedFlow(version=int(row.version), task_queue=str(row.task_queue))
