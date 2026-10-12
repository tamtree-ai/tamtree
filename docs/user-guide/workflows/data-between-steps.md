# Data between steps

Learn how data moves from one step to the next in a pipeline, and use the Split Out, Aggregate and Sort steps to change its shape.

!!! info "Before you start"
    For people who build pipelines in the app. You should know what a [step](../../get-started/key-ideas.md#step) is; [Your first workflow](../../get-started/first-workflow.md) shows one. Takes about 15 minutes.

## What it is

Data moves through a pipeline as [items](../../get-started/key-ideas.md#item). Each step receives a list of items and passes a list of items on. A step that does something per record, such as sending a Slack message, does it once for each item it receives.

Most of the work of building a pipeline is getting this shape right. One item that holds a list of 50 rows is different from 50 items. The first runs the next step once; the second runs it 50 times. Each step expects one shape or the other.

```mermaid
flowchart LR
    A["1 item<br/>{ results: [a, b, c] }"] -- "Split Out" --> B["3 items<br/>a · b · c"]
    B -- "Sort" --> C["3 items<br/>in a new order"]
    C -- "Aggregate" --> D["1 item<br/>{ items: [c, a, b] }"]
```

Three steps change the shape. None of them calls another service.

| Step | What it does |
|---|---|
| Split Out | Turns a list inside one item into one item per entry. |
| Aggregate | Turns many items into one item, or into one item per group. |
| Sort | Puts items in order by one or more fields. |

## Split Out: one list becomes many items

An HTTP Request step that gets back `{"results": [...], "page": 3}` produces one item. Point Split Out at `results` and the next step receives one item per result, so it runs once per row: one Slack message per order, or one new row per record.

| Setting | What to enter |
|---|---|
| Field to split out | The path to the list inside the item, such as `results` or `data.rows`. |
| Include other fields | Whether the item's other fields are copied onto every new item. If a field has the same name in both, the entry's own value wins. |
| Store element under | Leave it blank to make each entry the new item, when the entries are objects. An entry that is plain text or a number always needs a name; if you leave this blank it is stored under `value`. |

What happens in the unusual cases:

- If the path does not exist in an item, Split Out skips that item and the run carries on. A missing field is not an error, the same as in [expressions](expressions.md).
- If the path points at something that is not a list, the step fails. What happens next depends on the step's *When it fails anyway* setting, under *Error handling & retries*: *Stop the run*, *Carry on to the next step*, or *Send it down the error output*.
- An empty list produces no items. When a step produces no items, the steps after it do not run. Every step works this way.

Each new item keeps the files attached to the item it came from.

## Aggregate: many items become one

Aggregate does the opposite of Split Out. It has two modes.

All items into one puts everything into a single item. The original items are collected in a list under the *Collected items field*, which is `items` unless you change it. If no items arrive, Aggregate still produces one item holding an empty list, so a later step such as "post the summary" still runs and can report zero.

One item per group produces one item for each different value of the *Group by* field. Groups come out in the order their first item arrived; Aggregate never sorts them, so put a Sort step in front if you want an order. The group's value is stored under the last part of the path: grouping by `user.email` stores it under `email`. Items where the path does not exist form one group under `null`.

Aggregate works on the items of one run. To collect items from many runs and act on them once, use a [digest](digest.md).

Both modes can also work out totals. Each total has a name, a field and an operation:

```json
{
  "total":    {"field": "amount", "op": "sum"},
  "largest":  {"field": "amount", "op": "max"},
  "how_many": {"field": "id",     "op": "count"}
}
```

| Operation | Result |
|---|---|
| `sum`, `avg`, `min`, `max` | Uses only number values, and gives `null` when there are none. |
| `count` | The number of items where the field exists and is not `null`. |
| `first`, `last` | The field's value on the first or last item in the group, in arrival order. |

!!! warning "Aggregate drops attached files"
    Aggregate does not carry files attached to the items. When many items each have files, there is no safe rule for which file wins a name clash, so Aggregate keeps none. Save any files you need before this step.

### Remove duplicates

Set *Group by* to the field that identifies a duplicate, and turn *Include the collected items* off. You get one item per distinct value, holding the value and any totals you added.

## Sort: put items in order

*Sort by* takes a list of fields. Tamtree sorts by the first field, then by the second where the first is equal, and so on:

```json
[{"field": "region", "order": "asc"}, {"field": "amount", "order": "desc"}]
```

Items that are equal on every field stay in the order they arrived. An empty list passes the items through unchanged.

A field that holds different kinds of value never makes the run fail. Sort orders the kinds first: missing or `null`, then true and false, then numbers, then text, then anything else. It compares values only with others of the same kind, so a column of numbers with one stray `null` still sorts.

## Waiting until a set time

The Wait step pauses a run. It has two modes: *For a duration*, in seconds, and *Until a moment*, a date and time such as `2026-08-01T09:00:00Z`. A time with no time zone is read as UTC, and a time already in the past does not wait at all. In both modes the run survives a full restart and carries on at the right time.

!!! warning "A Wait cannot use data from earlier steps"
    Tamtree reads *Seconds* and *Until* exactly as you typed them. `{{ }}` [expressions](expressions.md) do not work in these two settings, so a wait cannot be worked out from an earlier step's output.

## Try it with an example

The Tamtree source code includes `examples/data-shaping.flow.json`. It is a pipeline in which a Set Fields step produces one item holding five orders, followed by Split Out, Sort and Aggregate. `examples/data-shaping.golden.json` shows exactly what it produces.

## Next

- [Using values from earlier steps](expressions.md) explains `{{ }}` expressions.
- [Expression scope](../../reference/expression-scope.md) lists everything an expression can read and call.
- [Node types](../../reference/node-types.md) lists every setting of Split Out, Aggregate, Sort and every other step.
