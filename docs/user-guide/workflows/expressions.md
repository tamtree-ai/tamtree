# Expressions

*For: Builders, and anyone editing a step's parameters · Assumes: you know what
an item is — see [Shaping data between steps](data-between-steps.md).*

## What it is

Any step parameter can hold a `{{ }}` expression instead of a fixed value. The
expression is evaluated per item, just before the step runs, against the data
flowing through the flow.

```
{{ $json["customer"]["email"] }}
{{ $node("Fetch orders").json["total"] > 100 }}
Order {{ $json["id"] }} for {{ $json["name"] }}
```

It is **not Python**, even though it looks like it. Expressions are parsed with
an allowlist: a construct that is not explicitly permitted is rejected rather
than interpreted. There is no `eval`, no imports, no attribute access into
arbitrary objects, and no way to reach the host.

## The one rule that trips everyone up

**Reach into an item with `["key"]`, not `.key`.**

```
{{ $json["status"] }}      ✅
{{ $json.status }}         ❌ not supported
```

The dotted form has never worked. It is easy to write, it looks right, and it
fails at run time — so if a flow is producing empty values where you expected
data, check this first.

Dotted access *is* how you reach the few typed namespaces that expose named
members: `{{ $workflow.name }}`, `{{ $execution.id }}`, `{{ $item.json }}`.
The rule is about item data, which is a plain mapping.

## Types, and how a value comes out

A parameter that is **exactly one** `{{ }}` keeps the expression's native type:

| Parameter value | Result |
|---|---|
| `{{ $json["items"] }}` | the list itself |
| `{{ $json["count"] }}` | a number |
| `{{ $json["active"] }}` | a boolean |
| `Order {{ $json["id"] }}` | a **string** — surrounding text stringifies everything |

That distinction matters when a parameter expects a list or a number. Wrapping
an expression in even one space of surrounding text turns it into a string.

Two more behaviours worth knowing:

- **Missing is forgiving.** Subscripting a key that is not there yields `None`
  rather than raising, and `None` renders as an empty string inside interpolated
  text — printing `None` into a customer-facing message would be worse than
  printing nothing.
- **An unmatched `{{` stays literal.** If there is no closing `}}`, the text is
  left exactly as typed rather than being treated as a broken expression.

## What you can reach

| Namespace | What it holds |
|---|---|
| `$json` | the current item's payload |
| `$binary` | the current item's binary references |
| `$item` | the current item — `.json`, `.binary` |
| `$node("Name")` | an upstream node's output — `.json` (first item) or `.items` |
| `$node("Name", "port")` | one named output of a step that has several — an If's `true`/`false`, a Switch's `"0"`, `"1"`… |
| `$vars` | workflow variables set earlier in the run |
| `$params` | this node's own resolved parameters |
| `$workflow` | `.id`, `.name` |
| `$execution` | `.id`; `.resume_url` — the URL that resumes the Wait ("Until a webhook is called") after this step, or `.resume_url_for("wait step")` when there is more than one. The URL is the only key: whoever holds it can resume that Wait once, with any body. It is kept in the step's output, so anyone who can read this run can see it. Send it only to the party that should answer |
| `$now`, `$today` | the instant the run reached this node |
| `$env("KEY")` | an allowlisted environment variable |

The exhaustive list — every function, every allowed method, every permitted
syntax construct — is generated from the evaluator itself:
**[Expression scope](../../reference/expression-scope.md)**.

## Worked examples

```
# Branch on a field
{{ $json["status"] == "open" }}

# Build a message from two upstream steps
{{ $node("Customer").json["name"] }} ordered {{ $json["count"] }} items

# Default a missing value
{{ $json["nickname"] or $json["name"] }}

# Reshape a list
{{ sorted($json["scores"]) }}

# A count, as a number rather than a string
{{ len($json["items"]) }}

# Carry state between steps
{{ $vars["attempt"] + 1 }}
```

## Gotchas

- **No comprehensions, no lambdas, no f-strings, no literals for
  list/dict/set/tuple.** These are rejected by name with a plain-language error
  rather than a parse failure, so the message tells you which construct you
  used. Build collections with `list()`, `dict()` and `sorted()` instead.
- **`$env` is doubly gated.** `$env("KEY")` reads only keys named in
  `TAMTREE_EXPR_ENV_ALLOWLIST`; an allowlisted-but-unset key resolves to `None`,
  and anything else is an error. This is deliberate — expressions are authored
  by workspace users, and the process environment holds secrets.
- **Not every field resolves expressions.** A step's timing parameters are read
  from what you typed, not from the items flowing through it — a Wait computed
  from an upstream value is not expressible today. See
  [Shaping data between steps](data-between-steps.md).
- **`$node("Name")` uses the node's display name**, not its id, and it only sees
  nodes upstream of the current one.
- **A step with branches needs the branch named.** `$node("Check")` on a step
  whose outputs are `true` and `false` is an error listing them, rather than
  resolving to nothing — say `$node("Check", "true")`. A branch that exists and
  received no items is simply empty, which is not an error: that is the answer
  to "why did nothing arrive?".

## See also

- **[Expression scope](../../reference/expression-scope.md)** — the generated,
  exhaustive reference.
- **[Shaping data between steps](data-between-steps.md)** — Split Out, Aggregate and
  Sort, which are usually the right answer when an expression is getting long.
- **[Authoring nodes & tools](../../developer-guide/add-capabilities/nodes-and-tools.md)** — expressions resolve
  *before* your node sees its params.
