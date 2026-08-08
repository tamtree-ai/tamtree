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

### Changed

- **⚠️ The Qdrant vector store is now an optional extra.** It moved out of
  `tamtree-server` into its own distribution and installs with
  `pip install "tamtree-server[qdrant]"`. Behaviour is unchanged — same adapter,
  same collection layout, same data — but a plain install that previously picked
  it up from `TAMTREE_QDRANT_URL` **will not register it after upgrade**. Install
  the extra and restart; a KB pointed at `qdrant` without it now fails with a
  message naming the extra rather than a bare "unknown vector store". pgvector,
  the default, is unaffected.

### Added

- **Bring your own OpenSearch** — a knowledge base's vectors can live in your own
  OpenSearch cluster, self-managed or Amazon OpenSearch Service, configured **per
  workspace** rather than per deployment. It is the first bring-your-own store
  with both halves of hybrid retrieval done properly: HNSW k-NN for meaning and
  scored BM25 for keywords, fused with the same weighted RRF every Tamtree store
  uses, so the Keywords/Meaning control means the same thing it does on pgvector.
  Three authentication modes (basic, an API key header, AWS SigV4), all using
  credential types Tamtree already ships. Install with
  `pip install "tamtree-server[opensearch]"`; a default install is unchanged and
  still boots with pgvector only. A cluster behind a private CA is supported —
  point the connection at your PEM bundle — and
  `python -m tamtree_vectorstore_opensearch.configure` prepares a cluster and
  proves the whole retrieval round trip before you save a connection. OpenSearch
  Serverless is not supported yet, and the connection test says so rather than
  failing later.
- **Extension scaffolds** — `tamtree new plugin <name> --family <family>` renders
  a complete plugin distribution for any extension family, and `tamtree new
  extension <name> --declarative --family <family>` renders the YAML equivalent.
  Asking for a tier a family does not support is refused with the reason.
- **A per-protocol interface reference** in the plugin guide: every extension
  family and `ee/` hook with its members, signatures, registry key and
  contract-test base — checked against the live Protocols by a drift test.
- **Better plugin boot errors** — a refused registration now names the protocol
  member that is missing, rather than only the protocol.
- **Documented third-party plugin install** — a pinned
  `deploy/docker/third-party-plugins.txt` consumed by a Dockerfile stage, plus
  `TAMTREE_PLUGINS_ALLOWED`. Plugin install stays a build-time action; there is
  still no runtime install API.

- **Polling triggers** — a *Poll for new data* trigger checks any JSON endpoint
  on a schedule and starts runs for what's new, deduplicating against a durable
  per-trigger cursor. The first check baselines the feed, so activating over an
  endpoint that already lists thousands of rows starts nothing. Optional HTTP
  auth resolves from the credential store.
- **Schedule policies** — Schedule triggers choose what happens when a fire
  overlaps a still-running one (skip / queue one / run in parallel), how far
  back to catch up after an outage, and how much to spread their start time.
  Running in parallel does not raise the workspace's concurrent-run quota.
- **Ingress filters** — Webhook and poll triggers take an *Only start when*
  condition, checked per item before a run exists: an event that does not match
  costs nothing. A filter that errors lets the item through and records why,
  rather than silently discarding events.
- **Trigger activity** — every registered trigger reports its last fire, its
  counts, and its next check, on the canvas and in the step's panel. This is the
  only place a fire skipped by a run limit or budget becomes visible: those have
  no caller to answer with an error.
- **Trigger payload fields** — triggers can declare the fields they send (JSON
  Schema) and remember a sample of the last real fire, so "Insert data" offers
  real fields on the first step of a flow before it has ever run.
- **Webhook idempotency** — a webhook trigger can name a header whose value makes
  redeliveries safe: a repeat returns the original run instead of starting a
  second one.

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
