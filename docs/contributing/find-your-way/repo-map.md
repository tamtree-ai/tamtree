# Repository map

Find which of Tamtree's 14 packages holds the code you want to change, and which packages it may depend on.

!!! info "Before you start"
    For people opening `packages/` for the first time to change Tamtree itself. To build something on top of Tamtree instead, see the [Developer guide](../../developer-guide/index.md); to ship an extension, see [Package and share](../../developer-guide/package/index.md). About 10 minutes.

Each package has its own `README.md` with the detail this page leaves out. They fall into four groups, in dependency order: the contracts everything builds on, the kernel, the built-in extension set, and the rest.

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

An arrow points from a package to the packages that build on it. This is the shape import-linter enforces on every CI run:

- **Rule 1** sets the direction: `server` → `engine`, `ai`, `nodes`, `guardrails`, `evals`, `runner` → `kernel` → `plugin-sdk` and `exec`. A package may import only from the layers below it.
- **Rules 5 and 9** keep the two published packages, `plugin-sdk` and `exec`, free of any other Tamtree package, including each other.

[Gates and boundaries](../ship-it/gates.md) lists all nine rules.

## Contracts

The codes here are decision labels from the [architecture document](../../architecture.md): D17 is the decision to split the plugin contract and the execution core into their own published packages, and SEC-D1 is the sandbox requirement for running user code.

- **[`plugin-sdk`](https://github.com/tamtree/tamtree/blob/main/packages/plugin-sdk/README.md)**: the plugin contract (`tamtree_plugin_sdk`, published). Every extension Protocol a plugin implements, the data types they exchange, the manifest schema, `CONTRACTS_VERSION` and the contract-test base classes. It depends on no Tamtree package; the kernel and every plugin depend on it (D17).
- **[`exec`](https://github.com/tamtree/tamtree/blob/main/packages/exec/README.md)**: the sandbox (SEC-D1) and `run_code`, the Python and JavaScript launchers (`tamtree_exec`, published, standard library only). The App Runtime agent installs it on its own.
- **[`kernel`](https://github.com/tamtree/tamtree/blob/main/packages/kernel/README.md)**: the microkernel (`tamtree_kernel`, never published). `PluginRegistry`, the only way plugins are discovered; the application hooks; run events and errors; and the specifications. It stands on the two published packages, and everything above depends on it.

## Kernel

- **[`engine`](https://github.com/tamtree/tamtree/blob/main/packages/engine/README.md)**: the durable execution kernel, built on Temporal. Workflow and activity definitions for pipelines and crews, graph and expression evaluation, and `RuntimeContext`, the interface the server implements. [Engine](../deep-dives/engine.md) explains how it runs a workflow, and [Temporal](../deep-dives/temporal.md) covers the namespaces, queues, workflow ids and worker start-up underneath.
- **[`ai`](https://github.com/tamtree/tamtree/blob/main/packages/ai/README.md)**: the optional model and agent layer. Model routing through LiteLLM, the crew harness on `deepagents`, skills, memory, retrieval, the MCP client and the Composer. It stays out of `engine`'s and `server`'s required dependencies, so a kernel-only start never imports LangChain, LangGraph or LiteLLM.

## Built-in extension set

Each of these registers through the same entry-point mechanism a third-party plugin uses. The kernel ships no detectors, judges or nodes of its own.

- **[`nodes`](https://github.com/tamtree/tamtree/blob/main/packages/nodes/README.md)**: the first-party node and connector plugin. Triggers, control flow, HTTP, sandboxed code, media, and the launch set of connectors.
- **[`guardrails`](https://github.com/tamtree/tamtree/blob/main/packages/guardrails/README.md)**: the built-in `GuardrailDetector` pack. PII, prompt injection, schema validation, moderation, groundedness and policy compliance.
- **[`evals`](https://github.com/tamtree/tamtree/blob/main/packages/evals/README.md)**: the built-in assertion catalogue and `EvalJudge` pack.

## Server, clients and developer tools

- **[`server`](https://github.com/tamtree/tamtree/blob/main/packages/server/README.md)**: the FastAPI application, the database layer, authentication and row-level security, and the `tamtree` CLI. By far the largest package (about 150 Python files, plus migrations). It implements every Protocol `engine` declares, and nothing else in the repository depends on it.
- **[`frontend`](https://github.com/tamtree/tamtree/blob/main/packages/frontend/README.md)**: the Studio, a React app with 37 routes. [Frontend](../deep-dives/frontend.md) covers its design system.
- **[`widget`](https://github.com/tamtree/tamtree/blob/main/packages/widget/README.md)**: the embeddable chat widget, a separate Preact build that must stay under 50 kB gzipped. It shares no code with `frontend`, only the API.
- **[`authoring`](https://github.com/tamtree/tamtree/blob/main/packages/authoring/README.md)**: the code-first authoring SDK behind `tamtree compile`. Used only while developing; no Tamtree service imports it.
- **[`testkit`](https://github.com/tamtree/tamtree/blob/main/packages/testkit/README.md)**: a pytest plugin that runs a compiled pipeline against a temporary engine with no database and scripted fake models.
- **[`runner`](https://github.com/tamtree/tamtree/blob/main/packages/runner/README.md)**: a reserved package name with no implementation. The sandboxed code execution it is named after lives in `exec` and `nodes`. Read its README before assuming it does anything.

## Where the plugins live

`plugins/`, next to `packages/` and not inside it, holds optional first-party integrations: things Tamtree ships but the kernel does not need, such as the Qdrant and OpenSearch vector stores, the MinIO connector and on-machine embeddings. Import-linter's Rule 7 stops anything in `packages/` from importing anything in `plugins/`. `plugins/README.md` gives the rules each one follows.

## Next

- [Where a change goes](where-a-change-goes.md): which package and extension family a feature belongs in.
- [Adding a node type](../deep-dives/adding-a-node.md): one change followed through every layer: manifest, registration, frontend, generated reference, gates.
- [Gates and boundaries](../ship-it/gates.md): what enforces the shape above.
- [Data model](../deep-dives/data-model.md): which package owns each table's migrations.
- [Architecture](../../architecture.md) §12: the repository layout this map follows.
