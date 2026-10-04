# Where a change goes

*For: developers working on Tamtree itself, deciding where a feature belongs
before writing it. · Assumes: [Repository map](repo-map.md). This page is a
router — it names each surface and hands you to its owner, and deliberately
explains none of them twice.*

A change to Tamtree lands in one of two places, and the first question is
always which:

- **Through an extension family** — you add an implementation, the registry
  discovers it, and no core file learns its name. Fifteen families exist and
  [nodes](../deep-dives/adding-a-node.md) are one of them. This is the default, and the
  kernel ships **zero** implementations of its own precisely so that it stays
  the default.
- **Into core itself** — a route, a table, a resource kind, a run event, a
  step of engine sequencing. Fewer surfaces, each dragging a generated
  artifact or a gate behind it.

If you can get a feature in through a family, do. Import-linter Rule 4 exists
to keep that honest: `engine` and `ai` reach extension families only through
the SDK registry, never a concrete class. **A feature that seems to need a
kernel edit is usually a design problem, not a lint problem.**

## The fifteen extension families

Where each one's built-in implementation lives in this repo. The Protocol,
its required members, the registration-key rule and the SDK contract test for
each family are in
[Extension contracts](../../developer-guide/package/extension-contracts.md) — that page is the
single owner of the family table, and it applies unchanged in-tree, because a
first-party pack registers exactly the way a third-party package does.

| Family | Built-in pack, in-tree |
|---|---|
| `tamtree.nodes` | `packages/nodes` (`UTILITY_NODES`) and `packages/ai` (`AI_NODES`) — see [Adding a node type](../deep-dives/adding-a-node.md) |
| `tamtree.tools` | `packages/nodes` — `code.py:SubprocessToolRuntime`, the sandboxed executor |
| `tamtree.guardrails` | `packages/guardrails` (`DETECTORS`) — PII, prompt injection, schema, moderation, groundedness, policy |
| `tamtree.eval_judges` | `packages/evals` (`JUDGES`) — the assertion catalog |
| `tamtree.knowledge_sources` | `packages/nodes` — `knowledge.py:KNOWLEDGE_SOURCES` |
| `tamtree.skill_sources` | `packages/nodes` — `skills.py:GitSkillSource` |
| `tamtree.rerankers` | `packages/ai` (`RERANKERS`) — both reach their provider through LiteLLM |
| `tamtree.vector_stores` | `packages/server` (`pgvector`, via a hook) and `plugins/` (Qdrant, OpenSearch) |
| `tamtree.embedding_providers` | `plugins/tamtree-embeddings-fastembed` — the group exists for **in-process** execution, which a `ModelProfile` cannot express |
| `tamtree.memory_stores` | `packages/server` — `pgvector_memory.py`, via a hook |
| `tamtree.credential_providers` | `packages/server` — `credentials.py:EnvelopeEncryptionProvider`, via a hook |
| `tamtree.credential_types` | Data, not an implementation — no Protocol, read through `registry.credential_types()` |
| `tamtree.telemetry_exporters` | Core ships `console` and `otlp`; the group exists for the exporter OTLP *cannot* express, so vendor setups stay documentation |
| `tamtree.function_providers` | `packages/nodes` ships `https` and `aws_lambda` (§17.13); Cloud Run and Azure are first-party plugins under `plugins/`. Code only: "call my endpoint" is already an `https_function` connection |
| `tamtree.plugins` | Conditional registrations (`register(registrar)`), and the carrier for the application's `ee/` hooks — `WorkspaceResolver`, `AuthProvider`, `EntitlementGate`, `AuditSink`, with OSS defaults in `packages/kernel/tamtree_kernel/defaults.py`. Only the application's own callables may register hooks (they reach the full registry through `tamtree_kernel.registry.unwrap_registrar`); a plugin's `PluginRegistrar` refuses them (D17, S7) |

`tamtree.model_providers` is the sixteenth group and is **reserved** (D9) — it
is refused at registration. A chat model is always an endpoint, so a
`ModelProfile` over LiteLLM already covers it.

### The `register()` indirection

Four in-tree packs above register through a `tamtree.plugins`
`register(registrar)` callable rather than through their own family's entry point,
and the reason is worth knowing before you copy the wrong pattern:

```python
def register(registry: PluginRegistrar) -> None:
    if _engine is None:
        return                       # decline: no database, no adapter
    registry.register(GROUP_VECTOR_STORES, "pgvector", PgVectorAdapter(_engine))
```

A static entry point yields a value that must already be constructed. The
pgvector adapter, the memory store and the credential provider each need a live
DB engine or a crypto key, and each must be able to **decline** to register when
it hasn't got one — which is how `local_volume` stays absent from the inventory
on every deployment that never opted in. If your extension needs runtime
state to exist at all, this is the shape; otherwise use the family group
directly, because it's the one a reader can find from `pyproject.toml`.

## Core surfaces

Not families. Each is a specific file with a specific gate behind it, and
skipping the right-hand column is how CI goes red on a branch that passed
locally.

| Surface | Where | What it drags with it |
|---|---|---|
| **API route** | `v1.py` (public `/v1`) or `auth.py`'s `studio_router` (`/api`) | An entry in `authz.py`'s `STUDIO_AUTHZ_MATRIX` or `STUDIO_AUTHZ_EXEMPT` — `test_authz_matrix.py` holds those in **exact bijection** with the mounted surface, so an unclassified route fails by name. Then `make clients` for the typed SDKs. |
| **DB table or column** | `make migration m="slug"`, into `packages/server/tamtree_server/migrations` | An owner in [Data model](../deep-dives/data-model.md)'s table map, RLS for a tenant-scoped table, and the append-only rule — a landed migration's revision and filename are frozen (§10.1). |
| **Resource kind** (§17.10) | `packages/kernel/tamtree_kernel/resources.py` | `make schemas` — the JSON Schema for the whole `apiVersion`/`kind`/`metadata`/`spec` envelope is a committed artifact. |
| **Setting / env var** | `packages/server/tamtree_server/settings.py` | `make docs-reference`. The field's *comment* becomes its published description, so write it for an operator. |
| **Run event** | `packages/kernel/tamtree_kernel/events.py` | `make docs-reference`. It's the SSE contract — consumers discriminate on `event`. |
| **CLI command** | `packages/server/tamtree_server/cli.py` | `make docs-reference` — the reference page is generated by walking the argparse tree. |
| **Expression namespace or function** | `packages/engine/tamtree_engine/expressions/` (`wrappers.py`, `evaluator.py`) | `make docs-reference`. The allowlist is the security surface: what's reachable is generated from the wrappers, never hand-listed. |
| **Engine sequencing** | `workflows.py` (deterministic) vs `activities/` (I/O) | The determinism rules and the dual-checkpoint failure matrix — [Engine internals](../deep-dives/engine.md), architecture.md §6. |
| **Studio UI** | `packages/frontend` | [Frontend](../deep-dives/frontend.md) for the design system; `pnpm lint && typecheck && test && build`. |

Two rules cover all of them. **Record the behaviour in
[`docs/architecture.md`](../../architecture.md)** — it is the only authoritative
spec, and a behaviour change that isn't in it will be re-litigated. And
**regenerate in the same commit**: `make docs-check`, `schemas-check` and
`clients-check` regenerate before diffing, so they catch staleness in CI and
nowhere else.

## See also

- [Adding a node type](../deep-dives/adding-a-node.md) — one family followed end to end;
  the worked example this page abstracts over.
- [Extension contracts](../../developer-guide/package/extension-contracts.md) — the Protocol,
  members and contract test per family.
- [Gates and boundaries](../ship-it/gates.md) — every CI job, the 7
  import-linter contracts, and the coverage floors.
- [Architecture](../../architecture.md) §17.7–17.8 — the normative hook and
  entry-point specification.
