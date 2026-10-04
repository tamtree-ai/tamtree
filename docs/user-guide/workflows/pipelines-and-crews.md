# Pipelines and crews

Choose between the two kinds of workflow, and repeat work in a pipeline even though a pipeline never loops back to an earlier step.

!!! info "Before you start"
    For people who build workflows. You should know what a [step](../../get-started/key-ideas.md#step) and an [item](../../get-started/key-ideas.md#item) are. Takes about 20 minutes.

## What it is

Tamtree has two kinds of workflow, and each one handles repetition differently.

A [pipeline](../../get-started/key-ideas.md#pipeline) runs the steps you drew, in the order you drew them, once per run. Arrows only point forward. The editor will not let you draw an arrow back to an earlier step.

A [crew](../../get-started/key-ideas.md#crew) is led by an AI [agent](../../get-started/key-ideas.md#agent) that works in a loop: it thinks, acts, checks the result, and goes round again until the job is done or it reaches the limit on rounds you set. Along the way it can plan, call tools, hand work to other agents, remember things, follow trust rules and stop to ask a person.

```mermaid
flowchart LR
    subgraph P["Pipeline: fixed path, walked once"]
        direction LR
        T1["Trigger"] --> A1["Step"] --> B1["Step"] --> C1["Step"]
    end
    subgraph C["Crew: the agent loops"]
        direction LR
        T2["Message"] --> L["Lead agent"]
        L -- "think, act, check" --> L
        L --> R["Reply"]
    end
```

## When to use which

| You want | Use | Where the repeating happens |
|---|---|---|
| The same steps every time, in an order you can check and audit | Pipeline | nowhere: the pipeline runs through once |
| Judgement, tools, and "keep going until it's right" | Crew, or a Crew step inside a pipeline (a step that runs a whole crew) | inside the agent, up to its limit on rounds |

If you would draw "write a draft, review it, go back and rewrite", build a crew whose agent does exactly that. The crew keeps the conversation, can ask a person to approve a tool call, and records each round so you can follow it.

## Repeating work in a pipeline

There are four ways to repeat work without drawing an arrow backwards. Start with the first; move on only when you need to.

### 1. Once per item: nothing to build

A step runs once for each item it receives. Say you have 50 customers. If they arrive as 50 items, a Send email step after the trigger sends 50 emails. If they arrive as one item holding a list of 50, which is what most web services send back, add a Split Out step first to turn the list into items. Add Aggregate at the end if you need the results together again:

```mermaid
flowchart LR
    T["Trigger"] --> S["Split Out<br/>list → items"] --> A["Send email<br/>(runs once per item)"] --> G["Aggregate<br/>items → one"]
```

In the email step's settings, read each customer's address from the current item with an [expression](expressions.md) such as `{{ $json["email"] }}`. [Data between steps](data-between-steps.md) explains Split Out and Aggregate.

### 2. The Loop step

The Loop step runs another workflow, called the body, again and again. Each run of the body is called a pass. The Loop's *Repeat* setting picks one of two ways:

- *Once per batch of items*: the Loop splits its incoming items into batches and runs one pass per batch. *Items per pass* sets the batch size; set it to 1 for one pass per item.
- *While a condition holds*: the Loop keeps running passes while *Repeat while* is true. *Repeat while* is an [expression](expressions.md) that reads the last pass's output, such as `{{ $json['state'] != "done" }}`.

*Maximum passes* (1 to 500) stops a Loop that would otherwise never end. *When the cap is reached* picks *Fail the run*, or *Carry on with what fits*, which keeps the results of the passes that did run.

The body is a separate, published workflow that starts with a Sub-workflow Trigger. Developers will find an example pair in the Tamtree source code: `examples/loop-while.flow.json` and `examples/loop-body.flow.json`.

The Loop always runs the published version of its body. If you edit the body, publish it again, or the run fails with a message naming the body workflow.

#### When to move from items to a Loop

The once-per-item way is the right default. It costs nothing and needs no second workflow, and most workflows never outgrow it. Move to a Loop when you see one of these:

- One bad item loses the good ones. A step works through all its items but succeeds or fails as a whole. If an outside service fails on item 47 of 50, the 46 that worked are thrown away, and running again pays for all 50. With a Loop, *Items per pass* set to 1, and *When a pass fails* set to *Skip that batch and carry on*, item 47 goes to the Loop's `failed` output and the rest carry on. (Steps such as If and Loop have more than one output. Each output is its own connection point on the step's box, and you connect it like any other.)
- A retry does everything again. *Retry if it fails* on an ordinary step retries the whole step, which means all its items. That is fine for reading data, and expensive for anything that costs money or writes somewhere. Inside a Loop, a retry repeats one pass, which is one item's work.
- The time limit has to cover every item. A step's *Give up after* time has to allow for the slowest possible run of all its items, so the number is a guess. With one item per pass, the body's time limit only has to cover one item. *Give up after* is the only thing that stops a long step.
- You cannot see progress. An ordinary step shows as one row in the run: running, then done or failed. A Loop records each pass, so you can watch "34 of 50 done".

#### Move steps into a Loop

You do not have to rebuild anything. Select the steps on the canvas, then click **Move into a loop** in the canvas toolbar, or right-click the selection and choose it there. The editor:

1. creates a new workflow named `<workflow> — loop body` that holds those steps behind a Sub-workflow Trigger;
2. publishes it;
3. replaces the steps on your canvas with one Loop step, connected to whatever came before and after them.

One undo puts your canvas back. The new body workflow stays.

**Move into a loop** only works on a connected run of ordinary steps with one way in and one way out. If your selection does not fit, the button says why, in one line. It refuses a selection that:

- includes the trigger, a branch (a path that starts where a step such as If splits the workflow), or a step where branches join;
- includes a step with a model or tools attached, or a step that runs another workflow;
- has a gap in the middle;
- would break an [expression](expressions.md). Expressions between the moved steps keep working. An expression in a moved step that reads a step left behind with `$node("Name")`, or the other way round, is refused by name. Change it to read the field from the current item instead, with `$json["field"]`, then try again.

### 3. Moving through stages: Loop, Switch and a state field

Some jobs move through named stages until they finish, such as *new*, then *checked*, then *approved*, then *done*. This is sometimes called a state machine. To build one, keep the current stage in a field called `state` on the item. Each pass, a Switch step (which sends the item down a different branch for each value) runs the work for that stage and writes the next stage. The Loop stops when `state` is `done`:

```
Loop (while: {{ $json['state'] != "done" }})
  body: Switch on {{ $json['state'] }}
        → one branch per state
        → each branch ends with Set Fields writing the next state
```

Keep the stage on the item, not in a workflow variable (a value the whole run shares, set in [Workflow settings](editor-basics.md#workflow-settings)). A Set Variable step inside the body changes the body's own variables only. The parent workflow's `$vars` stay the same, and read-only, for the whole Loop.

This keeps everything a pipeline promises: Tamtree checks it when you save, the iteration cap stops a run that would never end, and every pass has one output you can inspect.

### 4. Deciding the next step needs judgement: use an agent

If choosing the next step needs judgement and not a condition you can write down, give the job to an agent. Use a crew, and give its agent pipelines as tools. [Workflows that work together](workflows-together.md) shows the three ways to combine them.

## Knowing what happened to each item

A Loop has three outputs:

| Output | What it carries |
|---|---|
| `main` | every pass's output items, one after another |
| `failed` | one item for each pass that failed, when *When a pass fails* is *Skip that batch and carry on* |
| `status` | one item for every pass, always |

`main` and `failed` cannot tell you "48 worked, 2 failed, and which ones". On `main`, two passes that each produce three items arrive as six items, with nothing to say which pass made which. A pass that rightly produced nothing, because a filter matched no rows for example, does not appear at all. `failed` only holds the passes that broke.

`status` is the report. Each of its items has the pass's `iteration` number, its `status`, the `input` it received, the `output` it produced, `items_out` and `duration_ms`. Send it to an Aggregate step grouped by `status` to get a one-line summary:

```
Loop ── status ──▶ Aggregate (group_by: status, count) ──▶ Slack
```

!!! warning "A green run does not prove the work happened"
    With *When a pass fails* set to *Skip that batch and carry on*, a run where every item failed still finishes as succeeded, because the setting skipped the failures as asked. Connect `status`, or at least `failed`, to something, or the step list is the only record of what went wrong.

### Saying how a pass went: the Return step

On its own, Tamtree marks a pass `succeeded` when it did not crash, because that is all it can tell. To say more, end the body with a Return step:

```
Sub-workflow Trigger ▸ … ▸ If ─ already indexed ─▶ Return(status: "skipped", message: "duplicate")
                                └─ new ──────────▶ … ▸ Return(status: "succeeded")
```

Return does two jobs:

- It reports the outcome. "Skipped, duplicate" means something different from "processed 42 chunks", and only the body knows which happened.
- It sets what the Loop gets back. Without a Return, a pass's output is that of whichever step comes last and produced something. A body that ends by posting to Slack would hand the Loop the Slack API's reply.

`Return(status: "failed")` fails the pass the same way a crash does, and *When a pass fails* decides what happens next. A check such as "the invoice did not balance" can then be skipped like a timeout.

A step that receives no items does not run, and neither does anything after it. So a Return placed after a step that produced nothing never runs. To report "skipped", branch before the point where the body runs out of items.

## Why it works this way

A pipeline's order is worked out once, when you save, and stored. That choice gives three things. Tamtree rejects a broken workflow when you click Save, not halfway through a run. Every step has exactly one output per run, which `$node("Name")` expressions, the run view and the next step all read. A step's branch rules ("did any earlier step send me items?") always have an answer. An arrow back to an earlier step would break all three.

If you know other tools: LangGraph and AWS Step Functions decide the next step while running, so loops are easy but little can be checked in advance. Airflow and Dagster, like Tamtree pipelines, fix the order up front. In Tamtree the looping happens in the crew, whose agent runs on LangGraph.

## Next

- [Workflows that work together](workflows-together.md) shows how to put a crew inside a pipeline, give an agent a pipeline as a tool, and have one workflow call another.
- [Data between steps](data-between-steps.md) covers Split Out, Aggregate and Sort.
