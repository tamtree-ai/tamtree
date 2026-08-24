"""§6.5 App Runtime reconciliation activities (D16 batch 3), for
`WorkspaceRuntimeSweepWorkflow`.

Two activities and no logic worth the name: one asks which runtimes need
attention, the other reconciles exactly one of them. Everything that knows what
a runtime *is* — the chart, the pod, the health handshake, the isolation report
— lives behind `WorkspaceRuntimeReconciler` in the server, because all of it is
control-plane knowledge and the engine holds none of it.

**Why one activity per workspace rather than one per tick.** A sweep that
reconciled the fleet inside a single activity would retry the whole fleet when
one pod was unreachable, and a tenant whose cluster is having a bad minute would
take every other tenant's reconcile down with it. Per-workspace activities make
the blast radius one workspace, give each its own retry budget, and put the
partial progress in the workflow history where an operator can read it.
"""

from temporalio import activity

from tamtree_engine.activities.boundary import run_error_boundary
from tamtree_engine.models import (
    EgressGatewayResult,
    RuntimeReconcileInput,
    RuntimeReconcileResult,
    RuntimeSweepInput,
    RuntimeSweepScan,
)
from tamtree_engine.runtime import RuntimeContext

__all__ = ["WorkspaceRuntimeActivities"]


class WorkspaceRuntimeActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    @activity.defn
    @run_error_boundary
    async def scan_runtimes(self, inp: RuntimeSweepInput) -> RuntimeSweepScan:
        """Which workspaces' runtimes need reconciling this tick.

        A worker booted without the seam — a self-host deployment, the CLI local
        runner, the kernel smoke — has no fleet to reconcile and reports an
        empty scan rather than failing the schedule, matching the retention,
        partition and KB-sync ticks.
        """
        if self._ctx.workspace_runtimes is None:
            return RuntimeSweepScan()
        workspace_ids = await self._ctx.workspace_runtimes.scan(limit=inp.max_runtimes)
        return RuntimeSweepScan(workspace_ids=workspace_ids)

    @activity.defn
    @run_error_boundary
    async def reconcile_egress_gateway(self, inp: RuntimeSweepInput) -> EgressGatewayResult:
        """The fleet's egress policy, rendered into the shared gateway.

        One activity per tick rather than one per workspace — the opposite of
        the choice above, and for the same reason. The gateway is one release
        holding every tenant's allowlist: reconciling it per workspace would
        have each apply rewrite everyone else's policy, N times a tick, rolling
        a pod that sits on every tenant's egress path each time.

        It takes the sweep's own input because it needs nothing of its own and a
        second single-field model would be a second thing to keep in step.
        """
        if self._ctx.workspace_runtimes is None:
            return EgressGatewayResult()
        return await self._ctx.workspace_runtimes.reconcile_egress()

    @activity.defn
    @run_error_boundary
    async def reconcile_runtime(self, inp: RuntimeReconcileInput) -> RuntimeReconcileResult:
        """One workspace: apply desired state, dial the pod, record what was
        seen. Safe to retry — the implementation re-reads the row it is acting
        on and every write it makes is the same write again."""
        if self._ctx.workspace_runtimes is None:
            return RuntimeReconcileResult(
                workspace_id=inp.workspace_id,
                status="unknown",
                reason="no reconciler on this worker",
            )
        return await self._ctx.workspace_runtimes.reconcile(inp.workspace_id)
