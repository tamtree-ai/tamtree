# Engine internals

*For: developers changing how flows and crews actually run. · Assumes: you've
read [Repository map](../find-your-way/repo-map.md)'s entry for `packages/engine`. This page
is the orientation; [Architecture](../../architecture.md) §6 is the normative
spec — the pseudocode, the failure matrix, and the activity catalog live
there, and this page doesn't repeat them. For the Temporal wiring itself —
namespaces, queues, workflow ids, worker boot — see
[Temporal seam](temporal.md).*

## Two checkpoints, two scopes

The engine runs on two durability mechanisms with different jobs, and
confusing them is the most common way to get this package wrong:

| Checkpoint | Owns | Keyed by |
|---|---|---|
| LangGraph `PostgresSaver` (via `TenantCheckpointer`) | Conversation thread state — messages, memory, `interrupt()` position | `"{workspace_id}:{conversation_id}"` |
| Temporal | Execution — which step ran, retries, durable waits | workflow run id |

**A thread outlives any single workflow.** A Temporal workflow is one active
session burst; the LangGraph thread is the durable conversation across all of
them. `run_crew_segment` calls `graph.invoke(..., thread_id=...)`; that call
resumes prior thread state regardless of which workflow run is making it.

## Refs, not payloads

Item payloads never cross Temporal workflow history — Temporal's gRPC payload
limit is 2MB, and history is durable storage, not a data channel. An activity
persists a node's output to `run_steps` (and the object store for large
payloads) and returns a small `StepResult{step_id, status, output_ref,
items_count, tokens, cost_usd}`. The next activity loads its input by that
ref. `packages/engine/tamtree_engine/workflows.py` only ever branches on
`StepResult` fields — it never holds an item payload in its own hands.

This is also why workflow code must stay **deterministic**: no I/O, no
wall-clock or `random()`, only `workflow.now()`; node execution order comes
from a stored `nodes_in_order` on the `ExecutionPlan`, never from dict
iteration.

## Workflow vs. activities — where to make a change

- **`workflows.py`** — the orchestration layer: `PipelineWorkflow`,
  `CrewWorkflow`, and the system workflows (composer, KB ingest, evals,
  guardrail drift, GC, partition maintenance, promotions, skill scanning). If
  your change is about *sequencing* — what runs next, how a retry is framed,
  what a timeout does — it's here, and it must stay deterministic (above).
- **`activities/`** — one module per concern (`pipeline.py`, `crew.py`,
  `composer.py`, `evals.py`, `guardrails.py`, `knowledge.py`, `promotions.py`,
  `skillscan.py`, `codepackages.py`). If your change touches the database,
  the object store, or an LLM call, it's here.
- **`stores.py`** — ~21 `Protocol` classes (`ObjectStore`, `RunStore`,
  `FlowProvider`, `ModelResolver`, `SegmentRunner`, `GuardrailGateway`,
  `EvalGateway`, …) that `packages/server` implements. Activities resolve
  every extension through `RuntimeContext.registry` — never a concrete
  extension class — and that boundary is enforced by import-linter, not
  convention (architecture.md §6.5). Read this file before either of the
  above; it's the contract that makes the split legible.

`RuntimeContext` (`runtime.py`) is built once at worker boot and injected
into class-based activities via their constructor — not re-resolved per
call.

## The exactly-once contract for crews

`CrewWorkflow` retries are safe because `run_crew_segment` resumes from the
LangGraph checkpointer's last durable checkpoint rather than restarting the
segment — completed model and tool calls aren't re-executed, and
side-effecting tools are additionally deduplicated by `ToolRuntime`
idempotency keys. This is not a happy-path property; it's a seven-cell
failure matrix (worker crash before/after an LLM call, checkpoint-write
failure, heartbeat timeout mid-superstep, racing activity attempts,
Continue-As-New with a pending interrupt, a checkpointer schema migration
mid-flight), each with a guaranteed outcome and a chaos test asserting it —
architecture.md §6.4.1. `tests/chaos/test_dual_checkpoint.py` is
release-blocking on any PR touching `packages/engine` or `packages/ai`,
exactly like `make kernel-smoke`.

## Node execution, briefly

A node receives `inputs: dict[port_name, list[Item]]`, returns
`outputs: dict[port_name, list[Item]]`. Routing nodes (`If`/`Switch`) emit on
named ports; a downstream node wired only to an un-emitted port is pruned
from the plan, not executed and discarded. Per-node error handling
(`retry_on_fail`, `on_error: stop | continue | error_output`) maps onto the
activity's Temporal `RetryPolicy` and then a routing decision — full table in
architecture.md §6.6. Binary data never inlines into `run_steps` JSON; items
carry named `BinaryRef`s into the object store.

## Worker pools

Six services split by queue, not by code: `tq-default`/`tq-io` → engine-workers,
`tq-crew`/`tq-heavy` → ai-workers, the `tamtree-system` namespace →
batch-workers, plus a dedicated orchestrator running workflow logic only —
separated from activity execution so an activity pile-up can never starve
workflow progress (timers, signals, HiL resumes keep firing). `Makefile`'s
`worker`/`worker-runs`/`worker-system` targets map onto this split locally;
`make worker` runs both namespaces because half the product — KB ingest,
eval fan-out, skill scans, the Composer — lives on the second one, and
running only the first looks like a hang: the workflow starts and then waits
for a poller that never comes.

## See also

- [Architecture](../../architecture.md) §6 — the normative pseudocode, activity
  catalog, and the full dual-checkpoint failure matrix.
- [Temporal seam](temporal.md) — client/worker boot, the namespace and queue
  map, workflow ids and who starts them, Schedules, and the rules replayed
  workflow code has to obey.
- [Data model](data-model.md) — the `threads` schema carve-out this page's
  checkpointer section depends on.
- [`packages/engine/README.md`](https://github.com/tamtree/tamtree/blob/main/packages/engine/README.md)
  — file-by-file orientation.
