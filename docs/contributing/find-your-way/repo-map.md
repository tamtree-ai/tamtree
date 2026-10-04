# Repository map

*For: developers working on Tamtree itself. · Assumes: you can already build
what you want to ship (see [Packaging](../../developer-guide/package/index.md)) or drive Tamtree
from outside it (see [Building on Tamtree](../../developer-guide/index.md)); this page is
for the fourth group — people opening `packages/` for the first time to
change the platform itself.*

Fourteen packages under `packages/`, each with its own `README.md` for the
detail this page doesn't repeat. They fall into four groups, in dependency
order: the kernel, the built-in extension set, the contracts everything
compiles against, and the rest.

```mermaid
flowchart TD
    subgraph contracts["Contracts"]
        pluginsdk["plugin-sdk (published)"]
        exec["exec (published)"]
        kernelpkg["kernel"]
    end
    subgraph kernel["Kernel"]
        engine["engine"]
        ai["ai"]
    end
    subgraph ext["Built-in extension set"]
        nodes["nodes"]
        guardrails["guardrails"]
        evals["evals"]
    end
    subgraph rest["Server, clients, dev tooling"]
        server["server"]
        frontend["frontend"]
        widget["widget"]
        authoring["authoring"]
        testkit["testkit"]
        runner["runner (placeholder)"]
    end
    pluginsdk --> kernelpkg
    exec --> kernelpkg
    kernelpkg --> engine
    kernelpkg --> ai
    kernelpkg --> nodes
    kernelpkg --> guardrails
    kernelpkg --> evals
    engine --> server
    ai --> server
    nodes --> server
    engine --> authoring
    engine --> testkit
    ai --> testkit
    nodes --> testkit
```

This is import-linter's own picture, not an approximation of it — layers
Rule 1 (`server → engine|ai|nodes|guardrails|evals|runner → sdk`) and Rule 5
(`sdk` imports no other Tamtree package) are enforced on every CI run,
detailed on [Gates and boundaries](../ship-it/gates.md).

## Contracts

- **[`plugin-sdk`](https://github.com/tamtree/tamtree/blob/main/packages/plugin-sdk/README.md)**
  — the plugin contract (`tamtree_plugin_sdk`, published): every extension
  Protocol a plugin implements, the data types they exchange, the manifest
  schema, `CONTRACTS_VERSION` and the contract-test bases. Depends on no Tamtree
  package; the kernel and every plugin depend on it (D17).
- **[`exec`](https://github.com/tamtree/tamtree/blob/main/packages/exec/README.md)**
  — the SEC-D1 sandbox and `run_code` (`tamtree_exec`, published, stdlib only),
  installed alone by the App Runtime agent.
- **[`kernel`](https://github.com/tamtree/tamtree/blob/main/packages/kernel/README.md)**
  — the microkernel (`tamtree_kernel`, never published): `PluginRegistry`, the
  sole plugin-discovery mechanism, the application hooks, run events and errors,
  and the specs. Stands on the two published leaves; everything above depends on it.

## Kernel

- **[`engine`](https://github.com/tamtree/tamtree/blob/main/packages/engine/README.md)**
  — the Temporal-based durable execution kernel: workflow/activity
  definitions for flows and crews, graph/expression evaluation, and the
  `RuntimeContext` seam the server implements against. See
  [Engine internals](../deep-dives/engine.md) for how it actually runs a flow, and
  [Temporal seam](../deep-dives/temporal.md) for the namespaces, queues, workflow ids and
  worker boot underneath it.
- **[`ai`](https://github.com/tamtree/tamtree/blob/main/packages/ai/README.md)**
  — the optional LLM/agent layer: model routing, the deepagents crew harness,
  skills, memory, RAG, MCP client, the Composer. Kept out of `engine`'s and
  `server`'s hard dependency graph so a kernel-only boot never imports
  langchain/langgraph/litellm.

## Built-in extension set

Each of these registers through the same entry-point mechanism a third-party
plugin would use — the kernel ships zero detectors, zero judges, zero nodes
of its own.

- **[`nodes`](https://github.com/tamtree/tamtree/blob/main/packages/nodes/README.md)**
  — the first-party node/connector plugin: triggers, control flow, HTTP,
  sandboxed code execution, media, and the launch connector set.
- **[`guardrails`](https://github.com/tamtree/tamtree/blob/main/packages/guardrails/README.md)**
  — the built-in `GuardrailDetector` pack: PII, prompt injection, schema
  validation, moderation, groundedness, policy compliance.
- **[`evals`](https://github.com/tamtree/tamtree/blob/main/packages/evals/README.md)**
  — the built-in assertion catalog and `EvalJudge` pack.

## Server, clients, and dev tooling

- **[`server`](https://github.com/tamtree/tamtree/blob/main/packages/server/README.md)**
  — the FastAPI application, the DB layer, auth/RLS, and the `tamtree` CLI.
  The largest package by a wide margin (~183 files); implements every
  Protocol `engine` declares. Top of the dependency graph — nothing else in
  the monorepo depends on it.
- **[`frontend`](https://github.com/tamtree/tamtree/blob/main/packages/frontend/README.md)**
  — the Studio, a 37-route React app. See [Frontend](../deep-dives/frontend.md) for the
  design system.
- **[`widget`](https://github.com/tamtree/tamtree/blob/main/packages/widget/README.md)**
  — the embeddable chat widget, a standalone Preact build under a 50 kB gzip
  budget. Shares no code with `frontend` — only the API contract.
- **[`authoring`](https://github.com/tamtree/tamtree/blob/main/packages/authoring/README.md)**
  — the code-first authoring SDK behind `tamtree compile`. Developer-time
  only; no Tamtree service imports it.
- **[`testkit`](https://github.com/tamtree/tamtree/blob/main/packages/testkit/README.md)**
  — a pytest plugin that runs a compiled pipeline against an ephemeral,
  DB-less engine with scripted fake models.
- **[`runner`](https://github.com/tamtree/tamtree/blob/main/packages/runner/README.md)**
  — a reserved package name with no implementation yet. The real sandboxed
  code execution it's named for already ships, in `nodes`. Read its README
  before assuming it does anything.

## Where the plugins live

`plugins/` (not `packages/`) holds first-party *optional* integrations —
things Tamtree ships but the kernel doesn't need, like the Qdrant vector
store adapter. It's a sibling of `packages/`, not a child, which is the
legible form of import-linter's Rule 7: nothing in `packages/*` may import
anything in `plugins/*`. See `plugins/README.md` for the rules each one
follows.

## See also

- [Where a change goes](where-a-change-goes.md) — which package a feature belongs
  in, as the fifteen extension families and the core surfaces beside them.
- [Adding a node type](../deep-dives/adding-a-node.md) — one change followed through every
  layer above: manifest, registration, frontend, generated reference, gates.
- [Gates and boundaries](../ship-it/gates.md) — what actually enforces
  the shape drawn above.
- [Data model](../deep-dives/data-model.md) — the table-ownership map, which assigns each
  table to exactly one of these packages as its migration owner.
- [Architecture](../../architecture.md) §12 — the normative repository layout
  this map implements.
