# Temporal

Find out how Tamtree is wired to Temporal: which process holds a client, what starts each workflow, which queue serves it, and what workflow code may not do.

!!! info "Before you start"
    For people changing the engine, the workers or anything that starts a workflow. Read [Repository map](../find-your-way/repo-map.md) and [Engine internals](engine.md) first. About 20 minutes.

Section numbers such as §6 refer to the [architecture document](../../architecture.md), the authoritative specification. It defines how the engine behaves: the pseudocode, the activity catalog and the failure matrix. Codes such as D16 are numbered decisions, listed in its §1.

People who use Tamtree never write Temporal code and never see the word in the app (§15). Temporal is an internal dependency, like Postgres.

Two words need care here. A *Temporal workflow* is a class in `workflows.py` and one execution of it. A *Tamtree workflow* is what people build in the app, stored in the `flows` table. Each run of a Tamtree workflow is one Temporal workflow execution.

## What Temporal does here

Temporal is the only way Tamtree services talk to each other. No Tamtree service calls another over HTTP: outside requests end at the API and the webhook receiver, and everything after that is a workflow or an activity (§4). That one choice covers all of these:

| Need | How it is met |
|---|---|
| Recover when a worker crashes mid-run | Temporal replays the workflow's history on another worker |
| Retries, timeouts, backoff | a `RetryPolicy` on each activity |
| Wait days for a person at no cost | the workflow parks until a signal arrives |
| Cron and interval runs | Temporal Schedules; there is no scheduler service |
| Queueing, backpressure, a signal to autoscale | task queues, with KEDA (a Kubernetes autoscaler) scaling workers on their backlog |
| Start a run only once | workflow ids that are fixed for each run (below) |

§2 records the design that was turned down: a Redis queue, a `SKIP LOCKED` scheduler and a Wait node that slept in the worker process. The Wait node lives on as a durable `workflow.sleep` timer.

## Namespaces and task queues

There are two namespaces and four queues, defined in [runtime.py](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/runtime.py):

| Constant | Value | Carries |
|---|---|---|
| `NAMESPACE_RUNS` | `tamtree-runs` | workspace runs: pipelines, crews, trigger fires |
| `NAMESPACE_SYSTEM` | `tamtree-system` | platform work: knowledge-base ingestion, evaluations, scans, promotions, clean-up sweeps |
| `TQ_DEFAULT` | `tq-default` | pipeline steps, and anything not routed elsewhere |
| `TQ_CREW` | `tq-crew` | crew segments, turns of the Composer (the in-app assistant that drafts workflows), model connection tests |
| `TQ_HEAVY` | `tq-heavy` | knowledge-base ingestion and data erasure: long and resource-hungry |
| `TQ_IO` | `tq-io` | polling-trigger fetches, kept off `tq-default` so one workspace's frequent polls cannot slow pipeline work |

A task queue belongs to a namespace: `tq-heavy` in `tamtree-runs` and `tq-heavy` in `tamtree-system` are two different queues. The system worker serves all four queue names in its own namespace.

A Tamtree workflow's queue is decided when it is saved. `_flow_routing` in [studio.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/studio.py) writes `flows.task_queue` (`tq-crew` for a crew, `tq-default` for a pipeline), and every path that starts a run reads it back. To change how existing Tamtree workflows are routed, write a migration.

## How a worker starts

[temporal.py](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/temporal.py) does four things.

**1. Every client uses the Pydantic converter.** Get a client only through `connect()`:

```python
async def connect(address: str, namespace: str) -> Client:
    return await Client.connect(
        address, namespace=namespace, data_converter=pydantic_data_converter
    )
```

Every payload in history is a Pydantic model. A client built without this converter cannot read what a worker wrote.

**2. The sandbox lets Tamtree's own packages through.** Temporal imports the workflow module again for each run, inside a sandbox that checks everything it imports. Three packages are passed through instead of being checked and re-imported: `tamtree_engine`, `tamtree_kernel` and `tamtree_plugin_sdk`. This is safe because they do no I/O when imported:

```python
_PASSTHROUGH_PACKAGES = ("tamtree_engine", tamtree_kernel.__name__, tamtree_plugin_sdk.__name__)
_WORKFLOW_RUNNER = SandboxedWorkflowRunner(
    restrictions=SandboxRestrictions.default.with_passthrough_modules(*_PASSTHROUGH_PACKAGES)
)
```

A package missing from this list is imported again for each workflow. Its classes then exist twice, and `isinstance` checks such as those on `Item` fail inside workflows. If you add an import to `workflows.py` that touches the network or disk at import time, the worker either refuses to start or replays differently from the first run.

**3. Activities are methods on classes, set up once.** `RuntimeContext` is built when the worker starts and passed to each activity class's constructor. `worker_activities()` returns the list of bound activity methods. It is separate from `create_worker()` so a test can read the list without a Temporal client: `packages/engine/tests/test_error_boundary.py` walks it to prove every activity is wrapped in `run_error_boundary`, the error boundary that classifies each failure as temporary (a `transient.*` code) or permanent. Activities outside the boundary have caused incidents.

**4. One worker per queue, each registering every workflow.**

```python
async def run_worker(ctx: RuntimeContext) -> None:
    install_worker_log_hygiene()
    client = await connect(ctx.settings.temporal_address, ctx.settings.namespace)
    workers = [create_worker(client, ctx, queue) for queue in ctx.settings.task_queues]
    async with asyncio.TaskGroup() as group:
        for worker in workers:
            group.create_task(worker.run())
```

`WORKFLOWS` in `temporal.py` is the registration list. When you add a workflow class, add it there too. Otherwise starting it succeeds, but no worker ever runs it.

The engine reads no environment variables. `EngineSettings` is a plain Pydantic model that the server fills from its own `Settings` ([settings.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/settings.py)). The three Temporal settings:

| Variable | Default |
|---|---|
| `TAMTREE_TEMPORAL_ADDRESS` | `localhost:7233` |
| `TAMTREE_TEMPORAL_NAMESPACE_RUNS` | `tamtree-runs` |
| `TAMTREE_TEMPORAL_NAMESPACE_SYSTEM` | `tamtree-system` |

## Who starts what

The API and webhook processes hold two clients: `deps.temporal` for the runs namespace and `deps.temporal_system` for the system namespace. Starting a workflow is how they hand work over.

A run's workflow id is built from its run id, so it is the same every time. That is what makes starting a run safe to retry: each place that starts a run wraps the call in `contextlib.suppress(WorkflowAlreadyStartedError)`, so a repeated HTTP request cannot start a second execution.

| What starts it | Workflow | Id | Namespace / queue |
|---|---|---|---|
| `POST /v1/flows/{id}/run`, replay, webhook, MCP, skill generation | `PipelineWorkflow` | `run-{run_id}` | runs / `flows.task_queue` |
| Test run in the editor (draft, `flow_version = 0`) | `PipelineWorkflow` | `run-{run_id}` | runs / `flows.task_queue` |
| Chat message when no workflow is live | `CrewWorkflow` | `conv-{conversation_id}-{run_id}` | runs / `tq-crew` |
| Schedule trigger | `ScheduleFireWorkflow` | `fire-{trigger_id}` | runs / `tq-default` |
| Polling trigger | `PollFireWorkflow` | `fire-{trigger_id}` | runs / `tq-io` |
| Model connection test | `TestConnectionWorkflow` | `model-test-{profile_id}-{uuid7}` | runs / `tq-crew` |
| Composer turn | `ComposerWorkflow` | `composer-{turn_id}` | system / `tq-crew` |
| Document upload | `KbIngestWorkflow` | `kb-ingest-{document_id}-{uuid7}` | system / `tq-heavy` |
| Evaluation run | `EvalRunWorkflow` | `eval-run-{eval_run_id}` | system / `tq-default` |
| Publish with gates | `PromotionWorkflow` | `promotion-{version_id}` | system / `tq-default` |
| Skill version saved, or a policy changed (every skill is scanned again) | `SkillScanWorkflow` | `skill-scan-{version_id}-{uuid7}` | system / `tq-default` |
| Code package set saved | `CodePackageResolveWorkflow` | `code-packages-{set_id}-{uuid7}` | system / `tq-default` |
| Erase one end user's data | `PrivacyEraseWorkflow` | `privacy-erase-{end_user_id}-{uuid7}` | system / `tq-heavy` |
| Workspace deleted | `PrivacyEraseWorkflow` | `workspace-delete-erase-{ws}-{uuid7}` | system / `tq-heavy` |

Ids that end in a `uuid7` belong to work that is meant to repeat, such as scanning a skill again or ingesting a document again, so a second start is a new execution on purpose.

The rest of `WORKFLOWS` is started by other workflows or by Schedules:

- `CallbackDeliveryWorkflow` (`callback-{key}`) is started by `PipelineWorkflow` to deliver a run's result to its callback URL.
- The housekeeping workflows are started only by Schedules (below): `BinaryGcWorkflow`, `TraceRetentionWorkflow`, `ResumeTokenSweepWorkflow`, `PartitionMaintenanceWorkflow`, `GuardrailDriftWorkflow`, `KbSyncSweepWorkflow`, `OnlineEvalWorkflow`, `WorkspaceRuntimeSweepWorkflow`, `AppBuildSweepWorkflow` and `AppImageGcWorkflow`.
- `HelloWorkflow` proves the wiring works. `TestConnectionWorkflow` runs a model credential check on a worker, so the API never holds the credential.

## Running a pipeline

`PipelineWorkflow` walks the execution plan, and its contract with Temporal is kept small on purpose:

```mermaid
sequenceDiagram
    participant API
    participant T as Temporal (tamtree-runs)
    participant W as Worker (tq-default)
    participant PG as Postgres and object store
    API->>PG: INSERT runs (status queued)
    API->>T: start PipelineWorkflow, id run-{id}
    T->>W: load_execution_plan
    W->>PG: read the version, build the ExecutionPlan
    loop each step in nodes_in_order
        T->>W: run_node(step)
        W->>PG: store the output, get output_ref
        W-->>T: StepResult (status, output_ref, items_count, tokens, cost)
    end
    T->>W: finalize_run
    W->>PG: UPDATE runs (final status)
```

Only `StepResult` goes into history, never an item payload ([Engine internals](engine.md#data-travels-by-reference)). The step order comes from the stored `nodes_in_order`, because a replay has to reproduce it exactly.

Each step's timeout and retries come from its own settings:

- `_node_step_timeout` gives a step `node.timeout_s`, or 120 seconds when it is not set. A step can ask for at most `TAMTREE_MAX_STEP_TIMEOUT_S` (900 seconds by default); saving a longer one is refused, and the worker caps it too.
- `_retry_policy_for` gives one attempt when `retry_on_fail` is off. When it is on, the step gets `max_retries + 1` attempts (`max_retries` is at most 5), starting 2 seconds apart and doubling.
- A step must send a heartbeat every 30 seconds. A crew segment, which runs much longer, gets 90 seconds.

These are pure functions of the step and of dev mode, so a replay schedules the same activities. In dev mode (`TAMTREE_ENV=dev`) a step gets one hour, no heartbeat and a single attempt, so a step paused at a breakpoint is not timed out and retried while you debug it.

An attempt count only applies to temporary failures. Since the error boundary was added, a failure classified as permanent raises a non-retryable `ApplicationError`, and Temporal stops retrying whatever the policy says. So `maximum_attempts` means "how many attempts a `transient.*` failure gets"; a wrong expression or a missing migration fails once.

The shared policies in [workflows.py](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/workflows.py):

| Policy | Attempts | Used by |
|---|---|---|
| `_TRANSIENT_RETRY` | 5 | housekeeping, plan loading, and anything that mostly talks to Postgres |
| `_SEGMENT_RETRY` | 3 | one crew segment |
| `_POLL_RETRY` | 3 | a polling trigger's fetch from the workspace's own endpoint, starting 2 seconds apart |
| `_INGEST_RETRY` | 3 | knowledge-base ingestion, starting 2 seconds apart |
| `_ASYNC_GUARDRAIL_RETRY` | 3 | guardrail checks that run after the answer is sent (best effort) |
| `_EMIT_RETRY` | 5 | delivering a run's output |
| `_MEMORY_RETRY` | 2 | saving memories from a conversation (best effort; a final failure is ignored) |
| `_COMPOSER_RETRY` | 1 | one Composer turn |

All of them back off from 1 second (2 seconds where noted), doubling each time. `_TRANSIENT_RETRY`, `_SEGMENT_RETRY` and `_POLL_RETRY` also wait at most 30 seconds between attempts, so raising their attempt count later cannot stretch the wait without limit.

Two rules hold in both `PipelineWorkflow` and `CrewWorkflow`. `run()` wraps `_execute()` in a catch-all, and `_finalize()` is the only place that writes the run's final status, guarded by a `_finalized` flag, so no failure can leave a run without a final status. An earlier bug in plan loading once left runs stuck as `queued` with nothing to say why.

## Running a crew

`CrewWorkflow` does very little itself. It counts segments and waits for people. A *segment* is a stretch of agent turns (think, act, observe) run inside one `run_crew_segment` activity, by a harness built on `deepagents`, an agent library on LangGraph. After each segment:

1. If the segment's `budget_exceeded` flag is set, the workspace's budget is spent. The workflow cancels the run and starts no further segment.
2. Otherwise it acts on `seg.kind`:

| `seg.kind` | What the workflow does |
|---|---|
| `final_answer` | stops, runs the guardrail checks that happen after the answer, and finishes the run |
| `awaiting_human` | parks with `wait_condition` until a message arrives or `human_input_timeout_s` passes |
| `pipeline_call` | runs the pipeline the agent called, then resumes the parked segment with its result |
| `turn_budget` | starts a fresh segment |

`_CONTINUE_AS_NEW_TURNS = 40` keeps the history short whatever `max_iterations` says. At 40 turns the workflow calls `workflow.continue_as_new(inp.next_segment(turns, resume, binary))`, carrying the turn count, any pending reply and the file references collected so far into a new workflow run. The conversation does not notice: its state lives in the LangGraph checkpointer, not in Temporal's history. That is the reason for keeping two checkpoints ([Engine internals](engine.md#two-checkpoints-with-different-jobs)).

A segment can get three attempts only because the harness resumes from its last `TenantCheckpointer` checkpoint instead of replaying the turn, so finished model and tool calls do not run again. §6.4.1 lists the failures this must survive. See [Engine internals](engine.md#why-a-crew-segment-can-be-retried) for how it is tested today.

## Asking a person

Both `PipelineWorkflow` and `CrewWorkflow` declare the same signal:

```python
@workflow.signal
def human_input(self, msg: HumanMessage) -> None:
    self._inbox.append(msg)
```

`wait_condition` holds no worker slot, so a workflow can wait three days for an approval at no cost. On the API side:

- **Answering an approval on a run.** The API signals `run-{run_id}` (or the nested crew's workflow, when the wait came from one). If Temporal answers `NOT_FOUND`, the run row says it is waiting but the execution is gone, and the API returns `409` instead of pretending the decision landed.
- **Sending a chat message.** The API reads `conversations.current_workflow_id` and signals that workflow. If Temporal answers `NOT_FOUND`, the pointer is stale, and the API starts a new `CrewWorkflow`. This covers a message that arrives just as the last workflow finishes (§6.9). `finalize_conversation` clears the pointer when a workflow ends, and the fallback covers the moment in between.

When nobody answers in time:

- In a crew, an approval is rejected. It is never approved by default (§6.8).
- In a pipeline's approval step, the step's `approval_on_timeout` setting decides, and its default is `reject`. Any answer other than `approve`, such as a stray reply, counts as a reject.

## Schedules

There is no scheduler process. Tamtree creates two kinds of Temporal Schedule.

**One per trigger.** When a Tamtree workflow is activated, [triggers.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/triggers.py) creates `tamtree-trigger-{trigger_id}` and writes its id to `triggers.temporal_schedule_id`. Schedule triggers use `cron_expressions` and `time_zone_name` (UTC unless set); polling triggers use an interval. The controls in [Triggers](../../user-guide/starting/triggers.md) map onto Temporal's own: overlap to `SchedulePolicy.overlap` (schedule triggers only; polling has no overlap setting), jitter to `ScheduleSpec.jitter`, and catch-up to `SchedulePolicy.catchup_window`. Validation runs in the database pass before any Schedule is created, so a rolled-back activation leaves no stray Schedule behind. If a crash later leaves one, its fires do nothing, because no run is created for an inactive Tamtree workflow.

**Platform schedules.** At start-up, the API creates these in `tamtree-system` with [system_schedules.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/system_schedules.py). If one already exists, the `ScheduleAlreadyRunningError` is ignored: an earlier start created it. All of them use `ScheduleOverlapPolicy.SKIP`, so a slow tick is never doubled. To add one, write an `ensure_…_schedule` function there, give it `SKIP` too, and call it from the API's start-up in `app.py`.

| Schedule id | Workflow | Every |
|---|---|---|
| `online-eval-tick` | `OnlineEvalWorkflow` | hour |
| `trace-retention-sweep` | `TraceRetentionWorkflow` | day |
| `resume-token-sweep` | `ResumeTokenSweepWorkflow` | hour |
| `partition-maintenance-tick` | `PartitionMaintenanceWorkflow` | day |
| `guardrail-drift-tick` | `GuardrailDriftWorkflow` | day |
| `binary-gc-sweep` | `BinaryGcWorkflow` | day |
| `kb-sync-sweep` | `KbSyncSweepWorkflow` | 30 minutes |
| `app-runtime-reconcile` | `WorkspaceRuntimeSweepWorkflow` | `TAMTREE_APP_RUNTIME_HEALTH_INTERVAL_S` (60 seconds) |
| `app-build-sweep` | `AppBuildSweepWorkflow` | `TAMTREE_APP_BUILD_INTERVAL_S` (120 seconds; a backstop, since each publish starts a sweep itself) |
| `app-image-gc` | `AppImageGcWorkflow` | `TAMTREE_APP_IMAGE_GC_INTERVAL_S` (1 hour) |

The three App schedules run on every installation, hosted or not; with nothing to do, a tick costs one query.

Two intervals may look too frequent. Partitions are monthly, yet the tick is daily; knowledge bases sync every six hours at most often, yet the tick is every 30 minutes. A tick is sized by how many chances the work gets, not by how often the work is needed. A monthly tick would leave a hard failure (every insert into a missing partition fails) depending on a single run.

The App Runtime tick is different: its interval is a security setting. Before a workspace's code is sent to its [App Runtime](../find-your-way/how-tamtree-works.md#what-keeps-workspaces-apart), Tamtree checks the last report the reconciler stored against the isolation floor, the minimum sandboxing the runtime must have. A runtime that stops meeting the floor keeps accepting work for up to one interval.

## Rules for workflow code

`workflows.py` is replayed, so these rules have no exceptions:

- **No I/O.** No database, HTTP or object store; that belongs in `activities/`.
- **No wall clock and no `random()`.** Use `workflow.now()`.
- **No order you did not fix.** Take order from stored lists.
- **No item payloads.** Branch on `StepResult` fields and hold nothing else.
- **Wrap every `@activity.defn` in `run_error_boundary`.** A test checks this.
- **Use `workflow.patched()` to change logic that running workflows depend on**, so a deploy never breaks a run in the middle of a replay.

The last rule is the easiest to forget and the most expensive to break: a long-running crew conversation may be replaying history written by the previous release. `_CALLBACKS_PATCH` in `workflows.py` is an example.

### The crew replay gate

`packages/engine/tests/test_crew_replay.py` replays crew histories that were recorded from an earlier release and committed under `packages/engine/tests/data/histories/crew/`. It replays them against today's `CrewWorkflow` and `CrewMemberWorkflow` in the normal `pytest` run. The scenarios are a lead with parallel tools, a lead with three members, a run parked on a person, a member parked on a person, and a run that rolled over with Continue-As-New. A parked fixture ends while it waits, which is the state a deploy finds a conversation in.

When it fails, your change would break a crew run that is open when it is deployed:

- **Do not re-record the fixture.** Gate the change on `workflow.patched` so the old history takes the old branch, and keep the test green.
- **When behaviour changes on purpose, add a fixture.** Give the new scenario a new name and record it with `RECORD_CREW_HISTORIES=1 uv run pytest packages/engine/tests/test_crew_replay.py`. Recording writes only missing scenarios and never overwrites a file.
- **Retire a fixture only when no run older than the change can still be open.** That is the longest a conversation can stay parked, plus the time until the deploy.

`PipelineWorkflow` has its own committed histories in `test_determinism.py`.

## How the services are deployed

§4 describes six services: api, webhook-ingress, an orchestrator, engine-workers, ai-workers and batch-workers. The orchestrator runs only workflow code, apart from activities, so a pile-up of activities cannot hold up timers and signals.

The code runs four processes today, from `_all_services()` in [cli.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/cli.py):

| Process | Command | Covers |
|---|---|---|
| `api` | `api --port 8000` | api |
| `webhook` | `webhook --port 8001` | webhook-ingress |
| `worker-runs` | `worker --queues tq-default,tq-crew,tq-heavy,tq-io` | orchestrator, engine-workers, ai-workers |
| `worker-system` | `worker --queues … --namespace tamtree-system` | batch-workers |

The three worker services are one runs worker because `create_worker` registers workflows and activities together on each queue. The Compose `scale` overlay runs the same four processes as separate containers. Helm splits the runs worker into a `default` pool (`tq-default`, `tq-io`) and a `crew` pool (`tq-crew`, `tq-heavy`). None of them runs a separate orchestrator yet. Changing the split needs only a deployment change, because a service is a set of queues plus a set of grants.

Locally, `make worker` runs both namespaces; `make worker-runs` starts only the runs worker. Running only the runs worker looks like a hang: the workflow starts and waits for a worker that never comes, because knowledge-base ingestion, evaluation fan-out, skill scans and the Composer all run in `tamtree-system`.

In production a worker refuses to start if its database login is a superuser or can bypass row-level security, or if the schema does not match the code.

## Testing

- **`temporalio.testing.WorkflowEnvironment`** with time skipping, for replay, determinism and signal tests. A timer of several days takes milliseconds.
- **Determinism tests** start real `Worker`s against the test environment.
- **Crew replay gate:** `packages/engine/tests/test_crew_replay.py` replays committed crew histories. See [The crew replay gate](#the-crew-replay-gate).
- **Crew retries:** `packages/ai/tests/test_harness.py` checks that a retried segment resumes from its checkpoint. The chaos suite the specification asks for (`tests/chaos/test_dual_checkpoint.py`) does not exist yet.
- **The error boundary:** `packages/engine/tests/test_error_boundary.py` walks `worker_activities()` to check every activity is wrapped.

## Next

- [Engine internals](engine.md): the two checkpoints, data by reference, and where a change goes in `packages/engine`.
- [Architecture](../../architecture.md) §6: the pseudocode, the activity catalog with timeouts, and the failure matrix.
- [Where a change goes](../find-your-way/where-a-change-goes.md): whether your change belongs in the kernel at all.
- [Triggers](../../user-guide/starting/triggers.md): what people see of the Schedules on this page.
