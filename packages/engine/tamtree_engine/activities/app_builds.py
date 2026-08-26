"""§6.5 Pipeline B activities (D16 batch 6), for `AppBuildSweepWorkflow`.

Two activities and, deliberately, no knowledge of what a build is: one asks
which published versions still need an image, the other builds exactly one of
them. Everything that knows what an App image *contains* — the Dockerfile, the
BuildKit address, the registry, the scanner — lives behind `AppBuilder` in the
server, and behind that in the runtime repository. The engine's whole
contribution is *when* and *how many at once*.

**One activity per version, for the reason the runtime sweep has one per
workspace.** A build that hangs is one tenant's App, not the fleet's queue; each
gets its own retry budget, and the partial progress lands in the workflow
history where an operator can read which App is wedged rather than that the tick
failed.
"""

from temporalio import activity

from tamtree_engine.activities.boundary import run_error_boundary
from tamtree_engine.models import (
    AppBuildInput,
    AppBuildResult,
    AppBuildScan,
    AppBuildSweepInput,
    AppDeploymentReconcileResult,
    AppImageGcInput,
    AppImageGcResult,
)
from tamtree_engine.runtime import RuntimeContext

__all__ = ["AppBuildActivities"]


class AppBuildActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    @activity.defn
    @run_error_boundary
    async def scan_app_builds(self, inp: AppBuildSweepInput) -> AppBuildScan:
        """Which published versions still need an image.

        A worker booted without the seam — self-host without a BuildKit, the CLI
        local runner, the kernel smoke — reports an empty scan rather than
        failing the schedule, matching every other sweep here.
        """
        if self._ctx.app_builds is None:
            return AppBuildScan()
        targets = await self._ctx.app_builds.scan(limit=inp.max_versions)
        return AppBuildScan(targets=targets)

    @activity.defn
    @run_error_boundary
    async def build_app_version(self, inp: AppBuildInput) -> AppBuildResult:
        """One version: claim it, build it, write down what was built.

        Safe to retry — the implementation claims the row before it builds, so a
        second attempt on a version somebody else already took reports that
        version's status instead of building it twice.
        """
        if self._ctx.app_builds is None:
            return AppBuildResult(
                version_id=inp.version_id,
                status="pending",
                reason="no App builder on this worker",
            )
        return await self._ctx.app_builds.build(inp.workspace_id, inp.version_id)

    @activity.defn
    @run_error_boundary
    async def collect_app_images(self, inp: AppImageGcInput) -> AppImageGcResult:
        """Delete every App image nothing can run any more (REM-7).

        One activity per tick rather than one per workspace, which is the
        opposite of the build fan-out and for the opposite reason: the sweep
        reads one registry catalog and hands back one keep-map, so splitting it
        by workspace would list the same catalog N times a tick.
        """
        if self._ctx.app_builds is None:
            return AppImageGcResult()
        return AppImageGcResult(deleted=await self._ctx.app_builds.collect())

    @activity.defn
    @run_error_boundary
    async def reconcile_app_deployments(
        self, inp: AppBuildSweepInput
    ) -> AppDeploymentReconcileResult:
        """Make the cluster hold a pod for every App version a flow still pins
        (D-RT10 (a)).

        One activity per tick rather than one per workspace, and for the GC's
        reason rather than the build's: this reads one desired set and one list
        of installed releases, so splitting it by workspace would ask helm the
        same question N times a tick. A workspace whose install fails is counted
        inside the result, not raised — one App whose chart will not install is
        not a reason to abandon everyone else's.
        """
        if self._ctx.app_deployments is None:
            return AppDeploymentReconcileResult()
        return await self._ctx.app_deployments.reconcile()
