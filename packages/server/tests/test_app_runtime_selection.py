"""Driver selection (D16, §17.6): which runtime a Code step reaches, and why.

`build_code_runtime` is the one place that answers. These tests exist because
the wrong answer is not a crash — it is tenant code running in a weaker sandbox
than the deployment believes it is using, which is exactly the failure SEC-D3
is written against.
"""

from typing import Any

import pytest
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_sdk import ToolLimits, ToolResult, ToolSpec
from tamtree_sdk.workspace_runtime import GrpcWorkspaceRuntime
from tamtree_server.app_runtime import PostgresEndpointResolver
from tamtree_server.settings import Settings
from tamtree_server.tool_runtime_wiring import build_code_runtime


class FakeSubprocessRuntime:
    name = "subprocess"

    async def execute(
        self,
        tool: ToolSpec,
        input: dict[str, Any],
        *,
        workspace_id: str,
        idempotency_key: str | None,
        limits: ToolLimits,
        binary_store: Any | None = None,
    ) -> ToolResult:
        return ToolResult(ok=True, output={}, error=None, duration_ms=0)


def _settings(**env: str) -> Settings:
    return Settings(**env)  # type: ignore[arg-type]


def test_without_an_endpoint_the_subprocess_driver_is_kept() -> None:
    """The default, and the whole self-host story: nothing configured means
    nothing changes."""
    subprocess_runtime = FakeSubprocessRuntime()
    assert build_code_runtime(_settings(), subprocess_runtime) is subprocess_runtime


def test_an_endpoint_selects_the_app_runtime_driver() -> None:
    selected = build_code_runtime(
        _settings(TAMTREE_APP_RUNTIME_ENDPOINT="127.0.0.1:50051"), FakeSubprocessRuntime()
    )
    assert isinstance(selected, GrpcWorkspaceRuntime)


def test_the_subprocess_driver_is_not_kept_as_a_fallback() -> None:
    """Falling back to a weaker boundary when the stronger one is unreachable is
    what SEC-D3 forbids. The selected driver holds no reference to the one it
    replaced, so there is nothing to fall back *to*."""
    subprocess_runtime = FakeSubprocessRuntime()
    selected = build_code_runtime(
        _settings(TAMTREE_APP_RUNTIME_ENDPOINT="127.0.0.1:50051"), subprocess_runtime
    )
    assert subprocess_runtime not in vars(selected).values()


def test_a_single_endpoint_is_refused_on_hosted_multi_tenant() -> None:
    """One address for every workspace is one pod for every tenant. Hosted
    resolves per workspace, so the single-tenant setting is refused at boot
    rather than quietly ignored — a setting that silently does nothing is how an
    operator comes to believe it did something."""
    with pytest.raises(RuntimeError, match="per-workspace runtime resolution"):
        build_code_runtime(
            _settings(
                TAMTREE_APP_RUNTIME_ENDPOINT="127.0.0.1:50051",
                TAMTREE_DEPLOYMENT_PROFILE="hosted",
            ),
            FakeSubprocessRuntime(),
        )


async def test_hosted_resolves_per_workspace(app_engine: AsyncEngine) -> None:
    """Batch 3's seam: on hosted the driver is always the App Runtime one, and
    its resolver reads `workspace_runtimes` — one answer per tenant, not one per
    deployment."""
    selected = build_code_runtime(
        _settings(TAMTREE_DEPLOYMENT_PROFILE="hosted"),
        FakeSubprocessRuntime(),
        db_engine=app_engine,
    )
    assert isinstance(selected, GrpcWorkspaceRuntime)
    assert isinstance(vars(selected)["_resolver"], PostgresEndpointResolver)


async def test_hosted_keeps_no_subprocess_fallback(app_engine: AsyncEngine) -> None:
    """A hosted workspace with no runtime gets a failed step, not a quiet
    downgrade — which is only structurally true if the selected driver never
    holds the driver it replaced."""
    subprocess_runtime = FakeSubprocessRuntime()
    selected = build_code_runtime(
        _settings(TAMTREE_DEPLOYMENT_PROFILE="hosted"),
        subprocess_runtime,
        db_engine=app_engine,
    )
    assert subprocess_runtime not in vars(selected).values()


def test_hosted_without_a_database_refuses_to_boot() -> None:
    """The resolver *is* the control plane's database. A hosted process that
    cannot reach it cannot answer where a workspace executes, and guessing is
    the only failure that matters here."""
    with pytest.raises(RuntimeError, match="database engine"):
        build_code_runtime(_settings(TAMTREE_DEPLOYMENT_PROFILE="hosted"), FakeSubprocessRuntime())


def test_whitespace_is_not_configuration() -> None:
    subprocess_runtime = FakeSubprocessRuntime()
    settings = _settings(TAMTREE_APP_RUNTIME_ENDPOINT="   ")
    assert build_code_runtime(settings, subprocess_runtime) is subprocess_runtime
