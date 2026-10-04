# Shaping data between steps

A pipeline moves **items**: every step receives a list of them and emits a list
of them. Most of the work of building a flow is getting the shape right — one
item holding an array of 50 rows is a different thing from 50 items, and each
step expects one or the other.

Three steps do that conversion, and none of them calls out to anything:

| Step | What it does |
|---|---|
| **Split Out** | One item's list field becomes one item per element. |
| **Aggregate** | Many items become one — or one per group. |
| **Sort** | Reorders items by one or more fields. |

## Split Out — an array becomes items

An **HTTP Request** answering `{"results": [...], "page": 3}` is a single item.
Point Split Out at `results` and the next step sees one item per result, so it
runs once per row: one Slack message per order, one row appended per record.

| Field | Meaning |
|---|---|
| **Field to split out** | Dot path into the item, e.g. `results` or `data.rows`. |
| **Include other fields** | Whether the item's remaining fields ride along on every emitted item. The element's own fields win a clash. |
| **Store element under** | Leave blank to let an object element *become* the emitted item. A non-object element (a string, a number) always needs a name; blank defaults it to `value`. |

Three behaviours worth knowing:

- An item where the path **does not resolve is skipped** — it emits nothing for
  that item, and the run carries on. This matches how expressions read a missing
  key: absent is not an error.
- A path that resolves to something that **is not a list** fails the step. The
  step's own *On error* setting (stop / continue / error output) decides what
  happens next; there is no second error policy here.
- An **empty list** emits nothing. A step that emits nothing on `main` prunes
  everything downstream of it, which is the existing behaviour of every step.

Attachments are carried: each emitted item keeps the source item's files.

## Aggregate — items become one item

The inverse. It has two modes.

**All items into one** collapses everything into a single item, with the
collected payloads under *Collected items field* (`items` by default). Zero
input items still emit **one** item holding an empty list — an aggregate of
nothing is an empty aggregate, so a downstream "post the summary" step still
runs and reports zero.

**One item per group** emits one item per distinct value of *Group by*, in
**first-seen order** (never sorted — put a Sort in front if you want an order).
The group value lands under the last segment of the path, so grouping by
`user.email` keys the output on `email`. Items whose path does not resolve group
together under `null`.

Either mode can compute **aggregations**:

```json
{
  "total":    {"field": "amount", "op": "sum"},
  "largest":  {"field": "amount", "op": "max"},
  "how_many": {"field": "id",     "op": "count"}
}
```

`sum`, `avg`, `min` and `max` skip values that are not numbers and yield `null`
over an empty set; `count` counts the items whose path resolves to something
that is not `null`; `first` and `last` take the value in group order.

!!! note "Attachments stop here"
    Aggregate does **not** carry binary attachments. Many items' files cannot be
    merged onto one item without a rule for which name wins, and guessing one
    would lose files quietly. Save what you need before aggregating.

### Recipe: deduplicate items

Group by the field that identifies a duplicate and turn *Include the collected
items* **off**. The output is one item per distinct value, carrying just the key
and any aggregations — the summary-table shape, and the dedupe both.

## Sort — put items in order

*Sort by* takes a list of keys, applied left to right:

```json
[{"field": "region", "order": "asc"}, {"field": "amount", "order": "desc"}]
```

The sort is **stable**: items that tie on every key keep the order they arrived
in. An empty list passes items straight through.

Mixed types never fail the run. Values order by kind first — nothing (missing or
`null`), then true/false, then numbers, then text, then anything else — and only
compare within their own kind. A numeric column with one stray `null` sorts; it
does not take the run down.

## Waiting until a moment

The **Wait** step has two shapes: *For a duration* (seconds) and *Until a
moment* — an ISO-8601 timestamp such as `2026-08-01T09:00:00Z`. A value with no
zone is read as UTC, and a moment already past does not wait at all. Both are
durable: the run survives a restart of everything and resumes on time.

!!! warning "A Wait cannot depend on upstream data"
    Both *Seconds* and *Until* are read from what you typed into the step, not
    from the items flowing through it — `{{ }}` expressions do not resolve
    there. A delay computed from an earlier step's output is not expressible
    today.

## A worked example

`examples/data-shaping.flow.json` in the repository runs the whole chain — a
Set Fields step emitting one item with five orders, then Split Out → Sort →
Aggregate — and `examples/data-shaping.golden.json` is exactly what it produces.

## Reference

- **[Expressions](expressions.md)** — the guide to `{{ }}`: types, the
  `["key"]` rule, and what each `$` namespace holds.
- **[Expression scope](../../reference/expression-scope.md)** — exactly what a `{{ }}`
  expression can see and call, generated from the evaluator's own allowlists.
- **[Node types](../../reference/node-types.md)** — every parameter on Split Out,
  Aggregate, Sort and the rest, generated from their manifests.
