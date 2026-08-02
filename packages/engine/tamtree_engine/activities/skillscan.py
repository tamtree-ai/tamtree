"""§6.5 skill-scan activities (P7.8) for `SkillScanWorkflow`.

The scan itself (secret/entropy + injection heuristics + size), the verdict
write, the agent detach, and the audit row all live behind the
`SkillScanGateway` seam in the server, so the engine never imports the scan code
or the guardrail detectors (§20.2). This module owns only the Temporal-shaped
envelope.
"""

from temporalio import activity

from tamtree_engine.activities.boundary import (
    run_error_boundary,
    worker_misconfigured,
)
from tamtree_engine.models import SkillScanFail, SkillScanInput, SkillScanResult
from tamtree_engine.runtime import RuntimeContext
from tamtree_engine.stores import SkillScanGateway

__all__ = ["SkillScanActivities"]


class SkillScanActivities:
    """Class-based activities receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    def _gateway(self) -> SkillScanGateway:
        if self._ctx.skill_scans is None:
            raise worker_misconfigured("a skill-scan gateway")
        return self._ctx.skill_scans

    @activity.defn
    @run_error_boundary
    async def run_skill_scan(self, inp: SkillScanInput) -> SkillScanResult:
        """Scan the version, persist the verdict, and detach + audit on a flip
        into quarantine (all inside the gateway's one RLS transaction)."""
        return await self._gateway().scan(inp.workspace_id, inp.skill_version_id)

    @activity.defn
    @run_error_boundary
    async def mark_scan_failed(self, inp: SkillScanFail) -> None:
        """Fail-closed: leave the version `pending` when the scan could not
        complete (the workflow calls this after retries are exhausted)."""
        await self._gateway().mark_failed(inp.workspace_id, inp.skill_version_id, error=inp.error)
