"""P7.5 promotion-gate activity (tamtree-system, §6.5): the terminal
activation.

Everything server-shaped — reading each gate's `eval_runs` score, deciding
pass/fail, and activating the candidate flow version (moving
`active_version_id`, stamping `flow_versions.eval_score`, re-registering
triggers) — lives behind the `PromotionGateway` seam in the server, exactly
like `EvalGateway` keeps `tamtree_evals` out of the eval activities. What
lives here is Temporal-shaped: the workflow runs each `EvalRunWorkflow`
child, then calls this one activity to finalize.
"""

from temporalio import activity

from tamtree_engine.activities.boundary import (
    run_error_boundary,
    worker_misconfigured,
)
from tamtree_engine.models import PromotionInput, PromotionOutcome
from tamtree_engine.runtime import RuntimeContext

__all__ = ["PromotionActivities"]


class PromotionActivities:
    """Class-based activity receiving the boot-time RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    @activity.defn
    @run_error_boundary
    async def finalize_promotion(self, inp: PromotionInput) -> PromotionOutcome:
        """Activate the candidate version when every gate's suite scored
        `>= threshold`, else flip it to `blocked`. Fail-closed and idempotent
        (the gateway's writes are safe to replay)."""
        gateway = self._ctx.promotions
        if gateway is None:
            raise worker_misconfigured("a promotion gateway")
        return await gateway.finalize_promotion(
            inp.workspace_id,
            flow_id=inp.flow_id,
            version_id=inp.version_id,
            candidate_version=inp.candidate_version,
            gates=inp.gates,
        )
