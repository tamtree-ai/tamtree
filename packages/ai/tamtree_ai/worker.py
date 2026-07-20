"""ai-worker boot glue: builds the `RuntimeContext.crew` segment runner.

The server resolves this module dynamically (importlib) — a static import
would drag langchain/langgraph into `tamtree_server` and break §20.2
rule 3. The runner is also lazy internally: langchain, langgraph and the
Postgres thread store load on the FIRST crew segment, so engine workers
that only ever run pipelines never pay for (or load) the harness stack.
"""

import asyncio
from collections.abc import Callable
from typing import TYPE_CHECKING, Any

from tamtree_sdk import PluginRegistry

if TYPE_CHECKING:
    from tamtree_sdk.tools import ToolRuntime

    from tamtree_ai.harness import (
        AgentSource,
        CrewSegmentRunner,
        FlowSource,
        GuardrailSource,
        ObjectStore,
        ProfileSource,
        SkillStore,
    )

__all__ = ["LazyCrewSegmentRunner", "build_crew_runner"]


class LazyCrewSegmentRunner:
    """Engine `SegmentRunner` implementation that assembles the real
    `CrewSegmentRunner` (thread-store pool + `TenantCheckpointer.setup`)
    on first use."""

    def __init__(
        self,
        *,
        registry: PluginRegistry,
        flows: "FlowSource",
        models: "ProfileSource",
        object_store: "ObjectStore",
        database_url: str,
        events: Any | None = None,
        skills: "SkillStore | None" = None,
        agents: "AgentSource | None" = None,
        tool_runtime: "ToolRuntime | None" = None,
        guardrails: "GuardrailSource | None" = None,
    ) -> None:
        self._registry = registry
        self._flows = flows
        self._models = models
        self._object_store = object_store
        self._database_url = database_url
        self._events = events
        self._skills = skills
        self._agents = agents
        self._tool_runtime = tool_runtime
        self._guardrails = guardrails
        self._runner: CrewSegmentRunner | None = None
        self._lock = asyncio.Lock()

    async def _build(self) -> "CrewSegmentRunner":
        from langgraph.checkpoint.postgres.aio import AsyncPostgresSaver
        from psycopg import AsyncConnection
        from psycopg.rows import DictRow, dict_row
        from psycopg_pool import AsyncConnectionPool

        from tamtree_ai.checkpointer import TenantCheckpointer
        from tamtree_ai.harness import CrewSegmentRunner

        pool: AsyncConnectionPool[AsyncConnection[DictRow]] = AsyncConnectionPool(
            self._database_url,
            open=False,
            connection_class=AsyncConnection[DictRow],
            kwargs={
                "autocommit": True,
                "options": "-c search_path=threads",
                "row_factory": dict_row,
            },
        )
        await pool.open()
        # The `threads` schema is created + owned by role `tamtree_threads` in
        # migration 0046 (H1); the worker connects as that role and cannot (and
        # need not) CREATE it. `setup()` below creates the checkpointer tables
        # inside it under `search_path=threads`.
        threads = TenantCheckpointer(AsyncPostgresSaver(pool))
        await threads.setup()
        return CrewSegmentRunner(
            registry=self._registry,
            flows=self._flows,
            models=self._models,
            object_store=self._object_store,
            threads=threads,
            events=self._events,
            skills=self._skills,
            agents=self._agents,
            tool_runtime=self._tool_runtime,
            guardrails=self._guardrails,
        )

    async def _get(self) -> "CrewSegmentRunner":
        async with self._lock:
            if self._runner is None:
                self._runner = await self._build()
        return self._runner

    async def run_segment(
        self, segment: dict[str, Any], *, heartbeat: Callable[[], None]
    ) -> dict[str, Any]:
        return await (await self._get()).run_segment(segment, heartbeat=heartbeat)

    async def extract_memory(self, payload: dict[str, Any]) -> None:
        """Forward the engine's `SegmentRunner.extract_memory` (P6.4). This
        forwarding was missing until P7.1 — the real worker wiring raised
        AttributeError (swallowed by the best-effort activity), so per-end-user
        memory extraction silently no-oped outside tests."""
        await (await self._get()).extract_memory(payload)

    async def erase_threads(self, workspace_id: str, conversation_ids: list[str]) -> None:
        """Forward the engine's `SegmentRunner.erase_threads` (P6.8 GDPR erase)."""
        await (await self._get()).erase_threads(workspace_id, conversation_ids)


def build_crew_runner(
    *,
    registry: PluginRegistry,
    flows: "FlowSource",
    models: "ProfileSource",
    object_store: "ObjectStore",
    database_url: str,
    events: Any | None = None,
    skills: "SkillStore | None" = None,
    agents: "AgentSource | None" = None,
    tool_runtime: "ToolRuntime | None" = None,
    guardrails: "GuardrailSource | None" = None,
) -> LazyCrewSegmentRunner:
    """The worker-boot entry point (`tamtree_server.cli` resolves it via
    importlib). `database_url` is a plain psycopg conninfo/DSN — the caller
    strips any SQLAlchemy driver suffix."""
    return LazyCrewSegmentRunner(
        registry=registry,
        flows=flows,
        models=models,
        object_store=object_store,
        database_url=database_url,
        events=events,
        skills=skills,
        agents=agents,
        tool_runtime=tool_runtime,
        guardrails=guardrails,
    )
