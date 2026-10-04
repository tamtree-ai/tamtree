# Extend Tamtree

*For: Builders — you are building **on** Tamtree, not on the product itself.*

Everything here assumes you have code open. If you are looking for how to do
something in the studio, start from the [Quickstart](../get-started/try-it.md); if you
are shipping an extension for other people to install, you want
[Packaging and distribution](package/index.md) instead.

## Four ways in

| You want to… | Use | Page |
|---|---|---|
| Call Tamtree from your own service | the `/v1` REST + SSE API, or a generated client | [API](connect/api.md) · [Client SDKs](connect/client-sdks.md) |
| Script Tamtree from a terminal or CI | the `tamtree` CLI | [CLI](connect/cli.md) |
| Keep a workspace in Git and review changes as diffs | `pull` / `push` / `diff` | [Config as code](connect/config-as-code.md) |
| Add capability Tamtree doesn't have | a node, a tool, or an MCP server | [Authoring nodes & tools](add-capabilities/nodes-and-tools.md) · [Custom tools](add-capabilities/custom-tools.md) · [MCP](../user-guide/agents-and-ai/tools-and-mcp.md) |
| Write flows in Python instead of the editor | the authoring SDK | [Code-first flows and crews](build-in-code/code-first.md) |
| Run code you already deploy in your own cloud account | the Cloud Function step | AWS Lambda: [start here if you are new to AWS](../user-guide/your-code/cloud-functions-start.md) · [with an AWS role](../user-guide/your-code/aws-role.md) · [with access keys](../user-guide/your-code/aws-access-keys.md) |

These compose rather than compete. A realistic setup uses all four: flows
authored in Git, pushed by CI, extended by one custom node, and triggered from
your application over `/v1`.

## The shape of the platform

A few facts that explain most of the design decisions you will meet:

- **Two surfaces, one instance.** `/v1` is the public, versioned,
  API-key-authenticated contract. `/api/*` is the studio's own surface,
  session-authenticated and versioned with the app. Build against `/v1`.
- **Everything arrives as a draft.** Pushing config, installing a template, and
  compiling a code project all land as drafts. Publishing is a separate step and
  is blocked unless every attached eval suite passes its threshold.
- **Secrets never travel.** Config as code moves credential *names*, never
  credential values. Moving a workspace between instances is a re-bind, not a
  key copy.
- **Local is not a toy.** The Compose stack is the same engine, the same
  validation and the same gates as a production instance, so a laptop is a full
  development environment and `local` is just another CLI context.

## What starts a run

| Trigger | Page |
|---|---|
| An HTTP request | [Triggers](../user-guide/starting/triggers.md), and [Answering a webhook caller](../user-guide/starting/webhook-replies.md) if the caller wants a real response |
| A schedule, or a URL that has something new | [Triggers](../user-guide/starting/triggers.md) · [Polling triggers](../user-guide/starting/polling.md) |
| Your code, over the API | [API](connect/api.md) |
| Another flow, or an agent calling it as a tool | [MCP](../user-guide/agents-and-ai/tools-and-mcp.md) |

A run can also **stop and wait for a person** —
[Stopping to ask a person](../user-guide/runs/approvals.md) — and everything a run did is readable
afterwards from [Watching your workflows run](../user-guide/runs/watching-runs.md).

## The platform around your flows

| Subject | Page |
|---|---|
| Who is allowed to do what, and how tenancy is enforced | [Workspaces and access](../user-guide/workspace/members-and-access.md) |
| The people your workflows serve, and deleting one on request | [End users and privacy](embed/end-users-and-privacy.md) |
| What ran, what a person thought of it, and turning that into a fix | [Insights, feedback and proposals](../user-guide/runs/feedback-and-proposals.md) |

## Two things worth reading early

- **[Expressions](../user-guide/workflows/expressions.md)** — `{{ }}` is in every parameter of every
  step, and one rule about it (`["key"]`, not `.key`) accounts for most of the
  time people lose.
- **[Testing your work](build-in-code/testing.md)** — flows are testable with no stack, no
  keys and no cost. Knowing that changes how you build them.

## Reference

The [Reference](../reference/node-types.md) section is generated from the code
and gated on drift, so it is the one place that cannot go stale:
[node types](../reference/node-types.md),
[expression scope](../reference/expression-scope.md),
[run events](../reference/run-events.md),
[resource schemas](../reference/schemas.md),
[environment variables](../reference/env-vars.md), and the exhaustive
[CLI](../reference/cli.md).
