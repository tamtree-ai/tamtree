# Triggers

Choose how a workflow starts, keep a public webhook safe, and check that a trigger is working.

!!! info "Before you start"
    For people who build workflows. You should know how to [publish and turn on](../workflows/editor-basics.md#publish-and-turn-it-on) a workflow. Takes about 20 minutes.

## What it is

A [trigger](../../get-started/key-ideas.md#trigger) is the first step of every workflow. Each workflow has exactly one. The trigger decides when runs start and what data the first step receives.

| Trigger | Starts a run when | Good to know |
|---|---|---|
| Manual Trigger | you click Run, or start it from the command line or the API | The default for a new workflow. It has nothing to turn on. |
| Webhook Trigger | another system sends a web request to `/webhook/<path>` | Anyone with the address can start it until you turn on [Verify sender](#check-who-is-calling-a-webhook). [Replying to a webhook](webhook-replies.md) covers what the caller gets back. |
| Schedule Trigger | a time you set comes round. You write it as a *Cron expression*, such as `0 9 * * 1` for 9:00 every Monday, in the *Time zone* you pick (UTC unless you change it). | See [Schedule settings](#schedule-settings). |
| Poll for new data | a web address you name has something new | [Checking for new data](polling.md) explains how it spots new items. |
| Sub-workflow Trigger | another workflow runs this one as a step | It checks the incoming data against *Expected input*; see [Describing what a trigger sends](#describing-what-a-trigger-sends). |
| Chat / Crew | a message arrives in a conversation | Crews only. |

A trigger only starts runs once the workflow is published and turned on (**Active**). Adding a trigger step to the canvas does not turn it on. Turning the workflow off turns its triggers off: a webhook address stops answering, and a schedule stops firing.

```mermaid
flowchart LR
    E["Request, schedule<br/>or new data"] --> T["Trigger"]
    T --> F{"Only start when<br/>(optional)"}
    F -- "matches" --> L{"Run limit<br/>and budget"}
    F -- "no match" --> X["No run<br/>(Filtered out)"]
    L -- "room" --> R["Run starts"]
    L -- "full" --> S["No run<br/>(Skipped)"]
```

## Schedule settings

A Schedule Trigger has three settings for real-world problems. The defaults are the safe choice; change them only when you mean to.

| Setting | Default | What it does |
|---|---|---|
| If the previous run is still going | *Skip if the previous run is still going* | *Skip* drops the new start. *Queue one and run it after* keeps one waiting. *Run anyway, in parallel* starts it alongside the one still running. |
| Catch up on missed schedules (minutes) | `0` (off) | If Tamtree was down, runs the starts it missed in the last N minutes once it is back. The most is 1440 (one day). |
| Spread the start time (seconds) | `0` (exactly on time) | Starts each run at a random moment up to N seconds late. The most is 300. |

*Run anyway, in parallel* does not raise your workspace's limit on runs at the same time. It only turns off the schedule's own check for overlap. A start over the workspace limit is still skipped.

Set *Spread the start time* on common schedules. Every workspace with `0 * * * *` starts at exactly the top of the hour; a spread of 60 to 120 seconds evens out that rush, and nobody would notice the difference in timing.

Poll for new data has one of these settings, *Spread the check time*. It always skips a check that would overlap the one before, so it never fetches the same thing twice. It needs no catch-up either: it remembers which items it has already seen, so a missed check loses nothing and the next check picks up whatever is new.

## Check who is calling a webhook

A webhook address is public. Until you turn on **Verify sender**, anyone who knows the address can start your workflow. That is why a new Webhook Trigger gets a random path such as `hook-` followed by 16 characters. You can rename it, but keep it hard to guess.

**Verify sender** checks every request against a *Webhook signing secret* [credential](../../get-started/key-ideas.md#credential) that you attach to the trigger:

1. Change **Verify sender** from *No check (the URL is the secret)* to how the sender proves itself: *Signed (X-Tamtree-Signature, HMAC-SHA256)* or *Secret header (X-Tamtree-Secret)*. The trigger then shows a *Webhook signing secret* box.
2. Create a *Webhook signing secret* credential and attach it in that box.
3. Give the same secret to whoever runs the sending system.

Tamtree checks the request before doing anything else. A request that fails gets the answer `401`, starts no run, and is not kept as a sample. You cannot turn the workflow on while **Verify sender** is on and no secret is attached.

Use **Signed** when the sender can sign requests. It also refuses any request more than five minutes old, so someone who copies a request cannot send it again later. Use **Secret header** for senders that can add a header but cannot sign. It does not protect against a copied request being sent again.

??? note "For the developer of the sending system"
    | Mode | The sender sends |
    |---|---|
    | Signed (`hmac_sha256`) | `X-Tamtree-Timestamp: <unix seconds>` and `X-Tamtree-Signature: sha256=<hex HMAC-SHA256 of "<timestamp>." + raw body>`. This is the same method Tamtree uses to sign its own [callbacks](../../developer-guide/connect/api.md#being-told-when-a-run-finishes-callbacks), so one library can sign both ways. |
    | Secret header (`shared_secret`) | `X-Tamtree-Secret: <the secret>` |

A request body can be at most 5 MB. The operator can change this with `TAMTREE_WEBHOOK_MAX_BODY_BYTES`. A larger body gets the answer `413`.

## Start only for some requests

Webhook Trigger and Poll for new data have an optional *Only start when* setting. It is an [expression](../workflows/expressions.md) that Tamtree checks against each incoming item before any run exists. An item that does not match costs nothing: no run, no history, no spend.

The data you check has a different shape for each trigger. For a webhook, `$json` is the whole request, so the fields the sender posted sit under `body`, and there are also `headers` and `query`:

```
{{ $json['body']['status'] == 'open' }}
{{ $json['body']['type'] == 'invoice.paid' }}
{{ $json['headers']['x-event'] == 'push' }}
```

For a poll, `$json` is one item from the feed, so its fields are at the top:

```
{{ $json['status'] == 'open' }}
{{ $json['count'] > 10 }}
{{ $json['labels'] and 'urgent' in $json['labels'] }}
```

Read fields with `$json['name']`, never `$json.name`. The dotted form is an error, and an error lets everything through (see the warning below). On a webhook, also remember the `['body']` part: `$json['status']` does not exist on a webhook item, so the condition is never true and every request is turned away.

A webhook request that does not match gets `200 {"filtered": true}`, which means it arrived and was not wanted, so there is no run to look up.

A filter can only look at the item in front of it. No other steps have run yet, so there is nothing else to read.

!!! warning "A broken filter lets everything through"
    If the expression itself fails, because of a typo, a field that is not where you expected, or `.name` instead of `['name']`, the item starts a run anyway, and the error shows on the trigger. Tamtree does this on purpose: you can see and undo a run that should not have started, but you could never find out about an event that was dropped. If a filter seems to do nothing, check *Trigger activity*.

## Check that a trigger is working

Every trigger that is turned on reports how it is doing: as a coloured dot on the trigger step, and in the step's *Trigger activity* panel.

| Status | Meaning |
|---|---|
| Working | The last start worked. |
| Skipped | The last start was dropped because the workspace was at its run limit or over its budget. |
| Filtered out | Something arrived, but it did not match *Only start when*, so no run started. |
| Not working | The last start failed. The message says why. |
| Never fired | Turned on and waiting; nothing has arrived yet. |
| Not run | The trigger has not been run. |
| Turned off | The trigger is off. |

The panel only appears once the workflow is turned on. It also shows *Runs started*, *Filtered out* (how many items it turned away) and, for schedules and polls, *Next check*.

Watch for *Skipped*. When a schedule start is dropped because of a run limit or budget, there is no web request to answer with an error, so this status is the only place you will see it.

Recording this status never affects whether a run happens. If Tamtree cannot record it, the trigger still fires.

## Describing what a trigger sends

Manual, webhook and poll triggers have an optional setting that describes their data. On the Manual Trigger it is called *Fields it sends to later steps*. It describes the data the trigger produces, written as JSON Schema:

```json
{
  "type": "object",
  "properties": {
    "order_id": { "type": "string" },
    "total": { "type": "number" }
  }
}
```

This is a description, not a rule, and Tamtree never rejects data for not matching it. It lets the steps after the trigger offer real field names in **Insert data** before the trigger has ever run.

After a trigger fires for real, Tamtree also keeps the first item it received (up to 16 KB, without sign-in headers) and offers those fields too. If the description and the sample disagree, the description wins, because it describes every start and the sample is only one.

The Sub-workflow Trigger's *Expected input* is the exception. It is a real rule: a workflow that sends it data that does not match fails at that step.

## Limits

Triggers share the server's capacity, so each workspace has limits:

- a maximum number of Poll for new data triggers, and a shortest allowed time between checks;
- catch-up of at most one day, and a spread of at most five minutes;
- every start counts against the workspace's limit on runs at the same time and its [budget](../../get-started/key-ideas.md#budget). A trigger starts runs within those limits, never around them.

Trigger checks have their own queue, so one workspace's busy triggers cannot slow down another workspace's runs.

Everything a trigger stores (its settings, status, sample and errors) belongs to your workspace. Error messages never show an address or a secret.

## Next

- [Checking for new data](polling.md) covers Poll for new data in detail.
- [Replying to a webhook](webhook-replies.md) covers what a webhook caller gets back.
