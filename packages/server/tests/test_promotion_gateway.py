"""P7.5 `PgPromotionGateway` against real Postgres, under the worker role
(`tamtree_engine`) the `PromotionWorkflow` finalize activity runs as — this
exercises the §10.2 writes on `flows`/`flow_versions` and the fail-closed gate
logic alongside the RLS tenant fence.

Trigger re-registration (active-flow republish) is not driven here — every
seeded flow is inactive, so `_activate` skips it; the runs-namespace client is
covered by the API dispatch test and manual runs."""

import uuid

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_engine import PromotionGateItem
from tamtree_kernel.ids import uuid7
from tamtree_server.promotiongateway import PgPromotionGateway


async def _seed_workspace(admin_engine: AsyncEngine) -> str:
    workspace_id = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :slug, :slug)"),
            {"id": workspace_id, "slug": f"promo-{workspace_id[:8]}"},
        )
    return workspace_id


async def _seed_flow_with_candidate(
    admin_engine: AsyncEngine, workspace_id: str, *, version: int = 2
) -> tuple[str, str]:
    """An inactive flow with an active v1 plus a `pending_gate` candidate v2.
    Returns (flow_id, candidate_version_id)."""
    flow_id = str(uuid7())
    v1_id = str(uuid7())
    candidate_id = str(uuid7())
    definition = '{"flow_type": "pipeline", "nodes": [], "connections": []}'
    async with admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO flows (id, workspace_id, name, flow_type, is_active)"
                " VALUES (:id, :ws, :name, 'pipeline', false)"
            ),
            {"id": flow_id, "ws": workspace_id, "name": f"flow-{flow_id[-8:]}"},
        )
        for vid, ver, status in ((v1_id, 1, "published"), (candidate_id, version, "pending_gate")):
            await conn.execute(
                text(
                    "INSERT INTO flow_versions (id, workspace_id, flow_id, version, definition,"
                    " status) VALUES (:id, :ws, :flow, :ver, CAST(:def AS jsonb), :status)"
                ),
                {
                    "id": vid,
                    "ws": workspace_id,
                    "flow": flow_id,
                    "ver": ver,
                    "def": definition,
                    "status": status,
                },
            )
        await conn.execute(
            text("UPDATE flows SET active_version_id = :vid WHERE id = :id"),
            {"vid": v1_id, "id": flow_id},
        )
    return flow_id, candidate_id


async def _seed_eval_run(
    admin_engine: AsyncEngine,
    workspace_id: str,
    flow_id: str,
    *,
    version: int,
    status: str,
    score: float | None,
) -> tuple[str, str]:
    """A suite + one finished eval_run for it. Returns (suite_id, eval_run_id)."""
    suite_id = str(uuid7())
    eval_run_id = str(uuid7())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO eval_suites (id, workspace_id, name) VALUES (:id, :ws, :name)"),
            {"id": suite_id, "ws": workspace_id, "name": f"suite-{suite_id[-8:]}"},
        )
        await conn.execute(
            text(
                "INSERT INTO eval_runs (id, workspace_id, suite_id, flow_id, flow_version,"
                " status, score) VALUES (:id, :ws, :suite, :flow, :ver, :status, :score)"
            ),
            {
                "id": eval_run_id,
                "ws": workspace_id,
                "suite": suite_id,
                "flow": flow_id,
                "ver": version,
                "status": status,
                "score": score,
            },
        )
    return suite_id, eval_run_id


async def _version_state(admin_engine: AsyncEngine, version_id: str) -> tuple[str, float | None]:
    async with admin_engine.begin() as conn:
        row = (
            await conn.execute(
                text("SELECT status, eval_score FROM flow_versions WHERE id = :id"),
                {"id": version_id},
            )
        ).first()
    assert row is not None
    return row.status, (float(row.eval_score) if row.eval_score is not None else None)


async def _active_version_id(admin_engine: AsyncEngine, flow_id: str) -> str | None:
    async with admin_engine.begin() as conn:
        value = (
            await conn.execute(
                text("SELECT active_version_id FROM flows WHERE id = :id"), {"id": flow_id}
            )
        ).scalar_one()
    return str(value) if value is not None else None


async def test_all_gates_pass_activates_the_candidate(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws = await _seed_workspace(admin_engine)
    flow_id, candidate_id = await _seed_flow_with_candidate(admin_engine, ws)
    suite_a, run_a = await _seed_eval_run(
        admin_engine, ws, flow_id, version=2, status="succeeded", score=0.95
    )
    suite_b, run_b = await _seed_eval_run(
        admin_engine, ws, flow_id, version=2, status="succeeded", score=0.91
    )
    gateway = PgPromotionGateway(engine_role_engine)

    outcome = await gateway.finalize_promotion(
        ws,
        flow_id=flow_id,
        version_id=candidate_id,
        candidate_version=2,
        gates=[
            PromotionGateItem(eval_run_id=run_a, suite_id=suite_a, threshold=0.9),
            PromotionGateItem(eval_run_id=run_b, suite_id=suite_b, threshold=0.9),
        ],
    )

    assert outcome.published is True
    assert outcome.eval_score == 0.91  # the binding (minimum) score
    assert all(r.passed for r in outcome.results)
    status, eval_score = await _version_state(admin_engine, candidate_id)
    assert status == "published"
    assert eval_score == 0.91
    assert await _active_version_id(admin_engine, flow_id) == candidate_id


async def test_one_gate_below_threshold_blocks(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws = await _seed_workspace(admin_engine)
    flow_id, candidate_id = await _seed_flow_with_candidate(admin_engine, ws)
    prior_active = await _active_version_id(admin_engine, flow_id)
    suite_a, run_a = await _seed_eval_run(
        admin_engine, ws, flow_id, version=2, status="succeeded", score=0.95
    )
    suite_b, run_b = await _seed_eval_run(
        admin_engine, ws, flow_id, version=2, status="succeeded", score=0.5
    )
    gateway = PgPromotionGateway(engine_role_engine)

    outcome = await gateway.finalize_promotion(
        ws,
        flow_id=flow_id,
        version_id=candidate_id,
        candidate_version=2,
        gates=[
            PromotionGateItem(eval_run_id=run_a, suite_id=suite_a, threshold=0.9),
            PromotionGateItem(eval_run_id=run_b, suite_id=suite_b, threshold=0.9),
        ],
    )

    assert outcome.published is False
    status, _ = await _version_state(admin_engine, candidate_id)
    assert status == "blocked"
    # The active version was not moved to the blocked candidate.
    assert await _active_version_id(admin_engine, flow_id) == prior_active


async def test_failed_or_missing_eval_run_fails_closed(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws = await _seed_workspace(admin_engine)
    flow_id, candidate_id = await _seed_flow_with_candidate(admin_engine, ws)
    # A run that failed (no score) and a run id that resolves to nothing.
    suite_a, run_a = await _seed_eval_run(
        admin_engine, ws, flow_id, version=2, status="failed", score=None
    )
    gateway = PgPromotionGateway(engine_role_engine)

    outcome = await gateway.finalize_promotion(
        ws,
        flow_id=flow_id,
        version_id=candidate_id,
        candidate_version=2,
        gates=[
            PromotionGateItem(eval_run_id=run_a, suite_id=suite_a, threshold=0.9),
            PromotionGateItem(eval_run_id=str(uuid7()), suite_id=suite_a, threshold=0.9),
        ],
    )

    assert outcome.published is False
    assert all(r.passed is False for r in outcome.results)
    status, _ = await _version_state(admin_engine, candidate_id)
    assert status == "blocked"
