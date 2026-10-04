# Replying to a webhook

Choose what a system that calls your workflow's webhook gets back, from a quick "received" to your own reply with its own status code.

!!! info "Before you start"
    For people who build workflows that other systems call. You should have a workflow with a Webhook Trigger; [Triggers](triggers.md) covers setting one up. Takes about 15 minutes.

## What it is

A Webhook Trigger gives a workflow a web address. What the caller gets back is a separate choice, made by the trigger's **Respond** setting:

| Respond | The caller gets |
|---|---|
| Right away (poll for the result) | At once, the answer `202` with the run's id and an address it can check for the result. The workflow carries on in its own time. |
| When the flow finishes | Tamtree waits for the run to finish, then answers `200` with the last step's output, wrapped as `{"run_id", "status", "output"}`. |

*Right away* suits most connections between systems: the caller hands something over and does not wait. Use *When the flow finishes* when the caller needs an answer straight back, such as a form, a lookup, or another system that waits for the reply.

For the second kind, add a Respond to Webhook step to decide exactly what the reply says.

## Why you need a Respond to Webhook step

Without one, *When the flow finishes* answers with the output of whichever step ran last, inside Tamtree's wrapper. That causes three problems:

- In a workflow with branches, the order decides which step is "last", not you.
- Every answer is a `200`. To report a problem, such as a missing order, you have to hide it inside a `200`.
- The caller always gets Tamtree's wrapper, never the exact reply you meant to send.

A Respond to Webhook step lets you answer, for example, `404 {"error": "unknown order"}`.

## The Respond to Webhook step

Put it anywhere in the workflow. It decides the whole reply:

| Setting | What it does |
|---|---|
| Response body | *The items reaching this step* (the data on each item, as a list), *JSON you write below*, *Text you write below*, or *Empty*, for a `204`. |
| Body | What to send, when you chose JSON or text. [Expressions](../workflows/expressions.md) work here. |
| Status code | Any code from 100 to 599. Any other number becomes `200`. |
| Headers | Extra headers for the reply. Tamtree sets `Content-Type` from the kind of body, unless you set it yourself. |

```mermaid
flowchart LR
    W["Webhook Trigger"] --> L["Look up the order"] --> I{"If: found?"}
    I -- "yes" --> A["Respond 200<br/>{ order }"]
    I -- "no" --> B["Respond 404<br/>{ error }"]
```

The caller gets exactly that body and that status code, with no wrapper around it.

*Body*, *Headers* and *Status code* are worked out once, from the first item that reaches the step. There is only one reply however many items arrive, and working them out per item would mean throwing away all but one answer. To put every item in the reply, choose *The items reaching this step*.

## Where to put it

Anywhere. Items pass through the step unchanged and the run carries on after it:

```mermaid
flowchart LR
    W["Webhook Trigger"] --> V["Check the request"] --> R["Respond 202"] --> S["Do the slow part"] --> P["Post to Slack"]
```

The caller gets its answer when the run finishes, and that answer is the one the Respond step set, not Slack's reply.

Steps after it can read what was sent. The reply is stored on the first item as `_response`, so `{{ $json['_response']['status_code'] }}` works. Approvals and checks store their results the same way, under `_approval` and `_check`.

!!! note "You cannot answer early yet"
    The Respond step decides what the caller gets, not when. The reply still goes out when the run finishes. Answering the caller while the workflow keeps working is planned, but does not exist yet.

If a run reaches two Respond steps, the first one in run order wins: the one nearer the top of your canvas. That way a workflow with branches does not change its reply depending on which branch finished last. A second Respond step that runs logs a warning saying it had no effect.

## Rules Tamtree always applies

The reply is built from data your workflow produced, so Tamtree enforces a few rules whatever the workflow asks for:

- A header name or value cannot contain a line break, because that could split the reply in two. Tamtree drops that header and logs it; the rest of the reply still goes out.
- Headers about the connection itself, such as `Connection`, `Transfer-Encoding`, `Content-Length`, `Keep-Alive` and `Upgrade`, are dropped. Tamtree works out `Content-Length` from what it actually sends.
- A status code outside 100 to 599 becomes `200`.
- A `204` or `304` never has a body, whatever you put in it.
- A body can be at most 1 MB. A bigger one gets the answer `500` with a message naming the problem, because half a JSON document is not a valid reply.

## When the step has no effect

- The trigger's Respond is *Right away*. The caller already has its `202` and has gone, so the Respond step reaches nobody. The editor warns you about this.
- The workflow has no Webhook Trigger. Nothing reads the step, and the editor warns you about this too.
- The run does not finish in time. If the workflow is still going when the waiting time runs out, the caller gets the `202` and the address to check, as with *Right away*.
- The run fails after the Respond step ran. The caller still gets the reply the Respond step set. The run is recorded as failed, and you can see it in [Watching your workflows run](../runs/watching-runs.md) like any other.

## Next

- [Triggers](triggers.md) covers the webhook address, *Only start when* and the trigger's status.
- [Data between steps](../workflows/data-between-steps.md) helps you build the reply you want to send.
