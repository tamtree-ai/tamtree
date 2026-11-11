"""Shared `CompositeToolRuntime` composition (§17.6).

Both the Temporal worker (`cli.build_runtime_context`) and the studio web tier
(the `/api/tools/{id}/test` Inspector) execute tools through the *same* runtime
wiring — code (subprocess or App Runtime) + curated CLI + MCP HTTP + managed
native tools (knowledge.search, memory.read/memory.write) with Postgres
idempotency — so the composition lives here once rather than being duplicated
per entry point.

**This is also the driver selection point** (D16, §17.6 driver model): whether a
Code step runs in this worker's subprocess sandbox or in the workspace's App
Runtime pod is decided here and nowhere else. That is what keeps the studio's
Run-Code test and a published run on the same driver — a step must never behave
differently because of where it was run from.
"""

from __future__ import annotations

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_ai.mcp_client import AuthResolver
from tamtree_ai.tool_runtime import CompositeToolRuntime
from tamtree_kernel import PluginRegistry
from tamtree_kernel.workspace_runtime import GrpcWorkspaceRuntime, StaticEndpointResolver
from tamtree_plugin_sdk.tools import ToolRuntime, ToolSpec

from tamtree_server.app_runtime import PostgresEndpointResolver, build_channel_credentials
from tamtree_server.app_runtime_reconciler import build_workspace_runtime_waker
from tamtree_server.builtin_tools import (
    CURRENT_DATETIME,
    HTTP_REQUEST,
    WEB_FETCH,
    WEB_SEARCH,
    CodeRunAvailability,
    CurrentDatetimeRuntime,
    HttpRequestRuntime,
    WebFetchRuntime,
    WebSearchRuntime,
)
from tamtree_server.code_package_store import PgCodePackageStore
from tamtree_server.credential_types import merged_credential_types
from tamtree_server.credentials import credential_auth_headers
from tamtree_server.crypto import EnvelopeCrypto
from tamtree_server.dev_tools import DEV_ACTION_ENTRYPOINT, DevActionRuntime
from tamtree_server.idempotency import PostgresIdempotencyStore
from tamtree_server.knowledge_search import ENTRYPOINT as KNOWLEDGE_SEARCH
from tamtree_server.knowledge_search import KnowledgeSearchRuntime
from tamtree_server.memory_tools import ENTRYPOINT_READ as MEMORY_READ
from tamtree_server.memory_tools import ENTRYPOINT_WRITE as MEMORY_WRITE
from tamtree_server.memory_tools import MemoryReadRuntime, MemoryWriteRuntime
from tamtree_server.modelresolver import PostgresModelResolver
from tamtree_server.settings import Settings

__all__ = ["bind_code_runtime", "build_code_runtime", "build_tool_runtime"]

#: The node types that execute on the code/app driver (D16, §17.6) — the Code
#: node's inline snippet and the App node's published version. Named by string
#: rather than imported: `tamtree_nodes` is a plugin (§20 microkernel), and the
#: server importing one at module load is the thing the kernel-smoke boot exists
#: to catch. Missing from the registry (a kernel boot with no node plugin) is an
#: ordinary miss, not an error.
_DRIVEN_NODE_TYPES = ("tamtree.code", "tamtree.app")


def bind_code_runtime(registry: PluginRegistry, runtime: ToolRuntime) -> None:
    """Hand the selected driver to the nodes that execute on it.

    `build_code_runtime` decides *which* runtime a Code or App step reaches, but
    the nodes are registered as instances built at import — so without this the
    decision never arrived: a worker with `TAMTREE_APP_RUNTIME_ENDPOINT` set ran
    every pipeline Code step in its own subprocess sandbox anyway (the setting
    silently doing nothing, the same failure the Compose profile had), and a
    step's declared packages were unavailable there because the cache is
    attached to the registry's *tool* singleton, which is a different object.

    On hosted multi-tenant the old behaviour was fail-closed rather than unsafe
    — the subprocess driver refuses outright on that profile (SEC-D3) — so what
    a lifted workspace got was a step that failed after admission had promised
    it would run in the pod. Both halves are this one line's job.
    """
    for node_type in _DRIVEN_NODE_TYPES:
        bind = getattr(registry.nodes().get(node_type), "set_runtime", None)
        if bind is not None:
            bind(runtime)


def _build_mcp_auth_resolver(db_engine: AsyncEngine, registry: PluginRegistry) -> AuthResolver:
    """A resolver that turns an mcp_external tool into the auth headers of its
    server's stored credential — read fresh on each call (OAuth auto-refreshes),
    never held on the ToolSpec."""
    provider = registry.credential_providers().get("envelope")

    async def resolve(tool: ToolSpec, workspace_id: str) -> dict[str, str]:
        server_id = tool.mcp_server_id
        if not server_id or provider is None:
            return {}
        async with db_engine.begin() as conn:
            await conn.execute(
                text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
            )
            row = (
                await conn.execute(
                    text(
                        "SELECT s.credential_id, c.type::text AS auth_type"
                        " FROM mcp_servers s LEFT JOIN credentials c ON c.id = s.credential_id"
                        " WHERE s.id = :id AND s.workspace_id = :ws"
                    ),
                    {"id": server_id, "ws": workspace_id},
                )
            ).first()
        if row is None or row.credential_id is None:
            return {}
        data = await provider.get(workspace_id, str(row.credential_id))
        # Resolved against the merged vocabulary so a named or contributed type
        # authenticates like its `auth_kind` says, not like its name spells.
        spec = merged_credential_types(registry).get(str(row.auth_type))
        return credential_auth_headers(
            str(row.auth_type), data, auth_kind=spec.auth_kind if spec else None
        )

    return resolve


#: `code_run`'s entrypoint (ADR 0023): never a native runtime, only checked.
CODE_RUN_ENTRYPOINT = "builtin.code_run"


def build_code_runtime(
    settings: Settings,
    subprocess_runtime: ToolRuntime,
    *,
    db_engine: AsyncEngine | None = None,
) -> ToolRuntime:
    """Which driver runs a Code step on this deployment (D16).

    Three shapes, one decision point, in the order they are ruled out:

    1. **Hosted multi-tenant** — always the App Runtime driver, resolving an
       endpoint *per workspace* from `workspace_runtimes` (batch 3). The
       subprocess sandbox is never a legal driver here (SEC-D3), so it is not
       selected even when a workspace has no runtime: that workspace's steps
       fail with a refusal, which is the outcome the control exists to produce.
    2. **`TAMTREE_APP_RUNTIME_ENDPOINT` set** — the self-host shape: one agent
       container beside the app, every workspace on it the same tenant.
    3. **Neither** — this worker's subprocess sandbox, exactly as always.

    In none of them is the subprocess driver kept as a fallback behind the App
    Runtime one: falling back to a weaker boundary when the stronger one is
    unreachable is precisely what SEC-D3 forbids, so an unreachable runtime
    fails the step.
    """
    endpoint = (settings.app_runtime_endpoint or "").strip()
    if settings.is_hosted_profile():
        if endpoint:
            # One address for every workspace is one pod for every tenant. On
            # hosted multi-tenant that is the failure this subproject exists to
            # prevent, so it is refused at boot rather than discovered later —
            # and refused rather than ignored, because a setting that silently
            # does nothing is how an operator comes to believe it did something.
            raise RuntimeError(
                "TAMTREE_APP_RUNTIME_ENDPOINT is a single-tenant setting and this "
                "deployment is hosted multi-tenant: per-workspace runtime resolution "
                "is required (SEC-D3)"
            )
        if db_engine is None:
            # The resolver *is* the control plane's database. A hosted process
            # that cannot reach it cannot answer "where does this workspace
            # execute", and answering it wrong is the only failure that matters.
            raise RuntimeError(
                "hosted multi-tenant requires a database engine to resolve each "
                "workspace's App Runtime (SEC-D3)"
            )
        # Edge ⑦ is mutually authenticated on hosted, or the boot fails: a
        # plaintext dial to a tenant's executor is not a degraded mode of this
        # design, it is a different one.
        credentials = build_channel_credentials(settings)
        return GrpcWorkspaceRuntime(
            PostgresEndpointResolver(
                db_engine,
                credentials=credentials,
                # D-RT1: a scaled-to-zero runtime is woken by the dispatch that
                # wants it, not by the next sweep — a minute of nothing happening
                # would be the cost saving made visible, which is the one thing
                # scale-to-zero must not be.
                waker=build_workspace_runtime_waker(settings=settings, credentials=credentials),
            )
        )
    if not endpoint:
        return subprocess_runtime
    # Self-host may still be configured with mTLS; `None` (nothing configured)
    # leaves the channel insecure, which on a private Compose network is what it
    # looks like rather than something quietly weakened.
    return GrpcWorkspaceRuntime(
        StaticEndpointResolver(endpoint, credentials=build_channel_credentials(settings))
    )


def build_tool_runtime(
    *,
    db_engine: AsyncEngine,
    registry: PluginRegistry,
    crypto: EnvelopeCrypto,
    models: PostgresModelResolver | None = None,
) -> CompositeToolRuntime:
    """Compose the v1 tool runtime. `models` may be shared with the crew runner
    to avoid a second resolver; when omitted it is built from `crypto`."""
    tools = registry.tools()
    subprocess_runtime = tools["subprocess"]
    if not isinstance(subprocess_runtime, ToolRuntime):
        raise RuntimeError("subprocess tool runtime plugin is missing or invalid")
    # D11: the curated runtime is resolved the same way — out of the registry,
    # never imported — and then handed the backends discovery found. Core's
    # ffmpeg is itself an entry point now, so the in-tree tool and a contributed
    # one arrive by exactly the same route; `register_backends` refuses a clash
    # rather than picking a winner.
    curated_runtime = tools.get("curated")
    if curated_runtime is not None:
        attach_backends = getattr(curated_runtime, "register_backends", None)
        if attach_backends is not None:
            attach_backends(registry.curated_backends())
    # CN6/T3.2: attach the package cache to the registry's singleton, so the
    # worker and the studio Run Code path share one cache and one code path (I3)
    # — a step cannot behave differently depending on where it was run from.
    attach = getattr(subprocess_runtime, "set_package_provider", None)
    if attach is not None:
        attach(PgCodePackageStore(db_engine))
    code_runtime = build_code_runtime(Settings(), subprocess_runtime, db_engine=db_engine)
    bind_code_runtime(registry, code_runtime)
    resolver = models or PostgresModelResolver(db_engine, crypto)
    native_runtimes: dict[str, ToolRuntime] = {
        KNOWLEDGE_SEARCH: KnowledgeSearchRuntime(
            engine=db_engine, registry=registry, models=resolver
        ),
        MEMORY_READ: MemoryReadRuntime(engine=db_engine, registry=registry, models=resolver),
        MEMORY_WRITE: MemoryWriteRuntime(engine=db_engine, registry=registry, models=resolver),
        # CE5: the built-ins go out with the same private-range posture as MCP.
        WEB_FETCH: WebFetchRuntime(block_private=Settings().egress_block_private_effective()),
        HTTP_REQUEST: HttpRequestRuntime(block_private=Settings().egress_block_private_effective()),
        CURRENT_DATETIME: CurrentDatetimeRuntime(),
        WEB_SEARCH: WebSearchRuntime(
            engine=db_engine,
            registry=registry,
            block_private=Settings().egress_block_private_effective(),
        ),
    }
    # Dev-only echo tool for the crew-HiL browser verify (P10.11/CW6); never
    # registered in production, and only the dev seed ever attaches it.
    if Settings().env != "prod":
        native_runtimes[DEV_ACTION_ENTRYPOINT] = DevActionRuntime()
    return CompositeToolRuntime(
        code_runtime=code_runtime,
        curated_runtime=curated_runtime if isinstance(curated_runtime, ToolRuntime) else None,
        idempotency_factory=lambda workspace_id: PostgresIdempotencyStore(
            db_engine, workspace_id=workspace_id
        ),
        native_runtimes=native_runtimes,
        mcp_auth_resolver=_build_mcp_auth_resolver(db_engine, registry),
        mcp_block_private=Settings().egress_block_private_effective(),  # M5
        # C5: `code_run` is left out of a crew where it cannot run.
        availability={
            CODE_RUN_ENTRYPOINT: CodeRunAvailability(
                engine=db_engine, runtime=Settings().code_run_available()
            )
        },
    )
