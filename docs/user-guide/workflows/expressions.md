# Using values from earlier steps

Fill a step's settings with data from the item it is working on, or from the steps before it, by writing an expression in double curly brackets.

!!! info "Before you start"
    For anyone editing a step's settings. You should know what an [item](../../get-started/key-ideas.md#item) is; [Data between steps](data-between-steps.md) explains it. Takes about 15 minutes.

## What it is

Any step setting can hold a `{{ }}` expression instead of a fixed value. Just before the step runs, Tamtree works the expression out once for each item, using the data flowing through the workflow.

```
{{ $json["customer"]["email"] }}
{{ $node("Fetch orders").json["total"] > 100 }}
Order {{ $json["id"] }} for {{ $json["name"] }}
```

The first line reads the `email` field inside `customer` on the current item. The second checks whether the `total` from the step named *Fetch orders* is over 100. The third builds a sentence from two fields.

Expressions look like Python, but they are a small, safe language of their own. Tamtree accepts only the forms it knows and rejects anything else.

## Use `["key"]`, never `.key`

Read a field on an item with square brackets and quotes:

```
{{ $json["status"] }}      ✅
{{ $json.status }}         ❌ not supported
```

The dotted form looks right but fails when the workflow runs. If a step produces empty values where you expected data, check this first.

A few built-in names do use dots, because they are not item data: `{{ $workflow.name }}`, `{{ $execution.id }}` and `{{ $item.json }}`.

## What kind of value you get

If a setting holds exactly one `{{ }}` and nothing else, the result keeps its own type:

| Setting value | Result |
|---|---|
| `{{ $json["items"] }}` | the list itself |
| `{{ $json["count"] }}` | a number |
| `{{ $json["active"] }}` | true or false |
| `Order {{ $json["id"] }}` | text |

Any text around the brackets, even a single space, turns the whole result into text. This matters when a setting expects a list or a number.

If a field does not exist, the expression gives an empty value (`None`) instead of failing. Inside text, an empty value prints as nothing, so a customer never sees the word `None` in a message.

If you type `{{` without a closing `}}`, Tamtree leaves the text exactly as you typed it.

## What you can read

| Name | What it holds |
|---|---|
| `$json` | the data on the current item |
| `$node("Name")` | the output of an earlier step, by the name shown on its box: `.json` for its first item, `.items` for all of them |
| `$node("Name", "true")` | one branch of a step that has several, such as an If step's `true` or `false` |
| `$vars` | workflow variables set earlier in the run |
| `$now`, `$today` | the moment the run reached this step |
| `$workflow` | the workflow's `.id` and `.name` |

`$vars` lasts for one run only. To keep data from one run for a later one, see [Collect items and act on them once](digest.md).

[Expressions in depth](../../developer-guide/build-in-code/expressions.md) lists the rest, and [Expression scope](../../reference/expression-scope.md) lists every function you can call.

## Examples

```
# True when the status is "open", for an If step
{{ $json["status"] == "open" }}

# A sentence built from two steps
{{ $node("Customer").json["name"] }} ordered {{ $json["count"] }} items

# Use the nickname, or the name if there is no nickname
{{ $json["nickname"] or $json["name"] }}

# A list in order
{{ sorted($json["scores"]) }}

# How many entries a list has, as a number
{{ len($json["items"]) }}

# One more than a variable
{{ $vars["attempt"] + 1 }}
```

## If something goes wrong

If a value comes out empty, check that you used `["key"]` and not `.key`, and that the field name matches exactly.

If `$node("Name")` fails, check the name. It is the name shown on the step's box, not its id, and it only reaches steps that come before this one.

If `$node("Check")` fails with a list of names, the step has branches, so name the one you want: `$node("Check", "true")`. A branch that exists but received no items is empty, which is not an error. An empty branch is often the answer to "why did nothing arrive?".

If a Wait step ignores your expression, that is expected. The Wait step's *Seconds* and *Until* settings take the value exactly as typed.

If an expression gets long, a [Split Out, Aggregate or Sort step](data-between-steps.md) usually does the job more simply.

## Next

- [Expressions in depth](../../developer-guide/build-in-code/expressions.md) covers every built-in name, environment variables and the language's limits.
- [Data between steps](data-between-steps.md) shows how to change the shape of your items.
