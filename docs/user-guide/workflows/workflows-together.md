# Composition — how your workflows work together

Most real automations are not one workflow. "Customer onboarding" is typically
three to six: a webhook flow that catches the signup, a pipeline that enriches
and files it, a crew that writes the welcome note, an error handler, a weekly
report on a schedule. This page is about the seams between them — which one
calls which, what crosses the boundary, and how to pick a shape.

Its sibling page, [The two loops](pipelines-and-crews.md), answers the neighbouring
question: why a pipeline cannot cycle, and where iteration lives instead.

## The one question that picks the shape

**Who owns control flow?** Not "is this AI work" — every pattern below can call
a model. The question is who decides what happens next: a graph you drew, or an
agent reasoning at run time.

| Who decides what happens next | The pattern | You build it with |
|---|---|---|
| A graph you drew, with one judgment step in it | **Crew as a node** | the **Crew** node |
| An agent, calling deterministic procedures | **Pipeline as a tool** | the `run_pipeline` tool on an agent |
| A graph you drew, repeating until a condition clears | **Trampoline** | the **Loop** node + workflow variables |

All three nest, in any combination — a pipeline can run a crew that calls a
pipeline. The nesting is bounded at three levels deep, so a workflow that
accidentally calls itself fails with a clear error instead of running forever.

### Crew as a node — a deterministic spine with judgment in the middle

The common case. Your flow is a pipeline: it fetches, branches, writes, and
notifies in an order you chose and can audit. Exactly one step needs judgment —
"read this ticket and decide which team owns it", "draft a reply in our voice".

Drop a **Crew** node there. It runs a whole crew as one step: its final answer
becomes the step's output, and everything downstream reads that output like any
other. The agent's loop — its tool calls, its retries, its reasoning — happens
inside the node, out of the pipeline's way. From the canvas it is one box with
one input and one output.

Reach for this when the deterministic part is the backbone and the judgment is
a bounded question.

### Pipeline as a tool — an agent with reliable procedures

The inverse. The agent owns the outer loop: it decides what to do next, and the
things it can *do* include your pipelines. Give an agent the `run_pipeline`
tool and it can call a published workflow by id, wait for the answer, and use
it.

This is how you keep an agent from improvising anything that matters. The
refund policy, the provisioning sequence, the report that has to come out the
same way every time — those are pipelines, deterministic and inspectable. The
agent chooses *when* to run one; it does not get to decide what "issue a
refund" means.

Reach for this when the work is open-ended but the individual actions must be
exact.

### Trampoline — repetition without a judgment call

When the shape is "do this again until X", and X is a condition rather than an
opinion, you do not need an agent. The **Loop** node runs a body flow
repeatedly — once per batch of items, or while a condition on the pass's output
holds. [The two loops](pipelines-and-crews.md) covers the recipe, including the
state-machine encoding, in full.

## Chaining: one workflow running another

Composition between two pipelines is one node and one trigger.

**The call.** The **Run Sub-workflow** node runs another flow as one step. Its
output becomes that step's output, so it drops into a pipeline anywhere,
including as the last step. The **Crew** node is the same shape for a crew.

**Being called.** The callee starts with a **Sub-workflow Trigger**. This is the
only trigger with an *enforced* contract: the `input_schema` you declare on it
is checked against the incoming items before the child starts, and a mismatch
fails the call with a message naming the problem rather than half-running the
child on data it cannot use. Every other trigger's schema is descriptive — a
hint so the editor can offer you real field names to pick from.

Declaring that schema is the whole point of the pattern. It turns "flow B
happens to expect an `order_id`" into something the system checks and the
editor can show you.

**When it fails.** A flow whose entry point is an **Error Trigger** runs when a
flow that names it as its handler fails. That is the failure path for a chain:
one handler flow can serve several callers, and it receives what went wrong.

### One thing chaining does not do yet

The call is synchronous: the parent waits for the child and receives its output.
There is no fire-and-forget variant.

If you genuinely want to kick something off and move on, today's workaround is
to have the last step POST to the target flow's **Webhook Trigger**. It works.
It also launders a typed internal contract through HTTP — you lose the enforced
`input_schema`, and the parent has no idea whether the child ever ran.

If this becomes a real need, the fix is a `wait_for_completion` parameter on the
existing Run Sub-workflow node, not a new node. Nothing about your flows would
have to change.

## Why there is no single hybrid workflow type

A recurring request: one canvas where some nodes are deterministic and some are
agents, mixed freely. Tamtree does not have that, and will not — not as an
omission but because it cannot honour both contracts at once.

A pipeline's guarantees all rest on the graph being acyclic: the execution order
is computed when you save, each node has exactly one output per run, and
branches prune by asking "did anything upstream reach me?". A crew's reasoning
loop breaks all three by design — that is what makes it good at its job. A
canvas that mixed them per node would forfeit *both* sets of guarantees rather
than combine them.

Everything a mixed canvas could express is already expressible with the three
patterns above, and the composed version keeps both halves' guarantees intact.
The boundary between the two machines is not a wall you work around; it is the
thing that makes each half trustworthy.

## In short

- Pick your pattern by asking **who owns control flow**, not what the step does.
- **Crew node** — a deterministic spine with one judgment step.
- **`run_pipeline` tool** — an agent that can only act through exact procedures.
- **Loop node** — repetition on a condition, no judgment needed.
- **Run Sub-workflow + Sub-workflow Trigger** — a typed, enforced call between
  two flows, with **Error Trigger** as the failure path.
- **Return** — how the called flow says what it produced and how it went,
  instead of the caller reading back whichever step happened to sort last.
