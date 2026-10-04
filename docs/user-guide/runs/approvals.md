# Stopping to ask a person

Pause a workflow before it does something risky, such as sending a refund, until a person approves or rejects it.

!!! info "Before you start"
    For people who build workflows. You should know how to [use values from earlier steps](../workflows/expressions.md), for the question the step asks. To answer approvals from your own app, see [API](../../developer-guide/connect/api.md#answering-an-approval). Takes about 10 minutes.

## What it is

Some steps should not happen just because a workflow decided they should: sending a refund, posting to a customer channel, opening a ticket against a real account. A team wants to see those before they go out, at least until they trust the workflow.

The Approval step is that pause. The run stops, someone is asked, and the answer decides which way the workflow continues.

```mermaid
flowchart LR
    T["Trigger"] --> B["Build the request"] --> A{"Approval<br/>a person decides"}
    A -- "approved" --> D["Do it"]
    A -- "rejected" --> R["Say why,<br/>or route it back"]
```

While a run waits, it costs nothing. It does not check for an answer over and over, hold a worker, or run down a timer. It can wait for a day.

## Set up the step

| Setting | What it does |
|---|---|
| Headline | The question, such as `Refund {{ $json['amount'] }} to {{ $json['customer'] }}?` |
| Context for the reviewer | Everything the reviewer needs to answer without going to look it up. |
| Wait for | How many seconds to wait. `0` waits for ever. |
| If nobody answers | *Reject* (the default) or *Approve*. |

The headline and the context work out their [expressions](../workflows/expressions.md) from the first item that reaches the step, so the question can quote the thing being decided. A question that quotes the amount and the customer is one a reviewer can answer straight away.

*Wait for* and *If nobody answers* take the values exactly as typed; expressions do not work in them.

### No answer means no

The default for *If nobody answers* is *Reject*. An approval that approves when nobody is looking would only be a delay. *Approve* exists for the case where you mean "go ahead unless someone objects within the hour", and the setting says so where you pick it.

Anything other than an approval counts as a rejection, including a reply with no decision in it.

### The two outputs

The step has two outputs, `approved` and `rejected`. Only one of them sends items on, so the steps on the other branch do not run, just as with an If step.

Neither is the error output. A rejection is a normal business outcome, not a failure, and it should not set off the step's retry or error settings. "The draft was not good enough" is not something to retry.

### What the decision leaves behind

Items pass through unchanged, except for one added field, `_approval`:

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

Read it in later steps like any other field:

```
{{ $json['_approval']['decided_by'] }}
```

`decided_by` comes from the signed-in person who answered, never from anything they typed, because who approved is the whole point. Every decision is also recorded in the audit log, with the run, the step and the answer.

## Answer an approval

Open the run. A waiting run shows a banner at the top with the headline and the context, the step's name with how many items are waiting, and **Show me the step**. If anything is attached, it is listed under *What you are approving*.

1. Read the question and the context.
2. Optionally, write a *Note on this decision*. It is saved in `_approval` as `message`.
3. Click **Yes, approve** or **No, reject**.

The banner comes from the run's own record, so it is there even if you were not watching when the run stopped. If someone else answers while you are looking at it, your click shows *Someone already answered this — refreshing.* instead of doing nothing. <!-- docs-lint: quote -->

Only one decision counts for each Approval step. Your own app can also list waiting runs and answer them; see [API](../../developer-guide/connect/api.md#answering-an-approval).

## Two limits

An Approval step must be in the workflow the run starts from. A sub-workflow or Loop body is a separate run underneath, and an answer cannot reach it there. Instead of waiting where nobody can answer, an Approval inside a body fails the run and says why. Put the Approval in the parent workflow, and run the body from its `approved` output.

A waiting run that is cancelled ends as cancelled, not as waiting.

## Approvals and agents

A crew's agent already asks before it uses a tool, unless that tool is switched to run without asking on that agent; see [Tools and MCP servers](../agents-and-ai/tools-and-mcp.md#ask-before-a-tool-runs). The Approval step is the same idea for a pipeline. The agent's check protects what an agent decided to do; the Approval step protects what a workflow was built to do. Both pause the run the same way.

Switching a tool to run without asking applies to one agent's use of one tool, so the same tool can run unattended on one agent and ask on another. Reviewing a tool once should be quick. Letting an agent use it unattended should be a separate decision.

### Runs your app starts for its users

A run your app starts over the API, with an API key, is trusted, even when it names the person it is for (`end_user_ref`). Tools that change things run without pausing, as for any run started with a key. Your app signed the request, so Tamtree does not second-guess your users.

If a person must confirm something before it happens, put an Approval step in front of it. Naming an end user records who the run is for; it does not change what the run may do.

## Next

- [Watching your workflows run](watching-runs.md) shows where waiting runs appear.
- [API](../../developer-guide/connect/api.md#answering-an-approval) covers listing and answering approvals from your own app.
