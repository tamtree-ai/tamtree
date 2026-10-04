# Tamtree

**Tamtree is an agent-first workflow orchestrator.** You build workflows two
ways — as **pipelines** (a deterministic node graph) and as **crews** (an agent
lead that plans and delegates to member subagents) — and run them durably on
[Temporal](https://temporal.io), with every risky action routed through a
human-in-the-loop inbox and every publish gated on evals.

These are the **developer docs**: contracts, extension points, and how to run
the thing. If you only want to build workflows in the app, start with the
[Quickstart](get-started/try-it.md) and then use the studio — the composer will build a
first workflow from a description.

## Pick your path

<div class="grid cards" markdown>

- **Build on Tamtree**

    Drive it from code. The [CLI](developer-guide/connect/cli.md) covers ~40 commands; the
    [API](developer-guide/connect/api.md) and its generated Python/TypeScript clients cover the
    rest; [config as code](developer-guide/connect/config-as-code.md) puts a whole workspace in
    Git. Author your own [nodes and tools](developer-guide/add-capabilities/nodes-and-tools.md), connect
    [MCP servers](user-guide/agents-and-ai/tools-and-mcp.md), and wire up [triggers](user-guide/starting/triggers.md).

- **Package and distribute**

    Ship something other people install. [Packaging and
    distribution](developer-guide/package/index.md) starts with the decision tree — template
    package, [declarative extension](developer-guide/package/declarative-extensions.md) or
    [code plugin](developer-guide/package/plugins.md) — and each page from there owns exactly
    one subject. What runs where on a hosted instance is in
    [Cloud extensibility](developer-guide/package/what-runs-where.md).

- **Work on Tamtree itself**

    [Contributing](contributing/get-set-up.md) has the local product loop and the gates,
    [Repository map](contributing/find-your-way/repo-map.md) has the packages, and
    [Where a change goes](contributing/find-your-way/where-a-change-goes.md) tells you which of the
    fifteen extension families or core surfaces your feature belongs in —
    [Adding a node type](contributing/deep-dives/adding-a-node.md) walks one of them end to
    end. [Architecture](architecture.md) is the authoritative behaviour spec —
    decisions, workstreams, and every normative contract.

- **Run it**

    [Quickstart](get-started/try-it.md) gets a studio up in under five minutes; the
    [self-host production guide](self-hosting/index.md) and the
    [operations set](self-hosting/choose-a-setup/one-server.md) take it from there — Compose, Helm,
    Terraform, backups, monitoring, sizing and cost.
    [Environment variables](reference/env-vars.md) is the complete inventory.

</div>

**Looking for exact values?** Everything under
[Reference](reference/node-types.md) — node types, expression scope, run events,
resource schemas, environment variables, CLI — is generated from the code and
gated on drift, so it is the one part of these docs that cannot go stale.

## How it fits together

- **One image, many roles.** The same container runs the API, the webhook
  ingress, and the Temporal workers — the role is chosen by command
  (`tamtree api`, `tamtree webhook`, `tamtree worker`, or `tamtree all`). Compose
  runs one `tamtree all` container; Kubernetes runs one Deployment per role.
- **Deterministic where it counts.** Item payloads never pass through Temporal
  history — they live in an object store, referenced by key — so runs stay
  replay-safe and history stays small.
- **Safe by construction.** Skills and imported content are quarantined until
  scanned; publishing is blocked unless every attached eval suite passes its
  threshold; mandatory workspace policies can't be overridden below the
  workspace level; MCP tools must be re-reviewed when a server changes them.
- **Two tiers of extension.** Simple integrations are declarative YAML executed
  by a shared HTTP runtime; anything that needs real code ships as a Python
  plugin package. Both register through the same entry points and the same
  manifest.

See the **[Architecture](architecture.md)** page for the full decision record
and workstream map.
