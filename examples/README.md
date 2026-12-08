# Examples

| Path | What it is |
|---|---|
| `flows/` | Single flows as `*.flow.json` — the golden-file corpus and the `seed --dev` set (below) |
| `templates/` | Template packages (`template.yaml` + resources) — the Studio template gallery |
| `packages/` | Larger worked examples: a template package under `template/`, plus whatever it needs beside it (a node plugin, an MCP server, a code-first project, a fixture API, demo pages, data) |
| `packages/expense-review-kit/` | The odd one out: a git-sync layout you `tamtree push`, not a template package — there is no `template.yaml` on purpose |
| `plugins/` | A standalone plugin package (a guardrail detector) with its own tests |
| `knowledge-http-mock/`, `knowledge-http-lambda/` | Two services that speak the knowledge HTTP contract — a local mock and an AWS Lambda in front of a Bedrock Knowledge Base |
| `mcp/` | A `.mcp.json` and a skill for driving Tamtree from an MCP client |
| `ci/` | A reference GitHub Action for the compile → validate → push → eval-gated publish loop |

Packages under `packages/` stay out of the gallery because they need more than a
template install (a plugin, a running service, your own data). Their `template/`
directories are still parsed in CI with the same rules the installer applies.

## Example flows — the golden-file corpus

Each `flows/*.flow.json` is a canonical `FlowDefinition` runnable as-is:

```sh
uv run tamtree run examples/flows/set-expressions.flow.json   # needs `make infra`
```

The same files are the engine's **golden-file corpus**: CI runs
every flow end-to-end and asserts each node's output against the committed
`*.golden.json` beside it. After an intentional behavior change, regenerate with:

```sh
UPDATE_GOLDENS=1 uv run pytest packages/nodes/tests/test_goldens.py
```

`kernel-smoke.flow.json` doubles as the `tamtree-kernel-smoke` release
gate (`make kernel-smoke`): the API and a worker boot with **zero plugins**
and the flow must still run through the bare kernel.

A flow without a golden is one the DB-less local runner cannot execute. It is
still parsed and schema-validated, and its execution is covered elsewhere:

| Flow | Why the local runner skips it | Covered by |
|---|---|---|
| `loop-while.flow.json` | runs another published flow | `packages/engine/tests/test_loop.py` |
| `approval-gate.flow.json` | parks on a person | `packages/engine/tests/test_approval.py` |
| `digest-comments-collect.flow.json` | needs the digest store | `packages/engine/tests/test_digest_workflow.py` |
| `rag-check.flow.json` | needs a retriever and a model | `packages/engine/tests/test_rag_check_flow.py` |
| `support-assistant.flow.json` | a crew, not a pipeline | the engine's crew tests |

## The loop pair

`loop-while.flow.json` is the canonical while-recipe, and `loop-body.flow.json`
is the flow it runs each pass. Two files because a loop body is a separate
published flow, not an inline group on the parent's canvas.

The body starts with a **Sub-workflow Trigger** — that is what makes a flow
callable as a loop body — and each pass hands the next one its output: `round`
climbs by one and `draft_ready` reads `YES` once it hits 3. The parent's
condition is checked **after** every pass (do-while), so the body always runs
at least once, and it reads that output as `$json`, by subscript:
`{{ $json['draft_ready'] != 'YES' }}`. Dotted access is not a thing this
evaluator supports, here or anywhere else.

The stop signal travels on the item rather than in a variable on purpose: a
`Set Variable` inside the body writes the *body's* scope, never the parent's,
so the loop-carried item is the only state that crosses a pass boundary.

**`loop-while.flow.json` is not in the executed corpus.** It needs its body
published in the same workspace, which the DB-less local runner cannot provide
— it is still parsed and schema-validated, and the execution paths are covered
by `packages/engine/tests/test_loop.py`. The body runs standalone and has a
golden like any other example.

## The approval gate

`approval-gate.flow.json` is the shape of "stop and ask a person": a refund is
assembled, an **Approval** step parks the run, and the two decision ports lead
to two different endings. The headline and the reviewer's context are ordinary
expressions over the step's input — unlike a Wait's delay, they resolve, which
is what makes the question answerable without going and looking the case up.

Downstream, the decision travels on the items as `_approval`
(`{{ $json['_approval']['decided_by'] }}`), the same underscore convention the
rest of the platform uses for "what the platform added to your data".

**It is not in the executed corpus.** It parks, and the local runner has nobody
in it to answer — it is still parsed and schema-validated, and the execution
paths are covered by `packages/engine/tests/test_approval.py`. Answering a
parked run is `POST /v1/runs/{run_id}/human` (or the Approve button on the run
detail).

## The authored webhook response

`webhook-respond.flow.json` is a webhook that behaves like an API: a **Respond
to Webhook** step names the status code, the headers and the body the caller
gets, instead of the caller receiving whichever node happened to sort last,
wrapped in Tamtree's own envelope. Everything in it is an ordinary expression
over the step's first input item — there is one HTTP response however many
items flow through, so these resolve once rather than per item.

The step is deliberately **not** the last node: items pass through unchanged
with the envelope stamped on the first one as `_response`, so the run carries
on afterwards (here an audit step reads the code it answered with). The ingress
serves the **earliest** respond step by `step_index`, which is what keeps a
branching flow's answer from depending on branch order.

It only reaches a caller when the trigger's Respond is set to *when finished*;
with *right away* the caller already has its 202 and the step is dead. The
`path` in the file is a placeholder — pick your own long, unguessable one.

## The digest pair

`digest-comments-collect.flow.json` catches one comment per webhook and drops it
into the `comments` digest with an **Add to Digest** step, keyed by the share it
belongs to. `digest-comments.flow.json` starts with the **Digest Trigger** of
that name and runs once per key after the comments stop: quiet for 15 minutes,
an hour at most. Its Set step stands in for the email, reading `count`, `key`
and `items` off the one item a release starts with.

Two files because the two ends of a digest are two workflows, joined by the
digest's name. **The collector is not in the executed corpus:** Add to Digest
needs the digest store, which the DB-less local runner does not have — it is
parsed and schema-validated, and the execution paths are covered by
`packages/engine/tests/test_digest_workflow.py`. The consumer runs standalone
on an empty trigger item and has a golden like any other example.
