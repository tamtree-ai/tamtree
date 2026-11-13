# Manifest and capabilities

Declare your plugin's package details, permissions and settings in `tamtree-plugin.toml`, and describe each extension's settings form with an `ExtensionManifest`.

!!! info "Before you start"
    For code plugin authors. You should have a package and a class, and now need to declare them. Takes about 20 minutes.

## What it is

A plugin has two manifests, and mixing them up is the most common source of confusion in this section:

| | `tamtree-plugin.toml` | `ExtensionManifest` |
|---|---|---|
| Describes | the **package**: its version, contracts, capabilities | the **extension**: the fields a user fills in |
| Written in | TOML, one per distribution | Python, one per implementation class |
| Read by | the registry, at boot | the studio, when someone configures your extension |
| Missing it | the plugin is **refused** | the extension appears as a bare name with nowhere for its config to live |

```mermaid
flowchart LR
    T["tamtree-plugin.toml<br/>the package"] -- "read when Tamtree starts" --> R["Registry"]
    E["ExtensionManifest<br/>each extension class"] -- "read when someone<br/>sets it up" --> S["Settings form in the app"]
```

## `tamtree-plugin.toml`

```toml
[plugin]
name = "acme-tamtree-ext"
version = "1.0.0"
kinds = ["guardrail"]
license = "Apache-2.0"           # optional, marketplace metadata
publisher = "Acme Ltd"
homepage = "https://acme.example/tamtree"
repository = "https://github.com/acme/acme-tamtree-ext"

[contracts]
sdk = "^2.0"

[capabilities]
permissions = []
egress_allowlist = []
settings = []

[entry_points]
"tamtree.guardrails" = "acme_tamtree_ext:DETECTORS"
```

!!! danger "The single most common mistake"

    `tamtree-plugin.toml` must sit **inside your Python package folder**, next to
    `__init__.py`: *not* at the top level next to `pyproject.toml`. It is read
    with `importlib.resources`, which is what makes it work identically for
    wheels and editable installs. Put it in the wrong place and the plugin is
    refused at startup with a manifest error naming the package it looked in.

Unknown keys are refused (`extra="forbid"` on every table), so a typo in a capability name stops Tamtree starting instead of quietly declaring nothing.

### `kinds`

Every group you register into needs its kind here, or you are refused at boot.
One kind per group:

| Group | `kind` | Group | `kind` |
|---|---|---|---|
| `tamtree.nodes` | `node` | `tamtree.vector_stores` | `vector_store` |
| `tamtree.tools` | `tool` | `tamtree.embedding_providers` | `embedding_provider` |
| `tamtree.guardrails` | `guardrail` | `tamtree.rerankers` | `reranker` |
| `tamtree.eval_judges` | `eval_judge` | `tamtree.credential_providers` | `credential_provider` |
| `tamtree.memory_stores` | `memory_store` | `tamtree.credential_types` | `credential_type` |
| `tamtree.skill_sources` | `skill_source` | `tamtree.telemetry_exporters` | `telemetry_exporter` |
| `tamtree.knowledge_sources` | `knowledge_source` | `tamtree.function_providers` | `function_provider` |
| `tamtree.curated_backends` | `curated_backend` | `tamtree.credential_setup` | `credential_setup` |
| `tamtree.plugins` | `plugin` | | |

Two kinds is normal. The shipped Qdrant adapter declares `["vector_store",
"plugin"]` — `vector_store` because that is what it is, and `plugin` because its
registration is *conditional* and therefore goes through a `register(registrar)`
callable in `tamtree.plugins` rather than an entry point naming an instance.

### `permissions`

Four values: `network`, `secrets`, `filesystem`, `database`.

They are a declaration made at install time. Python running inside Tamtree's process cannot be sandboxed, so they do not confine your code at run time. What declaring gives you is that the start-up inventory and the marketplace listing say truthfully what each installed plugin asked for.

Two of the four are more than paperwork:

- `secrets` is required to register a credential provider. Omit it and the
  registration is refused, naming you.
- `database` is needed for `host.db()`. A raw `AsyncEngine` can defeat row-level
  security (a superuser connection ignores it) so the call refuses without the
  declaration. A plugin declaring `database` is installable only on self-host or
  a verified image, never on Cloud.

Declare only what you use. A knowledge source asking for `database` is a review
conversation, not an approval ([the verified bar](publishing.md#what-verified-will-mean)).

### `egress_allowlist`

Names the hosts your plugin may reach. Declaring one **requires `network`**: an
allowlist without the permission is refused as undeclared capability use.

Leaving it empty is often the right choice. The shipped
Qdrant plugin declares none deliberately: its endpoint is whatever the operator
configured, so there is no host to name when writing the plugin, and a placeholder would look like a control while allowing nothing.

Note what an allowlist does *not* cover: it applies to `host.http()`, the
egress-policed client. Calling a vendor SDK directly bypasses the policy
entirely.

### Declared settings

Deployment config you read through `host.setting()`: your service's internal
URL, a timeout, a feature toggle. This is the **third home for configuration**,
and telling the three apart is most of the work:

| What | Where it lives | Who sets it | Example |
|---|---|---|---|
| Params | your `ExtensionManifest` | the workspace, in the studio | which project to sync |
| Credentials | the credential system, encrypted | the workspace, once, bound per use | the API key |
| Declared settings | `[capabilities] settings`, read from the environment | the **operator**, per deployment | your service's internal URL |

```toml
[capabilities]
settings = ["TAMTREE_PLUGIN_ACME_TAMTREE_EXT_ENDPOINT"]
```

```python
endpoint = host.setting("TAMTREE_PLUGIN_ACME_TAMTREE_EXT_ENDPOINT") or "https://api.acme.example"
```

Declaring is what puts the key on the allowlist: an undeclared key reads as
`None` however faithfully the operator exported it, and the declared list is
written into the boot inventory (by name, never value), so an instance's record
says what configures it. Three rules the manifest enforces at parse time:

- Namespace: every key starts with `TAMTREE_PLUGIN_<YOUR_NAME_UPPERCASED>_`,
  with non-alphanumerics collapsed to `_`, so `acme.tickets-source` gives
  `TAMTREE_PLUGIN_ACME_TICKETS_SOURCE_`. This is what stops you claiming a core
  key (`TAMTREE_DATABASE_URL` stays the server's) or colliding with another plugin.
- Never secret-shaped: a key containing `KEY`, `SECRET`, `TOKEN`, `PASSWORD`
  or `DSN` is refused. The check is on shape, not intent, and deliberately so:
  environment variables are readable from the process, unencrypted at rest, and
  never decrypt-audited. A secret belongs in the credential system: declare a
  credential type and require it on your extension's manifest instead.
- One owner: two plugins declaring the same key are both refused at start-up, by name, so neither quietly takes the other's configuration.

### `[contracts] sdk`

The one field that decides whether your plugin survives a Tamtree upgrade. It has
[its own page](versioning.md): the short version is **pin low**
(`^2.0`), never to the version you happen to be building against.

### `[entry_points]`

Must **agree** with the `[project.entry-points."…"]` groups in your
`pyproject.toml`. The manifest is what gets validated; the pyproject is what gets
discovered. They are two records of one fact, and the boot check only reads one
of them.

### Marketplace metadata

`license`, `publisher`, `homepage` and `repository` are optional and were added later, so every manifest written before them still validates. The registry
listing renders them, and a non-SPDX `license` warns rather than refuses. Fill
them in before you publish; see [Publishing](publishing.md).

## `ExtensionManifest`

Declared as a plain class attribute on the implementation:

```python
from typing import ClassVar
from tamtree_plugin_sdk import CredentialRequirement, ExtensionManifest, ParamField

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

It is read reflectively and is **not** a member of the family Protocol:
`runtime_checkable` would make it mandatory and refuse every implementation
written before manifests existed. Omitting it is therefore not an error: it is
read as "not yet declared", but your extension then appears in `/api/extensions`
as a bare name.

Two things *are* checked at boot and refuse the plugin when wrong:

- `manifest.name` must equal the name you register under;
- `manifest.tier` must be a tier the family actually supports (the tier column in
  [Extension contracts](extension-contracts.md)).

### `params` is the node vocabulary, reused

`params` uses the **same `ParamField`** a node manifest does, so everything the
node inspector can render, an extension form can render: `string`, `number`,
`boolean`, `options`, `multi_options`, `json`, `code`, `credential`, `notice`,
`collection` and the reference types. Including `display_options.show` for
conditional fields, and three ways to fill a dropdown:

| | Fills from | Use it for |
|---|---|---|
| `options` | a static list in the manifest | a fixed enum. Beats both of the others. |
| `load_options` | the **vendor's** API, described as a spec | "which project", "which channel": see [declarative extensions](declarative-extensions.md#give-a-field-a-real-dropdown) |
| `load_options_method` | a loader compiled into Tamtree's own frontend | listing **Tamtree's** own objects (`listKnowledgeBases`) |

There is no separate extension field vocabulary to learn, and no
source-specific frontend code, which is the payoff of one manifest shape across
both tiers.

### Icon

A real brand mark in the palette, instead of a category icon or a bare name,
needs one field and one file:

```python
class MyVendorAdapter:
    name = "myvendor"
    manifest: ClassVar[ExtensionManifest] = ExtensionManifest(
        name="myvendor",
        display_name="MyVendor",
        description="Managed vector search.",
        icon="icons/myvendor.svg",           # package-relative — not a URL
        group_label="Bring your own",
        badges=["remote hybrid"],
        params=[ParamField(name="endpoint", label="Endpoint", type="string", required=True)],
        credentials=[CredentialRequirement(type="myvendor_api")],
        supports_probe=True,
    )
```

```
myvendor_tamtree/
  __init__.py
  tamtree-plugin.toml
  icons/
    myvendor.svg
```

`icon` is a path to an SVG file **inside your own package**: resolved the
same way `tamtree-plugin.toml` itself is located, with
`importlib.resources.files(root_package) / icon`. It is never a URL: your
package ships the bytes, Tamtree sanitizes them once at plugin load and
serves them itself at `GET /api/extensions/{family}/{name}/icon`, so nothing
your icon renders depends on your CDN staying up, unchanged, or reachable
from a self-hosted, air-gapped instance. `NodeManifest.icon` (see [Writing nodes and tools](../add-capabilities/nodes-and-tools.md)) works identically for a node's own
manifest: same field, same resolution, same route shape.

The same field on a template package's declarative extensions works too, via
an `icons:` map in `template.yaml`: see
[Declarative extensions](declarative-extensions.md).

Three rules, checked once at plugin load (not per request: a bad icon fails
your boot, exactly like a missing `tamtree-plugin.toml`, rather than showing
up as a blank tile later):

- SVG only, 20 KB raw, pre-sanitization. Brand marks are flat vector art;
  if you're over this you're probably shipping more than a logomark.
- A declared, square `viewBox`. Bare `width`/`height`-only SVGs don't
  scale predictably inside the palette's fixed tile, and a non-square
  `viewBox` is refused rather than silently letterboxed.
- Full colour is expected and fine. Unlike Tamtree's own `currentColor`
  brand marks, a third-party icon isn't recolored for dark mode: ship your
  logo as it actually looks.

Anything the sanitizer would need to strip (`<script>`, event-handler
attributes, external `href`/`xlink:href` references, embedded `<style>` with
`url(...)`) fails the load outright rather than shipping a silently
neutered drawing: you'll see the refusal at boot, naming your package, the
same way a malformed `tamtree-plugin.toml` is refused today.

References inside the file are fine: `href="#id"`, and `url(#id)` in
`fill`, `stroke`, `clip-path` or `mask`, which is how a logo reaches its
own gradients and clip paths. Any `url(...)` that points anywhere else, a
`data:` URI included, is refused. So are `style` attributes and `<style>`
elements: write colours as presentation attributes (`fill="#0866ff"`).

Omitting `icon` is legal and common: you fall through to a category icon,
exactly as before this existed.

### Describe your extension honestly in badges

The shipped Qdrant adapter declares `badges=["local hybrid (RRF)", "filter-grade
keyword"]`. Its keyword path is filter-grade rather than BM25, and hybrid is
fused in-process rather than natively. Say so in badges, so a user choosing a store knows before they index their documents into it.

## When the boot refuses you

| Message | Cause | Fix |
|---|---|---|
| `does not ship a tamtree-plugin.toml in its root package` | Manifest in the wrong place | Move it **inside** your package folder, next to `__init__.py` |
| `does not declare kind '…'` | `kinds` incomplete | Add the kind for every group you register into |
| `registers a credential provider without 'secrets'` | Undeclared permission | Add `secrets` to `[capabilities] permissions` |
| `egress_allowlist declared without the 'network' permission` | Half-declared capability | Add `network`, or drop the allowlist |
| `settings keys […] are outside this plugin's namespace` | Missing prefix | Prefix every key with `TAMTREE_PLUGIN_<NAME>_` |
| `settings key '…' contains 'KEY' and is refused` | Secret in the wrong home | Declare a credential type instead |
| `built against contracts X, instance provides Y` | Pin too tight | See [Versioning](versioning.md) |
| `does not satisfy the … contract` | Missing member | Run the contract test: it names what is absent |

## Next

- [Extension contracts](extension-contracts.md): the Protocol behind the kind
  you declared, and the `registrar.host` services `permissions` gate.
- [Versioning and compatibility](versioning.md): `[contracts] sdk`
  in full.
- [Code plugins](plugins.md): where these files sit in a working project.
