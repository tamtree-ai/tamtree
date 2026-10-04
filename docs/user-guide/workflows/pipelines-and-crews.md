# The two loops — why pipelines don't cycle, and where iteration lives

A question every LangGraph user asks in their first hour with Tamtree: *"LangGraph
lets me draw an edge back to an earlier node. Your pipeline editor refuses. Why —
is that a limitation?"*

It is a **choice**, not a limitation — and being agent-first is the reason the
choice goes this way. This page explains the fork in the design space, which side
of it each Tamtree surface sits on, and how to express every loop-shaped problem
without a cyclic graph.

## A fork in the design space

Workflow tools split into two families on one question: *when is the execution
order decided?*

**State machines** (LangGraph, AWS Step Functions) decide at **runtime**. The
executor looks at the current state, picks the next node from the edges, runs it,
updates state, repeats. Cycles are free — nothing in the model ever required
acyclicity. The costs are structural: little can be validated before running (an
infinite loop surfaces as a runtime recursion-limit error, not an editor
message), a node's "output" is really N outputs across iterations, and
understanding why a graph looped 30 times means reading a trace.

**DAG engines** (Airflow, Dagster — and Tamtree pipelines) decide at
**save-time**. The order is computed once by topological sort and stored; the
run replays it deterministically. Cycles are impossible *by definition* —
topological sort only exists on acyclic graphs. What that buys: invalid flows
fail in the editor rather than in production, every node has exactly one
inspectable output per run, and a run trace reads top to bottom like the canvas
does.

(n8n sits awkwardly between the two: it permits loop-back edges as an ad-hoc
special case — its Loop Over Items node wires an output back to an earlier node
— but with no cycle validation and famously confusing item semantics across
iterations. Half-adopting cycles is the worst of both worlds, and it is the
outcome Tamtree's hard line is designed to avoid.)

## Why the pipeline is a strict DAG

Not because of Temporal — workflow code could happily run a dynamic
"pick-the-next-node" loop. The constraint comes from three of Tamtree's own
load-bearing contracts, each of which assumes acyclicity and buys something with
it:

1. **Execution order is computed at save-time** (`nodes_in_order`, §6.3 of the
   [architecture](../../architecture.md)). The run is deterministic by construction,
   and a malformed flow is rejected when you click save — never at 3 a.m.
2. **One immutable output document per node per run.** Everything reads it:
   downstream input loading, `$node("Name")` expressions, the run-steps record,
   the run-detail view. If a node could run twelve times, every one of those
   surfaces would need iteration-indexed semantics — starting with "which
   iteration does `$node()` mean?", which has no clean answer.
3. **Branch pruning** decides whether a node runs by asking *"did any upstream
   emit on my port?"* With a cycle, a node's upstream can be itself-later — the
   question becomes circular.

Loosening the DAG would not be adding a feature; it would be trading away the
pipeline's entire value proposition — the deterministic, auditable, statically
checkable half of the product.

## Agent-first means the cycles live in the agent

Here is the part that makes the design coherent rather than restrictive: what
people overwhelmingly *build* with LangGraph's cycles is agent loops —
think → act → check → repeat, a router node deciding "not good enough, go
back." **Tamtree ships that loop as a first-class product object: the crew.**

The crew's harness is the cyclic state machine — planning, tool calls,
sub-agent delegation, memory, guardrails, human-in-the-loop gates, a
`max_iterations` bound. And it is not a LangGraph *imitation*: the harness is
built on `deepagents` **on top of LangGraph itself** (decision D9 in the
[architecture](../../architecture.md)). Tamtree uses LangGraph precisely where it
excels — the dynamic inner loop — and deliberately not for the outer graph.

So the two-loops rule of thumb:

| You want | Use | The loop is |
|---|---|---|
| Deterministic, auditable, repeatable steps | **Pipeline** | the DAG, walked once |
| Judgment, tools, "keep going until it's right" | **Crew** (or a Crew node inside a pipeline) | the agent's ReAct cycle, bounded by `max_iterations` |

When a LangGraph developer draws `generate → critique → (edge back to
generate)`, the Tamtree-native answer is a crew whose agent does exactly that
internally — with conversation state, tool-call approval, and per-turn
observability that a hand-wired canvas cycle would not have.

## Every loop-shaped problem, without a cyclic graph

**Iterate over a list — works today, no loop construct at all.** The engine is
item-based: every node runs once per input item. `Trigger → Split Out → action
→ Aggregate` *is* the for-each; fan-out is the default, not a feature.

**Bounded iteration — the Loop node.** A reserved node that runs a body
sub-flow repeatedly in workflow code — once per batch of items (with per-pass
error isolation: pass 7 of 100 failing routes one item to a `failed` port
instead of aborting the step), or while a condition on the pass's output stays
true, capped by `max_iterations`. Iteration lives in the runtime, where durable
execution wants it; the canvas stays acyclic. The body is a separate published
flow that starts with a Sub-workflow Trigger; `examples/loop-while.flow.json`
and `examples/loop-body.flow.json` are the pair.

### From one to the other

Those first two are the same job built two ways, and the honest question is not
"which is better" but "when does the first stop being enough". The implicit item
loop is the right default: it costs nothing, needs no second flow, and most
flows never outgrow it. Three symptoms say you have:

**One bad item loses the good ones.** A step runs once per input item but fails
as a *whole* — a vendor 500 on scene 47 of 50 throws away the 46 that already
worked, and re-running pays for all 50 again. A Loop with `on_item_error: skip`
sends scene 47 to the `failed` port and carries on with the rest.

**A retry re-does everything.** `retry_on_fail` on an implicit step retries the
step, which means all N items. That is fine for a read and expensive for
anything that costs money or writes somewhere. Inside a Loop the retry is a
retry of *one pass*, so it re-does one item's work.

**The step's budget is N items long.** A step's `timeout_s` has to cover the
whole batch, so the number you set is a guess about the slowest possible run of
all N. (This is a budgeting problem, not a ceiling: a long step is no longer
killed at 30 s by its own heartbeat — the engine heartbeats in the background
for as long as a step runs, so `timeout_s` is the only limit.) A Loop's body
runs once per item, so its timeout is one item's budget, which is a number you
can actually reason about.

**No progress until it ends.** An implicit step is one row in the run: running,
then succeeded or failed. A Loop records a pass at a time, so "34 of 50 done"
is something you can watch rather than infer.

None of those is a reason to start with a Loop. They are reasons to move to one
when you hit them — and moving is a button, not a rebuild:

> **Select the steps on the canvas and choose "Move into a loop".** The editor
> creates a new flow named `<workflow> — loop body` holding those steps behind a
> Sub-workflow Trigger, publishes it, and replaces them on the parent canvas
> with a single Loop step wired to whatever fed them and whatever they fed. One
> undo puts the canvas back; the created flow stays.

The action refuses rather than guesses. It wants a **connected, single-entry,
single-exit run of ordinary steps**, so it declines a selection that includes
the trigger, a branch or a join, a step with a model or tools attached, a step
that is already another flow, or a gap in the middle — each with a one-line
reason on the button. It also declines when a `{{ }}` expression would break
across the new boundary: references *between* the moved steps keep working
(their ids come across unchanged), but a moved step reading one that stays
behind — or a step left behind reading one that moved — is refused by name, for
you to point at `$json` first. A refusal you can read beats a rewrite that
quietly breaks at 3am.

One thing to know before the first run: a Loop resolves its body's **published**
version, so a body that has been edited since needs publishing again — the run
fails with a message naming the flow if it has not been.

**A full state machine — the trampoline recipe** (Loop + workflow variables).
The classic encoding of any finite state machine is a state value, a loop, and
a switch:

```
Loop (while: {{ $json['state'] != "done" }})
  body: Switch on {{ $json['state'] }}
        → one branch per state
        → each branch ends with Set Fields writing the next state
```

The state travels on the item, not in a variable: a `Set Variable` inside the
body writes the *body's* own scope, and the parent's `$vars` stay read-only and
frozen for the whole loop. (Fields are read by subscript — `$json['state']`,
never `$json.state`, which is true of every expression in Tamtree.)

That is a bounded FSM interpreter built from ordinary primitives — with
everything the DAG contract guarantees intact: save-time validation, an
iteration cap instead of a hung run, one inspectable output per pass,
deterministic replay.

**Genuinely dynamic routing — that's an agent.** If "which step runs next"
requires judgment rather than a switchable condition, the router *is* an agent:
use a crew, and give it pipelines as tools. The agent-first answer to "I need a
smarter graph" is "you need an agent in the graph."

Each of these puts one machine inside the other, which is the subject of its own
page: [Composition](workflows-together.md) covers the three seams — a crew as a node, a
pipeline as an agent's tool, one workflow calling another — and how to pick
between them.

## Knowing what happened to each item

A Loop has three outputs, and the third exists because the first two cannot
answer the question a batch run is actually for.

| Output | What it carries |
|---|---|
| `main` | every pass's output items, concatenated |
| `failed` | one item per pass that failed, under `on_item_error: skip` |
| `status` | **one item per pass, always** |

`main` is the work, not a report of the work. Two passes producing three items
each arrive as six items with nothing saying which pass produced which, and a
pass that legitimately produced nothing — a filter matched no rows, the record
was already current — does not appear on it at all. `failed` only ever holds the
ones that broke. So "48 succeeded, 2 failed, and here is which" cannot be
assembled from them: `Merge` appends, it does not zip.

`status` is the report. Each item names its `iteration`, its `status`, the
`input` it was handed, the `output` it produced, `items_out` and `duration_ms`.
Feeding it into `Aggregate` with **group by `status`** turns a run into a single
line, with no new node type involved.

```
Loop ── status ──▶ Aggregate (group_by: status, count) ──▶ Slack
```

This matters more than it sounds. Under `on_item_error: skip` a run whose every
item failed still finishes **succeeded** — that is the setting working as
designed, and it means *a green run is not evidence the work happened*. Wire
`status` (or at least `failed`) somewhere, or the only record is the step list.

### Saying how a pass went

By default a pass is `succeeded` because it did not crash, which is the only
thing the engine can honestly infer on its own. A body that wants to say more
ends in a **Return** step:

```
Sub-workflow Trigger ▸ … ▸ If ─ already indexed ─▶ Return(status: "skipped", message: "duplicate")
                                └─ new ──────────▶ … ▸ Return(status: "succeeded")
```

Return does two jobs. It carries the outcome — "skipped, duplicate" reads
differently from "processed 42 chunks", and only the body knows which happened.
And it fixes what the caller reads back: without one, a pass's output is
*whichever step sorts last with a non-empty output*, so a body ending in a Slack
post hands the loop the Slack API's reply. `Return(status: "failed")` fails the
pass through `on_item_error` exactly as a crash would, which is what makes "the
invoice did not balance" as skippable as a timeout.

One limit worth knowing: a step with no input items does not run, so a Return
placed *after* a step that emitted nothing is pruned along with everything else.
A body that wants to report "skipped" must branch before it goes quiet, not
after.

## Could Tamtree ever ship LangGraph-style graphs?

The architecture keeps the door open without paying for it today: `flow_type`
is a discriminator (`pipeline | crew`), so a third machine type — cyclic
semantics, its own executor, its own palette — could be added **beside** the
pipeline without loosening the DAG contract everything else stands on. That is
an additive bet to make if real demand outgrows the crew and the Loop
trampoline; it is not a default worth paying for now.

Until then, the line holds: **pipelines are the deterministic spine; crews are
where the cycles live** — and each half is better at its job because it refuses
to do the other's.
