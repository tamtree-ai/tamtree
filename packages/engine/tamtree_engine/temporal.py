"""P1.3 Temporal bootstrap: Pydantic payload converter, client factory,
worker factory, and the hello-world workflow that proves the wiring
(pydantic models through history, durable timer, class-based activity
resolving an extension family via `RuntimeContext.registry`).

`PipelineWorkflow` + the §6.5 pipeline activities registered at P1.5;
`CrewWorkflow` lands at P4."""

import asyncio
from collections.abc import Callable, Mapping
from datetime import timedelta
from typing import Any

from temporalio import activity, workflow

# The workflow sandbox re-imports this module per workflow run; these imports
# are deterministic from workflow code, so pass them through instead of
# letting the sandbox re-validate their whole transitive import graph.
with workflow.unsafe.imports_passed_through():
    import tamtree_kernel
    import tamtree_plugin_sdk
    from pydantic import BaseModel
    from tamtree_kernel.errors import TamtreeRunError
    from temporalio.client import Client
    from temporalio.common import RetryPolicy
    from temporalio.contrib.pydantic import pydantic_data_converter
    from temporalio.worker import Worker
    from temporalio.worker.workflow_sandbox import SandboxedWorkflowRunner, SandboxRestrictions

    from tamtree_engine.activities import (
        AppBuildActivities,
        CodePackageActivities,
        ComposerActivities,
        CrewActivities,
        DigestActivities,
        EvalActivities,
        GuardrailActivities,
        KbIngestActivities,
        PipelineActivities,
        PromotionActivities,
        SkillScanActivities,
        WorkspaceRuntimeActivities,
    )
    from tamtree_engine.activities.boundary import run_error_boundary
    from tamtree_engine.digest import DigestSignaller
    from tamtree_engine.runtime import NAMESPACE_RUNS, RuntimeContext
    from tamtree_engine.workflows import (
        AppBuildSweepWorkflow,
        AppImageGcWorkflow,
        AssetExpiryWorkflow,
        AssetTrashPurgeWorkflow,
        BinaryGcWorkflow,
        CallbackDeliveryWorkflow,
        CodePackageResolveWorkflow,
        ComposerWorkflow,
        CrewWorkflow,
        DigestSweepWorkflow,
        DigestWorkflow,
        EvalRunWorkflow,
        GuardrailDriftWorkflow,
        KbIngestWorkflow,
        KbSyncSweepWorkflow,
        OnlineEvalWorkflow,
        PartitionMaintenanceWorkflow,
        PipelineWorkflow,
        PollFireWorkflow,
        PollSampleWorkflow,
        PrivacyEraseWorkflow,
        PromotionWorkflow,
        ResumeTokenSweepWorkflow,
        ScheduleFireWorkflow,
        SkillScanWorkflow,
        StepTestWorkflow,
        TraceRetentionWorkflow,
        WorkspaceRuntimeSweepWorkflow,
    )
    from tamtree_engine.worklog import install_worker_log_hygiene

# tamtree packages are deterministic from workflow code (the kernel does no
# I/O at import time); without this the sandbox re-validates their whole
# transitive import graph (pydantic -> httpx -> urllib) and refuses to boot.
# The plugin contract is its own package since D17 P3, and a package missing
# here is re-imported per workflow — a second `Item` class object, and
# `isinstance` failing inside workflows. Named by import, not by string, so a
# rename cannot drop one silently (T0.3 R2).
_PASSTHROUGH_PACKAGES = ("tamtree_engine", tamtree_kernel.__name__, tamtree_plugin_sdk.__name__)
_WORKFLOW_RUNNER = SandboxedWorkflowRunner(
    restrictions=SandboxRestrictions.default.with_passthrough_modules(*_PASSTHROUGH_PACKAGES)
)


class ResolveExtensionInput(BaseModel):
    family: str  # typed-lookup name, e.g. "guardrails"
    name: str  # registered implementation name


class ResolveExtensionOutput(BaseModel):
    family: str
    name: str
    implementation: str  # qualified class name of the resolved implementation


class HelloInput(BaseModel):
    extension: ResolveExtensionInput
    wait_seconds: float = 0.0


class TestConnectionInput(BaseModel):
    """CHG-B3 test-connection probe payload — no secrets cross the wire, the
    worker resolves + decrypts the credential itself (§7)."""

    workspace_id: str
    profile_id: str


class ProbeResult(BaseModel):
    """The engine-side mirror of `tamtree_ai.models.TestConnectionResult`;
    the engine never imports the AI layer's types (sibling layers, rule 1)."""

    ok: bool
    message: str
    latency_ms: int
    #: P5.1: vector width from an embedding probe; `None` for every other
    #: modality. Defaulted so a worker on the older shape still deserializes.
    dim: int | None = None


class SystemActivities:
    """Class-based activities receiving the RuntimeContext (§6.5)."""

    def __init__(self, ctx: RuntimeContext) -> None:
        self._ctx = ctx

    @activity.defn
    @run_error_boundary
    async def resolve_extension(self, inp: ResolveExtensionInput) -> ResolveExtensionOutput:
        """Resolve an extension-family implementation through the registry —
        never a concrete import (§20.2 rule 4)."""
        registry = self._ctx.registry
        lookups: dict[str, Callable[[], Mapping[str, object]]] = {
            "nodes": registry.nodes,
            "guardrails": registry.guardrails,
            "judges": registry.judges,
            "memory_stores": registry.memory_stores,
            "skill_sources": registry.skill_sources,
            "knowledge_sources": registry.knowledge_sources,
            "vector_stores": registry.vector_stores,
            "credential_providers": registry.credential_providers,
        }
        if inp.family not in lookups:
            raise TamtreeRunError.of(
                "platform.worker_misconfigured", f"unknown extension family {inp.family!r}"
            )
        implementations = lookups[inp.family]()
        if inp.name not in implementations:
            # Asking for an extension this worker does not have is a
            # deployment fault, not the tenant's: classify it deliberately so
            # the boundary reports the name and hands the tenant the generic
            # platform sentence.
            raise TamtreeRunError.of(
                "platform.worker_misconfigured",
                f"no {inp.family} implementation named {inp.name!r}",
            )
        implementation = implementations[inp.name]
        return ResolveExtensionOutput(
            family=inp.family,
            name=inp.name,
            implementation=type(implementation).__qualname__,
        )

    @activity.defn
    @run_error_boundary
    async def probe_model_connection(self, inp: TestConnectionInput) -> ProbeResult:
        """CHG-B3: resolve + decrypt the model profile through the
        `ModelResolver` seam (in this worker) and probe the provider. Provider
        errors come back as `ok=False` from the seam, not as activity failures,
        so no retry is warranted."""
        if self._ctx.models is None:
            raise RuntimeError("model resolver unavailable on this worker")
        result = await self._ctx.models.test_connection(inp.workspace_id, inp.profile_id)
        return ProbeResult(**result)


@workflow.defn
class HelloWorkflow:
    """Hello-world: a durable timer plus one activity round-trip, with
    Pydantic models through history via the pydantic payload converter."""

    @workflow.run
    async def run(self, inp: HelloInput) -> ResolveExtensionOutput:
        if inp.wait_seconds > 0:
            await workflow.sleep(inp.wait_seconds)
        return await workflow.execute_activity_method(
            SystemActivities.resolve_extension,
            inp.extension,
            start_to_close_timeout=timedelta(seconds=30),
        )


@workflow.defn
class TestConnectionWorkflow:
    """CHG-B3: a one-activity wrapper so the `api` can drive the worker-side
    probe synchronously (`execute_workflow`) without holding any provider
    credential. Single attempt — `probe_model_connection` already turns
    provider failures into a result, so a retry would only repeat a real
    outcome."""

    @workflow.run
    async def run(self, inp: TestConnectionInput) -> ProbeResult:
        return await workflow.execute_activity_method(
            SystemActivities.probe_model_connection,
            inp,
            start_to_close_timeout=timedelta(seconds=15),
            retry_policy=RetryPolicy(maximum_attempts=1),
        )


WORKFLOWS: list[type] = [
    AppBuildSweepWorkflow,
    AppImageGcWorkflow,
    AssetExpiryWorkflow,
    AssetTrashPurgeWorkflow,
    BinaryGcWorkflow,
    CallbackDeliveryWorkflow,
    CodePackageResolveWorkflow,
    ComposerWorkflow,
    CrewWorkflow,
    DigestSweepWorkflow,
    DigestWorkflow,
    EvalRunWorkflow,
    GuardrailDriftWorkflow,
    HelloWorkflow,
    KbIngestWorkflow,
    KbSyncSweepWorkflow,
    OnlineEvalWorkflow,
    PartitionMaintenanceWorkflow,
    PipelineWorkflow,
    PollFireWorkflow,
    PollSampleWorkflow,
    PrivacyEraseWorkflow,
    PromotionWorkflow,
    ResumeTokenSweepWorkflow,
    ScheduleFireWorkflow,
    SkillScanWorkflow,
    StepTestWorkflow,
    TestConnectionWorkflow,
    TraceRetentionWorkflow,
    WorkspaceRuntimeSweepWorkflow,
]


async def connect(address: str, namespace: str) -> Client:
    """Client with the Pydantic payload converter — every payload through
    history is a Pydantic model (§6.5)."""
    return await Client.connect(
        address, namespace=namespace, data_converter=pydantic_data_converter
    )


def worker_activities(
    ctx: RuntimeContext, *, eval_runs_client: Client | None = None
) -> list[Callable[..., Any]]:
    """Every activity this worker serves, bound to the boot-time context.

    Separate from `create_worker` so it can be read without a Temporal client
    — the T1.3 reflection test walks exactly this list to prove no activity
    escaped the error boundary (an unwrapped one is the incident recurring).
    """

    async def _eval_runs_client() -> Client:
        assert eval_runs_client is not None
        return eval_runs_client

    async def _connect_runs() -> Client:
        return await connect(ctx.settings.temporal_address, NAMESPACE_RUNS)

    # Digest: `signal_with_start` on a key's `DigestWorkflow`, which lives in
    # the runs namespace whichever namespace this worker serves — the sweep
    # runs in tamtree-system. One signaller, so one lazily-made client.
    digest_signaller = DigestSignaller(
        _eval_runs_client if eval_runs_client is not None else _connect_runs
    )
    system = SystemActivities(ctx)
    pipeline = PipelineActivities(ctx, digest_signaller=digest_signaller)
    digest = DigestActivities(ctx, signaller=digest_signaller)
    crew = CrewActivities(ctx)
    composer = ComposerActivities(ctx)
    kb_ingest = KbIngestActivities(ctx)
    guardrails = GuardrailActivities(ctx)
    evals = EvalActivities(
        ctx,
        runs_client_factory=_eval_runs_client if eval_runs_client is not None else None,
    )
    promotions = PromotionActivities(ctx)
    skillscan = SkillScanActivities(ctx)
    code_packages = CodePackageActivities(ctx)
    workspace_runtimes = WorkspaceRuntimeActivities(ctx)
    app_builds = AppBuildActivities(ctx)
    return [
        system.resolve_extension,
        system.probe_model_connection,
        pipeline.load_execution_plan,
        pipeline.sweep_orphan_binaries,
        pipeline.purge_asset_trash,
        pipeline.sweep_expired_assets,
        pipeline.purge_expired_traces,
        pipeline.sweep_resume_tokens,
        pipeline.ensure_partitions,
        digest.digest_status,
        digest.release_digest,
        digest.sweep_digests,
        pipeline.run_node,
        pipeline.test_step,
        pipeline.create_scheduled_run,
        pipeline.execute_poll,
        pipeline.sample_poll,
        pipeline.record_poll_error,
        pipeline.run_agent_step,
        pipeline.finish_node,
        pipeline.poll_node,
        pipeline.settle_waiting_step,
        pipeline.prepare_wait_resume,
        pipeline.finish_wait,
        pipeline.persist_error_output,
        pipeline.persist_crew_node_output,
        pipeline.stage_crew_input,
        pipeline.stage_subflow_input,
        pipeline.persist_subflow_node_output,
        pipeline.stage_loop_iteration,
        pipeline.collect_loop_iteration,
        pipeline.evaluate_loop_condition,
        pipeline.finalize_loop_output,
        pipeline.park_for_approval,
        pipeline.resume_from_approval,
        pipeline.create_error_run,
        pipeline.emit_output,
        pipeline.release_record_claims,
        pipeline.finalize_run,
        crew.load_crew,
        crew.run_crew_segment,
        crew.park_crew_for_human,
        crew.resume_crew_from_human,
        crew.finalize_conversation,
        crew.extract_user_memory,
        crew.erase_threads,
        crew.prepare_pipeline_call,
        crew.collect_pipeline_call,
        composer.run_composer_turn,
        composer.fail_composer_turn,
        kb_ingest.prepare_ingest,
        kb_ingest.run_ingest,
        kb_ingest.complete_ingest,
        kb_ingest.fail_ingest,
        kb_ingest.scan_due_kbs,
        kb_ingest.mark_kbs_synced,
        workspace_runtimes.scan_runtimes,
        workspace_runtimes.reconcile_egress_gateway,
        workspace_runtimes.reconcile_runtime,
        app_builds.scan_app_builds,
        app_builds.build_app_version,
        app_builds.collect_app_images,
        app_builds.reconcile_app_deployments,
        guardrails.run_async_guardrails,
        guardrails.list_drift_targets,
        guardrails.detect_guardrail_drift,
        evals.load_eval_plan,
        evals.run_eval_case,
        evals.finalize_eval_run,
        evals.list_online_targets,
        evals.sample_online_runs,
        evals.judge_online_sample,
        evals.rollup_quality,
        promotions.finalize_promotion,
        skillscan.run_skill_scan,
        skillscan.mark_scan_failed,
        code_packages.resolve_code_packages,
        code_packages.mark_resolve_failed,
    ]


def create_worker(
    client: Client, ctx: RuntimeContext, task_queue: str, *, eval_runs_client: Client | None = None
) -> Worker:
    """One worker per task queue; activities share the boot-time context.

    `eval_runs_client` overrides the runs-namespace client the P7.4
    `run_eval_case` activity starts child runs through (tests inject the
    time-skipping environment's client); by default the activity connects
    to `ctx.settings.temporal_address` / `tamtree-runs` on first use."""
    return Worker(
        client,
        task_queue=task_queue,
        workflows=WORKFLOWS,
        activities=worker_activities(ctx, eval_runs_client=eval_runs_client),
        workflow_runner=_WORKFLOW_RUNNER,
    )


async def run_worker(ctx: RuntimeContext) -> None:
    """`tamtree worker` entry: serve every configured task queue until
    cancelled."""
    # T2.3: one structured line per classified failure instead of temporalio's
    # full traceback per attempt, and run coordinates on every line an activity
    # emits. Installed here rather than in the CLI so an embedded worker (the
    # local runner, the tests) gets the same log shape.
    install_worker_log_hygiene()
    client = await connect(ctx.settings.temporal_address, ctx.settings.namespace)
    workers = [create_worker(client, ctx, queue) for queue in ctx.settings.task_queues]
    async with asyncio.TaskGroup() as group:
        for worker in workers:
            group.create_task(worker.run())
