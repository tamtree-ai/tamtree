# Expressions in depth

Look up every name an expression can read, how environment variables reach expressions, and what the expression language does not allow.

!!! info "Before you start"
    For developers and anyone who writes long expressions. Read [Using values from earlier steps](../../user-guide/workflows/expressions.md) first; it covers the basics and the `["key"]` rule. Takes about 10 minutes.

## How expressions are checked

Expressions look like Python, but they are not Python. Tamtree parses each one against an allowlist and rejects any form the allowlist does not name. There is no `eval`, no import, no attribute access into arbitrary objects, and no way to reach the server running Tamtree. Expressions resolve before a step's code runs, so a step you write receives its settings with every `{{ }}` already replaced; see [Writing nodes and tools](../add-capabilities/nodes-and-tools.md).

## Every built-in name

| Name | What it holds |
|---|---|
| `$json` | the current item's data |
| `$binary` | references to the current item's attached files |
| `$item` | the current item, with `.json` and `.binary` |
| `$node("Name")` | an earlier step's output, by its display name: `.json` (first item) or `.items` |
| `$node("Name", "port")` | one named output of a step that has several, such as an If's `true` or `false`, or a Switch's `"0"`, `"1"` and so on |
| `$vars` | workflow variables set earlier in the run |
| `$params` | this step's own settings, after their expressions resolved |
| `$workflow` | `.id`, `.name` |
| `$execution` | `.id`, and `.resume_url` (see below) |
| `$now`, `$today` | the moment the run reached this step |
| `$env("KEY")` | an environment variable on the allowlist (see below) |

[Expression scope](../../reference/expression-scope.md) is generated from the evaluator itself and lists every function, every allowed method and every allowed piece of syntax.

## `$execution.resume_url`

`.resume_url` is the address that resumes a Wait step set to *Until a webhook is called*, the next such Wait after this step. When a workflow has more than one, use `.resume_url_for("wait step")` with the Wait step's name.

!!! warning "The URL is the only key"
    Whoever holds the URL can resume that Wait once, with any body. Tamtree keeps it in the step's output, so anyone who can read the run can see it. Send it only to the party that should answer.

## `$env`: environment variables

`$env("KEY")` reads only keys listed in `TAMTREE_EXPR_ENV_ALLOWLIST`, which the operator sets. A key on the list that has no value gives `None`. Any other key is an error. Workspace users write expressions, and the server's environment holds secrets, so nothing reaches an expression unless the operator names it.

## What the language does not allow

- List, dict, set and tuple comprehensions, lambdas, f-strings, and literal lists, dicts, sets and tuples. Tamtree rejects each by name with a plain error that says which form you used. Build collections with `list()`, `dict()` and `sorted()`.
- Dotted access into item data. `$json.status` fails; use `$json["status"]`. Dots work only on the typed names that have members, such as `$workflow.name` and `$execution.id`.
- Expressions in timing settings. A step's timing settings, such as a Wait's *Seconds* and *Until*, are read as typed, so a wait cannot be computed from an earlier step's output.

## Next

- [Expression scope](../../reference/expression-scope.md) is the complete, generated reference.
- [Writing nodes and tools](../add-capabilities/nodes-and-tools.md) shows how a step you write receives its resolved settings.
