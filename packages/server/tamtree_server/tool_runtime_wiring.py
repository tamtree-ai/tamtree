"""Shared `CompositeToolRuntime` composition (§17.6).

Both the Temporal worker (`cli.build_runtime_context`) and the studio web tier
(the `/api/tools/{id}/test` Inspector) execute tools through the *same* runtime
wiring — subprocess (code) + MCP HTTP + managed native tools (knowledge.search)
with Postgres idempotency — so the composition lives here once rather than being
duplicated per entry point.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_ai.tool_runtime import CompositeToolRuntime
from tamtree_sdk import PluginRegistry
from tamtree_sdk.tools import ToolRuntime

from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.idempotency import PostgresIdempotencyStore
from tamtree_server.knowledge_search import ENTRYPOINT as KNOWLEDGE_SEARCH
from tamtree_server.knowledge_search import KnowledgeSearchRuntime
from tamtree_server.modelresolver import PostgresModelResolver

__all__ = ["build_tool_runtime"]


def build_tool_runtime(
    *,
    db_engine: AsyncEngine,
    registry: PluginRegistry,
    crypto: EnvelopeCrypto,
    models: PostgresModelResolver | None = None,
) -> CompositeToolRuntime:
    """Compose the v1 tool runtime. `models` may be shared with the crew runner
    to avoid a second resolver; when omitted it is built from `crypto`."""
    subprocess_runtime = registry.tools()["subprocess"]
    if not isinstance(subprocess_runtime, ToolRuntime):
        raise RuntimeError("subprocess tool runtime plugin is missing or invalid")
    resolver = models or PostgresModelResolver(db_engine, crypto)
    return CompositeToolRuntime(
        code_runtime=subprocess_runtime,
        idempotency_factory=lambda workspace_id: PostgresIdempotencyStore(
            db_engine, workspace_id=workspace_id
        ),
        native_runtimes={
            KNOWLEDGE_SEARCH: KnowledgeSearchRuntime(
                engine=db_engine, registry=registry, models=resolver
            )
        },
    )
