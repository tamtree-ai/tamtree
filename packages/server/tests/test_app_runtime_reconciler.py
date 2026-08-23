"""The reconciler: the state machine that makes `workspace_runtimes` true.

Before this existed a row reached `ready` because someone typed it. These tests
exist to make sure it now reaches `ready` for exactly one reason — a pod
answered a health check and what it said met the floor — and that every other
outcome moves the row *away* from `ready`, since that is the direction in which
being wrong costs a refusal rather than an escape.

Everything runs against a real Postgres. The reconcile tests connect as
**`tamtree_engine`**, the role the worker actually uses, so the column-scoped
grants from the two migrations are part of what is under test: a write the
reconciler is not entitled to make fails here rather than in production.
"""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncEngine
from tamtree_server.app_runtime import evaluate_lift, load_runtime
from tamtree_server.app_runtime_reconciler import (
    PgWorkspaceRuntimeReconciler,
    RuntimeObservation,
    RuntimePlan,
    RuntimeWaker,
    build_workspace_runtime_reconciler,
    build_workspace_runtime_waker,
    runtime_endpoint,
)
from tamtree_server.settings import Settings

FLOOR: dict[str, Any] = {
    "runtime_class": "gvisor",
    "network_policy_enforced": True,
    "seccomp_enforced": True,
    "read_only_root_fs": True,
}


class FakeProvisioner:
    """A cluster that does what it is told, and remembers being told."""

    def __init__(self, *, fails: int = 0) -> None:
        self.applied: list[RuntimePlan] = []
        self.removed: list[str] = []
        self.scaled: list[bool] = []
        self._fails = fails

    async def scale(self, workspace_id: str, *, namespace: str, awake: bool) -> None:
        self._maybe_fail()
        self.scaled.append(awake)

    async def ensure(self, plan: RuntimePlan) -> None:
        self._maybe_fail()
        self.applied.append(plan)

    def _maybe_fail(self) -> None:
        """`fails=n` makes the next n helm calls raise, the way a real one does
        when the cluster refuses — shared by both verbs, because a cluster that
        will not take an apply will not take a scale either."""
        if self._fails:
            self._fails -= 1
            raise RuntimeError("helm upgrade failed: timed out waiting for the condition")

    async def remove(self, workspace_id: str, *, namespace: str) -> None:
        self.removed.append(workspace_id)


class FakeProbe:
    """A pod that answers however the test needs it to, one answer per call."""

    def __init__(self, *answers: RuntimeObservation | Exception) -> None:
        self._answers = list(answers)
        self.dialed: list[str] = []

    async def probe(self, endpoint: str) -> RuntimeObservation:
        self.dialed.append(endpoint)
        answer = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if isinstance(answer, Exception):
            raise answer
        return answer


def healthy(**overrides: Any) -> RuntimeObservation:
    """A pod answering the way a healthy one does, with whatever this test needs
    changed. Defaults go under the overrides, not beside them, so asking for a
    different contract major is an override rather than a duplicate argument."""
    fields: dict[str, Any] = {
        "serving": True,
        "contract_version": 1,
        "agent_version": "0.1.0",
        **overrides,
    }
    fields["isolation"] = {**FLOOR, **overrides.get("isolation", {})}
    return RuntimeObservation(**fields)


def settings(**overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "TAMTREE_APP_RUNTIME_NAMESPACE": "tamtree-runtimes",
        "TAMTREE_APP_RUNTIME_HEALTH_INTERVAL_S": "60",
        "TAMTREE_APP_RUNTIME_PROVISION_TIMEOUT_S": "600",
        **overrides,
    }
    return Settings(**values)


async def _workspace(admin_engine: AsyncEngine) -> str:
    ws = str(uuid.uuid4())
    async with admin_engine.begin() as conn:
        await conn.execute(
            text("INSERT INTO workspaces (id, name, slug) VALUES (:id, :s, :s)"),
            {"id": ws, "s": f"ws-{ws[:8]}"},
        )
    return ws


async def _seed(engine: AsyncEngine, workspace_id: str, **columns: Any) -> None:
    values: dict[str, Any] = {
        "status": "requested",
        "status_since": datetime.now(UTC),
        "endpoint": None,
        "contract_version": None,
        "isolation": None,
        "image_digest": None,
        "last_health_at": None,
        "last_used_at": None,
        "idle_gc_seconds": 300,
        **columns,
    }
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        await conn.execute(
            text(
                "INSERT INTO workspace_runtimes (workspace_id, status, status_since, endpoint,"
                " contract_version, isolation, image_digest, last_health_at, last_used_at,"
                " idle_gc_seconds)"
                " VALUES (:ws, :status, :status_since, :endpoint, :contract_version,"
                " CAST(:isolation AS jsonb), :image_digest, :last_health_at, :last_used_at,"
                " :idle_gc_seconds)"
            ),
            {
                "ws": workspace_id,
                **values,
                "isolation": json.dumps(values["isolation"]) if values["isolation"] else None,
            },
        )


async def _row(engine: AsyncEngine, workspace_id: str) -> Any:
    async with engine.begin() as conn:
        await conn.execute(
            text("SELECT set_config('app.workspace_id', :ws, true)"), {"ws": workspace_id}
        )
        return await load_runtime(conn, workspace_id)


def _reconciler(
    engine: AsyncEngine,
    *,
    provisioner: FakeProvisioner | None = None,
    probe: FakeProbe | None = None,
    **setting_overrides: Any,
) -> PgWorkspaceRuntimeReconciler:
    return PgWorkspaceRuntimeReconciler(
        engine,
        settings=settings(**setting_overrides),
        provisioner=provisioner,
        probe=probe or FakeProbe(healthy()),
    )


# --- the endpoint -------------------------------------------------------------


def test_the_endpoint_is_derived_not_discovered() -> None:
    """The release name, the Service name and the endpoint all come from the
    workspace id, so a row and its cluster objects cannot drift apart. `dns:///`
    because gRPC re-resolves it: a rolled pod keeps the Service and changes its
    address."""
    endpoint = runtime_endpoint("ws-1", namespace="tamtree-runtimes")
    assert endpoint == "dns:///tamtree-rt-ws-1.tamtree-runtimes.svc.cluster.local:50051"


# --- the sweep ----------------------------------------------------------------


async def test_the_sweep_finds_every_runtime_that_is_not_ready(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws_requested = await _workspace(admin_engine)
    ws_unhealthy = await _workspace(admin_engine)
    await _seed(admin_engine, ws_requested, status="requested")
    await _seed(admin_engine, ws_unhealthy, status="unhealthy")

    found = await _reconciler(engine_role_engine).scan(limit=50)
    assert set(found) >= {ws_requested, ws_unhealthy}


async def test_a_ready_runtime_is_re_probed_once_its_report_ages_out(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The security-relevant half of the scan. Admission reads the *stored*
    isolation report, so a runtime that stops meeting the floor keeps admitting
    work until this picks it up — which is why the interval is a parameter and
    not a polling preference."""
    fresh = await _workspace(admin_engine)
    stale = await _workspace(admin_engine)
    now = datetime.now(UTC)
    await _seed(admin_engine, fresh, status="ready", last_health_at=now)
    await _seed(admin_engine, stale, status="ready", last_health_at=now - timedelta(minutes=30))

    found = await _reconciler(engine_role_engine).scan(limit=50)
    assert stale in found
    assert fresh not in found


async def test_the_sweep_leaves_terminal_and_sleeping_runtimes_alone(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """`failed` is terminal by design — retrying it forever would turn an alert
    into background noise — and `sleeping` belongs to scale-to-zero, which does
    not exist yet. Both would otherwise be swept every minute for nothing."""
    failed = await _workspace(admin_engine)
    sleeping = await _workspace(admin_engine)
    await _seed(admin_engine, failed, status="failed")
    await _seed(admin_engine, sleeping, status="sleeping")

    found = await _reconciler(engine_role_engine).scan(limit=50)
    assert failed not in found
    assert sleeping not in found


async def test_the_stalest_runtime_is_reconciled_first(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """A capped tick must not starve the runtime nobody has heard from: with a
    limit of one, the one waiting longest is the one that gets the tick."""
    recent = await _workspace(admin_engine)
    ancient = await _workspace(admin_engine)
    now = datetime.now(UTC)
    await _seed(admin_engine, recent, status="unhealthy", last_health_at=now - timedelta(minutes=2))
    await _seed(admin_engine, ancient, status="unhealthy", last_health_at=now - timedelta(days=1))

    found = await _reconciler(engine_role_engine).scan(limit=1)
    assert found == [ancient]


# --- converging one runtime ---------------------------------------------------


async def test_a_requested_runtime_is_installed_probed_and_marked_ready(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The happy path, end to end in one tick: the chart is installed with this
    workspace's own limits, the pod is dialed, and what it said about itself is
    written down for admission to read."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="requested")
    provisioner, probe = FakeProvisioner(), FakeProbe(healthy())

    result = await _reconciler(engine_role_engine, provisioner=provisioner, probe=probe).reconcile(
        ws
    )

    assert (result.status, result.changed) == ("ready", True)
    assert [plan.workspace_id for plan in provisioner.applied] == [ws]
    assert provisioner.applied[0].cpu_millis == 1000  # D-RT4 default, from the row
    row = await _row(engine_role_engine, ws)
    assert row.status == "ready"
    assert row.endpoint == runtime_endpoint(ws, namespace="tamtree-runtimes")
    assert row.contract_version == 1
    assert row.isolation == FLOOR
    assert row.last_health_at is not None


async def test_a_ready_runtime_lifts_sec_d3_for_its_workspace(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The point of the whole batch: nothing else in the product changes, and
    the workspace may now run code — because a pod answered, not because a row
    was edited."""

    class Gate:
        async def check(self, workspace_id: str, feature: str) -> bool:
            return True

    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="requested")
    assert (await evaluate_lift(engine_role_engine, Gate(), ws)).lifted is False

    await _reconciler(engine_role_engine, provisioner=FakeProvisioner()).reconcile(ws)

    assert (await evaluate_lift(engine_role_engine, Gate(), ws)).lifted is True


async def test_a_steady_runtime_is_probed_but_not_re_applied(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Re-applying every chart every health interval would make the cadence a
    load on the API server rather than on this worker. Steady state is one dial
    per runtime per tick and nothing else."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="ready", endpoint="dns:///rt:50051", image_digest="sha:a")
    provisioner, probe = FakeProvisioner(), FakeProbe(healthy())

    result = await _reconciler(engine_role_engine, provisioner=provisioner, probe=probe).reconcile(
        ws
    )

    assert (result.status, result.changed) == ("ready", False)
    assert provisioner.applied == []
    assert probe.dialed == ["dns:///rt:50051"]


async def test_a_new_image_digest_rolls_the_pod(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """ "Was the escape fix rolled out to this tenant" (REM-4) has an answer only
    if a digest change actually reaches the pod. The row's recorded digest not
    matching the deployment's desired one is what triggers the apply."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine, ws, status="ready", endpoint="dns:///rt:50051", image_digest="sha:old"
    )
    provisioner = FakeProvisioner()

    await _reconciler(
        engine_role_engine,
        provisioner=provisioner,
        TAMTREE_APP_RUNTIME_IMAGE_DIGEST="sha:new",
    ).reconcile(ws)

    assert [plan.image_digest for plan in provisioner.applied] == ["sha:new"]


# --- every way a runtime fails to become ready --------------------------------


async def test_a_pod_that_cannot_be_dialed_while_provisioning_stays_provisioning(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """ "Not answering yet" is the normal first ten seconds of a pod's life. It
    is recorded with a reason and retried, not called a failure."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="provisioning", endpoint="dns:///rt:50051")
    probe = FakeProbe(RuntimeObservation(error="its App Runtime is not answering yet"))

    result = await _reconciler(
        engine_role_engine, provisioner=FakeProvisioner(), probe=probe
    ).reconcile(ws)

    assert result.status == "provisioning"
    row = await _row(engine_role_engine, ws)
    assert row.status_reason == "its App Runtime is not answering yet"
    # Nothing was learned about the pod, so nothing about the pod is recorded —
    # a stale `last_health_at` would make an unreachable runtime look freshly
    # verified to the admission check that reads it.
    assert row.last_health_at is None


async def test_a_runtime_that_never_comes_up_is_eventually_failed(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """`failed` exists so that "provisioning" cannot mean "forever". A tenant
    told their runtime is starting for an hour has been told nothing."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="provisioning",
        status_since=datetime.now(UTC) - timedelta(hours=1),
        endpoint="dns:///rt:50051",
    )
    probe = FakeProbe(RuntimeObservation(error="its App Runtime is not answering yet"))

    result = await _reconciler(
        engine_role_engine, provisioner=FakeProvisioner(), probe=probe
    ).reconcile(ws)

    assert result.status == "failed"
    assert (await _row(engine_role_engine, ws)).status_reason is not None


async def test_a_ready_runtime_that_stops_answering_becomes_unhealthy(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """And with it the lift goes: the next publish in that workspace refuses,
    which is the whole reason the sweep re-probes `ready` rows at all."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="ready",
        endpoint="dns:///rt:50051",
        contract_version=1,
        isolation=FLOOR,
    )
    probe = FakeProbe(RuntimeObservation(error="its App Runtime is not answering yet"))

    result = await _reconciler(engine_role_engine, probe=probe).reconcile(ws)

    assert (result.status, result.changed) == ("unhealthy", True)


async def test_a_pod_that_lost_the_isolation_floor_is_unhealthy_at_once(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """It answered, and what it said disqualifies it — a *reported* state, not a
    transient one. Waiting it out would leave admission reading a row that says
    a pod meets a floor the pod has just denied meeting."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="ready", endpoint="dns:///rt:50051", isolation=FLOOR)
    probe = FakeProbe(healthy(isolation={"runtime_class": ""}))

    result = await _reconciler(engine_role_engine, probe=probe).reconcile(ws)

    assert result.status == "unhealthy"
    assert "kernel-isolating" in (result.reason or "")


async def test_a_pod_speaking_another_contract_major_is_refused_not_negotiated(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The same refusal the client makes on the wire, made here so the row never
    tells admission that a runtime this build cannot speak to is usable."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="ready", endpoint="dns:///rt:50051")
    probe = FakeProbe(healthy(contract_version=2))

    result = await _reconciler(engine_role_engine, probe=probe).reconcile(ws)

    assert result.status == "unhealthy"
    assert "contract v2" in (result.reason or "")


async def test_an_unhealthy_runtime_that_recovers_becomes_ready_again(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Nothing about `unhealthy` is sticky. The row says what the last probe
    saw, which is what lets a workspace recover without an operator."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="unhealthy", endpoint="dns:///rt:50051")

    result = await _reconciler(engine_role_engine, probe=FakeProbe(healthy())).reconcile(ws)

    assert (result.status, result.changed) == ("ready", True)


async def test_a_failed_helm_apply_is_recorded_and_the_pod_is_not_dialed(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """There is nothing to dial: the apply is what would have created it.
    Probing anyway would report "not answering" and hide the real reason, which
    is the one an operator can act on."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="requested")
    probe = FakeProbe(healthy())

    result = await _reconciler(
        engine_role_engine, provisioner=FakeProvisioner(fails=1), probe=probe
    ).reconcile(ws)

    assert result.status == "provisioning"
    assert "helm" in (result.reason or "")
    assert probe.dialed == []


# --- the chaos gate: a pod dies mid-call --------------------------------------


async def test_a_reconcile_that_dies_mid_call_leaves_a_row_the_retry_can_use(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The batch gate. The activity's first attempt is killed inside the probe —
    after the status write, before anything was observed — and the retry has to
    converge without a hand on it.

    What makes that safe is that every write is idempotent and the row is
    re-read at the start of each attempt: the dead attempt leaves `provisioning`
    (true — the chart is installed), and the retry probes, succeeds, and marks
    `ready`. Nothing here is a compensation path; there is nothing to compensate.
    """
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="requested")
    provisioner = FakeProvisioner()
    probe = FakeProbe(ConnectionResetError("the pod went away mid-call"), healthy())
    reconciler = _reconciler(engine_role_engine, provisioner=provisioner, probe=probe)

    with pytest.raises(ConnectionResetError):
        await reconciler.reconcile(ws)

    interrupted = await _row(engine_role_engine, ws)
    assert interrupted.status == "provisioning"
    assert interrupted.last_health_at is None

    result = await reconciler.reconcile(ws)

    assert (result.status, result.changed) == ("ready", True)
    # The retry re-applied (the row was not `ready`), which is exactly what the
    # provisioner's idempotence is for — two installs of one release, one pod.
    assert len(provisioner.applied) == 2


# --- releasing a runtime ------------------------------------------------------


async def test_the_pod_is_torn_down_before_the_row_that_tracks_it(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Order is the whole of it. Dropping the row first would leave a pod
    running for a tenant the control plane no longer believes has one —
    untracked compute, with nothing left that knows to go and stop it."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="deprovisioning", endpoint="dns:///rt:50051")
    provisioner = FakeProvisioner()

    result = await _reconciler(engine_role_engine, provisioner=provisioner).reconcile(ws)

    assert result.status == "deprovisioning"
    assert provisioner.removed == [ws]
    # "No row" means "nothing is running for this tenant", which is only true
    # because the row goes last.
    assert await _row(engine_role_engine, ws) is None


async def test_a_release_that_fails_to_tear_down_keeps_its_row(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The same rule from the other side: an uninstall that raised may have left
    the pod up, so the row stays and the next tick tries again."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="deprovisioning")

    class Stubborn(FakeProvisioner):
        async def remove(self, workspace_id: str, *, namespace: str) -> None:
            raise RuntimeError("helm uninstall failed")

    with pytest.raises(RuntimeError):
        await _reconciler(engine_role_engine, provisioner=Stubborn()).reconcile(ws)

    assert await _row(engine_role_engine, ws) is not None


# --- deployments that provision nothing ---------------------------------------


async def test_a_deployment_with_no_chart_never_invents_an_endpoint(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Self-host and dev: something else owns the pod. Fabricating the address
    the hosted chart *would* have used would make the resolver hand the driver a
    target nothing answers on, and the failure would look like a broken pod
    rather than a deployment that provisions none."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="requested")
    probe = FakeProbe(healthy())

    result = await _reconciler(engine_role_engine, provisioner=None, probe=probe).reconcile(ws)

    assert result.status == "provisioning"
    assert "does not provision" in (result.reason or "")
    assert probe.dialed == []


async def test_the_reconciler_is_built_without_a_provisioner_unless_a_chart_is_set() -> None:
    """An absent provisioner cannot be called by mistake, which is why the
    difference between "owns a fleet" and "owns nothing" is the absence of a
    component rather than a flag inside one."""
    engine = None  # the constructor holds it; nothing here connects
    unset = build_workspace_runtime_reconciler(engine, settings=settings())  # type: ignore[arg-type]
    assert unset._provisioner is None
    configured = build_workspace_runtime_reconciler(
        engine,  # type: ignore[arg-type]
        settings=settings(TAMTREE_APP_RUNTIME_CHART="oci://ghcr.io/tamtree/workspace-runtime"),
    )
    assert configured._provisioner is not None


# --- scale to zero, and back (D-RT1) ------------------------------------------


async def test_an_idle_runtime_is_scaled_to_zero(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """D-RT1 closes here: a runtime nobody has used for `idle_gc_seconds` costs
    its tenant nothing until the next step. The row keeps its endpoint, contract
    major and isolation report, because all three were true when it last served
    and will be true again — and admission reads exactly those fields."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="ready",
        endpoint="dns:///rt:50051",
        contract_version=1,
        isolation=FLOOR,
        last_used_at=datetime.now(UTC) - timedelta(hours=1),
    )
    provisioner = FakeProvisioner()

    result = await _reconciler(engine_role_engine, provisioner=provisioner).reconcile(ws)

    assert (result.status, result.changed) == ("sleeping", True)
    assert provisioner.scaled == [False]
    row = await _row(engine_role_engine, ws)
    assert row.endpoint == "dns:///rt:50051"
    assert row.isolation == FLOOR


async def test_a_busy_runtime_is_left_alone(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="ready",
        endpoint="dns:///rt:50051",
        last_used_at=datetime.now(UTC),
    )
    provisioner = FakeProvisioner()

    result = await _reconciler(engine_role_engine, provisioner=provisioner).reconcile(ws)

    assert result.status == "ready"
    assert provisioner.scaled == []


async def test_a_workspace_can_opt_out_of_sleeping(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """`idle_gc_seconds = 0` is "keep it warm" — a real request, and a settable
    one rather than an argument to have."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="ready",
        endpoint="dns:///rt:50051",
        idle_gc_seconds=0,
        last_used_at=datetime.now(UTC) - timedelta(days=7),
    )
    provisioner = FakeProvisioner()

    result = await _reconciler(engine_role_engine, provisioner=provisioner).reconcile(ws)

    assert result.status == "ready"
    assert provisioner.scaled == []


async def test_a_runtime_that_was_never_used_still_sleeps(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Otherwise a workspace that provisioned a runtime and never ran anything
    keeps a pod forever, which is precisely the bill D-RT1 exists to stop.
    Idleness counts from when it became ready."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="ready",
        endpoint="dns:///rt:50051",
        status_since=datetime.now(UTC) - timedelta(hours=2),
        last_used_at=None,
    )

    result = await _reconciler(engine_role_engine, provisioner=FakeProvisioner()).reconcile(ws)

    assert result.status == "sleeping"


async def test_a_deployment_that_cannot_scale_never_records_that_it_did(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Sleeping is an action on a cluster. A control plane with no provisioner
    would be writing down a pod state it has no way to have caused."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="ready",
        endpoint="dns:///rt:50051",
        last_used_at=datetime.now(UTC) - timedelta(hours=1),
    )

    result = await _reconciler(engine_role_engine, provisioner=None).reconcile(ws)

    assert result.status != "sleeping"


async def test_the_sweep_does_not_probe_a_sleeping_runtime(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """There is nothing listening — that is the point. Probing it would report
    "unreachable" and demote a perfectly healthy idle workspace every minute."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="sleeping", endpoint="dns:///rt:50051")

    assert ws not in await _reconciler(engine_role_engine).scan(limit=50)


async def test_a_wake_that_never_lands_ends_unhealthy_not_failed(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Where it lands matters. A provision that never succeeded may have created
    nothing and needs an operator; a wake that never landed is a runtime that
    existed an hour ago, so the next tick rolls it rather than writing it off."""
    ws = await _workspace(admin_engine)
    await _seed(
        admin_engine,
        ws,
        status="waking",
        endpoint="dns:///rt:50051",
        status_since=datetime.now(UTC) - timedelta(hours=1),
    )
    probe = FakeProbe(RuntimeObservation(error="its App Runtime is not answering yet"))

    result = await _reconciler(
        engine_role_engine, provisioner=FakeProvisioner(), probe=probe
    ).reconcile(ws)

    assert result.status == "unhealthy"


async def test_a_wake_still_in_progress_is_reported_as_waking(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """Not `provisioning`: nothing is being created. Saying so would tell an
    admin watching the panel that their runtime is being rebuilt."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="waking", endpoint="dns:///rt:50051")
    probe = FakeProbe(RuntimeObservation(error="its App Runtime is not answering yet"))

    result = await _reconciler(
        engine_role_engine, provisioner=FakeProvisioner(), probe=probe
    ).reconcile(ws)

    assert result.status == "waking"


async def test_a_woken_runtime_is_recorded_ready_by_the_next_tick(
    admin_engine: AsyncEngine, engine_role_engine: AsyncEngine
) -> None:
    """The dispatch path does not write `ready` — it wakes the pod and gets on
    with the step. Confirming what the pod is remains the reconciler's, so the
    row catches up here with the full observation."""
    ws = await _workspace(admin_engine)
    await _seed(admin_engine, ws, status="waking", endpoint="dns:///rt:50051")

    result = await _reconciler(
        engine_role_engine, provisioner=FakeProvisioner(), probe=FakeProbe(healthy())
    ).reconcile(ws)

    assert (result.status, result.changed) == ("ready", True)


# --- the waker ---------------------------------------------------------------


async def test_the_waker_scales_up_and_waits_for_the_pod_to_serve() -> None:
    provisioner = FakeProvisioner()
    probe = FakeProbe(RuntimeObservation(error="not yet"), healthy())
    waker = RuntimeWaker(
        provisioner, probe, namespace="tamtree-runtimes", timeout_s=5, poll_interval_s=0.01
    )

    assert await waker("ws-1", "dns:///rt:50051") is True
    assert provisioner.scaled == [True]
    assert len(probe.dialed) == 2


async def test_the_waker_gives_up_rather_than_holding_the_step_forever() -> None:
    """Past the bound the step fails with a reason. Holding a worker slot until
    the step's own timeout would tell the user nothing they can act on."""
    probe = FakeProbe(RuntimeObservation(error="not yet"))
    waker = RuntimeWaker(
        FakeProvisioner(), probe, namespace="ns", timeout_s=0.05, poll_interval_s=0.01
    )

    assert await waker("ws-1", "dns:///rt:50051") is False


async def test_a_wake_that_cannot_scale_up_fails_rather_than_polls() -> None:
    """There is nothing to wait for: the scale is what would have started the
    pod. Polling anyway would burn the whole timeout to reach the same answer."""
    probe = FakeProbe(healthy())
    waker = RuntimeWaker(
        FakeProvisioner(fails=99), probe, namespace="ns", timeout_s=5, poll_interval_s=0.01
    )

    assert await waker("ws-1", "dns:///rt:50051") is False
    assert probe.dialed == []


def test_no_chart_means_nothing_can_be_woken() -> None:
    """Not a degraded wake — a deployment with no way to bring a pod back, where
    a sleeping runtime is a failed step with a legible reason."""
    assert build_workspace_runtime_waker(settings=settings()) is None
    assert (
        build_workspace_runtime_waker(
            settings=settings(TAMTREE_APP_RUNTIME_CHART="oci://ghcr.io/tamtree/workspace-runtime")
        )
        is not None
    )
