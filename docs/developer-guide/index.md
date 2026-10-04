# Developer guide

Build on Tamtree with code: call it from your own service, script it from a terminal, keep a workspace in Git, write workflows in Python, add new steps and tools, and package what you build for others.

!!! info "Before you start"
    For developers building on top of Tamtree. To use Tamtree in the app without code, see the [User guide](../user-guide/index.md). To change Tamtree itself, see [Contributing](../contributing/index.md). Takes about 5 minutes to read.

## Ways in

| You want to | Use | Read |
|---|---|---|
| Call Tamtree from your own service | the `/v1` REST and SSE API, or a generated client | [API](connect/api.md), [Client SDKs](connect/client-sdks.md) |
| Script Tamtree from a terminal or CI | the `tamtree` command | [Using the CLI](connect/cli.md) |
| Keep a workspace in Git and review changes as diffs | `pull`, `push` and `diff` | [Config as code](connect/config-as-code.md) |
| Write workflows in Python instead of the editor | the authoring SDK | [Code-first flows and crews](build-in-code/code-first.md) |
| Give Tamtree a capability it does not have | a step, a tool or an MCP server | [Writing nodes and tools](add-capabilities/nodes-and-tools.md), [Custom tools](add-capabilities/custom-tools.md), [Your workflows as MCP tools](add-capabilities/mcp-server.md) |
| Run code you already deploy in your own cloud account | the Cloud Function step | [Calling your own code](../user-guide/your-code/index.md) |
| Put a Tamtree chat in your product | the widget | [Embedding the widget](embed/widget-embed.md) |
| Ship something other people install | a template, a declarative extension or a plugin | [Package and share](package/index.md) |

These work together. A realistic setup uses several: workflows kept in Git, pushed by CI, extended with one custom step, and started from your application over `/v1`.

```mermaid
flowchart LR
    G["Git repo<br/>(config as code)"] -- "tamtree push, from CI" --> T["Tamtree instance"]
    A["Your app"] -- "/v1 API or SDK" --> T
    P["Your plugin<br/>(custom step)"] -- "installed by the operator" --> T
    T -- "callbacks" --> A
```

## How the platform is shaped

- **Two APIs, one instance.** `/v1` is the public, versioned contract, authenticated with API keys. `/api/*` is the app's own interface, authenticated with a session and changed with the app. Build against `/v1`.
- **Everything arrives as a draft.** Pushing config, installing a template and compiling a code project all create drafts. Publishing is a separate step, and is blocked unless every attached evaluation suite passes its threshold.
- **Secrets never travel.** Config as code moves credential names, never their values. Moving a workspace between instances means connecting credentials again, not copying keys.
- **Your laptop is a full environment.** The Docker Compose setup runs the same engine, validation and checks as production, and `local` is just another CLI context.

## What starts a run

| Starts it | Read |
|---|---|
| An HTTP request | [Triggers](../user-guide/starting/triggers.md), and [Replying to a webhook](../user-guide/starting/webhook-replies.md) if the caller wants a real answer |
| A schedule, or a web address that has something new | [Triggers](../user-guide/starting/triggers.md), [Checking for new data](../user-guide/starting/polling.md) |
| Your code, over the API | [API](connect/api.md) |
| Another workflow, or an MCP client calling it as a tool | [Workflows that work together](../user-guide/workflows/workflows-together.md), [Your workflows as MCP tools](add-capabilities/mcp-server.md) |

A run can stop and wait for a person ([Stopping to ask a person](../user-guide/runs/approvals.md)), and everything it did can be read afterwards ([Watching your workflows run](../user-guide/runs/watching-runs.md)).

## Read these early

- [Using values from earlier steps](../user-guide/workflows/expressions.md). `{{ }}` works in every setting of every step, and one rule (`["key"]`, not `.key`) causes most of the time people lose. [Expressions in depth](build-in-code/expressions.md) has the rest.
- [Testing your work](build-in-code/testing.md). Workflows can be tested with no running instance, no keys and no cost, which changes how you build them.

## Reference

The [Reference](../reference/node-types.md) section is generated from the code, and a check fails the build when it falls behind, so it is always current: [node types](../reference/node-types.md), [expression scope](../reference/expression-scope.md), [run events](../reference/run-events.md), [resource schemas](../reference/schemas.md), [environment variables](../reference/env-vars.md) and every [CLI](../reference/cli.md) command.
