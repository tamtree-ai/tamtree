# Stopping to ask a person

*For: everyone building flows; the API half is for Builders · Assumes:
[Expressions](../workflows/expressions.md) for the `{{ }}` in a gate's headline.*

Some steps should not happen because a workflow decided they should. Sending a
refund, posting to a customer channel, filing a ticket against a real account —
these are the ones a team wants to see before they go out, at least until they
trust the flow.

The **Approval** step is that pause. The run stops, someone is asked, and the
answer decides which way the flow continues.

```
Trigger → build the request → Approval ─ approved → do it
                                       └ rejected → say why, or route it back
```

While a run is parked it costs nothing: it is not polling, not holding a
worker, not burning a timeout. It can sit for a day.

## Configuring the gate

| Field | What it does |
|---|---|
| **Headline** | The question, e.g. `Refund {{ $json['amount'] }} to {{ $json['customer'] }}?` |
| **Context for the reviewer** | Everything they need in order to answer without going and looking it up. |
| **Wait for** | Seconds to wait. `0` waits forever. |
| **If nobody answers** | `Reject` (the default) or `Approve`. |

The headline and the context resolve their `{{ }}` expressions against the
step's first input item, so the question can quote the thing being decided.
(The **Wait** step's delay deliberately does *not* — that one is read before
the run reaches it. This is the difference between a question someone can
answer and one they have to go and research.)

`Wait for` and `If nobody answers` read their stored values only.

### Silence is a "no"

The default is `Reject`, and that is not an accident. An approval gate that
approves when nobody is looking is not a gate — it is a delay. `Approve` on
timeout exists for the case where an author genuinely means "ship it unless
someone objects within the hour", and the field says so where they pick it.

Anything that is not an explicit approval is a rejection, including a reply
with no decision attached.

## The two ports

`approved` and `rejected` are ordinary output ports. Only one of them emits, so
the other branch prunes, exactly like **If**.

They are not the `error` port on purpose: a rejection is a business outcome,
not a failure. Routing it through `error` would tangle it up with the step's
*On error* / retry settings, and "the draft was not good enough" is not
something to retry.

## What the decision leaves behind

The items pass through unchanged apart from one added key, `_approval`:

```json
{
  "decision": "approve",
  "message": "checked with finance",
  "decided_by": "user:ada@example.com",
  "decided_at": "2026-08-01T09:14:22+00:00",
  "timed_out": false,
  "title": "Refund 240 to ada@example.com?"
}
```

Read it downstream by subscript, like any other field:

```
{{ $json['_approval']['decided_by'] }}
```

`decided_by` comes from the authenticated caller, never from the request body —
"approved by" is the whole point. Every decision also writes a `run.approval`
audit row naming the run, the gate and the verdict.

## Answering

**From the studio.** Open the run. A parked run shows a banner with the
headline, the context, an optional note and two buttons. The banner is built
from the run's own trace, so it is there whether or not you were watching when
the run parked. If someone answers while you are looking at it, your click
comes back as "someone already answered this" rather than silently doing
nothing.

**From the API.**

```sh
curl -X POST https://…/v1/runs/$RUN_ID/human \
  -H "Authorization: Bearer $TAMTREE_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"node_id": "gate", "decision": "approve", "message": "checked with finance"}'
```

`202` accepted. `404` if the run is not yours. `409` if the run is not waiting
for anyone — because someone answered first, or the deadline passed. A `409` is
information, not a transient failure: refetch the run rather than retrying.

Only one decision lands per gate. If two people answer at once, one gets `202`
and the other `409`, even if the run has not moved on yet.

**Finding what is waiting.** `GET /v1/approvals` lists every run waiting on a
person, oldest first. Each item gives the gate's `node_id`, `headline`,
`context` and `subject`, the tool call awaiting sign-off (`pending_tool`), when
it parked, and **when silence decides and which way** (`expires_at`,
`on_timeout`). A portal can narrow it to one customer with the same filters as
the run list: `flow_id`, `metadata.<key>=<value>`, `end_user_id` or
`end_user_ref`. See the [API reference](../../developer-guide/connect/api.md#approvals-waiting-on-a-person).

**Being told instead of asking.** A flow with a callback URL gets a
`run.awaiting_human` POST as soon as a run parks. The body carries the same item
`GET /v1/approvals` returns, so your app can notify a reviewer without a poll
loop. A gate answered before the POST goes out is dropped, not sent late. See
[callbacks](../../developer-guide/connect/api.md#being-told-when-a-run-finishes-callbacks).

## Two limits worth knowing

**A gate belongs in the flow the run starts from.** A decision is addressed to
the run, and a sub-workflow or loop body is a separate execution underneath it
that the address cannot reach. Rather than park somewhere nobody can answer,
an Approval inside a body fails the run and says so. Put the gate in the
parent and run the body on the `approved` port.

**A cancelled parked run ends as cancelled**, not as "still waiting for you".

## Where this fits

An agent inside a **crew** already gates its own side-effecting tool calls
through the human-in-the-loop middleware, on untrusted channels. This is the
same idea one level out, for a pipeline: the tool-call gate protects what an
agent decided to do, and the Approval step protects what a workflow was built
to do.

Both park on the same signal and carry the same payload, which is what will let
a single cross-run approval inbox serve them together later.

### Runs your app starts for its users

A run started over the API with an API key is a **trusted channel**, even when
it names the person it is for with `end_user_ref`. Side-effecting tools run
without parking, the same as for any other key-started run. Your app
authenticated the request, so Tamtree trusts it and does not second-guess
your users.

If a person must confirm something before it happens, **put an Approval step in
the flow** in front of it. Naming an end user attributes the run to that person
but does not change what the run is allowed to do.

### Turning the tool-call gate off, per tool

The agent-side gate is not all-or-nothing. Each tool attached to an agent
carries **`allow_autonomous`**, off by default: switch "run without asking" on
for that agent's use of that tool and its calls stop parking. It is scoped to
the attachment, so the same tool can be unattended on one agent and gated on
another.

This is deliberately the opposite shape from trusting a tool globally. Reviewing
a tool once should be cheap; deciding an agent may act with it unattended should
be a separate, explicit decision — see [MCP](../agents-and-ai/tools-and-mcp.md#ask-before-a-tool-runs).

## See also

- **[API reference](../../developer-guide/connect/api.md)** — auth for `POST /v1/runs/{id}/human`.
- **[MCP (client & server)](../agents-and-ai/tools-and-mcp.md)** — the agent-side gate, tool review, and
  per-tool autonomy.
- **[Expressions](../workflows/expressions.md)** — what resolves in a gate's headline, and
  what does not.
