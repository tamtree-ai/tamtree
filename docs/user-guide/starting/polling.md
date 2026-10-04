# Polling triggers

A **Poll for new data** trigger checks an HTTP endpoint on a schedule, works out
which items are new since the last check, and starts one run for them. Use it to
watch a feed, an API list endpoint, or any URL that returns JSON when the source
can't call a webhook itself.

This page covers what is specific to polling. For the trigger catalog, ingress
filters, and the *Trigger activity* health panel, see [Triggers](triggers.md).

## How it works

1. On activation, the trigger registers a schedule that fires every
   *How often to check* minutes.
2. Each fire fetches the *Address to check*, selects the item list, and compares
   it against what it has already seen.
3. Genuinely new items start a run — either **one run for all new items**
   (batch) or **one run per item** — with the items as the flow's trigger input.

## Configuration

| Field | Meaning |
|---|---|
| **Address to check** | The HTTP address fetched on each check. |
| **How often to check** | Minutes between checks (subject to an instance minimum). |
| **Where the items are** | An expression selecting the list of items, e.g. `{{ $json['items'] }}`. Leave empty to treat the whole response as one item; a top-level list becomes its elements. |
| **Unique field** | The field on each item identifying "already seen" (default `id`). Items without it are keyed by a hash of their content. |
| **Start a run** | *Once for all new items* (batch) or *Once per new item*. |
| **Spread the check time** | Run each check at a random moment up to N seconds after it is due (max 300). Worth setting on a popular interval. |
| **Only start when** (optional) | A condition each item must meet to start a run, e.g. `{{ $json['status'] == 'open' }}`. See [ingress filters](triggers.md#only-start-when-ingress-filters). |
| **Fields this trigger sends** (optional) | A JSON Schema describing the items, so later steps can offer their fields before the first check. Not enforced. |
| **Credentials** (optional) | HTTP auth resolved from the credential store — API key, basic auth, or bearer token. Only credential *references* are stored on the trigger, never secrets. |

!!! note "Expression field access is subscript-only"
    In *Where the items are*, reach a field with `{{ $json['items'] }}`, not
    `{{ $json.items }}`.

## First activation — no historical backfill

The **first** successful check *baselines* the feed: it records everything
currently there as already seen and starts **nothing**. Only items that appear
**after** activation start runs. Activating a trigger over an endpoint that
already lists thousands of rows will not start thousands of runs.

## Deduplication

The trigger remembers the newest **5,000** item keys. A feed that turns over
faster than that window may re-run an item it had forgotten — size the *Unique
field* and check interval accordingly. There is no cursor/high-water mark for
generic polling; dedupe is by remembered keys.

A single check that returns **more than 5,000 items** fails with an error
recorded on the trigger: a response larger than the dedupe window cannot be
tracked reliably, and processing it anyway would re-run forgotten items on
every later check. Point *Where the items are* at a smaller (e.g. paginated
or most-recent) listing instead.

An item dropped by *Only start when* still counts as **seen**. It has been
looked at and decided about, so it is not looked at again — otherwise every
later check would re-examine every item the filter had ever rejected, for as
long as they stayed in the feed. A consequence worth knowing: widening a filter
does not reach back for items it previously rejected. Only items that arrive
after the change are judged by the new condition.

## Per-item mode limits

*Once per new item* starts at most **25 runs per check**; if a single check
finds more, the overflow is folded into the 25th run so a burst never starts an
unbounded number of runs.

## When a check fails

A failed check (unreachable address, bad credentials, oversized response) is
retried a few times and then **recorded on the trigger** — it never blocks other
triggers, other workspaces, or the studio. The next interval tries again. Error
messages are sanitized and never echo the address or any secret.

## Limits and safety

- Each workspace has a cap on how many polling triggers it may run and a minimum
  check interval, so one busy trigger can't starve others.
- Responses over the configured size cap are rejected.
- Addresses are fetched through the same SSRF/egress policy as every other
  outbound request.
