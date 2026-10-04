# Temporal: the durable-execution seam

*For: developers who need to know how Tamtree actually sits on Temporal —
which process holds a client, what starts a workflow, which queue serves it,
and what you may not write inside workflow code. · Assumes:
[Repository map](../find-your-way/repo-map.md) and [Engine internals](engine.md). This page
owns the **seam**: the wiring, the identifiers, the boot path. It does not
re-specify **behavior** — [Architecture](../../architecture.md) §6 is normative
for the pseudocode, the activity catalog and the failure matrix, and
[Engine internals](engine.md) owns the two-checkpoint pattern.*

Tamtree users never write Temporal code and never see the word in the
product ([Architecture](../../architecture.md) §15) — it is an internal
dependency, the way Postgres is. This page is for the people on the other
side of that line.

## What Temporal is doing here

Temporal is the **only east–west transport** in the deployment. No Tamtree
service calls another Tamtree service over HTTP; ingress terminates at the
API and the webhook receiver, and everything after that is activity dispatch
([Architecture](../../architecture.md) §4). That single decision is what buys:

| Problem | Who solves it |
|---|---|
| Crash recovery mid-run | Temporal replays workflow history on another worker |
| Retries, timeouts, backoff | `RetryPolicy` per activity |
| Multi-day human waits at zero compute | Parked workflow + Signal |
| Cron and interval firing | Temporal Schedules — there is no scheduler service |
| Queue, backpressure, autoscaling signal | Task queues + KEDA on backlog |
| Start-once semantics | Deterministic workflow ids (below) |

The rejected alternative — a Redis queue, a `SKIP LOCKED` scheduler and an
in-process Wait node — is recorded in [Architecture](../../architecture.md) §2.
The Wait node survives as a durable `workflow.sleep` timer.

## Namespaces and task queues

Two namespaces, four queues, defined once in
[runtime.py](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/runtime.py):

| Constant | Value | Carries |
|---|---|---|
| `NAMESPACE_RUNS` | `tamtree-runs` | Tenant runs — pipelines, crews, trigger fires |
| `NAMESPACE_SYSTEM` | `tamtree-system` | Platform work — KB ingest, evals, scans, promotions, housekeeping sweeps |
| `TQ_DEFAULT` | `tq-default` | Pipeline nodes, the default for everything unclassified |
| `TQ_CREW` | `tq-crew` | Crew segments, Composer turns |
| `TQ_HEAVY` | `tq-heavy` | KB ingest, thread erase — long, resource-hungry |
| `TQ_IO` | `tq-io` | Polling-trigger fetches, kept off `tq-default` so one tenant's chatty polls cannot starve pipeline work |

**Flow routing is decided at save time, not run time.** `_flow_routing` in
[studio.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/studio.py) writes
`flows.task_queue` — `tq-crew` for a crew, `tq-default` for a pipeline — and
every start path reads that column back. A run's queue is therefore a
property of the flow row, and changing routing means a migration, not a
deploy flag.

## Boot: client, converter, sandbox, context

Four things happen in
[temporal.py](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/temporal.py), and each one
is load-bearing:

**1. The client carries the Pydantic converter.** `connect()` is the only
sanctioned way to get a client:

```python
async def connect(address: str, namespace: str) -> Client:
    return await Client.connect(
        address, namespace=namespace, data_converter=pydantic_data_converter
    )
```

Every payload that crosses history is a Pydantic model. A client built
without this converter will fail to deserialize anything a worker wrote.

**2. The sandbox gets explicit passthrough.** Temporal re-imports the
workflow module per run inside a sandbox that validates the whole transitive
import graph. `tamtree_engine` and `tamtree_kernel` are passed through, which is
legitimate precisely because the kernel does no I/O at import time:

```python
_WORKFLOW_RUNNER = SandboxedWorkflowRunner(
    restrictions=SandboxRestrictions.default.with_passthrough_modules(
        "tamtree_engine", "tamtree_kernel"
    )
)
```

If you add an import to `workflows.py` that reaches network or disk at import
time, the sandbox stops being a safety net and the worker either refuses to
boot or replays nondeterministically.

**3. Activities are class-based and bound once.** `RuntimeContext` is built
at worker boot and handed to each activity class in its constructor —
never re-resolved per call. `worker_activities()` returns the flat list of
bound methods, and it is deliberately separate from `create_worker()` so a
test can walk it without a Temporal client: the reflection test in the engine
suite walks exactly this list to prove **no activity escaped
`run_error_boundary`**. An unwrapped `@activity.defn` is the incident
recurring, not a style violation.

**4. One worker per queue, all workflows registered on each.**

```python
async def run_worker(ctx: RuntimeContext) -> None:
    install_worker_log_hygiene()
    client = await connect(ctx.settings.temporal_address, ctx.settings.namespace)
    workers = [create_worker(client, ctx, queue) for queue in ctx.settings.task_queues]
    async with asyncio.TaskGroup() as group:
        for worker in workers:
            group.create_task(worker.run())
```

`WORKFLOWS` in `temporal.py` is the registration list — **adding a workflow
class means adding it there**, or it will start and never be picked up.

The engine reads no environment variables. `EngineSettings` is a plain
Pydantic model the *server* fills from its `Settings`
([settings.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/settings.py)), which is
the only module in the product that touches `os.environ`. The three knobs:

| Variable | Default |
|---|---|
| `TAMTREE_TEMPORAL_ADDRESS` | `localhost:7233` |
| `TAMTREE_TEMPORAL_NAMESPACE_RUNS` | `tamtree-runs` |
| `TAMTREE_TEMPORAL_NAMESPACE_SYSTEM` | `tamtree-system` |

## Who starts what

The API and webhook processes hold two clients — `deps.temporal` (runs
namespace) and `deps.temporal_system` — and starting a workflow is the
handoff. Workflow ids are **deterministic**, which is the idempotency
mechanism: every start site wraps the call in
`contextlib.suppress(WorkflowAlreadyStartedError)`, so a retried HTTP request
cannot produce a second execution.

| Entry surface | Workflow | Id | Namespace / queue |
|---|---|---|---|
| `POST /v1/flows/{id}/run`, replay, webhook, MCP, skill-gen | `PipelineWorkflow` | `run-{run_id}` | runs / `flows.task_queue` |
| Studio test run (draft, `flow_version = 0`) | `PipelineWorkflow` | `run-{run_id}` | runs / `flows.task_queue` |
| Chat message with no live workflow | `CrewWorkflow` | `conv-{conversation_id}-{run_id}` | runs / `tq-crew` |
| Schedule trigger fire | `ScheduleFireWorkflow` | `fire-{trigger_id}` | runs / `tq-default` |
| Polling trigger fire | `PollFireWorkflow` | `fire-{trigger_id}` | runs / `tq-io` |
| Composer turn | `ComposerWorkflow` | `composer-{turn_id}` | system / `tq-crew` |
| Document upload | `KbIngestWorkflow` | `kb-ingest-{document_id}-{uuid7}` | system / `tq-heavy` |
| Eval run | `EvalRunWorkflow` | `eval-run-{eval_run_id}` | system / `tq-default` |
| Publish with gates | `PromotionWorkflow` | `promotion-{version_id}` | system / `tq-default` |
| Skill version attach | `SkillScanWorkflow` | `skill-scan-{version_id}-{uuid7}` | system / `tq-default` |
| Code package set save | `CodePackageResolveWorkflow` | `code-packages-{set_id}-{uuid7}` | system / `tq-default` |
| Workspace delete | `PrivacyEraseWorkflow` | `workspace-delete-erase-{ws}-{uuid7}` | system / `tq-heavy` |

The ids that end in a `uuid7` are the ones where a *repeat* is meaningful —
re-scanning a skill, re-ingesting a document — so they are deliberately not
idempotent by id.

The full registration list is `WORKFLOWS` in
[temporal.py](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/temporal.py); the
housekeeping workflows not in the table above (`BinaryGcWorkflow`,
`TraceRetentionWorkflow`, `PartitionMaintenanceWorkflow`,
`GuardrailDriftWorkflow`, `KbSyncSweepWorkflow`, `OnlineEvalWorkflow`) are
started only by Schedules, and `HelloWorkflow` / `TestConnectionWorkflow`
exist to prove wiring and to run a model-credential probe on the worker side
without the API ever holding the credential.

## Running a pipeline

`PipelineWorkflow` is a plan walker, and its contract with Temporal is
narrow by design:

```mermaid
sequenceDiagram
    participant API
    participant T as Temporal (tamtree-runs)
    participant W as engine worker (tq-default)
    participant PG as Postgres + object store
    API->>PG: INSERT runs (status=queued)
    API->>T: start_workflow(PipelineWorkflow, id=run-{id})
    T->>W: load_execution_plan
    W->>PG: read flow version → ExecutionPlan
    loop each node in nodes_in_order
        T->>W: run_node(step)
        W->>PG: persist output → output_ref
        W-->>T: StepResult{status, output_ref, items_count, tokens, cost}
    end
    T->>W: finalize_run
    W->>PG: UPDATE runs (terminal status)
```

What crosses history is `StepResult`, never an item payload — the
refs-not-payloads discipline that [Engine internals](engine.md) covers.
Node ordering comes from a stored `nodes_in_order` on the plan, never from
dict iteration, because replay must reproduce it exactly.

**Timeouts and retries are per-node, from the node's own config.**
`_node_step_timeout` returns `node.timeout_s or 120` seconds;
`_retry_policy_for` returns `maximum_attempts=node.max_retries + 1`. Node
steps heartbeat at 30 s (a crew segment, which is much longer-running, gets
90 s). All three are pure functions of `(node, dev_mode)` — deterministic, so
scheduling replays identically. In dev mode (`TAMTREE_ENV=dev`) they change —
a one-hour timeout, no heartbeat, attempts pinned to 1 — so a breakpoint
does not get timed out and retried out from under the debugger.

**What `maximum_attempts` means here is not the obvious thing.** Since the
error boundary landed, a deterministic classification raises a *non-retryable*
`ApplicationError`, which short-circuits Temporal's retry loop whatever the
policy says. So an attempt budget is "how many times to repeat a
`transient.*` failure", not "how many times to repeat any failure" — retrying
a wrong expression or an unapplied migration only multiplies the same
failure. The shared policies in
[workflows.py](https://github.com/tamtree/tamtree/blob/main/packages/engine/tamtree_engine/workflows.py) all carry a
30 s `maximum_interval` ceiling:

| Policy | Attempts | Used by |
|---|---|---|
| `_TRANSIENT_RETRY` | 5 | Housekeeping and anything mostly talking to Postgres |
| `_SEGMENT_RETRY` | 3 | One crew segment |
| `_POLL_RETRY` | 3 | A polling trigger's fetch into a tenant endpoint |
| `_COMPOSER_RETRY` | 1 | One Composer turn |
| `_MEMORY_RETRY` | 2 | Memory extraction (best-effort, failure swallowed) |

Two workflow-level invariants worth knowing before you edit either workflow:
`run()` wraps `_execute()` in an outer catch-all, and `_finalize()` is the
single terminal-bookkeeping call site guarded by a `_finalized` flag. **No
fault may leave this workflow with the run row non-terminal** — a plan-load
failure once left runs stuck `queued` forever with nothing to explain why.

## Running a crew

`CrewWorkflow` does almost nothing itself. It meters segments and parks on
human input; every turn of the Think→Act→Observe loop happens inside one
`run_crew_segment` activity on the deepagents harness. The workflow branches
on `seg.kind`:

| `seg.kind` | Workflow's response |
|---|---|
| `final_answer` | Break, run the async guardrail tier, finalize |
| `awaiting_human` | `wait_condition` on the inbox, with `human_input_timeout_s` |
| `pipeline_call` | Run the child pipeline, resume the parked segment with its result |
| `turn_budget` | Loop into a fresh segment |
| `budget_exceeded` | Cancel at the segment boundary — never start another segment |

`_CONTINUE_AS_NEW_TURNS = 40` bounds history regardless of what
`max_iterations` says: at the threshold the workflow calls
`workflow.continue_as_new(inp.next_segment(turns, resume, binary))`, carrying
turns, the pending resume payload and accumulated binary refs forward. The
conversation is unaffected — thread state lives in the LangGraph
checkpointer, not in history, which is the whole point of the two-checkpoint
split.

Retrying a segment three times is only safe because the harness resumes from
its last `TenantCheckpointer` checkpoint rather than replaying the turn:
completed model and tool calls are not re-executed. That is a seven-cell
failure matrix ([Architecture](../../architecture.md) §6.4.1) with a chaos suite
asserting each row, release-blocking on any PR touching `packages/engine` or
`packages/ai`.

## Human-in-the-loop

One vocabulary, two workflows. Both `PipelineWorkflow` and `CrewWorkflow`
declare the same signal:

```python
@workflow.signal
def human_input(self, msg: HumanMessage) -> None:
    self._inbox.append(msg)
```

A parked workflow costs nothing — `wait_condition` holds no worker slot, so a
three-day approval wait is free. The API side:

- **Approval on a run** — `deps.temporal.get_workflow_handle(f"run-{run_id}")
  .signal(PipelineWorkflow.human_input, message)`. A `NOT_FOUND` means the row
  says parked but the execution is gone; the API answers 409 rather than
  pretending the decision landed.
- **A chat message** — read `conversations.current_workflow_id`, signal it,
  and on `NOT_FOUND` treat the pointer as stale and start a fresh
  `CrewWorkflow`. This is the message-vs-completion race
  ([Architecture](../../architecture.md) §6.9); `finalize_conversation` clears
  the pointer as the workflow ends, and the stale-pointer fallback covers the
  gap either way.

An approval gate that times out **rejects** — it is never auto-approved.

## Schedules

There is no scheduler process. Two families of Schedule exist:

**Per-trigger**, created on flow activation in
[triggers.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/triggers.py) as
`tamtree-trigger-{trigger_id}`, with the id written back to
`triggers.temporal_schedule_id`. Cron triggers use `cron_expressions` +
`time_zone_name`; polling triggers use an interval. The three user-facing
controls in [Triggers](../../user-guide/starting/triggers.md) map straight onto
Temporal: overlap policy → `SchedulePolicy.overlap`, jitter →
`ScheduleSpec.jitter`, catch-up → `SchedulePolicy.catchup_window`. Validation
runs in the DB pass *before* any Schedule is created, so a rollback never
leaves an orphan Schedule behind.

**Platform-wide**, created idempotently at boot in
[system_schedules.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/system_schedules.py)
(`ScheduleAlreadyRunningError` suppressed — an earlier boot won the setup):
online evals, trace retention, partition maintenance, guardrail drift, binary
GC, KB re-sync. All use `ScheduleOverlapPolicy.SKIP`.

Two of the cadences look wrong and are not. Partitions are monthly but the
tick is daily, and KB frequencies bottom out at six hours but the tick is 30
minutes. **The tick is sized for how many chances the work gets, not how
often it is needed** — a monthly calendar tick would put a hard failure (every
insert into a missing partition fails) behind a single firing.

## Rules for workflow code

`workflows.py` is replayed. The constraints are absolute:

- **No I/O.** No database, no HTTP, no object store — those live in
  `activities/`.
- **No wall clock, no `random()`.** `workflow.now()` only.
- **No iteration order you did not fix.** Ordering comes from stored lists.
- **No item payloads.** Workflow code branches on `StepResult` fields and
  holds nothing else.
- **Every `@activity.defn` goes through `run_error_boundary`** — reflection-tested.
- **Version in-flight logic changes with `workflow.patched()`**, so a deploy
  never breaks a run mid-replay.

The last one is the easiest to forget and the most expensive: a long-lived
crew conversation may be replaying history written by the previous release.

## The deployment shape (and where it differs from the spec)

[Architecture](../../architecture.md) §4 specifies six services — api,
webhook-ingress, orchestrator, engine-workers, ai-workers, batch-workers —
with the orchestrator running workflow logic separated from activity
execution so an activity pile-up cannot starve timers and signals.

**What the CLI runs today is four processes**, per `_all_services()` in
[cli.py](https://github.com/tamtree/tamtree/blob/main/packages/server/tamtree_server/cli.py):

| Process | Command | Covers |
|---|---|---|
| `api` | `api --port 8000` | api |
| `webhook` | `webhook --port 8001` | webhook-ingress |
| `worker-runs` | `worker --queues tq-default,tq-crew,tq-heavy,tq-io` | orchestrator + engine-workers + ai-workers |
| `worker-system` | `worker --queues … --namespace tamtree-system` | batch-workers |

The three worker services collapse into one runs-namespace worker because
`create_worker` registers workflows and activities together per queue.
Splitting into the finer six-way decomposition is the `scale` Compose profile
and the Helm shape — it is a deployment topology change, not a code change,
since a service is defined as a queue set plus a grant set.

Locally, `make worker` runs **both** namespaces. Running only the runs
namespace looks like a hang rather than an error: the workflow starts and
waits for a poller that never comes, because half the product — KB ingest,
eval fan-out, skill scans, the Composer — lives on `tamtree-system`.

Workers refuse to boot as an RLS-bypassing role in prod, and refuse on schema
drift, on the principle that a worker that starts is a worker whose queries
can run.

## Testing the seam

- **`temporalio.testing.WorkflowEnvironment`** (time-skipping) for replay,
  determinism and Signal tests — a multi-day durable timer costs milliseconds.
- **Determinism tests** boot real `Worker`s against the test environment.
- **The chaos suite** (`tests/chaos/test_dual_checkpoint.py`) asserts the
  seven-cell failure matrix; release-blocking on `packages/engine` and
  `packages/ai` changes.
- **The reflection test** walks `worker_activities()` to prove every activity
  is wrapped.

## See also

- [Engine internals](engine.md) — the two-checkpoint pattern, refs-not-payloads,
  and where in `packages/engine` a change goes.
- [Architecture](../../architecture.md) §6 — normative pseudocode, the activity
  catalog with timeouts, and the dual-checkpoint failure matrix.
- [Where a change goes](../find-your-way/where-a-change-goes.md) — whether your change belongs in
  the kernel at all.
- [Triggers](../../user-guide/starting/triggers.md) — the user-facing view of what this
  page calls Schedules.
