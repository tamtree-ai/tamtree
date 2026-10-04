# Triggers

A **trigger** is how a flow starts. Every flow begins with exactly one trigger
step; what you pick decides when runs happen and what data the first step sees.

## The catalog

| Trigger | Starts a run when | Notes |
|---|---|---|
| **Manual Trigger** | You run the flow from the editor, the CLI, or the API | The default for a new flow. Never registered — it has nothing to activate. |
| **Webhook Trigger** | An HTTP request hits `/webhook/<path>` | The one public surface. New webhooks start on a random path; turn on [Verify sender](#verifying-the-sender) so the URL alone is not enough. See [Answering a webhook caller](webhook-replies.md) for what goes back. |
| **Schedule Trigger** | A cron expression comes round | See [Schedule policies](#schedule-policies). |
| **Poll for new data** | A URL you name has something new | See [Polling triggers](polling.md) for the dedupe and no-backfill rules. |
| **Sub-workflow Trigger** | Another flow runs this one as a step | Its *Expected input* schema **is** enforced — see [Describing what a trigger sends](#describing-what-a-trigger-sends). |
| **Chat / Crew** | A message arrives on a conversation | Crew flows only. |

Triggers only start doing anything once the flow is **published and activated**.
Drawing a trigger step does not register it, and deactivating a flow removes
its registrations — a webhook path stops answering, a schedule stops firing.

## Schedule policies

The **Schedule Trigger** exposes three controls over how its schedule behaves
under real conditions. The defaults are the safe ones; change them deliberately.

| Field | Default | What it does |
|---|---|---|
| **If the previous run is still going** | *Skip* | *Skip* drops the new fire. *Queue one and run it after* keeps exactly one waiting. *Run anyway, in parallel* starts it alongside. |
| **Catch up on missed schedules** | `0` (don't) | If Tamtree was down, run schedules missed in the last N minutes once it is back. Maximum 1440 (one day). |
| **Spread the start time** | `0` (exactly on time) | Start each run at a random moment up to N seconds late. Maximum 300. |

**"Run anyway, in parallel" does not raise your run limit.** It removes the
schedule's own overlap guard, nothing more: fires still pass the workspace's
concurrent-run quota, and one admitted over the cap is skipped like any other.

**Spread the start time** is worth setting on popular schedules. A cron of
`0 * * * *` means every tenant with that schedule fires at exactly :00; a jitter
of 60–120 seconds spreads that burst without changing when work happens in any
way a person would notice.

**Poll for new data** shares one of these — *Spread the check time* — and needs
neither of the others. Its overlap is always *skip* (a check that overruns the
next one must not double-fetch), and it needs no catch-up: the durable cursor
means a missed check loses nothing, the next one picks the items up.

## Verifying the sender

A webhook URL is public. Until you turn on **Verify sender**, anyone who has the
URL can start the flow, so a new Webhook Trigger starts on a random
`hook-<16 characters>` path. Rename it if you like, but keep it hard to guess.

**Verify sender** checks every delivery against a **Webhook signing secret**
credential that you attach to the trigger. The check runs before anything else,
so a request that fails it gets `401`, starts no run and records no sample.
Activation is refused if verification is on and no secret is attached.

| Mode | The sender sends |
|---|---|
| **Signed** (`hmac_sha256`) | `X-Tamtree-Timestamp: <unix seconds>` and `X-Tamtree-Signature: sha256=<hex HMAC-SHA256 of "<timestamp>." + raw body>`. Deliveries more than five minutes old are refused, so a captured request cannot be replayed. This is the same recipe Tamtree uses to sign its own [callbacks](../../developer-guide/connect/api.md#being-told-when-a-run-finishes-callbacks), so one library signs both directions. |
| **Secret header** (`shared_secret`) | `X-Tamtree-Secret: <the secret>`. Use this for senders that can set a header but cannot sign. It gives no replay protection. |

Request bodies are capped at 5 MB (`TAMTREE_WEBHOOK_MAX_BODY_BYTES`). A larger
body gets `413`.

## Only start when — ingress filters

**Webhook Trigger** and **Poll for new data** take an optional *Only start when*
condition, checked against each incoming item **before** a run exists. An item
that does not match costs nothing at all: no run, no history, no spend.

**`$json` is a different shape for each.** For a **webhook** it is the whole
request, so a field lives under `body` (or `headers` / `query`):

```
{{ $json['body']['status'] == 'open' }}
{{ $json['body']['type'] == 'invoice.paid' }}
{{ $json['headers']['x-event'] == 'push' }}
```

For a **poll** it is one item straight from the feed, so fields are top-level:

```
{{ $json['status'] == 'open' }}
{{ $json['count'] > 10 }}
{{ $json['labels'] and 'urgent' in $json['labels'] }}
```

Reach a field with `$json['name']` — **not** `$json.name`. Expression field
access is subscript-only, and a filter written with dots is a *broken* filter,
not a filter that matches nothing (see below). A webhook filter that forgets the
`['body']` wrapper is the same trap: `$json['status']` is simply absent on a
webhook item, so the condition is never true and every delivery is turned away.

A filtered webhook request gets `200 {"filtered": true}`: we received it and
decided it was not interesting, so there is no run to poll for.

A filter can only ever talk about the item in front of it. There are no earlier
steps at ingress, so there is nothing else in scope to reference.

!!! warning "A broken filter lets everything through"
    If the expression itself fails — a typo, a field that isn't there in the
    shape you assumed, dot access instead of `['…']` — the item **starts a run
    anyway** and the error is recorded on the trigger. This is deliberate: your
    events are not ours to quietly discard. A run that should not have started
    is visible and undoable; an event we dropped without telling you is neither.
    Check *Trigger activity* if a filter seems to be doing nothing.

## Trigger activity — health

Every registered trigger reports on itself, on the canvas (a status dot on the
trigger step) and in the step's *Trigger activity* panel.

| Status | Meaning |
|---|---|
| **Working** | The last fire worked. |
| **Skipped** | The last fire was dropped because the workspace was at its run limit or over its budget. |
| **Filtered out** | Something arrived, but nothing matched *Only start when* — so no run started. |
| **Not working** | The last fire failed. The message says why. |
| **Never fired** | Registered and waiting; nothing has come through yet. |
| **Turned off** | The trigger is disabled. |

The panel also shows how many runs the trigger has started, how many events it
filtered out, and — for schedules and polls — when the next check is due.

**Skipped** is the one worth knowing about. A schedule fire dropped by your run
limit or budget has no one to tell: there is no HTTP request to answer with an
error. The health row is the only place it surfaces.

Health is recorded on a best-effort basis and never affects whether a run
happens. If Tamtree cannot write it, the fire still fires.

## Describing what a trigger sends

Manual, webhook and poll triggers take an optional *Fields this trigger sends* —
a JSON Schema describing the data they produce:

```json
{
  "type": "object",
  "properties": {
    "order_id": { "type": "string" },
    "total": { "type": "number" }
  }
}
```

This is a **description, not a rule**. Nothing is rejected for failing to match
it. It exists so the very first step of your flow can offer real fields to pick
from — in **Insert data**, before the trigger has ever run.

Once a trigger has fired for real, Tamtree also remembers the first item it
received (up to 16 KB, with auth headers stripped) and offers those fields too.
What you declare wins over what was observed: a declaration describes every
fire, a sample is one of them.

The **Sub-workflow Trigger**'s *Expected input* is the exception — that one is a
real contract, and a parent flow handing it a non-matching item fails the step.

## Limits

Triggers consume shared capacity, so they carry per-workspace limits:

- A cap on how many **polling triggers** a workspace may register, and a minimum
  check interval.
- Catch-up is capped at one day; jitter at five minutes.
- Every fire passes the workspace's **concurrent-run quota** and **budget
  kill-switch** — a trigger is a way to start runs, never a way around the
  limits on them.
- Trigger checks run on their own queue, so one workspace's busy triggers cannot
  starve another's pipeline work.

Everything a trigger stores is scoped to your workspace: config, health,
samples, and errors. Error messages are sanitized — they never echo an address
or a secret back to the screen.
