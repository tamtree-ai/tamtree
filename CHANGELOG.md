# Changelog

All notable changes to Tamtree are recorded here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The top `## [x.y.z]` heading is the version the release automation
(`.github/workflows/release.yml`) publishes; `scripts/check_release_version.py`
keeps it in sync with `pyproject.toml` and the Helm chart. Move items out of
**[Unreleased]** into a dated release section when cutting a tag (see
`RELEASING.md`).

## [Unreleased]

## [0.1.0] - unreleased

First public release: an agent-first workflow orchestrator you can self-host.

### Added

- **Agent crews on the deepagents stack** — a lead agent that delegates to named,
  configured member subagents. Members carry their own tools and skills; a
  member's side-effecting tool passes the same human-in-the-loop approval gate
  on untrusted channels as the lead's. Parallel delegations in one turn run
  concurrently.
- **Pipelines** — a node canvas (triggers, connectors, control-flow, Code, a
  durable Wait timer) executed on Temporal for exactly-once, durable runs.
- **Model layer** — LiteLLM Router over 100+ providers (API and local), with
  per-workspace model profiles, tier routing, and a cascade for fallover; AWS
  Bedrock via per-workspace SigV4 credentials.
- **Editor: unified model picker** — AI steps show one grouped Model dropdown
  (Smart-routing tiers with plain-language hints + the workspace's model
  profiles and default) instead of a free-text profile name beside a separate
  tier field; an `{{ }}` value keeps working as a raw expression.
- **Editor: data pills** — text fields show upstream references as inline pills;
  an "Insert data" menu drops a step's field in (sourced from pinned data or the
  last test run) without hand-writing `{{ }}`. The stored expression is
  byte-identical to what the engine executes. A per-field `ƒx` toggle switches
  any text field between the pill view and a raw expression editor.
- **Tools & MCP** — tools execute through a `ToolRuntime` with idempotency keys;
  external MCP servers register by URL, and published flows are exposed as MCP
  tools.
- **Knowledge / RAG** — tenant-isolated knowledge bases with pgvector (Qdrant
  optional).
- **Guardrails & evals (WS4)** — inline and async guardrail tiers, eval suites,
  and a promotion gate that blocks publishing a flow version below its
  threshold. Chat surfaces retract content flagged by an async
  `retract_and_regenerate` decision.
- **Governance** — versioned skills with quarantine-until-scanned, workspace
  policies, a credential store (API key / basic / bearer / OAuth2), and an
  append-only audit log.
- **Embeddable chat widget (WS6)** — a dependency-free IIFE widget (< 50 kB gz)
  with origin-allowlisted, token-authenticated cross-origin access, streaming
  chat with crew memory, and file upload.
- **Public API** — a versioned `/v1` surface (scoped API keys, per-key
  concurrency + budget limits) including an SSE run stream.
- **Multi-tenant platform** — per-workspace RLS isolation, concurrent-run
  quotas, a budget kill-switch, and Git-based config sync (`tamtree pull/push/
  diff`).
- **Deployment** — a production Dockerfile, a `tamtree all` supervisor, a
  production Compose stack with profiles, and a Helm chart (per-role
  Deployments, KEDA worker autoscaling, bundled or external infra) with an S3
  object store for multi-node.
- **Plugin author kit** — the `tamtree-plugin-sdk` facade, a `tamtree plugin
  test` verb, and a worked guardrail-plugin example.

### Known limitations

- Crew member LLM spend inside subagents is not separately metered in this
  release (the ledger, per-key quotas, and the budget kill-switch account for
  the lead segment's spend); the subagent-visibility fix is an early v0.1.x
  item. See `ROADMAP.md`.
- Form & button widgets, template import/export pipelines, and online-quality
  sampling are v1.1 (the formats are frozen in v1.0). See `UNIFIED-ARCHITECTURE.md`
  §14.1.

[Unreleased]: https://github.com/tamtree/tamtree/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/tamtree/tamtree/releases/tag/v0.1.0
