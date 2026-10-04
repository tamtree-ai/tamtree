# Checking for new data

Start a workflow when something new appears at a web address, for a source that cannot call a webhook itself.

!!! info "Before you start"
    For people who build workflows. Read [Triggers](triggers.md) first; it covers *Only start when* and the *Trigger activity* panel, which work the same here. Takes about 10 minutes.

## What it is

A Poll for new data trigger checks a web address on a schedule. Each time, it works out which items are new since the last check and starts a run for them. Use it to watch a feed, a list from another service, or any address that returns JSON.

```mermaid
flowchart LR
    C["Every N minutes:<br/>fetch the address"] --> P["Pick out<br/>the list of items"]
    P --> D{"Seen this<br/>item before?"}
    D -- "yes" --> I["Ignore it"]
    D -- "no" --> R["Start a run<br/>with the new items"]
```

## How it works

1. When you turn the workflow on, the trigger starts checking every *How often to check* minutes.
2. Each check fetches the *Address to check*, picks out the list of items, and compares it with the items it has already seen.
3. New items start a run, either one run for all of them or one run for each, depending on *Start a run*. The new items are the data the first step receives.

## Settings

| Setting | What to enter |
|---|---|
| Address to check | The web address to fetch each time. |
| How often to check | Minutes between checks. Your instance sets a minimum. |
| Where the items are | An [expression](../workflows/expressions.md) that picks out the list, such as `{{ $json['items'] }}`. Leave it empty to treat the whole response as one item; if the response is itself a list, each entry becomes an item. |
| Unique field | The field that identifies an item, so Tamtree knows whether it has seen it before. The default is `id`. Items without it are identified by their whole content. |
| Start a run | *Once for all new items*, or *Once per new item*. |
| Spread the check time | Checks at a random moment up to N seconds after it is due, at most 300. Worth setting on a common interval. |
| Only start when (optional) | A condition each item must meet to start a run, such as `{{ $json['status'] == 'open' }}`. See [Start only for some requests](triggers.md#start-only-for-some-requests). |
| Fields this trigger sends (optional) | A description of the items, so later steps can offer their fields before the first check. Tamtree does not enforce it. |
| Credentials (optional) | A saved API key, username and password, or bearer token, for addresses that need you to sign in. The trigger stores only which [credential](../../get-started/key-ideas.md#credential) to use, never the secret itself. |

In *Where the items are*, read a field with `{{ $json['items'] }}`, not `{{ $json.items }}`.

## The first check starts nothing

The first successful check after you turn the workflow on records everything already at the address as seen, and starts no runs. Only items that appear after that start runs. Turning on a trigger for an address that already lists thousands of rows does not start thousands of runs.

## How it spots new items

The trigger remembers the most recent 5,000 items it has seen, by their unique field. If the address changes faster than that, an item that has dropped out of memory can start a run again. Choose the unique field and how often to check with that in mind.

A single check that returns more than 5,000 items fails, and the error shows on the trigger. Tamtree cannot keep track of a list bigger than its memory, and processing it anyway would run forgotten items again on every later check. Point *Where the items are* at a smaller list instead, such as one page of results, or only the most recent items.

An item that *Only start when* turned away still counts as seen, so it is not checked again. Otherwise every check would look again at every item the condition ever rejected, for as long as it stayed at the address. This means that if you widen the condition later, it will not go back for items it already rejected. Only items that arrive after the change are checked against the new condition.

## Limit on runs per check

With *Once per new item*, one check starts at most 25 runs. If a check finds more new items than that, the extra items all go into the 25th run, so a sudden burst cannot start an unlimited number of runs.

## When a check fails

When a check fails, for example because the address cannot be reached, the credentials are wrong or the response is too big, Tamtree tries again a few times and then shows the error on the trigger. A failed check never holds up other triggers, other workspaces or the app. The next check tries again as normal. Error messages never show the address or any secret.

## Limits and safety

- Each workspace has a maximum number of Poll for new data triggers and a shortest allowed time between checks, so one busy trigger cannot crowd out others.
- Responses above the size limit are rejected.
- Tamtree applies the same rules about which addresses it may reach as it does for every other outgoing request.

## Next

- [Triggers](triggers.md) covers the other ways to start a workflow.
- [Data between steps](../workflows/data-between-steps.md) shows how to work with the items a check produces.
