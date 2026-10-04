# Publishing

Publish a code plugin to PyPI, build the server image that carries it, lock down which plugins may load, and roll out a new version without dropping runs.

!!! info "Before you start"
    For plugin authors with something that works, and the operators who install it. You should have done [Code plugins](plugins.md) steps 1 to 5, or have a template package you can build. Takes about 30 minutes.

## What it is

There are three kinds of package and three ways to publish them. Only one needs an operator:

| Package | Ships as | Reaches an instance when |
|---|---|---|
| Template package | a zip | a workspace admin runs `tamtree template install` |
| Declarative extension | YAML inside that zip | the same import; no operator, no restart |
| Code plugin | a PyPI wheel | an operator builds it into the image and restarts |

[Template packages](templates.md) and [Declarative extensions](declarative-extensions.md) cover the first two. This page covers the code plugin, and what an operator does around it.

```mermaid
flowchart LR
    W["Your plugin<br/>wheel on PyPI"] --> I["Image build<br/>official image + plugin"]
    A["TAMTREE_PLUGINS_ALLOWED"] --> R["Running Tamtree<br/>loads it at start-up"]
    I --> R
    R --> V["tamtree plugin rollout --wait<br/>check every part runs it"]
```

## Publish the wheel

Your plugin publishes to PyPI, or a private index, like any other Python package. Fill in the marketplace details first:

```toml
[plugin]
name = "acme-tamtree-ext"
version = "1.0.0"
kinds = ["guardrail"]
license = "Apache-2.0"
publisher = "Acme Ltd"
homepage = "https://acme.example/tamtree"
repository = "https://github.com/acme/acme-tamtree-ext"
```

The last four are optional and were added later, so a manifest written before them still validates, and the registry listing shows them. A `license` that is not an SPDX identifier gives a warning, not an error. Fix it anyway: the licence is the first thing an operator's review asks about, and [the verified bar](#what-verified-will-mean) requires one.

Say in your README which range of Tamtree contract versions you support. Otherwise someone whose operator runs an older instance only finds out when Tamtree refuses to start with your plugin.

!!! note "Tamtree's own plugins are not in the default install"
    Tamtree's own plugins live in [`plugins/`](https://github.com/tamtree/tamtree/tree/main/plugins), next to `packages/`, and ship as optional extras, such as `pip install "tamtree-server[qdrant]"`. That keeps Tamtree's core free of them, and a lint rule in Tamtree's CI stops any core package importing anything under `plugins/`.

    Your plugin publishes to PyPI instead. The shape is the same; only where it is published differs.

## Build the image

In production, an operator builds one image: the official Tamtree image with your plugin installed on top. Keep this file in your own repository; shipping it is the most useful thing you can do for your users.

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

Tag it with both versions:

```sh
docker build --build-arg TAMTREE_VERSION=0.1.0 \
  -t registry.acme.internal/tamtree:0.1.0-acme.1 .
```

Deploy it by pointing at your image instead of the official one:

```yaml
# values.yaml
image:
  repository: registry.acme.internal/tamtree
  tag: "0.1.0-acme.1"
```

Your image keeps the official entrypoint, so one image still runs every role (`api`, `worker`, `webhook`), exactly like the official one.

Tamtree's Git history and yours stay separate, and the version tag says which Tamtree you built on and which build of your plugin it carries.

## Choose which plugins may load

In production, set `TAMTREE_PLUGINS_ALLOWED` to a comma-separated list of plugin names. Tamtree refuses anything not on the list when it starts, before any of that plugin's code runs:

```sh
TAMTREE_PLUGINS_ALLOWED=acme-tamtree-ext
```

If it is not set, every installed plugin loads. On Kubernetes, pass it through the chart's `extraEnv`:

```yaml
extraEnv:
  - name: TAMTREE_PLUGINS_ALLOWED
    value: acme-tamtree-ext
```

`extraEnv` applies to every Tamtree role and overrides the chart's own ConfigMap and Secret. Put anything that holds a credential in `extraEnvFrom` instead, because `values.yaml` ends up in your release, your Git history and `helm get values`.

`TAMTREE_DEV_PLUGINS_DIR`, the development folder from [step 5](plugins.md#step-5-see-it-running-in-the-studio), is refused in production: a production server with it set will not start. Otherwise the development folder would be a way around the allowlist.

## Roll out a new version

Declare the new version, apply it, then check it. Three routes and two commands turn a plugin upgrade into a tracked deployment that drops no runs:

| Step | What | Why it is safe |
|---|---|---|
| `POST /api/admin/plugin-set` | adds a new revision: a list of pinned requirement lines | Saving a revision cannot run any code. It is rows in a table; code only enters when the image is built. |
| `tamtree plugin export-requirements` | writes the declared set as a requirements file for the image build | `--check` exits with `1` if it is out of date, so a stale image fails the build |
| `make plugins-recycle`, or `helm upgrade` with the new set's hash | drains and recreates the components | Each process restarts, but your service keeps serving: the proxy carries on across the restart |
| `tamtree plugin rollout --wait` | checks every component came back running the new set | Compares the declared set with what each process actually loaded |

The rollout view uses distribution names and versions (the names on PyPI), not manifest names, because it compares against pinned requirement lines. Keep the two names consistent.

A run already going keeps the code it started with; the next run uses the new version. [Updating plugins without downtime](../../self-hosting/index.md#updating-plugins-without-downtime) has the full operator steps.

All of this is for self-hosted instances only. It is refused on hosted, shared Tamtree, because there a customer's plugin choice would run in workers shared with other customers, which [What runs where](what-runs-where.md) rules out. On Cloud, Tamtree only uses it to roll a verified plugin into its own image.

## Test against the real vendor before you publish

For a declarative extension, use the Test button: it runs one page of its operation against the real vendor and shows what came back. A future marketplace will require a passing test. That is not enforced yet, but treat it as the bar now. An extension whose `record_path` was never checked against a real response is the most common thing that installs without errors and then does nothing. See [See a response before you ship it](declarative-extensions.md#see-a-response-before-you-ship-it).

## What "verified" will mean

Verified plugins are community plugins that Tamtree reviews and builds into the shared image, which is what lets them run on Cloud. The first bar, expected to get stricter:

| Requirement | Why |
|---|---|
| An OSI-approved permissive licence | The plugin ships inside a shared image. A copyleft or custom licence turns review into a legal question. |
| No outside runtime dependencies | Taken from n8n's rule for community nodes, and the most important one: a plugin's dependencies become the shared image's supply chain, which review cannot properly audit. For vendor SDKs, use an MCP server or, later, a managed tool. |
| Contract tests passing | `tamtree plugin test` against the SDK's contract tests, under `mypy --strict`. Starting Tamtree only checks that members exist; the tests catch a wrong signature. |
| The smallest manifest permissions for the family | A knowledge source asking for `database` access starts a conversation in review, not an approval. |

A script can check every line, so an author can meet the bar without negotiating. It starts strict because tightening a bar later is easy and loosening it is not.

Verified plugins move on Tamtree's schedule, not yours. They are built into the shared image after review, so a Cloud customer gets an upgrade when Tamtree releases. That is the price of being installable on Cloud at all.

## Next

- [Versioning and compatibility](versioning.md): what to pin, and what an upgrade does to the people using your plugin.
- [What runs where](what-runs-where.md): why code plugins need an operator and declarative extensions do not.
- [Self-hosting](../../self-hosting/index.md#installing-plugins): the operator's side in full.
