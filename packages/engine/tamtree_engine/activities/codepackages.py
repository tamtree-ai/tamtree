"""CN6 package-resolution activities (T3.1) for `CodePackageResolveWorkflow`.

Registry queries, version-pinning rules, and the lockfile write all live behind
the `CodePackageGateway` seam in the server, so the engine never imports a
registry client or the pip/npm rules (§20.2 rule 4). This module owns only the
Temporal-shaped envelope, exactly like `skillscan.py`.
"""

from temporalio import activity

from tamtree_engine.activities.boundary import (
    run_error_boundary,
    worker_misconfigured,
)
from tamtree_engine.models import (
    CodePackageResolveFail,
    CodePackageResolveInput,
    CodePackageResolveResult,
)
from tamtree_engine.runtime import RuntimeContext
from tamtree_engine.stores import CodePackageGateway

__all__ = ["CodePackageActivities"]


class CodePackageActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    def _gateway(self) -> CodePackageGateway:
        if self._ctx.code_packages is None:
            raise worker_misconfigured("a code-package gateway")
        return self._ctx.code_packages

    @activity.defn
    @run_error_boundary
    async def resolve_code_packages(self, inp: CodePackageResolveInput) -> CodePackageResolveResult:
        """Query the registry, lock exact versions + hashes, write the lockfile."""
        return await self._gateway().resolve(inp.workspace_id, inp.package_set_id)

    @activity.defn
    @run_error_boundary
    async def mark_resolve_failed(self, inp: CodePackageResolveFail) -> None:
        """Fail-closed: mark the set `failed` when resolution could not complete
        (the workflow calls this after retries are exhausted), so it can never be
        mistaken for `ready`."""
        await self._gateway().mark_failed(inp.workspace_id, inp.package_set_id, error=inp.error)
