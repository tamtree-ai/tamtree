# What runs where

See which ways of customising Tamtree work on a self-hosted instance and which work on Tamtree Cloud, and which path fits you.

!!! info "Before you start"
    For developers deciding how to ship custom code, and for operators. Read [Package and share](index.md) first. Takes about 10 minutes.

## What it is

Tamtree can be customised at every level, from the visual editor up to the full API. A shared, multi-customer Tamtree Cloud and a self-hosted instance that serves one organisation cannot offer the deepest levels in the same way. This page says, level by level, what runs on a self-hosted instance and what runs on Tamtree Cloud, and names the official ways to run custom code on Cloud.

## The rule

> Code written by a customer never runs inside a shared service. On Tamtree Cloud, custom code only runs through (a) the sandboxed Code step, (b) MCP servers the customer hosts, (c) managed tools isolated by `ToolRuntime` (planned next), or (d) the customer's own dedicated worker pools (planned). Plugins that run inside Tamtree's own processes remain a feature of self-hosted instances and of verified images.

Cloud does not get a different plugin system. Running custom code on Cloud is a question of where it runs (which `ToolRuntime` or worker setup), not a new way of building plugins. The same files (compiled workflow YAML, a plugin wheel, a template zip) are what Tamtree's checks, the secret scan and marketplace review look at, without running them, on a laptop and on Cloud alike.

## Which path is yours

If you do not write code, use declarative extensions. They are a complete path: write a connector, a canvas step or a polling trigger as YAML, install it from a template package, connect your credential, and test it against the vendor before you save. No pip, no restart, no operator: it is data, so it works on Cloud exactly as on a laptop. See [Declarative extensions](declarative-extensions.md).

If you write code, you have three options, from least to most effort: the sandboxed Code step for a few lines in one step; an MCP server you host, for a real service in any language; and, if you self-host or run a verified image, a plugin that runs inside Tamtree.

The MCP server is the developer's path. It is the official way to add custom tools on Cloud, and it needs you to run a service. It is not the no-code answer: someone who does not want to run a server should use declarative extensions instead.

```mermaid
flowchart TD
    Q{"Do you write code?"} -- "no" --> DX["Declarative extension<br/>works on Cloud today"]
    Q -- "yes" --> S{"A few lines in one step?"}
    S -- "yes" --> CS["Code step<br/>sandboxed, works on Cloud"]
    S -- "no" --> H{"Self-hosted, or a<br/>verified image?"}
    H -- "yes" --> PL["Code plugin<br/>runs inside Tamtree"]
    H -- "no" --> MCP["MCP server you host<br/>the Cloud path for code"]
```

## Level by level

From the simplest to the deepest: the visual editor, `{{ }}` expressions, Code steps, the Python SDK (custom steps and tools), Git sync and the CLI, and the full REST API.

| Level | Self-hosted | Tamtree Cloud |
|---|---|---|
| 1. Visual editor | yes | yes, the same |
| 2. `{{ }}` expressions | yes, worked out inside the engine, sandboxed | yes, the same: expressions are data, not customer processes |
| 3. Code steps (sandboxed Python and JavaScript) | yes, in a subprocess sandbox with a policy on outgoing traffic | yes, the same sandbox; the first approved way to run customer code on Cloud |
| 4. Python SDK (custom steps and tools, as plugins) | yes, installed with pip into the image when Tamtree starts | no, never inside Tamtree's processes. Custom tools on Cloud are your own MCP server (4a). Managed tools and verified plugins come later |
| 4a. MCP servers you host | yes, connect a local or remote MCP server as tools | yes, the official Cloud path for developers' custom tools: your code runs as your process, which you host, and Tamtree only speaks the protocol (`tamtree new tool --mcp`). The no-code path is 4b |
| 4b. Declarative extensions | yes, imported like any template package | yes, available now: the extension is data, a spec that a shared runtime interprets, shipped as YAML in a template package |
| 5. Git sync and CLI | yes, config as code | yes, the same: the files are data, and moving from your laptop to Cloud means connecting slots again, never rewriting |
| 6. Full REST API | yes, `/v1` and the typed clients | yes, the same: `/v1`, SSE, the MCP server interface, the typed clients |

Every level works on Cloud except running customer Python inside Tamtree (level 4). Cloud replaces it with three isolated alternatives, in the order they arrive:

1. MCP servers (4a), available now. You host the server; Tamtree connects to it through a `requires.mcp` slot and calls it over the protocol. Start one with `tamtree new tool --mcp <name>`.
2. Managed tools, next. A customer's tool package will run only through `ToolRuntime`, each tool in its own pod, with a network policy that blocks everything by default, an allowlist for outgoing traffic per tool, its own secrets, and optionally gVisor. This is what will let a code package be installed into a workspace on Cloud.
3. Verified plugins, and dedicated worker pools per customer, later. Verified plugins are community plugins reviewed and built into the shared image. Dedicated worker pools install a customer's plugins with pip into the customer's own image, on task queues only that customer uses.

### What "verified" will mean

The bar is an OSI-approved permissive licence, no outside runtime dependencies, contract tests passing, and the smallest manifest permissions the family allows. [Publishing](publishing.md#what-verified-will-mean-r7) states it for authors. A script can check every line of it, so an author can aim at it without negotiating.

### Why declarative extensions are safe on Cloud

A declarative extension needs no isolation, because there is nothing to isolate. It is a spec that a shared runtime interprets: the runtime is Tamtree's own code, already in the image, and the customer only adds settings. So it needs no sandbox, pod, operator or restart. It goes through the same template import as any other package, with the same secret scan, draft install and evaluation check.

That makes it the only way a Cloud customer can extend Tamtree without waiting for managed tools or verified plugins, and every family that gains a declarative form can be used on Cloud from that day. [Extension contracts](extension-contracts.md) lists which families those are; where a family is code only, it says why.

This adds a level; it does not relax the rule above. Level 4 is as closed on Cloud as before: customer code still never runs inside a shared service. A declarative extension carries no customer code.

## Why self-hosting can do more

On a self-hosted instance, the operator is the only customer, so a plugin running inside Tamtree does not share a service with anyone else. The plugin trust rules (plugins load only when Tamtree starts, only if listed in `TAMTREE_PLUGINS_ALLOWED`, with an audited list of what loaded) are enough, because there is no other customer to protect. Cloud has the extra job of keeping customers apart, and does it with the alternatives above, not by loosening the plugin rules.

The declared plugin set and its rollout without dropped runs ([Updating plugins without downtime](../../self-hosting/index.md#updating-plugins-without-downtime)) belong to self-hosting, with one Cloud use: it is how Tamtree itself rolls a verified plugin into the shared image without dropping runs. Customers never use it on shared Cloud; those endpoints are refused on the hosted setup, and the customer's path stays declarative extensions.

## Next

- [Declarative extensions](declarative-extensions.md) for the no-code path.
- [Custom tools](../add-capabilities/custom-tools.md) for MCP servers.
- [Code plugins](plugins.md) for self-hosted instances.
