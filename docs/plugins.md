# Plugins

Tamtree has **two authoring tiers**, and the first question is which one you need:

| | Declarative | Code (this page) |
|---|---|---|
| You write | YAML in a template package | a Python class behind an SDK Protocol |
| Install | at runtime, through template import — no operator, no restart | pip into the image/venv, loaded at boot |
| Runs on Tamtree Cloud | ✅ yes — it is data, not code | ⛔ self-host / verified image only (SEC-G1) |
| Reach | whatever the generic core runtime can express | anything Python can do |

**Start declarative.** If your extension is a REST endpoint, an auth shape and a
mapping from the response to records, a spec expresses it — and a spec installs
anywhere, Cloud included. Reach for a plugin when you need behaviour a spec
cannot carry: a vendor SDK, pagination the runtime does not model, an in-process
model, index lifecycle management.

Which families accept which tier is the **family capability matrix** in
[§17.8](architecture.md) — every family states both answers, and every "code
only" carries its reason. [Cloud extensibility](cloud-extensibility.md) explains
why the split falls where it does.

> **[Building a plugin](building-a-plugin.md)** walks both tiers end to end
> against the shipped worked references: the extracted
> [Qdrant adapter](https://github.com/tamtree/tamtree/tree/main/plugins/tamtree-vectorstore-qdrant)
> for the code tier, and a YAML-only knowledge source for the declarative tier.
> This page is the contract detail behind it.

The rest of this page is the **code tier**. Everything extensible in Tamtree —
guardrail detectors, eval judges, memory / knowledge / skill sources,
vector-store adapters, credential providers, and nodes — can be a **plugin**: a
standalone PyPI package discovered through Python entry points. No monorepo
checkout is needed (§20.5).

## The author kit

```sh
pip install tamtree-plugin-sdk
tamtree new plugin my-ext --family knowledge_sources   # or scaffold the whole thing
```

`tamtree new plugin` renders a complete distribution for any family — manifest,
entry point, a stub with a declared `ExtensionManifest`, and a contract-test
subclass — with the two silent traps in [The interfaces](#the-interfaces) already
avoided. Asking for a family that does not accept the code tier is refused with
the capability matrix's reason. `tamtree new extension --declarative` renders the
YAML equivalent.

`tamtree-plugin-sdk` re-exports the authoring Protocols, the `tamtree-plugin.toml`
manifest schema (§17.8), and the contract-test bases (via
`tamtree_plugin_sdk.testing`) — one dependency, no source checkout. The
re-exported types are identical to the runtime's, so the registry's boot-time
`isinstance` checks pass.

## Anatomy of a plugin

```
my-guardrail/
  pyproject.toml            # declares the tamtree.<family> entry point
  tamtree-plugin.toml       # manifest: name, version, contracts, capabilities
  my_guardrail/__init__.py  # the implementation (a Protocol impl)
  tests/                    # a contract-test subclass from tamtree_plugin_sdk.testing
```

The worked example — a `BannedPhraseDetector` guardrail — ships in-repo at
[`examples/plugins/tamtree-guardrail-example/`](https://github.com/tamtree/tamtree/tree/main/examples/plugins/tamtree-guardrail-example).

## Declare an `ExtensionManifest`

`tamtree-plugin.toml` describes the *package* — its version, contracts and
capabilities. An **`ExtensionManifest`** describes the *extension*: the fields a
user has to fill in, the credential it needs, and the copy the picker renders.
Without one, your extension appears in the inventory as a bare name and its
configuration has nowhere to live.

Declare it as a class attribute on the implementation:

```python
from typing import ClassVar
from tamtree_sdk import CredentialRequirement, ExtensionManifest, ParamField

class MyVendorAdapter:
    name = "myvendor"
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="myvendor",                     # must equal the registered name
        display_name="MyVendor",
        description="Managed vector search.",
        group_label="Bring your own",
        badges=["remote hybrid"],
        params=[ParamField(name="endpoint", label="Endpoint", type="string", required=True)],
        credentials=[CredentialRequirement(type="myvendor_api")],
        supports_probe=True,
    )
```

`params` uses the **same `ParamField`** the node manifest does, so everything the
node inspector can render, an extension form can render — including
`display_options.show` for conditional fields and `load_options_method` for
dropdowns populated at runtime. There is no separate extension field vocabulary
to learn.

Two things are checked at boot and refuse the plugin if wrong: `manifest.name`
must equal the name you register under, and `manifest.tier` must be a tier the
family actually supports (the capability matrix in [§17.8](architecture.md)).
Omitting the manifest entirely is not an error — it is read as "not yet
declared".

## Reach host resources with `registry.host`

A plugin that needs a credential, an HTTP client, the object store or the usage
ledger gets them from **`registry.host`** — the reason an adapter no longer has
to live inside `packages/server` to be useful:

```python
def register(registry: PluginRegistry) -> None:
    host = registry.host
    if host is None:            # ephemeral registry: seed, template, local run
        return                  # ...so register nothing rather than fail the boot
    registry.register(
        "tamtree.vector_stores", "myvendor",
        MyVendorAdapter(endpoint=host.setting("TAMTREE_MYVENDOR_URL")),
        plugin="tamtree-vectorstore-myvendor",
    )
```

**Always handle `host is None`.** Ephemeral registries — `tamtree seed`, template
validation, local `tamtree run` — have no service behind them.

| Call | Notes |
|---|---|
| `await host.credential(workspace_id, id)` | Scoped: you cannot read another workspace's credential. `KeyError` when absent. |
| `host.http()` | The egress-policed client. Using a vendor SDK instead bypasses the policy — declare an `egress_allowlist` if you do. |
| `host.object_store()` | `put_bytes` / `get_bytes` / `put_json` / `get_json`. |
| `await host.ledger(UsageEntry(...))` | Best-effort; never raises at you. |
| `host.setting(key)` | **Allowlisted keys only** — anything else is `None`, never an error. |
| `host.db()` | The `AsyncEngine`. **Requires `permissions = ["database"]`.** |

`database` is the one permission that is more than paperwork in practice: a raw
engine can defeat row-level security, so `db()` refuses unless your
`tamtree-plugin.toml` declares it, and the refusal names you. Be honest with
yourself about needing it — a plugin that declares `database` is installable only
on self-host or a verified image, never on Cloud.

## Validate it

```sh
tamtree plugin test path/to/my-guardrail
```

`tamtree plugin test` validates the manifest, then runs the plugin's contract
suite in an isolated subprocess. A bad or missing manifest exits non-zero before
any test runs.

## Live-develop against a running instance

Mount a directory of plugin checkouts and Tamtree editable-installs and loads
each at boot:

```sh
export TAMTREE_DEV_PLUGINS_DIR=/path/to/plugins
```

This is a **development-only** feature: a production boot with
`TAMTREE_DEV_PLUGINS_DIR` set **refuses to start**. Discovery is also gated by
the `TAMTREE_PLUGINS_ALLOWED` allowlist (SEC-G1) — the dev path must not be
bypassable.

## Quarantine

Prompt-bearing content that enters through a plugin — skills from a skill source,
imported agent instructions — is scanned and held in **quarantine until clean**
(D6). A source cannot bypass the scan.

## Upgrading a plugin, honestly

Worth knowing before you ship one, because it shapes how you version.

**A code plugin upgrades with the image.** Discovery is boot-time entry points,
so a new version reaches a running instance only by rebuilding the image (or the
venv) and restarting the workers. There is no hot reload and no auto-update
channel — [SEC-G1](architecture.md) is why: a plugin that could install itself at
runtime would undo the property that plugins come only from what an operator put
in the image.

In practice that means:

- **Self-host:** rebuild, redeploy, restart — three tracked steps now, not a
  manual ceremony. An operator declares the new version in the **plugin set**
  (`POST /api/admin/plugin-set`, owner-only — declaring executes nothing, code
  still arrives at image build), runs `make plugins-recycle` (or a `helm upgrade`
  carrying the new set hash), and reads `tamtree plugin rollout` to confirm every
  component came back running it. Still plan it as a deployment — but one that
  drops no runs: *the process restarts; your service doesn't.* The full flow, and
  why in-flight runs survive, is in
  [Updating plugins without downtime](self-hosting.md#updating-plugins-without-downtime).
  An in-flight run keeps using the code it started with; the next run picks up
  the new version.
- **Cloud:** you do not upgrade a plugin, because in-process plugins are not a
  Cloud mechanism at all — see
  [Cloud extensibility](cloud-extensibility.md). Verified plugins (R7) will move
  with the shared image on Tamtree's release cadence, not yours.

**A declarative extension upgrades by re-import.** Bump `version`, re-import the
package; the server refuses a changed spec whose version did not move
([Changing it later](building-a-plugin.md#changing-it-later)). No restart, and it
works on Cloud. There is no auto-update channel here either — nothing watches a
registry for new versions and applies them. That is a marketplace-track question,
and the version discipline is what keeps it answerable.

So: if what you are building can be a spec, the upgrade story alone is a reason
to keep it one.

## Reference

### The interfaces

Two things to know before reading any entry below.

**Protocols are structural.** There is no base class to inherit and no IDE
"implement members" affordance — your class satisfies the Protocol by having the
right attributes and nothing announces when it does not. This page and the SDK
source are the only discovery paths, which is why the page exists.

**The boot check verifies presence, not shape.** `PluginRegistry.register` runs
`isinstance` against the Protocol, so a missing member is refused at boot and
*named* in the error. A member with the wrong signature passes boot and fails at
use. The `*Contract` base in the last column is what catches that — subclass it,
override its factory, and let mypy see the pair. `tamtree new plugin` renders
both by default for this reason.

**Registry key** is the column people get wrong. Registration always keys on
`getattr(instance, "name", <entry-point name>)`, but three families *resolve* by a
different attribute. Where the two differ, set `name` to the resolving id or every
lookup misses in silence.

| Group | Protocol | Members | Registry key | Contract base |
|---|---|---|---|---|
| `tamtree.nodes` | `Node` | `execute`, `manifest` | `manifest.name` — **set `name` to match** | `NodeContract` |
| `tamtree.knowledge_sources` | `KnowledgeSource` | `fetch`, `kind` | `kind` — **set `name` to match** | `KnowledgeSourceContract` |
| `tamtree.skill_sources` | `SkillSource` | `fetch`, `kind` | `kind` — **set `name` to match** | `SkillSourceContract` |
| `tamtree.guardrails` | `GuardrailDetector` | `check`, `name`, `passes` | `name` (a Protocol member) | `GuardrailDetectorContract` |
| `tamtree.eval_judges` | `EvalJudge` | `name`, `score` | `name` (a Protocol member) | `EvalJudgeContract` |
| `tamtree.embedding_providers` | `EmbeddingProvider` | `dim`, `embed`, `name` | `name` (a Protocol member) | `EmbeddingProviderContract` |
| `tamtree.rerankers` | `Reranker` | `name`, `rerank` | `name` (a Protocol member) | `RerankerContract` |
| `tamtree.memory_stores` | `MemoryStore` | `erase`, `recall`, `write` | the entry-point name | `MemoryStoreContract` |
| `tamtree.vector_stores` | `VectorStoreAdapter` | `capabilities`, `delete`, `dense_search`, `ensure_collection`, `hybrid_search`, `keyword_search`, `upsert` | the entry-point name | `VectorStoreAdapterContract` |
| `tamtree.credential_providers` | `CredentialProvider` | `delete`, `get`, `put` | the entry-point name | `CredentialProviderContract` |
| `tamtree.tools` | `ToolRuntime` | `execute` | the entry-point name | `ToolRuntimeContract` |
| `tamtree.telemetry_exporters` | `TelemetryExporter` | `build`, `name` | `name` (a Protocol member) | `TelemetryExporterContract` |
| `tamtree.credential_types` | *(none — data)* | — | `spec.type`, which must equal it | *(none)* |

⚠️ **`tamtree.tools` gets no boot check.** It is the one live family absent from
the registry's protocol table, so a runtime that does not satisfy `ToolRuntime`
registers happily and fails when something calls it. Its contract suite is not
optional in the way the others' merely are.

#### Signatures

```python
# tamtree.nodes — Node
manifest: ClassVar[NodeManifest]          # a NodeManifest, *not* an ExtensionManifest
async def execute(self, ctx: ExecutionContext) -> dict[str, list[Item]]: ...

# tamtree.knowledge_sources — KnowledgeSource
kind: ClassVar[str]
async def fetch(
    self, config: dict[str, Any], ctx: IngestContext
) -> AsyncIterator[SourceDocument]: ...   # a coroutine RETURNING an iterator (see below)

# tamtree.skill_sources — SkillSource
kind: ClassVar[str]
async def fetch(self, config: dict[str, Any]) -> list[SkillDocument]: ...

# tamtree.guardrails — GuardrailDetector
name: ClassVar[str]
passes: ClassVar[frozenset[Literal["in", "out"]]]
async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict: ...

# tamtree.eval_judges — EvalJudge
name: ClassVar[str]
async def score(
    self, rubric: str, input: str, output: str, context: dict[str, Any]
) -> JudgeScore: ...

# tamtree.embedding_providers — EmbeddingProvider
name: ClassVar[str]
dim: ClassVar[int]                        # per-width pgvector indexes depend on this
async def embed(self, texts: Sequence[str]) -> list[list[float]]: ...

# tamtree.rerankers — Reranker
name: ClassVar[str]
async def rerank(
    self, workspace_id: str, query: str, candidates: list[ScoredChunk],
    *, top_n: int, profile: dict[str, Any] | None,
) -> list[ScoredChunk]: ...               # a subset of candidates, capped at top_n

# tamtree.memory_stores — MemoryStore
async def write(self, workspace_id: str, record: MemoryRecord) -> None: ...
async def recall(
    self, workspace_id: str, scope: str, scope_key: str,
    query_embedding: list[float], k: int,
) -> list[MemoryRecord]: ...
async def erase(self, workspace_id: str, *, scope_key: str | None = None) -> None: ...

# tamtree.vector_stores — VectorStoreAdapter
capabilities: AdapterCapabilities
async def ensure_collection(self, workspace_id: str, kb_id: str, dim: int) -> None: ...
async def upsert(self, workspace_id: str, kb_id: str, chunks: list[Chunk]) -> None: ...
async def delete(
    self, workspace_id: str, kb_id: str,
    *, document_id: str | None = None, chunk_ids: list[str] | None = None,
) -> None: ...
async def dense_search(
    self, workspace_id: str, kb_id: str, embedding: list[float], k: int,
    filters: dict[str, Any] | None = None,
) -> list[ScoredChunk]: ...
async def keyword_search(
    self, workspace_id: str, kb_id: str, query: str, k: int,
    filters: dict[str, Any] | None = None,
) -> list[ScoredChunk]: ...
async def hybrid_search(
    self, workspace_id: str, kb_id: str, query: str, embedding: list[float], k: int,
    filters: dict[str, Any] | None = None,
) -> list[ScoredChunk]: ...               # VectorStoreAdapterBase supplies an RRF default

# tamtree.credential_providers — CredentialProvider
async def get(
    self, workspace_id: str, credential_id: str, *, run_id: str | None = None
) -> dict[str, str]: ...                  # missing credential ⇒ KeyError, by contract
async def put(self, workspace_id: str, credential_id: str, data: dict[str, str]) -> None: ...
async def delete(self, workspace_id: str, credential_id: str) -> None: ...

# tamtree.tools — ToolRuntime
async def execute(
    self, tool: ToolSpec, input: dict[str, Any],
    *, workspace_id: str, idempotency_key: str | None, limits: ToolLimits,
    binary_store: BinaryPutter | None = None,
) -> ToolResult: ...

# tamtree.credential_types — a CredentialTypeSpec value, not a class
CREDENTIAL_TYPE = CredentialTypeSpec(type=..., display_name=..., auth_kind=..., fields=[...])
```

#### Two mistakes that pass boot and fail at use

**`fetch` is a coroutine that returns an async iterator.** The obvious
implementation — `async def fetch(...)` with a bare `yield` — is an async
*generator*, and the caller does `await source.fetch(...)`, which raises
`TypeError: object async_generator can't be used in 'await' expression`. Do the
awaits in the outer coroutine and return an inner generator:

```python
async def fetch(self, config, ctx) -> AsyncIterator[SourceDocument]:
    content_ref = await ctx.put_object(data, "text/plain")

    async def generate() -> AsyncIterator[SourceDocument]:
        yield SourceDocument(uri=..., mime_type=..., content_ref=content_ref)

    return generate()
```

**The canonical-id families need an explicit `name`.** For nodes, knowledge
sources and skill sources, registration and resolution read different attributes
(see the table). Without `name = kind` / `name = MANIFEST.name` the extension
registers under the entry-point name and every lookup by canonical id misses,
with no error at any point.

#### Enumerating without downloading

A source that lists many remote objects should not read them all to list them. A
bucket listing yields keys, a sitemap yields URLs, a glob walk yields paths — in
each case the point of the listing is to *avoid* fetching. Emit those as **child
documents with no `content_ref`**, and a later per-child ingest reads each one:

```python
async def fetch(self, config, ctx) -> AsyncIterator[SourceDocument]:
    for key, etag in await self._list(config):          # metadata only
        await ctx.emit_child(
            SourceDocument(
                uri=f"s3://{config['bucket']}/{key}",
                mime_type=guess_type(key),
                source_kind="s3",                       # who ingests it later
                source_config={"key": key, "etag": etag},
            )
        )

    async def generate() -> AsyncIterator[SourceDocument]:
        return
        yield  # the parent contributes no chunks of its own

    return generate()
```

Three things to know:

- **`source_kind` is required when there is no `content_ref`.** Dispatch keys on
  it, so a discovered child without one is unroutable; `emit_child` refuses it at
  emit time rather than leaving a row stuck at `pending`. It must name a source
  this instance actually serves.
- **`source_config` is yours** — whatever the later fetch needs. The platform
  merges its own keys over it, so you cannot set `content_ref` through it.
- **Emission is idempotent on `(parent, uri)`.** Re-running discovery updates each
  child rather than duplicating it, so a re-sync needs no diffing on your side.
  Deciding what *disappeared* is still yours: only you know what that means for
  your vendor.

`fetch` itself must always yield the **fetched** shape — those documents are parsed
and chunked immediately, so there is nothing to defer to, and one with no
`content_ref` is an error.

### The `ee/` hooks

Four `tamtree.plugins` hooks, registered with `registry.register_hook(...)` rather
than by family. Same boot check, same presence-not-shape caveat.

| Hook | Protocol | Members | Contract base |
|---|---|---|---|
| `auth_provider` | `AuthProvider` | `authenticate`, `routers` | `AuthProviderContract` |
| `workspace_resolver` | `WorkspaceResolver` | `resolve` | `WorkspaceResolverContract` |
| `entitlement_gate` | `EntitlementGate` | `check` | `EntitlementGateContract` |
| `audit_sink` | `AuditSink` | `record` | `AuditSinkContract` |

```python
# AuthProvider
def routers(self) -> list[APIRouter]: ...
async def authenticate(self, request: Request) -> WorkspaceContext | None: ...

# WorkspaceResolver
async def resolve(self, request: Request) -> WorkspaceContext: ...   # raises 401/403

# EntitlementGate
async def check(self, workspace_id: str, feature: str) -> bool: ...  # OSS default: True

# AuditSink
async def record(self, entry: AuditEntry) -> None: ...               # OSS default: audit_log
```

> The member lists in both tables are checked against the live Protocols by
> `packages/server/tests/test_docs_interface_reference.py`, so this page fails CI
> rather than rotting.
