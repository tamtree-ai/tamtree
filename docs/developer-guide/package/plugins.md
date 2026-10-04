# Code plugins

Write Python that runs inside Tamtree, as an ordinary package in your own repository, and see it loaded in a running instance.

!!! info "Before you start"
    For developers adding Python that runs inside Tamtree. You need Python; you need to know nothing about how Tamtree is set up. Takes about an hour.

## What it is

You do not need to fork Tamtree or have a copy of its source code. Your code lives in your own repository, on your own release schedule, and
Tamtree upgrades stay a one-line change.

A plugin is an ordinary Python package. You publish it as a wheel, install it
next to Tamtree, and Tamtree finds it at startup. There is no database
registration, no config file to edit, no list inside Tamtree's code to add
yourself to: discovery happens through **Python entry points**, a standard
packaging feature. You declare one line in your `pyproject.toml`, and Tamtree
picks it up.

```
Your repo                      Tamtree
─────────                      ───────
acme-tamtree-ext/              starts up
  pyproject.toml   ──────────► reads the entry point
  acme_tamtree_ext/            validates your manifest
    __init__.py                loads your class
    tamtree-plugin.toml        done
```

## Pick a family first

Everything else follows from this choice. The eight most common:

| You want to… | Entry-point group | You implement |
|---|---|---|
| Add a new node to the canvas | `tamtree.nodes` | `Node` |
| Check or block content on every LLM call | `tamtree.guardrails` | `GuardrailDetector` |
| Score eval results your own way | `tamtree.eval_judges` | `EvalJudge` |
| Read secrets from Vault / AWS Secrets Manager | `tamtree.credential_providers` | `CredentialProvider` |
| Pull documents from an internal wiki or DMS | `tamtree.knowledge_sources` | `KnowledgeSource` |
| Load skills from your own store | `tamtree.skill_sources` | `SkillSource` |
| Use a different vector database | `tamtree.vector_stores` | `VectorStoreAdapter` |
| Run a fixed binary tool (ffmpeg-style) as a curated node | `tamtree.curated_backends` | `CuratedBackend` |

All fifteen groups, their Protocols and their members are in
[Extension contracts](extension-contracts.md).

Authentication, workspace resolution, entitlement and audit are not plugin
families. Since contracts 2.0 they are application hooks, registered by the
application itself; a plugin that tries is refused at boot. Sending audit events
to a SIEM is application code, not a plugin.

!!! tip "Consider an MCP server instead"

    If your customization mainly calls an external system that has its own
    credentials and its own deployment, build an **MCP server** rather than a
    plugin. It runs as your own separate process, upgrades independently, and
    cannot be broken by a Tamtree change. Scaffold one with
    `tamtree new tool <name> --mcp`.

    Choose a plugin when the code genuinely has to run *inside* the engine: a
    node type, a check on every model call, or a storage backend swap.

    And if a spec can express it at all, [the declarative
    tier](declarative-extensions.md) beats both: it installs at runtime and works
    on Cloud.

## Before you start

| Tool | Why | Check it works |
|---|---|---|
| **Python 3.12 or newer** | Tamtree requires it | `python3 --version` |
| uv | Installs Python packages | `uv --version` |
| git | Fetches the authoring kit | `git --version` |
| **Docker** | Only needed from Step 5 | `docker --version` |

If you don't have uv:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

You do not need: a Tamtree source checkout, a database, Temporal, or a
running Tamtree instance. Steps 1 to 4 run entirely offline once the kit is
installed.

## Step 1: Install the authoring kit

The kit is `tamtree-plugin-sdk`. It contains the interfaces you implement, the
manifest format, and a conformance suite that checks your work.

```sh
mkdir -p ~/code/acme-tamtree-ext && cd ~/code/acme-tamtree-ext && git init
uv venv
uv pip install 'tamtree-plugin-sdk[testing] @ git+https://github.com/tamtree/tamtree@main#subdirectory=packages/plugin-sdk'
```

Throughout, `acme` is your company and `acme-tamtree-ext` is your plugin. Rename
freely, but keep a prefix that is unmistakably yours, because plugin and
implementation names must be unique across everything installed.

!!! warning "Why the git URL?"

    Tamtree releases publish a **Docker image and a Helm chart**, not Python
    wheels, so `pip install tamtree-plugin-sdk` from PyPI does not work yet (the SDK is on TestPyPI only).
    The git URL above is the current way to get the kit. When wheels are
    published, drop the `@ git+…` part; nothing else here changes.

    Pin `@main` to the version tag matching the Tamtree you run as soon as
    tagged releases exist (for example `@v1.4.0`), so you build against the same
    contracts your server has.

This installs about 16 packages, roughly 13 MB: pydantic, httpx, pytest and
their dependencies. It does not install the Tamtree engine, server, database
drivers or Temporal. `tamtree-kernel` comes along automatically.

```sh
uv run python -c "import tamtree_plugin_sdk as k; print(k.CONTRACTS_VERSION)"
```

You should see the current contract version, `2.0.0`. Your manifest does not pin to it exactly: it states a range such as `^2.0` ([how the range is read](versioning.md#how-the-range-is-read)).

## Step 2: Scaffold, or write the three files

If you have a Tamtree install to hand, let it render the whole distribution:

```sh
tamtree new plugin acme-tamtree-ext --family guardrails
```

It writes `pyproject.toml` with the entry point, a `tamtree-plugin.toml` with
minimal permissions, a stub implementing the family's Protocol with a declared
`ExtensionManifest`, and a contract-test subclass. The [two traps that pass boot
and fail at use](extension-contracts.md#two-mistakes-that-pass-boot-and-fail-at-use)
are already avoided in the stub. Asking for a family that does not accept the
code tier is refused with the capability matrix's reason.

Otherwise it is three files. This example builds a guardrail that blocks any text
containing an internal marker; adapt the shape to whichever family you chose.

```
acme-tamtree-ext/
├── pyproject.toml               ← packaging + the entry point
├── acme_tamtree_ext/
│   ├── __init__.py              ← your code
│   ├── tamtree-plugin.toml      ← the manifest  ⚠️ inside this folder
│   └── py.typed
└── tests/
    └── test_contract.py
```

!!! danger "The single most common mistake"

    `tamtree-plugin.toml` must sit inside your Python package folder, next to
    `__init__.py`, not at the top level next to `pyproject.toml`. Tamtree
    reads it as a package resource. Put it in the wrong place and your plugin is
    refused at startup with a manifest error.

**`acme_tamtree_ext/__init__.py`**

```python
from tamtree_plugin_sdk import DetectorVerdict, GuardrailContext, GuardrailDetector


class AcmeSecretsDetector:
    name = "acme.secrets"
    passes = frozenset({"in", "out"})

    async def check(self, text: str, ctx: GuardrailContext) -> DetectorVerdict:
        if "ACME-INTERNAL" in text:
            return DetectorVerdict(action="block", detail="internal marker found")
        return DetectorVerdict(action="allow")


DETECTORS = [AcmeSecretsDetector()]
```

Three things to notice:

- You import from `tamtree_plugin_sdk`, and only from it. The plugin SDK
  *defines* every Protocol and type you use, and the registry checks your class
  against those same objects with `isinstance` at boot. The kernel
  (`tamtree_kernel`) is never published: one dependency, no source checkout.
- Nothing subclasses anything. These are structural Protocols; you provide
  the right attributes and methods. A Tamtree refactor cannot break your
  inheritance because there is none.
- `DETECTORS` is what you point the entry point at. A list or a single object
  both work.

**`acme_tamtree_ext/tamtree-plugin.toml`**

```toml
[plugin]
name = "acme-tamtree-ext"
version = "1.0.0"
kinds = ["guardrail"]

[contracts]
sdk = "^2.0"

[capabilities]
permissions = []

[entry_points]
"tamtree.guardrails" = "acme_tamtree_ext:DETECTORS"
```

Every field, what declaring each one costs you, and every refusal it can produce:
[Manifest and capabilities](manifest-and-capabilities.md). The one to get right
now is `sdk = "^2.0"`: pin low, always.

**`pyproject.toml`**

```toml
[project]
name = "acme-tamtree-ext"
version = "1.0.0"
requires-python = ">=3.12"
dependencies = ["tamtree-plugin-sdk"]

[project.optional-dependencies]
testing = ["tamtree-plugin-sdk[testing]"]

[project.entry-points."tamtree.guardrails"]
acme = "acme_tamtree_ext:DETECTORS"

[build-system]
requires = ["hatchling"]
build-backend = "hatchling.build"

[tool.hatch.build.targets.wheel]
packages = ["acme_tamtree_ext"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
```

Two rules. The `[project.entry-points."…"]` group here and the `[entry_points]`
block in the manifest must agree: the manifest is what gets validated, the
pyproject is what gets discovered. And leave **`tamtree-plugin-sdk` unpinned** in
`dependencies` until it is on PyPI: today it is on TestPyPI only, so a constraint
like `>=2.0` fails to resolve from the default index.

## Step 3: Reach the platform through `registrar.host`

Anything beyond pure computation (a credential, an HTTP client, the object
store, the usage ledger) comes from `registrar.host`, on the `PluginRegistrar`
your `register` function receives. This is the change that
makes an extension useful without living inside `packages/server`.

The shipped [Qdrant adapter](https://github.com/tamtree/tamtree/tree/main/plugins/tamtree-vectorstore-qdrant)
is the real worked example. It was moved out of `packages/server` specifically to
prove these contracts are sufficient: the existing conformance suite runs
against it with no assertion changed:

```python
def register(registrar: PluginRegistrar) -> None:
    host = registrar.host
    if host is None:                       # ephemeral registry: seed, template, local run
        return
    url = host.setting("TAMTREE_QDRANT_URL")
    if not url:                            # not configured — the default, not an error
        return
    try:
        import qdrant_client                # noqa: F401
    except ImportError:                     # installed some other way, without the extra
        return
    registrar.register(
        GROUP_VECTOR_STORES, "qdrant",
        QdrantAdapter(url, host.setting("TAMTREE_QDRANT_API_KEY") or None),
    )
```

Each of the three early returns matters. `tamtree seed`, template
validation and local `tamtree run` build registries with no service behind them, and
raising there breaks commands that never touch a vector store. An unset setting is
the normal case for most installs. And an `ImportError` at boot is a worse failure
than an absent adapter.

A registrar has exactly two members, `host` and `register(group, name,
implementation)`, and it is bound to your plugin's manifest, so there is no
`plugin=` to pass and no way to register under another plugin's name. Test a
`register` function without a registry by handing it
`tamtree_plugin_sdk.testing.RecordingRegistrar()`.

Note also that this registration is *conditional*, which is why it goes through a
`register(registrar)` callable in `tamtree.plugins` rather than an entry point
naming an instance, and why the manifest declares `kinds = ["vector_store",
"plugin"]`.

!!! tip "Configured per workspace instead? Read the OpenSearch adapter."

    Qdrant above is configured once per process, by environment variables the
    operator sets. That is the right shape for a store a deployment owns, and the
    wrong one for a hosted vendor where each workspace has its own endpoint,
    credential and index.

    The shipped [OpenSearch adapter](https://github.com/tamtree/tamtree/tree/main/plugins/tamtree-vectorstore-opensearch)
    is the worked example of the other shape. It registers unconditionally, from a
    plain family entry point naming the class, as a *template* instance that knows
    no endpoint, and implements `ConnectionConfigurable.for_connection()`, which
    hands back an instance bound to one `vector_store_connections` row. Two things
    to copy from it: the configuration form is entirely `manifest.params` (three
    auth modes, rendered with `display_options.show`, and no frontend code),
    and the client is cached per configuration rather than built in
    `for_connection`, which runs per ingest and per search.

The full host services table, and which permission each call needs:
[Extension contracts](extension-contracts.md#reach-host-resources-with-registrarhost).

## Step 4: Test it, with no Tamtree running

Tamtree ships a conformance suite for every interface. Subclass the one matching
your family, tell it how to build your object, and pytest does the rest.

`tests/test_contract.py`:

```python
from tamtree_plugin_sdk.testing import GuardrailDetectorContract

from acme_tamtree_ext import AcmeSecretsDetector


class TestAcmeSecretsDetector(GuardrailDetectorContract):
    def make_detector(self):
        return AcmeSecretsDetector()
```

Add your own behaviour tests beside it:

```python
import pytest

from tamtree_plugin_sdk.testing import FakeContext


@pytest.mark.asyncio
async def test_blocks_internal_marker():
    verdict = await AcmeSecretsDetector().check("see ACME-INTERNAL doc", FakeContext())
    assert verdict.action == "block"
```

```sh
uv pip install -e '.[testing]'
uv run pytest tests -v
```

Most of your work should happen here. It needs no running services, database or containers, and takes about two seconds. Wrong manifest, missing method, bad parameter
handling: all of it surfaces at this step.

This is also the step that catches what the boot check cannot. The boot-time
`isinstance` verifies member presence only; a method with the wrong signature
passes boot and fails at use. The contract subclass, plus mypy over it, is what
verifies shape.

If you also have a full Tamtree install available, `tamtree plugin test .` does
the same thing plus manifest validation and process isolation. A bad or missing
manifest exits non-zero before any test runs. It is not required: the CLI lives
in the Tamtree server package, not in the authoring kit.

For custom nodes, the kit also gives you `NodeTestKit`, which replays
recorded HTTP request/response pairs so you can test a connector with no network
and no credentials.

!!! note "Writing a store adapter? Prove the isolation."

    Postgres row-level security does not reach an external service. Qdrant
    carries tenant isolation in the collection namespace instead: one collection
    per `(workspace, kb)`, named `tt-{workspace_id}-{kb_id}`. A caller scoped to
    workspace B who forges A's `kb_id` addresses a collection that was never
    created: every read `[]`, every write a no-op.

    Whatever mechanism you choose, the shared `test_vectorstore_conformance.py`
    will ask you to prove it: it is parametrized over pgvector and Qdrant with
    no store-specific assertions, including `test_tenant_leakage_impossible`.

## Step 5: See it running in the studio

Now you need a real Tamtree. Two ways; **Option A needs no source code**.

### The plugins folder (both options use this)

```sh
mkdir -p ~/tamtree-plugins
ln -s ~/code/acme-tamtree-ext ~/tamtree-plugins/acme-tamtree-ext
```

It is a plain folder whose only job is to hold one entry per plugin. The rules, exactly:

- Tamtree looks at the immediate subdirectories only: one level deep. A
  plugin nested two levels down is invisible.
- A subdirectory counts only if it contains a **`pyproject.toml`**.
- Symlinks work, which is why the `ln -s` above is the right approach: your
  real code stays in your own repo and never learns this folder exists.
- Anything else (loose files, folders without a `pyproject.toml`) is skipped
  silently, with no warning.

To turn a plugin off, delete the symlink. You never edit a file to change what is
loaded.

`TAMTREE_DEV_PLUGINS_DIR` is a development-only feature: a production boot
with it set refuses to start, and discovery is still gated by the
`TAMTREE_PLUGINS_ALLOWED` allowlist.

### Option A: Docker, no source checkout

The published Tamtree image cannot install plugins on its own, because it
contains no installer. Add one, once:

`Dockerfile.dev`:

```dockerfile
FROM ghcr.io/tamtree/tamtree:0.1.0
USER root
COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /usr/local/bin/uv
USER tamtree
```

```sh
docker build -f Dockerfile.dev -t tamtree:dev .
docker run --rm -p 8000:8000 \
  -v ~/tamtree-plugins:/plugins \
  -e TAMTREE_DEV_PLUGINS_DIR=/plugins \
  tamtree:dev all
```

`all` runs the API and the workers in one container, so both load your plugin (see [Why you need two processes](#why-you-need-two-processes)).

Build the image once. From then on each code change costs a container
restart, not a rebuild. Rebuild only when you move to a new Tamtree version.

You will also need Postgres, Redis and Temporal running: see the
[Quickstart](../../get-started/try-it.md) for the Compose setup that provides them.

### Option B: Source checkout, faster loop

Clone Tamtree as read-only reference. You never edit it and never commit to
it.

```sh
git clone https://github.com/tamtree/tamtree ~/code/tamtree
cd ~/code/tamtree
make bootstrap     # one time: dependencies, infra containers, database setup
```

Then, in two terminals, both from the Tamtree folder:

```sh
# terminal 1 — API + studio
TAMTREE_DEV_PLUGINS_DIR=$HOME/tamtree-plugins make dev

# terminal 2 — the worker
TAMTREE_DEV_PLUGINS_DIR=$HOME/tamtree-plugins make worker
```

Restarts take a few seconds instead of twenty. Use this when the container
round-trip starts slowing you down, or when you want to step through engine code
in a debugger (`tamtree worker --debug`).

!!! note "Run `make` from the Tamtree folder, not the plugins folder"

    `make dev` is a target in Tamtree's Makefile. `~/tamtree-plugins` has no
    Makefile and needs none. The two folders are connected by exactly one thing:
    the `TAMTREE_DEV_PLUGINS_DIR` value.

    Use `$HOME/...` rather than `~/...` in that variable: tilde expansion in
    that position is shell-dependent, and a path that fails to resolve produces
    only a warning, never an error.

### Why you need two processes

Tamtree loads plugins at startup, in every process separately:

- the **API** reads your manifest to draw the node in the editor,
- the worker actually executes your code.

Install into only one and you get a plugin that half works. Always start both.

### Confirm it loaded

Look for this line in the startup log of each process:

```
editable-installed 1 dev plugin(s): /Users/you/tamtree-plugins/acme-tamtree-ext
```

No line means nothing matched. Check the path and the one-level-deep rule before
you suspect your code.

You can also query the audit trail, which records every plugin loaded at every
boot with its name, version and a hash of its manifest:

```sql
select target_id, metadata from audit_log
where action = 'plugin.inventory' order by id desc limit 5;
```

### Changes do not reload automatically

`make dev` starts the API with auto-reload, but it only watches the Tamtree
folder: not your plugin folder. The worker has no auto-reload at all.

After every plugin edit, restart both processes; nothing reloads your plugin for you.

## Step 6: Ship it

Building the production image, locking down what can load, publishing to PyPI,
and rolling a new version out without dropping runs are all on
[Publishing](publishing.md).

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Plugin silently missing, no log line | Folder rules not met | Must be an immediate subdirectory of the plugins folder, containing a `pyproject.toml` |
| `no tamtree-plugin.toml found` | Manifest in the wrong place | Move it inside your package folder, next to `__init__.py` |
| Refused: built against contracts X, instance provides Y | Version pin too tight | Use `^2.0`, not `^2.1` |
| Refused: built against contracts `^1.x` | Written for contracts 1.x | Follow [Migrating to contracts 2.0](migrating-to-2.0.md) |
| Refused: `…` is an application hook | `register_hook` from a plugin | Hooks are the application's since 2.0; see [the migration](migrating-to-2.0.md) |
| Refused: does not declare kind '…' | `kinds` incomplete | Add the kind for every group you register into |
| Refused: registers a credential provider without 'secrets' | Undeclared permission | Add `secrets` to `[capabilities] permissions` |
| Refused: does not satisfy the … contract | Missing method or attribute | Run the contract test from Step 4: it names what's missing |
| Refused: not in `TAMTREE_PLUGINS_ALLOWED` | Allowlist is set | Add your plugin name to the list |
| Node appears in the editor but never runs | Only the API has it | Install into the worker too, and restart it |
| Edits have no effect | No auto-reload for plugins | Restart both processes |
| `uv: command not found` at container startup | Official image has no installer | Use the `Dockerfile.dev` from Step 5 |
| Server refuses to start in production | `TAMTREE_DEV_PLUGINS_DIR` is set | Unset it: it is development-only by design |
| Two plugins, one silently missing | Name collision | Prefix your implementation names (`acme.*`) |
| Registered fine, every lookup misses | Canonical-id family without `name` | Set `name = kind` / `name = MANIFEST.name`: see [contracts](extension-contracts.md#two-mistakes-that-pass-boot-and-fail-at-use) |

## Rules to remember

1. The manifest goes inside your Python package folder.
2. Pin the contract version low (`^2.0`).
3. Import from **`tamtree_plugin_sdk`**, never `tamtree_kernel`.
4. Leave **`tamtree-plugin-sdk` unpinned** in your dependencies.
5. Both the **API and the worker** need the plugin, and both need restarting.
6. Prefix your names with your company to avoid collisions.
7. Never edit Tamtree's own code. If you feel you have to, you have picked the
   wrong extension point: an MCP server, a code node, or a different
   entry-point group is almost certainly the answer.

## Next

- [Extension contracts](extension-contracts.md): the Protocol for the family
  you chose.
- [Manifest and capabilities](manifest-and-capabilities.md): every manifest
  field and every refusal.
- [Writing nodes and tools](../add-capabilities/nodes-and-tools.md): details specific to
  nodes.
- `examples/plugins/tamtree-guardrail-example/` in the Tamtree repository: a
  complete working plugin you can copy.
