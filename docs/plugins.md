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

> **Worked references** — one per tier — are in progress: an extracted
> vector-store adapter for the code tier, and a YAML-only knowledge source for
> the declarative tier. Until they land, the in-repo example below is the code
> tier's reference.

The rest of this page is the **code tier**. Everything extensible in Tamtree —
guardrail detectors, eval judges, memory / knowledge / skill sources,
vector-store adapters, credential providers, and nodes — can be a **plugin**: a
standalone PyPI package discovered through Python entry points. No monorepo
checkout is needed (§20.5).

## The author kit

```sh
pip install tamtree-plugin-sdk
```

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
