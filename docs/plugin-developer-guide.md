# How to build a Tamtree plugin

A step-by-step guide for developers who use Tamtree and want to add their own
custom code to it — a new node, a company-specific guardrail, a connection to an
internal system.

**You do not need to fork Tamtree, and you do not need a copy of its source
code.** Your code lives in your own repository, on your own release schedule.
Tamtree upgrades stay a one-line change.

This guide assumes you know Python but nothing about how Tamtree is set up.
Working through it takes about an hour.

---

## What a plugin is

A plugin is an ordinary Python package. You publish it as a wheel, install it
next to Tamtree, and Tamtree finds it automatically when it starts up.

You do not register it in a database, edit a config file, or add it to a list
somewhere in Tamtree's code. The discovery happens through **Python entry
points**, a standard packaging feature. You declare one line in your
`pyproject.toml`, and Tamtree picks it up.

```
Your repo                      Tamtree
─────────                      ───────
acme-tamtree-ext/              starts up
  pyproject.toml   ──────────► reads the entry point
  acme_tamtree_ext/            validates your manifest
    __init__.py                loads your class
    tamtree-plugin.toml        done
```

### The eight things you can build

Pick one before you write any code — everything else follows from this choice.

| You want to… | Entry-point group | You implement |
|---|---|---|
| Add a new node to the canvas | `tamtree.nodes` | `Node` |
| Check or block content on every LLM call | `tamtree.guardrails` | `GuardrailDetector` |
| Score eval results your own way | `tamtree.eval_judges` | `EvalJudge` |
| Read secrets from Vault / AWS Secrets Manager | `tamtree.credential_providers` | `CredentialProvider` |
| Pull documents from an internal wiki or DMS | `tamtree.knowledge_sources` | `KnowledgeSource` |
| Load skills from your own store | `tamtree.skill_sources` | `SkillSource` |
| Use a different vector database | `tamtree.vector_stores` | `VectorStoreAdapter` |
| Send audit events to your SIEM | `tamtree.plugins` | `AuditSink` |

Two more groups exist — `tamtree.tools` and `tamtree.memory_stores` — and one,
`tamtree.model_providers`, is reserved and will be refused if you use it.

!!! tip "Consider an MCP server instead"

    If your customization mainly calls an external system that has its own
    credentials and its own deployment, build an **MCP server** rather than a
    plugin. It runs as your own separate process, upgrades independently, and
    cannot be broken by a Tamtree change. Scaffold one with
    `tamtree new tool --mcp <name>`.

    Choose a plugin when the code genuinely has to run *inside* the engine — a
    node type, a check on every model call, or a storage backend swap.

---

## Before you start

Install these on your machine:

| Tool | Why | Check it works |
|---|---|---|
| **Python 3.12 or newer** | Tamtree requires it | `python3 --version` |
| **uv** | Installs Python packages | `uv --version` |
| **git** | Fetches the authoring kit | `git --version` |
| **Docker** | Only needed from Step 5 | `docker --version` |

If you don't have uv:

```sh
curl -LsSf https://astral.sh/uv/install.sh | sh
```

You do **not** need: a Tamtree source checkout, a database, Temporal, or a
running Tamtree instance. Steps 1–4 run entirely offline once the kit is
installed.

---

## Step 1 — Create your project folder

This is your own repository. Put it wherever you keep code.

```sh
mkdir -p ~/code/acme-tamtree-ext
cd ~/code/acme-tamtree-ext
git init
```

Throughout this guide, `acme` is your company and `acme-tamtree-ext` is your
plugin. Rename freely — but keep a prefix that is unmistakably yours, because
plugin and implementation names must be unique across everything installed.

---

## Step 2 — Install the authoring kit

The kit is called `tamtree-plugin-sdk`. It contains everything you need to write
and test a plugin: the interfaces you implement, the manifest format, and a test
suite that checks your work.

Create a virtual environment and install it:

```sh
uv venv
uv pip install 'tamtree-plugin-sdk[testing] @ git+https://github.com/tamtree/tamtree@main#subdirectory=packages/plugin-sdk'
```

!!! warning "Why the git URL?"

    Tamtree releases publish a **Docker image and a Helm chart**, not Python
    wheels — so `pip install tamtree-plugin-sdk` from PyPI does not work yet.
    The git URL above is the current way to get the kit. When wheels are
    published, drop the `@ git+…` part; nothing else in this guide changes.

    Pin `@main` to the **version tag matching the Tamtree you run** as soon as
    tagged releases exist (for example `@v1.4.0`), so you build against the same
    contracts your server has.

This installs about 16 packages, roughly 13 MB — pydantic, httpx, pytest, and
their dependencies. It does **not** install the Tamtree engine, server,
database drivers, or Temporal. `tamtree-sdk` comes along automatically.

Check it worked:

```sh
uv run python -c "import tamtree_plugin_sdk as k; print(k.CONTRACTS_VERSION)"
```

You should see a version number like `1.4.0`. Write it down — Step 3 uses it.

---

## Step 3 — Create the three files

A plugin is three files. This example builds a guardrail that blocks any text
containing an internal marker; adapt the shape to whichever group you chose.

### 3a. The folder layout

```sh
mkdir -p acme_tamtree_ext tests
touch acme_tamtree_ext/__init__.py
```

You should end up with exactly this:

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

    `tamtree-plugin.toml` must sit **inside your Python package folder**, next to
    `__init__.py` — *not* at the top level next to `pyproject.toml`. Tamtree
    reads it as a package resource. Put it in the wrong place and your plugin is
    refused at startup with a manifest error.

### 3b. `acme_tamtree_ext/__init__.py`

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

- **You import from `tamtree_plugin_sdk`, never `tamtree_sdk`.** The kit
  re-exports the identical objects, so your class passes Tamtree's checks.
- **Nothing subclasses anything.** These are structural interfaces — you just
  provide the right attributes and methods. That means a Tamtree refactor cannot
  break your inheritance.
- **`DETECTORS` is what you point the entry point at.** A list or a single
  object both work.

### 3c. `acme_tamtree_ext/tamtree-plugin.toml`

```toml
[plugin]
name = "acme-tamtree-ext"
version = "1.0.0"
kinds = ["guardrail"]

[contracts]
sdk = "^1.0"

[capabilities]
permissions = []

[entry_points]
"tamtree.guardrails" = "acme_tamtree_ext:DETECTORS"
```

Field by field:

- **`kinds`** must name every family you register into, or you are refused at
  startup. One `kind` per group: `node`, `guardrail`, `eval_judge`,
  `credential_provider`, and so on.
- **`permissions`** declares what your code needs: `network`, `secrets`, or
  `filesystem`. Declare only what you actually use — a credential provider that
  omits `secrets` is refused.
- **`settings`** declares the deployment config you read through
  `host.setting()` — see [Deployment configuration](#deployment-configuration).
- **`sdk`** is the important one, explained next.

### Deployment configuration

Three homes, and telling them apart is most of the work:

| What | Where it lives | Who sets it | Example |
|---|---|---|---|
| **Params** | the extension's `ExtensionManifest` | the workspace, in the studio | which project to sync |
| **Credentials** | the credential system, encrypted | the workspace, once, bound per use | the API key |
| **Declared settings** | `[capabilities] settings`, read from the environment | the **operator**, per deployment | your service's internal URL |

A declared setting is config an *operator* sets when they deploy your plugin and
which no tenant should have to know about. Declare the key and read it back:

```toml
[capabilities]
settings = ["TAMTREE_PLUGIN_ACME_TAMTREE_EXT_ENDPOINT"]
```

```python
endpoint = host.setting("TAMTREE_PLUGIN_ACME_TAMTREE_EXT_ENDPOINT") or "https://api.acme.example"
```

Declaring is what puts the key on the allowlist — an undeclared key reads as
`None` however faithfully the operator exported it, and the declared list is
written into the boot inventory (by name, never value) so an instance's record
says what configures it. Three rules the manifest enforces:

- **Namespace.** Every key starts with `TAMTREE_PLUGIN_<YOUR_NAME_UPPERCASED>_`
  (non-alphanumerics become `_`). This is what stops you claiming a core key or
  colliding with another plugin.
- **Never secret-shaped.** A key containing `KEY`, `SECRET`, `TOKEN`,
  `PASSWORD` or `DSN` is refused. Environment variables are readable from the
  process, unencrypted at rest, and never decrypt-audited — a secret belongs in
  the credential system, so declare a credential type and require it on your
  extension's manifest instead.
- **One owner.** Two plugins declaring one key is refused at boot naming both,
  rather than one silently winning the other's configuration.

!!! tip "Pin the contract version LOW"

    `^1.0` means "any 1.x version, 1.0 or above". A server running contracts
    1.4 accepts it, and so will 1.5, 1.9, and every future 1.x. **You upgrade
    Tamtree without touching your plugin.**

    Pin `^1.4` instead and you lock yourself out of any server running 1.3 for
    no benefit. Always pin the lowest version whose features you actually use.

### 3d. `pyproject.toml`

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

Two rules:

- The `[project.entry-points."…"]` group here and the `[entry_points]` block in
  the manifest must **agree**. The manifest is what gets validated; the
  pyproject is what gets discovered.
- **Leave `tamtree-plugin-sdk` unpinned** in `dependencies`. It is not on PyPI
  yet, so a version constraint like `>=1.0` will fail to resolve. Unpinned, it
  is satisfied by whatever is already installed.

---

## Step 4 — Test it, with no Tamtree running

Tamtree ships a conformance suite for every interface. Subclass the one matching
your group, tell it how to build your object, and pytest does the rest.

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

Run everything:

```sh
uv pip install -e '.[testing]'
uv run pytest tests -v
```

**Most of your work should happen here.** No stack, no database, no containers —
it takes about two seconds. Wrong manifest, missing method, bad parameter
handling: all of it surfaces at this step.

If you also have a full Tamtree install available, `tamtree plugin test .`
does the same thing plus manifest validation and process isolation. It is not
required — the CLI lives in the Tamtree server package, not in the authoring
kit.

For custom **nodes**, the kit also gives you `NodeTestKit`, which replays
recorded HTTP request/response pairs so you can test a connector with no network
and no credentials.

---

## Step 5 — See it running in the Tamtree studio

Now you need a real Tamtree. Two ways; **Option A needs no source code**.

### The plugins folder (both options use this)

Tamtree can load plugins from a folder at startup. Create it:

```sh
mkdir -p ~/tamtree-plugins
ln -s ~/code/acme-tamtree-ext ~/tamtree-plugins/acme-tamtree-ext
```

This folder is **just a folder**. Not a repo, not a package, no config file. Its
only job is to hold one entry per plugin.

The rules, exactly:

- Tamtree looks at the **immediate subdirectories only** — one level deep. A
  plugin nested two levels down is invisible.
- A subdirectory counts only if it contains a **`pyproject.toml`**.
- **Symlinks work**, which is why the `ln -s` above is the right approach — your
  real code stays in your own repo and never learns this folder exists.
- Anything else — loose files, folders without a `pyproject.toml` — is **skipped
  silently**, with no warning.

To turn a plugin off, delete the symlink. To turn it on, recreate it. You never
edit a file to change what's loaded.

### Option A — Docker, no source checkout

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
```

Build this **once**. From then on, run it with your plugins folder mounted:

```sh
docker run --rm -p 8000:8000 \
  -v ~/tamtree-plugins:/plugins \
  -e TAMTREE_DEV_PLUGINS_DIR=/plugins \
  tamtree:dev api
```

Each code change now costs a container **restart**, not a rebuild. Rebuild only
when you move to a new Tamtree version.

You will also need Postgres, Redis, and Temporal running — see the
[Quickstart](quickstart.md) for the Compose setup that provides them.

### Option B — Source checkout, faster loop

Clone Tamtree as **read-only reference**. You never edit it and never commit to
it.

```sh
git clone https://github.com/tamtree/tamtree ~/code/tamtree
cd ~/code/tamtree
make bootstrap     # one time: dependencies, infra containers, database setup
```

Then, in two terminals, **both from the Tamtree folder**:

```sh
# terminal 1 — API + studio
cd ~/code/tamtree
TAMTREE_DEV_PLUGINS_DIR=$HOME/tamtree-plugins make dev

# terminal 2 — the worker
cd ~/code/tamtree
TAMTREE_DEV_PLUGINS_DIR=$HOME/tamtree-plugins make worker
```

Restarts take a few seconds instead of twenty. Use this option when the
container round-trip starts slowing you down, or when you want to step through
engine code in a debugger (`tamtree worker --debug`).

!!! note "Run `make` from the Tamtree folder, not the plugins folder"

    `make dev` is a target in Tamtree's Makefile. `~/tamtree-plugins` has no
    Makefile and needs none. The two folders are connected by exactly one thing:
    the `TAMTREE_DEV_PLUGINS_DIR` value.

    Use `$HOME/...` rather than `~/...` in that variable — tilde expansion in
    that position is shell-dependent, and a path that fails to resolve produces
    only a warning, never an error.

### Why you need two processes

Tamtree loads plugins **at startup, in every process separately**:

- the **API** reads your manifest to draw the node in the editor,
- the **worker** actually executes your code.

Install into only one and you get a plugin that half works. Always start both.

### Confirm it loaded

Look for this line in the startup log of each process:

```
editable-installed 1 dev plugin(s): /Users/you/tamtree-plugins/acme-tamtree-ext
```

No line means nothing matched. Check the path and the one-level-deep rule before
you suspect your code.

You can also query the audit trail, which records every plugin loaded at every
boot with its name, version, and a hash of its manifest:

```sql
select target_id, metadata from audit_log
where action = 'plugin.inventory' order by id desc limit 5;
```

### Changes do not reload automatically

`make dev` starts the API with auto-reload, but it only watches the Tamtree
folder — not your plugin folder. The worker has no auto-reload at all.

**After every plugin edit, restart both processes.** Do not wait for a reload
that will not come.

---

## Step 6 — Ship it to a real server

For production you build **one image**: the official Tamtree image with your
plugin installed on top. This file lives in *your* repo.

`Dockerfile`:

```dockerfile
ARG TAMTREE_VERSION=0.1.0
FROM ghcr.io/tamtree/tamtree:${TAMTREE_VERSION}

USER root
# The image's Python environment has no pip, so bring uv in to install.
COPY --from=ghcr.io/astral-sh/uv:0.9.7 /uv /usr/local/bin/uv
COPY . /src/acme-tamtree-ext
RUN uv pip install --python /app/.venv/bin/python --no-cache /src/acme-tamtree-ext \
 && rm -rf /src /usr/local/bin/uv
USER tamtree
```

Build it with a tag naming both halves:

```sh
docker build --build-arg TAMTREE_VERSION=0.1.0 \
  -t registry.acme.internal/tamtree:0.1.0-acme.1 .
```

Deploy by pointing at your image instead of the official one:

```yaml
# values.yaml
image:
  repository: registry.acme.internal/tamtree
  tag: "0.1.0-acme.1"
```

The image's entrypoint is inherited, so one image still serves every role
(`api`, `worker`, `webhook`) exactly as the official one does.

**This is the clean separation.** Tamtree's git history and yours never touch.
Your version string says which Tamtree you built on and which build of your
plugin it carries.

### Locking down what can load

In production, set `TAMTREE_PLUGINS_ALLOWED` to a comma-separated list of plugin
names. Anything not listed is refused at startup before any of its code runs:

```sh
TAMTREE_PLUGINS_ALLOWED=acme-tamtree-ext
```

!!! warning "Helm has no passthrough for this yet"

    The bundled Helm chart exposes no `extraEnv` field, so setting this variable
    on Kubernetes currently needs a small chart addition or a kustomize patch on
    the ConfigMap.

Also note that `TAMTREE_DEV_PLUGINS_DIR` — the folder from Step 5 — is
**refused outright in production**. A production server that has it set will not
start. That is deliberate: the dev folder must never become a way around the
allowlist.

---

## Step 7 — Upgrading Tamtree later

This is the payoff for keeping your code separate. Upgrading is three commands:

```sh
# 1. bump the base version
docker build --build-arg TAMTREE_VERSION=0.2.0 \
  -t registry.acme.internal/tamtree:0.2.0-acme.1 .

# 2. re-run your tests against the new contracts
uv run pytest tests

# 3. deploy, and watch the startup log
```

You are protected in three ways:

- **Version mismatches are caught at startup, not mid-run.** If your plugin was
  built against contracts your server doesn't provide, it is refused with a
  clear message. A run never fails halfway through because of a version skew.
- **Interfaces only grow within a major version.** New optional fields and
  methods are added; nothing is renamed or removed.
- **Breaking changes get a grace period.** A replaced interface ships alongside
  the old one for at least one minor release, with a deprecation warning, and
  Tamtree accepts both during that window. You get a full release cycle to
  migrate.

**Set up a nightly CI job in your repo** that installs the kit from Tamtree's
`main` branch and runs your tests. That turns any upstream change into a red
build in your repo weeks before it could become a production problem.

---

## Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| Plugin silently missing, no log line | Folder rules not met | Must be an immediate subdirectory of the plugins folder, containing a `pyproject.toml` |
| `no tamtree-plugin.toml found` | Manifest in the wrong place | Move it **inside** your package folder, next to `__init__.py` |
| Refused: built against contracts X, instance provides Y | Version pin too tight | Use `^1.0`, not `^1.4` |
| Refused: does not declare kind '…' | `kinds` incomplete | Add the kind for every group you register into |
| Refused: registers a credential provider without 'secrets' | Undeclared permission | Add `secrets` to `[capabilities] permissions` |
| Refused: does not satisfy the … contract | Missing method or attribute | Run the contract test from Step 4 — it names what's missing |
| Refused: not in `TAMTREE_PLUGINS_ALLOWED` | Allowlist is set | Add your plugin name to the list |
| Node appears in the editor but never runs | Only the API has it | Install into the worker too, and restart it |
| Edits have no effect | No auto-reload for plugins | Restart both processes |
| `uv: command not found` at container startup | Official image has no installer | Use the `Dockerfile.dev` from Step 5 |
| Server refuses to start in production | `TAMTREE_DEV_PLUGINS_DIR` is set | Unset it — it is development-only by design |
| Two plugins, one silently missing | Name collision | Prefix your implementation names (`acme.*`) |

---

## Reference

### Environment variables

| Variable | Where | What it does |
|---|---|---|
| `TAMTREE_DEV_PLUGINS_DIR` | development only | Folder of plugins to install at every startup. Refused in production. |
| `TAMTREE_PLUGINS_ALLOWED` | any | Comma-separated allowlist. Unset means all installed plugins load. |

### Rules to remember

1. The manifest goes **inside** your Python package folder.
2. Pin the contract version **low** (`^1.0`).
3. Import from **`tamtree_plugin_sdk`**, never `tamtree_sdk`.
4. Leave **`tamtree-plugin-sdk` unpinned** in your dependencies.
5. Both the **API and the worker** need the plugin, and both need restarting.
6. Prefix your names with your **company** to avoid collisions.
7. Never edit Tamtree's own code. If you feel you have to, you have picked the
   wrong extension point — an MCP server, a code node, or a different
   entry-point group is almost certainly the answer.

### Where to go next

- [Plugins](plugins.md) — the concise reference version of this guide
- [Authoring nodes & tools](extend/authoring-nodes.md) — details specific to nodes
- [Building a package (end to end)](building-a-package.md) — a larger worked
  example combining a node, an MCP tool, a workflow, and a template
- [Cloud extensibility](cloud-extensibility.md) — what runs where on a shared
  multi-tenant deployment
- `examples/plugins/tamtree-guardrail-example/` in the Tamtree repository — a
  complete working plugin you can copy
