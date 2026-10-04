# Apps

Publish your own Python or JavaScript code as an App, and call one of its functions from a workflow step.

!!! info "Before you start"
    For developers with code they want a workflow to run. You need Python or JavaScript, a workspace that is allowed to use Apps, and an App Runtime set up for it (see below). Takes about 30 minutes the first time.

## What it is

An App is a package of your own code that Tamtree runs for you. You publish a folder; Tamtree builds it into an image and runs it in a pod of its own; an App step in a workflow calls one function inside it.

```mermaid
flowchart LR
    F["Your folder<br/>main.py + tamtree.yaml"] -- "tamtree app publish" --> V["Version v1, v2…<br/>built into an image"]
    V -- "pinned by an App step" --> P["A pod for that version"]
    W["Workflow run"] -- "calls greet()" --> P
```

The difference from a Code step is where the code lives:

| | Code step | App |
|---|---|---|
| Where the source lives | in the workflow | in your repository, published as versions |
| Sent on every run | yes, the code goes with each run | no, it was built into an image |
| Dependencies | the workspace's shared package set | a lockfile built into the image |
| Where it runs | the workspace's runtime pod | its own pod, one per pinned version |
| Versions | the workflow's version | `app@version`, chosen by the step |

Use a Code step for a few lines of glue. Use an App when the code has dependencies, tests, a repository and a review process.

!!! note "Apps need an App Runtime"
    An App step needs an App Runtime set up for the workspace. That needs the workspace to be entitled to Apps, and a cluster that meets the minimum isolation level. Without one, the step refuses to run instead of falling back to a weaker sandbox. See [Self-hosting](../../self-hosting/index.md).

## How your function is called

```python title="main.py"
def price_order(items):
    return [{"total": item["json"]["qty"] * 9.99} for item in items]
```

Four rules:

1. Callable functions are top-level functions in `main.py` (`main.js` for JavaScript), at the root of the published folder. The manifest names them by bare name, so they need a fixed home.
2. Your function receives whichever of `items`, `inputs` and `variables` it declares, by those exact parameter names, in that order; `def f(inputs)` gets only `inputs`. `def price_order(items)` is the usual case, and does not have to accept two arguments it ignores. Tamtree inspects a Python function to see what it asks for; a JavaScript function gets all three and ignores what it does not need.
3. `items` arrive wrapped, as `{"json": {...}}`, the same shape a Code step sees. Your data is one level down, at `item["json"]`.
4. What you return becomes the step's items. Return plain dicts; the step wraps them again on the way out. Returning `None` is an error.

```python
def greet(items):
    return [{"greeting": f"hello {i['json']['name']}"} for i in items]
    #                              ^^^^^^^^^ envelope in
    #        ^^^^^^^^^^^^^^^^^^^^ bare dict out
```

!!! tip "What you print shows up on the step"
    The sandbox captures standard output, sends it back with the result, and saves it on the step, so the run's page shows what your App printed, as it does for a Code step. It is not in `kubectl logs` for the App's pod, and not in the run's event stream.

    A failed step keeps its output too. What the App printed before it failed is often the useful half of an error, so Tamtree saves it with the error.

    Two limits. Only the last part is kept: 200 lines or 64 KB, whichever comes first. When anything was cut, the saved output starts with a marker, so you can tell a short log from a trimmed one. And printed output is only for diagnosis: the next step receives what you return, never what you print.

## Run it on your computer

You do not have to publish to find out whether your function works. Put `main.py` in a folder, and `tamtree app run` runs it on your machine with the same code, sandbox and argument rules the App pod uses. The calling rules above are one piece of code, which both this command and the pod use.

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

You get back the step's output, wrapped items and all, not the plain list your function returned, because that is what the next step receives. It goes through the same model the hosted step uses, so this and a published App's step output are byte for byte the same. Printed output goes to stderr and the items to stdout, so `| jq` works and your own messages never end up inside the JSON.

Test data comes in two forms. `--item '{...}'` is one item's data, wrapped for you, and you can repeat it. `--items` takes the wrapped form, a JSON array of `{"json": …}` items, inline or as `@fixtures.json`; that is what a saved item from a real run looks like. `--inputs` and `--variables` each take a JSON object the same way. With no test data at all, your function gets one empty item, because a step is never handed an empty list.

A failing App exits with `1`, prints what it managed to print, and then the error: the same two parts the run's page shows for a hosted failure.

!!! warning "Three ways a local run differs from the hosted one"
    Packages are not installed. A published App gets the dependencies Tamtree locked, built into its image; your laptop has no lockfile. So an App whose `tamtree.yaml` lists packages is refused locally, instead of failing with a confusing `ModuleNotFoundError`. Point `--site-packages` at a folder that already has them (your virtualenv's `site-packages` works), or publish and let the build install them. `--site-packages` is for Python; a JavaScript App with dependencies has to be published.

    Network access is your machine's, not the workspace's allowlist (see below). `--no-network` turns network access off, the strictest a local run can be.

    The sandbox is your computer's. Where the operating system has no namespaces, as on macOS, the sandbox is weaker, exactly as on a self-hosted worker. A local run matches the calling rules and your code, not the isolation.

## Publish an App

### 1. Write the App

```
my-app/
├── main.py
└── tamtree.yaml     # optional for one file; required once you have dependencies
```

```python title="main.py"
def greet(items):
    # the smallest possible App: one fixed item out for each item in
    return [{"name": "Prasad", "greeting": "hello"} for _ in items]
```

### The manifest: `tamtree.yaml`

The manifest tells Tamtree what it needs to know about the folder. It sits at the root of the published folder (`tamtree.yml` works too), and the CLI reads it when you publish:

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
| `entrypoints` | the functions an App step may call. `--entrypoint` on the CLI overrides it |
| `packages` | the App's dependencies, resolved and locked before the build |
| `language` | must match the App's language, which is fixed when the App is created. Usually left out |
| `name` | a display name, for people reading the repository |
| `cpu_millis`, `memory_mb`, `timeout_s` | resource hints |

The resource keys are hints. The workspace's own limits are what count, and a manifest that asks for more than the plan allows is reduced when the App runs, not refused when you publish. A plan can change after a version is published, and a published version must never stop working because of that.

A one-file App with no dependencies needs no manifest: `--entrypoint greet` says the only thing it would contain. An App published from Git is different: it must have `tamtree.yaml`, because nothing else in a `git push` says which functions can be called.

Tamtree resolves dependencies before the build, and installs them from a lockfile with `--only-binary :all: --no-deps --require-hashes`. Your folder is copied, never installed: a `setup.py` in your repository does not get to run during the build.

### 2. Point the CLI at your instance

```sh
tamtree login https://tamtree.example.com --context prod
```

`login` asks for the API key, or takes it from `--key` or `$TAMTREE_API_KEY`. The key needs `read:apps` and `publish:app`. Creating an App also needs `admin`: adding a new App is a decision a person should make, so a key that only publishes cannot create a second App to publish into.

### 3. Create the App

```sh
tamtree app create my-app --language python
# created app 'my-app' (python) — c91decd5-3d7e-4dc2-9b87-cda62c066ba1
```

The language can never change. Every version, its packages and its image depend on it; code in the other language is a different App.

### 4. Publish a version

```sh
tamtree app publish c91decd5-… ./my-app --entrypoint greet --wait
# published v1 — pending (1 file)
#   pending
#   building
#   ready
# v1 ready — sha256:9644dc3a212e7ecd…
```

A version never changes, and is identified by its content. Publishing an unchanged folder returns the version that already has those bytes, with `created: false`, instead of building again. That makes it safe to publish on every merge to main.

Without `--wait`, the command returns as soon as the version is recorded. Builds run in batches, so a publish should not hold a connection open for the two minutes a cold build takes.

!!! info "`pending` is not an error"
    A new version starts as `pending` and becomes `ready` when the build has an image for it. If it stays `pending`, the instance has no App builder set up. That is an operator setting, not a problem with your code. `tamtree app versions <app-id>` shows the current state and any reason.

### 5. Add an App step to a workflow

In the editor, add an App step and pick your App, its version and the function. If you keep workflows as files, the step looks like this, and you send it with `tamtree push` ([Config as code](../connect/config-as-code.md)):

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

`app_version` is a string, and `entrypoint` must be one of the names in that version's manifest.

Choosing a version is what deploys it. There is no deploy command: Tamtree reads which `app@version` the workspace's App steps name, in published workflows and in drafts someone is still editing, and runs exactly that set. Pin a version and its pod appears; stop pinning it and the pod goes away.

### 6. Run it

Run the workflow. The step's items are what your function returned:

```json
{"name": "Prasad", "greeting": "hello"}
```

## Ship a new version

```sh
# edit main.py, then:
tamtree app publish <app-id> ./my-app --entrypoint greet --wait
```

Then change the step to the new version, and publish the workflow so its trigger uses the new pin. Publishing the App alone changes nothing that is running. A merge to main can publish v7 while every workflow keeps running v6 until someone changes the pin.

Both versions can run side by side. Each pinned version gets its own Deployment, Service and NetworkPolicy.

!!! info "The first run after a change waits for the pod"
    Pinning a version creates its pod, so the first step to use a newly pinned version can arrive while that pod is still starting. The step waits up to 30 seconds for it instead of failing, and that wait does not count against the step's own time limit: a 60-second App still gets its 60 seconds. After that, the step fails with *this App's runtime is not running yet*. Try again: it means the pod had not finished starting, not that anything is wrong with the App.

## Publish from CI

`tamtree/publish-action` uses the same `POST /v1/apps/{id}/versions` route the CLI calls. Give the CI key `publish:app` and nothing else. In particular, do not give it `write:flows`, which would let it rewrite the workflows that use the App it publishes.

## Commands

| Command | What it does |
|---|---|
| `tamtree app ls` | this workspace's Apps and their latest version |
| `tamtree app create <slug>` | creates an App (needs `admin`) |
| `tamtree app publish <id> <dir> --entrypoint NAME` | publishes a folder as a new version |
| `tamtree app run <dir> --entrypoint NAME` | runs it on your machine, the way the pod would |
| `tamtree app versions <id>` | published versions, newest first |

`--wait` keeps checking a publish until it is `ready` or `failed`. If it runs out of time it exits with `0` and a note, so a busy build queue does not fail a CI step. `--entrypoint` can be repeated and is optional; without it, the functions come from `tamtree.yaml`.

Files under `.git`, `.venv`, `node_modules`, `__pycache__`, `dist`, `build` and other build output are left out, along with dotfiles. Symlinks are skipped, not followed, because a link could point outside the folder you meant to publish.

## How an App is isolated

An App runs in its own pod, as a non-root user, with all Linux capabilities dropped, a read-only root filesystem, a seccomp profile, and a NetworkPolicy that only lets in its own workspace's runtime pod. Calls out to the internet follow the workspace's code allowlist, set under **Settings → Code security** ([Settings](../../user-guide/workspace/settings.md#code-security)), as for Code steps. The workspace runtime passes calls on; your code never talks to the engine directly.

Inside the pod, the App runs under the same sandbox a Code step uses. An App is not trusted more because it was published.

The sandbox, `run_code` and the calling rules are one published package, `tamtree-exec`, built on the Python standard library only. The App pod installs it, the server's Code step imports it, and `tamtree app run` uses it on your machine, so a fix to the sandbox reaches all three at once.

## Next

- [Writing nodes and tools](nodes-and-tools.md): for a new kind of step, not a package of code.
- [Custom tools](custom-tools.md): for something an agent calls.
- [Using the CLI](../connect/cli.md): every other command.
- [Self-hosting](../../self-hosting/index.md): setting up the App Runtime.
