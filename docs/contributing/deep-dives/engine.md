# Engine internals

Find where a change to how workflows run belongs in `packages/engine`, and which rules it must keep.

!!! info "Before you start"
    For people changing how pipelines and crews run. Read the `packages/engine` entry in [Repository map](../find-your-way/repo-map.md) and [How Tamtree works](../find-your-way/how-tamtree-works.md) first. About 10 minutes.

Section numbers such as §6 refer to the [architecture document](../../architecture.md), the authoritative specification. Its §6 holds the pseudocode, the full failure matrix and the activity catalog. For the Temporal wiring itself (namespaces, queues, workflow ids, worker start-up), see [Temporal](temporal.md).

## Two checkpoints with different jobs

The engine relies on two durable records. Mixing them up is the most common way to get this package wrong.

| Checkpoint | Holds | Keyed by |
|---|---|---|
| LangGraph's Postgres saver, wrapped by `TenantCheckpointer` | conversation state: messages, memory, where an `interrupt()` stopped | `"{workspace_id}:{conversation_id}"` |
| Temporal | execution: which step ran, retries, durable waits | workflow id |

A conversation thread outlives any one workflow. Each Temporal workflow covers one burst of activity in a conversation; the LangGraph thread carries the conversation across all of them. `run_crew_segment` streams the crew graph with the thread's config, so it picks up the stored thread state whichever workflow run makes the call. `TenantCheckpointer` is in `packages/ai/tamtree_ai/checkpointer.py`.

## Data travels by reference

Item payloads never go into Temporal's workflow history. Temporal limits a payload to 2 MB, and history is a durable log that must stay small. An activity stores a step's output (in `run_steps`, and in the object store when it is large) and returns a small `StepResult`:

- `step_id`, `status` (`succeeded`, `failed` or `suspended`) and, when suspended, what the step waits for;
- `output_ref`, `items_count`, `tokens`, `cost_usd`;
- `emitted_ports`, the output ports that produced items, which decide which later steps run;
- `budget_exceeded` and `variable_updates`.

The next activity loads its input through that reference. `packages/engine/tamtree_engine/workflows.py` branches only on `StepResult` fields and never holds an item payload.

Workflow code must also be deterministic, because Temporal replays it. That means no I/O, no wall clock and no `random()`; use `workflow.now()`. The order steps run in comes from `nodes_in_order`, stored on the `ExecutionPlan` when the workflow is saved, never from the order of a dict.

## Where a change goes

- **`workflows.py`** holds the decisions: `PipelineWorkflow`, `CrewWorkflow` and the system workflows (the Composer, knowledge-base ingestion and sync, evaluations, guardrail drift, clean-up sweeps, partition maintenance, promotions, skill scans, App Runtime and App build sweeps). Change it when you change what runs next, how a retry is set up, or what a timeout does. Keep it deterministic.
- **`activities/`** holds the work, one module per concern: `pipeline.py`, `crew.py`, `composer.py`, `evals.py`, `guardrails.py`, `knowledge.py`, `promotions.py`, `skillscan.py`, `codepackages.py`, `runtimes.py` (App Runtime reconciling) and `app_builds.py` (App image builds). `boundary.py` holds `run_error_boundary`, which every activity is wrapped in. Change an activity when your change touches the database, the object store or a model call.
- **`stores.py`** holds 28 `Protocol` classes, such as `ObjectStore`, `RunStore`, `FlowProvider`, `ModelResolver`, `SegmentRunner`, `GuardrailGateway` and `EvalGateway`. `packages/server` implements them. Read this file before the other two: it is the contract between the engine and everything it calls.

Activities reach nodes, tools and other extensions only through `RuntimeContext.registry`, never by importing an extension class. Import-linter enforces this (Rule 4 in `pyproject.toml`, "engine/ai reach extension families only through the sdk registry"; §6.5).

`RuntimeContext` (`runtime.py`) is built once when the worker starts and passed to each activity class through its constructor. Activities do not rebuild it on each call.

## Why a crew segment can be retried

`CrewWorkflow` gives a segment (a stretch of agent turns run in one activity) up to three attempts. That is safe because `run_crew_segment` resumes from the last checkpoint `TenantCheckpointer` saved, instead of starting the segment again. Model and tool calls that already finished are not repeated. Tool calls with side effects also carry an idempotency key, `"{run_id}:{turn}:{tool_call_id}"`, which the tool can use to skip a repeat.

§6.4.1 lists the failures this must survive, each with its required outcome: a worker crash before or after a model call, a failed checkpoint write, a heartbeat timeout in the middle of a step, two attempts of one activity racing, continuing as a new workflow while an interrupt is pending, and a checkpointer schema migration while runs are in flight. `packages/ai/tests/test_harness.py` (`test_retried_segment_resumes_from_checkpoint`) tests the resume. The specification also describes a release-blocking chaos suite, `tests/chaos/test_dual_checkpoint.py`; it does not exist yet.

## How a node runs

A node's `execute(ctx)` returns its output items by port, `dict[str, list[Item]]`. Routing nodes such as If and Switch put items only on the ports they choose. A step whose incoming connections all come from ports that produced nothing does not run (`should_run` in `graph.py`); it is skipped, not run and thrown away.

Each node's error settings become the activity's Temporal `RetryPolicy` and then a routing decision. `retry_on_fail` sets the retries, and `on_error` is `stop`, `continue` or `error_output` (§6.6 has the full table). Files never go inline into `run_steps` JSON; items carry named `BinaryRef`s that point into the object store.

## Worker pools

Workers are split by task queue, not by code: every worker registers every workflow and every activity, and serves only the queues it is given.

| Where | Workers |
|---|---|
| `tamtree all` and the default Compose file | one worker for the runs namespace on all four queues, and one for `tamtree-system` |
| Compose `scale` overlay | the same two workers as separate containers, each scalable on its own |
| Helm | three pools: `default` (`tq-default`, `tq-io`), `crew` (`tq-crew`, `tq-heavy`, the only pool with model keys) and `system` (`tamtree-system`) |

§4 also describes a separate orchestrator that runs only workflow code, so that a pile-up of activities cannot hold up timers and signals. No setup runs one today.

Locally, `make worker` starts both the runs worker and the `tamtree-system` worker; `make worker-runs` and `make worker-system` start one each. Run both. Knowledge-base ingestion, evaluation fan-out, skill scans and the Composer all run in `tamtree-system`, and without that worker they look hung: the workflow starts and waits for a worker that never comes.

## Next

- [Temporal](temporal.md): starting workers, the namespace and queue map, workflow ids and who starts them, schedules, and the rules for replayed code.
- [Data model](data-model.md): the separate `threads` schema the checkpointer uses.
- [Architecture](../../architecture.md) §6: the pseudocode, the activity catalog and the full failure matrix.
- [`packages/engine/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/engine/README.md): a file-by-file guide.
