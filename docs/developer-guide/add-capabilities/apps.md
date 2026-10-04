# Apps

*For: Builders · Assumes: Python or JavaScript, an entitled workspace, and code
you want a workflow to run.*

## What it is

An **App** is a deployable unit of your own code. You publish a directory; the
platform builds it into an image, runs it in a pod of its own, and an **App
node** in a workflow calls one function inside it.

The difference from a Code node is where the code lives:

| | Code node | App |
|---|---|---|
| Where the source lives | in the workflow definition | in your repo, published as versions |
| Travels on every execution | yes — the snippet is sent per run | no — it was built into an image |
| Dependencies | the workspace's resolved package set | a lockfile baked into the image |
| Where it runs | the workspace runtime pod | its own pod, one per pinned version |
| Versioning | the flow version | `app@version`, pinned by the node |

Use a Code node for a few lines of glue. Use an App when the code has
dependencies, tests, a repository and a review process — when it is *software*
rather than a snippet.

!!! note "Apps need an App Runtime"
    An App step needs a provisioned App Runtime on the workspace, which needs
    the entitlement and a cluster that meets the isolation floor. Without one
    the step refuses rather than falling back to a weaker sandbox. See
    [Self-hosting](../../self-hosting/index.md).

## The calling convention

This is the part people get wrong, so it comes first.

```python title="main.py"
def price_order(items):
    return [{"total": item["json"]["qty"] * 9.99} for item in items]
```

Four rules:

1. **Entrypoints are top-level functions in `main.py`** (`main.js` for
   JavaScript) at the **root** of the published tree. The manifest names them by
   bare name, so they need a conventional home.
2. **You are passed whichever of `items`, `inputs`, `variables` you declare**, in
   that order. `def price_order(items)` is the common case and does not have to
   accept two arguments it ignores. Python is inspected for what it asks for;
   JavaScript is handed all three and ignores the rest itself.
3. **`items` arrive as `{"json": {...}}` envelopes** — the same shape a Code step
   sees. Your payload is one level down, at `item["json"]`.
4. **What you return becomes the step's items.** Return **bare dicts**; the step
   wraps them back into envelopes on the way out. Returning `None` is an error.

The asymmetry in rules 3 and 4 is the one that bites: you *receive* envelopes and
*return* bare dicts.

```python
def greet(items):
    return [{"greeting": f"hello {i['json']['name']}"} for i in items]
    #                              ^^^^^^^^^ envelope in
    #        ^^^^^^^^^^^^^^^^^^^^ bare dict out
```

!!! tip "`print()` comes back to you, on the step"
    Stdout is captured by the sandbox, travels back with the result, and is
    recorded on the step — so the run view shows you what your App printed,
    exactly as it does for a Code step. It is *not* in `kubectl logs` for the
    App's pod, and it is not in the run's event stream; it is on the step row,
    which is where you inspect a step.

    **A failed step keeps its output too.** What the App printed before it
    raised is the half of a failure worth reading, so it is recorded alongside
    the error rather than lost with the run.

    Two limits worth knowing. Only the **tail** is kept — 200 lines or 64 KB,
    whichever binds first — and when anything was dropped the record starts with
    a truncation marker, so you can always tell a short log from a trimmed one.
    And logs are diagnostics: what the step passes downstream is what you
    `return`, never what you print.

## Running it locally

You do not have to publish to find out whether your function works. Put that
`main.py` in a directory and `tamtree app run` executes it on your machine
through the **same shim, the same sandbox and the same argument rules** the App
pod uses — the convention above is one piece of code, and this command and the
pod both call it.

```sh
tamtree app run ./my-app --entrypoint greet --item '{"name": "ada"}'
# saw 1 items
# [
#   {
#     "json": {
#       "greeting": "hello ada"
#     },
#     "binary": null
#   }
# ]
```

What you get back is the **step's output document**, envelopes and all — not the
bare list your function returned — because that is what the next node will
receive. It goes through the same model the hosted step stores, so a published
App's step output and this are byte for byte the same thing.
`print()` goes to stderr and the items go to stdout, so `| jq` works and your
own output never lands inside the JSON.

Fixtures come in two shapes. `--item '{...}'` is one payload, wrapped in an
envelope for you, and it is repeatable. `--items` is the wire shape — a JSON
array of `{"json": …}` envelopes, inline or `@fixtures.json` — which is what a
saved item from a real run looks like. `--inputs` and `--variables` take a JSON
object the same way. With no fixtures at all your function is called with one
empty item, because a step is never handed an empty list.

A failing App exits 1, prints what it managed to print, and then the error —
the same two halves the run view shows you for a hosted failure.

!!! warning "Three ways a local run is not the hosted one"
    **Packages are not installed.** A published App gets the closure the
    platform locked, baked into its image; your laptop has no lockfile. An App
    whose `tamtree.yaml` declares packages is therefore *refused* rather than
    run to a confusing `ModuleNotFoundError` — point `--site-packages` at a
    directory that already has them (your virtualenv's `site-packages` will do)
    or publish and let the build resolve them. `--site-packages` is Python's;
    a JavaScript App with dependencies has to be published.

    **Egress is your machine's**, not the workspace's allowlist. `--no-network`
    runs with egress off, which is the strictest a local run can be.

    **The sandbox is your host's.** SEC-D1 confinement downgrades where the
    platform has no namespaces — macOS, notably — exactly as a self-hosted
    worker does. Local parity is about the calling convention and the code, not
    about isolation.

## Walkthrough

### 1. Write the App

```
my-app/
├── main.py
└── tamtree.yaml     # optional for one file; required once you have dependencies
```

```python title="main.py"
def greet(items):
    return [{"name": "Prasad", "greeting": "hello"} for _ in items]
```

### `tamtree.yaml`

The manifest declares what the platform needs to know about the tree it is
handed. It sits at the **root** of the published directory (`tamtree.yml` is
accepted too), and the CLI reads it on publish:

```yaml title="tamtree.yaml"
entrypoints: [greet]
packages:
  - name: httpx
    version: 0.27.0
cpu_millis: 500
memory_mb: 512
timeout_s: 60
```

| Key | What it does |
|---|---|
| `entrypoints` | the functions an App node may call. `--entrypoint` on the CLI overrides this |
| `packages` | the App's dependencies, resolved and locked before the build |
| `language` | must match the App's, which is fixed at creation. Usually omitted |
| `name` | a display name, for the person reading the repository |
| `cpu_millis`, `memory_mb`, `timeout_s` | resource **hints** |

The resource keys are hints, not guarantees: the workspace's own runtime
ceilings are what bind, and a manifest asking for more than the plan allows is
clamped at dispatch rather than refused at publish — a plan can change after a
version is published, and a published version must never become unrunnable
because of it.

A one-file App with no dependencies needs no manifest at all: `--entrypoint
greet` says the one thing that would otherwise be in it. **A git-bound App is
different — there `tamtree.yaml` is required**, because nothing else on a
`git push` can say which functions are callable.

Dependencies are resolved by the control plane before the build and installed
from a lockfile with `--only-binary :all: --no-deps --require-hashes`. Your tree
is **copied, never installed** — a `setup.py` in your repository is not
permission to execute it during the build.

### 2. Point the CLI at your instance

```sh
tamtree login https://tamtree.example.com --context prod
```

The key needs `read:apps` and `publish:app`. Creating an App additionally needs
`admin` — registering a new deployable unit is a governance decision, so a
publish key cannot invent a second App to publish into.

### 3. Register the App

```sh
tamtree app create my-app --language python
# created app 'my-app' (python) — c91decd5-3d7e-4dc2-9b87-cda62c066ba1
```

The language is fixed forever. Every version, its package set and its image are
derived from it; an App that needs the other language is a different App.

### 4. Publish a version

```sh
tamtree app publish c91decd5-… ./my-app --entrypoint greet --wait
# published v1 — pending (1 file)
#   pending
#   building
#   ready
# v1 ready — sha256:9644dc3a212e7ecd…
```

A version is **immutable and content-addressed**. Publishing an unchanged tree
returns the version that already carries those bytes with `created: false`
rather than building again — which is what makes "merge to main = publish" safe
to wire to every push.

Without `--wait` the command returns as soon as the version is recorded. That is
deliberate: the build is a sweep, so a publish should not hold a connection open
for the two minutes a cold build takes.

!!! info "`pending` is not an error"
    A published version lands `pending` and becomes `ready` when the build sweep
    has an image for it. If it stays `pending`, the deployment has no App builder
    configured — that is an operator setting, not something wrong with your code.
    `tamtree app versions <app-id>` shows the current state and any reason.

### 5. Add an App node to a workflow

In the editor, add an **App** node and pick your App, its version and the
entrypoint. In a definition file it looks like this:

```json
{
  "id": "run_app",
  "type": "tamtree.app",
  "type_version": 1,
  "params": {
    "app_id": "c91decd5-3d7e-4dc2-9b87-cda62c066ba1",
    "entrypoint": "greet",
    "app_version": "1"
  }
}
```

`app_version` is a **string**, and `entrypoint` must be one of the names in the
version's manifest.

**Pinning is what deploys it.** There is no deploy command: the reconciler reads
which `app@version` the workspace's App nodes name — in published flow versions
*and* in drafts somebody is still editing — and converges the cluster on that
set. Pin a version and its pod appears; stop pinning it and the pod goes away.

### 6. Run it

Run the flow. The step's items are what your function returned:

```json
{"name": "Prasad", "greeting": "hello"}
```

## Shipping a new version

```sh
# edit main.py, then:
tamtree app publish <app-id> ./my-app --entrypoint greet --wait
```

Then **repin the node** to the new version. Publishing alone changes nothing that
is running — that is the point of pinning. A merge to main can publish v7 while
every workflow keeps running v6 until someone moves the pin.

Both versions can run side by side: each pinned version gets its own Deployment,
its own Service and its own NetworkPolicy.

!!! info "The first run after a repin waits for the pod"
    Pinning a version is what creates its pod, so the first step to name a
    freshly pinned version can arrive while that pod is still starting. The
    step waits up to 30 seconds for it rather than failing, and the wait is on
    top of the step's own timeout — a 60-second App still gets its 60 seconds.
    Past that the step fails with *this App's runtime is not running yet*,
    which is worth retrying: it means the pod had not finished starting, not
    that anything is wrong with the App.

## From CI

The same `POST /v1/apps/{id}/versions` route the CLI calls is what
`tamtree/publish-action` uses. Give the CI key `publish:app` and nothing else —
notably not `write:flows`, which would let it rewrite the workflows that pin the
App it publishes.

## Reference

| Command | What it does |
|---|---|
| `tamtree app ls` | this workspace's Apps and their latest version |
| `tamtree app create <slug>` | register a deployable unit (needs `admin`) |
| `tamtree app publish <id> <dir> --entrypoint NAME` | publish a directory as a version |
| `tamtree app run <dir> --entrypoint NAME` | run it here, the way the pod would |
| `tamtree app versions <id>` | published versions, newest first |

`--wait` polls a publish to `ready` or `failed`; a timeout exits 0 with a note,
so a busy build queue does not fail a CI step. `--entrypoint` is repeatable and
optional — without it the entrypoints come from `tamtree.yaml`.

Files under `.git`, `.venv`, `node_modules`, `__pycache__`, `dist`, `build` and
other build artefacts are skipped, along with dotfiles. **Symlinks are skipped,
not followed**: a link is a path out of the tree you meant to publish.

## What runs where

An App executes in its own pod, as a non-root user, with all capabilities
dropped, a read-only root filesystem, a seccomp profile, and a NetworkPolicy
that admits only its own workspace's runtime pod. The workspace runtime forwards
the call; your code never talks to the engine directly.

Inside the pod the App runs under the **same SEC-D1 confinement a Code step
gets** — one execution path, two authoring surfaces. An App is not more trusted
because it was published.

That is literal, not a matching reimplementation: the confinement, `run_code`
and the calling convention are one published package, **`tamtree-exec`**
(standard library only, D17). The App pod installs it, the server's Code step
imports it, and `tamtree app run` uses it on your machine, so a fix to the
sandbox reaches all three together.

## See also

- [Authoring nodes & tools](nodes-and-tools.md) — for a step type rather than a
  deployable unit
- [Custom tools](custom-tools.md) — for something an *agent* calls
- [CLI reference](../connect/cli.md) — the full command surface
- [Self-hosting](../../self-hosting/index.md) — provisioning the App Runtime
