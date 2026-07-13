# Tamtree

**Tamtree is an agent-first workflow orchestrator.** You build workflows two
ways — as **pipelines** (a deterministic node graph) and as **crews** (an agent
lead that plans and delegates to member subagents) — and run them durably on
[Temporal](https://temporal.io), with every risky action routed through a
human-in-the-loop inbox and every publish gated on evals.

## Where to start

<div class="grid cards" markdown>

- **[Quickstart](quickstart.md)** — `docker compose up` to a running studio in
  under five minutes.
- **[Self-host production guide](self-hosting.md)** — Compose scale-out, the
  Helm chart, external managed services, and the Temporal dev-vs-prod boundary.
- **[Authoring nodes & tools](authoring-nodes.md)** and **[Plugins](plugins.md)**
  — extend Tamtree with your own connectors, guardrails, and judges.
- **[MCP](mcp.md)** — connect external MCP servers, or publish your flows as MCP
  tools.
- **[API reference](api-reference.md)** — the `/v1` REST + SSE surface.

</div>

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
  workspace level.

See the **[Architecture](architecture.md)** page for the full decision record
and workstream map.
