# Building a plugin

`docs/building-a-package.md` covers **template packages** — flows, agents,
policies, the things a workspace imports. This page covers **extensions**: new
behaviour behind one of Tamtree's SDK contracts.

There are two tiers, and choosing wrongly costs more than it looks like it
should, so start here.

## Which tier

| | Declarative | Code |
|---|---|---|
| You write | YAML in a template package | a Python class behind an SDK Protocol |
| Installed by | a workspace admin, at runtime | an operator, into the image |
| Restart | no | yes — discovery is boot-time |
| Runs on Tamtree Cloud | ✅ it is data | ⛔ self-host / verified image (SEC-G1) |
| Reach | whatever the generic runtime expresses | anything Python can do |

**Start declarative.** If your extension is a REST endpoint, an auth shape, and a
mapping from the response to records, a spec expresses it — and a spec installs
anywhere, Cloud included, with nobody's help. Reach for the code tier when a spec
genuinely cannot carry it: a vendor SDK, pagination the runtime does not model,
an in-process model, index lifecycle management.

Which families accept which tier is the capability matrix in
[§17.8](architecture.md), and it is enforced rather than documented: `tamtree new
extension --declarative --family vector_stores` refuses, and says why.

---

# The code tier, walked through

The worked example is the real one:
[`plugins/tamtree-vectorstore-qdrant/`](https://github.com/tamtree/tamtree/tree/main/plugins/tamtree-vectorstore-qdrant).
It ships in the product, and it was moved out of `packages/server` specifically to
prove these contracts are sufficient — the existing conformance suite runs against
it with no assertion changed. Everything below is that plugin.

## 1. Start from the scaffold

```sh
tamtree new plugin acme-vectorstore --family vector_stores
```

It renders the whole distribution: `pyproject.toml` with the entry point, a
`tamtree-plugin.toml` with minimal permissions, a stub implementing the family's
Protocol with a declared `ExtensionManifest`, and a contract-test subclass. Two
traps that pass boot and fail at use are already avoided in the stub; both are
explained in [the interface reference](plugins.md#the-interfaces).

## 2. The manifest, and what it costs you

`tamtree-plugin.toml` lives **inside the import package**, not next to
`pyproject.toml` — that is where `importlib.resources` finds it in an installed
wheel. Qdrant's:

```toml
[plugin]
name = "tamtree-vectorstore-qdrant"
version = "0.1.0.dev0"
kinds = ["vector_store", "plugin"]

[capabilities]
permissions = ["network", "secrets"]

[contracts]
sdk = "^1.0"
```

Three things worth knowing, all of which refuse the boot when wrong:

- **`kinds` must cover every group you register into.** Qdrant declares two:
  `vector_store` because that is what it is, and `plugin` because its
  registration is *conditional* and therefore goes through a
  `register(registry)` callable in `tamtree.plugins` rather than a family entry
  point naming an instance.
- **`permissions` are an install-time declaration, not a runtime jail.** What
  they buy is that the inventory and the marketplace listing tell the truth.
  `database` is the exception that bites: `host.db()` refuses without it.
- **No `egress_allowlist` here, deliberately.** An allowlist names hosts the
  plugin may reach, and Qdrant's endpoint is whatever the operator configured —
  there is no host to name at authoring time. A placeholder would look like a
  control while permitting nothing real.

## 3. Declare an `ExtensionManifest`

The plugin manifest describes the *package*. An `ExtensionManifest` describes the
*extension* — the fields a user fills in, the credential it needs, the copy the
picker renders. Without one your extension appears in `/api/extensions` as a bare
name with nowhere for its configuration to live.

```python
class QdrantAdapter(VectorStoreAdapterBase):
    name = "qdrant"
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="qdrant",                       # must equal the registered name
        display_name="Qdrant",
        group_label="Bring your own",
        badges=["local hybrid (RRF)", "filter-grade keyword"],
        params=[ParamField(name="url", label="Endpoint", type="string", required=True)],
    )
```

Note the badges. Qdrant's keyword path is filter-grade, not BM25, and hybrid is
fused in-process rather than natively — a user choosing a store deserves to know
that before they index a corpus into it. A manifest that flatters the extension is
worse than none.

It is a plain class attribute, read reflectively, and **not** a member of the
family Protocol: `runtime_checkable` would make it mandatory and refuse every
implementation written before manifests existed.

## 4. Reach the platform through `registry.host`

This is the change that makes extraction possible at all. Before it, an adapter
needed configuration handed to it by boot code, which meant living inside
`packages/server`. Now it asks:

```python
def register(registry: PluginRegistry) -> None:
    host = registry.host
    if host is None:                       # ephemeral registry: seed, template, local run
        return
    url = host.setting("TAMTREE_QDRANT_URL")
    if not url:                            # not configured — the default, not an error
        return
    try:
        import qdrant_client                # noqa: F401
    except ImportError:                     # installed some other way, without the extra
        return
    registry.register(
        GROUP_VECTOR_STORES, "qdrant",
        QdrantAdapter(url, host.setting("TAMTREE_QDRANT_API_KEY") or None),
        plugin="tamtree-vectorstore-qdrant",
    )
```

**Three quiet returns, and each is load-bearing.** `tamtree seed`, template
validation and local `tamtree run` build registries with no service behind them —
raising there breaks commands that never touch a vector store. An unset URL is the
normal case for most installs. And an `ImportError` at boot is a worse failure
than an absent adapter.

`host.setting()` reads an **allowlist**; anything else returns `None` rather than
raising. See [the host services table](plugins.md#reach-host-resources-with-registryhost).

## 5. Test it against the contract

```sh
tamtree plugin test .
```

The boot-time `isinstance` check verifies member **presence** only — a method with
the wrong signature passes boot and fails at use. The contract-test subclass, plus
mypy over it, is what verifies shape. Qdrant's real acceptance is the shared
`test_vectorstore_conformance.py`, parametrized over pgvector and Qdrant with no
store-specific assertions, including `test_tenant_leakage_impossible`.

Tenant isolation is worth dwelling on if you are writing a store adapter. Postgres
RLS does not reach an external service, so Qdrant carries isolation in the
collection namespace: one collection per `(workspace, kb)`, named
`tt-{workspace_id}-{kb_id}`. A caller scoped to workspace B who forges A's `kb_id`
addresses a collection that was never created — every read `[]`, every write a
no-op. Whatever mechanism you choose, the conformance suite will ask you to prove
it.

## 6. Publish it as an extra

First-party plugins live in [`plugins/`](https://github.com/tamtree/tamtree/tree/main/plugins),
a sibling of `packages/`, and ship as optional extras:

```sh
pip install "tamtree-server[qdrant]"
```

**Not in the default install** — that is what keeps the microkernel claim literally
true, and import-linter Rule 7 enforces the other half: no core package may import
anything under `plugins/`. Your own plugin publishes to PyPI instead; operators
install it at image-build time and name it in `TAMTREE_PLUGINS_ALLOWED` (see
[self-hosting](self-hosting.md#installing-plugins)).

---

# The declarative tier, walked through

```sh
tamtree new extension acme-tickets --declarative --family knowledge_sources
```

One YAML file, no Python, installable at runtime on Cloud. The worked example is
the `acme-tickets` knowledge source in
[`examples/packages/support-triage-suite/`](https://github.com/tamtree/tamtree/tree/main/examples/packages/support-triage-suite).

```yaml
apiVersion: tamtree.dev/v1
kind: KnowledgeSource
metadata:
  name: acme-tickets
spec:
  kind: acme-tickets              # the source_kind documents reference
  display_name: Acme Tickets
  version: 1                      # bump on every change (see "Changing it later")
  params:                         # the config form, same fields as a node's
    - {name: project, label: Project, type: string, required: true}
  credentials:
    - {type: api_key}             # declared here, bound at install
  operation:                      # interpreted by the generic §17.3 runtime
    url: https://api.acme.example/v2/projects/{param.project}/tickets
    auth: {kind: bearer, credential_field: api_key}
    pagination: {mode: cursor, cursor_param: cursor, cursor_path: meta.next_cursor}
    response: {format: json, record_path: data.items}
  records:                        # one record -> one indexable document
    id_key: id
    embed_keys: [subject, body]
    metadata_keys: [status, priority]
```

## What is checked, and when

Everything above is validated **when the spec is parsed**, not when it runs —
which matters, because the alternative is a confusing runtime error on somebody
else's instance days after install:

- every `{param.x}` must name a declared param;
- `{credential.y}` requires a declared credential;
- a `{credential.*}` in the URL's **scheme or host** is refused outright — a
  redirect or a typo there would exfiltrate the secret itself;
- `{{` and `}}` escape literal braces, and a stray brace is an error rather than
  text that reaches the wire looking substituted.

## Give a field a real dropdown

A param whose choices come from the vendor — "which project", "which channel" —
declares how to fetch them instead of asking the user for an opaque id:

```yaml
  params:
    - name: project
      label: Project
      type: options
      load_options:
        operation:
          url: https://api.acme.example/v2/projects
          response: {record_path: values}
        value_key: id           # the record field stored in the config
        label_key: name         # the record field the user reads
```

The form posts its **current values** to resolve it, so one field can depend on
an earlier answer:

```yaml
    - name: board
      label: Board
      type: options
      load_options:
        operation: {url: "https://api.acme.example/v2/projects/{param.project}/boards"}
        value_key: id
        label_key: name
```

Pick a different project and the board list re-fetches; type in an unrelated
field and it does not. `{param.x}` must name a declared param, checked when the
spec is parsed like everywhere else. Pagination is capped at three pages — a list
that long wants a searchable field, not more pages — and the response is capped
at 500 options. Records missing `value_key` or `label_key` are skipped and
*counted*, and the count is shown, because a silently short list sends you
looking in the wrong place. So does an empty one after a failed fetch, which is
why a failure renders as an error and never as an empty dropdown.

`load_options_method` still exists and is not deprecated: it names a loader
compiled into Tamtree's own frontend, which is the right tool for listing
Tamtree's own objects (`listKnowledgeBases`). `load_options` is the tool for
listing the vendor's. Static `options` beat both.

## See a response before you ship it

Press **Test connection** on the source's config form, or call the endpoint
directly:

```sh
curl -X POST /api/extensions/knowledge_sources/acme-tickets/probe \
  -d '{"config": {"project": "SUP"}, "credential_id": "..."}'
```

It runs **your operation**, one page, through the same runtime an ingest uses —
not a separate validator that could disagree with it — and hands back up to five
records:

```json
{"ok": true, "status": 200, "record_count_on_page": 37,
 "sample_records": [{"id": 1, "subject": "..."}]}
```

Get `record_path` wrong — everybody does, the first time — and it says so with
the keys that are actually there:

```json
{"ok": false, "status": 200,
 "detail": "response: record_path 'data.items' does not resolve — no 'data' in
            the response (available keys there: meta, results)"}
```

Pagination is forced to one page, so testing a source configured for ten makes
exactly one request. The URL goes through the same egress policy a real run
does: a probe is a normal call, not a way around it, and a private-range address
is refused here too. Samples are capped at five records and 16 KiB, with a
trailing `"...truncated"` marker when the list was shortened — never silently.

## React to the vendor: a polling trigger

An action node runs when a flow reaches it. A **trigger** starts the flow — and
for most integrations that is where the value is. Give a `Node` resource a
`trigger` block instead of an `operation` and it lands on the palette as a
trigger:

```yaml
apiVersion: tamtree.dev/v1
kind: Node
metadata:
  name: acme-new-tickets
spec:
  kind: custom.acme-new-tickets
  display_name: New Acme ticket
  version: 1
  params:
    - { name: project, label: Project, type: string, required: true }
  trigger:
    operation:
      url: https://api.acme.example/v2/projects/{param.project}/tickets
      response: { record_path: data.items }
    interval_s: 300
    dedupe_key: id            # required — there is no keyless trigger
    cursor:                   # optional; omit for dedupe-only
      mode: newest_seen
      record_field: updated_at
      request_param: since
```

`dedupe_key` names the field that identifies a record across checks. It is
required because the fallback — hashing the whole record — re-fires whenever any
field changes, which is how a polling integration becomes a notification storm.

`cursor` is the efficient half, not the correct half. Without it every check
re-fetches the same window and drops what it has seen, which is right but
wasteful on a large feed. With `newest_seen`, the highest `record_field` seen so
far is sent back as `request_param` on the next check, so the vendor returns less.

### What you inherit, and what you cannot ask for

Everything that makes polling safe is the platform's and applies unchanged: the
first check **baselines** (it records what is there and starts nothing, so
activating over a feed of 10,000 rows does not start 10,000 runs), the newest
5,000 keys are remembered, a check returning more than that is refused rather
than tracked unreliably, *once per new item* is capped at 25 runs per check, a
failed check is recorded on the trigger and retried next interval, and every
request goes through the same egress policy as everything else.

`interval_s` is **clamped** to the instance minimum rather than refused — the
interval is yours, but the floor is the operator's.

Four things are deliberately not expressible in v1:

| Not available | Why |
|---|---|
| Backfill | The first check always baselines. Making that conditional would turn a guarantee into "unless the package asked otherwise". |
| REST hooks / subscribe-unsubscribe | Receiving a vendor callback safely needs an identity to point them at and a secret to verify with — that is not a field in a schema. |
| Opaque server cursors | Their expiry and gap behaviour are vendor-specific; that is the code tier's job. |
| Per-record transforms | Reshaping what fired is the flow's job. A trigger that also transformed would be two things. |

Test a trigger's operation with the same **Test** button an action node has — it
runs one page and shows you the records. It does not fire the trigger, so testing
never starts a run.

## Install it

```sh
tamtree template package .
tamtree template install <package>      # into any workspace
```

The import pipeline secret-scans the package, installs it as a draft, asks for the
credential the resource declared, and gates promotion. Then the source is
selectable when creating a KB, and the studio renders its `params` through the
generic config form — **no source-specific frontend code**, which is the payoff of
one manifest shape across both tiers.

## Changing it later

Every edit to a published spec carries a **version bump**. Change anything —
the URL, the pagination mode, the record mapping — and raise `version`; the
server refuses (422) a changed spec whose version stayed put, whether it arrives
over the API, over git sync or in a re-imported package. The message names the
installed version and the one to bump to.

Two things this deliberately does *not* do. It does not auto-bump: a server that
quietly renumbers your file legitimizes the exact silent mutation the rule exists
to surface. And it does not treat formatting as change — comparison is over the
validated spec, so reordering keys or writing out a default costs you nothing.

A republish with identical content at a higher version is fine. Going *down* is
never allowed, even with identical content, because consumers record the version
they ran against and a version that moves both ways makes that record useless.
Recording is all it is today: a flow or an ingest run notes the version it
resolved, but nothing pins to one — per-use pinning is a marketplace-track
question, and recording keeps it answerable.

## Clashes

A declarative extension may not shadow a code plugin of the same name: the install
is refused with a 422 naming the plugin. Code wins because an operator-installed
plugin is a more privileged, more deliberate act than a row of tenant data — but
the clash is always surfaced, never silent.

(Credential types are the deliberate exception: there a clash is an *error* for
both carriers, because neither is more authoritative and a silently shadowed type
would put a user's secret in a differently-shaped record than the form they
filled in.)

## Outgrowing the declarative tier

A spec is the right home right up until it is not. Eject when you need something
the generic runtime does not carry:

- **it is not a REST call** — a vendor SDK, a database wire protocol, S3;
- **it needs a library** — a signature scheme, an OAuth refresh dance, a parser;
- **the data needs work on the way through** — reshaping, joining two calls,
  anything the response mapping cannot express.

Inverted, that is n8n's one-sentence rule: if it is an HTTP request with config
in and records out, keep the spec, because a spec needs no release to change.

```sh
tamtree extension eject --family knowledge_sources --name acme-tickets \
  --file knowledge-sources/acme-tickets.yaml --out ./acme-tickets
```

You get the same package `tamtree new plugin` scaffolds — same manifest, same
entry point, same conformance suite — **pre-filled**: your `ExtensionManifest`
copied across with `tier` flipped to `code` and the version carried over, the
`HttpOperationSpec` embedded as a module-level `SPEC`, and `fetch`/`execute`
written out against it, including the record mapping spelled out in Python
rather than interpreted. Read it, then change it.

`--file` reads the resource YAML; `--workspace <id>` reads an installed row.
Both go through one renderer, so they cannot produce different packages.

**The conversion is one-way.** Nothing reads the ejected Python back into a
spec, and nothing will — round-tripping would mean the code has to stay
expressible as a spec forever, which is the constraint you just left. Eject does
not delete the resource either: installs that already resolve it keep working
until you retire it deliberately (the generated `README.md` says how, and in
what order).

**The parity test is the safety net.** `tests/test_parity.py` freezes what the
*declarative* runtime produced for a sample record, computed at eject time by
the runtime your extension was actually running under. That is what makes
"behaviour-identical on day one" a checkable claim rather than a hope: keep it
passing while you refactor, and change it deliberately when you change behaviour
on purpose.

---

## A second code-tier example: in-process embeddings

[`plugins/tamtree-embeddings-fastembed/`](https://github.com/tamtree/tamtree/tree/main/plugins/tamtree-embeddings-fastembed)
is worth reading beside the Qdrant one, because it earns the code tier for a
different reason and ends up simpler in every dimension.

Qdrant needs code because it talks to a service in a shape the declarative HTTP
runtime cannot express. This one needs code because there is **nothing to talk
to**: the model is an ONNX graph loaded into the worker process. A declarative
`ModelProfile` is a provider, a model name and an endpoint — and there is no
endpoint, so the declarative tier is not slower here, it is simply unable.

Three things it shows that Qdrant does not:

- **A plugin can declare no permissions at all.** Its `tamtree-plugin.toml` has
  `permissions = []`, and that is the honest answer: nothing is reached, nothing
  is read, nothing is stored. A reviewer can confirm the whole security posture
  from one line, which is a property worth designing *for* rather than
  discovering afterwards.
- **A declared plugin setting, rather than a settings-allowlist entry.**
  `TAMTREE_PLUGIN_TAMTREE_EMBEDDINGS_FASTEMBED_CACHE` is declared in
  `[capabilities] settings` and resolved from the process environment. ⚠️ The
  prefix comes from `plugin_settings_prefix(name)` and is derived from the
  **distribution** name, so it carries `TAMTREE_` twice — a non-namespaced key
  is refused at boot, so this is not a free choice. Never add such a key to
  core's `Settings`; a test asserts none is there.
- **Registration that needs no host.** Qdrant returns early when
  `registry.host` is `None`, because it has settings it cannot function without.
  This one registers anyway: an ephemeral registry (`seed`, template validation,
  a local `run`) can hold a working provider, and the cache directory falls back
  to the runtime's own default. Ask for a host when you genuinely need one.

Its `register()` returns quietly when the extra is absent, which is the same
shape Qdrant uses and the reason a default install can boot with neither: an
absent provider simply does not appear in the inventory, and the picker renders
from the inventory.

---

## Reference

- [Plugins](plugins.md) — the author kit, `registry.host`, and the full
  per-protocol interface reference.
- [Cloud extensibility](cloud-extensibility.md) — why the tier split falls where
  it does.
- [Self-hosting](self-hosting.md#installing-plugins) — the operator's side.
- [Building a package](building-a-package.md#shipping-a-second-version) — how the
  two tiers upgrade, and why it should shape which one you pick.

### Prior art

The two-tier split is not novel, and the places it was taken from are worth
reading if you are designing an extension rather than writing one:

- **Zapier** — trigger-first, with a one-way Visual Builder → CLI conversion.
  That conversion is the direct precedent for
  [eject](#outgrowing-the-declarative-tier), and the reason it is one-way.
- **n8n** — the declarative/programmatic node split, and the community-node rule
  of *zero external runtime dependencies* that the R7 criterion adopts.
- **Airbyte** — the low-code connector spec (declarative streams, pagination
  strategies, incremental sync), which is what a `trigger` cursor is a much
  smaller version of.
