# Extension contracts

Look up what your plugin class must provide for each extension family: which protocol, which members, whether YAML is allowed, and how the registry finds it.

!!! info "Before you start"
    For anyone writing a code plugin. You should have picked a family; if not, start at [Package and share](index.md). Use this page as a reference. Takes about 15 minutes to read.

## What it is

Everything extensible in Tamtree is an entry-point group. There are fifteen, and there are no others. For each group, this page gives the contract: which Protocol you satisfy, which members it wants, which
tiers the family accepts, and what the registry keys your implementation on.

Two things to know before reading any entry.

Protocols are structural. There is no base class to inherit and no IDE
"implement members" affordance: your class satisfies the Protocol by having the
right attributes, and nothing announces when it does not. This page and the SDK source are the only places to find out what is required.

Start-up checks that members exist, not that they have the right shape. `PluginRegistry.register` runs
`isinstance` against the Protocol, so a missing member is refused at boot and
*named* in the error. A member with the wrong signature passes boot and fails at
use. The `*Contract` base in the last column is what catches that: subclass it,
override its factory, and let mypy see the pair. `tamtree new plugin` renders
both by default for this reason.

## The families

The registry key is the column people get wrong. Registration always keys on
`getattr(instance, "name", <entry-point name>)`, but three families *resolve* by a
different attribute. Where the two differ, set `name` to the resolving id or every
lookup misses in silence.

The tier column says which kinds a family accepts, and it is enforced: `tamtree new extension --declarative` refuses a code-only family and
gives the reason. Where a family accepts `declarative`, [the YAML
tier](declarative-extensions.md) is usually the better choice: it installs at
runtime and works on Cloud.

| Group | Protocol | Members | Tier | Registry key | Contract base |
|---|---|---|---|---|---|
| `tamtree.nodes` | `Node` | `execute`, `manifest` | declarative + code | `manifest.name`: **set `name` to match** | `NodeContract` |
| `tamtree.knowledge_sources` | `KnowledgeSource` | `fetch`, `kind` | declarative + code | `kind`: **set `name` to match** | `KnowledgeSourceContract` |
| `tamtree.skill_sources` | `SkillSource` | `fetch`, `kind` | code only | `kind`: **set `name` to match** | `SkillSourceContract` |
| `tamtree.guardrails` | `GuardrailDetector` | `check`, `name`, `passes` | code only | `name` (a Protocol member) | `GuardrailDetectorContract` |
| `tamtree.eval_judges` | `EvalJudge` | `name`, `score` | code only | `name` (a Protocol member) | `EvalJudgeContract` |
| `tamtree.embedding_providers` | `EmbeddingProvider` | `dim`, `embed`, `name` | declarative + code | `name` (a Protocol member) | `EmbeddingProviderContract` |
| `tamtree.rerankers` | `Reranker` | `name`, `rerank` | declarative + code | `name` (a Protocol member) | `RerankerContract` |
| `tamtree.memory_stores` | `MemoryStore` | `erase`, `recall`, `write` | code only | the entry-point name | `MemoryStoreContract` |
| `tamtree.vector_stores` | `VectorStoreAdapter` | `capabilities`, `delete`, `dense_search`, `ensure_collection`, `hybrid_search`, `keyword_search`, `upsert` | code only | the entry-point name | `VectorStoreAdapterContract` |
| `tamtree.credential_providers` | `CredentialProvider` | `delete`, `get`, `put` | code only | the entry-point name | `CredentialProviderContract` |
| `tamtree.tools` | `ToolRuntime` | `execute` | code only | the entry-point name | `ToolRuntimeContract` |
| `tamtree.telemetry_exporters` | `TelemetryExporter` | `build`, `name` | code only | `name` (a Protocol member) | `TelemetryExporterContract` |
| `tamtree.function_providers` | `FunctionProvider` | `credential_types`, `describe`, `invoke`, `limits`, `list_functions`, `name`, `poll` | code only | `name` (a Protocol member) | `FunctionProviderContract` |
| `tamtree.record_sources` | `RecordSource` | `append`, `credential_types`, `find`, `name`, `schema`, `update` | code only | `name` (a Protocol member) | `RecordSourceContract` |
| `tamtree.knowledge_providers` | `KnowledgeProvider` | `capabilities`, `name`, `search` | code only | `name` (a Protocol member) | `KnowledgeProviderContract` |
| `tamtree.document_parsers` | `DocumentParser` | `mime_types`, `name`, `parse` | code only | `name` (a Protocol member) | `DocumentParserContract` |
| `tamtree.chunkers` | `Chunker` | `chunk`, `name` | code only | `name` (a Protocol member) | `ChunkerContract` |
| `tamtree.chunk_enrichers` | `ChunkEnricher` | `enrich`, `name` | code only | `name` (a Protocol member) | `ChunkEnricherContract` |
| `tamtree.query_transforms` | `QueryTransform` | `name`, `transform` | code only | `name` (a Protocol member) | `QueryTransformContract` |
| `tamtree.search_providers` | `SearchProvider` | `credential_type`, `display_name`, `name`, `search` | code only | `name` (a Protocol member) | `SearchProviderContract` |
| `tamtree.curated_backends` | `CuratedBackend` | `id`, `limits`, `presets`, `resolve_binary` | code only | the entry-point name, which must equal `id` | `CuratedBackendContract` |
| `tamtree.credential_types` | *(none: data)* | none | declarative + code | `spec.type`, which must equal it | *(none)* |
| `tamtree.credential_setup` | `CredentialSetupProvider` | `credential_types`, `name`, `render` | code only | `name` (a Protocol member) | `CredentialSetupProviderContract` |

Two groups carry no extension family and are not in the table:

- `tamtree.plugins` carries for a *conditional* registration: a
  `register(registrar)` callable rather than an entry point naming an instance.
  The callable receives a [`PluginRegistrar`](#reach-host-resources-with-registrarhost).
  The [`ee/` hooks](#the-ee-hooks) below also travel through this group, but only
  from the application's own packages; a plugin cannot register one.
- `tamtree.model_providers` is reserved for Tamtree's own model support, and is refused if you use it.
  Chat models are served by a `ModelProfile` over LiteLLM, and no in-process case
  for a chat model exists. `tamtree.embedding_providers` and `tamtree.rerankers`
  are the two families that *do* have one (a bundled ONNX model, a local runtime),
which is why they exist and this does not.

**Triggers are the one family stated only in the prose matrix.** A trigger is a
`NodeManifest.kind`, not an entry-point group, so it has no row here. Its
declarative half is the `Node` resource's `trigger` block , 
[polling triggers](declarative-extensions.md#react-to-the-vendor-a-polling-trigger).

⚠️ **`tamtree.tools` gets no boot check.** It is the one live family absent from
the registry's protocol table, so a runtime that does not satisfy `ToolRuntime`
registers happily and fails when something calls it. Its contract suite is not
optional in the way the others' merely are.

## Signatures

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

# tamtree.function_providers — FunctionProvider
name: ClassVar[str]
credential_types: ClassVar[tuple[str, ...]]  # the connection types it accepts
def limits(self) -> ProviderLimits: ...      # save-time validation trusts these
async def list_functions(
    self, conn: FunctionConnection, *, region: str | None, cursor: str | None
) -> FunctionPage: ...
async def describe(self, conn: FunctionConnection, ref: FunctionRef) -> FunctionSummary: ...
async def invoke(
    self, conn: FunctionConnection, ref: FunctionRef, call: Invocation
) -> FunctionReply | Accepted | PollHandle: ...  # a function error is a reply, not a raise
async def poll(self, conn: FunctionConnection, handle: PollHandle) -> PollStatus: ...

# tamtree.record_sources — RecordSource
name: ClassVar[str]                          # what a Records step's `source` names
credential_types: ClassVar[tuple[str, ...]]  # the connection types it accepts
async def schema(self, ctx: ExecutionContext, location: Mapping[str, Any]) -> RecordSchema: ...
async def find(
    self, ctx: ExecutionContext, location: Mapping[str, Any], query: RecordQuery,
    *, key_column: str | None = None,
) -> list[Record]: ...  # apply_query(records, query) if you cannot filter server-side
async def update(
    self, ctx: ExecutionContext, ref: RecordRef, fields: Mapping[str, Any],
    *, expect: Mapping[str, Any] | None = None, marker: RecordMarker | None = None,
) -> Record: ...  # expect -> RecordConflict when a value changed; keep marker out of fields
async def append(
    self, ctx: ExecutionContext, location: Mapping[str, Any], fields: Mapping[str, Any],
    *, key_column: str | None = None,
) -> Record: ...

# tamtree.knowledge_providers — KnowledgeProvider (a KB whose storage you own)
name: ClassVar[str]                          # what a KB's `provider` names
capabilities: ProviderCapabilities           # hybrid, rerank, filters, acl, ingest, sync, …
async def search(self, request: RetrievalRequest) -> RetrievalPayload: ...
#   unreachable store -> raise StoreUnavailableError, never return an empty result
#   optional, asked for with isinstance: ProviderConfigurable.for_config, Ingestable.ingest,
#   Syncable.sync/sync_status, Deletable.delete, HealthCheckable.health

# ingest and query stages (ADR D2) — the engine owns the order: parse → chunk →
# enrich → embed → write; a stage never reorders, only fills its slot.
# tamtree.document_parsers — DocumentParser
name: ClassVar[str]; mime_types: ClassVar[tuple[str, ...]]   # "*/*" for anything
async def parse(self, data: bytes, mime_type: str, filename: str, ctx: PipelineContext) -> list[Block]: ...
# tamtree.chunkers — Chunker
name: ClassVar[str]
async def chunk(self, blocks: list[Block], config: ChunkerConfig) -> list[ChunkDraft]: ...
# tamtree.chunk_enrichers — ChunkEnricher (keep every chunk, in order; may add is_synthetic ones)
name: ClassVar[str]
async def enrich(self, doc: DocumentInfo, chunks: list[ChunkDraft], ctx: PipelineContext,
                 params: dict[str, Any]) -> list[ChunkDraft]: ...  # embed_text: embedded, not shown
# tamtree.query_transforms — QueryTransform
name: ClassVar[str]
async def transform(self, query: str, history: list[ConversationTurn], ctx: PipelineContext,
                    params: dict[str, Any]) -> list[QueryVariant]: ...
# tamtree.search_providers — SearchProvider (behind the built-in web_search tool)
name: ClassVar[str]             # the provider's id
display_name: ClassVar[str]     # shown in "Set up web search: add a … API key"
credential_type: ClassVar[str]  # a workspace holding one of these has web search set up
async def search(
    self, query: str, k: int, *, credential: Mapping[str, str], http: SafeHttpClient,
) -> list[SearchResult]: ...  # at most k, absolute URLs; SearchProviderError on failure

# tamtree.credential_types — a CredentialTypeSpec value, not a class
CREDENTIAL_TYPE = CredentialTypeSpec(type=..., display_name=..., auth_kind=..., fields=[...])
#   optional: setup=[CredentialSetupStep(...), ...] — see "Declaring setup steps"

# tamtree.credential_setup — CredentialSetupProvider
name: ClassVar[str]                          # what a step's `provider` names
credential_types: ClassVar[tuple[str, ...]]  # the types whose steps may name it
async def render(
    self, ctx: SetupContext, step_id: str, choice: str | None
) -> list[SetupBlock]: ...  # ctx carries non-secret fields only; unknown step -> []
```

An OAuth2 type whose vendor names the client id something other than
`client_id` sets `client_id_param` (2.4.0). TikTok's `client_key` is one. The
stored field is still `client_id`; only the name sent in the authorize query and
the token-endpoint form changes. A field with a `default` should be
`required=False`: the server fills blanks with the default on create, and the
studio form will not save while a required field is empty.

### Declaring setup steps

A credential type that is more than one form, such as save, then create
something in the vendor's console, then paste a value back, declares its setup
as ordered steps on `CredentialTypeSpec.setup`. Every type gets steps: one
that declares none gets a single **create** step with all of its fields, plus a
**Connect your account** step when `auth_kind` is `oauth2`.

- **`stage`**: a `create` step renders on the new-credential form, before the
  credential exists. A `setup` step renders after the save, so it can show a
  value only the saved credential has, such as a `generated` field. Every
  create step comes before every setup step.
- **`fields`**: which of the spec's fields the step collects. Each
  non-generated field belongs to exactly one step. On create, only the fields
  of create steps are required; a later step's required field is what the
  listing's **Finish setup** is waiting for.
- **`blocks`**: static guidance from a closed set: `text`, `value`, `command`
  (with its `placeholders`), `link` (`https:` only), `download`, `notice` and
  `howto`. `{field_name}` and `{credential_id}` are filled in from the stored,
  non-secret values. This half works on both carriers, a template package
  included.
- **`provider`** and **`choice`**: guidance that must be computed comes from a
  `tamtree.credential_setup` provider, asked with the user's current `choice`
  (a radio the step shows). A step naming a provider that is missing, or that
  does not list the step's type, stops the boot. A later step of the same
  provider that has no choice of its own is asked with the earlier step's.
- **`choice.field`**: set it to one of the spec's fields to store the choice
  on the credential, so the step opens on what was last chosen. The field
  must not be `secret`, `generated` or `required`, and no step lists it in
  `fields`. Your provider also reads it from `ctx.public_fields`. Leave it
  unset and the choice lasts only as long as the page.
- **`action`**: `authorize` (an OAuth sign-in) or `test` (the credential's
  Test). `done_when` follows from the step unless you set it.
- **What a saved field shows.** On the edit page a plain field is filled with
  its stored value, a `secret` one shows only as dots, and one marked
  `masked=True` (not a secret, but not for display either, like an AWS Role
  ARN) shows as dots plus its last four characters.

## Two mistakes that pass boot and fail at use

**`fetch` is a coroutine that returns an async iterator.** The obvious
implementation (`async def fetch(...)` with a bare `yield`) is an async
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

## Enumerating without downloading

A source that lists many remote objects should not read them all to list them. A
bucket listing yields keys, a sitemap yields URLs, a glob walk yields paths: in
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

- `source_kind` is required when there is no `content_ref`. Dispatch keys on
  it, so a discovered child without one is unroutable; `emit_child` refuses it at
  emit time rather than leaving a row stuck at `pending`. It must name a source
  this instance actually serves.
- **`source_config` is yours**: whatever the later fetch needs. The platform
  merges its own keys over it, so you cannot set `content_ref` through it.
- Emission is idempotent on `(parent, uri)`. Re-running discovery updates each
  child rather than duplicating it, so a re-sync needs no diffing on your side.
  Deciding what *disappeared* is still yours: only you know what that means for
  your vendor.

`fetch` itself must always yield the **fetched** shape: those documents are parsed
and chunked immediately, so there is nothing to defer to, and one with no
`content_ref` is an error.

## Reach host resources with `registrar.host`

A plugin that needs a credential, an HTTP client, the object store or the usage
ledger gets them from **`registrar.host`**: the reason an adapter no longer has
to live inside `packages/server` to be useful. A `register` function receives a
`PluginRegistrar` (contracts 2.0): `host`, and `register(group, name,
implementation)`, bound to your plugin's manifest, so there is no `plugin=`.

```python
from tamtree_plugin_sdk import PluginRegistrar

def register(registrar: PluginRegistrar) -> None:
    host = registrar.host
    if host is None:            # ephemeral registry: seed, template, local run
        return                  # ...so register nothing rather than fail the boot
    registrar.register(
        "tamtree.vector_stores", "myvendor",
        MyVendorAdapter(endpoint=host.setting("TAMTREE_PLUGIN_MYVENDOR_ENDPOINT")),
    )
```

Test it without a registry: pass `tamtree_plugin_sdk.testing.RecordingRegistrar()`
and assert on `registrar.get(group, name)`.

**Always handle `host is None`.** Temporary registries (`tamtree seed`, template
validation, local `tamtree run`) have no service behind them.

| Call | Notes |
|---|---|
| `await host.credential(workspace_id, id)` | Scoped: you cannot read another workspace's credential. `KeyError` when absent. |
| `host.http()` | The egress-policed client. Using a vendor SDK instead bypasses the policy: declare an `egress_allowlist` if you do. |
| `host.object_store()` | `put_bytes` / `get_bytes` / `put_json` / `get_json`. |
| `await host.ledger(UsageEntry(...))` | Best-effort; never raises at you. |
| `host.setting(key)` | **Allowlisted keys only**: anything else is `None`, never an error. Declare yours in the manifest ([declared settings](manifest-and-capabilities.md#declared-settings)). |
| `host.db()` | The `AsyncEngine`. **Requires `permissions = ["database"]`.** |

`database` is the one permission that is more than paperwork in practice: a raw
engine can defeat row-level security, so `db()` refuses unless your
`tamtree-plugin.toml` declares it, and the refusal names you. Be honest with
yourself about needing it: a plugin that declares `database` is installable only
on self-host or a verified image, never on Cloud.

## The `ee/` hooks

Five **application** hooks, registered by the application with
`registry.register_hook(...)` rather than by family. Same boot check, same
presence-not-shape caveat. Since contracts 2.0, when the SDK was separated from the kernel, they are not part of the plugin contract: their Protocols live in the kernel (`tamtree_kernel.hooks`), their
contract bases in `tamtree_kernel.testing`, and a plugin's registrar refuses
`register_hook` by name. They are listed here for `ee/` and self-hosters, who
implement them in the application.

| Hook | Protocol | Members | Contract base |
|---|---|---|---|
| `auth_provider` | `AuthProvider` | `authenticate`, `routers` | `AuthProviderContract` |
| `workspace_resolver` | `WorkspaceResolver` | `resolve` | `WorkspaceResolverContract` |
| `entitlement_gate` | `EntitlementGate` | `check` | `EntitlementGateContract` |
| `audit_sink` | `AuditSink` | `record` | `AuditSinkContract` |
| `authorization_policy` | `AuthorizationPolicy` | `grants`, `resource_scoped` | `AuthorizationPolicyContract` |
| `promotion_approver` | `PromotionApprover` | `review` | `PromotionApproverContract` |
| `workspace_span_router` | `WorkspaceSpanRouter` | `span_processors`, `wants_content` | `WorkspaceSpanRouterContract` |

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

# AuthorizationPolicy
resource_scoped: bool                                                # False: grants never vary by project
async def grants(self, workspace_id: str, user_id: str, role: str | None) -> Grants: ...
                                                                     # OSS default: the fixed-role table

# PromotionApprover: asked only after every evaluation gate passed; False holds
# the candidate at pending_gate (licensing S6)
async def review(self, review: PromotionReview) -> bool: ...        # OSS default: True

# WorkspaceSpanRouter: asked once after the extension boots, and on every span;
# both synchronous. Processors are added beside the operator's pipeline
def span_processors(self) -> list[Any]: ...                         # OSS default: []
def wants_content(self, workspace_id: str) -> bool: ...              # OSS default: False
```

`AuthorizationPolicy` only says what a member holds. The core evaluates every
request from the `Grants` it returns, so a policy cannot widen a decision the
evaluator would refuse.

An application extension registers its policy in `on_api_boot`. The
permissions that policy grants, and the rule for each route the extension
mounts under `/api/x/{name}`, come from `ApplicationExtension.authorization()`,
which the core reads before its permission catalogue closes:

```python
ExtensionAuthorization(
    permissions=(ExtensionPermission("use:things", "workspace", "Things", "Open a thing."),),
    routes=(ExtensionRoute("GET", "/things/{thing_id}", "use:things"),),
    path_params={"thing_id": None},   # a core resource type, or None
)
```

A route without a row is refused. With `min_role`, a permission is also held
by that fixed role and every role above it; without it, only the policy grants
it.

The core writes a generic audit row for every successful change made through a
route. A handler that writes its own, richer row in the same transaction sets
`audited_by_handler=True` on the route's row, and the generic row is skipped.

> The member lists in both tables are checked against the live Protocols by
> `packages/server/tests/test_docs_interface_reference.py`, so this page fails CI
> rather than rotting, including when a family or hook is added with no entry
> here at all, which is the failure nobody notices.

## Quarantine

Content that ends up in a prompt and enters through a plugin, such as skills from a skill source or imported agent instructions, is scanned and kept in quarantine until it is clean. No source can skip the scan, whatever family it belongs to.

## Next

- [Code plugins](plugins.md): the walkthrough that uses these contracts.
- [Manifest and capabilities](manifest-and-capabilities.md): the `kinds` and
  `permissions` you must declare for the group you register into.
- [Versioning and compatibility](versioning.md): what happens to
  these contracts across a Tamtree upgrade.
