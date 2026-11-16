# Where a change goes

Decide where a feature belongs before you write it: in an extension family, or in one of the core files, and what each choice makes you regenerate.

!!! info "Before you start"
    For people changing Tamtree itself. Read [Repository map](repo-map.md) first. About 10 minutes. Each surface below links to the page that explains it, so this page does not repeat them.

A change to Tamtree lands in one of two places. Decide which first:

- **Through an extension family.** You add an implementation, the plugin registry finds it, and no core file learns its name. There are fifteen families, and [nodes](../deep-dives/adding-a-node.md) are one of them. This is the default. The kernel ships no implementations of its own so that it stays the default.
- **Into core.** A route, a table, a resource kind, a run event, a step in how the engine sequences work. There are fewer of these, and each brings a generated file or a gate with it.

If a feature can go through a family, put it there. Import-linter's Rule 4 enforces this: `engine` and `ai` reach extension families only through the kernel's registry, never through a concrete class. A feature that seems to need a kernel edit is usually a design problem.

## The fifteen extension families

This table shows where each family's built-in implementation lives in this repository. For each family's Protocol, required members, registration key and contract test, see [Extension contracts](../../developer-guide/package/extension-contracts.md). It applies unchanged here, because a first-party pack registers exactly the way a third-party package does.

| Family | Built-in pack, in this repository |
|---|---|
| `tamtree.nodes` | `packages/nodes` (`UTILITY_NODES`) and `packages/ai` (`AI_NODES`); see [Adding a node type](../deep-dives/adding-a-node.md) |
| `tamtree.tools` | `packages/nodes`: `code.py:SubprocessToolRuntime`, the sandboxed runner |
| `tamtree.curated_backends` | `packages/nodes`: `ffmpeg.py:FfmpegBackend`, behind the Curated Media steps |
| `tamtree.guardrails` | `packages/guardrails` (`DETECTORS`): PII, prompt injection, schema, moderation, groundedness, policy |
| `tamtree.eval_judges` | `packages/evals` (`JUDGES`): the assertion catalogue |
| `tamtree.knowledge_sources` | `packages/nodes`: `knowledge.py:KNOWLEDGE_SOURCES` |
| `tamtree.skill_sources` | `packages/nodes`: `skills.py:GitSkillSource` |
| `tamtree.rerankers` | `packages/ai` (`RERANKERS`); both reach their provider through LiteLLM |
| `tamtree.vector_stores` | `packages/server` (`pgvector`, through `register()`) and `plugins/` (Qdrant, OpenSearch) |
| `tamtree.embedding_providers` | `plugins/tamtree-embeddings-fastembed`. The family exists for embeddings computed inside Tamtree's process, which a model profile cannot express. |
| `tamtree.memory_stores` | `packages/server`: `pgvector_memory.py`, through `register()` |
| `tamtree.credential_providers` | `packages/server`: `credentials.py:EnvelopeEncryptionProvider`, through `register()` |
| `tamtree.credential_types` | Data only: there is no Protocol, and it is read through `registry.credential_types()` |
| `tamtree.telemetry_exporters` | Core ships `console` and `otlp`. The family exists for exporters OTLP cannot express, so vendor setups stay documentation. |
| `tamtree.function_providers` | `packages/nodes` ships `https` and `aws_lambda` (§17.13); Cloud Run and Azure are first-party plugins under `plugins/`. Code only: "call my endpoint" is already an `https_function` connection. |
| `tamtree.credential_setup` | `packages/server`: `credential_setup_aws.py:AwsRoleSetupProvider`, merged with contributions in `credential_setup.py`. Code only: a type's steps and static guidance are data on its `CredentialTypeSpec.setup`. |

Two more entry-point groups exist, and neither is a family:

- **`tamtree.plugins`** carries conditional registrations, a `register(registrar)` callable (see below). It also carries the application's hooks behind the `ee/` boundary: `WorkspaceResolver`, `AuthProvider`, `EntitlementGate` and `AuditSink`, with open-source defaults in `packages/kernel/tamtree_kernel/defaults.py`. Only the application's own code may register hooks; it reaches the full registry through `tamtree_kernel.registry.unwrap_registrar`. A plugin's `PluginRegistrar` refuses them, a rule that came with plugin contracts 2.0 (decision D17).
- **`tamtree.model_providers`** is reserved (decision D9) and refused at registration. A chat model is always an endpoint, so a model profile over LiteLLM already covers it.

### The `register()` pattern

Four in-tree packs (the pgvector store, the memory store, the credential provider and the local volume store) register through a `tamtree.plugins` callable instead of their own family's entry point:

```python
def register(registry: PluginRegistrar) -> None:
    if _engine is None:
        return                       # decline: no database, no adapter
    registry.register(GROUP_VECTOR_STORES, "pgvector", PgVectorAdapter(_engine))
```

A plain entry point must point at a value that already exists. These packs each need a live database engine or an encryption key first, and each must be able to **decline** to register when it has none. That is how `local_volume` stays out of the inventory on every installation that did not turn it on. Use this pattern only if your extension cannot exist without runtime state. Otherwise use the family's own entry point, because a reader can find it in `pyproject.toml`.

## Core surfaces

These are not families. Each is a specific file with a specific check behind it. Skipping the right-hand column is how a branch that passed locally fails in CI.

| Surface | Where | What else it needs |
|---|---|---|
| **API route** | `v1.py` (public `/v1`) or `auth.py`'s `studio_router` (`/api`) | An entry in `authz.py`'s `ROUTE_TABLE` (a permission from `permissions.py`) or `STUDIO_AUTHZ_EXEMPT`. `test_authz_matrix.py` requires every mounted route to appear in exactly one, so an unlisted route fails by name. Then `make clients` for the typed SDKs. |
| **Database table or column** | `make migration m="slug"`, into `packages/server/tamtree_server/migrations` | An owner in the [Data model](../deep-dives/data-model.md) table map, row-level security for a table that holds workspace data, and the append-only rule: once a migration has landed, its revision and filename never change (§10.1). |
| **Resource kind** (§17.10) | `packages/kernel/tamtree_kernel/resources.py` | `make schemas`. The JSON Schema for the whole `apiVersion`/`kind`/`metadata`/`spec` envelope is committed. |
| **Setting or environment variable** | `packages/server/tamtree_server/settings.py` | `make docs-reference`. The field's comment becomes its published description, so write it for an operator. |
| **Run event** | `packages/kernel/tamtree_kernel/events.py` | `make docs-reference`. Run events are the live-stream contract; clients tell them apart by `event`. |
| **CLI command** | `packages/server/tamtree_server/cli.py` | `make docs-reference`. The reference page is generated by walking the argparse tree. |
| **Expression namespace or function** | `packages/engine/tamtree_engine/expressions/` (`wrappers.py`, `evaluator.py`) | `make docs-reference`. The allowlist is the security boundary: what expressions can reach is generated from the wrappers, never listed by hand. |
| **Engine sequencing** | `workflows.py` (deterministic) or `activities/` (input and output) | The determinism rules and the failure matrix in [Engine](../deep-dives/engine.md), and §6 of the architecture document. |
| **Studio screen** | `packages/frontend` | [Frontend](../deep-dives/frontend.md) for the design system; `pnpm lint && typecheck && test && build`. |

Two rules apply to all of them:

1. **Record the behaviour in [`docs/architecture.md`](../../architecture.md).** It is the only authoritative specification, and a behaviour change that is not in it will be argued over again later.
2. **Regenerate in the same commit.** `make docs-check`, `schemas-check` and `clients-check` regenerate and then compare, so a stale file is caught in CI and nowhere earlier.

## Next

- [Adding a node type](../deep-dives/adding-a-node.md): one family followed end to end.
- [Extension contracts](../../developer-guide/package/extension-contracts.md): the Protocol, members and contract test for each family.
- [Gates and boundaries](../ship-it/gates.md): every CI job, the nine import-linter rules and the coverage floors.
- [Architecture](../../architecture.md) §17.7 and §17.8: the specification for hooks and entry points.
