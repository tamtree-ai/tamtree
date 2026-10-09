# Collect items and act on them once

Gather items from many runs and handle them together in one run, such as sending one email for a burst of comments instead of one email per comment.

!!! info "Before you start"
    For people who build workflows. You need a workspace you can edit and two workflows: one that receives the items, and one that acts on them. About 15 minutes.

## What it is

A digest holds items until it is time to release them. Two steps make one:

- **Add to Digest** is a step in any [workflow](../../get-started/key-ideas.md). It drops each item it receives into a digest, under a key, and the run carries on straight away.
- **Digest Trigger** starts another workflow. When the digest releases, that workflow runs once with every item collected for the key.

The key groups items. Items with the same key are collected and released together. Items with different keys wait and release on their own. Leave the key empty to put everything in one group.

```mermaid
flowchart LR
    subgraph A["Workflow A: collect"]
        direction LR
        a1["Webhook Trigger"] --> a2["Add to Digest<br/>key: share id"]
    end
    a2 -. "items wait" .-> d[("Digest<br/>comments")]
    d -. "released" .-> b1
    subgraph B["Workflow B: act"]
        direction LR
        b1["Digest Trigger<br/>comments"] --> b2["Send email"]
    end
```

Use a digest when the same event can arrive many times in a short while and you only want to react once. Aggregate does a similar job inside one run. A digest does it across runs.

## When a digest releases

Each key releases at whichever of these comes first:

| Rule | Setting on the Digest Trigger | Default |
|---|---|---|
| No new item has arrived for a while | Release when quiet for (seconds) | 900 (15 minutes) |
| The first item has waited long enough | Wait at most (seconds) | 3600 (1 hour) |
| Enough items are waiting | Release after this many items | 100 |

A new item restarts the quiet period. The longest wait still applies, so a steady stream of items goes out at least once an hour by default.

## Set it up

1. Create the workflow that acts on the items. Start it with a **Digest Trigger**.
2. Give the digest a name in **Digest name**, for example `comments`. Use letters, digits, `-` and `_`. The name must be unique in the workspace.
3. Set the release rule, or keep the defaults. **Wait at most** must be at least the quiet period.
4. Add the steps that act on the items. The trigger's output is one item:

    | Field | What it holds |
    |---|---|
    | `key` | the key the items were collected under |
    | `items` | the collected items, oldest first |
    | `count` | how many items there are |
    | `firstAt`, `lastAt` | when the first and last item arrived |
    | `truncated` | `true` when more items were waiting than **Release after this many items**; the rest go in the next release, straight away |

    For example, `{{ $json['count'] }}` gives the number of comments, and a Split Out on `items` gives one item per comment.

5. Publish the workflow and turn it on. The digest only accepts items while its workflow is on.
6. In the workflow that receives the items, add an **Add to Digest** step.
7. In **Digest**, choose the digest. The list shows the digests of workflows that are turned on.
8. In **Group by**, enter the key, for example `{{ $json['body']['share']['id'] }}`.
9. In **Item to add**, keep `{{ $json }}` to store the whole item, or pick the fields you need. An item can be at most 64 KB.
10. Publish and turn on this workflow too.

!!! tip
    Put the two ends in separate workflows. Every trigger in a workflow runs on every run, so a workflow holding both a Webhook Trigger and a Digest Trigger would run both halves each time.

## Worked example: one email per burst of comments

A client leaves comments on a review link. You want one email after they stop, not one per comment.

- **Workflow A** starts with a Webhook Trigger that receives each comment, then an Add to Digest step with digest `comments` and key `{{ $json['body']['share']['id'] }}`.
- **Workflow B** starts with a Digest Trigger named `comments`, quiet for 900 seconds, wait at most 3600 seconds. Its next step sends one email that lists `items`.

Five comments over three minutes give one email, about 15 minutes after the last comment.

## Check it worked

1. Open the Digest Trigger in the editor of workflow B. Under **Trigger activity**, the digest lists each key that is waiting, how many items it holds, and when it goes.
2. Select **Release now** on a key to release it without waiting, or **Release all now** for every key.
3. The run appears in workflow B's runs, started by the digest. The counts under **Trigger activity** go down.

The Add to Digest step's output also tells you where each item landed: the digest, the key, its position in the queue, and `releaseAt`, when the digest expects to release it.

## Limits

| Limit | Value |
|---|---|
| Size of one item | 64 KB |
| Items in one release | up to 1,000 (the **Release after this many items** setting) |
| Digests in a workspace | 50 |
| Released items kept for | 7 days, then deleted |

## If something goes wrong

**The Add to Digest step fails with "there is no active Digest Trigger named …".** The workflow that starts with that digest is turned off, or the digest was renamed. Turn the workflow on, or choose the digest again.

**Turning a workflow on fails because the name is taken.** Another workflow that is turned on already has a digest with that name. Choose a different name.

**Items are waiting but nothing runs.** Check that workflow B is on and that the workspace has not reached its budget or its limit on runs at the same time. A release that cannot start a run keeps the items and tries again a minute later.

## Turning a workflow off

When you turn off the workflow that starts with a Digest Trigger, the items already waiting are kept. The editor asks first and tells you how many are waiting. They are released by the usual rule when you turn the workflow back on. Deleting the workflow deletes its waiting items.

A run started by a release is an ordinary run, with the usual retries and error workflow. Its items belong to that run, so a later release never sends them again.

## Why it works this way

Each key has its own timer in the workflow engine, and the items themselves are stored in the database. Two runs adding to the same key at the same moment cannot lose an item, and the waiting items can be listed in the editor. The two ends are joined by the digest's name rather than by the trigger itself, because publishing a new version of a workflow recreates its triggers.
