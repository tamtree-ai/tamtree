# Answering a webhook caller

A **Webhook Trigger** gives a flow a URL. What comes back out of that URL is a
separate decision, and by default Tamtree makes it for you.

The trigger's **Respond** field picks between two:

| Respond | The caller gets |
|---|---|
| **Right away (poll for the result)** | `202` with a run id and a poll URL, immediately. The flow runs on its own time. |
| **When the flow finishes** | Tamtree waits for the run, then answers `200` with the last step's output wrapped in `{"run_id", "status", "output"}`. |

*Right away* is the right answer for most integrations — a delivery you accept
and process. *When the flow finishes* is for the caller that is waiting for an
answer: a form submission, a lookup, another system's synchronous call.

That second mode is where **Respond to Webhook** comes in.

## Why the default is not enough

Without a Respond step, "when the flow finishes" answers with **whichever step
sorted last**, inside Tamtree's own envelope. Three things follow, and all
three hurt:

- On a branching flow, "last" is decided by execution order, not by you.
- Every success is a `200`. A validation failure has to be smuggled into a
  `200` body.
- The caller always gets Tamtree's envelope, never the JSON contract you meant
  to publish.

A webhook that cannot answer `404 {"error": "unknown order"}` is not an API.

## The Respond to Webhook step

Drop it anywhere in the flow. It names the whole reply:

| Field | What it does |
|---|---|
| **Response body** | *The items reaching this step* (their `json` payloads, as a list), *JSON you write below*, *Text you write below*, or *Empty* — for a `204`. |
| **Body** | What to send, when you chose JSON or text. Expressions resolve here. |
| **Status code** | Any code from 100 to 599. Anything else falls back to `200`. |
| **Headers** | Extra response headers. `Content-Type` is set from the body kind unless you name it yourself. |

```
Webhook Trigger → look the order up → If ─ found ──── → Respond 200 {order}
                                         └ not found → Respond 404 {error}
```

The caller gets exactly that body, with exactly that status, and **no envelope
around it**.

### Expressions resolve once, not per item

`Body`, `Headers` and `Status code` resolve against the step's **first** input
item. There is one HTTP response no matter how many items reach the step, and
resolving per item would mean quietly discarding all but one answer.

If you want every item in the reply, that is what *The items reaching this
step* is for.

## Where to put it

Anywhere. Items pass through unchanged, so the step is not an ending — the run
carries on after it:

```
Webhook Trigger → validate → Respond 202 → do the slow part → post to Slack
```

The caller is answered when the run finishes, and the answer is the one the
Respond step decided rather than whatever Slack replied.

Downstream steps can read what was sent: the reply travels on the first item as
`_response`, so `{{ $json['_response']['status_code'] }}` works — the same
underscore convention as `_approval` and `_check`.

!!! note "Answering *early* is not supported yet"

    The Respond step decides **what** the caller gets, not **when**. The reply
    still goes out once the run reaches a terminal status. A step that answers
    the caller while the flow keeps working is a real feature and a planned one;
    it is not this.

### Two Respond steps in one run

The **earliest** one wins — earliest by execution order, which is the one
nearer the top of your canvas. That rule exists so a branching flow's reply
does not depend on which branch happened to finish last. A second Respond step
that a run actually reaches logs a warning saying it had no effect.

## Rules the platform keeps

A response body is data your flow produced, and it crosses into an HTTP reply,
so a few things are enforced no matter what a flow asks for:

- **Header names and values may not contain newlines.** A newline in a header
  is response splitting. Such a header is dropped and logged; the rest of the
  reply still goes out.
- **Connection-level headers are dropped** — `Connection`, `Transfer-Encoding`,
  `Content-Length`, `Keep-Alive`, `Upgrade` and friends belong to the
  connection, and `Content-Length` is computed from what is actually sent.
- **Status codes are clamped** to 100–599; anything else becomes `200`.
- **A `204` or `304` never carries a body**, whatever you put in one.
- **Bodies are capped at 1 MB.** Over that the caller gets a `500` naming the
  problem, rather than half a JSON document — a truncated reply is not a
  smaller answer, it is an invalid one.

## When it does nothing

- **The trigger's Respond is *Right away***. The caller already has its `202`
  and is gone; the Respond step runs and reaches nobody. The editor warns about
  this.
- **The flow has no Webhook Trigger.** Nothing reads the step. The editor warns
  about this too.
- **The run does not finish in time.** If the flow is still going when the sync
  timeout expires, the caller gets the `202` and poll URL as usual — there is
  no terminal result to serve yet.
- **The run fails after the Respond step ran.** The caller still gets the reply
  the flow authored. The step ran; the flow decided; a later failure does not
  retract that. The run itself is recorded as failed and shows up in
  [Executions](../runs/watching-runs.md) like any other.

## See also

- [Triggers](triggers.md) — registering the path, ingress filters, health.
- [Shaping data between steps](../workflows/data-between-steps.md) — building the body you want to
  return.
